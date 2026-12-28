"""Uji ekspor rekap Excel & PDF MyGPA (data valid dan data kosong)."""

from __future__ import annotations

import base64
import io
import os
import re
import sys
import zlib
from datetime import datetime

import pytest
from openpyxl import load_workbook

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import excel_export  # noqa: E402
import pdf_export  # noqa: E402


def _data_contoh():
    return {
        "profil": {"nama": "Budi", "prodi": "Teknik Informatika",
                   "target_ipk": 3.50},
        "pengaturan": {
            "skala": {"A": 4.0, "AB": 3.5, "B": 3.0, "BC": 2.5,
                      "C": 2.0, "D": 1.0, "E": 0.0},
            "ambang": {"A": 85, "AB": 80, "B": 75, "BC": 70,
                       "C": 65, "D": 50, "E": 0},
        },
        "semester": [
            {"nama": "Semester 1", "mk": [
                {"nama": "Algoritma", "sks": 3, "nilai": "A"},
                {"nama": "Matematika", "sks": 2, "nilai": "B"},
                {"nama": "Fisika", "sks": 4, "nilai": "-"},
            ]},
            {"nama": "Semester 2", "mk": [
                {"nama": "Struktur Data", "sks": 3, "nilai": "AB"},
            ]},
        ],
        "nilai_akhir": {},
    }


def _teks_pdf(pdf_bytes: bytes) -> str:
    """Mengambil teks dari PDF ReportLab (ASCII85 + Flate) tanpa dependensi."""
    potongan = []
    for m in re.finditer(rb"stream\r?\n(.*?)endstream", pdf_bytes, re.S):
        isi = m.group(1).strip()
        try:
            mentah = base64.a85decode(isi, adobe=True)
            data = zlib.decompress(mentah)
        except Exception:
            continue
        if b"Tj" not in data and b"TJ" not in data:
            continue
        for teks in re.findall(rb"\((.*?)\)\s*Tj", data, re.S):
            teks = teks.replace(b"\\(", b"(").replace(b"\\)", b")")
            teks = teks.replace(b"\\\\", b"\\")
            potongan.append(teks.decode("latin-1"))
    return "\n".join(potongan)


# ---------------------------------------------------------------------------
# EXCEL
# ---------------------------------------------------------------------------
def test_excel_valid_dan_isi_sheet_sesuai():
    d = _data_contoh()
    hasil = excel_export.build_excel_rekap(
        d["profil"], d["pengaturan"], d["semester"])
    assert hasil[:4] == b"PK\x03\x04"
    wb = load_workbook(io.BytesIO(hasil))
    assert wb.sheetnames == ["Profil", "Nilai", "Rekap"]

    profil = wb["Profil"]
    assert [c.value for c in profil[1]] == ["Nama", "Program Studi",
                                           "Target IPK"]
    assert profil["A2"].value == "Budi"
    assert profil["B2"].value == "Teknik Informatika"
    assert profil["C2"].value == pytest.approx(3.50)

    nilai = wb["Nilai"]
    assert [c.value for c in nilai[1]] == [
        "Semester", "Mata Kuliah", "SKS", "Nilai Huruf", "Bobot", "Mutu"]
    baris = [list(r) for r in nilai.iter_rows(min_row=2, values_only=True)]
    assert baris[0] == ["Semester 1", "Algoritma", 3, "A", 4, 12]
    assert baris[1] == ["Semester 1", "Matematika", 2, "B", 3, 6]
    assert baris[2][3:6] == ["-", "-", "-"]
    assert baris[3] == ["Semester 2", "Struktur Data", 3, "AB", 3.5, 10.5]

    rekap = wb["Rekap"]
    assert [c.value for c in rekap[1]] == [
        "Semester", "SKS", "IP Semester", "IPK Kumulatif"]
    r1 = list(rekap.iter_rows(min_row=2, max_row=2, values_only=True))[0]
    assert r1[0] == "Semester 1"
    assert r1[1] == pytest.approx(5)
    assert r1[2] == pytest.approx(3.6)
    assert r1[3] == pytest.approx(3.6)
    r2 = list(rekap.iter_rows(min_row=3, max_row=3, values_only=True))[0]
    assert r2[0] == "Semester 2"
    assert r2[1] == pytest.approx(3)
    assert r2[2] == pytest.approx(3.5)
    # IPK kumulatif 2 semester = 28.5 / 8 = 3.5625 -> 3.56 (2 desimal)
    assert r2[3] == pytest.approx(3.56)


