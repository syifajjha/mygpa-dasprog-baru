"""Uji perbaikan halaman masuk/daftar, istilah Dosen Wali, pendaftaran
dosen wali, tombol Keluar, dan keadaan kosong Meja Perwalian."""

from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import auth  # noqa: E402

APP_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app.py")


def _app(db_path):
    from pathlib import Path
    os.environ["MYGPA_DB"] = str(db_path)
    if "db" in sys.modules:
        sys.modules["db"].DB_PATH = Path(db_path)
        sys.modules["db"].atur_db_aktif(None)
    from streamlit.testing.v1 import AppTest

    return AppTest.from_file(APP_PATH, default_timeout=30)


def _daftar_mahasiswa(db_path, nim="L300260046", nama="Budi",
                      sandi="rahasia123"):
    return auth.buat_akun(
        "Mahasiswa", nim, nama, sandi, store=auth.SQLiteAuthStore(db_path))


@pytest.fixture()
def store(tmp_path):
    return auth.SQLiteAuthStore(tmp_path / "akun.db")


def _masuk_mahasiswa(at, nim="L300260046", sandi="rahasia123"):
    at.text_input(key="auth_masuk_nim").input(nim)
    at.text_input(key="auth_masuk_sandi").input(sandi)
    at.button(key="auth_tombol_masuk").click().run()
    return at


# ---------------------------------------------------------------------------
# 1. PESAN GAGAL MASUK SESUAI PERAN (UNIT)
# ---------------------------------------------------------------------------
def test_pesan_gagal_sesuai_peran_unit(store):
    _daftar_mahasiswa(store.db_path)
    os.environ["KODE_UNDANGAN_DOSEN"] = "kode-uji"
    try:
        auth.buat_akun("Dosen", "dosen.fki", "Dosen FKI", "dosen1234",
                       kode_undangan="kode-uji", store=store)
    finally:
        os.environ.pop("KODE_UNDANGAN_DOSEN", None)

    mhs = auth.verifikasi_login(
        "Mahasiswa", "L300260046", "salah12345", store=store)
    assert mhs["pesan"] == "NIM atau password salah"
    assert "Username" not in mhs["pesan"]

    dosen = auth.verifikasi_login(
        "Dosen", "dosen.fki", "salah12345", store=store)
    assert dosen["pesan"] == "Username atau password salah"
    assert "NIM" not in dosen["pesan"]


def test_konstanta_tampilkan_pesan_belum_terdaftar(store, monkeypatch):
    assert auth.TAMPILKAN_PESAN_BELUM_TERDAFTAR is True

    belum_mhs = auth.verifikasi_login(
        "Mahasiswa", "L300260099", "rahasia123", store=store)
    assert belum_mhs["alasan"] == "akun_belum_terdaftar"
    assert belum_mhs["pesan"] == (
        "NIM belum terdaftar. Silakan daftar dahulu di tab Daftar Akun.")

    belum_dosen = auth.verifikasi_login(
        "Dosen", "dosen.tidakada", "rahasia123", store=store)
    assert belum_dosen["alasan"] == "akun_belum_terdaftar"
    assert belum_dosen["pesan"] == (
        "Username belum terdaftar. Silakan daftar dahulu di tab Daftar Akun.")

    # Password salah untuk akun yang ada tetap memakai pesan nomor 1.
    _daftar_mahasiswa(store.db_path)
    salah_pw = auth.verifikasi_login(
        "Mahasiswa", "L300260046", "salah12345", store=store)
    assert salah_pw["alasan"] == "kredensial_salah"
    assert salah_pw["pesan"] == "NIM atau password salah"

    # Konstanta dimatikan: semua kegagalan memakai pesan peran + ajakan.
    monkeypatch.setattr(auth, "TAMPILKAN_PESAN_BELUM_TERDAFTAR", False)
    mati_mhs = auth.verifikasi_login(
        "Mahasiswa", "L300260099", "rahasia123", store=store)
    mati_dosen = auth.verifikasi_login(
        "Dosen", "dosen.tidakada", "rahasia123", store=store)
    assert mati_mhs["pesan"] == (
        "NIM atau password salah Belum punya akun? Daftar di tab Daftar Akun.")
    assert mati_dosen["pesan"] == (
        "Username atau password salah Belum punya akun? Daftar di tab "
        "Daftar Akun.")


