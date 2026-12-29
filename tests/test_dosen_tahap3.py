"""Uji Tahap 3 sisi dosen: Jalur Lulus, Mata Kuliah Penghambat,
Catatan & Tindak Lanjut, Pengumuman, Jejak Akses, Ekspor kelas."""

from __future__ import annotations

import io
import os
import re
import sys

import pytest
from openpyxl import load_workbook

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import auth  # noqa: E402
import db  # noqa: E402
import excel_export  # noqa: E402
import jalur  # noqa: E402
import kelas  # noqa: E402
import pdf_export  # noqa: E402
import tindak  # noqa: E402


def _teks_pdf(pdf_bytes: bytes) -> str:
    import base64
    import zlib
    potongan = []
    for m in re.finditer(rb"stream\r?\n(.*?)endstream", pdf_bytes, re.S):
        isi = m.group(1).strip()
        try:
            data = zlib.decompress(base64.a85decode(isi, adobe=True))
        except Exception:
            continue
        for teks in re.findall(rb"\((.*?)\)\s*Tj", data, re.S):
            teks = teks.replace(b"\\(", b"(").replace(b"\\)", b")")
            teks = teks.replace(b"\\\\", b"\\")
            potongan.append(teks.decode("latin-1"))
    return "\n".join(potongan)


@pytest.fixture()
def db_path(tmp_path, monkeypatch):
    path = tmp_path / "uji_t3.db"
    monkeypatch.setenv("MYGPA_DB", str(path))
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
    return path


def _buat_akun(db_path, peran, id_user, nama, sandi="rahasia123"):
    store = auth.SQLiteAuthStore(db_path)
    if peran == "Dosen":
        os.environ["KODE_UNDANGAN_DOSEN"] = "kode-uji"
        try:
            auth.buat_akun(peran, id_user, nama, sandi,
                           kode_undangan="kode-uji", store=store)
        finally:
            os.environ.pop("KODE_UNDANGAN_DOSEN", None)
    else:
        auth.buat_akun(peran, id_user, nama, sandi, store=store)


def _isi_data(db_path, nim, nama="Mahasiswa Uji", daftar_semester=None,
              target=3.5):
    path_mhs = db_path.parent / "data_pengguna" / f"mahasiswa_{nim}.db"
    path_mhs.parent.mkdir(parents=True, exist_ok=True)
    db.siapkan_database(path_mhs)
    db.siapkan_tabel_studi(path_mhs)
    db.siapkan_tabel_rencana(path_mhs)
    db.siapkan_tabel_batas_sks(path_mhs)
    db.siapkan_kolom_target(path_mhs)
    db.siapkan_kolom_syarat_lulus(path_mhs)
    db.siapkan_tabel_checklist(path_mhs)
    db.siapkan_tabel_tugas_akhir(path_mhs)
    db.simpan_profil(nama, "S1 - Teknik Informatika", target,
                     db_path=path_mhs)
    db.simpan_target(None, target, "", None, db_path=path_mhs)
    daftar_semester = daftar_semester or [
        [("MK1", 3, "A"), ("MK2", 3, "A"), ("MK3", 3, "A"),
         ("MK4", 3, "A"), ("MK5", 3, "A"), ("MK6", 3, "A"),
         ("MK7", 3, "A")]]
    for indeks, daftar_mk in enumerate(daftar_semester, start=1):
        sid = db.tambah_semester(f"Semester {indeks}", db_path=path_mhs)
        for nama_mk, sks, nilai in daftar_mk:
            db.tambah_mata_kuliah(sid, nama_mk, sks, nilai, db_path=path_mhs)
    return path_mhs


def _siapkan_kelas(db_path, dosen="dosen.fki", nim_list=None,
                   semester_per_mahasiswa=None):
    _buat_akun(db_path, "Dosen", dosen, "Dosen FKI")
    hasil = kelas.buat_kelas(dosen, "Kelas Wali A", "2026/2027")
    kode = hasil["kelas"]["kode"]
    kelas_id = hasil["kelas"]["id"]
    nim_list = nim_list or ["L300260001", "L300260002", "L300260003",
                            "L300260004", "L300260005"]
    for i, nim in enumerate(nim_list):
        _buat_akun(db_path, "Mahasiswa", nim, f"Mahasiswa {i + 1}")
        daftar = None
        if semester_per_mahasiswa and nim in semester_per_mahasiswa:
            daftar = semester_per_mahasiswa[nim]
        _isi_data(db_path, nim, f"Mahasiswa {i + 1}", daftar)
        kelas.ajukan_gabung(kode, nim, True)
        kelas.setujui_permintaan(dosen, kelas_id, nim)
    return kelas_id, kode


