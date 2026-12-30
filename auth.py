"""
auth.py — Akun, kata sandi, kode pemulihan, dan sesi MyGPA.

Modul ini sengaja tidak bergantung pada Streamlit supaya mudah diuji.
Penyimpanan default memakai SQLite melalui ``SQLiteAuthStore`` (tabel
``akun``, ``sesi``, ``rahasia_auth``). Halaman hanya memanggil fungsi
publik di bagian bawah modul ini (``buat_akun``, ``verifikasi_login``,
``reset_password``, dan seterusnya), sehingga penyimpanan bisa diganti
(misalnya Supabase) dengan membuat kelas ``PenyimpananAuth`` baru tanpa
mengubah halaman.

Keamanan:
- Password dan kode pemulihan hanya disimpan sebagai hash ``scrypt``
  dengan salt acak per akun.
- Salah password 5 kali berturut-turut mengunci akun 5 menit. Hitungan
  disimpan di database, bukan hanya di session_state.
- Satu NIM/username hanya boleh memiliki satu akun.
- Kode undangan dosen dibaca dari ``st.secrets["KODE_UNDANGAN_DOSEN"]``
  atau environment variable dengan nama yang sama; tidak ada kode bawaan.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import math
import os
import re
import secrets
import sqlite3
import time
from abc import ABC, abstractmethod
from datetime import datetime, timedelta, timezone
from pathlib import Path

import db as _db

# ---------------------------------------------------------------------------
# KONSTANTA (mudah diubah)
# ---------------------------------------------------------------------------
PERAN_MAHASISWA = "Mahasiswa"
PERAN_DOSEN = "Dosen"
PERAN_TAMU = "Tamu"
PERAN_VALID = (PERAN_MAHASISWA, PERAN_DOSEN)

# Pola NIM: satu huruf diikuti 9 angka (contoh L300260046).
POLA_NIM = r"^[A-Za-z]\d{9}$"
CONTOH_NIM = "L300260046"
# Username dosen: huruf kecil, angka, titik, garis bawah, 4–30 karakter.
POLA_USERNAME = r"^[a-z0-9._]{4,30}$"

MIN_PANJANG_PASSWORD = 8
MAKS_GAGAL_LOGIN = 5
DURASI_KUNCI_MENIT = 5
LAMA_SESI_HARI = 7
NAMA_COOKIE_SESI = "mygpa_sesi"

# Parameter scrypt (memory-hard, salt acak 16 byte per akun).
_SCRYPT_N = 2**14
_SCRYPT_R = 8
_SCRYPT_P = 1
_SCRYPT_DKLEN = 32

_ALFABET_KODE = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
_POLA_KODE_TAMU = re.compile(r"^[a-f0-9]{12,32}$")

PESAN_LOGIN_GAGAL_MAHASISWA = "NIM atau password salah"
PESAN_LOGIN_GAGAL_DOSEN = "Username atau password salah"
# Alias lama supaya kode/pengujian lama tetap bisa membaca konstanta.
PESAN_LOGIN_GAGAL = PESAN_LOGIN_GAGAL_MAHASISWA
PESAN_BELUM_TERDAFTAR_MAHASISWA = (
    "NIM belum terdaftar. Silakan daftar dahulu di tab Daftar Akun."
)
PESAN_BELUM_TERDAFTAR_DOSEN = (
    "Username belum terdaftar. Silakan daftar dahulu di tab Daftar Akun."
)
PESAN_AJAKAN_DAFTAR = "Belum punya akun? Daftar di tab Daftar Akun."
PESAN_JEDA_BELUM_TERDAFTAR = (
    "Terlalu banyak percobaan masuk. Coba lagi dalam {detik} detik."
)

MAKS_PERCOBAAN_BELUM_TERDAFTAR = 5
JEDA_BELUM_TERDAFTAR_DETIK = 30

# Pengaturan tampilan pesan akun yang belum terdaftar (satu konstanta).
# True  : tampilkan pesan khusus "belum terdaftar" sesuai peran.
# False : semua kegagalan kredensial memakai pesan peran + ajakan daftar.
TAMPILKAN_PESAN_BELUM_TERDAFTAR = True

PESAN_DOSEN_NONAKTIF = (
    "Pendaftaran akun dosen wali belum diaktifkan oleh pengelola aplikasi. "
    "Hubungi pengelola untuk mendapatkan kode undangan."
)
PESAN_KONFIGURASI_UNDANGAN_GALAT = (
    "Konfigurasi kode undangan dosen wali tidak dapat dibaca karena galat "
    "pembacaan. Hubungi pengelola aplikasi."
)
PESAN_KODE_UNDANGAN_SALAH = "Kode undangan salah."
PESAN_PASSWORD_LEMAH = (
    "Password minimal 8 karakter dan harus mengandung huruf dan angka."
)


# ---------------------------------------------------------------------------
# HELPER MURNI (validasi & normalisasi)
# ---------------------------------------------------------------------------
def normalisasi_peran(peran: str) -> str | None:
    """Mengembalikan nama peran baku atau None bila tidak dikenal."""
    teks = str(peran or "").strip().lower()
    if teks == "mahasiswa":
        return PERAN_MAHASISWA
    if teks == "dosen":
        return PERAN_DOSEN
    return None


def label_peran(peran: str) -> str:
    """Label peran untuk tampilan (Dosen internal ditampilkan Dosen Wali)."""
    baku = normalisasi_peran(peran)
    if baku == PERAN_DOSEN:
        return "Dosen Wali"
    if baku == PERAN_MAHASISWA:
        return PERAN_MAHASISWA
    teks = str(peran or "").strip().lower()
    if teks in ("tamu", "guest"):
        return PERAN_TAMU
    return str(peran or "")


def pesan_login_gagal(peran: str, jenis: str = "kredensial_salah") -> str:
    """Pesan gagal masuk sesuai peran dan pengaturan konstanta.

    jenis: 'kredensial_salah' | 'akun_belum_terdaftar'.
    """
    peran_baku = normalisasi_peran(peran)
    if peran_baku == PERAN_DOSEN:
        dasar = PESAN_LOGIN_GAGAL_DOSEN
        belum = PESAN_BELUM_TERDAFTAR_DOSEN
    else:
        dasar = PESAN_LOGIN_GAGAL_MAHASISWA
        belum = PESAN_BELUM_TERDAFTAR_MAHASISWA
    if not TAMPILKAN_PESAN_BELUM_TERDAFTAR:
        return f"{dasar} {PESAN_AJAKAN_DAFTAR}"
    if jenis == "akun_belum_terdaftar":
        return belum
    return dasar


def normalisasi_id(peran: str, id_user: str) -> str:
    """NIM huruf besar; username dosen huruf kecil."""
    teks = str(id_user or "").strip()
    if normalisasi_peran(peran) == PERAN_DOSEN:
        return teks.lower()
    return teks.upper()


# ---------------------------------------------------------------------------
# PEMBATASAN RINGAN PERCOBAAN KE AKUN YANG BELUM TERDAFTAR (per sesi)
# ---------------------------------------------------------------------------
KUNCI_PERCOBAAN_BELUM_TERDAFTAR = "auth_percobaan_belum_terdaftar"


def kunci_percobaan_belum_terdaftar(peran: str, id_user: str) -> str:
    peran_baku = normalisasi_peran(peran) or str(peran or "").strip()
    return f"{peran_baku}:{normalisasi_id(peran, id_user)}"


def sisa_jeda_belum_terdaftar(catatan: dict, peran: str, id_user: str,
                              sekarang: float | None = None) -> int:
    """Sisa detik jeda; 0 bila tidak sedang dijeda."""
    if not isinstance(catatan, dict):
        return 0
    now = time.time() if sekarang is None else float(sekarang)
    data = catatan.get(kunci_percobaan_belum_terdaftar(peran, id_user))
    if not isinstance(data, dict):
        return 0
    sampai = float(data.get("sampai") or 0)
    if sampai > now:
        return int(math.ceil(sampai - now))
    return 0


def catat_percobaan_belum_terdaftar(catatan: dict, peran: str, id_user: str,
                                    sekarang: float | None = None) -> dict:
    """Mencatat satu percobaan ke akun yang belum terdaftar.

    Setelah MAKS_PERCOBAAN_BELUM_TERDAFTAR percobaan beruntun dari sesi yang
    sama, percobaan berikutnya dijeda selama JEDA_BELUM_TERDAFTAR_DETIK.
    """
    if not isinstance(catatan, dict):
        catatan = {}
    now = time.time() if sekarang is None else float(sekarang)
    kunci = kunci_percobaan_belum_terdaftar(peran, id_user)
    data = catatan.get(kunci) if isinstance(catatan.get(kunci), dict) else {}
    sampai = float(data.get("sampai") or 0)
    if sampai and sampai <= now:
        data = {}
    jumlah = int(data.get("jumlah") or 0) + 1
    if jumlah >= MAKS_PERCOBAAN_BELUM_TERDAFTAR:
        sampai_baru = now + JEDA_BELUM_TERDAFTAR_DETIK
        catatan[kunci] = {"jumlah": jumlah, "sampai": sampai_baru}
        # Percobaan ke-5 masih menampilkan pesan belum terdaftar; percobaan
        # berikutnya baru dijeda oleh sisa_jeda_belum_terdaftar().
        return {
            "jumlah": jumlah,
            "dijeda": False,
            "sisa_detik": int(JEDA_BELUM_TERDAFTAR_DETIK),
        }
    catatan[kunci] = {"jumlah": jumlah, "sampai": 0}
    return {"jumlah": jumlah, "dijeda": False, "sisa_detik": 0}


def hapus_percobaan_belum_terdaftar(catatan: dict, peran: str,
                                    id_user: str) -> None:
    if isinstance(catatan, dict):
        catatan.pop(kunci_percobaan_belum_terdaftar(peran, id_user), None)


def pesan_jeda_belum_terdaftar(sisa_detik: int) -> str:
    detik = max(1, int(sisa_detik))
    return PESAN_JEDA_BELUM_TERDAFTAR.format(detik=detik)


def validasi_nim(nim: str) -> dict:
    """Memeriksa format NIM. Mengembalikan dict valid/kosong/pesan."""
    teks = str(nim or "").strip().upper()
    if not teks:
        return {"valid": False, "kosong": True, "pesan": ""}
    if re.fullmatch(POLA_NIM, teks, flags=re.IGNORECASE):
        return {"valid": True, "kosong": False, "pesan": "NIM valid"}
    return {
        "valid": False,
        "kosong": False,
        "pesan": f"Format NIM: 1 huruf + 9 angka, contoh {CONTOH_NIM}.",
    }


def validasi_username(username: str) -> dict:
    """Memeriksa username dosen (4–30 karakter: a-z, 0-9, titik, garis bawah)."""
    teks = str(username or "").strip().lower()
    if not teks:
        return {"valid": False, "kosong": True, "pesan": ""}
    if re.fullmatch(POLA_USERNAME, teks):
        return {"valid": True, "kosong": False, "pesan": "Username valid"}
    return {
        "valid": False,
        "kosong": False,
        "pesan": "Username 4–30 karakter: huruf kecil, angka, titik, garis bawah.",
    }


def aturan_password(password: str) -> dict:
    """Aturan minimal password: 8 karakter, mengandung huruf dan angka."""
    pw = str(password or "")
    panjang_cukup = len(pw) >= MIN_PANJANG_PASSWORD
    ada_huruf = bool(re.search(r"[A-Za-z]", pw))
    ada_angka = bool(re.search(r"\d", pw))
    return {
        "panjang_cukup": panjang_cukup,
        "ada_huruf": ada_huruf,
        "ada_angka": ada_angka,
        "memenuhi": bool(panjang_cukup and ada_huruf and ada_angka),
    }


def kekuatan_password(password: str) -> dict:
    """Meter kekuatan password: Lemah / Cukup / Kuat.

    Minimal memenuhi aturan (8 karakter + huruf + angka) agar tidak Lemah.
    """
    pw = str(password or "")
    if not pw:
        return {
            "level": "", "skor": 0, "memenuhi": False,
            "panjang_cukup": False, "ada_huruf": False, "ada_angka": False,
            "pesan": "",
        }
    aturan = aturan_password(pw)
    if not aturan["memenuhi"]:
        return {
            "level": "Lemah", "skor": 1, "memenuhi": False,
            **aturan, "pesan": PESAN_PASSWORD_LEMAH,
        }
    ada_kecil = bool(re.search(r"[a-z]", pw))
    ada_besar = bool(re.search(r"[A-Z]", pw))
    ada_simbol = bool(re.search(r"[^A-Za-z0-9]", pw))
    kuat = (
        len(pw) >= 12
        and ada_kecil
        and ada_besar
        and (aturan["ada_angka"] or ada_simbol)
    )
    if kuat:
        return {
            "level": "Kuat", "skor": 3, "memenuhi": True,
            **aturan, "pesan": "Password kuat.",
        }
    return {
        "level": "Cukup", "skor": 2, "memenuhi": True,
        **aturan, "pesan": "Password sudah memenuhi syarat minimal.",
    }


# ---------------------------------------------------------------------------
# HASH PASSWORD & KODE PEMULIHAN (scrypt + salt acak)
# ---------------------------------------------------------------------------
def _hash_scrypt(rahasia: str) -> str:
    salt = secrets.token_bytes(16)
    kunci = hashlib.scrypt(
        str(rahasia).encode("utf-8"), salt=salt,
        n=_SCRYPT_N, r=_SCRYPT_R, p=_SCRYPT_P, dklen=_SCRYPT_DKLEN,
    )
    return f"scrypt${_SCRYPT_N}${_SCRYPT_R}${_SCRYPT_P}${salt.hex()}${kunci.hex()}"


def _periksa_scrypt(rahasia: str, tersimpan: str) -> bool:
    try:
        bagian = str(tersimpan or "").split("$")
        if len(bagian) != 6 or bagian[0] != "scrypt":
            return False
        n, r, p = int(bagian[1]), int(bagian[2]), int(bagian[3])
        salt = bytes.fromhex(bagian[4])
        harapan = bytes.fromhex(bagian[5])
        kunci = hashlib.scrypt(
            str(rahasia).encode("utf-8"), salt=salt,
            n=n, r=r, p=p, dklen=len(harapan),
        )
        return hmac.compare_digest(kunci, harapan)
    except (ValueError, TypeError):
        return False


def hash_password(password: str) -> str:
    """Hash password dengan scrypt + salt acak (tidak pernah teks asli)."""
    return _hash_scrypt(str(password or ""))


def periksa_password(password: str, hash_tersimpan: str) -> bool:
    """Memeriksa password terhadap hash scrypt tersimpan."""
    return _periksa_scrypt(str(password or ""), hash_tersimpan)


def buat_kode_pemulihan() -> str:
    """Kode pemulihan acak: 4 kelompok 4 karakter, contoh ABCD-EFGH-JKLM-NPQR."""
    kelompok = [
        "".join(secrets.choice(_ALFABET_KODE) for _ in range(4))
        for _ in range(4)
    ]
    return "-".join(kelompok)


def normalisasi_kode_pemulihan(kode: str) -> str:
    """Menghapus spasi/tanda hubung dan mengkapitalkan kode pemulihan."""
    return re.sub(r"[\s-]+", "", str(kode or "")).upper()


def hash_kode_pemulihan(kode: str) -> str:
    """Hash kode pemulihan (disimpan dalam bentuk hash, bukan teks asli)."""
    return _hash_scrypt(normalisasi_kode_pemulihan(kode))


def periksa_kode_pemulihan(kode: str, hash_tersimpan: str) -> bool:
    return _periksa_scrypt(normalisasi_kode_pemulihan(kode), hash_tersimpan)


# ---------------------------------------------------------------------------
# KODE UNDANGAN DOSEN WALI (tanpa nilai bawaan di kode program)
# ---------------------------------------------------------------------------
KUNCI_UNDANGAN_DOSEN = "KODE_UNDANGAN_DOSEN"


def _status_secret_streamlit(nama: str) -> dict:
    """Membaca satu nilai dari st.secrets dengan status yang jelas.

    Mengembalikan dict status:
      'ok'       -> kunci ada dan berisi
      'tidak_ada'-> berkas secrets tidak ada atau kuncinya tidak ada
      'galat'    -> terjadi galat pembacaan lain (mis. berkas rusak)
    Nilai rahasia hanya diletakkan di field 'nilai' untuk dipakai internal
    dan tidak pernah dicetak/dicatat.
    """
    try:
        import streamlit as st
    except Exception as exc:  # pragma: no cover - bergantung lingkungan
        return {"status": "galat", "nilai": "",
                "galat": type(exc).__name__}

    try:
        secrets_obj = st.secrets
    except Exception as exc:
        return {"status": "galat", "nilai": "",
                "galat": type(exc).__name__}

    try:
        mentah = secrets_obj[nama]
    except KeyError:
        return {"status": "tidak_ada", "nilai": ""}
    except Exception as exc:
        error_id = str(getattr(exc, "error_id", "") or "")
        # StreamlitSecretNotFoundError turunan FileNotFoundError. Hanya
        # kondisi berkas/kunci tidak ada yang dianggap 'tidak_ada'.
        if error_id in ("no-secrets-found", "missing-key", "key-not-found"):
            return {"status": "tidak_ada", "nilai": ""}
        if isinstance(exc, FileNotFoundError) and not error_id:
            return {"status": "tidak_ada", "nilai": ""}
        return {"status": "galat", "nilai": "",
                "galat": type(exc).__name__}

    if mentah is None:
        return {"status": "tidak_ada", "nilai": ""}
    nilai = str(mentah).strip()
    if not nilai:
        return {"status": "tidak_ada", "nilai": ""}
    return {"status": "ok", "nilai": nilai}


def _secret_streamlit(nama: str) -> str:
    """Membaca satu nilai dari st.secrets ('' bila tidak ada/galat)."""
    return _status_secret_streamlit(nama).get("nilai", "")


def status_kode_undangan_dosen() -> dict:
    """Status KODE_UNDANGAN_DOSEN dari st.secrets atau environment variable.

    Mengembalikan dict dengan 'status' ('ok'|'tidak_ada'|'galat') dan
    'nilai' (hanya untuk internal). Nilai kode tidak pernah dicetak.
    """
    hasil_secret = _status_secret_streamlit(KUNCI_UNDANGAN_DOSEN)
    if hasil_secret.get("status") == "ok" and hasil_secret.get("nilai"):
        return {"status": "ok", "nilai": hasil_secret["nilai"]}

    nilai_env = str(os.environ.get(KUNCI_UNDANGAN_DOSEN) or "").strip()
    if nilai_env:
        return {"status": "ok", "nilai": nilai_env}

    if hasil_secret.get("status") == "galat":
        return {"status": "galat", "nilai": ""}
    return {"status": "tidak_ada", "nilai": ""}


def kode_undangan_dosen() -> str:
    """Membaca KODE_UNDANGAN_DOSEN dari st.secrets atau environment variable."""
    return str(status_kode_undangan_dosen().get("nilai") or "")


def pendaftaran_dosen_dibuka() -> bool:
    """True bila kode undangan dosen wali sudah dikonfigurasi dengan benar."""
    return status_kode_undangan_dosen().get("status") == "ok"


# ---------------------------------------------------------------------------
# PENYIMPANAN (antarmuka bisa diganti ke Supabase/DB lain)
# ---------------------------------------------------------------------------
class PenyimpananAuth(ABC):
    """Antarmuka penyimpanan akun & sesi.

    Implementasi baru cukup mengimplementasikan method di bawah ini;
    halaman dan fungsi publik auth.py tidak perlu diubah.
    """

    @abstractmethod
    def siapkan(self) -> None: ...

    @abstractmethod
    def ambil_akun(self, peran: str, id_user: str) -> dict | None: ...

    @abstractmethod
    def tambah_akun(self, peran: str, id_user: str, nama: str,
                    password_hash: str, kode_pemulihan_hash: str,
                    waktu: str) -> bool: ...

    @abstractmethod
    def perbarui_gagal(self, peran: str, id_user: str, gagal_login: int,
                       terkunci_sampai: str | None) -> None: ...

    @abstractmethod
    def reset_gagal(self, peran: str, id_user: str) -> None: ...

    @abstractmethod
    def perbarui_password(self, peran: str, id_user: str, password_hash: str,
                          kode_pemulihan_hash: str) -> None: ...

    @abstractmethod
    def simpan_sesi(self, token_hash: str, peran: str, id_user: str,
                    kedaluwarsa: str, dibuat_pada: str) -> None: ...

    @abstractmethod
    def ambil_sesi(self, token_hash: str) -> dict | None: ...

    @abstractmethod
    def hapus_sesi(self, token_hash: str) -> None: ...

    @abstractmethod
    def hapus_sesi_akun(self, peran: str, id_user: str) -> None: ...

    @abstractmethod
    def ambil_kunci_rahasia(self) -> str: ...

    @abstractmethod
    def perbarui_nama(self, peran: str, id_user: str, nama: str) -> None: ...

    @abstractmethod
    def daftar_sesi(self, peran: str, id_user: str) -> list[dict]: ...

    @abstractmethod
    def hapus_akun(self, peran: str, id_user: str) -> None: ...


class SQLiteAuthStore(PenyimpananAuth):
    """Penyimpanan SQLite untuk akun, sesi, dan kunci sesi.

    Path default mengikuti ``db.DB_PATH`` (bukan path data pengguna yang
    sedang aktif) sehingga tabel akun selalu terpisah dari tabel nilai.
    """

    def __init__(self, db_path: str | os.PathLike | None = None):
        self.db_path = Path(db_path) if db_path else None

    def _path(self) -> Path:
        # Selalu database utama (akun tidak ikut berpindah ke DB data akun).
        return self.db_path if self.db_path is not None else _db.path_utama()

    def _koneksi(self) -> sqlite3.Connection:
        path = self._path()
        path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(path), timeout=10)
        conn.row_factory = sqlite3.Row
        return conn

    def siapkan(self) -> None:
        with self._koneksi() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS akun (
                    peran               TEXT NOT NULL,
                    id_user             TEXT NOT NULL,
                    nama                TEXT NOT NULL DEFAULT '',
                    password_hash       TEXT NOT NULL,
                    kode_pemulihan_hash TEXT NOT NULL,
                    gagal_login         INTEGER NOT NULL DEFAULT 0,
                    terkunci_sampai     TEXT,
                    dibuat_pada         TEXT NOT NULL DEFAULT '',
                    diperbarui_pada     TEXT NOT NULL DEFAULT '',
                    PRIMARY KEY (peran, id_user)
                );
                CREATE TABLE IF NOT EXISTS sesi (
                    token_hash   TEXT PRIMARY KEY,
                    peran        TEXT NOT NULL,
                    id_user      TEXT NOT NULL,
                    kedaluwarsa  TEXT NOT NULL,
                    dibuat_pada  TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS rahasia_auth (
                    nama  TEXT PRIMARY KEY,
                    nilai TEXT NOT NULL
                );
                """
            )

    def ambil_akun(self, peran: str, id_user: str) -> dict | None:
        self.siapkan()
        with self._koneksi() as conn:
            row = conn.execute(
                "SELECT peran, id_user, nama, password_hash, "
                "kode_pemulihan_hash, gagal_login, terkunci_sampai "
                "FROM akun WHERE peran = ? AND id_user = ?",
                (peran, id_user),
            ).fetchone()
        return dict(row) if row else None

    def tambah_akun(self, peran: str, id_user: str, nama: str,
                    password_hash: str, kode_pemulihan_hash: str,
                    waktu: str) -> bool:
        self.siapkan()
        try:
            with self._koneksi() as conn:
                conn.execute(
                    "INSERT INTO akun (peran, id_user, nama, password_hash, "
                    "kode_pemulihan_hash, gagal_login, terkunci_sampai, "
                    "dibuat_pada, diperbarui_pada) "
                    "VALUES (?, ?, ?, ?, ?, 0, NULL, ?, ?)",
                    (peran, id_user, nama, password_hash,
                     kode_pemulihan_hash, waktu, waktu),
                )
            return True
        except sqlite3.IntegrityError:
            return False

    def perbarui_gagal(self, peran: str, id_user: str, gagal_login: int,
                       terkunci_sampai: str | None) -> None:
        self.siapkan()
        with self._koneksi() as conn:
            conn.execute(
                "UPDATE akun SET gagal_login = ?, terkunci_sampai = ?, "
                "diperbarui_pada = ? WHERE peran = ? AND id_user = ?",
                (int(gagal_login), terkunci_sampai,
                 datetime.now(timezone.utc).isoformat(),
                 peran, id_user),
            )

    def reset_gagal(self, peran: str, id_user: str) -> None:
        self.siapkan()
        with self._koneksi() as conn:
            conn.execute(
                "UPDATE akun SET gagal_login = 0, terkunci_sampai = NULL "
                "WHERE peran = ? AND id_user = ?",
                (peran, id_user),
            )

    def perbarui_password(self, peran: str, id_user: str, password_hash: str,
                          kode_pemulihan_hash: str) -> None:
        self.siapkan()
        with self._koneksi() as conn:
            conn.execute(
                "UPDATE akun SET password_hash = ?, kode_pemulihan_hash = ?, "
                "gagal_login = 0, terkunci_sampai = NULL, diperbarui_pada = ? "
                "WHERE peran = ? AND id_user = ?",
                (password_hash, kode_pemulihan_hash,
                 datetime.now(timezone.utc).isoformat(), peran, id_user),
            )
            conn.execute(
                "DELETE FROM sesi WHERE peran = ? AND id_user = ?",
                (peran, id_user),
            )

    def simpan_sesi(self, token_hash: str, peran: str, id_user: str,
                    kedaluwarsa: str, dibuat_pada: str) -> None:
        self.siapkan()
        with self._koneksi() as conn:
            conn.execute("DELETE FROM sesi WHERE kedaluwarsa <= ?",
                         (dibuat_pada,))
            conn.execute(
                "INSERT OR REPLACE INTO sesi (token_hash, peran, id_user, "
                "kedaluwarsa, dibuat_pada) VALUES (?, ?, ?, ?, ?)",
                (token_hash, peran, id_user, kedaluwarsa, dibuat_pada),
            )

    def ambil_sesi(self, token_hash: str) -> dict | None:
        self.siapkan()
        with self._koneksi() as conn:
            row = conn.execute(
                "SELECT token_hash, peran, id_user, kedaluwarsa, dibuat_pada "
                "FROM sesi WHERE token_hash = ?", (token_hash,),
            ).fetchone()
        return dict(row) if row else None

    def hapus_sesi(self, token_hash: str) -> None:
        self.siapkan()
        with self._koneksi() as conn:
            conn.execute("DELETE FROM sesi WHERE token_hash = ?",
                         (token_hash,))

    def hapus_sesi_akun(self, peran: str, id_user: str) -> None:
        self.siapkan()
        with self._koneksi() as conn:
            conn.execute(
                "DELETE FROM sesi WHERE peran = ? AND id_user = ?",
                (peran, id_user),
            )

    def ambil_kunci_rahasia(self) -> str:
        self.siapkan()
        with self._koneksi() as conn:
            row = conn.execute(
                "SELECT nilai FROM rahasia_auth WHERE nama = 'kunci_sesi'"
            ).fetchone()
            if row:
                return str(row["nilai"])
            baru = secrets.token_hex(32)
            conn.execute(
                "INSERT OR IGNORE INTO rahasia_auth (nama, nilai) "
                "VALUES ('kunci_sesi', ?)", (baru,),
            )
            row = conn.execute(
                "SELECT nilai FROM rahasia_auth WHERE nama = 'kunci_sesi'"
            ).fetchone()
        return str(row["nilai"])

    def perbarui_nama(self, peran: str, id_user: str, nama: str) -> None:
        self.siapkan()
        with self._koneksi() as conn:
            conn.execute(
                "UPDATE akun SET nama = ?, diperbarui_pada = ? "
                "WHERE peran = ? AND id_user = ?",
                (str(nama or "").strip(),
                 datetime.now(timezone.utc).isoformat(),
                 peran, id_user),
            )

    def daftar_sesi(self, peran: str, id_user: str) -> list[dict]:
        self.siapkan()
        with self._koneksi() as conn:
            rows = conn.execute(
                "SELECT token_hash, peran, id_user, kedaluwarsa, dibuat_pada "
                "FROM sesi WHERE peran = ? AND id_user = ? "
                "ORDER BY dibuat_pada DESC",
                (peran, id_user),
            ).fetchall()
        return [dict(r) for r in rows]

    def hapus_akun(self, peran: str, id_user: str) -> None:
        self.siapkan()
        with self._koneksi() as conn:
            conn.execute(
                "DELETE FROM akun WHERE peran = ? AND id_user = ?",
                (peran, id_user),
            )
            conn.execute(
                "DELETE FROM sesi WHERE peran = ? AND id_user = ?",
                (peran, id_user),
            )


