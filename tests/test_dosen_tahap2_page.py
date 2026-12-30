"""Uji AppTest sisi DOSEN Tahap 2 + panel mahasiswa (Meja Perwalian,
Simulasi Bantuan, Lembar Bimbingan, Peta Panas IP)."""

from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import auth  # noqa: E402
import db  # noqa: E402
import kelas  # noqa: E402
import perwalian  # noqa: E402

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
    path = tmp_path / "uji_t2_app.db"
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

    for i in range(1, 4):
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
            db.tambah_mata_kuliah(sid, f"MK{j}", 3, "A" if j < 5 else "B",
                                  db_path=path_mhs)
        kelas.ajukan_gabung(kode, nim, True)
        kelas.setujui_permintaan("dosen.fki", kelas_id, nim)

    return {"db_path": str(path), "kelas_id": kelas_id, "kode": kode}


def _masuk_dosen(siapkan, dosen="dosen.fki"):
    return _app(siapkan["db_path"], "Dosen", dosen, "dosen12345")


# ---------------------------------------------------------------------------
# MENU BIMBING & BERANDA DOSEN
# ---------------------------------------------------------------------------
def test_menu_bimbing_ada_dan_beranda_menampilkan_kiriman(siapkan):
    perwalian.kirim_rencana(
        "L300260001", siapkan["kelas_id"],
        [{"nama": "Algoritma", "sks": 3, "nilai_target": "A"}], 3, 3.6,
        "Catatan uji")
    at = _masuk_dosen(siapkan)
    assert not at.exception
    kunci = [b.key for b in at.sidebar.button]
    for key in ("nav_dosen_meja_perwalian_dosen",
                "nav_dosen_ruang_simulasi_bantuan",
                "nav_dosen_lembar_bimbingan",
                "nav_dosen_peta_panas"):
        assert key in kunci
    label_sidebar = "\n".join(str(m.value) for m in at.sidebar.markdown)
    assert "BIMBING" in label_sidebar
    md = "\n".join(str(m.value) for m in at.markdown)
    assert "Kiriman rencana" in md
    assert "Mahasiswa Uji 1" in md


# ---------------------------------------------------------------------------
# MEJA PERWALIAN DOSEN
# ---------------------------------------------------------------------------
def test_meja_perwalian_dosen_setujui_dan_revisi(siapkan):
    kirim = perwalian.kirim_rencana(
        "L300260001", siapkan["kelas_id"],
        [{"nama": "Algoritma", "sks": 3, "nilai_target": "A"}], 3, 3.6,
        "Mohon bimbingan")
    at = _masuk_dosen(siapkan)
    at.sidebar.button(key="nav_dosen_meja_perwalian_dosen").click().run()
    assert not at.exception
    assert [t.value for t in at.title] == ["📨 Meja Perwalian"]
    teks = _teks(at)
    assert "Data diisi sendiri oleh mahasiswa, bukan data resmi BAAK" in teks
    assert any(s.key == "dosen_filter_kiriman" for s in at.selectbox)
    assert any(s.key == "dosen_pilih_kiriman" for s in at.selectbox)
    teks = _teks(at)
    assert "Mahasiswa Uji 1" in teks
    assert "Ringkasan kondisi akademik" in teks
    assert "tidak dapat diubah dosen wali" in teks

    # Setujui lewat UI.
    at.text_area(key="dosen_komentar_kiriman").input("Disetujui, lanjutkan.")
    [b for b in at.button if b.key == "dosen_setujui_kiriman"][0].click().run()
    assert not at.exception
    hasil = perwalian.daftar_kiriman_dosen("dosen.fki")[0]
    assert hasil["status"] == "disetujui"
    assert hasil["komentar_dosen"] == "Disetujui, lanjutkan."
    # Isi rencana tidak berubah.
    assert hasil["rencana"]["mata_kuliah"][0]["nama"] == "Algoritma"

    # Perlu revisi tanpa komentar ditolak; dengan komentar berhasil.
    kirim2 = perwalian.kirim_rencana(
        "L300260002", siapkan["kelas_id"],
        [{"nama": "Basis Data", "sks": 3}], 3, 3.2)
    at.sidebar.button(key="nav_dosen_meja_perwalian_dosen").click().run()
    pilih = at.selectbox(key="dosen_pilih_kiriman")
    opsi = [o for o in pilih.options if "Mahasiswa Uji 2" in o][0]
    pilih.set_value(opsi).run()
    at.text_area(key="dosen_komentar_kiriman").input("").run()
    [b for b in at.button if b.key == "dosen_revisi_kiriman"][0].click().run()
    assert "komentar" in " ".join(e.value for e in at.error).lower()

    at.text_area(key="dosen_komentar_kiriman").input("Tambah catatan.").run()
    [b for b in at.button if b.key == "dosen_revisi_kiriman"][0].click().run()
    assert not at.exception
    status2 = [k for k in perwalian.daftar_kiriman_dosen("dosen.fki")
               if k["id"] == kirim2["id"]][0]
    assert status2["status"] == "perlu_revisi"
    assert status2["komentar_dosen"] == "Tambah catatan."