# ---------------------------------------------------------------------------
# 1) JALUR LULUS
# ---------------------------------------------------------------------------
def _daftar_semester(semester: list[list[tuple[str, float, str]]]) -> list[dict]:
    hasil = []
    for i, mk_list in enumerate(semester, start=1):
        hasil.append({
            "nama": f"Semester {i}",
            "mk": [{"nama": nama, "sks": sks, "nilai": nilai}
                   for nama, sks, nilai in mk_list],
        })
    return hasil


def _satu_semester(nilai_mk: str, jumlah: int = 7) -> list[dict]:
    return [{"nama": f"Semester 1", "mk": [
        {"nama": f"MK{i}", "sks": 3, "nilai": nilai_mk}
        for i in range(1, jumlah + 1)]}]


def test_jalur_lulus_kategori_dan_alasan():
    # Di jalur: 3 semester x 21 SKS = 63 SKS, kecepatan nyata 21 -> estimasi 7.
    aman = _daftar_semester([
        [(f"A{i}", 3, "A") for i in range(7)],
        [(f"B{i}", 3, "A") for i in range(7)],
        [(f"C{i}", 3, "A") for i in range(7)],
    ])
    hasil = jalur.hitung_jalur_lulus(aman)
    assert hasil["kategori"] == jalur.KATEGORI_DI_JALUR
    assert hasil["estimasi_semester_lulus"] == 7
    assert hasil["sks_kurang"] == pytest.approx(144 - 63)
    assert hasil["catatan"] == jalur.CATATAN_PERKIRAAN
    assert "Estimasi lulus" in " ".join(hasil["alasan"])

    # Perlu dipercepat: 4 semester x 20 SKS = 80 SKS -> estimasi 8 (<= 9).
    sedang = _daftar_semester([
        [(f"{huruf}{i}", 4, "A") for i in range(1, 6)]
        for huruf in ("A", "B", "C", "D")
    ])
    lambat = jalur.hitung_jalur_lulus(sedang)
    assert lambat["estimasi_semester_lulus"] == 8
    assert lambat["kategori"] == jalur.KATEGORI_PERLU_DIPERCEPAT
    assert lambat["alasan"]

    # Berisiko: estimasi lebih dari 2 semester di atas batas normal.
    sangat_lambat = jalur.hitung_jalur_lulus(
        _daftar_semester([
            [(f"A{i}", 2, "A") for i in range(7)],
            [(f"B{i}", 2, "A") for i in range(7)],
        ]), sks_per_semester=11)
    assert sangat_lambat["kategori"] == jalur.KATEGORI_BERISIKO
    assert any("di atas batas normal" in a for a in sangat_lambat["alasan"])

    # Berisiko: ada nilai E.
    risiko = jalur.hitung_jalur_lulus(_satu_semester("E"))
    assert risiko["kategori"] == jalur.KATEGORI_BERISIKO
    assert any("bernilai E" in a for a in risiko["alasan"])
    assert risiko["tepat_waktu"] is False

    # Berisiko: total SKS nilai D melebihi batas (14 SKS).
    d_sks = _daftar_semester([
        [(f"A{i}", 3, "D") for i in range(7)],
    ])
    d_hasil = jalur.hitung_jalur_lulus(d_sks)
    assert d_hasil["kategori"] == jalur.KATEGORI_BERISIKO
    assert any("SKS nilai D" in a for a in d_hasil["alasan"])

    # Belum ada data.
    kosong = jalur.hitung_jalur_lulus([])
    assert kosong["kategori"] == jalur.KATEGORI_BELUM_DATA
    assert kosong["estimasi_semester_lulus"] is None


def test_jalur_lulus_memakai_calc_bukan_hitungan_baru():
    import calc
    semester = [
        [("A", 3, "A"), ("B", 3, "AB")],
    ]
    daftar = [{"nama": "Semester 1", "mk": [
        {"nama": "A", "sks": 3, "nilai": "A"},
        {"nama": "B", "sks": 3, "nilai": "AB"},
    ]}]
    hasil = jalur.hitung_jalur_lulus(daftar)
    assert hasil["sks_lulus"] == pytest.approx(
        calc.total_sks_lulus(daftar))
    assert hasil["sks_kurang"] == pytest.approx(
        calc.SYARAT_LULUS_DEFAULT["sks_lulus_target"]
        - calc.total_sks_lulus(daftar))


