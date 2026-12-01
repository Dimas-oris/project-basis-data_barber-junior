"""Konfigurasi koneksi database.

Ubah nilai di bawah sesuai MySQL di komputermu, atau isi lewat environment
variable (DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME).
"""
import os

DB_HOST = os.environ.get("DB_HOST", "127.0.0.1")
DB_PORT = int(os.environ.get("DB_PORT", "3306"))
DB_USER = os.environ.get("DB_USER", "root")
DB_PASSWORD = os.environ.get("DB_PASSWORD", "123456")
DB_NAME = os.environ.get("DB_NAME", "barber_junior")

SECRET_KEY = os.environ.get("SECRET_KEY", "ganti-dengan-kunci-rahasia")


# ---------------------------------------------------------------- Login
# Pemilik wajib login untuk membuka area /owner. Kata sandi disimpan sebagai
# hash. Buat hash baru dengan:  python buat_hash.py
OWNER_USERNAME = os.environ.get("OWNER_USERNAME", "owner")
OWNER_PASSWORD_HASH = os.environ.get("OWNER_PASSWORD_HASH", "scrypt:32768:8:1$mA4TAfmcDsw67Y33$826e8e0df6183a33e3706134de37720dbcd217a7b515fb1299bad135599f023dc7cbb89ec54993d618e7b5448d5f1421e600ff5dc6c138c7a0f679d3c7e0454a")   # kata sandi awal: owner123

# Akun admin/barber (area /kasir). Area kasir juga wajib login.
KASIR_USERNAME = os.environ.get("KASIR_USERNAME", "kasir")
KASIR_PASSWORD_HASH = os.environ.get("KASIR_PASSWORD_HASH", "scrypt:32768:8:1$ralWDQnBeOHkolt0$90be845de8225ec089123167397ad64b62e3779f611f49169674500ad17fe31a9911bf012ea3aaaf5b133fc4260325cfdf99d1a334d34d67576b0a84c5c814e2")   # kata sandi awal: kasir123