def _store(store: PenyimpananAuth | None = None) -> PenyimpananAuth:
    return store if store is not None else SQLiteAuthStore()


def siapkan_tabel(store: PenyimpananAuth | None = None) -> None:
    """Membuat tabel akun/sesi bila belum ada."""
    _store(store).siapkan()


# ---------------------------------------------------------------------------
# WAKTU & PESAN
# ---------------------------------------------------------------------------
def _utcnow(sekarang: datetime | None = None) -> datetime:
    if sekarang is None:
        return datetime.now(timezone.utc)
    if isinstance(sekarang, datetime):
        if sekarang.tzinfo is None:
            return sekarang.replace(tzinfo=timezone.utc)
        return sekarang.astimezone(timezone.utc)
    raise TypeError("sekarang harus datetime atau None")


def _parse_waktu(teks: str | None) -> datetime | None:
    if not teks:
        return None
    try:
        dt = datetime.fromisoformat(str(teks))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def pesan_terkunci(sisa_detik: int) -> str:
    menit = max(1, int(math.ceil(max(0, sisa_detik) / 60.0)))
    return (
        f"Akun dikunci sementara karena {MAKS_GAGAL_LOGIN} kali salah "
        f"berturut-turut. Coba lagi dalam {menit} menit."
    )


def _akun_publik(baris: dict) -> dict:
    return {
        "id": str(baris.get("id_user") or baris.get("id") or ""),
        "nama": str(baris.get("nama") or baris.get("id_user") or ""),
        "peran": str(baris.get("peran") or ""),
    }