# ---------------------------------------------------------------------------
# 2) MATA KULIAH PENGHAMBAT (AMBANG 5 & 3, TANPA NAMA MAHASISWA)
# ---------------------------------------------------------------------------
def _mhs_dengan(nilai_mk):
    return {"nama": "X", "nim": "X", "daftar_semester": [
        {"nama": "Semester 1", "mk": [
            {"nama": k, "sks": 3, "nilai": v} for k, v in nilai_mk.items()]}]}


def test_penghambat_butuh_minimal_5_mahasiswa_berdata():
    empat = [
        _mhs_dengan({"Algoritma": "D", "Fisika": "A"}),
        _mhs_dengan({"Algoritma": "D", "Fisika": "A"}),
        _mhs_dengan({"Algoritma": "D", "Fisika": "A"}),
        _mhs_dengan({"Algoritma": "D", "Fisika": "A"}),
    ]
    hasil = jalur.hitung_penghambat(empat)
    assert hasil["cukup"] is False
    assert "minimal 5" in hasil["pesan"]
    assert hasil["mata_kuliah"] == []

    # Mahasiswa tanpa data nilai tidak dihitung ke ambang.
    lima_dengan_1_kosong = empat + [{"daftar_semester": [
        {"nama": "Semester 1", "mk": [{"nama": "Algoritma", "sks": 3,
                                       "nilai": "-"}]}]}]
    assert jalur.hitung_penghambat(lima_dengan_1_kosong)["cukup"] is False

    lima = empat + [_mhs_dengan({"Algoritma": "D", "Fisika": "A"})]
    hasil5 = jalur.hitung_penghambat(lima)
    assert hasil5["cukup"] is True
    baris = hasil5["mata_kuliah"][0]
    assert baris["nama"] == "Algoritma"
    assert baris["jumlah_pengambil"] == 5
    assert baris["jumlah_de"] == 5
    assert baris["jumlah_penghambat"] == 5
    # Tidak ada nama/NIM mahasiswa di hasil agregat.
    assert "nama_mahasiswa" not in baris
    assert "nim" not in baris
    assert "X" not in str(hasil5)


def test_penghambat_mk_hanya_tampil_bila_diambil_minimal_3():
    # 5 mahasiswa berdata: Algoritma diambil 3 orang (D), Fisika 2 orang (E).
    data = [
        _mhs_dengan({"Algoritma": "D", "Fisika": "E"}),
        _mhs_dengan({"Algoritma": "D", "Fisika": "E"}),
        _mhs_dengan({"Algoritma": "E"}),
        _mhs_dengan({"Statistika": "A"}),
        _mhs_dengan({"Statistika": "A"}),
    ]
    hasil = jalur.hitung_penghambat(data)
    assert hasil["cukup"] is True
    nama = [m["nama"] for m in hasil["mata_kuliah"]]
    assert "Algoritma" in nama
    assert "Fisika" not in nama  # hanya 2 pengambil
    algo = [m for m in hasil["mata_kuliah"] if m["nama"] == "Algoritma"][0]
    assert algo["jumlah_pengambil"] == 3
    assert algo["jumlah_de"] == 2
    assert algo["jumlah_e"] == 1
    assert algo["jumlah_penghambat"] == 3


def test_penghambat_menghitung_diulang_dan_urutan():
    # Diulang: nama sama muncul di dua semester untuk >=3 mahasiswa.
    def ulang(nilai_akhir):
        return {"daftar_semester": [
            {"nama": "Semester 1", "mk": [
                {"nama": "Algoritma", "sks": 3, "nilai": "E"}]},
            {"nama": "Semester 2", "mk": [
                {"nama": "Algoritma", "sks": 3, "nilai": nilai_akhir}]},
        ]}
    data = [ulang("C"), ulang("C"), ulang("C"),
            _mhs_dengan({"Algoritma": "A"}), _mhs_dengan({"Algoritma": "A"})]
    hasil = jalur.hitung_penghambat(data)
    algo = [m for m in hasil["mata_kuliah"] if m["nama"] == "Algoritma"][0]
    # Nilai terakhir C (bukan D/E), tetapi diulang oleh 3 mahasiswa.
    assert algo["jumlah_diulang"] == 3
    assert algo["jumlah_de"] == 0
    assert algo["jumlah_penghambat"] == 3
    assert algo["jumlah_pengambil"] == 5