def test_excel_header_tebal_dan_lebar_kolom():
    d = _data_contoh()
    wb = load_workbook(io.BytesIO(excel_export.build_excel_rekap(
        d["profil"], d["pengaturan"], d["semester"])))
    for ws in wb:
        for sel in ws[1]:
            assert sel.font.bold is True
        for kolom in ws.column_dimensions:
            assert ws.column_dimensions[kolom].width >= 10


def test_excel_pembulatan_mengikuti_pengaturan():
    d = _data_contoh()
    pengaturan = dict(d["pengaturan"], pembulatan=1)
    wb = load_workbook(io.BytesIO(excel_export.build_excel_rekap(
        d["profil"], pengaturan, d["semester"])))
    rekap = wb["Rekap"]
    r1 = list(rekap.iter_rows(min_row=2, max_row=2, values_only=True))[0]
    # IP semester 1 = 3.6; IPK semester 2 = 28.5/8 = 3.5625 -> 3.6 (1 desimal)
    assert r1[2] == pytest.approx(3.6)
    r2 = list(rekap.iter_rows(min_row=3, max_row=3, values_only=True))[0]
    assert r2[3] == pytest.approx(3.6)

    # Pembulatan default 2 desimal -> 3.56
    wb2 = load_workbook(io.BytesIO(excel_export.build_excel_rekap(
        d["profil"], d["pengaturan"], d["semester"])))
    r2_default = list(wb2["Rekap"].iter_rows(
        min_row=3, max_row=3, values_only=True))[0]
    assert r2_default[3] == pytest.approx(3.56)


def test_excel_data_kosong_tidak_error():
    hasil = excel_export.build_excel_rekap({}, {}, [])
    assert hasil[:4] == b"PK\x03\x04"
    wb = load_workbook(io.BytesIO(hasil))
    assert wb.sheetnames == ["Profil", "Nilai", "Rekap"]
    for ws in wb:
        semua = " ".join(str(c) for r in ws.iter_rows(values_only=True)
                         for c in r if c is not None)
        assert "Belum ada data" in semua

    hasil2 = excel_export.build_excel_rekap(None, None, None)
    assert hasil2[:4] == b"PK\x03\x04"


# ---------------------------------------------------------------------------
# PDF
# ---------------------------------------------------------------------------
def test_pdf_rekap_berjudul_dan_berisi_data():
    d = _data_contoh()
    hasil = pdf_export.build_laporan_pdf(
        d["profil"], d["pengaturan"], d["semester"], d["nilai_akhir"])
    assert hasil[:4] == b"%PDF"
    assert len(hasil) > 1000

    # A4 (595 x 842 pt) ada di MediaBox
    assert re.search(rb"/MediaBox\s*\[\s*0\s+0\s+595", hasil)

    teks = _teks_pdf(hasil)
    assert "Rekap Akademik My GPA" in teks
    assert "Budi" in teks
    assert "Teknik Informatika" in teks
    assert "Tanggal cetak" in teks
    assert datetime.now().strftime("%d-%m-%Y") in teks
    assert "Semester 1" in teks and "Semester 2" in teks
    assert "Algoritma" in teks and "Struktur Data" in teks
    assert "IP Semester" in teks and "Rekap per semester" in teks
    assert "3.60" in teks  # IP Semester 1
    assert "IPK akhir" in teks
    # Teks bahasa Indonesia tidak rusak (tidak ada pengganti '?')
    assert "Dibuat oleh MyGPA" in teks