# ---------------------------------------------------------------------------
# AKUN: DAFTAR, LOGIN, RESET PASSWORD
# ---------------------------------------------------------------------------
def buat_akun(peran: str, id_user: str, nama: str, password: str,
              kode_undangan: str | None = None,
              store: PenyimpananAuth | None = None) -> dict:
    """Mendaftarkan akun baru.

    Mengembalikan dict:
      ok            : True bila berhasil
      akun          : {'id', 'nama', 'peran'} (bila berhasil)
      kode_pemulihan: kode acak sekali tampil (bila berhasil)
      alasan        : kode alasan singkat (bila gagal)
      pesan         : pesan bahasa Indonesia yang aman ditampilkan
    Password dan kode pemulihan tidak pernah dikembalikan di pesan galat.
    """
    peran_baku = normalisasi_peran(peran)
    if not peran_baku:
        return {"ok": False, "alasan": "peran_tidak_valid",
                "pesan": "Peran tidak dikenali."}

    nama_bersih = str(nama or "").strip()
    if not nama_bersih:
        return {"ok": False, "alasan": "nama_kosong",
                "pesan": "Nama lengkap belum diisi."}

    if peran_baku == PERAN_MAHASISWA:
        id_bersih = normalisasi_id(peran_baku, id_user)
        cek = validasi_nim(id_bersih)
        if not cek["valid"]:
            return {"ok": False, "alasan": "nim_tidak_valid",
                    "pesan": cek["pesan"] or "NIM belum diisi."}
        pesan_ganda = ("NIM sudah terdaftar. Silakan masuk atau gunakan "
                       "Lupa password.")
    else:
        id_bersih = normalisasi_id(peran_baku, id_user)
        cek = validasi_username(id_bersih)
        if not cek["valid"]:
            return {"ok": False, "alasan": "username_tidak_valid",
                    "pesan": cek["pesan"] or "Username belum diisi."}
        status_undangan = status_kode_undangan_dosen()
        if status_undangan.get("status") == "tidak_ada":
            return {"ok": False, "alasan": "dosen_nonaktif",
                    "pesan": PESAN_DOSEN_NONAKTIF}
        if status_undangan.get("status") == "galat":
            return {"ok": False, "alasan": "konfigurasi_galat",
                    "pesan": PESAN_KONFIGURASI_UNDANGAN_GALAT}
        kode_benar = str(status_undangan.get("nilai") or "")
        kode_masuk = str(kode_undangan or "").strip()
        if not kode_masuk or not hmac.compare_digest(kode_masuk, kode_benar):
            return {"ok": False, "alasan": "kode_undangan_salah",
                    "pesan": PESAN_KODE_UNDANGAN_SALAH}
        pesan_ganda = "Username sudah dipakai. Silakan masuk."

    if not aturan_password(password)["memenuhi"]:
        return {"ok": False, "alasan": "password_lemah",
                "pesan": PESAN_PASSWORD_LEMAH}

    simpanan = _store(store)
    if simpanan.ambil_akun(peran_baku, id_bersih):
        return {"ok": False, "alasan": "sudah_terdaftar",
                "pesan": pesan_ganda}

    kode_pemulihan = buat_kode_pemulihan()
    password_hash = hash_password(password)
    kode_hash = hash_kode_pemulihan(kode_pemulihan)
    waktu = _utcnow().isoformat()
    if not simpanan.tambah_akun(
            peran_baku, id_bersih, nama_bersih,
            password_hash, kode_hash, waktu):
        return {"ok": False, "alasan": "sudah_terdaftar",
                "pesan": pesan_ganda}

    akun = {"id": id_bersih, "nama": nama_bersih, "peran": peran_baku}
    return {"ok": True, "akun": akun, "kode_pemulihan": kode_pemulihan}