# ---------------------------------------------------------------------------
# 3) CATATAN & TINDAK LANJUT (PRIVASI)
# ---------------------------------------------------------------------------
def test_catatan_hanya_terlihat_dosen_penulis(db_path):
    kelas_id, _ = _siapkan_kelas(db_path, nim_list=["L300260001"])
    _buat_akun(db_path, "Dosen", "dosen.lain", "Dosen Lain")
    hasil = tindak.tambah_catatan(
        "dosen.fki", kelas_id, "L300260001", "2027-01-05", "Pertemuan",
        "Bahas rencana semester depan.")
    assert hasil["ok"] is True
    assert len(tindak.daftar_catatan_dosen("dosen.fki")) == 1
    assert len(tindak.daftar_catatan_dosen("dosen.fki", "L300260001")) == 1
    # Dosen lain tidak melihat catatan.
    assert tindak.daftar_catatan_dosen("dosen.lain") == []
    assert tindak.daftar_catatan_dosen("dosen.lain", "L300260001") == []
    # Mahasiswa tidak punya fungsi/akses catatan; DB tidak menyediakan
    # pembacaan untuk mahasiswa (hanya dosen yang menulis).
    # Hapus oleh dosen lain ditolak.
    assert tindak.hapus_catatan("dosen.lain", hasil["id"]) is False
    assert tindak.hapus_catatan("dosen.fki", hasil["id"]) is True


def test_catatan_ditolak_untuk_mahasiswa_di_luar_kelas(db_path):
    kelas_id, _ = _siapkan_kelas(db_path, nim_list=["L300260001"])
    _buat_akun(db_path, "Mahasiswa", "L300260099", "Orang Luar")
    hasil = tindak.tambah_catatan(
        "dosen.fki", kelas_id, "L300260099", "2027-01-05", "Pertemuan",
        "Tidak boleh.")
    assert hasil["ok"] is False
    assert "aktif" in hasil["pesan"].lower()
    # Dosen lain tidak bisa menambah catatan di kelas bukan miliknya.
    _buat_akun(db_path, "Dosen", "dosen.lain", "Dosen Lain")
    hasil2 = tindak.tambah_catatan(
        "dosen.lain", kelas_id, "L300260001", "2027-01-05", "Pertemuan",
        "Tidak boleh.")
    assert hasil2["ok"] is False


def test_tindak_lanjut_status_dan_tenggat(db_path):
    kelas_id, _ = _siapkan_kelas(db_path, nim_list=["L300260001"])
    _buat_akun(db_path, "Dosen", "dosen.lain", "Dosen Lain")
    hasil = tindak.tambah_tindak_lanjut(
        "dosen.fki", kelas_id, "L300260001", "Konsultasi target IPK",
        "2027-01-15")
    assert hasil["ok"] is True
    daftar = tindak.daftar_tindak_lanjut_dosen("dosen.fki")
    assert daftar[0]["status"] == "Belum"
    assert daftar[0]["tenggat"] == "2027-01-15"
    assert tindak.jumlah_tindak_belum_selesai("dosen.fki") == 1
    assert tindak.daftar_tindak_lanjut_dosen("dosen.lain") == []

    # Status: Belum -> Proses (masih belum selesai) -> Selesai.
    assert tindak.perbarui_tindak_lanjut(
        "dosen.fki", hasil["id"], status="Proses")["ok"] is True
    assert tindak.jumlah_tindak_belum_selesai("dosen.fki") == 1
    assert tindak.perbarui_tindak_lanjut(
        "dosen.fki", hasil["id"], status="Selesai")["ok"] is True
    assert tindak.jumlah_tindak_belum_selesai("dosen.fki") == 0
    # Status tidak valid ditolak; dosen lain tidak bisa mengubah.
    assert tindak.perbarui_tindak_lanjut(
        "dosen.fki", hasil["id"], status="Aneh")["ok"] is False
    assert tindak.perbarui_tindak_lanjut(
        "dosen.lain", hasil["id"], status="Selesai")["ok"] is False
    # Tenggat opsional: bisa dikosongkan.
    assert tindak.perbarui_tindak_lanjut(
        "dosen.fki", hasil["id"], tenggat="")["ok"] is True
    assert tindak.daftar_tindak_lanjut_dosen("dosen.fki")[0]["tenggat"] == ""
    assert tindak.hapus_tindak_lanjut("dosen.lain", hasil["id"]) is False
    assert tindak.hapus_tindak_lanjut("dosen.fki", hasil["id"]) is True


