"""Uji pembuat laporan PDF MyGPA (pdf_export.build_laporan_pdf)."""

from __future__ import annotations

import os
import sys

import pytest

# Pastikan folder MyGPA ada di sys.path saat pytest dijalankan dari mana pun.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pdf_export  # noqa: E402


def _data_contoh():
    """Data contoh berisi mata kuliah bernilai dan belum bernilai."""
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
        "nilai_akhir": {
            "nama_mk": "Algoritma",
            "sks": 3,
            "komponen": [
                {"nama": "Tugas", "bobot": 20, "nilai": 80},
                {"nama": "UTS", "bobot": 30, "nilai": 70},
                {"nama": "UAS", "bobot": 50, "nilai": 90},
            ],
        },
    }


def test_pdf_berawalan_pdf_dan_valid():
    """Hasil build_laporan_pdf berawalan b'%PDF' dan berisi data."""
    d = _data_contoh()
    hasil = pdf_export.build_laporan_pdf(
        d["profil"], d["pengaturan"], d["semester"], d["nilai_akhir"])
    assert isinstance(hasil, (bytes, bytearray))
    assert hasil[:4] == b"%PDF"
    assert len(hasil) > 1000
    assert os.path.isfile(pdf_export.LOGO_PATH)


def test_data_kosong_tetap_pdf_valid():
    """Data kosong (tanpa semester/profil) tetap menghasilkan PDF valid."""
    hasil = pdf_export.build_laporan_pdf({}, {}, [], {})
    assert hasil[:4] == b"%PDF"
    assert len(hasil) > 500
    # Tanpa semester dan tanpa nilai akhir → tetap terbentuk
    hasil2 = pdf_export.build_laporan_pdf(None, None, None, None)
    assert hasil2[:4] == b"%PDF"


def test_nama_mata_kuliah_karakter_khusus():
    """Nama mata kuliah dengan karakter khusus tidak membuat error."""
    d = _data_contoh()
    d["semester"][0]["mk"].append(
        {"nama": "Pemrograman <C++> & \"Python\" / O'Reilly ~ 100%", "sks": 2,
         "nilai": "A"})
    d["nilai_akhir"]["nama_mk"] = "Dasar <HTML> & 'CSS'"
    hasil = pdf_export.build_laporan_pdf(
        d["profil"], d["pengaturan"], d["semester"], d["nilai_akhir"])
    assert hasil[:4] == b"%PDF"


def test_logo_tidak_ada_tidak_error(monkeypatch, tmp_path):
    """Logo yang tidak ada tidak membuat error (PDF tetap valid)."""
    monkeypatch.setattr(pdf_export, "LOGO_PATH",
                        str(tmp_path / "tidak_ada" / "logo_mygpa.png"))
    d = _data_contoh()
    hasil = pdf_export.build_laporan_pdf(
        d["profil"], d["pengaturan"], d["semester"], d["nilai_akhir"])
    assert hasil[:4] == b"%PDF"
    assert len(hasil) > 500
    assert not os.path.exists(pdf_export.LOGO_PATH)
