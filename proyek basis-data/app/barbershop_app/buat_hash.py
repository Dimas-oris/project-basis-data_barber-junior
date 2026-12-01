"""Membuat hash kata sandi untuk config.py.

Jalankan:  python buat_hash.py
Salin hasilnya ke OWNER_PASSWORD_HASH atau KASIR_PASSWORD_HASH di config.py.
"""
import getpass
from werkzeug.security import generate_password_hash

sandi = getpass.getpass("Kata sandi baru: ")
ulang = getpass.getpass("Ulangi kata sandi: ")
if sandi != ulang or len(sandi) < 6:
    raise SystemExit("Kata sandi tidak sama atau kurang dari 6 karakter.")
print(generate_password_hash(sandi))
