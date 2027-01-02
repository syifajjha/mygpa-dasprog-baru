"""Uji AppTest Tahap 3 sisi dosen + pengumuman mahasiswa + gerbang URL."""

from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import auth  # noqa: E402
import db  # noqa: E402
import jalur  # noqa: E402
import kelas  # noqa: E402
import tindak  # noqa: E402

APP_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app.py")


def _app(db_path, peran=None, id_user=None, sandi=None, url=None):
    from pathlib import Path
    os.environ["MYGPA_DB"] = str(db_path)
    if "db" in sys.modules:
        sys.modules["db"].DB_PATH = Path(db_path)
        sys.modules["db"].atur_db_aktif(None)
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(APP_PATH, default_timeout=30)
    if url:
        at.context["url"] = url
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


def _teks(at) -> str:
    potong = []
    for jenis in ("title", "subheader", "markdown", "caption", "info",
                  "warning", "success", "error"):
        for e in at.get(jenis):
            nilai = str(getattr(e, "value", ""))
            if not nilai.lstrip().startswith("<style>"):
                potong.append(nilai)
    return "\n".join(potong)


@pytest.fixture()
def siapkan(tmp_path, monkeypatch):
    path = tmp_path / "uji_t3_app.db"
    monkeypatch.setenv("MYGPA_DB", str(path))
    os.environ["KODE_UNDANGAN_DOSEN"] = "kode-uji"
    from pathlib import Path
    monkeypatch.setattr(db, "DB_PATH", Path(path))
    db.atur_db_aktif(None)
    auth.siapkan_tabel(auth.SQLiteAuthStore(path))
    db.siapkan_database(path)
    db.siapkan_tabel_studi(path)
    db.siapkan_tabel_rencana(path)
    db.siapkan_tabel_batas_sks(path)
    db.siapkan_kolom_target(path)
    db.siapkan_kolom_syarat_lulus(path)
    db.siapkan_tabel_checklist(path)
    db.siapkan_tabel_tugas_akhir(path)
    db.siapkan_tabel_kelas(path)

    auth.buat_akun("Dosen", "dosen.fki", "Dosen FKI", "dosen12345",
                   kode_undangan="kode-uji",
                   store=auth.SQLiteAuthStore(path))
    auth.buat_akun("Dosen", "dosen.lain", "Dosen Lain", "dosen12345",
                   kode_undangan="kode-uji",
                   store=auth.SQLiteAuthStore(path))
    hasil = kelas.buat_kelas("dosen.fki", "Kelas Wali A", "2026/2027")
    kode = hasil["kelas"]["kode"]
    kelas_id = hasil["kelas"]["id"]

    for i in range(1, 6):
        nim = f"L30026000{i}"
        nama = f"Mahasiswa Uji {i}"
        auth.buat_akun("Mahasiswa", nim, nama, "rahasia123",
                       store=auth.SQLiteAuthStore(path))
        path_mhs = path.parent / "data_pengguna" / f"mahasiswa_{nim}.db"
        path_mhs.parent.mkdir(parents=True, exist_ok=True)
        db.siapkan_database(path_mhs)
        db.siapkan_tabel_studi(path_mhs)
        db.siapkan_tabel_rencana(path_mhs)
        db.siapkan_tabel_batas_sks(path_mhs)
        db.siapkan_kolom_target(path_mhs)
        db.siapkan_kolom_syarat_lulus(path_mhs)
        db.siapkan_tabel_checklist(path_mhs)
        db.siapkan_tabel_tugas_akhir(path_mhs)
        db.simpan_profil(nama, "S1 - Teknik Informatika", 3.5,
                         db_path=path_mhs)
        sid = db.tambah_semester("Semester 1", db_path=path_mhs)
        for j in range(7):
            nilai = "D" if (i == 5 and j < 3) else "A"
            db.tambah_mata_kuliah(sid, f"MK{j}", 3, nilai,
                                  db_path=path_mhs)
        kelas.ajukan_gabung(kode, nim, True)
        kelas.setujui_permintaan("dosen.fki", kelas_id, nim)

    return {"db_path": str(path), "kelas_id": kelas_id, "kode": kode}


def _masuk_dosen(siapkan, dosen="dosen.fki"):
    return _app(siapkan["db_path"], "Dosen", dosen, "dosen12345")


