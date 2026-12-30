"""Uji sisi DOSEN: menu perwalian, Profil Dosen, pembeda beranda mahasiswa."""

from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import auth  # noqa: E402
import db  # noqa: E402
import kelas  # noqa: E402

APP_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app.py")


def _app(db_path, peran=None, id_user=None, sandi=None):
    from pathlib import Path
    os.environ["MYGPA_DB"] = str(db_path)
    if "db" in sys.modules:
        sys.modules["db"].DB_PATH = Path(db_path)
        sys.modules["db"].atur_db_aktif(None)
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(APP_PATH, default_timeout=30)
    at.run()
    if peran == "Dosen":
        at.segmented_control(key="auth_peran").set_value("Dosen").run()
        at.text_input(key="auth_masuk_username").input(id_user)
    elif peran == "Mahasiswa":
        at.text_input(key="auth_masuk_nim").input(id_user)
    if peran:
        at.text_input(key="auth_masuk_sandi").input(sandi)
        at.button(key="auth_tombol_masuk").click().run()
    return at


@pytest.fixture()
def siapkan(tmp_path, monkeypatch):
    path = tmp_path / "uji_dosen_profil.db"
    monkeypatch.setenv("MYGPA_DB", str(path))
    os.environ["KODE_UNDANGAN_DOSEN"] = "kode-uji"
    from pathlib import Path
    monkeypatch.setattr(db, "DB_PATH", Path(path))
    db.atur_db_aktif(None)
    auth.siapkan_tabel(auth.SQLiteAuthStore(path))
    db.siapkan_database(path)
    db.siapkan_tabel_kelas(path)
    auth.buat_akun("Dosen", "dosen.fki", "Dosen FKI", "dosen12345",
                   kode_undangan="kode-uji",
                   store=auth.SQLiteAuthStore(path))
    auth.buat_akun("Mahasiswa", "L300260001", "Budi", "rahasia123",
                   store=auth.SQLiteAuthStore(path))
    kelas.buat_kelas("dosen.fki", "Kelas Wali A", "2026/2027")
    return str(path)


def test_menu_dosen_sesuai_perwalian_umum(siapkan):
    at = _app(siapkan, "Dosen", "dosen.fki", "dosen12345")
    assert not at.exception
    label = [b.label for b in at.sidebar.button]
    for judul in (
        "🏠 Beranda Dosen Wali", "👤 Profil Dosen", "📊 Ringkasan Kelas",
        "🏫 Kelas Bimbingan", "👥 Daftar Mahasiswa",
        "🚦 Lampu Lalu Lintas", "🗺️ Peta Panas IP", "🎓 Jalur Lulus",
        "📉 Mata Kuliah Penghambat", "📨 Meja Perwalian",
        "📝 Catatan & Tindak Lanjut", "📄 Lembar Bimbingan",
        "🧪 Ruang Simulasi Bantuan", "📢 Pengumuman", "📦 Ekspor",
        "🕵️ Jejak Akses", "⚙️ Pengaturan", "🔐 Keamanan Akun",
    ):
        assert judul in label, judul
    # Menu dosen tidak bercampur dengan menu mahasiswa.
    assert "📝 IP Semester" not in label
    assert "🧮 Nilai Akhir" not in label
    # Badge pembeda di sidebar dosen.
    md = "\n".join(str(m.value) for m in at.markdown)
    assert "DOSEN WALI" in md
    assert "--dosen-teal: #0d9488" in md


def test_beranda_dosen_dan_mahasiswa_dibedakan(siapkan):
    dosen = _app(siapkan, "Dosen", "dosen.fki", "dosen12345")
    assert [t.value for t in dosen.title] == ["🏠 Beranda Dosen Wali"]
    md_dosen = "\n".join(str(m.value) for m in dosen.markdown)
    assert "dosen-hero" in md_dosen
    assert "Pusat kendali perwalian akademik" in md_dosen
    assert any(s.value == "Aksi cepat" for s in dosen.subheader)

    mhs = _app(siapkan, "Mahasiswa", "L300260001", "rahasia123")
    assert [t.value for t in mhs.title] == ["MyGPA"]
    md_mhs = "\n".join(str(m.value) for m in mhs.markdown)
    assert "mhs-hero" in md_mhs
    assert "Beranda Mahasiswa" in md_mhs
    assert "Beranda Dosen Wali" not in md_mhs
    assert "dosen-hero" not in md_mhs


