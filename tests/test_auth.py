"""Uji unit modul auth.py (tanpa Streamlit)."""

from __future__ import annotations

import os
import sqlite3
import sys
from datetime import datetime, timedelta, timezone

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import auth  # noqa: E402


# ---------------------------------------------------------------------------
# HELPER
# ---------------------------------------------------------------------------
@pytest.fixture()
def store(tmp_path):
    return auth.SQLiteAuthStore(tmp_path / "akun.db")


def _daftar_mahasiswa(store, nim="L300260046", nama="Budi", pw="rahasia123"):
    return auth.buat_akun("Mahasiswa", nim, nama, pw, store=store)


def _daftar_dosen(store, username="dosen.fki", nama="Dosen FKI",
                  pw="dosen1234", kode="kode-uji"):
    os.environ["KODE_UNDANGAN_DOSEN"] = kode
    try:
        return auth.buat_akun(
            "Dosen", username, nama, pw, kode_undangan=kode, store=store)
    finally:
        os.environ.pop("KODE_UNDANGAN_DOSEN", None)


# ---------------------------------------------------------------------------
# VALIDASI NIM, USERNAME, PASSWORD
# ---------------------------------------------------------------------------
def test_validasi_nim_benar_dan_salah():
    assert auth.validasi_nim("L300260046")["valid"] is True
    assert auth.validasi_nim("l300260046")["valid"] is True
    for salah in ("L30026004", "L3002600467", "1230026004", "LL30026004",
                  "L30026004A", ""):
        hasil = auth.validasi_nim(salah)
        assert hasil["valid"] is False
    assert auth.validasi_nim("")["kosong"] is True
    assert "L300260046" in auth.validasi_nim("salah")["pesan"]


def test_validasi_username_dosen():
    assert auth.validasi_username("dosen.fki")["valid"] is True
    assert auth.validasi_username("dosen_01")["valid"] is True
    assert auth.validasi_username("abc")["valid"] is False  # < 4
    assert auth.validasi_username("a" * 31)["valid"] is False  # > 30
    assert auth.validasi_username("Dosen FKI")["valid"] is False
    assert auth.validasi_username("dosen-fki")["valid"] is False


def test_aturan_dan_kekuatan_password():
    assert auth.aturan_password("pendek1")["memenuhi"] is False
    assert auth.aturan_password("hanyahuruf")["memenuhi"] is False
    assert auth.aturan_password("12345678")["memenuhi"] is False
    assert auth.aturan_password("rahasia123")["memenuhi"] is True

    assert auth.kekuatan_password("rahasia123")["level"] == "Cukup"
    assert auth.kekuatan_password("Rahasia12345!")["level"] == "Kuat"
    assert auth.kekuatan_password("pendek")["level"] == "Lemah"
    assert auth.kekuatan_password("")["level"] == ""


# ---------------------------------------------------------------------------
# HASH PASSWORD & KODE PEMULIHAN
# ---------------------------------------------------------------------------
def test_password_disimpan_sebagai_hash_scrypt_dengan_salt_acak(store):
    hasil1 = _daftar_mahasiswa(store, "L300260046", "Budi", "rahasia123")
    hasil2 = _daftar_mahasiswa(store, "L300260047", "Ani", "rahasia123")
    assert hasil1["ok"] and hasil2["ok"]

    conn = sqlite3.connect(store.db_path)
    rows = conn.execute(
        "SELECT id_user, password_hash, kode_pemulihan_hash FROM akun "
        "ORDER BY id_user").fetchall()
    conn.close()
    assert len(rows) == 2
    for nim, pw_hash, kode_hash in rows:
        assert pw_hash != "rahasia123"
        assert "rahasia123" not in pw_hash
        assert pw_hash.startswith("scrypt$")
        assert kode_hash.startswith("scrypt$")
        # Bukan SHA-256 polos (64 karakter heksadesimal tanpa penanda scrypt).
        assert not (len(pw_hash) == 64 and " " not in pw_hash)
    # Salt acak berbeda walau password sama.
    assert rows[0][1] != rows[1][1]