def verifikasi_login(peran: str, id_user: str, password: str,
                     store: PenyimpananAuth | None = None,
                     sekarang: datetime | None = None) -> dict:
    """Memeriksa NIM/username + password.

    Mengembalikan dict:
      ok        : True bila berhasil
      akun      : {'id', 'nama', 'peran'} bila berhasil
      alasan    : 'kredensial_salah' | 'terkunci' | 'peran_tidak_valid'
      pesan     : selalu netral untuk kredensial salah
      sisa_detik: sisa waktu kunci (bila terkunci)
    """
    peran_baku = normalisasi_peran(peran)
    if not peran_baku:
        return {"ok": False, "alasan": "peran_tidak_valid",
                "pesan": "Peran tidak dikenali."}

    id_bersih = normalisasi_id(peran_baku, id_user)
    simpanan = _store(store)
    akun = simpanan.ambil_akun(peran_baku, id_bersih) if id_bersih else None
    if not akun:
        return {"ok": False, "alasan": "akun_belum_terdaftar",
                "pesan": pesan_login_gagal(
                    peran_baku, "akun_belum_terdaftar")}

    sekarang_utc = _utcnow(sekarang)
    terkunci_sampai = _parse_waktu(akun.get("terkunci_sampai"))
    if terkunci_sampai and terkunci_sampai > sekarang_utc:
        sisa = int((terkunci_sampai - sekarang_utc).total_seconds())
        return {"ok": False, "alasan": "terkunci",
                "pesan": pesan_terkunci(sisa), "sisa_detik": sisa}

    # Kunci sudah lewat: bersihkan hitungan lama.
    if terkunci_sampai and terkunci_sampai <= sekarang_utc:
        simpanan.reset_gagal(peran_baku, id_bersih)
        akun = dict(akun)
        akun["gagal_login"] = 0
        akun["terkunci_sampai"] = None

    if periksa_password(password, akun.get("password_hash", "")):
        simpanan.reset_gagal(peran_baku, id_bersih)
        return {"ok": True, "akun": _akun_publik(akun)}

    gagal = int(akun.get("gagal_login") or 0) + 1
    if gagal >= MAKS_GAGAL_LOGIN:
        kunci_sampai = sekarang_utc + timedelta(minutes=DURASI_KUNCI_MENIT)
        simpanan.perbarui_gagal(
            peran_baku, id_bersih, gagal, kunci_sampai.isoformat())
        sisa = int(timedelta(minutes=DURASI_KUNCI_MENIT).total_seconds())
        return {"ok": False, "alasan": "terkunci",
                "pesan": pesan_terkunci(sisa), "sisa_detik": sisa}

    simpanan.perbarui_gagal(peran_baku, id_bersih, gagal, None)
    return {"ok": False, "alasan": "kredensial_salah",
            "pesan": pesan_login_gagal(peran_baku, "kredensial_salah")}


