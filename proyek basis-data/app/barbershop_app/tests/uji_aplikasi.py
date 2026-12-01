"""Uji otomatis aplikasi (Tahap 7): halaman, akses per peran, login, CSRF, CRUD, validasi.

Jalankan SETELAH project_database.sql dimuat:
    python tests/uji_aplikasi.py
Data diubah lalu dikembalikan; jika uji berhenti di tengah, muat ulang project_database.sql.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import app as A, db, config

TOKEN = 'token-uji'
ok = fail = 0


def cek(nama, kondisi, info=''):
    global ok, fail
    if kondisi:
        ok += 1
        print('  OK   ', nama)
    else:
        fail += 1
        print('  GAGAL', nama, info)


def teks(r):
    return r.get_data(as_text=True)


def hitung(sql):
    return db.fetch_one(sql)['n']


def klien(alamat='10.0.0.1'):
    c = A.app.test_client()
    c.environ_base['REMOTE_ADDR'] = alamat
    with c.session_transaction() as s:
        s['_csrf'] = TOKEN
    return c


def kirim(c, url, data=None, **kw):
    d = dict(data or {})
    d['_csrf'] = TOKEN
    return c.post(url, data=d, **kw)


def masuk(username, sandi, alamat='10.0.0.1'):
    c = klien(alamat)
    r = kirim(c, '/login', {'username': username, 'password': sandi})
    assert r.status_code == 302, 'login %s gagal' % username
    with c.session_transaction() as s:
        s['_csrf'] = TOKEN
    return c


anon = klien()
owner = masuk('owner', 'owner123', '10.0.0.2')
kas = masuk('kasir', 'kasir123', '10.0.0.8')

print('== Area publik (pelanggan, tanpa login)')
for url in ['/', '/?hari=1', '/?hari=7', '/?hari=99', '/?hari=abc']:
    cek('GET ' + url, anon.get(url).status_code == 200)
t = teks(anon.get('/'))
cek('menampilkan layanan dan harga', 'Dewasa' in t and 'Rp30.000' in t)
cek('harga bleaching berupa kisaran', 'Rp150.000 - Rp400.000' in t)
cek('menampilkan produk beserta ketersediaan', 'Pomade' in t and 'Tersedia' in t)
cek('menampilkan jam buka', 'Buka setiap hari, 09:00 - 22:00' in t)
cek('tidak membocorkan gaji', 'Gaji' not in t and '3.500.000' not in t and 'MonthlySalary' not in t)
cek('tidak menampilkan transaksi/pendapatan/stok angka', 'T101' not in t and 'QR-0' not in t and 'pendapatan' not in t.lower())
cek('hari Senin: Angga libur', 'Libur pada hari Senin: Angga' in teks(anon.get('/?hari=1')))
cek('hari Minggu: enam barber bertugas', teks(anon.get('/?hari=7')).count('<tr><td>') == 6)

print('== Akses area pemilik wajib login')
for url in ['/owner', '/owner/laporan', '/owner/barber', '/owner/barber/baru', '/owner/layanan', '/owner/produk', '/owner/shift']:
    r = anon.get(url)
    cek('anonim ditolak ' + url, r.status_code == 302 and '/login' in r.headers['Location'], r.status_code)
cek('next diteruskan ke login', anon.get('/owner/laporan').headers['Location'].endswith('next=/owner/laporan'))
r = kirim(anon, '/owner/barber/B01/hapus')
cek('POST hapus oleh anonim ditolak & data utuh', r.status_code == 302 and hitung("SELECT COUNT(*) n FROM BARBER WHERE BarberID='B01'") == 1)

print('== Login')
bad = klien('10.0.0.3')
r = kirim(bad, '/login', {'username': 'owner', 'password': 'salah'})
cek('kata sandi salah ditolak', r.status_code == 200 and 'salah' in teks(r) and bad.get('/owner').status_code == 302)
r = kirim(bad, '/login', {'username': 'tidakada', 'password': 'owner123'})
cek('username salah ditolak', r.status_code == 200 and 'salah' in teks(r))
for _ in range(3):
    kirim(bad, '/login', {'username': 'owner', 'password': 'salah'})
r = kirim(bad, '/login', {'username': 'owner', 'password': 'owner123'})
cek('setelah 5 kali gagal, login diblokir sementara (429)', r.status_code == 429, r.status_code)
c = klien('10.0.0.4')
r = kirim(c, '/login', {'username': 'owner', 'password': 'owner123'})
cek('login pemilik berhasil -> /owner', r.status_code == 302 and r.headers['Location'].endswith('/owner'))
r = kirim(klien('10.0.0.5'), '/login', {'username': 'owner', 'password': 'owner123', 'next': '//evil.com'})
cek('open redirect (//evil.com) diabaikan', 'evil' not in r.headers['Location'])
r = kirim(klien('10.0.0.6'), '/login', {'username': 'owner', 'password': 'owner123', 'next': '/owner/laporan'})
cek('next internal dipakai', r.headers['Location'].endswith('/owner/laporan'))
cek('halaman login bisa dibuka', anon.get('/login').status_code == 200 and 'Masuk' in teks(anon.get('/login')))
tmp = masuk('owner', 'owner123', '10.0.0.7')
kirim(tmp, '/logout')
cek('setelah logout area pemilik tertutup lagi', tmp.get('/owner').status_code == 302)

print('== CSRF')
r = anon.post('/kasir/transaksi/T101/hapus')
cek('POST tanpa token ditolak (400) & data utuh', r.status_code == 400 and hitung("SELECT COUNT(*) n FROM SALE WHERE SaleID='T101'") == 1)
r = anon.post('/kasir/transaksi/T101/hapus', data={'_csrf': 'palsu'})
cek('POST token salah ditolak (400)', r.status_code == 400)

print('== Area kasir (admin/barber) wajib login')
URL_KASIR = ['/kasir', '/kasir/transaksi', '/kasir/transaksi/T102', '/kasir/transaksi/baru', '/kasir/transaksi/T102/ubah', '/kasir/jadwal', '/kasir/jadwal?hari=1']
for url in URL_KASIR:
    r = anon.get(url)
    cek('anonim ditolak ' + url, r.status_code == 302 and '/login' in r.headers['Location'], r.status_code)
for url in URL_KASIR:
    cek('akun kasir bisa membuka ' + url, kas.get(url).status_code == 200)
n_awal = hitung('SELECT COUNT(*) n FROM SALE')
r = kirim(anon, '/kasir/transaksi/baru', {'Tanggal': '2026-10-20', 'BarberID': 'B01', 'Bayar': 'Tunai', 'QRISRef': '',
    'svc_id[]': ['S01'], 'svc_qty[]': ['1'], 'svc_price[]': ['30000']})
cek('POST tambah transaksi oleh anonim ditolak, tidak ada data tersimpan', r.status_code == 302 and '/login' in r.headers['Location'] and hitung('SELECT COUNT(*) n FROM SALE') == n_awal)
r = kirim(anon, '/kasir/transaksi/T101/hapus')
cek('POST hapus transaksi oleh anonim ditolak, data utuh', r.status_code == 302 and hitung("SELECT COUNT(*) n FROM SALE WHERE SaleID='T101'") == 1)
cek('akun kasir TIDAK bisa membuka area pemilik', kas.get('/owner').status_code == 302 and kas.get('/owner/barber').status_code == 302 and kas.get('/owner/laporan').status_code == 302)
r = kirim(kas, '/owner/barber/B01/hapus')
cek('akun kasir TIDAK bisa mengubah data master', r.status_code == 302 and hitung("SELECT COUNT(*) n FROM BARBER WHERE BarberID='B01'") == 1)
cek('login kasir diarahkan ke dashboard kasir', kirim(klien('10.0.0.9'), '/login', {'username': 'kasir', 'password': 'kasir123'}).headers['Location'].endswith('/kasir'))
r = kirim(klien('10.0.0.10'), '/login', {'username': 'kasir', 'password': 'kasir123', 'next': '/kasir/transaksi'})
cek('kasir kembali ke halaman tujuan setelah login', r.headers['Location'].endswith('/kasir/transaksi'))
r = kirim(klien('10.0.0.11'), '/login', {'username': 'kasir', 'password': 'kasir123', 'next': '/owner/laporan'})
cek('kasir tidak diarahkan ke tujuan area pemilik', r.headers['Location'].endswith('/kasir'))
t_k = teks(kas.get('/kasir'))
cek('dashboard kasir: tombol tambah transaksi & T124', 'Tambah transaksi' in t_k and 'T124' in t_k)
cek('dashboard kasir tidak menampilkan total pendapatan pemilik', 'Rp2.695.000' not in t_k and 'Total pendapatan' not in t_k)
cek('dashboard kasir tidak memuat menu pemilik', 'Laporan' not in t_k and 'href="/owner' not in t_k)
t_o = teks(owner.get('/owner'))
cek('dashboard pemilik: Rp2.695.000 dan menu laporan', 'Dashboard Pemilik' in t_o and 'Rp2.695.000' in t_o and 'Laporan' in t_o)
cek('pemilik juga bisa membuka area kasir', owner.get('/kasir').status_code == 200 and 'Panel pemilik' in teks(owner.get('/kasir')))
tk = masuk('kasir', 'kasir123', '10.0.0.12')
kirim(tk, '/logout')
cek('setelah logout area kasir tertutup lagi', tk.get('/kasir').status_code == 302)

print('== Isi halaman')
t = teks(kas.get('/kasir/transaksi'))
cek('daftar: T124, T101, total Rp2.695.000', 'T124' in t and 'T101' in t and 'Rp2.695.000' in t)
cek('filter QRIS: 11 baris', teks(kas.get('/kasir/transaksi?bayar=QRIS')).count('lencana qris') == 11)
cek('cari Umbu: 6 transaksi', teks(kas.get('/kasir/transaksi?q=Umbu')).count('<td><a href="/kasir/transaksi/T') == 6)
t = teks(kas.get('/kasir/transaksi/T102'))
cek('detail T102: Bleaching, Pomade, Rp310.000', 'Bleaching' in t and 'Pomade' in t and 'Rp310.000' in t)
cek('jadwal Senin: Angga libur', 'Angga' in teks(kas.get('/kasir/jadwal?hari=1')).split('Libur pada hari')[1].split('Jadwal mingguan')[0])
t = teks(owner.get('/owner/laporan'))
cek('laporan: bulanan 2026-10 Rp2.695.000, Umbu Rp1.150.000', '2026-10' in t and 'Rp2.695.000' in t and 'Rp1.150.000' in t)
cek('laporan batas 500rb: Tian tidak muncul', 'Tian' not in teks(owner.get('/owner/laporan?batas=500000')).split('Barber dengan pendapatan')[1])
cek('404 transaksi tidak ada', kas.get('/kasir/transaksi/T999').status_code == 404)
cek('404 resource master tidak ada', owner.get('/owner/tidakada').status_code == 404)
cek('master: halaman daftar & form terbuka untuk pemilik',
    all(owner.get(u).status_code == 200 for u in ['/owner/barber', '/owner/barber/B01/ubah', '/owner/layanan/baru', '/owner/produk', '/owner/shift/SH1/ubah']))

print('== CRUD transaksi (akun kasir)')
n0 = hitung('SELECT COUNT(*) n FROM SALE')
r = kirim(kas, '/kasir/transaksi/baru', {'Tanggal': '2026-10-19', 'BarberID': 'B02', 'Bayar': 'QRIS', 'QRISRef': 'QR-0012',
    'svc_id[]': ['S01', 'S08'], 'svc_qty[]': ['1', '1'], 'svc_price[]': ['30000', '275000'],
    'prod_id[]': ['P01'], 'prod_qty[]': ['2'], 'prod_price[]': ['60000']})
cek('tambah transaksi -> redirect ke T125', r.status_code == 302 and '/kasir/transaksi/T125' in r.headers['Location'], r.status_code)
cek('SALE +1; 2 layanan & 1 produk tersimpan', hitung('SELECT COUNT(*) n FROM SALE') == n0 + 1 and hitung("SELECT COUNT(*) n FROM SALE_SERVICE WHERE SaleID='T125'") == 2 and hitung("SELECT COUNT(*) n FROM SALE_PRODUCT WHERE SaleID='T125'") == 1)
cek('total T125 Rp425.000', 'Rp425.000' in teks(kas.get('/kasir/transaksi/T125')))
r = kirim(kas, '/kasir/transaksi/T125/ubah', {'Tanggal': '2026-10-19', 'BarberID': 'B02', 'Bayar': 'Tunai', 'QRISRef': '',
    'svc_id[]': ['S01'], 'svc_qty[]': ['2'], 'svc_price[]': ['30000'], 'prod_id[]': [''], 'prod_qty[]': ['1'], 'prod_price[]': ['']})
row = db.fetch_one("SELECT Bayar, QRISRef FROM SALE WHERE SaleID='T125'")
cek('ubah: Tunai, QRISRef NULL, detail diganti', r.status_code == 302 and row['Bayar'] == 'Tunai' and row['QRISRef'] is None and hitung("SELECT COUNT(*) n FROM SALE_SERVICE WHERE SaleID='T125' AND Qty=2") == 1 and hitung("SELECT COUNT(*) n FROM SALE_PRODUCT WHERE SaleID='T125'") == 0)
r = kirim(kas, '/kasir/transaksi/T125/hapus')
cek('hapus: SALE dan detail ikut terhapus (CASCADE), kembali 24', r.status_code == 302 and hitung('SELECT COUNT(*) n FROM SALE') == 24 and hitung("SELECT COUNT(*) n FROM SALE_SERVICE WHERE SaleID='T125'") == 0)

print('== Validasi transaksi (ditolak, tidak ada data tersimpan)')
dasar = {'Tanggal': '2026-10-20', 'BarberID': 'B01', 'Bayar': 'Tunai', 'QRISRef': '',
         'svc_id[]': ['S01'], 'svc_qty[]': ['1'], 'svc_price[]': ['30000'], 'prod_id[]': [''], 'prod_qty[]': ['1'], 'prod_price[]': ['']}


def tolak(nama, **ubah):
    d = dict(dasar)
    d.update(ubah)
    r = kirim(kas, '/kasir/transaksi/baru', d)
    t = teks(r)
    cek(nama, r.status_code == 200 and 'alert error' in t and hitung('SELECT COUNT(*) n FROM SALE') == 24, r.status_code)
    return t


cek('  pesan R4', 'minimal memuat satu' in tolak('tanpa item (R4)', **{'svc_id[]': [''], 'prod_id[]': ['']}))
cek('  pesan R3', 'rujukan bukti' in tolak('QRIS tanpa bukti (R3)', Bayar='QRIS'))
cek('  pesan R5', 'hanya boleh sekali' in tolak('item ganda (R5)', **{'svc_id[]': ['S01', 'S01'], 'svc_qty[]': ['1', '1'], 'svc_price[]': ['30000', '30000']}))
tolak('qty nol', **{'svc_qty[]': ['0']})
tolak('qty negatif', **{'svc_qty[]': ['-2']})
tolak('harga negatif', **{'svc_price[]': ['-100']})
tolak('harga bukan angka', **{'svc_price[]': ['abc']})
tolak('tanggal salah', Tanggal='bukan-tanggal')
tolak('metode bayar salah', Bayar='Kredit')
tolak('barber kosong', BarberID='')
tolak('barber tidak ada (FK)', BarberID='B99')
tolak('layanan tidak ada (FK)', **{'svc_id[]': ['S99']})
cek('  tidak ada sisa detail S99 setelah rollback', hitung("SELECT COUNT(*) n FROM SALE_SERVICE WHERE ServiceID='S99'") == 0)

print('== CRUD data master (pemilik)')
r = kirim(owner, '/owner/barber/baru', {'BarberID': 'B07', 'BarberName': 'Rizky', 'MonthlySalary': '3500000'})
cek('tambah barber B07', r.status_code == 302 and hitung("SELECT COUNT(*) n FROM BARBER WHERE BarberID='B07'") == 1)
r = kirim(owner, '/owner/barber/baru', {'BarberID': 'B07', 'BarberName': 'Kembar', 'MonthlySalary': '1'})
cek('PK ganda ditolak', r.status_code == 200 and 'ID sudah dipakai' in teks(r))
r = kirim(owner, '/owner/barber/B07/ubah', {'BarberID': 'XXX', 'BarberName': 'Rizky Pratama', 'MonthlySalary': '4000000'})
row = db.fetch_one("SELECT BarberName, MonthlySalary FROM BARBER WHERE BarberID='B07'")
cek('ubah barber (ID tidak berubah)', r.status_code == 302 and row['BarberName'] == 'Rizky Pratama' and int(row['MonthlySalary']) == 4000000 and hitung("SELECT COUNT(*) n FROM BARBER WHERE BarberID='XXX'") == 0)
cek('gaji negatif ditolak', kirim(owner, '/owner/barber/baru', {'BarberID': 'B08', 'BarberName': 'Minus', 'MonthlySalary': '-5'}).status_code == 200 and hitung("SELECT COUNT(*) n FROM BARBER WHERE BarberID='B08'") == 0)
r = kirim(owner, '/owner/barber/baru', {'BarberID': '', 'BarberName': '', 'MonthlySalary': ''})
cek('kolom wajib kosong ditolak', r.status_code == 200 and teks(r).count('wajib diisi') >= 3)
r = kirim(owner, '/owner/barber/B01/hapus', follow_redirects=True)
cek('hapus barber yang punya transaksi ditolak (RESTRICT)', 'masih dipakai' in teks(r) and hitung("SELECT COUNT(*) n FROM BARBER WHERE BarberID='B01'") == 1)
r = kirim(owner, '/owner/barber/B07/hapus')
cek('hapus barber tanpa transaksi berhasil', r.status_code == 302 and hitung("SELECT COUNT(*) n FROM BARBER WHERE BarberID='B07'") == 0)

cek('tambah layanan S11', kirim(owner, '/owner/layanan/baru', {'ServiceID': 'S11', 'ServiceName': 'Creambath', 'ServiceGroup': 'Lainnya', 'MinPrice': '60000', 'MaxPrice': '80000'}).status_code == 302)
r = kirim(owner, '/owner/layanan/baru', {'ServiceID': 'S12', 'ServiceName': 'Salah', 'ServiceGroup': 'Lainnya', 'MinPrice': '90000', 'MaxPrice': '80000'})
cek('Min > Max ditolak', r.status_code == 200 and 'tidak boleh melebihi' in teks(r))
cek('kelompok layanan di luar pilihan ditolak', kirim(owner, '/owner/layanan/baru', {'ServiceID': 'S13', 'ServiceName': 'X', 'ServiceGroup': 'Ngawur', 'MinPrice': '1', 'MaxPrice': '2'}).status_code == 200 and hitung("SELECT COUNT(*) n FROM SERVICE WHERE ServiceID='S13'") == 0)
cek('hapus layanan yang dipakai ditolak', 'masih dipakai' in teks(kirim(owner, '/owner/layanan/S08/hapus', follow_redirects=True)))
kirim(owner, '/owner/layanan/S11/hapus')
cek('layanan S11 dihapus', hitung("SELECT COUNT(*) n FROM SERVICE WHERE ServiceID='S11'") == 0)

cek('tambah produk P04', kirim(owner, '/owner/produk/baru', {'ProductID': 'P04', 'ProductName': 'Wax', 'ListPrice': '55000', 'Stock': '8'}).status_code == 302)
cek('stok negatif ditolak', kirim(owner, '/owner/produk/baru', {'ProductID': 'P05', 'ProductName': 'Bad', 'ListPrice': '1000', 'Stock': '-3'}).status_code == 200 and hitung("SELECT COUNT(*) n FROM PRODUCT WHERE ProductID='P05'") == 0)
cek('stok desimal ditolak', kirim(owner, '/owner/produk/baru', {'ProductID': 'P06', 'ProductName': 'Bad', 'ListPrice': '1000', 'Stock': '1.5'}).status_code == 200)
kirim(owner, '/owner/produk/P04/hapus')

cek('tambah shift SH3', kirim(owner, '/owner/shift/baru', {'ShiftID': 'SH3', 'ShiftName': 'Shift 12-23', 'StartTime': '12:00', 'EndTime': '23:00'}).status_code == 302)
t = teks(owner.get('/owner/shift'))
cek('shift tampil jam benar', '12:00' in t and '23:00' in t and '09:00' in t)
cek('form ubah shift memuat jam 09:00', 'value="09:00"' in teks(owner.get('/owner/shift/SH1/ubah')))
cek('jam tidak valid ditolak', kirim(owner, '/owner/shift/baru', {'ShiftID': 'SH4', 'ShiftName': 'Salah', 'StartTime': '25:99x', 'EndTime': '23:00'}).status_code == 200 and hitung("SELECT COUNT(*) n FROM SHIFT WHERE ShiftID='SH4'") == 0)
cek('hapus shift yang dipakai jadwal ditolak', 'masih dipakai' in teks(kirim(owner, '/owner/shift/SH1/hapus', follow_redirects=True)))
kirim(owner, '/owner/shift/SH3/hapus')

print('== Keadaan akhir database')
cek('SALE=24, SALE_SERVICE=28, SALE_PRODUCT=6', hitung('SELECT COUNT(*) n FROM SALE') == 24 and hitung('SELECT COUNT(*) n FROM SALE_SERVICE') == 28 and hitung('SELECT COUNT(*) n FROM SALE_PRODUCT') == 6)
cek('BARBER=6, SERVICE=10, PRODUCT=3, SHIFT=2', hitung('SELECT COUNT(*) n FROM BARBER') == 6 and hitung('SELECT COUNT(*) n FROM SERVICE') == 10 and hitung('SELECT COUNT(*) n FROM PRODUCT') == 3 and hitung('SELECT COUNT(*) n FROM SHIFT') == 2)
print('\nRINGKASAN: %d lulus, %d gagal' % (ok, fail))
sys.exit(1 if fail else 0)