def test_profil_dosen_tampil_identitas_dan_edit(siapkan):
    at = _app(siapkan, "Dosen", "dosen.fki", "dosen12345")
    at.sidebar.button(key="nav_dosen_profil_dosen").click().run()
    assert not at.exception
    assert [t.value for t in at.title] == ["👤 Profil Dosen"]
    # Belum diisi -> formulir tampil.
    assert any(t.label == "Nama lengkap" for t in at.text_input)
    # Pilih fakultas dulu supaya program studi aktif.
    fak = [s for s in at.selectbox if s.label == "Fakultas"][0]
    fak.set_value(fak.options[1]).run()
    assert not at.exception
    prodi = [s for s in at.selectbox if s.label == "Program studi"][0]
    prodi_nilai = prodi.options[1]
    prodi.set_value(prodi_nilai).run()
    assert not at.exception
    # Isi nama lalu simpan dalam satu run lewat form submit.
    form_nama = [t for t in at.text_input if t.label == "Nama lengkap"][0]
    form_nama.input("Dr. Budi Santoso")
    [b for b in at.get("form_submit_button")][0].click().run()
    assert not at.exception
    # Setelah simpan -> identitas tampil, bukan formulir.
    metrik = {m.label: m.value for m in at.metric}
    assert metrik["Nama dosen"] == "Dr. Budi Santoso"
    assert metrik["Program studi"] == prodi_nilai
    assert any(b.label == "Edit Profile" for b in at.button)
    # Data tersimpan di SQLite dan tetap ada setelah aplikasi dimuat ulang.
    profil = db.ambil_profil_dosen("dosen.fki", siapkan)
    assert profil["nama"] == "Dr. Budi Santoso"
    assert profil["prodi"] == prodi_nilai
    at2 = _app(siapkan, "Dosen", "dosen.fki", "dosen12345")
    at2.sidebar.button(key="nav_dosen_profil_dosen").click().run()
    assert {m.label: m.value for m in at2.metric}["Nama dosen"] == \
        "Dr. Budi Santoso"
    # Edit Profile membuka formulir berisi data lama.
    at2.button(key="profil_dosen_tombol_edit").click().run()
    assert not at2.exception
    form_in = [t for t in at2.text_input if t.label == "Nama lengkap"][0]
    assert form_in.value == "Dr. Budi Santoso"
    form_in.input("Dr. Budi Baru")
    [b for b in at2.get("form_submit_button")][0].click().run()
    assert not at2.exception
    assert db.ambil_profil_dosen("dosen.fki", siapkan)["nama"] == \
        "Dr. Budi Baru"
    assert {m.label: m.value for m in at2.metric}["Nama dosen"] == \
        "Dr. Budi Baru"


def test_profil_dosen_unit_tersimpan(tmp_path):
    p = tmp_path / "profil.db"
    db.siapkan_database(p)
    db.siapkan_tabel_profil_dosen(p)
    assert db.ambil_profil_dosen("dosen.x", p)["nama"] == ""
    db.simpan_profil_dosen("Dosen.X", "Dr. X", "00112233", "Fakultas Teknik",
                           "S1 - Teknik Informatika", "x@ums.ac.id",
                           "Senin 09.00–11.00", db_path=p)
    profil = db.ambil_profil_dosen("dosen.x", p)
    assert profil["nama"] == "Dr. X"
    assert profil["nidn"] == "00112233"
    assert profil["prodi"] == "S1 - Teknik Informatika"
    assert profil["jam_konsultasi"] == "Senin 09.00–11.00"
    assert profil["diperbarui"]
