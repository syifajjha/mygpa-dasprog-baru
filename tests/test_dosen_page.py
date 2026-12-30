"""Uji AppTest sisi DOSEN Tahap 1 + menu mahasiswa 'Kelas Bimbingan'."""

from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import auth  # noqa: E402
import db  # noqa: E402
import kelas  # noqa: E402
import lampu  # noqa: E402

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
    if peran:
        if peran == "Dosen":
            at.segmented_control(key="auth_peran").set_value("Dosen").run()
            at.text_input(key="auth_masuk_username").input(id_user)
        else:
            at.text_input(key="auth_masuk_nim").input(id_user)
        at.text_input(key="auth_masuk_sandi").input(sandi)
        at.button(key="auth_tombol_masuk").click().run()
    return at


def _md(at) -> str:
    return "\n".join(str(m.value) for m in at.markdown)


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
    """Siapkan database dengan dosen, kelas, dan 5 mahasiswa aktif."""
    path = tmp_path / "uji_app_dosen.db"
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

    # 5 mahasiswa aktif dengan data bervariasi + 1 menunggu.
    nilai_list = [
        # Hijau
        [("Semester 1", [(f"A{i}", 3, "A") for i in range(1, 8)])],
        # Hijau
        [("Semester 1", [(f"A{i}", 3, "A") for i in range(1, 8)])],
        # Kuning (IPK < 2.75)
        [("Semester 1", [(f"A{i}", 3, "C") for i in range(1, 8)])],
        # Merah (IPK < 2.00)
        [("Semester 1", [(f"A{i}", 3, "D") for i in range(1, 8)])],
        # Belum ada data
        [],
    ]
    for i, daftar_sem in enumerate(nilai_list, start=1):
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
        for nama_sem, daftar_mk in daftar_sem:
            sid = db.tambah_semester(nama_sem, db_path=path_mhs)
            for kode_mk, sks, nilai in daftar_mk:
                db.tambah_mata_kuliah(sid, kode_mk, sks, nilai,
                                      db_path=path_mhs)
        kelas.ajukan_gabung(kode, nim, True)
        kelas.setujui_permintaan("dosen.fki", kelas_id, nim)

    # Mahasiswa ke-6 masih menunggu persetujuan.
    auth.buat_akun("Mahasiswa", "L300260006", "Mahasiswa Menunggu",
                   "rahasia123", store=auth.SQLiteAuthStore(path))
    kelas.ajukan_gabung(kode, "L300260006", True)

    return {"db_path": str(path), "kelas_id": kelas_id, "kode": kode}


def _masuk_dosen(siapkan, dosen="dosen.fki"):
    return _app(siapkan["db_path"], "Dosen", dosen, "dosen12345")


