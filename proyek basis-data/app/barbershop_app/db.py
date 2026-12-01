"""Lapisan akses database (PyMySQL)."""
import pymysql
from pymysql.cursors import DictCursor

import config


def get_conn():
    return pymysql.connect(
        host=config.DB_HOST,
        port=config.DB_PORT,
        user=config.DB_USER,
        password=config.DB_PASSWORD,
        database=config.DB_NAME,
        charset="utf8mb4",
        cursorclass=DictCursor,
        autocommit=False,
    )


def fetch_all(sql, args=None):
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, args)
            return cur.fetchall()
    finally:
        conn.close()


def fetch_one(sql, args=None):
    rows = fetch_all(sql, args)
    return rows[0] if rows else None


def execute(sql, args=None):
    """Jalankan satu perintah (INSERT/UPDATE/DELETE) lalu commit."""
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, args)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


class Transaction:
    """Beberapa perintah dalam satu transaksi database (commit atau rollback)."""

    def __enter__(self):
        self.conn = get_conn()
        self.cur = self.conn.cursor()
        return self.cur

    def __exit__(self, exc_type, exc, tb):
        try:
            if exc_type:
                self.conn.rollback()
            else:
                self.conn.commit()
        finally:
            self.cur.close()
            self.conn.close()
        return False


def pesan_error(e):
    """Ubah error MySQL menjadi pesan yang mudah dipahami pengguna."""
    kode = e.args[0] if e.args else 0
    if kode == 1062:
        return "ID sudah dipakai. Gunakan ID yang berbeda."
    if kode == 1451:
        return ("Data tidak dapat dihapus karena masih dipakai oleh data lain "
                "(foreign key).")
    if kode == 1452:
        return "Data rujukan (foreign key) tidak ditemukan."
    if kode in (3819, 4025):
        return "Data melanggar aturan constraint (CHECK) pada database."
    if kode in (1048, 1292, 1366, 1265, 1264):
        return "Format atau nilai data tidak valid."
    return "Terjadi kesalahan database: %s" % (e.args[1] if len(e.args) > 1 else e)