# ---------------------------------------------------------------------------
# 2. PEMBATASAN RINGAN PERCOBAAN KE AKUN BELUM TERDAFTAR
# ---------------------------------------------------------------------------
def test_pembatasan_percobaan_belum_terdaftar_unit():
    catatan: dict = {}
    awal = 1000.0
    for i in range(auth.MAKS_PERCOBAAN_BELUM_TERDAFTAR):
        hasil = auth.catat_percobaan_belum_terdaftar(
            catatan, "Mahasiswa", "L300260099", sekarang=awal + i)
        assert hasil["dijeda"] is False
        if i < auth.MAKS_PERCOBAAN_BELUM_TERDAFTAR - 1:
            assert auth.sisa_jeda_belum_terdaftar(
                catatan, "Mahasiswa", "L300260099",
                sekarang=awal + i + 0.5) == 0

    # Setelah 5 percobaan beruntun dari sesi yang sama -> dijeda.
    sisa = auth.sisa_jeda_belum_terdaftar(
        catatan, "Mahasiswa", "L300260099", sekarang=awal + 6)
    assert sisa > 0

    # NIM lain di sesi yang sama tidak ikut dijeda.
    assert auth.sisa_jeda_belum_terdaftar(
        catatan, "Mahasiswa", "L300260098", sekarang=awal + 6) == 0

    # Setelah jeda lewat, hitungan mulai lagi dari nol.
    assert auth.sisa_jeda_belum_terdaftar(
        catatan, "Mahasiswa", "L300260099",
        sekarang=awal + 6 + auth.JEDA_BELUM_TERDAFTAR_DETIK + 1) == 0
    lagi = auth.catat_percobaan_belum_terdaftar(
        catatan, "Mahasiswa", "L300260099",
        sekarang=awal + 6 + auth.JEDA_BELUM_TERDAFTAR_DETIK + 2)
    assert lagi["jumlah"] == 1

    auth.hapus_percobaan_belum_terdaftar(
        catatan, "Mahasiswa", "L300260099")
    assert catatan == {}


def test_pembatasan_belum_terdaftar_di_ui(tmp_path, monkeypatch):
    monkeypatch.delenv("KODE_UNDANGAN_DOSEN", raising=False)
    at = _app(tmp_path / "uji.db")
    at.run()

    for i in range(auth.MAKS_PERCOBAAN_BELUM_TERDAFTAR):
        _masuk_mahasiswa(at, "L300260099")
        assert not at.exception
        assert [e.value for e in at.error] == [
            "NIM belum terdaftar. Silakan daftar dahulu di tab Daftar Akun."]

    # Percobaan berikutnya dari sesi yang sama dijeda singkat, dan NIM tidak
    # bisa ditebak berulang-ulang.
    _masuk_mahasiswa(at, "L300260099")
    pesan = " ".join(e.value for e in at.error)
    assert "Terlalu banyak percobaan masuk" in pesan
    assert "detik" in pesan


# ---------------------------------------------------------------------------
# 3. PESAN DI UI: PERAN, TAB, ISTILAH DOSEN WALI, PENDAFTARAN
# ---------------------------------------------------------------------------
def test_pesan_gagal_dan_belum_terdaftar_di_ui(tmp_path, monkeypatch):
    monkeypatch.delenv("KODE_UNDANGAN_DOSEN", raising=False)
    db_path = tmp_path / "uji.db"
    at = _app(db_path)
    at.run()

    # Tab "Daftar" berganti nama menjadi "Daftar Akun".
    assert [t.label for t in at.tabs] == ["Masuk", "Daftar Akun"]

    # Mahasiswa belum terdaftar.
    _masuk_mahasiswa(at, "L300260099")
    assert [e.value for e in at.error] == [
        "NIM belum terdaftar. Silakan daftar dahulu di tab Daftar Akun."]

    # Akun ada tapi password salah.
    _daftar_mahasiswa(db_path)
    at2 = _app(db_path)
    at2.run()
    _masuk_mahasiswa(at2, "L300260046", "salah12345")
    assert [e.value for e in at2.error] == ["NIM atau password salah"]

    # Dosen wali: pesan gagal memakai "Username" dan label "Dosen Wali".
    at3 = _app(db_path)
    at3.run()
    at3.segmented_control(key="auth_peran").set_value("Dosen").run()
    assert not at3.exception
    assert "Dosen Wali" in " ".join(
        at3.segmented_control(key="auth_peran").options)
    assert "Akun Dosen Wali" in "\n".join(
        str(m.value) for m in at3.markdown)
    at3.text_input(key="auth_masuk_username").input("dosen.tidakada")
    at3.text_input(key="auth_masuk_sandi").input("rahasia123")
    at3.button(key="auth_tombol_masuk").click().run()
    assert [e.value for e in at3.error] == [
        "Username belum terdaftar. Silakan daftar dahulu di tab Daftar Akun."]

    # Penjelasan dosen wali hanya tampil saat peran Dosen Wali dipilih.
    teks_mhs = "\n".join(
        [str(m.value) for m in at.markdown]
        + [str(w.value) for w in at.info])
    assert "Akun ini untuk dosen wali yang ingin memantau mahasiswa" \
        not in teks_mhs
    teks_dosen = "\n".join(
        [str(m.value) for m in at3.markdown]
        + [str(w.value) for w in at3.info])
    assert "Akun ini untuk dosen wali yang ingin memantau mahasiswa " \
        "bimbingan. Mahasiswa tidak perlu mendaftar sebagai dosen." \
        in teks_dosen