# ---------------------------------------------------------------------------
# BERANDA DOSEN
# ---------------------------------------------------------------------------
def test_beranda_dosen_kartu_perhatian_dan_navigasi(siapkan):
    at = _masuk_dosen(siapkan)
    assert not at.exception
    assert [t.value for t in at.title] == ["🏠 Beranda Dosen Wali"]

    # Sidebar dosen bergrup: UTAMA, KELAS, PANTAU, LAINNYA.
    label_sidebar = "\n".join(str(m.value) for m in at.sidebar.markdown)
    for grup in ("UTAMA", "KELAS", "PANTAU", "LAINNYA"):
        assert grup in label_sidebar
    kunci_menu = [b.key for b in at.sidebar.button]
    assert "nav_dosen_beranda_dosen" in kunci_menu
    assert "nav_dosen_ringkasan_kelas" in kunci_menu
    assert "nav_dosen_kelas_bimbingan_dosen" in kunci_menu
    assert "nav_dosen_daftar_mahasiswa" in kunci_menu
    assert "nav_dosen_lampu_lalu_lintas" in kunci_menu
    assert "nav_dosen_pengaturan_dosen" in kunci_menu
    assert any(b.label == "🚪 Keluar" for b in at.sidebar.button)

    md = _md(at)
    # Catatan wajib di semua halaman dosen.
    assert "Data diisi sendiri oleh mahasiswa, bukan data resmi BAAK" in md
    # Kartu "Perlu perhatian hari ini" dengan angka.
    assert any(s.value == "Perlu perhatian hari ini"
               for s in at.subheader)
    import re
    kartu = dict(
        (label, int(angka)) for angka, label in re.findall(
            r'dosen-kartu-angka[^>]*>(\d+)</div>'
            r'<div class="dosen-kartu-label">([^<]+)', md))
    assert kartu["Status merah"] == 1
    assert kartu["Status kuning"] == 1
    assert kartu["Permintaan bergabung"] == 1
    assert kartu["Belum mengisi data"] == 1
    # Tiap kartu punya tombol menuju halaman terkait.
    kunci_tombol = [b.key for b in at.button]
    assert "dosen_ke_lampu" in kunci_tombol
    assert "dosen_ke_lampu_kuning" in kunci_tombol
    assert "dosen_ke_kelas" in kunci_tombol
    assert "dosen_ke_daftar_belum" in kunci_tombol
    # Aksen hijau teal dipakai.
    assert "--dosen-teal: #0d9488" in md


def test_beranda_dosen_ajakan_saat_belum_punya_kelas(tmp_path):
    path = tmp_path / "kosong.db"
    os.environ["MYGPA_DB"] = str(path)
    os.environ["KODE_UNDANGAN_DOSEN"] = "kode-uji"
    from pathlib import Path
    db.DB_PATH = Path(path)
    db.atur_db_aktif(None)
    auth.siapkan_tabel(auth.SQLiteAuthStore(path))
    db.siapkan_database(path)
    db.siapkan_tabel_kelas(path)
    auth.buat_akun("Dosen", "dosen.baru", "Dosen Baru", "dosen12345",
                   kode_undangan="kode-uji",
                   store=auth.SQLiteAuthStore(path))
    at = _app(path, "Dosen", "dosen.baru", "dosen12345")
    assert not at.exception
    teks = _teks(at)
    assert "Belum ada kelas bimbingan" in teks
    assert "Buat kelas pertama" in " ".join(b.label for b in at.button)


# ---------------------------------------------------------------------------
# KELAS BIMBINGAN DOSEN
# ---------------------------------------------------------------------------
def test_kelas_bimbingan_dosen_setujui_dan_keluarkan(siapkan):
    at = _masuk_dosen(siapkan)
    at.sidebar.button(key="nav_dosen_kelas_bimbingan_dosen").click().run()
    assert not at.exception
    assert [t.value for t in at.title] == ["🏫 Kelas Bimbingan"]
    md = _md(at)
    assert siapkan["kode"] in md
    assert "Kode kelas" in md

    # Tombol setujui untuk permintaan menunggu.
    tombol_setujui = [b for b in at.button
                      if b.key == "dosen_setujui_1_L300260006"]
    assert tombol_setujui
    tombol_setujui[0].click().run()
    assert not at.exception
    assert kelas.dosen_boleh_melihat("dosen.fki", "L300260006") is True

    # Tombol keluarkan anggota aktif.
    tombol_keluarkan = [b for b in at.button
                        if b.key == "dosen_keluarkan_1_L300260001"]
    assert tombol_keluarkan
    tombol_keluarkan[0].click().run()
    assert not at.exception
    assert kelas.dosen_boleh_melihat("dosen.fki", "L300260001") is False

    # Tutup pendaftaran.
    at.button(key="dosen_tutup_1").click().run()
    assert not at.exception
    assert db.ambil_kelas(siapkan["kelas_id"])["terbuka"] == 0
    at.button(key="dosen_buka_1").click().run()
    assert db.ambil_kelas(siapkan["kelas_id"])["terbuka"] == 1

    # Buat ulang kode.
    kode_awal = db.ambil_kelas(siapkan["kelas_id"])["kode"]
    at.button(key="dosen_ganti_kode_1").click().run()
    assert not at.exception
    assert db.ambil_kelas(siapkan["kelas_id"])["kode"] != kode_awal