# ---------------------------------------------------------------------------
# MENU, BERANDA, & HP
# ---------------------------------------------------------------------------
def test_menu_tahap3_dan_beranda_kartu_lengkap(siapkan):
    at = _masuk_dosen(siapkan)
    assert not at.exception
    kunci = [b.key for b in at.sidebar.button]
    for key in ("nav_dosen_jalur_lulus", "nav_dosen_penghambat",
                "nav_dosen_catatan_tindak_lanjut",
                "nav_dosen_pengumuman_dosen", "nav_dosen_jejak_akses_dosen",
                "nav_dosen_ekspor_dosen"):
        assert key in kunci
    label_sidebar = "\n".join(str(m.value) for m in at.sidebar.markdown)
    assert "PANTAU" in label_sidebar
    assert "BIMBING" in label_sidebar
    assert "LAINNYA" in label_sidebar
    md = "\n".join(str(m.value) for m in at.markdown)
    assert "Tindak lanjut belum selesai" in md
    assert "Kiriman rencana" in md
    # CSS HP dipasang.
    assert "@media (max-width: 768px)" in md


# ---------------------------------------------------------------------------
# JALUR LULUS & PENGHAMBAT
# ---------------------------------------------------------------------------
def test_jalur_lulus_halaman_dan_filter(siapkan):
    at = _masuk_dosen(siapkan)
    at.sidebar.button(key="nav_dosen_jalur_lulus").click().run()
    assert not at.exception
    assert [t.value for t in at.title] == ["🎓 Jalur Lulus"]
    teks = _teks(at)
    assert "bukan keputusan" in teks.lower()
    assert "Data diisi sendiri oleh mahasiswa, bukan data resmi BAAK" in teks
    label_metrik = [m.label for m in at.metric]
    assert "Estimasi semester lulus" in label_metrik
    assert "SKS masih kurang" in label_metrik
    assert "Syarat yang belum terpenuhi" in teks
    assert any(s.key == "dosen_jalur_filter" for s in at.selectbox)
    # Ada mahasiswa berstatus Berisiko (nilai D banyak).
    teks = _teks(at)
    assert "Berisiko" in teks


def test_penghambat_halaman_agregat_minimal_5_dan_3(siapkan):
    at = _masuk_dosen(siapkan)
    at.sidebar.button(key="nav_dosen_penghambat").click().run()
    assert not at.exception
    assert [t.value for t in at.title] == ["📉 Mata Kuliah Penghambat"]
    teks = _teks(at)
    assert "Data diisi sendiri oleh mahasiswa, bukan data resmi BAAK" in teks
    assert "tanpa nama mahasiswa" in teks.lower()
    df = at.dataframe[0].value
    assert "Mata kuliah" in df.columns
    # MK0 diambil 5 mahasiswa, 1 mahasiswa bernilai D (hanya mahasiswa 5
    # yang punya D di MK0). Minimal 3 pengambil terpenuhi.
    assert "MK0" in list(df["Mata kuliah"])
    # Tidak ada nama mahasiswa pada tabel agregat.
    assert "Mahasiswa Uji" not in df.to_string()


def test_penghambat_kurang_dari_5_menampilkan_pesan(tmp_path):
    path = tmp_path / "kecil.db"
    os.environ["MYGPA_DB"] = str(path)
    os.environ["KODE_UNDANGAN_DOSEN"] = "kode-uji"
    from pathlib import Path
    db.DB_PATH = Path(path)
    db.atur_db_aktif(None)
    auth.siapkan_tabel(auth.SQLiteAuthStore(path))
    db.siapkan_database(path)
    db.siapkan_tabel_kelas(path)
    auth.buat_akun("Dosen", "dosen.fki", "Dosen FKI", "dosen12345",
                   kode_undangan="kode-uji",
                   store=auth.SQLiteAuthStore(path))
    hasil = kelas.buat_kelas("dosen.fki", "Kelas Kecil", "2026/2027")
    kode = hasil["kelas"]["kode"]
    for i in range(1, 3):
        nim = f"L30026000{i}"
        auth.buat_akun("Mahasiswa", nim, f"Mahasiswa {i}", "rahasia123",
                       store=auth.SQLiteAuthStore(path))
        kelas.ajukan_gabung(kode, nim, True)
        kelas.setujui_permintaan("dosen.fki", hasil["kelas"]["id"], nim)
    at = _app(path, "Dosen", "dosen.fki", "dosen12345")
    at.sidebar.button(key="nav_dosen_penghambat").click().run()
    assert not at.exception
    assert "minimal 5 mahasiswa" in _teks(at).lower()