def test_meja_perwalian_jejak_akses_tercatat(siapkan):
    kiriman = perwalian.kirim_rencana(
        "L300260001", siapkan["kelas_id"],
        [{"nama": "Algoritma", "sks": 3}], 3, 3.6)
    at = _masuk_dosen(siapkan)
    at.sidebar.button(key="nav_dosen_meja_perwalian_dosen").click().run()
    assert not at.exception
    jejak = db.jejak_akses_untuk_mahasiswa("L300260001")
    assert any(j["halaman"] == "Meja Perwalian" for j in jejak)


def test_meja_perwalian_dosen_lain_tidak_melihat(siapkan):
    perwalian.kirim_rencana(
        "L300260001", siapkan["kelas_id"],
        [{"nama": "Algoritma", "sks": 3}], 3, 3.6)
    # Dosen lain punya kelas sendiri, tetapi tidak melihat kiriman mahasiswa
    # yang bukan anggota aktif kelasnya.
    kelas.buat_kelas("dosen.lain", "Kelas Lain", "2026/2027")
    at = _masuk_dosen(siapkan, "dosen.lain")
    at.sidebar.button(key="nav_dosen_meja_perwalian_dosen").click().run()
    assert not at.exception
    teks = _teks(at)
    assert "Belum ada kiriman rencana pada filter ini" in teks
    assert "Mahasiswa Uji 1" not in teks


# ---------------------------------------------------------------------------
# RUANG SIMULASI BANTUAN
# ---------------------------------------------------------------------------
def test_ruang_simulasi_label_dan_salin_saran(siapkan):
    at = _masuk_dosen(siapkan)
    at.sidebar.button(key="nav_dosen_ruang_simulasi_bantuan").click().run()
    assert not at.exception
    assert [t.value for t in at.title] == ["🧪 Ruang Simulasi Bantuan"]
    md = "\n".join(str(m.value) for m in at.markdown)
    assert "Simulasi, tidak mengubah data mahasiswa" in md
    assert "Data diisi sendiri oleh mahasiswa, bukan data resmi BAAK" in md

    [b for b in at.button if b.key == "dosen_jalankan_simulasi"][0].click().run()
    assert not at.exception
    assert any(b.key == "dosen_salin_saran" for b in at.button)
    [b for b in at.button if b.key == "dosen_salin_saran"][0].click().run()
    assert not at.exception
    saran = at.session_state["dosen_saran_teks"]
    assert "Simulasi, tidak mengubah data mahasiswa" in saran
    assert "IPK" in saran and "Predikat" in saran


def test_ruang_simulasi_dosen_lain_kosong(siapkan):
    at = _masuk_dosen(siapkan, "dosen.lain")
    at.sidebar.button(key="nav_dosen_ruang_simulasi_bantuan").click().run()
    assert not at.exception
    assert "Belum ada kelas" in _teks(at)


# ---------------------------------------------------------------------------
# LEMBAR BIMBINGAN & PETA PANAS
# ---------------------------------------------------------------------------
def test_lembar_bimbingan_unduh_pdf_dan_jejak(siapkan):
    at = _masuk_dosen(siapkan)
    at.sidebar.button(key="nav_dosen_lembar_bimbingan").click().run()
    assert not at.exception
    assert [t.value for t in at.title] == ["📄 Lembar Bimbingan"]
    teks = _teks(at)
    assert "Data diisi sendiri oleh mahasiswa, bukan data resmi BAAK" in teks
    [b for b in at.button if b.key == "dosen_buat_lembar"][0].click().run()
    assert not at.exception
    unduhan = at.get("download_button")
    assert unduhan
    assert any("Lembar Bimbingan" in u.proto.label for u in unduhan)
    assert any(j["halaman"] == "Lembar Bimbingan"
               for j in db.jejak_akses_untuk_mahasiswa("L300260001"))