def reset_password(peran: str, id_user: str, kode_pemulihan: str,
                   password_baru: str,
                   store: PenyimpananAuth | None = None) -> dict:
    """Mengatur ulang password memakai kode pemulihan.

    Kode pemulihan lama langsung diganti kode baru yang dikembalikan
    sekali di hasil (``kode_pemulihan``). Pesan galat tidak pernah
    memuat password/kode.
    """
    peran_baku = normalisasi_peran(peran)
    if not peran_baku:
        return {"ok": False, "alasan": "peran_tidak_valid",
                "pesan": "Peran tidak dikenali."}

    id_bersih = normalisasi_id(peran_baku, id_user)
    simpanan = _store(store)
    akun = simpanan.ambil_akun(peran_baku, id_bersih) if id_bersih else None
    if not akun or not periksa_kode_pemulihan(
            kode_pemulihan, akun.get("kode_pemulihan_hash", "")):
        return {"ok": False, "alasan": "kode_salah",
                "pesan": "NIM/username atau kode pemulihan salah."}

    if not aturan_password(password_baru)["memenuhi"]:
        return {"ok": False, "alasan": "password_lemah",
                "pesan": PESAN_PASSWORD_LEMAH}

    kode_baru = buat_kode_pemulihan()
    password_hash = hash_password(password_baru)
    kode_hash = hash_kode_pemulihan(kode_baru)
    simpanan.perbarui_password(peran_baku, id_bersih, password_hash, kode_hash)
    return {
        "ok": True,
        "akun": _akun_publik(akun),
        "kode_pemulihan": kode_baru,
    }