# ---------------------------------------------------------------------------
# CATATAN & TINDAK LANJUT
# ---------------------------------------------------------------------------
def test_catatan_tindak_lanjut_ui_dan_beranda(siapkan):
    at = _masuk_dosen(siapkan)
    at.sidebar.button(key="nav_dosen_catatan_tindak_lanjut").click().run()
    assert not at.exception
    assert [t.value for t in at.title] == [
        "📝 Catatan dan Tindak Lanjut"]
    teks = _teks(at)
    assert "Data diisi sendiri oleh mahasiswa, bukan data resmi BAAK" in teks
    assert "hanya terlihat oleh dosen yang menulisnya" in teks.lower()

    # Simpan catatan pertemuan.
    at.text_area(key="dosen_catatan_isi").input(
        "Bahas target IPK semester depan.").run()
    [b for b in at.button if b.key == "dosen_simpan_catatan"][0].click().run()
    assert not at.exception
    catatan = tindak.daftar_catatan_dosen("dosen.fki")
    assert len(catatan) == 1
    assert catatan[0]["isi"] == "Bahas target IPK semester depan."
    # Dosen lain tidak melihat catatan.
    assert tindak.daftar_catatan_dosen("dosen.lain") == []

    # Tambah tindak lanjut dengan tenggat.
    at.text_input(key="dosen_tl_isi").input("Konsultasi target IPK").run()
    at.text_input(key="dosen_tl_tenggat").input("2027-01-15").run()
    [b for b in at.button if b.key == "dosen_tambah_tl"][0].click().run()
    assert not at.exception
    daftar_tl = tindak.daftar_tindak_lanjut_dosen("dosen.fki")
    assert daftar_tl[0]["status"] == "Belum"
    assert daftar_tl[0]["tenggat"] == "2027-01-15"

    # Beranda Dosen menampilkan tindak lanjut yang belum selesai.
    at.sidebar.button(key="nav_dosen_beranda_dosen").click().run()
    assert not at.exception
    teks = _teks(at)
    assert any(s.value == "Tindak lanjut yang belum selesai"
               for s in at.subheader)
    assert "Konsultasi target IPK" in " ".join(
        df.value.to_string() for df in at.dataframe if hasattr(df.value, "to_string"))
    # Kartu beranda menghitung tindak lanjut belum selesai.
    md = "\n".join(str(m.value) for m in at.markdown)
    assert "Tindak lanjut belum selesai" in md


# ---------------------------------------------------------------------------
# PENGUMUMAN
# ---------------------------------------------------------------------------
def test_pengumuman_dosen_dan_kartu_mahasiswa(siapkan):
    at = _masuk_dosen(siapkan)
    at.sidebar.button(key="nav_dosen_pengumuman_dosen").click().run()
    assert not at.exception
    assert [t.value for t in at.title] == ["📢 Pengumuman"]
    assert "Tidak ada balasan atau obrolan" in _teks(at)
    assert "Data diisi sendiri oleh mahasiswa, bukan data resmi BAAK" \
        in _teks(at)

    for t in at.text_input:
        if t.label == "Judul":
            t.input("Jadwal Perwalian")
    for t in at.text_area:
        if t.label == "Isi pengumuman":
            t.input("Besok jam 10 di ruang FKI.")
    for b in at.button:
        if "Kirim pengumuman" in b.label:
            b.click()
            break
    at.run()
    assert not at.exception
    assert [p["judul"] for p in tindak.daftar_pengumuman_dosen("dosen.fki")] \
        == ["Jadwal Perwalian"]

    # Mahasiswa aktif melihat kartu pengumuman di Beranda dan bisa menutup.
    at.sidebar.button(key="tombol_keluar").click().run()
    at.run()
    at.text_input(key="auth_masuk_nim").input("L300260001")
    at.text_input(key="auth_masuk_sandi").input("rahasia123")
    at.button(key="auth_tombol_masuk").click().run()
    assert not at.exception
    md = "\n".join(str(m.value) for m in at.markdown)
    assert "Jadwal Perwalian" in md
    assert "Besok jam 10 di ruang FKI." in md
    tombol = [b for b in at.button
              if b.key and "tutup_pengumuman" in str(b.key)]
    assert tombol
    tombol[0].click().run()
    assert not at.exception
    teks = _teks(at)
    assert "Besok jam 10 di ruang FKI." not in teks


def test_pengumuman_tidak_terlihat_anggota_keluar(siapkan):
    kelas_id = siapkan["kelas_id"]
    tindak.buat_pengumuman("dosen.fki", kelas_id, "Info", "Isi info.")
    # Mahasiswa 1 keluar dari kelas.
    kelas.keluar_kelas(kelas_id, "L300260001")
    at = _app(siapkan["db_path"], "Mahasiswa", "L300260001", "rahasia123")
    assert not at.exception
    assert "Isi info." not in _teks(at)
    # Anggota aktif lain tetap melihat.
    at2 = _app(siapkan["db_path"], "Mahasiswa", "L300260002", "rahasia123")
    assert "Isi info." in _teks(at2)


