"""Aplikasi web Junior Barbershop (Flask + MySQL).

Fitur: koneksi database, tampil data, tambah, ubah, hapus, dan laporan
(query analitis) untuk delapan tabel pada database barber_junior.
"""
import hmac
import re
import secrets
import time
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from functools import wraps

import pymysql
from flask import (Flask, abort, flash, redirect, render_template, request,
                   session, url_for)
from werkzeug.security import check_password_hash

import config
import db

app = Flask(__name__)
app.secret_key = config.SECRET_KEY
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")

HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]

# Total tiap transaksi = jumlah (Qty x PriceCharged) layanan + produk
SALE_TOTAL = """(SELECT SaleID, SUM(Qty * PriceCharged) AS total
                 FROM (SELECT SaleID, Qty, PriceCharged FROM SALE_SERVICE
                       UNION ALL
                       SELECT SaleID, Qty, PriceCharged FROM SALE_PRODUCT) AS d
                 GROUP BY SaleID)"""


# ---------------------------------------------------------------- filter Jinja
@app.template_filter("rupiah")
def rupiah(nilai):
    if nilai is None:
        return "-"
    return "Rp" + "{:,.0f}".format(nilai).replace(",", ".")


@app.template_filter("tgl")
def tgl(nilai):
    if isinstance(nilai, (date, datetime)):
        return nilai.strftime("%d-%m-%Y")
    return nilai or "-"