# ---------------------------------------------------------------------------
# 4) PENGUMUMAN (HANYA ANGGOTA AKTIF, BISA DITUTUP)
# ---------------------------------------------------------------------------
def test_pengumuman_hanya_terlihat_anggota_aktif(db_path):
    kelas_id, kode = _siapkan_kelas(
        db_path, nim_list=["L300260001", "L300260002"])
    _buat_akun(db_path, "Mahasiswa", "L300260099", "Orang Luar")
    _buat_akun(db_path, "Mahasiswa", "L300260003", "Menunggu")
    kelas.ajukan_gabung(kode, "L300260003", True)
    # Belum disetujui -> status menunggu.

    hasil = tindak.buat_pengumuman(
        "dosen.fki", kelas_id, "Jadwal Perwalian",
        "Besok jam 10 di ruang FKI.", "2027-01-10")
    assert hasil["ok"] is True
    # Anggota aktif melihat.
    assert [p["judul"] for p in tindak.pengumuman_untuk_mahasiswa(
        "L300260001")] == ["Jadwal Perwalian"]
    assert [p["judul"] for p in tindak.pengumuman_untuk_mahasiswa(
        "L300260002")] == ["Jadwal Perwalian"]
    # Menunggu / orang luar / bukan anggota tidak melihat.
    assert tindak.pengumuman_untuk_mahasiswa("L300260003") == []
    assert tindak.pengumuman_untuk_mahasiswa("L300260099") == []

    # Keluar dari kelas -> tidak lagi melihat pengumuman.
    kelas.keluar_kelas(kelas_id, "L300260001")
    assert tindak.pengumuman_untuk_mahasiswa("L300260001") == []

    # Mahasiswa menutup kartu -> hilang hanya untuk dirinya sendiri.
    assert tindak.tutup_pengumuman(hasil["id"], "L300260002") is True
    assert tindak.pengumuman_untuk_mahasiswa("L300260002") == []
    # Orang luar tidak bisa menutup pengumuman kelas bukan miliknya.
    assert tindak.tutup_pengumuman(hasil["id"], "L300260099") is False

    # Dosen lain tidak bisa membuat/menghapus pengumuman kelas ini.
    _buat_akun(db_path, "Dosen", "dosen.lain", "Dosen Lain")
    assert tindak.buat_pengumuman(
        "dosen.lain", kelas_id, "X", "Y")["ok"] is False
    assert tindak.hapus_pengumuman("dosen.lain", hasil["id"]) is False
    assert tindak.hapus_pengumuman("dosen.fki", hasil["id"]) is True


# ---------------------------------------------------------------------------
# 5) JEJAK AKSES DENGAN FILTER TANGGAL & KONSISTEN DENGAN SISI MAHASISWA
# ---------------------------------------------------------------------------
def test_jejak_akses_filter_tanggal_dan_sama_dengan_sisi_mahasiswa(db_path):
    kelas_id, _ = _siapkan_kelas(db_path, nim_list=["L300260001"])
    db.catat_jejak_akses("dosen.fki", "L300260001", "Detail Mahasiswa",
                         db_path)
    db.catat_jejak_akses("dosen.fki", "L300260001", "Lembar Bimbingan",
                         db_path)
    # Sisipkan satu jejak bertanggal lama langsung ke database.
    with db.koneksi(db_path) as conn:
        conn.execute(
            "INSERT INTO jejak_akses (dosen, mahasiswa, halaman, waktu) "
            "VALUES (?, ?, ?, ?)",
            ("dosen.fki", "L300260001", "Detail Mahasiswa",
             "2025-01-15T10:00:00+00:00"))

    semua = tindak.jejak_akses_dosen("dosen.fki")
    assert len(semua) == 3
    terbaru = tindak.jejak_akses_dosen("dosen.fki", "2026-01-01")
    assert len(terbaru) == 2
    assert all(j["tanggal"] >= "2026-01-01" for j in terbaru)
    lama = tindak.jejak_akses_dosen("dosen.fki", None, "2025-12-31")
    assert len(lama) == 1
    assert lama[0]["tanggal"] == "2025-01-15"
    # Dosen lain tidak melihat jejak dosen.fki.
    assert tindak.jejak_akses_dosen("dosen.lain") == []

    # Data yang sama dengan yang dilihat mahasiswa.
    jejak_mhs = kelas.jejak_akses_mahasiswa("L300260001")
    assert sorted(j["halaman"] for j in jejak_mhs) == sorted(
        j["halaman"] for j in semua)
    assert sorted(j["waktu"] for j in jejak_mhs) == sorted(
        j["waktu"] for j in semua)


