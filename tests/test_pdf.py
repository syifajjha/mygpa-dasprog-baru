"""Uji pembuat PDF MyGPA: logo ada dan logo tidak ada (monkeypatch)."""

from __future__ import annotations

import os
import sys

import pytest

# Pastikan folder MyGPA ada di sys.path saat pytest dijalankan dari mana pun.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pdf_export  # noqa: E402


def test_pdf_valid_dengan_logo():
    """PDF tetap valid (berawalan b'%PDF') ketika file logo ada."""
    data = {
        "profil": {"nama": "Budi", "prodi": "Informatika", "nim": "2024001"},
        "semester": [
            {"nama": "Semester 1", "mk": [
                {"nama": "Algoritma", "sks": 3, "nilai": "A"},
                {"nama": "Matematika", "sks": 2, "nilai": "B"},
            ]}
        ],
        "ringkasan": {"IPK": "3.60", "Total SKS": "5"},
    }
    hasil = pdf_export.buat_pdf(data)
    assert isinstance(hasil, (bytes, bytearray))
    assert hasil[:4] == b"%PDF"
    assert os.path.isfile(pdf_export.LOGO_PATH)
    # PDF memuat lebih dari sekadar header (isi dokumen jadi)
    assert len(hasil) > 1000


def test_pdf_valid_tanpa_logo(monkeypatch, tmp_path):
    """PDF tetap valid ketika LOGO_PATH diarahkan ke file yang tidak ada."""
    monkeypatch.setattr(pdf_export, "LOGO_PATH",
                        str(tmp_path / "tidak_ada" / "logo_mygpa.png"))
    data = {
        "profil": {"nama": "Budi", "prodi": "Informatika"},
        "semester": [{"nama": "Semester 1", "mk": [
            {"nama": "Algoritma", "sks": 3, "nilai": "A"},
        ]}],
    }
    hasil = pdf_export.buat_pdf(data)
    assert hasil[:4] == b"%PDF"
    assert len(hasil) > 1000
    # Tanpa gambar logo, PDF tetap terbentuk tanpa error.
    assert not os.path.exists(pdf_export.LOGO_PATH)
