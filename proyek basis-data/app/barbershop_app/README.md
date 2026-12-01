# Aplikasi Web Junior Barbershop

Aplikasi sederhana (Flask + HTML/CSS/JavaScript) yang terhubung ke database MySQL
`barber_junior` (8 tabel, 3NF). Dibuat untuk Tahap 6 proyek Basis Data.

## Tiga area aplikasi
| Area | Alamat | Siapa | Login | Isi |
|---|---|---|---|---|
| Publik | `/` | Pelanggan | Tidak perlu | Layanan dan harga, produk dan ketersediaan, jam buka, barber yang bertugas per hari. Hanya baca; tidak ada data internal (gaji, transaksi, pendapatan) |
| Kasir | `/kasir` | Admin / barber | **Wajib login** (akun kasir) | Dashboard operasional, transaksi (tampil, cari, **tambah, ubah, hapus**), jadwal kerja |
| Pemilik | `/owner` | Pemilik | **Wajib login** | Dashboard pendapatan, laporan, dan kelola data barber (termasuk gaji), layanan, produk, shift |

Pelanggan tetap anonim (R1): halaman publik tidak menyimpan data pelanggan apa pun.

## Login
- Pemilik: username `owner`, kata sandi awal `owner123`.
- Kasir (admin/barber): username `kasir`, kata sandi awal `kasir123`. Akun kasir hanya bisa membuka area `/kasir`; area pemilik tertutup baginya.
- **Ganti kata sandi awal sebelum dipakai.** Jalankan `python buat_hash.py`, lalu salin hasilnya ke `OWNER_PASSWORD_HASH` (atau `KASIR_PASSWORD_HASH`) di `config.py`. Ganti juga `SECRET_KEY`.
- Kata sandi disimpan sebagai hash di `config.py`, bukan di database, sehingga rancangan tetap delapan tabel sesuai ERD.
- Keamanan yang diterapkan: sesi login, token CSRF pada semua form POST, pemblokiran sementara setelah 5 kali salah login, dan pengalihan `next` hanya ke alamat internal.

## Fitur
| Menu | Fungsi |
|---|---|
| Dashboard Pemilik | Ringkasan, pendapatan 7 hari terakhir, 5 layanan terlaris, barber bertugas hari ini |
| Laporan | Pendapatan harian/bulanan/per metode bayar, layanan dan produk terlaris, pendapatan per barber (HAVING) |
| Barber, Layanan, Produk, Shift | **Tambah, ubah, hapus**, dan cari data master |
| Transaksi | Tampil, cari/filter, **tambah, ubah, hapus** transaksi beserta layanan dan produknya |
| Jadwal | Barber bertugas dan libur per hari, serta jadwal mingguan |

## Aturan bisnis yang diterapkan di aplikasi
- R3: transaksi QRIS wajib punya rujukan bukti; transaksi tunai tidak boleh.
- R4: setiap transaksi memuat minimal satu layanan atau produk (divalidasi aplikasi, dalam satu transaksi database).
- R5: satu layanan/produk hanya sekali per transaksi; tambahan unit menaikkan Qty.
- R12: Qty bilangan bulat positif, harga tidak negatif.
- Hapus data master yang masih dipakai transaksi ditolak (FOREIGN KEY RESTRICT); hapus transaksi ikut menghapus detailnya (ON DELETE CASCADE).

## Cara menjalankan
1. Pasang **Python 3.10+** (python.org; centang "Add Python to PATH").
2. Pastikan database sudah dibuat: jalankan `project_database.sql` di MySQL Workbench.
3. Buka terminal di folder ini, lalu:
   ```
   python -m venv venv
   venv\Scripts\activate          (Windows)   |   source venv/bin/activate   (Mac/Linux)
   pip install -r requirements.txt
   ```
4. Buka `config.py` dan isi `DB_PASSWORD` dengan password MySQL-mu (atau set environment variable `DB_PASSWORD`).
5. Jalankan:
   ```
   python app.py
   ```
6. Buka **http://127.0.0.1:5000** di browser (halaman pelanggan). Staf masuk lewat tombol **Masuk staf**, atau langsung ke `/login`.

## Struktur folder
```
app.py            route, validasi, dan query SQL
db.py             koneksi dan akses database (PyMySQL)
config.py         koneksi database dan akun login (hash kata sandi)
buat_hash.py      membuat hash kata sandi baru
templates/        halaman HTML (Jinja2)
static/css/       style.css
static/js/        app.js (baris item dinamis, konfirmasi hapus, pencarian)
tests/            uji otomatis (python tests/uji_aplikasi.py)
```

## Masalah umum
- *Access denied for user 'root'* : password di `config.py` salah.
- *Unknown database 'barber_junior'* : jalankan dulu `project_database.sql`.
- *'cryptography' package is required* : jalankan `pip install cryptography`.
- *Lupa kata sandi pemilik*: buat hash baru dengan `python buat_hash.py` dan tempel ke `config.py`.
- *Token keamanan tidak valid*: muat ulang halaman (sesi habis atau cookie dihapus).
- *Can't connect to MySQL server* : MySQL belum berjalan, atau port berbeda (ubah `DB_PORT`).