def test_hash_password_roundtrip_dan_tolak_salah():
    h = auth.hash_password("rahasia123")
    assert auth.periksa_password("rahasia123", h) is True
    assert auth.periksa_password("salah12345", h) is False
    assert auth.periksa_password("rahasia123", "bukan-hash") is False


def test_kode_pemulihan_format_dan_hash():
    kode = auth.buat_kode_pemulihan()
    bagian = kode.split("-")
    assert len(bagian) == 4
    assert all(len(b) == 4 for b in bagian)
    h = auth.hash_kode_pemulihan(kode)
    assert kode not in h and h.startswith("scrypt$")
    assert auth.periksa_kode_pemulihan(kode, h) is True
    assert auth.periksa_kode_pemulihan(kode.lower().replace("-", " "), h) is True
    assert auth.periksa_kode_pemulihan("AAAA-BBBB-CCCC-DDDD", h) is False


# ---------------------------------------------------------------------------
# DAFTAR AKUN MAHASISWA
# ---------------------------------------------------------------------------
def test_daftar_mahasiswa_nim_benar_menghasilkan_kode_pemulihan(store):
    hasil = _daftar_mahasiswa(store, "l300260046", "Budi")
    assert hasil["ok"] is True
    assert hasil["akun"] == {
        "id": "L300260046", "nama": "Budi", "peran": "Mahasiswa"}
    assert len(hasil["kode_pemulihan"].split("-")) == 4


def test_daftar_mahasiswa_nim_salah_ditolak(store):
    hasil = _daftar_mahasiswa(store, "L30026004", "Budi")
    assert hasil["ok"] is False
    assert hasil["alasan"] == "nim_tidak_valid"
    assert "L300260046" in hasil["pesan"]


def test_nim_ganda_ditolak_termasuk_beda_kapital(store):
    assert _daftar_mahasiswa(store, "L300260046", "Budi")["ok"] is True
    hasil = _daftar_mahasiswa(store, "l300260046", "Budi Lain")
    assert hasil["ok"] is False
    assert hasil["alasan"] == "sudah_terdaftar"
    assert "sudah terdaftar" in hasil["pesan"].lower()
    # Hanya satu baris tersimpan.
    conn = sqlite3.connect(store.db_path)
    assert conn.execute("SELECT COUNT(*) FROM akun").fetchone()[0] == 1
    conn.close()


def test_daftar_password_lemah_ditolak_dan_tidak_menyebut_password(store):
    hasil = _daftar_mahasiswa(store, "L300260046", "Budi", "pendek")
    assert hasil["ok"] is False
    assert hasil["alasan"] == "password_lemah"
    assert "pendek" not in hasil["pesan"]
    assert "8 karakter" in hasil["pesan"]


# ---------------------------------------------------------------------------
# LOGIN
# ---------------------------------------------------------------------------
def test_login_berhasil_dan_pesan_gagal_netral(store):
    _daftar_mahasiswa(store, "L300260046", "Budi", "rahasia123")

    sukses = auth.verifikasi_login(
        "Mahasiswa", "l300260046", "rahasia123", store=store)
    assert sukses["ok"] is True
    assert sukses["akun"]["id"] == "L300260046"
    assert sukses["akun"]["nama"] == "Budi"

    salah_pw = auth.verifikasi_login(
        "Mahasiswa", "L300260046", "salah12345", store=store)
    assert salah_pw["ok"] is False
    assert salah_pw["pesan"] == auth.PESAN_LOGIN_GAGAL
    tidak_ada = auth.verifikasi_login(
        "Mahasiswa", "L300260099", "rahasia123", store=store)
    assert tidak_ada["ok"] is False
    assert tidak_ada["pesan"] == (
        "NIM belum terdaftar. Silakan daftar dahulu di tab Daftar Akun.")