def test_dosen_bisa_membuat_kelas_baru_lewat_ui(tmp_path):
    path = tmp_path / "buat.db"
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
    at = _app(path, "Dosen", "dosen.fki", "dosen12345")
    at.sidebar.button(key="nav_dosen_kelas_bimbingan_dosen").click().run()
    at.text_input(key=None) if False else None
    for t in at.text_input:
        if t.label == "Nama kelas":
            t.input("Kelas Baru")
        if t.label == "Tahun ajaran":
            t.input("2026/2027")
    [b for b in at.button if b.label == "Buat kelas"][0].click().run()
    assert not at.exception
    assert kelas.daftar_kelas("dosen.fki")[0]["nama"] == "Kelas Baru"
    assert len(kelas.daftar_kelas("dosen.fki")[0]["kode"]) == 6


# ---------------------------------------------------------------------------
# DAFTAR MAHASISWA, DETAIL, & JEJAK AKSES
# ---------------------------------------------------------------------------
def test_daftar_mahasiswa_pencarian_filter_dan_detail(siapkan):
    at = _masuk_dosen(siapkan)
    at.sidebar.button(key="nav_dosen_daftar_mahasiswa").click().run()
    assert not at.exception
    assert [t.value for t in at.title] == ["👥 Daftar Mahasiswa"]
    assert "Data diisi sendiri oleh mahasiswa, bukan data resmi BAAK" \
        in _md(at)

    # Tabel awal memuat 5 mahasiswa aktif (termasuk yang belum ada data).
    df = at.dataframe[0].value
    assert len(df) == 5
    assert set(["Nama", "NIM", "IPK", "IP terakhir", "SKS lulus",
                "Status lampu", "Pembaruan terakhir"]).issubset(df.columns)
    assert any("Mahasiswa Uji 5" == n for n in df["Nama"])
    assert any("Belum ada data" in s for s in df["Status lampu"])

    # Pencarian nama.
    at.text_input(key="dosen_cari_mahasiswa").input("Uji 3").run()
    df2 = at.dataframe[0].value
    assert list(df2["NIM"]) == ["L300260003"]

    # Filter status merah.
    at.text_input(key="dosen_cari_mahasiswa").input("").run()
    sb = at.selectbox(key="dosen_filter_status_pilih")
    sb.set_value(lampu.STATUS_MERAH).run()
    df3 = at.dataframe[0].value
    assert list(df3["NIM"]) == ["L300260004"]

    # Pilih mahasiswa lalu buka Detail.
    at.selectbox(key="dosen_filter_status_pilih").set_value(
        "Semua status").run()
    pilih = at.selectbox(key="dosen_pilih_mahasiswa")
    opsi = [o for o in pilih.options if "L300260001" in o][0]
    pilih.set_value(opsi).run()
    at.button(key="dosen_buka_detail").click().run()
    assert not at.exception
    assert [t.value for t in at.title] == ["👁️ Detail Mahasiswa"]

    sub = [s.value for s in at.subheader]
    assert "Tren IP per semester" in sub
    assert "Nilai per semester" in sub
    assert "Target vs capaian" in sub
    assert "Syarat lulus yang belum terpenuhi" in sub
    assert "Data diisi sendiri oleh mahasiswa, bukan data resmi BAAK" \
        in _md(at)

    # Jejak akses tercatat.
    jejak = db.jejak_akses_dosen("dosen.fki")
    assert len(jejak) == 1
    assert jejak[0]["mahasiswa"] == "L300260001"
    assert jejak[0]["halaman"] == "Detail Mahasiswa"