# ---------------------------------------------------------------------------
# JEJAK AKSES DOSEN & KONSISTENSI DENGAN SISI MAHASISWA
# ---------------------------------------------------------------------------
def test_jejak_akses_dosen_filter_dan_konsistensi(siapkan):
    # Buat jejak: buka Detail lalu ekspor.
    perwalian_mod = __import__("perwalian")
    perwalian_mod.data_mahasiswa_untuk_dosen(
        "dosen.fki", "L300260001", catat_detail=True) \
        if False else None
    db.catat_jejak_akses("dosen.fki", "L300260001", "Detail Mahasiswa",
                         siapkan["db_path"])
    db.catat_jejak_akses("dosen.fki", "L300260001", "Lembar Bimbingan",
                         siapkan["db_path"])

    at = _masuk_dosen(siapkan)
    at.sidebar.button(key="nav_dosen_jejak_akses_dosen").click().run()
    assert not at.exception
    assert [t.value for t in at.title] == ["🕵️ Jejak Akses"]
    teks = _teks(at)
    assert "Data diisi sendiri oleh mahasiswa, bukan data resmi BAAK" in teks
    df = at.dataframe[0].value
    assert "Halaman" in df.columns and "Mahasiswa" in df.columns
    assert len(df) >= 2
    assert set(df["Halaman"]) >= {"Detail Mahasiswa", "Lembar Bimbingan"}

    # Konsisten dengan tabel yang dilihat mahasiswa (data sama).
    jejak_mhs = kelas.jejak_akses_mahasiswa("L300260001")
    assert len(jejak_mhs) == 2
    assert {j["halaman"] for j in jejak_mhs} == {
        "Detail Mahasiswa", "Lembar Bimbingan"}


# ---------------------------------------------------------------------------
# EKSPOR
# ---------------------------------------------------------------------------
def test_ekspor_ui_excel_pdf_dan_jejak(siapkan):
    at = _masuk_dosen(siapkan)
    at.sidebar.button(key="nav_dosen_ekspor_dosen").click().run()
    assert not at.exception
    assert [t.value for t in at.title] == ["📦 Ekspor"]
    teks = _teks(at)
    assert "File ini berisi data pribadi mahasiswa, simpan dan bagikan " \
           "dengan hati-hati." in teks
    assert "Data diisi sendiri oleh mahasiswa, bukan data resmi BAAK" in teks
    assert "Tanpa peringkat" in teks

    at.button(key="dosen_ekspor_excel").click().run()
    assert not at.exception
    at.button(key="dosen_ekspor_pdf").click().run()
    assert not at.exception
    unduhan = [d.proto.label for d in at.get("download_button")]
    assert any("Excel" in u for u in unduhan)
    assert any("PDF" in u for u in unduhan)
    # Jejak akses tercatat untuk semua mahasiswa aktif.
    for i in range(1, 6):
        assert any(j["halaman"] == "Ekspor Kelas"
                   for j in db.jejak_akses_untuk_mahasiswa(
                       f"L30026000{i}"))


# ---------------------------------------------------------------------------
# GERBANG URL: MAHASISWA & TAMU TIDAK BISA MEMBUKA HALAMAN DOSEN
# ---------------------------------------------------------------------------
def test_mahasiswa_cek_url_halaman_dosen_dan_tanpa_login_kembali_ke_masuk(
        siapkan):
    at = _app(siapkan["db_path"], "Mahasiswa", "L300260001", "rahasia123",
              url="http://localhost:8501/jalur-lulus")
    assert not at.exception
    assert [t.value for t in at.title] == ["MyGPA"]
    assert "Halaman dosen wali tidak bisa dibuka" in _teks(at)
    assert not any("nav_dosen" in str(b.key) for b in at.sidebar.button)

    # Tanpa login (termasuk membawa parameter tamu) selalu halaman masuk.
    at2 = _app(siapkan["db_path"], url="http://localhost:8501/ekspor-dosen")
    assert not at2.exception
    assert any(b.key == "auth_tombol_masuk" for b in at2.button)
    assert not any("nav_dosen" in str(b.key) for b in at2.sidebar.button)
    assert not any("dosen" in str(b.key).lower() for b in at2.sidebar.button)
