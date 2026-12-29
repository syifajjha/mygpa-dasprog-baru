"""Uji CSS banner MyGPA: pita penuh tanpa celah, ringkas, dan gambar utuh."""

from __future__ import annotations

import os

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _css_banner() -> str:
    with open(os.path.join(BASE, "app.py"), encoding="utf-8") as f:
        isi = f.read()
    awal = isi.index("/* Banner MyGPA:")
    akhir = isi.index("</style>", awal)
    return isi[awal:akhir]


def test_banner_penuh_tanpa_celah():
    css = _css_banner()
    # Tidak ada latar blur/mirror atau gradasi tambahan yang menimbulkan celah.
    assert "::before" not in css
    assert "::after" not in css
    assert "blur(" not in css
    assert "linear-gradient" not in css
    # Gambar memenuhi bingkai dari tepi ke tepi.
    assert "object-fit: fill" in css
    assert "width: 100% !important" in css
    assert "height: 100% !important" in css


def test_banner_ringkas_dan_memanjang():
    css = _css_banner()
    # Pita rasio 4:1 lebih ringkas & memanjang, tidak membungkus 16:9 besar.
    assert "aspect-ratio: 4 / 1" in css
    assert "aspect-ratio: 16 / 9" not in css


def test_banner_lebar_penuh_dan_mobile():
    css = _css_banner()
    # Bingkai ditarik melewati padding konten agar banner penuh.
    assert "width: calc(100% + 4.4rem)" in css
    assert "margin-left: -2.2rem" in css
    assert "margin-right: -2.2rem" in css
    # Aturan khusus mobile (max-width: 640px) ikut melebarkan banner.
    media = css[css.index("@media (max-width: 640px)"):]
    assert ".st-key-banner_mygpa" in media
    assert "calc(100% + 1.8rem)" in media
    assert "aspect-ratio: 10 / 3" in media
    assert "object-fit: fill" in media