def test_pdf_data_kosong_tidak_error():
    hasil = pdf_export.build_laporan_pdf({}, {}, [], {})
    assert hasil[:4] == b"%PDF"
    teks = _teks_pdf(hasil)
    assert "Rekap Akademik My GPA" in teks
    assert "Belum ada data" in teks

    hasil2 = pdf_export.build_laporan_pdf(None, None, None, None)
    assert hasil2[:4] == b"%PDF"
    assert "Belum ada data" in _teks_pdf(hasil2)


def test_pdf_nama_karakter_khusus_dan_tanpa_rusak():
    d = _data_contoh()
    d["semester"][0]["mk"].append(
        {"nama": "Pemrograman <C++> & \"Python\" / O'Reilly ~ 100%",
         "sks": 2, "nilai": "A"})
    hasil = pdf_export.build_laporan_pdf(
        d["profil"], d["pengaturan"], d["semester"], d["nilai_akhir"])
    assert hasil[:4] == b"%PDF"
    teks = _teks_pdf(hasil)
    assert "Pemrograman <C++>" in teks
    assert "Rekap Akademik My GPA" in teks


def test_app_tidak_menampilkan_header_dihapus():
    """Teks header lama & bagian Ringkasan di Profil tidak muncul di UI."""
    import tempfile
    from pathlib import Path as _Path
    db_path = os.path.join(tempfile.mkdtemp(), "uji.db")
    os.environ["MYGPA_DB"] = db_path
    if "db" in sys.modules:
        sys.modules["db"].DB_PATH = _Path(db_path)
    from streamlit.testing.v1 import AppTest

    teks_terlarang = [
        "Kalkulator IP & IPK — data tersimpan otomatis di SQLite.",
        "data tersimpan otomatis di SQLite",
    ]

    for tombol in ("nav_beranda", "nav_dashboard", "nav_profil",
                   "nav_ip-semester", "nav_ipk-kumulatif",
                   "nav_nilai-akhir", "nav_pengaturan", "nav_data"):
        at = AppTest.from_file(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app.py"), default_timeout=30)
        at.run()
        if tombol != "nav_beranda":
            at.sidebar.button(key=tombol).click().run()
        assert not at.exception, at.exception
        semua = []
        for jenis in ("title", "header", "subheader", "markdown", "caption",
                      "info", "text"):
            try:
                semua.extend(str(getattr(e, "value", ""))
                             for e in at.get(jenis))
            except Exception:
                pass
        gabung = "\n".join(semua)
        for terlarang in teks_terlarang:
            assert terlarang not in gabung
        if tombol == "nav_profil":
            assert "Ringkasan" not in gabung
            assert [t.value for t in at.title] == ["👤 Profil"]
        else:
            assert "🎓 MyGPA" not in [t.value for t in at.title]
        # Banner tetap ada di atas (elemen gambar header)
        assert not at.exception


def test_app_data_hanya_dua_tombol_unduh():
    """Halaman Data hanya punya tombol unduh PDF & Excel, fitur lama tetap ada."""
    import tempfile
    from pathlib import Path as _Path
    db_path = os.path.join(tempfile.mkdtemp(), "uji2.db")
    os.environ["MYGPA_DB"] = db_path
    if "db" in sys.modules:
        sys.modules["db"].DB_PATH = _Path(db_path)
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app.py"), default_timeout=30)
    at.run()
    at.sidebar.button(key="nav_data").click().run()
    assert not at.exception
    unduhan = at.get("download_button")
    label = [d.proto.label for d in unduhan]
    assert len(label) == 2
    assert any("Excel" in x for x in label)
    assert any("PDF" in x for x in label)
    assert all("JSON" not in x and "CSV" not in x for x in label)

    # Fitur impor/pulihkan & reset tetap ada.
    assert any("Impor data (JSON)" in s.value for s in at.subheader)
    assert any("Kosongkan data" in s.value for s in at.subheader)
    assert any("Reset semua data" in b.label for b in at.button)
    # Tombol lama JSON sudah tidak ada.
    assert not any("JSON" in b.label and "Unduh" in b.label
                   for b in at.button)