def test_detail_menolak_mahasiswa_di_luar_kelas(siapkan):
    """Dosen tidak bisa membuka detail mahasiswa di luar kelasnya."""
    at = _masuk_dosen(siapkan)
    # Paksa sesi memilih NIM yang tidak ada di kelas dosen.fki.
    at.session_state["dosen_detail_nim"] = "L300260099"
    at.session_state["dosen_detail_kelas"] = siapkan["kelas_id"]
    at.run()
    # Arahkan ke halaman detail lewat navigasi halaman tersembunyi.
    halaman = at._tree if False else None
    # Membuka peran dosen lalu memanggil halaman detail lewat app tidak
    # possible langsung; uji lewat fungsi server-side sebagai penegas.
    assert kelas.data_mahasiswa_untuk_dosen(
        "dosen.fki", "L300260099", catat_detail=True) is None
    assert kelas.data_mahasiswa_untuk_dosen(
        "dosen.lain", "L300260001", catat_detail=True) is None


# ---------------------------------------------------------------------------
# LAMPU LALU LINTAS & RINGKASAN KELAS & PENGATURAN
# ---------------------------------------------------------------------------
def test_lampu_lalu_lintas_menampilkan_alasan_dan_legenda(siapkan):
    at = _masuk_dosen(siapkan)
    at.sidebar.button(key="nav_dosen_lampu_lalu_lintas").click().run()
    assert not at.exception
    assert [t.value for t in at.title] == ["🚦 Lampu Lalu Lintas"]
    md = _md(at)
    assert "Hijau" in md and "Kuning" in md and "Merah" in md
    assert "Belum ada data" in md
    # Alasan tertulis muncul.
    assert "IPK" in md and "di bawah batas" in md
    assert "Data diisi sendiri oleh mahasiswa, bukan data resmi BAAK" in md


def test_ringkasan_kelas_minimal_5_dan_tren(siapkan):
    at = _masuk_dosen(siapkan)
    at.sidebar.button(key="nav_dosen_ringkasan_kelas").click().run()
    assert not at.exception
    assert [t.value for t in at.title] == ["📊 Ringkasan Kelas"]
    teks = _teks(at)
    assert "Data belum cukup untuk ringkasan kelas" not in teks
    assert "Sebaran predikat" in teks
    assert "Tren rata-rata IP kelas per semester" in teks
    assert "Data diisi sendiri oleh mahasiswa, bukan data resmi BAAK" \
        in teks


def test_ringkasan_kelas_kurang_dari_5_menampilkan_pesan(tmp_path):
    path = tmp_path / "kurang.db"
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
    at.sidebar.button(key="nav_dosen_ringkasan_kelas").click().run()
    assert not at.exception
    teks = _teks(at)
    assert "Data belum cukup untuk ringkasan kelas" in teks


def test_pengaturan_ambang_simpan_dan_kembalikan_bawaan(siapkan):
    at = _masuk_dosen(siapkan)
    at.sidebar.button(key="nav_dosen_pengaturan_dosen").click().run()
    assert not at.exception
    assert [t.value for t in at.title] == ["⚙️ Pengaturan"]
    assert "Data diisi sendiri oleh mahasiswa, bukan data resmi BAAK" \
        in _md(at)
    assert any("Kembalikan ke bawaan" in b.label for b in at.button)

    # Ubah ambang IPK merah lewat number_input di dalam form.
    ni = [n for n in at.number_input if "batas merah" in n.label][0]
    ni.set_value(2.5)
    submit = [b for b in at.button if "Simpan ambang" in b.label]
    assert submit
    submit[0].click().run()
    assert not at.exception
    assert kelas.ambil_ambang("dosen.fki", siapkan["kelas_id"])[
        "ipk_merah"] == pytest.approx(2.5)

    at.button(key="dosen_ambang_bawaan").click().run()
    assert not at.exception
    assert kelas.ambil_ambang("dosen.fki", siapkan["kelas_id"])[
        "ipk_merah"] == pytest.approx(lampu.AMBANG_BAWAAN["ipk_merah"])