def test_konstanta_nonaktif_mengubah_pesan_di_ui(tmp_path, monkeypatch):
    monkeypatch.setattr(auth, "TAMPILKAN_PESAN_BELUM_TERDAFTAR", False)
    at = _app(tmp_path / "uji.db")
    at.run()
    _masuk_mahasiswa(at, "L300260099")
    assert [e.value for e in at.error] == [
        "NIM atau password salah Belum punya akun? Daftar di tab Daftar Akun."]
    # Pesan belum terdaftar tidak muncul lagi.
    assert "NIM belum terdaftar" not in at.error[0].value


# ---------------------------------------------------------------------------
# 4. TIGA KONDISI PENDAFTARAN DOSEN WALI
# ---------------------------------------------------------------------------
def test_pendaftaran_dosen_wali_tiga_kondisi(tmp_path, monkeypatch):
    db_path = tmp_path / "uji.db"

    # a. Secret tidak ada -> info jelas, tombol Daftar nonaktif.
    monkeypatch.delenv("KODE_UNDANGAN_DOSEN", raising=False)
    at = _app(db_path)
    at.run()
    at.segmented_control(key="auth_peran").set_value("Dosen").run()
    info = " ".join(w.value for w in at.info)
    assert "Pendaftaran akun dosen wali belum diaktifkan oleh pengelola " \
        "aplikasi. Hubungi pengelola untuk mendapatkan kode undangan." in info
    assert "dosen belum dibuka" not in info.lower()
    tombol = [b for b in at.button if b.key == "auth_tombol_daftar"]
    assert tombol and tombol[0].disabled is True
    assert not any(t.key == "auth_daftar_undangan" for t in at.text_input)

    # b. Kode salah ditolak dengan pesan "Kode undangan salah."
    monkeypatch.setenv("KODE_UNDANGAN_DOSEN", "kode-rahasia-uji")
    at2 = _app(db_path)
    at2.run()
    at2.segmented_control(key="auth_peran").set_value("Dosen").run()
    label_undangan = [
        t.label for t in at2.text_input if t.key == "auth_daftar_undangan"]
    assert label_undangan == [
        "Kode undangan dosen wali (dari pengelola aplikasi)"]
    at2.text_input(key="auth_daftar_Dosen_nama").input("Dosen FKI")
    at2.text_input(key="auth_daftar_username").input("dosen.fki")
    at2.text_input(key="auth_daftar_Dosen_sandi").input("dosen12345")
    at2.text_input(key="auth_daftar_Dosen_ulangi").input("dosen12345")
    at2.text_input(key="auth_daftar_undangan").input("kode-salah")
    at2.button(key="auth_tombol_daftar").click().run()
    assert "Kode undangan salah." in " ".join(
        e.value for e in at2.error)
    # Nilai kode tidak ditampilkan di pesan galat.
    assert "kode-salah" not in " ".join(e.value for e in at2.error)
    assert "kode-rahasia-uji" not in " ".join(e.value for e in at2.error)

    # c. Kode benar -> akun dibuat dan kode pemulihan tampil.
    at2.text_input(key="auth_daftar_undangan").input("kode-rahasia-uji")
    at2.button(key="auth_tombol_daftar").click().run()
    assert not at2.exception
    assert "Simpan kode ini. Hanya tampil sekali." in "\n".join(
        str(m.value) for m in at2.markdown)
    assert any(c.label == "Saya sudah menyimpan kode ini"
               for c in at2.checkbox)