# ---------------------------------------------------------------------------
# SESI BERTANDA TANGAN (token acak, berlaku terbatas)
# ---------------------------------------------------------------------------
def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(teks: str) -> bytes:
    padding = "=" * (-len(teks) % 4)
    return base64.urlsafe_b64decode(teks + padding)


def _hash_token(token: str) -> str:
    return hashlib.sha256(str(token).encode("utf-8")).hexdigest()


def _kunci_sesi(store: PenyimpananAuth) -> bytes:
    return bytes.fromhex(store.ambil_kunci_rahasia())


def buat_token_sesi(akun: dict, store: PenyimpananAuth | None = None,
                    sekarang: datetime | None = None) -> str:
    """Membuat token sesi bertanda tangan HMAC, berlaku LAMA_SESI_HARI hari."""
    peran = normalisasi_peran(akun.get("peran", ""))
    if not peran:
        raise ValueError("Peran akun tidak valid untuk sesi.")
    id_user = normalisasi_id(peran, akun.get("id", ""))
    if not id_user:
        raise ValueError("ID akun tidak valid untuk sesi.")
    simpanan = _store(store)
    sekarang_utc = _utcnow(sekarang)
    kedaluwarsa = sekarang_utc + timedelta(days=LAMA_SESI_HARI)
    muatan = {
        "sub": id_user,
        "peran": peran,
        "nama": str(akun.get("nama") or id_user),
        "iat": int(sekarang_utc.timestamp()),
        "exp": int(kedaluwarsa.timestamp()),
        "jti": secrets.token_hex(16),
    }
    isi = _b64url_encode(
        json.dumps(muatan, separators=(",", ":"), ensure_ascii=False)
        .encode("utf-8"))
    tanda = hmac.new(
        _kunci_sesi(simpanan), isi.encode("ascii"), hashlib.sha256
    ).hexdigest()
    token = f"{isi}.{tanda}"
    simpanan.simpan_sesi(
        _hash_token(token), peran, id_user,
        kedaluwarsa.isoformat(), sekarang_utc.isoformat(),
    )
    return token