# ---------------------------------------------------------------------------
# SISI MAHASISWA: KELAS BIMBINGAN
# ---------------------------------------------------------------------------
def test_mahasiswa_menu_kelas_bimbingan_persetujuan_dan_keluar(tmp_path):
    path = tmp_path / "mhs.db"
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
    hasil = kelas.buat_kelas("dosen.fki", "Kelas Wali A", "2026/2027")
    kode = hasil["kelas"]["kode"]
    kelas_id = hasil["kelas"]["id"]
    auth.buat_akun("Mahasiswa", "L300260001", "Budi", "rahasia123",
                   store=auth.SQLiteAuthStore(path))

    at = _app(path, "Mahasiswa", "L300260001", "rahasia123")
    assert not at.exception
    # Menu baru di grup Lainnya.
    assert "nav_kelas-bimbingan" in [b.key for b in at.sidebar.button]
    at.sidebar.button(key="nav_kelas-bimbingan").click().run()
    assert not at.exception
    assert [t.value for t in at.title] == ["🎓 Kelas Bimbingan"]
    assert any(t.label == "Kode kelas" for t in at.text_input)

    # Kode salah.
    at.text_input(key="mhs_kode_kelas").input("ZZZZZZ").run()
    assert "tidak ditemukan" in _teks(at).lower()

    # Kode benar -> layar persetujuan dengan penjelasan data.
    at.text_input(key="mhs_kode_kelas").input(kode).run()
    teks = _teks(at)
    assert "Dosen wali" in teks
    assert "Dosen FKI" in teks
    assert "MELIHAT" in teks
    assert "Keluar dari kelas" not in teks  # belum bergabung
    persetujuan = at.checkbox(key="mhs_setuju_kelas")
    assert persetujuan.value is False
    # Tombol kirim nonaktif sebelum centang persetujuan.
    kirim = [b for b in at.button if b.key == "mhs_kirim_gabung"][0]
    assert kirim.disabled is True
    at.checkbox(key="mhs_setuju_kelas").check().run()
    kirim = [b for b in at.button if b.key == "mhs_kirim_gabung"][0]
    assert kirim.disabled is False
    kirim.click().run()
    assert not at.exception

    # Status menunggu persetujuan dosen.
    anggota = db.ambil_keanggotaan(kelas_id, "L300260001")
    assert anggota["status"] == "menunggu"
    teks = _teks(at)
    assert "Menunggu persetujuan dosen wali" in teks
    assert "Dosen FKI" in teks

    # Dosen menyetujui -> mahasiswa melihat status aktif & tombol keluar.
    kelas.setujui_permintaan("dosen.fki", kelas_id, "L300260001")
    at.run()
    teks = _teks(at)
    assert "Aktif" in teks
    assert any(b.label == "Keluar dari kelas" for b in at.button)

    # Setelah dosen membuka detail, mahasiswa melihat jejaknya.
    kelas.data_mahasiswa_untuk_dosen(
        "dosen.fki", "L300260001", catat_detail=True)
    at.run()
    teks = _teks(at)
    assert "Siapa yang membuka datamu dan kapan" in teks
    assert "Dosen FKI" in teks
    tabel_jejak = [d.value for d in at.dataframe]
    assert any("Detail Mahasiswa" in set(df["Halaman"])
               for df in tabel_jejak if "Halaman" in df.columns)

    # Keluar dari kelas lewat tombol.
    tombol_keluar = [b for b in at.button
                     if b.key == f"mhs_keluar_kelas_{kelas_id}"]
    assert tombol_keluar
    tombol_keluar[0].click().run()
    assert not at.exception
    assert db.ambil_keanggotaan(kelas_id, "L300260001")["status"] == "keluar"
    assert kelas.dosen_boleh_melihat("dosen.fki", "L300260001") is False