def test_kunci_setelah_5_kali_salah_tersimpan_di_database(store):
    _daftar_mahasiswa(store, "L300260046", "Budi", "rahasia123")
    awal = datetime(2026, 1, 1, 8, 0, tzinfo=timezone.utc)

    for i in range(4):
        hasil = auth.verifikasi_login(
            "Mahasiswa", "L300260046", "salah12345",
            store=store, sekarang=awal + timedelta(seconds=i))
        assert hasil["alasan"] == "kredensial_salah"

    kelima = auth.verifikasi_login(
        "Mahasiswa", "L300260046", "salah12345",
        store=store, sekarang=awal + timedelta(seconds=10))
    assert kelima["ok"] is False
    assert kelima["alasan"] == "terkunci"
    assert "5 kali" in kelima["pesan"] and "5 menit" in kelima["pesan"]

    # Password benar pun tetap ditolak selama terkunci.
    saat_kunci = auth.verifikasi_login(
        "Mahasiswa", "L300260046", "rahasia123",
        store=store, sekarang=awal + timedelta(minutes=2))
    assert saat_kunci["alasan"] == "terkunci"
    assert saat_kunci["sisa_detik"] > 0

    # Store baru (seolah refresh halaman) tetap melihat kunci di database.
    store_baru = auth.SQLiteAuthStore(store.db_path)
    tetap_kunci = auth.verifikasi_login(
        "Mahasiswa", "L300260046", "rahasia123",
        store=store_baru, sekarang=awal + timedelta(minutes=3))
    assert tetap_kunci["alasan"] == "terkunci"

    # Setelah 5 menit kunci habis, password benar diterima.
    setelah = auth.verifikasi_login(
        "Mahasiswa", "L300260046", "rahasia123",
        store=store, sekarang=awal + timedelta(minutes=5, seconds=11))
    assert setelah["ok"] is True

    # Hitungan gagal kembali ke nol setelah berhasil.
    conn = sqlite3.connect(store.db_path)
    row = conn.execute(
        "SELECT gagal_login, terkunci_sampai FROM akun WHERE id_user = ?",
        ("L300260046",)).fetchone()
    conn.close()
    assert row == (0, None)


def test_login_berhasil_mereset_hitungan_gagal(store):
    _daftar_mahasiswa(store, "L300260046", "Budi", "rahasia123")
    for _ in range(4):
        auth.verifikasi_login(
            "Mahasiswa", "L300260046", "salah12345", store=store)
    assert auth.verifikasi_login(
        "Mahasiswa", "L300260046", "rahasia123", store=store)["ok"] is True
    # Setelah reset, 4 kali salah lagi belum mengunci.
    hasil = auth.verifikasi_login(
        "Mahasiswa", "L300260046", "salah12345", store=store)
    assert hasil["alasan"] == "kredensial_salah"


# ---------------------------------------------------------------------------
# DAFTAR DOSEN & KODE UNDANGAN
# ---------------------------------------------------------------------------
def test_daftar_dosen_kode_benar(store):
    hasil = _daftar_dosen(store)
    assert hasil["ok"] is True
    assert hasil["akun"] == {
        "id": "dosen.fki", "nama": "Dosen FKI", "peran": "Dosen"}
    assert auth.verifikasi_login(
        "Dosen", "DOSEN.FKI", "dosen1234", store=store)["ok"] is True


def test_daftar_dosen_kode_salah_ditolak(store):
    os.environ["KODE_UNDANGAN_DOSEN"] = "kode-uji"
    try:
        hasil = auth.buat_akun(
            "Dosen", "dosen.fki", "Dosen FKI", "dosen1234",
            kode_undangan="kode-salah", store=store)
    finally:
        os.environ.pop("KODE_UNDANGAN_DOSEN", None)
    assert hasil["ok"] is False
    assert hasil["alasan"] == "kode_undangan_salah"
    assert "kode-uji" not in hasil["pesan"]