def verifikasi_token_sesi(token: str | None,
                          store: PenyimpananAuth | None = None,
                          sekarang: datetime | None = None) -> dict | None:
    """Memeriksa token sesi; mengembalikan akun atau None bila tidak sah."""
    if not token or "." not in str(token):
        return None
    isi, tanda = str(token).split(".", 1)
    simpanan = _store(store)
    try:
        tanda_benar = hmac.new(
            _kunci_sesi(simpanan), isi.encode("ascii"), hashlib.sha256
        ).hexdigest()
    except (ValueError, TypeError):
        return None
    if not hmac.compare_digest(tanda_benar, tanda):
        return None

    try:
        muatan = json.loads(_b64url_decode(isi).decode("utf-8"))
    except (ValueError, TypeError):
        return None
    if not isinstance(muatan, dict):
        return None

    sekarang_utc = _utcnow(sekarang)
    try:
        exp = int(muatan.get("exp", 0))
    except (TypeError, ValueError):
        return None
    if exp <= int(sekarang_utc.timestamp()):
        return None

    sesi = simpanan.ambil_sesi(_hash_token(token))
    if not sesi:
        return None
    kedaluwarsa = _parse_waktu(sesi.get("kedaluwarsa"))
    if not kedaluwarsa or kedaluwarsa <= sekarang_utc:
        return None

    peran = normalisasi_peran(muatan.get("peran", ""))
    if not peran or peran != sesi.get("peran"):
        return None
    id_user = normalisasi_id(peran, muatan.get("sub", ""))
    if not id_user or id_user != sesi.get("id_user"):
        return None

    akun = simpanan.ambil_akun(peran, id_user)
    if not akun:
        return None
    return {
        "id": str(akun["id_user"]),
        "nama": str(akun.get("nama") or akun["id_user"]),
        "peran": peran,
    }