def test_peta_panas_menampilkan_grafik_dan_jejak(siapkan):
    at = _masuk_dosen(siapkan)
    at.sidebar.button(key="nav_dosen_peta_panas").click().run()
    assert not at.exception
    assert [t.value for t in at.title] == ["🗺️ Peta Panas IP"]
    md = "\n".join(str(m.value) for m in at.markdown)
    assert "Data diisi sendiri oleh mahasiswa, bukan data resmi BAAK" in md
    assert any(s.key == "dosen_panas_urut" for s in at.selectbox)
    # Grafik Altair tampil.
    assert len(at.get("vega_lite_chart")) >= 1
    # Semua mahasiswa aktif di kelas punya jejak akses dari peta.
    for nim in ("L300260001", "L300260002", "L300260003"):
        assert any(j["halaman"] == "Peta Panas IP"
                   for j in db.jejak_akses_untuk_mahasiswa(nim))


# ---------------------------------------------------------------------------
# SISI MAHASISWA: KIRIM KE DOSEN WALI & MEJA PERWALIAN
# ---------------------------------------------------------------------------
def test_mahasiswa_kirim_rencana_dari_skenario_dan_lihat_balasan(siapkan):
    at = _app(siapkan["db_path"], "Mahasiswa", "L300260001", "rahasia123")
    assert not at.exception
    assert "nav_meja-perwalian" in [b.key for b in at.sidebar.button]

    at.sidebar.button(key="nav_skenario-semester-depan").click().run()
    assert not at.exception
    assert any(b.key == "skn_kirim_rencana" for b in at.button)
    at.text_area(key="skn_catatan_dosen").input("Target IP 3.6").run()
    [b for b in at.button if b.key == "skn_kirim_rencana"][0].click().run()
    assert not at.exception
    terbaru = perwalian.kiriman_terbaru_mahasiswa("L300260001")
    assert terbaru is not None
    assert terbaru["catatan_mahasiswa"] == "Target IP 3.6"
    assert terbaru["status"] == "menunggu"
    teks = _teks(at)
    assert "Status kiriman terakhir" in teks
    assert "Menunggu" in teks

    # Dosen memberi balasan; mahasiswa melihatnya di Meja Perwalian & Beranda.
    perwalian.putuskan_kiriman(
        "dosen.fki", terbaru["id"], "disetujui", "Setuju, semangat.")
    at.run()
    at.sidebar.button(key="nav_meja-perwalian").click().run()
    assert not at.exception
    assert [t.value for t in at.title] == ["📨 Meja Perwalian"]
    teks = _teks(at)
    assert "Disetujui" in teks
    assert "Setuju, semangat." in teks

    at.sidebar.button(key="nav_beranda").click().run()
    assert not at.exception
    teks_beranda = _teks(at)
    assert "Rencana ke dosen wali" in teks_beranda
    assert "Setuju, semangat." in teks_beranda


def test_mahasiswa_tanpa_kelas_aktif_tidak_bisa_kirim(siapkan):
    auth.buat_akun("Mahasiswa", "L300260099", "Tanpa Kelas", "rahasia123",
                   store=auth.SQLiteAuthStore(siapkan["db_path"]))
    at = _app(siapkan["db_path"], "Mahasiswa", "L300260099", "rahasia123")
    at.sidebar.button(key="nav_skenario-semester-depan").click().run()
    assert not at.exception
    assert "belum berstatus aktif di kelas" in _teks(at)
    assert not any(b.key == "skn_kirim_rencana" for b in at.button)


def test_mahasiswa_tidak_melihat_menu_dosen(siapkan):
    at = _app(siapkan["db_path"], "Mahasiswa", "L300260001", "rahasia123")
    assert not at.exception
    kunci = [b.key for b in at.sidebar.button]
    assert not any("nav_dosen" in str(k) for k in kunci)
    judul = [t.value for t in at.title]
    assert "📨 Meja Perwalian" not in judul
    assert "🏠 Beranda Dosen Wali" not in judul