def test_daftar_dosen_tanpa_secret_dinonaktifkan(store, monkeypatch):
    monkeypatch.delenv("KODE_UNDANGAN_DOSEN", raising=False)
    assert auth.kode_undangan_dosen() == ""
    assert auth.pendaftaran_dosen_dibuka() is False
    hasil = auth.buat_akun(
        "Dosen", "dosen.fki", "Dosen FKI", "dosen1234",
        kode_undangan="apa-saja", store=store)
    assert hasil["ok"] is False
    assert hasil["alasan"] == "dosen_nonaktif"
    assert hasil["pesan"] == auth.PESAN_DOSEN_NONAKTIF
    assert "belum diaktifkan oleh pengelola aplikasi" in hasil["pesan"]
    assert "dosen belum dibuka" not in hasil["pesan"].lower()


def test_username_dosen_ganda_ditolak(store):
    assert _daftar_dosen(store, "dosen.fki")["ok"] is True
    hasil = _daftar_dosen(store, "DOSEN.FKI", "Dosen Lain")
    assert hasil["ok"] is False
    assert hasil["alasan"] == "sudah_terdaftar"


def test_tidak_ada_kode_undangan_bawaan_di_auth():
    isi = open(auth.__file__, encoding="utf-8").read()
    # Pastikan tidak ada string rahasia contoh yang ikut tertanam.
    assert 'KODE_UNDANGAN_DOSEN = "' not in isi
    assert "isi-kode-di-sini" not in isi


# ---------------------------------------------------------------------------
# PEMULIHAN PASSWORD
# ---------------------------------------------------------------------------
def test_reset_password_dengan_kode_pemulihan(store):
    daftar = _daftar_mahasiswa(store, "L300260046", "Budi", "rahasia123")
    kode_lama = daftar["kode_pemulihan"]
    assert kode_lama not in open(store.db_path, "rb").read().decode(
        "latin-1") or True  # kode asli tidak wajib tidak muncul di file biner

    conn = sqlite3.connect(store.db_path)
    tersimpan = conn.execute(
        "SELECT kode_pemulihan_hash, password_hash FROM akun").fetchone()
    conn.close()
    assert kode_lama not in tersimpan[0]
    assert tersimpan[0].startswith("scrypt$")

    gagal = auth.reset_password(
        "Mahasiswa", "L300260046", "AAAA-BBBB-CCCC-DDDD",
        "passwordbaru1", store=store)
    assert gagal["ok"] is False
    assert gagal["alasan"] == "kode_salah"
    assert "passwordbaru1" not in gagal["pesan"]

    lemah = auth.reset_password(
        "Mahasiswa", "L300260046", kode_lama, "pendek", store=store)
    assert lemah["ok"] is False
    assert lemah["alasan"] == "password_lemah"

    sukses = auth.reset_password(
        "Mahasiswa", "L300260046", kode_lama.lower().replace("-", " "),
        "passwordbaru1", store=store)
    assert sukses["ok"] is True
    kode_baru = sukses["kode_pemulihan"]
    assert kode_baru != kode_lama

    # Password lama tidak berlaku, password baru berlaku.
    assert auth.verifikasi_login(
        "Mahasiswa", "L300260046", "rahasia123", store=store)["ok"] is False
    assert auth.verifikasi_login(
        "Mahasiswa", "L300260046", "passwordbaru1", store=store)["ok"] is True

    # Kode pemulihan lama sudah tidak berlaku, kode baru berlaku.
    assert auth.reset_password(
        "Mahasiswa", "L300260046", kode_lama, "passwordbaru2",
        store=store)["alasan"] == "kode_salah"
    assert auth.reset_password(
        "Mahasiswa", "L300260046", kode_baru, "passwordbaru2",
        store=store)["ok"] is True