def test_secret_galat_pembacaan_bukan_tidak_ada(monkeypatch):
    """Galat pembacaan lain tidak boleh dianggap 'kode belum ada'."""
    import streamlit as st
    from streamlit.errors import StreamlitSecretNotFoundError

    class SecretsRusak:
        def __getitem__(self, nama):
            raise StreamlitSecretNotFoundError(
                "Error parsing secrets file at {path}: {error}",
                path="secrets.toml", error="TOML rusak",
                error_id="failed-parsing-secrets-file")

    monkeypatch.delenv("KODE_UNDANGAN_DOSEN", raising=False)
    monkeypatch.setattr(st, "secrets", SecretsRusak())
    assert auth.status_kode_undangan_dosen()["status"] == "galat"
    assert auth.kode_undangan_dosen() == ""
    assert auth.pendaftaran_dosen_dibuka() is False

    # Buat akun -> pesan galat konfigurasi, bukan "belum dibuka".
    store = auth.SQLiteAuthStore(":memory:")
    hasil = auth.buat_akun(
        "Dosen", "dosen.fki", "Dosen FKI", "dosen1234",
        kode_undangan="apa-saja", store=store)
    assert hasil["ok"] is False
    assert hasil["alasan"] == "konfigurasi_galat"
    assert "belum diaktifkan" not in hasil["pesan"]

    # Kunci tidak ada (KeyError) -> status tidak_ada.
    class SecretsTanpaKunci:
        def __getitem__(self, nama):
            raise KeyError(nama)

    monkeypatch.setattr(st, "secrets", SecretsTanpaKunci())
    assert auth.status_kode_undangan_dosen()["status"] == "tidak_ada"

    # Nilai kunci ada -> status ok, dipakai meski env kosong.
    class SecretsAda:
        def __getitem__(self, nama):
            return "kode-dari-secrets"

    monkeypatch.setattr(st, "secrets", SecretsAda())
    status = auth.status_kode_undangan_dosen()
    assert status["status"] == "ok"
    assert status["nilai"] == "kode-dari-secrets"
    assert auth.pendaftaran_dosen_dibuka() is True


# ---------------------------------------------------------------------------
# 5. TOMBOL KELUAR DI AKHIR SIDEBAR
# ---------------------------------------------------------------------------
def _sidebar_items(at):
    items = at.sidebar.children
    return [items[k] for k in sorted(items.keys())]


def _tombol_keluar_terakhir(at):
    items = _sidebar_items(at)
    tombol = [x for x in items if getattr(x, "type", None) == "button"]
    assert tombol, "Sidebar tidak memiliki tombol menu"
    assert tombol[-1].key == "tombol_keluar"
    assert tombol[-1].label == "🚪 Keluar"
    # Nama dan peran tampil tepat di atas tombol Keluar, dipisah garis tipis.
    indeks_keluar = [i for i, x in enumerate(items)
                     if getattr(x, "key", None) == "tombol_keluar"][0]
    sebelum = items[indeks_keluar - 1]
    assert getattr(sebelum, "type", None) == "markdown"
    assert "Pengguna" not in str(sebelum.value)
    ada_divider = any(getattr(x, "type", None) == "divider"
                      for x in items[:indeks_keluar])
    assert ada_divider


def test_tombol_keluar_di_akhir_sidebar_mahasiswa(tmp_path, monkeypatch):
    monkeypatch.delenv("KODE_UNDANGAN_DOSEN", raising=False)
    db_path = tmp_path / "uji.db"
    _daftar_mahasiswa(db_path, "L300260046", "Budi")
    at = _app(db_path)
    at.run()
    _masuk_mahasiswa(at)
    assert not at.exception
    assert at.session_state["auth_pengguna"]["peran"] == "Mahasiswa"
    _tombol_keluar_terakhir(at)
    items = _sidebar_items(at)
    indeks_keluar = [i for i, x in enumerate(items)
                     if getattr(x, "key", None) == "tombol_keluar"][0]
    identitas = str(items[indeks_keluar - 1].value)
    assert "Budi" in identitas
    assert "Mahasiswa" in identitas


