"""Uji CSS banner MyGPA: lebar penuh, tidak terpotong, dan besar di mobile."""

from __future__ import annotations

import os
import re

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _css_banner() -> str:
    with open(os.path.join(BASE, "app.py"), encoding="utf-8") as f:
        isi = f.read()
    awal = isi.index("/* Banner MyGPA:")
    akhir = isi.index("</style>", awal)
    return isi[awal:akhir]


def test_banner_tidak_memotong_gambar():
    css = _css_banner()
    # Tidak ada lagi rasio paksa 4:1 atau object-fit cover yang memotong.
    assert "aspect-ratio: 4 / 1" not in css
    assert "object-fit: cover" not in css
    assert "object-fit: contain" in css
    # Gambar utuh: tinggi gambar mengikuti bingkai tetapi tidak dipotong.
    assert "height: 100%" in css


def test_banner_lebar_penuh_dan_mobile():
    css = _css_banner()
    # Bingkai ditarik melewati padding konten agar banner penuh & panjang.
    assert "width: calc(100% + 4.4rem)" in css
    assert "margin-left: -2.2rem" in css
    assert "margin-right: -2.2rem" in css
    # Pita memanjang (rasio lebar) agar tidak terlalu tinggi.
    assert "aspect-ratio: 2.7 / 1" in css
    assert "object-fit: contain" in css
    # Aturan khusus mobile (max-width: 640px) ikut melebarkan banner.
    media = css[css.index("@media (max-width: 640px)"):]
    assert ".st-key-banner_mygpa" in media
    assert "calc(100% + 1.8rem)" in media
    assert "aspect-ratio: 2.4 / 1" in media
    assert "contains" not in media