def hapus_sesi(token: str | None,
               store: PenyimpananAuth | None = None) -> None:
    """Menghapus satu sesi (dipakai saat Keluar)."""
    if not token:
        return
    _store(store).hapus_sesi(_hash_token(str(token)))


def hapus_semua_sesi(peran: str, id_user: str,
                     store: PenyimpananAuth | None = None) -> None:
    """Menghapus semua sesi milik satu akun."""
    peran_baku = normalisasi_peran(peran)
    if not peran_baku:
        return
    _store(store).hapus_sesi_akun(
        peran_baku, normalisasi_id(peran_baku, id_user))


# ---------------------------------------------------------------------------
# PENGELOLAAN AKUN (ganti sandi, ganti nama, sesi, hapus)
# ---------------------------------------------------------------------------
def ubah_password(peran: str, id_user: str, password_lama: str,
                  password_baru: str,
                  store: PenyimpananAuth | None = None) -> dict:
    """Mengganti password dengan verifikasi password lama.

    Mengembalikan kamus {ok, alasan, pesan, kode_pemulihan}. Kode pemulihan
    baru dibuat sekali (tetap untuk reset bila lupa). Sesi lain tidak dihapus
    otomatis agar pengguna tidak keluar dari perangkat ini; gunakan
    ``hapus_semua_sesi`` bila diperlukan.
    """
    peran_baku = normalisasi_peran(peran)
    if not peran_baku:
        return {"ok": False, "alasan": "peran_tidak_valid",
                "pesan": "Peran tidak dikenali."}
    id_bersih = normalisasi_id(peran_baku, id_user)
    simpanan = _store(store)
    akun = simpanan.ambil_akun(peran_baku, id_bersih) if id_bersih else None
    if not akun:
        return {"ok": False, "alasan": "akun_tidak_ada",
                "pesan": "Akun tidak ditemukan."}
    if not periksa_password(password_lama, akun.get("password_hash", "")):
        return {"ok": False, "alasan": "password_lama_salah",
                "pesan": "Password lama tidak cocok."}
    if not aturan_password(password_baru)["memenuhi"]:
        return {"ok": False, "alasan": "password_lemah",
                "pesan": PESAN_PASSWORD_LEMAH}
    if periksa_password(password_baru, akun.get("password_hash", "")):
        return {"ok": False, "alasan": "password_sama",
                "pesan": "Password baru tidak boleh sama dengan password lama."}
    kode_baru = buat_kode_pemulihan()
    password_hash = hash_password(password_baru)
    kode_hash = hash_kode_pemulihan(kode_baru)
    simpanan.perbarui_password(peran_baku, id_bersih, password_hash, kode_hash)
    return {
        "ok": True,
        "akun": _akun_publik(akun),
        "pesan": "Password berhasil diganti.",
        "kode_pemulihan": kode_baru,
    }


def ubah_nama_akun(peran: str, id_user: str, nama_baru: str,
                   store: PenyimpananAuth | None = None) -> dict:
    """Mengganti nama tampilan akun (bukan id/NIM)."""
    peran_baku = normalisasi_peran(peran)
    nama = str(nama_baru or "").strip()
    if not peran_baku:
        return {"ok": False, "pesan": "Peran tidak dikenali."}
    if not nama:
        return {"ok": False, "pesan": "Nama belum diisi."}
    id_bersih = normalisasi_id(peran_baku, id_user)
    simpanan = _store(store)
    akun = simpanan.ambil_akun(peran_baku, id_bersih) if id_bersih else None
    if not akun:
        return {"ok": False, "pesan": "Akun tidak ditemukan."}
    simpanan.perbarui_nama(peran_baku, id_bersih, nama)
    return {"ok": True, "akun": {
        "id": id_bersih, "nama": nama, "peran": peran_baku}}


def daftar_sesi_akun(peran: str, id_user: str,
                     store: PenyimpananAuth | None = None) -> list[dict]:
    """Daftar sesi aktif (kedaluwarsa belum lewat) milik satu akun."""
    peran_baku = normalisasi_peran(peran)
    if not peran_baku:
        return []
    id_bersih = normalisasi_id(peran_baku, id_user)
    simpanan = _store(store)
    now = _utcnow()
    hasil = []
    for sesi in simpanan.daftar_sesi(peran_baku, id_bersih):
        kedaluwarsa = _parse_waktu(sesi.get("kedaluwarsa"))
        if kedaluwarsa and kedaluwarsa > now:
            hasil.append(sorted(sesi.items()))
    return [dict(h) for h in hasil]


def hapus_akun_sendiri(peran: str, id_user: str,
                       store: PenyimpananAuth | None = None) -> dict:
    """Menghapus akun beserta sesinya (konfirmasi dilakukan di UI)."""
    peran_baku = normalisasi_peran(peran)
    if not peran_baku:
        return {"ok": False, "pesan": "Peran tidak dikenali."}
    id_bersih = normalisasi_id(peran_baku, id_user)
    simpanan = _store(store)
    if not simpanan.ambil_akun(peran_baku, id_bersih):
        return {"ok": False, "pesan": "Akun tidak ditemukan."}
    simpanan.hapus_akun(peran_baku, id_bersih)
    return {"ok": True, "pesan": "Akun berhasil dihapus."}


# ---------------------------------------------------------------------------
# HELPER KODE TAMU (dipakai mode "Coba tanpa akun")
# ---------------------------------------------------------------------------
def kode_tamu_valid(kode: str | None) -> bool:
    return bool(kode and _POLA_KODE_TAMU.fullmatch(str(kode)))


def buat_kode_tamu() -> str:
    """Kode tamu acak 16 karakter heksadesimal untuk ?tamu=..."""
    return secrets.token_hex(8)
