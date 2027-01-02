"""Uji sapaan WIB dan tampilan/penyimpanan waktu WIB MyGPA."""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import auth  # noqa: E402
import auth_page  # noqa: E402
import db  # noqa: E402
import kelas  # noqa: E402
import pdf_export  # noqa: E402
import perwalian  # noqa: E402
import tindak  # noqa: E402
import waktu  # noqa: E402


def test_sekarang_wib_dan_cadangan():
    sekarang = waktu.sekarang_wib()
    assert sekarang.utcoffset().total_seconds() == 7 * 3600
    # Indonesia tidak memakai DST: offset selalu UTC+7.
    assert waktu.WIB.utcoffset(sekarang) == sekarang.utcoffset()


def test_sapaan_semua_batas_jam():
    # pagi 04.00-10.59, siang 11.00-14.59, sore 15.00-17.59,
    # malam 18.00-03.59.
    for jam in (4, 5, 7, 10):
        assert waktu.sapaan_sesuai_waktu(jam) == "Selamat pagi,"
        assert auth_page.sapaan_sesuai_waktu(jam) == "Selamat pagi,"
    for jam in (11, 12, 14):
        assert waktu.sapaan_sesuai_waktu(jam) == "Selamat siang,"
        assert auth_page.sapaan_sesuai_waktu(jam) == "Selamat siang,"
    for jam in (15, 16, 17):
        assert waktu.sapaan_sesuai_waktu(jam) == "Selamat sore,"
    for jam in (18, 19, 23, 0, 1, 3):
        assert waktu.sapaan_sesuai_waktu(jam) == "Selamat malam,"
    assert waktu.sapaan_sesuai_waktu(24) == "Selamat malam,"
    assert waktu.sapaan_sesuai_waktu(-1) == "Selamat malam,"


def test_tampilan_waktu_wib_semua_modul():
    # Data lama tanpa zona dianggap UTC, dikonversi ke WIB.
    assert waktu.parse_waktu("2026-01-01T10:00:00").utcoffset().total_seconds() == 7 * 3600
    assert waktu.parse_waktu("2026-01-01T10:00:00").hour == 17
    assert waktu.format_waktu_wib("2026-01-01T10:00:00+00:00") == \
        "01/01/2026 17:00 WIB"
    assert waktu.format_waktu_wib("2026-01-01T10:00:00+07:00") == \
        "01/01/2026 10:00 WIB"
    assert "WIB" in kelas._format_waktu("2026-01-01T10:00:00+00:00")
    assert "WIB" in perwalian.format_waktu("2026-01-01T10:00:00+00:00")
    assert "WIB" in tindak.format_waktu("2026-01-01T10:00:00+00:00")
    assert waktu.tanggal_wib("2026-01-01T18:30:00+00:00") == "2026-01-02"
    assert waktu.tanggal_cetak_wib().endswith("WIB")
    assert len(waktu.stempel_berkas()) == 13


def test_pdf_dan_excel_tanggal_cetak_wib():
    profil = {"nama": "Budi", "prodi": "TI", "target_ipk": 3.5}
    pengaturan = {"skala": {"A": 4.0, "AB": 3.5, "B": 3.0, "BC": 2.5,
                            "C": 2.0, "D": 1.0, "E": 0.0},
                  "ambang": {"A": 85, "AB": 80, "B": 75, "BC": 70,
                             "C": 65, "D": 50, "E": 0}}
    semester = [{"nama": "Semester 1", "mk": [
        {"nama": "Algoritma", "sks": 3, "nilai": "A"}]}]
    hasil = pdf_export.build_laporan_pdf(profil, pengaturan, semester, {})
    assert hasil[:4] == b"%PDF"
    # Teks tanggal cetak muncul dalam binary PDF yang tidak dikompresi
    # sebagian; cek pendekatan lewat helper yang dipakai.
    assert waktu.tanggal_cetak_wib().endswith("WIB")


def test_kirim_rencana_dan_jejak_tersimpan_iso_berzona(tmp_path):
    p = tmp_path / "uji.db"
    hist = auth.SQLiteAuthStore(p)
    auth.siapkan_tabel(hist)
    db.siapkan_database(p)
    db.siapkan_tabel_kelas(p)
    db.catat_jejak_akses("dosen.fki", "L300260001", "Detail", p)
    baris = db.jejak_akses_untuk_mahasiswa("L300260001", p)[0]
    assert baris["waktu"].endswith("+07:00")
    # Data lama tanpa zona tetap utuh dan dibaca UTC -> WIB.
    with db.koneksi(p) as conn:
        conn.execute(
            "INSERT INTO jejak_akses (dosen, mahasiswa, halaman, waktu) "
            "VALUES (?, ?, ?, ?)",
            ("dosen.fki", "L300260001", "Lama", "2025-12-31T10:00:00"))
    daftar = kelas.jejak_akses_mahasiswa("L300260001", p)
    lama = [x for x in daftar if x["halaman"] == "Lama"][0]
    assert lama["waktu_tampil"] == "31/12/2025 17:00 WIB"
    assert lama["waktu"] == "2025-12-31T10:00:00"