def test_tombol_keluar_di_akhir_sidebar_dosen_wali(tmp_path, monkeypatch):
    monkeypatch.setenv("KODE_UNDANGAN_DOSEN", "kode-uji")
    db_path = tmp_path / "uji.db"
    auth.siapkan_tabel(auth.SQLiteAuthStore(db_path))
    auth.buat_akun("Dosen", "dosen.fki", "Dosen FKI", "dosen12345",
                   kode_undangan="kode-uji",
                   store=auth.SQLiteAuthStore(db_path))
    at = _app(db_path)
    at.run()
    at.segmented_control(key="auth_peran").set_value("Dosen").run()
    at.text_input(key="auth_masuk_username").input("dosen.fki")
    at.text_input(key="auth_masuk_sandi").input("dosen12345")
    at.button(key="auth_tombol_masuk").click().run()
    assert not at.exception
    _tombol_keluar_terakhir(at)
    items = _sidebar_items(at)
    indeks_keluar = [i for i, x in enumerate(items)
                     if getattr(x, "key", None) == "tombol_keluar"][0]
    identitas = str(items[indeks_keluar - 1].value)
    assert "Dosen FKI" in identitas
    # Peran ditampilkan sebagai "Dosen Wali", bukan "Dosen".
    assert "Dosen Wali" in identitas


# ---------------------------------------------------------------------------
# 6. KEJELASAN KELAS BIMBINGAN & MEJA PERWALIAN
# ---------------------------------------------------------------------------
def test_kelas_bimbingan_penjelasan_opsional_dan_tidak_resmi(tmp_path):
    db_path = tmp_path / "uji.db"
    _daftar_mahasiswa(db_path, "L300260046", "Budi")
    at = _app(db_path)
    at.run()
    _masuk_mahasiswa(at)
    at.sidebar.button(key="nav_kelas-bimbingan").click().run()
    assert not at.exception
    teks = "\n".join(
        [str(x.value) for x in at.info]
        + [str(x.value) for x in at.caption]
        + [str(x.value) for x in at.markdown])
    assert "OPSIONAL" in teks
    assert "dosen wali hanya bisa melihat datamu setelah kamu menyetujui" \
        in teks.lower()
    assert "tidak terhubung ke data resmi BAAK atau fakultas" in teks


def test_meja_perwalian_tanpa_kelas_keadaan_kosong_ramah(tmp_path):
    db_path = tmp_path / "uji.db"
    _daftar_mahasiswa(db_path, "L300260046", "Budi")
    at = _app(db_path)
    at.run()
    _masuk_mahasiswa(at)
    at.sidebar.button(key="nav_meja-perwalian").click().run()
    assert not at.exception
    assert [t.value for t in at.title] == ["📨 Meja Perwalian"]
    assert not at.error
    pesan = " ".join(str(x.value) for x in at.info)
    assert "Fitur ini aktif setelah kamu bergabung ke kelas bimbingan. " \
        "Buka menu Kelas Bimbingan untuk memasukkan kode kelas dari dosen " \
        "wali." in pesan
    tombol = [b for b in at.button if b.key == "mhs_meja_ke_kelas"]
    assert tombol and tombol[0].label == "Buka Kelas Bimbingan"
    # Tombol mengarah ke halaman Kelas Bimbingan.
    tombol[0].click().run()
    assert not at.exception
    assert [t.value for t in at.title] == ["🎓 Kelas Bimbingan"]

    # Keadaan kosong yang sama di panel Skenario Semester Depan.
    at.sidebar.button(key="nav_skenario-semester-depan").click().run()
    assert not at.exception
    pesan_skenario = " ".join(str(x.value) for x in at.info)
    assert "Fitur ini aktif setelah kamu bergabung ke kelas bimbingan." \
        in pesan_skenario
    assert not any(b.key == "skn_kirim_rencana" for b in at.button)
    assert any(b.key == "skn_ke_kelas_bimbingan" for b in at.button)


def test_beranda_dosen_wali_keterangan_kelas_dan_meja(tmp_path, monkeypatch):
    monkeypatch.setenv("KODE_UNDANGAN_DOSEN", "kode-uji")
    db_path = tmp_path / "uji.db"
    auth.siapkan_tabel(auth.SQLiteAuthStore(db_path))
    auth.buat_akun("Dosen", "dosen.fki", "Dosen FKI", "dosen12345",
                   kode_undangan="kode-uji",
                   store=auth.SQLiteAuthStore(db_path))
    at = _app(db_path)
    at.run()
    at.segmented_control(key="auth_peran").set_value("Dosen").run()
    at.text_input(key="auth_masuk_username").input("dosen.fki")
    at.text_input(key="auth_masuk_sandi").input("dosen12345")
    at.button(key="auth_tombol_masuk").click().run()
    assert not at.exception
    teks = "\n".join(
        [str(x.value) for x in at.info]
        + [str(x.value) for x in at.markdown]
        + [str(x.value) for x in at.caption])
    assert "Kelas Bimbingan" in teks
    assert "Meja Perwalian" in teks
    assert "kode kelas" in teks
    assert "rencana studi" in teks