@app.template_filter("jam")
def jam(nilai):
    if isinstance(nilai, timedelta):
        total = int(nilai.total_seconds())
        return "%02d:%02d" % (total // 3600, (total % 3600) // 60)
    return str(nilai)[:5] if nilai else "-"


@app.template_filter("nama_hari")
def nama_hari(n):
    return HARI[int(n) - 1]


@app.errorhandler(pymysql.err.OperationalError)
def koneksi_gagal(e):
    return render_template(
        "error.html",
        pesan="Tidak dapat terhubung ke database. Periksa config.py dan pastikan "
              "MySQL berjalan. Detail: %s" % (e.args[1] if len(e.args) > 1 else e),
    ), 500



# ------------------------------------------------- keamanan: login dan CSRF
def csrf_token():
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_hex(16)
    return session["_csrf"]


app.jinja_env.globals["csrf_token"] = csrf_token


@app.before_request
def periksa_csrf():
    """Semua permintaan POST wajib membawa token CSRF dari sesi yang sama."""
    if request.method == "POST":
        kirim = request.form.get("_csrf", "")
        asli = session.get("_csrf", "")
        if not asli or not hmac.compare_digest(kirim, asli):
            abort(400, "Token keamanan tidak valid. Muat ulang halaman lalu coba lagi.")


def aman_tujuan(url):
    """Hanya izinkan pengalihan ke path internal (cegah open redirect)."""
    if url and url.startswith("/") and not url.startswith("//") and "\\" not in url:
        return url
    return ""


def butuh_owner(f):
    @wraps(f)
    def bungkus(*args, **kwargs):
        if session.get("role") != "owner":
            flash("Area pemilik. Silakan login terlebih dahulu.", "error")
            return redirect(url_for("login", next=request.full_path.rstrip("?")))
        return f(*args, **kwargs)
    return bungkus


def butuh_kasir(f):
    @wraps(f)
    def bungkus(*args, **kwargs):
        if session.get("role") not in ("owner", "kasir"):
            flash("Silakan login terlebih dahulu.", "error")
            return redirect(url_for("login", next=request.full_path.rstrip("?")))
        return f(*args, **kwargs)
    return bungkus


@app.context_processor
def konteks():
    path = request.path
    if path.startswith("/owner"):
        area = "owner"
    elif path.startswith("/kasir"):
        area = "kasir"
    else:
        area = "publik"
    return dict(area=area, role=session.get("role"), user=session.get("user"))


@app.errorhandler(400)
def permintaan_salah(e):
    return render_template("error.html", pesan=e.description), 400


@app.errorhandler(404)
def tidak_ditemukan(e):
    return render_template("error.html", pesan="Halaman atau data tidak ditemukan."), 404


GAGAL_LOGIN = {}  # alamat -> daftar waktu percobaan gagal


def terlalu_banyak_gagal(alamat):
    sekarang = time.time()
    daftar = [t for t in GAGAL_LOGIN.get(alamat, []) if sekarang - t < 300]
    GAGAL_LOGIN[alamat] = daftar
    return len(daftar) >= 5


def cek_kredensial(username, sandi):
    if username == config.OWNER_USERNAME and check_password_hash(config.OWNER_PASSWORD_HASH, sandi):
        return "owner"
    if username == config.KASIR_USERNAME and check_password_hash(config.KASIR_PASSWORD_HASH, sandi):
        return "kasir"
    return None


@app.route("/login", methods=["GET", "POST"])
def login():
    tujuan = aman_tujuan(request.values.get("next", ""))
    if request.method == "POST":
        alamat = request.remote_addr or "?"
        if terlalu_banyak_gagal(alamat):
            flash("Terlalu banyak percobaan gagal. Coba lagi dalam 5 menit.", "error")
            return render_template("login.html", tujuan=tujuan), 429
        username = request.form.get("username", "").strip()
        role = cek_kredensial(username, request.form.get("password", ""))
        if role:
            session.clear()           # cegah session fixation
            session["role"] = role
            session["user"] = username
            GAGAL_LOGIN.pop(alamat, None)
            if role == "owner":
                return redirect(tujuan or url_for("dashboard"))
            kasir_ok = tujuan.startswith("/kasir")
            return redirect(tujuan if kasir_ok else url_for("kasir_dashboard"))
        GAGAL_LOGIN.setdefault(alamat, []).append(time.time())
        flash("Username atau kata sandi salah.", "error")
    return render_template("login.html", tujuan=tujuan)


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("Anda sudah keluar.", "sukses")
    return redirect(url_for("beranda"))


# ------------------------------------------------- area publik (pelanggan)
def barber_bertugas(hari):
    return db.fetch_all(
        """SELECT b.BarberName, sh.ShiftName, sh.StartTime, sh.EndTime
           FROM WORK_SCHEDULE w
           JOIN BARBER b ON b.BarberID = w.BarberID
           JOIN SHIFT sh ON sh.ShiftID = w.ShiftID
           WHERE w.DayOfWeek = %s
           ORDER BY sh.StartTime, b.BarberName""", (hari,))


def barber_libur(hari):
    return db.fetch_all(
        """SELECT b.BarberName FROM BARBER b
           LEFT JOIN WORK_SCHEDULE w ON w.BarberID = b.BarberID AND w.DayOfWeek = %s
           WHERE w.BarberID IS NULL ORDER BY b.BarberName""", (hari,))


def baca_hari(nilai):
    try:
        h = int(nilai)
    except (TypeError, ValueError):
        return date.today().isoweekday()
    return h if 1 <= h <= 7 else date.today().isoweekday()


@app.route("/")
def beranda():
    """Halaman informasi untuk pelanggan: hanya baca, tanpa data internal."""
    hari = baca_hari(request.args.get("hari"))
    layanan = db.fetch_all(
        "SELECT ServiceGroup, ServiceName, MinPrice, MaxPrice FROM SERVICE ORDER BY ServiceID")
    kelompok = {}
    for r in layanan:
        kelompok.setdefault(r["ServiceGroup"], []).append(r)
    produk = db.fetch_all(
        "SELECT ProductName, ListPrice, Stock > 0 AS tersedia FROM PRODUCT ORDER BY ProductID")
    jam_buka = db.fetch_one("SELECT MIN(StartTime) AS mulai, MAX(EndTime) AS selesai FROM SHIFT")
    return render_template("publik.html", kelompok=kelompok, produk=produk,
                           jam_buka=jam_buka, hari=hari, HARI=HARI,
                           bertugas=barber_bertugas(hari), libur=barber_libur(hari),
                           hari_ini=date.today().isoweekday())


# ------------------------------------------------- area kasir (admin/barber)
@app.route("/kasir")
@butuh_kasir
def kasir_dashboard():
    hari_ini = date.today()
    ringkas = db.fetch_one(
        """SELECT (SELECT COUNT(*) FROM SALE WHERE Tanggal = %s) AS hari_ini,
                  (SELECT COUNT(*) FROM SALE) AS semua""", (hari_ini,))
    terakhir = db.fetch_all(
        """SELECT s.SaleID, s.Tanggal, b.BarberName, s.Bayar, COALESCE(t.total, 0) AS total
           FROM SALE s JOIN BARBER b ON b.BarberID = s.BarberID
           LEFT JOIN %s AS t ON t.SaleID = s.SaleID
           ORDER BY s.Tanggal DESC, s.SaleID DESC LIMIT 10""" % SALE_TOTAL)
    return render_template("kasir_dashboard.html", ringkas=ringkas, terakhir=terakhir,
                           bertugas=barber_bertugas(hari_ini.isoweekday()),
                           hari_ini=hari_ini, nama_hari=HARI[hari_ini.isoweekday() - 1])


# ----------------------------------------------------- area pemilik: dashboard
@app.route("/owner")
@butuh_owner
def dashboard():
    ringkas = db.fetch_one(
        """SELECT (SELECT COUNT(*) FROM SALE) AS n_sale,
                  (SELECT COUNT(*) FROM BARBER) AS n_barber,
                  (SELECT COUNT(*) FROM SERVICE) AS n_service,
                  (SELECT COUNT(*) FROM PRODUCT) AS n_product,
                  (SELECT COALESCE(SUM(total), 0) FROM %s AS t) AS pendapatan"""
        % SALE_TOTAL)
    harian = db.fetch_all(
        """SELECT s.Tanggal, COUNT(*) AS jumlah_transaksi, SUM(t.total) AS pendapatan
           FROM SALE s JOIN %s AS t ON t.SaleID = s.SaleID
           GROUP BY s.Tanggal ORDER BY s.Tanggal DESC LIMIT 7""" % SALE_TOTAL)
    terlaris = db.fetch_all(
        """SELECT v.ServiceName, COALESCE(SUM(ss.Qty), 0) AS jumlah
           FROM SERVICE v LEFT JOIN SALE_SERVICE ss ON ss.ServiceID = v.ServiceID
           GROUP BY v.ServiceID, v.ServiceName
           ORDER BY jumlah DESC, v.ServiceName LIMIT 5""")
    hari_ini = date.today()
    bertugas = barber_bertugas(hari_ini.isoweekday())
    return render_template("dashboard.html", ringkas=ringkas, harian=harian,
                           terlaris=terlaris, bertugas=bertugas,
                           hari_ini=hari_ini, nama_hari=HARI[hari_ini.isoweekday() - 1])


# ------------------------------------------------------------------ transaksi
def daftar_pilihan():
    return dict(
        barbers=db.fetch_all("SELECT BarberID, BarberName FROM BARBER ORDER BY BarberName"),
        services=db.fetch_all(
            "SELECT ServiceID, ServiceName, MinPrice, MaxPrice FROM SERVICE ORDER BY ServiceID"),
        products=db.fetch_all(
            "SELECT ProductID, ProductName, ListPrice FROM PRODUCT ORDER BY ProductID"),
    )


def sale_id_berikutnya():
    row = db.fetch_one(
        """SELECT MAX(CAST(SUBSTRING(SaleID, 2) AS UNSIGNED)) AS maks
           FROM SALE WHERE SaleID REGEXP '^T[0-9]+$'""")
    return "T%d" % ((row["maks"] or 100) + 1)


@app.route("/kasir/transaksi")
@butuh_kasir
def transaksi_list():
    q = request.args.get("q", "").strip()
    bayar = request.args.get("bayar", "")
    dari = request.args.get("dari", "")
    sampai = request.args.get("sampai", "")
    sql = """SELECT s.SaleID, s.Tanggal, b.BarberName, s.Bayar, s.QRISRef,
                    COALESCE(t.total, 0) AS total
             FROM SALE s
             JOIN BARBER b ON b.BarberID = s.BarberID
             LEFT JOIN %s AS t ON t.SaleID = s.SaleID
             WHERE 1 = 1""" % SALE_TOTAL
    args = []
    if q:
        sql += " AND (s.SaleID LIKE %s OR b.BarberName LIKE %s)"
        args += ["%" + q + "%", "%" + q + "%"]
    if bayar in ("Tunai", "QRIS"):
        sql += " AND s.Bayar = %s"
        args.append(bayar)
    if dari:
        sql += " AND s.Tanggal >= %s"
        args.append(dari)
    if sampai:
        sql += " AND s.Tanggal <= %s"
        args.append(sampai)
    sql += " ORDER BY s.Tanggal DESC, s.SaleID DESC"
    rows = db.fetch_all(sql, args)
    return render_template("transaksi_list.html", rows=rows, q=q, bayar=bayar,
                           dari=dari, sampai=sampai,
                           jumlah_total=sum(r["total"] for r in rows))


@app.route("/kasir/transaksi/<sale_id>")
@butuh_kasir
def transaksi_detail(sale_id):
    sale = db.fetch_one(
        """SELECT s.*, b.BarberName FROM SALE s
           JOIN BARBER b ON b.BarberID = s.BarberID WHERE s.SaleID = %s""", (sale_id,))
    if not sale:
        abort(404)
    layanan = db.fetch_all(
        """SELECT v.ServiceID, v.ServiceName, ss.Qty, ss.PriceCharged,
                  ss.Qty * ss.PriceCharged AS nilai
           FROM SALE_SERVICE ss JOIN SERVICE v ON v.ServiceID = ss.ServiceID
           WHERE ss.SaleID = %s ORDER BY v.ServiceID""", (sale_id,))
    produk = db.fetch_all(
        """SELECT p.ProductID, p.ProductName, sp.Qty, sp.PriceCharged,
                  sp.Qty * sp.PriceCharged AS nilai
           FROM SALE_PRODUCT sp JOIN PRODUCT p ON p.ProductID = sp.ProductID
           WHERE sp.SaleID = %s ORDER BY p.ProductID""", (sale_id,))
    total = sum(r["nilai"] for r in layanan) + sum(r["nilai"] for r in produk)
    return render_template("transaksi_detail.html", sale=sale, layanan=layanan,
                           produk=produk, total=total)


def baca_baris(form, awalan):
    """Baca baris layanan/produk dari form. Kembalikan (baris, daftar_error)."""
    ids = form.getlist(awalan + "_id[]")
    qtys = form.getlist(awalan + "_qty[]")
    prices = form.getlist(awalan + "_price[]")
    baris, errors, dipakai = [], [], set()
    for no, (item, qty, price) in enumerate(zip(ids, qtys, prices), start=1):
        if not item:
            continue
        label = "%s baris %d" % ("Layanan" if awalan == "svc" else "Produk", no)
        try:
            qty_i = int(qty)
            if qty_i <= 0:
                raise ValueError
        except ValueError:
            errors.append("%s: jumlah harus bilangan bulat positif." % label)
            continue
        try:
            price_d = Decimal(price)
            if price_d < 0:
                raise InvalidOperation
        except (InvalidOperation, ValueError):
            errors.append("%s: harga harus angka tidak negatif." % label)
            continue
        if item in dipakai:
            errors.append("%s: item yang sama hanya boleh sekali per transaksi (R5); "
                          "naikkan jumlahnya." % label)
            continue
        dipakai.add(item)
        baris.append((item, qty_i, price_d))
    return baris, errors


def baca_form_transaksi(form):
    errors = []
    tanggal = form.get("Tanggal", "").strip()
    barber = form.get("BarberID", "").strip()
    bayar = form.get("Bayar", "").strip()
    qris = form.get("QRISRef", "").strip() or None
    try:
        datetime.strptime(tanggal, "%Y-%m-%d")
    except ValueError:
        errors.append("Tanggal tidak valid.")
    if not barber:
        errors.append("Barber wajib dipilih.")
    if bayar not in ("Tunai", "QRIS"):
        errors.append("Metode bayar harus Tunai atau QRIS.")
    if bayar == "QRIS" and not qris:
        errors.append("Transaksi QRIS wajib memiliki rujukan bukti (R3).")
    if bayar == "Tunai":
        qris = None
    layanan, e1 = baca_baris(form, "svc")
    produk, e2 = baca_baris(form, "prod")
    errors += e1 + e2
    if not layanan and not produk and not (e1 or e2):
        errors.append("Transaksi minimal memuat satu layanan atau produk (R4).")
    return dict(Tanggal=tanggal, BarberID=barber, Bayar=bayar, QRISRef=qris,
                layanan=layanan, produk=produk), errors


def tulis_detail(cur, sale_id, data):
    if data["layanan"]:
        cur.executemany(
            "INSERT INTO SALE_SERVICE (SaleID, ServiceID, Qty, PriceCharged) "
            "VALUES (%s, %s, %s, %s)",
            [(sale_id, i, q, p) for i, q, p in data["layanan"]])
    if data["produk"]:
        cur.executemany(
            "INSERT INTO SALE_PRODUCT (SaleID, ProductID, Qty, PriceCharged) "
            "VALUES (%s, %s, %s, %s)",
            [(sale_id, i, q, p) for i, q, p in data["produk"]])


def form_dari_data(data, sale_id=None):
    return dict(SaleID=sale_id, Tanggal=data["Tanggal"], BarberID=data["BarberID"],
                Bayar=data["Bayar"], QRISRef=data["QRISRef"] or "",
                layanan=[dict(id=i, qty=q, price=p) for i, q, p in data["layanan"]],
                produk=[dict(id=i, qty=q, price=p) for i, q, p in data["produk"]])


@app.route("/kasir/transaksi/baru", methods=["GET", "POST"])
@butuh_kasir
def transaksi_baru():
    if request.method == "POST":
        data, errors = baca_form_transaksi(request.form)
        if not errors:
            sale_id = sale_id_berikutnya()
            try:
                with db.Transaction() as cur:
                    cur.execute(
                        "INSERT INTO SALE (SaleID, Tanggal, BarberID, Bayar, QRISRef) "
                        "VALUES (%s, %s, %s, %s, %s)",
                        (sale_id, data["Tanggal"], data["BarberID"], data["Bayar"],
                         data["QRISRef"]))
                    tulis_detail(cur, sale_id, data)
                flash("Transaksi %s berhasil ditambahkan." % sale_id, "sukses")
                return redirect(url_for("transaksi_detail", sale_id=sale_id))
            except pymysql.MySQLError as e:
                errors.append(db.pesan_error(e))
        for e in errors:
            flash(e, "error")
        form = form_dari_data(data)
    else:
        form = dict(SaleID=None, Tanggal=date.today().isoformat(), BarberID="",
                    Bayar="Tunai", QRISRef="", layanan=[], produk=[])
    return render_template("transaksi_form.html", form=form, judul="Tambah Transaksi",
                           **daftar_pilihan())


@app.route("/kasir/transaksi/<sale_id>/ubah", methods=["GET", "POST"])
@butuh_kasir
def transaksi_ubah(sale_id):
    sale = db.fetch_one("SELECT * FROM SALE WHERE SaleID = %s", (sale_id,))
    if not sale:
        abort(404)
    if request.method == "POST":
        data, errors = baca_form_transaksi(request.form)
        if not errors:
            try:
                with db.Transaction() as cur:
                    cur.execute(
                        "UPDATE SALE SET Tanggal = %s, BarberID = %s, Bayar = %s, "
                        "QRISRef = %s WHERE SaleID = %s",
                        (data["Tanggal"], data["BarberID"], data["Bayar"],
                         data["QRISRef"], sale_id))
                    cur.execute("DELETE FROM SALE_SERVICE WHERE SaleID = %s", (sale_id,))
                    cur.execute("DELETE FROM SALE_PRODUCT WHERE SaleID = %s", (sale_id,))
                    tulis_detail(cur, sale_id, data)
                flash("Transaksi %s berhasil diubah." % sale_id, "sukses")
                return redirect(url_for("transaksi_detail", sale_id=sale_id))
            except pymysql.MySQLError as e:
                errors.append(db.pesan_error(e))
        for e in errors:
            flash(e, "error")
        form = form_dari_data(data, sale_id)
    else:
        layanan = db.fetch_all(
            "SELECT ServiceID AS id, Qty AS qty, PriceCharged AS price "
            "FROM SALE_SERVICE WHERE SaleID = %s ORDER BY ServiceID", (sale_id,))
        produk = db.fetch_all(
            "SELECT ProductID AS id, Qty AS qty, PriceCharged AS price "
            "FROM SALE_PRODUCT WHERE SaleID = %s ORDER BY ProductID", (sale_id,))
        form = dict(SaleID=sale_id, Tanggal=sale["Tanggal"].isoformat(),
                    BarberID=sale["BarberID"], Bayar=sale["Bayar"],
                    QRISRef=sale["QRISRef"] or "", layanan=layanan, produk=produk)
    return render_template("transaksi_form.html", form=form,
                           judul="Ubah Transaksi %s" % sale_id, **daftar_pilihan())


@app.route("/kasir/transaksi/<sale_id>/hapus", methods=["POST"])
@butuh_kasir
def transaksi_hapus(sale_id):
    try:
        db.execute("DELETE FROM SALE WHERE SaleID = %s", (sale_id,))
        flash("Transaksi %s dihapus beserta detailnya." % sale_id, "sukses")
    except pymysql.MySQLError as e:
        flash(db.pesan_error(e), "error")
    return redirect(url_for("transaksi_list"))


# ----------------------------------------------------- CRUD tabel master
KELOMPOK_LAYANAN = ["Potong rambut", "Warna rambut", "Lainnya"]

RESOURCE = {
    "barber": dict(
        tabel="BARBER", pk="BarberID", judul="Barber", urut="BarberID",
        fields=[
            dict(nama="BarberID", label="ID Barber", tipe="text", maks=10),
            dict(nama="BarberName", label="Nama", tipe="text", maks=100),
            dict(nama="MonthlySalary", label="Gaji bulanan (Rp)", tipe="number"),
        ]),
    "layanan": dict(
        tabel="SERVICE", pk="ServiceID", judul="Layanan", urut="ServiceID",
        fields=[
            dict(nama="ServiceID", label="ID Layanan", tipe="text", maks=10),
            dict(nama="ServiceName", label="Nama layanan", tipe="text", maks=100),
            dict(nama="ServiceGroup", label="Kelompok", tipe="select",
                 pilihan=KELOMPOK_LAYANAN),
            dict(nama="MinPrice", label="Harga minimum (Rp)", tipe="number"),
            dict(nama="MaxPrice", label="Harga maksimum (Rp)", tipe="number"),
        ]),
    "produk": dict(
        tabel="PRODUCT", pk="ProductID", judul="Produk", urut="ProductID",
        fields=[
            dict(nama="ProductID", label="ID Produk", tipe="text", maks=10),
            dict(nama="ProductName", label="Nama produk", tipe="text", maks=100),
            dict(nama="ListPrice", label="Harga daftar (Rp)", tipe="number"),
            dict(nama="Stock", label="Stok", tipe="int"),
        ]),
    "shift": dict(
        tabel="SHIFT", pk="ShiftID", judul="Shift", urut="StartTime",
        fields=[
            dict(nama="ShiftID", label="ID Shift", tipe="text", maks=10),
            dict(nama="ShiftName", label="Nama shift", tipe="text", maks=50),
            dict(nama="StartTime", label="Jam mulai", tipe="time"),
            dict(nama="EndTime", label="Jam selesai", tipe="time"),
        ]),
}


def ambil_resource(kunci):
    cfg = RESOURCE.get(kunci)
    if not cfg:
        abort(404)
    return cfg


def validasi_resource(cfg, form):
    """Validasi input form tabel master. Kembalikan (nilai, error)."""
    nilai, errors = {}, []
    for f in cfg["fields"]:
        mentah = form.get(f["nama"], "").strip()
        if mentah == "":
            errors.append("%s wajib diisi." % f["label"])
            continue
        try:
            if f["tipe"] == "number":
                v = Decimal(mentah)
                if v < 0:
                    raise InvalidOperation
            elif f["tipe"] == "int":
                v = int(mentah)
                if v < 0:
                    raise ValueError
            elif f["tipe"] == "time":
                if not re.fullmatch(r"\d{2}:\d{2}(:\d{2})?", mentah):
                    raise ValueError
                v = mentah if len(mentah) == 8 else mentah + ":00"
            elif f["tipe"] == "select":
                if mentah not in f["pilihan"]:
                    raise ValueError
                v = mentah
            else:
                if len(mentah) > f.get("maks", 255):
                    errors.append("%s maksimal %d karakter." % (f["label"], f["maks"]))
                    continue
                v = mentah
        except (InvalidOperation, ValueError):
            errors.append("%s tidak valid." % f["label"])
            continue
        nilai[f["nama"]] = v
    if cfg["tabel"] == "SERVICE" and "MinPrice" in nilai and "MaxPrice" in nilai:
        if nilai["MinPrice"] > nilai["MaxPrice"]:
            errors.append("Harga minimum tidak boleh melebihi harga maksimum.")
    return nilai, errors


@app.route("/owner/<kunci>")
@butuh_owner
def master_list(kunci):
    if kunci not in RESOURCE:
        abort(404)
    cfg = RESOURCE[kunci]
    rows = db.fetch_all("SELECT * FROM %s ORDER BY %s" % (cfg["tabel"], cfg["urut"]))
    return render_template("master_list.html", cfg=cfg, kunci=kunci, rows=rows)


@app.route("/owner/<kunci>/baru", methods=["GET", "POST"])
@butuh_owner
def master_baru(kunci):
    if kunci not in RESOURCE:
        abort(404)
    cfg = RESOURCE[kunci]
    nilai = {}
    if request.method == "POST":
        nilai, errors = validasi_resource(cfg, request.form)
        if not errors:
            kolom = [f["nama"] for f in cfg["fields"]]
            try:
                db.execute(
                    "INSERT INTO %s (%s) VALUES (%s)" % (
                        cfg["tabel"], ", ".join(kolom), ", ".join(["%s"] * len(kolom))),
                    [nilai[k] for k in kolom])
                flash("%s berhasil ditambahkan." % cfg["judul"], "sukses")
                return redirect(url_for("master_list", kunci=kunci))
            except pymysql.MySQLError as e:
                errors.append(db.pesan_error(e))
        for e in errors:
            flash(e, "error")
        nilai = {k: request.form.get(k, "") for k in (f["nama"] for f in cfg["fields"])}
    return render_template("master_form.html", cfg=cfg, kunci=kunci, nilai=nilai,
                           mode="baru", judul="Tambah " + cfg["judul"])


@app.route("/owner/<kunci>/<pk>/ubah", methods=["GET", "POST"])
@butuh_owner
def master_ubah(kunci, pk):
    if kunci not in RESOURCE:
        abort(404)
    cfg = RESOURCE[kunci]
    baris = db.fetch_one("SELECT * FROM %s WHERE %s = %%s" % (cfg["tabel"], cfg["pk"]), (pk,))
    if not baris:
        abort(404)
    if request.method == "POST":
        form = {f["nama"]: request.form.get(f["nama"], "") for f in cfg["fields"]}
        form[cfg["pk"]] = pk  # ID tidak boleh diubah
        nilai, errors = validasi_resource(cfg, form)
        if not errors:
            kolom = [f["nama"] for f in cfg["fields"] if f["nama"] != cfg["pk"]]
            try:
                db.execute(
                    "UPDATE %s SET %s WHERE %s = %%s" % (
                        cfg["tabel"], ", ".join("%s = %%s" % k for k in kolom), cfg["pk"]),
                    [nilai[k] for k in kolom] + [pk])
                flash("%s berhasil diubah." % cfg["judul"], "sukses")
                return redirect(url_for("master_list", kunci=kunci))
            except pymysql.MySQLError as e:
                errors.append(db.pesan_error(e))
        for e in errors:
            flash(e, "error")
        tampil = form
    else:
        tampil = {k: (jam(v) if isinstance(v, timedelta) else v) for k, v in baris.items()}
    return render_template("master_form.html", cfg=cfg, kunci=kunci, nilai=tampil,
                           mode="ubah", judul="Ubah %s %s" % (cfg["judul"], pk))


@app.route("/owner/<kunci>/<pk>/hapus", methods=["POST"])
@butuh_owner
def master_hapus(kunci, pk):
    if kunci not in RESOURCE:
        abort(404)
    cfg = RESOURCE[kunci]
    try:
        db.execute("DELETE FROM %s WHERE %s = %%s" % (cfg["tabel"], cfg["pk"]), (pk,))
        flash("%s %s dihapus." % (cfg["judul"], pk), "sukses")
    except pymysql.MySQLError as e:
        flash(db.pesan_error(e), "error")
    return redirect(url_for("master_list", kunci=kunci))


# --------------------------------------------------------------------- jadwal
@app.route("/kasir/jadwal")
@butuh_kasir
def jadwal():
    hari = baca_hari(request.args.get("hari"))
    sel = db.fetch_all(
        """SELECT b.BarberID, b.BarberName, w.DayOfWeek, w.ShiftID
           FROM BARBER b LEFT JOIN WORK_SCHEDULE w ON w.BarberID = b.BarberID
           ORDER BY b.BarberID""")
    matriks = {}
    for r in sel:
        baris = matriks.setdefault(r["BarberID"], dict(nama=r["BarberName"], hari={}))
        if r["DayOfWeek"]:
            baris["hari"][r["DayOfWeek"]] = r["ShiftID"]
    return render_template("jadwal.html", hari=hari, bertugas=barber_bertugas(hari),
                           libur=barber_libur(hari), matriks=list(matriks.values()), HARI=HARI)


# -------------------------------------------------------------------- laporan
@app.route("/owner/laporan")
@butuh_owner
def laporan():
    try:
        batas = Decimal(request.args.get("batas", "400000") or "0")
    except InvalidOperation:
        batas = Decimal("400000")
    harian = db.fetch_all(
        """SELECT s.Tanggal, COUNT(*) AS jumlah_transaksi, SUM(t.total) AS pendapatan
           FROM SALE s JOIN %s AS t ON t.SaleID = s.SaleID
           GROUP BY s.Tanggal ORDER BY s.Tanggal""" % SALE_TOTAL)
    bulanan = db.fetch_all(
        """SELECT DATE_FORMAT(s.Tanggal, '%%Y-%%m') AS bulan, COUNT(*) AS jumlah_transaksi,
                  SUM(t.total) AS pendapatan, AVG(t.total) AS rata_rata,
                  MIN(t.total) AS terkecil, MAX(t.total) AS terbesar
           FROM SALE s JOIN %s AS t ON t.SaleID = s.SaleID
           GROUP BY DATE_FORMAT(s.Tanggal, '%%Y-%%m') ORDER BY bulan""" % SALE_TOTAL)
    metode = db.fetch_all(
        """SELECT s.Bayar, COUNT(*) AS jumlah_transaksi, SUM(t.total) AS pendapatan
           FROM SALE s JOIN %s AS t ON t.SaleID = s.SaleID GROUP BY s.Bayar""" % SALE_TOTAL)
    layanan = db.fetch_all(
        """SELECT v.ServiceName, COALESCE(SUM(ss.Qty), 0) AS jumlah
           FROM SERVICE v LEFT JOIN SALE_SERVICE ss ON ss.ServiceID = v.ServiceID
           GROUP BY v.ServiceID, v.ServiceName ORDER BY jumlah DESC, v.ServiceName""")
    produk = db.fetch_all(
        """SELECT p.ProductName, COALESCE(SUM(sp.Qty), 0) AS terjual, p.Stock
           FROM PRODUCT p LEFT JOIN SALE_PRODUCT sp ON sp.ProductID = p.ProductID
           GROUP BY p.ProductID, p.ProductName, p.Stock ORDER BY terjual DESC""")
    barber = db.fetch_all(
        """SELECT b.BarberName, COUNT(*) AS jumlah_transaksi, SUM(t.total) AS pendapatan
           FROM SALE s JOIN BARBER b ON b.BarberID = s.BarberID
           JOIN %s AS t ON t.SaleID = s.SaleID
           GROUP BY b.BarberID, b.BarberName
           HAVING SUM(t.total) > %%s ORDER BY pendapatan DESC""" % SALE_TOTAL, (batas,))
    return render_template("laporan.html", harian=harian, bulanan=bulanan, metode=metode,
                           layanan=layanan, produk=produk, barber=barber, batas=batas)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