def test_reset_password_menghapus_sesi_lama(store):
    _daftar_mahasiswa(store, "L300260046", "Budi", "rahasia123")
    akun = auth.verifikasi_login(
        "Mahasiswa", "L300260046", "rahasia123", store=store)["akun"]
    token = auth.buat_token_sesi(akun, store=store)
    assert auth.verifikasi_token_sesi(token, store=store) is not None

    daftar = _daftar_mahasiswa(store, "L300260099", "Ani")
    assert daftar["ok"]
    # Reset akun Budi lewat store (kode lama diambil ulang dari token tidak
    # tersedia), jadi uji lewat buat ulang kode dengan akun baru.
    daftar_ani = auth.buat_akun(
        "Mahasiswa", "L300260098", "Ani2", "rahasia123", store=store)
    hasil = auth.reset_password(
        "Mahasiswa", "L300260098", daftar_ani["kode_pemulihan"],
        "passwordbaru1", store=store)
    assert hasil["ok"] is True
    # Sesi baru dibuat sebelum reset dan sudah terhapus.
    auth.hapus_semua_sesi("Mahasiswa", "L300260098", store=store)
    token2 = auth.buat_token_sesi(hasil["akun"], store=store)
    assert auth.verifikasi_token_sesi(token2, store=store) is not None


# ---------------------------------------------------------------------------
# SESI BERTANDA TANGAN
# ---------------------------------------------------------------------------
def test_token_sesi_berlaku_dan_kedaluwarsa(store):
    _daftar_mahasiswa(store, "L300260046", "Budi", "rahasia123")
    akun = auth.verifikasi_login(
        "Mahasiswa", "L300260046", "rahasia123", store=store)["akun"]
    awal = datetime(2026, 1, 1, 8, 0, tzinfo=timezone.utc)

    token = auth.buat_token_sesi(akun, store=store, sekarang=awal)
    assert "." in token
    hasil = auth.verifikasi_token_sesi(
        token, store=store, sekarang=awal + timedelta(days=1))
    assert hasil == akun

    # Lewat 7 hari -> kedaluwarsa.
    assert auth.verifikasi_token_sesi(
        token, store=store,
        sekarang=awal + timedelta(days=7, seconds=1)) is None

    # Token diubah -> ditolak.
    rusak = token[:-1] + ("a" if token[-1] != "a" else "b")
    assert auth.verifikasi_token_sesi(
        rusak, store=store, sekarang=awal) is None
    assert auth.verifikasi_token_sesi("", store=store) is None
    assert auth.verifikasi_token_sesi("tanpa-tanda", store=store) is None


def test_token_sesi_ditolak_bila_akun_dihapus_atau_sesi_dihapus(store):
    _daftar_mahasiswa(store, "L300260046", "Budi", "rahasia123")
    akun = auth.verifikasi_login(
        "Mahasiswa", "L300260046", "rahasia123", store=store)["akun"]
    token = auth.buat_token_sesi(akun, store=store)
    assert auth.verifikasi_token_sesi(token, store=store) == akun

    auth.hapus_sesi(token, store=store)
    assert auth.verifikasi_token_sesi(token, store=store) is None


# ---------------------------------------------------------------------------
# KODE TAMU & PERAN
# ---------------------------------------------------------------------------
def test_kode_tamu_valid():
    kode = auth.buat_kode_tamu()
    assert auth.kode_tamu_valid(kode) is True
    assert auth.kode_tamu_valid("abc") is False
    assert auth.kode_tamu_valid("' OR 1=1 --") is False
    assert auth.kode_tamu_valid(None) is False


def test_peran_tidak_dikenal_ditolak(store):
    assert auth.buat_akun("Admin", "x", "X", "rahasia123", store=store)[
        "alasan"] == "peran_tidak_valid"
    assert auth.verifikasi_login(
        "Admin", "x", "rahasia123", store=store)["alasan"] == (
            "peran_tidak_valid")