# ---------------------------------------------------------------------------
# 6) EKSPOR KELAS (EXCEL + PDF, TANPA PERINGKAT, JEJAK AKSES)
# ---------------------------------------------------------------------------
def test_ekspor_excel_valid_tanpa_peringkat_dan_catat_jejak(db_path):
    kelas_id, _ = _siapkan_kelas(db_path, nim_list=[
        "L300260001", "L300260002", "L300260003"])
    _buat_akun(db_path, "Dosen", "dosen.lain", "Dosen Lain")
    assert tindak.buat_excel_rekap_kelas("dosen.lain", kelas_id) is None

    isi = tindak.buat_excel_rekap_kelas("dosen.fki", kelas_id)
    assert isi is not None and isi[:4] == b"PK\x03\x04"
    wb = load_workbook(io.BytesIO(isi))
    assert wb.sheetnames == ["Daftar", "Per Semester", "Tindak Lanjut"]
    daftar = wb["Daftar"]
    header = [c.value for c in daftar[1]]
    assert header == ["Nama", "NIM", "IPK", "IP Terakhir", "SKS Lulus",
                      "Status Lampu"]
    # Urut nama (bukan peringkat IP), tanpa kolom peringkat.
    nama_baris = [daftar.cell(row=r, column=1).value
                  for r in range(2, daftar.max_row + 1)]
    assert nama_baris == sorted(nama_baris, key=lambda x: x.lower())
    semua_teks = " ".join(
        str(c.value) for ws in wb.worksheets
        for row in ws.iter_rows() for c in row if c.value is not None)
    for terlarang in ("Peringkat", "Ranking", "No.", "Urutan"):
        assert terlarang.lower() not in semua_teks.lower()
    # Sheet Per Semester memuat kolom semester.
    per_sem = wb["Per Semester"]
    assert [c.value for c in per_sem[1]][:2] == ["Nama", "NIM"]
    assert "Semester 1" in [c.value for c in per_sem[1]]
    # Sheet Tindak Lanjut ada.
    tl = wb["Tindak Lanjut"]
    assert [c.value for c in tl[1]] == [
        "Tanggal", "Mahasiswa", "NIM", "Isi Tindak Lanjut", "Status",
        "Tenggat"]
    # Jejak akses tercatat untuk ketiga mahasiswa.
    for nim in ("L300260001", "L300260002", "L300260003"):
        assert any(j["halaman"] == "Ekspor Kelas"
                   for j in db.jejak_akses_untuk_mahasiswa(nim))


def test_ekspor_pdf_valid_dan_berisi_rekap(db_path):
    kelas_id, _ = _siapkan_kelas(db_path, nim_list=[
        "L300260001", "L300260002"])
    isi = tindak.buat_pdf_rekap_kelas("dosen.fki", kelas_id)
    assert isi is not None and isi[:4] == b"%PDF"
    teks = _teks_pdf(isi)
    for bagian in ("Rekap Kelas Bimbingan", "Daftar Mahasiswa",
                   "IP per Semester", "Tindak Lanjut",
                   "bukan data resmi BAAK"):
        assert bagian in teks
    assert "File ini berisi data pribadi mahasiswa" in teks
    assert "Mahasiswa 1" in teks and "Mahasiswa 2" in teks
    assert "Peringkat" not in teks and "Ranking" not in teks
    # Jejak akses tercatat.
    assert any(j["halaman"] == "Ekspor Kelas"
               for j in db.jejak_akses_untuk_mahasiswa("L300260001"))


def test_ekspor_tidak_memuat_mahasiswa_di_luar_kelas(db_path):
    kelas_id, _ = _siapkan_kelas(db_path, nim_list=["L300260001"])
    _buat_akun(db_path, "Mahasiswa", "L300260099", "Orang Luar")
    _isi_data(db_path, "L300260099", "Orang Luar")
    isi = tindak.buat_excel_rekap_kelas("dosen.fki", kelas_id)
    wb = load_workbook(io.BytesIO(isi))
    daftar = wb["Daftar"]
    nim_baris = [daftar.cell(row=r, column=2).value
                 for r in range(2, daftar.max_row + 1)]
    assert nim_baris == ["L300260001"]
    assert "L300260099" not in nim_baris
    assert db.jejak_akses_untuk_mahasiswa("L300260099") == []
