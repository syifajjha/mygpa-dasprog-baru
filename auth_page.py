"""
auth_page.py — Halaman masuk, daftar, lupa password, dan mode tamu MyGPA.

Tata letak mengikuti ukuran halaman login kampus:
- Kartu putih lebar maksimal 560 px, padding 40 px, sudut membulat 12–16 px,
  bayangan lembut. Kolom isian dan tombol utama setinggi sekitar 46 px.
- Layar lebar: dua sisi (banner My GPA + sapaan waktu di kiri, kartu form
  di kanan) dengan latar background_2.jpg.
- Layar sempit (<768 px): sisi kiri disembunyikan, hanya kartu yang tampil.
- Sidebar Streamlit disembunyikan di halaman masuk/daftar.

Semua akun disimpan/diverifikasi lewat modul auth.py (scrypt + salt acak,
kunci percobaan, kode pemulihan ter-hash, token sesi bertanda tangan).
"""

from __future__ import annotations

import base64
import mimetypes
import os
from datetime import datetime

import streamlit as st

import auth

# ---------------------------------------------------------------------------
# KONSTANTA TAMPILAN
# ---------------------------------------------------------------------------
PERAN_MAHASISWA = auth.PERAN_MAHASISWA
PERAN_DOSEN = auth.PERAN_DOSEN

AKSEN_PERAN = {
    PERAN_MAHASISWA: {
        "utama": "#1e88e5",
        "gelap": "#0b4f8a",
        "muda": "#e3f2fd",
        "ring": "rgba(30, 136, 229, 0.22)",
        "ikon": "🎓",
        "judul": "Akun Mahasiswa",
        "penjelasan": "Simpan IP, IPK, dan target akademikmu di akun NIM-mu.",
    },
    PERAN_DOSEN: {
        "utama": "#0d9488",
        "gelap": "#115e59",
        "muda": "#ccfbf1",
        "ring": "rgba(13, 148, 136, 0.22)",
        "ikon": "🧑‍🏫",
        "judul": "Akun Dosen Wali",
        "penjelasan": "Masuk dengan username dan kode undangan dosen wali.",
    },
}

CATATAN_AKUN = (
    "Akun My GPA terpisah dari UniID. Jangan pakai password UniID-mu."
)
CATATAN_PRIVASI = (
    "Data nilai di akunmu adalah milikmu dan tidak otomatis dibagikan "
    "ke dosen. Kamu yang memutuskan kapan membagikannya."
)
PENJELASAN_AKUN_DOSEN_WALI = (
    "Akun ini untuk dosen wali yang ingin memantau mahasiswa bimbingan. "
    "Mahasiswa tidak perlu mendaftar sebagai dosen."
)
PERINGATAN_KODE = "Simpan kode ini. Hanya tampil sekali."

# Nama kunci session_state supaya mudah diuji/diperiksa.
KUNCI_PERAN = "auth_peran"
KUNCI_PENGGUNA = "auth_pengguna"
KUNCI_KODE_PEMULIHAN = "auth_kode_pemulihan"
KUNCI_TAB = "auth_tab"


# ---------------------------------------------------------------------------
# HELPER MURNI
# ---------------------------------------------------------------------------
def sapaan_sesuai_waktu(jam: int | None = None) -> str:
    """Sapaan sesuai jam: Selamat pagi/siang/sore/malam."""
    if jam is None:
        jam = datetime.now().hour
    jam = int(jam) % 24
    if 4 <= jam < 11:
        sapaan = "pagi"
    elif 11 <= jam < 15:
        sapaan = "siang"
    elif 15 <= jam < 18:
        sapaan = "sore"
    else:
        sapaan = "malam"
    return f"Selamat {sapaan},"


def _data_uri(path_gambar: str) -> str:
    try:
        mime = mimetypes.guess_type(path_gambar)[0] or "image/jpeg"
        with open(path_gambar, "rb") as f:
            b64 = base64.b64encode(f.read()).decode("ascii")
        return f"data:{mime};base64,{b64}"
    except OSError:
        return ""


def _label_id(peran: str) -> str:
    return "NIM" if peran == PERAN_MAHASISWA else "Username"


# ---------------------------------------------------------------------------
# CSS HALAMAN MASUK / DAFTAR
# ---------------------------------------------------------------------------
def _css_halaman(peran: str, background_uri: str, banner_uri: str) -> str:
    aksen = AKSEN_PERAN.get(peran, AKSEN_PERAN[PERAN_MAHASISWA])
    return f"""<style>
:root {{
    --auth-utama: {aksen['utama']};
    --auth-gelap: {aksen['gelap']};
    --auth-muda: {aksen['muda']};
    --auth-ring: {aksen['ring']};
}}
/* Sidebar disembunyikan di halaman masuk/daftar. */
body:has(.st-key-auth_page) [data-testid="stSidebar"],
body:has(.st-key-auth_page) [data-testid="stSidebarCollapsedControl"],
body:has(.st-key-auth_page) [data-testid="collapsedControl"] {{
    display: none !important;
}}
body:has(.st-key-auth_page) [data-testid="stHeader"] {{
    background: transparent !important;
}}
body:has(.st-key-auth_page) .stApp {{
    background: #eaf3ff !important;
}}
body:has(.st-key-auth_page) .stApp::before {{
    display: none !important;
}}

/* Latar foto login + lapisan gradasi lembut. */
.auth-bg {{
    position: fixed;
    inset: 0;
    z-index: 0;
    background-image: url("{background_uri}");
    background-size: cover;
    background-position: center;
    background-repeat: no-repeat;
    pointer-events: none;
}}
.auth-bg-overlay {{
    position: fixed;
    inset: 0;
    z-index: 1;
    pointer-events: none;
    background:
        radial-gradient(900px 520px at 88% 12%, rgba(255,255,255,0.30), transparent 65%),
        linear-gradient(115deg, rgba(8, 32, 70, 0.62) 0%, rgba(20, 62, 120, 0.42) 46%, rgba(228, 240, 255, 0.40) 100%);
}}
.st-key-auth_page {{
    position: relative;
    z-index: 2;
    padding-top: 0.4rem;
}}
.st-key-auth_page [data-testid="stColumn"] {{
    vertical-align: middle;
}}

/* ---------------- Sisi kiri: banner + sapaan ---------------- */
.st-key-auth_left {{
    display: flex;
    flex-direction: column;
    gap: 0.4rem;
    padding-right: 0.4rem;
}}
.st-key-auth_banner {{
    width: 100%;
    aspect-ratio: 16 / 9;
    position: relative;
    overflow: hidden;
    border-radius: 16px;
    border: 1px solid rgba(255, 255, 255, 0.55);
    box-shadow: 0 22px 50px -24px rgba(4, 26, 60, 0.75);
    background: #103a7a;
}}
.st-key-auth_banner > div,
.st-key-auth_banner [data-testid="stElementContainer"],
.st-key-auth_banner [data-testid="stFullScreenFrame"],
.st-key-auth_banner [data-testid="stFullScreenFrame"] > div {{
    width: 100% !important;
    height: 100% !important;
    max-width: 100% !important;
    max-height: 100% !important;
    margin: 0 !important;
}}
.st-key-auth_banner [data-testid="stElementToolbar"] {{
    display: none !important;
}}
.st-key-auth_banner [data-testid="stImage"] {{
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    max-width: 100%;
    max-height: 100%;
    margin: 0;
}}
.st-key-auth_banner img {{
    width: 100% !important;
    max-width: 100% !important;
    height: 100% !important;
    max-height: 100% !important;
    object-fit: cover !important;
    object-position: center center;
    display: block;
    border-radius: 0;
    border: 0;
    box-shadow: none;
    position: absolute !important;
    inset: 0 !important;
}}
.auth-left-greeting {{
    color: #ffffff;
    font-size: 2.35rem;
    line-height: 1.14;
    font-weight: 800;
    letter-spacing: -0.02em;
    margin: 1.2rem 0 0.35rem;
    text-shadow: 0 6px 26px rgba(4, 24, 56, 0.65);
}}
.auth-left-sub {{
    color: #eaf4ff;
    font-size: 1rem;
    line-height: 1.5;
    font-weight: 500;
    text-shadow: 0 2px 12px rgba(4, 24, 56, 0.55);
    max-width: 30rem;
}}
.auth-left-badge {{
    display: inline-flex;
    align-items: center;
    gap: 0.45rem;
    align-self: flex-start;
    margin-top: 0.9rem;
    padding: 0.42rem 0.85rem;
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.18);
    border: 1px solid rgba(255, 255, 255, 0.42);
    backdrop-filter: blur(10px);
    -webkit-backdrop-filter: blur(10px);
    color: #ffffff;
    font-size: 0.85rem;
    font-weight: 700;
}}

/* ---------------- Sisi kanan: pemilih peran + kartu putih ---------------- */
.st-key-auth_right {{
    width: 100%;
    max-width: 560px;
    margin: 0 auto;
}}
.st-key-auth_role_switch {{
    width: 100%;
    max-width: 560px;
    margin: 0 auto 0.7rem;
}}
.st-key-auth_role_switch [data-testid="stSegmentedControl"],
.st-key-auth_role_switch [data-testid="stSegmentedControl"] > div,
.st-key-auth_role_switch [data-baseweb="button-group"] {{
    width: 100% !important;
}}
.st-key-auth_role_switch [data-testid="stSegmentedControl"] > div,
.st-key-auth_role_switch [data-baseweb="button-group"] {{
    display: flex !important;
    gap: 6px;
    padding: 5px !important;
    border-radius: 999px !important;
    background: rgba(255, 255, 255, 0.72) !important;
    border: 1px solid rgba(255, 255, 255, 0.85) !important;
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
    box-shadow: 0 12px 28px -18px rgba(4, 26, 60, 0.55);
}}
.st-key-auth_role_switch [data-testid="stSegmentedControl"] button,
.st-key-auth_role_switch [data-baseweb="button-group"] button {{
    flex: 1 1 50% !important;
    min-height: 44px;
    border-radius: 999px !important;
    border: 0 !important;
    background: transparent !important;
    color: #1f3a56 !important;
    font-weight: 800 !important;
    font-size: 0.97rem !important;
    transition: all 0.16s ease;
}}
.st-key-auth_role_switch [data-testid="stSegmentedControl"] button[aria-checked="true"],
.st-key-auth_role_switch [data-testid="stSegmentedControl"] button[aria-selected="true"],
.st-key-auth_role_switch [data-testid="stSegmentedControl"] button[data-selected="true"],
.st-key-auth_role_switch [data-baseweb="button-group"] button[aria-pressed="true"] {{
    background: var(--auth-utama) !important;
    color: #ffffff !important;
    box-shadow: 0 10px 20px -10px var(--auth-utama) !important;
}}

/* Kartu putih: maks 560 px, padding 40 px, sudut 14 px, bayangan lembut. */
.st-key-auth_card {{
    width: 100%;
    max-width: 560px;
    padding: 40px !important;
    border-radius: 14px !important;
    background: #ffffff !important;
    border: 1px solid #e3ecf7 !important;
    box-shadow:
        0 24px 60px -28px rgba(4, 26, 60, 0.45),
        0 2px 8px rgba(4, 26, 60, 0.06) !important;
    margin: 0 auto;
}}
.st-key-auth_page .st-key-auth_card [data-testid="stVerticalBlock"] {{
    gap: 0.5rem;
}}
.auth-card-head {{
    display: flex;
    align-items: center;
    gap: 0.7rem;
    margin-bottom: 0.2rem;
}}
.auth-card-icon {{
    display: flex;
    align-items: center;
    justify-content: center;
    width: 42px;
    height: 42px;
    border-radius: 12px;
    background: var(--auth-muda);
    font-size: 1.3rem;
    flex: 0 0 auto;
}}
.auth-card-title {{
    color: var(--auth-gelap);
    font-size: 1.22rem;
    font-weight: 800;
    line-height: 1.2;
}}
.auth-card-sub {{
    color: #486581;
    font-size: 0.88rem;
    line-height: 1.4;
}}
.auth-note {{
    border-left: 3px solid var(--auth-utama);
    background: #f5f9ff;
    color: #243b53;
    font-size: 0.84rem;
    line-height: 1.45;
    padding: 0.55rem 0.75rem;
    border-radius: 8px;
    margin: 0.15rem 0 0.35rem;
}}
.auth-privacy {{
    background: #f1faf3;
    border: 1px solid #cbe7d0;
    color: #1f4d2b;
    font-size: 0.82rem;
    line-height: 1.45;
    padding: 0.5rem 0.7rem;
    border-radius: 8px;
    margin-top: 0.2rem;
}}

/* Tab Masuk / Daftar */
.st-key-auth_card [data-baseweb="tab-list"] {{
    gap: 0.35rem !important;
    border-bottom: 1px solid #e3ecf7 !important;
    margin-bottom: 0.6rem;
}}
.st-key-auth_card [data-baseweb="tab"] {{
    padding: 0.55rem 1rem !important;
    color: #486581 !important;
    font-weight: 700 !important;
    font-size: 0.97rem !important;
}}
.st-key-auth_card [data-baseweb="tab"][aria-selected="true"] {{
    color: var(--auth-gelap) !important;
}}
.st-key-auth_card [data-baseweb="tab-highlight"] {{
    background-color: var(--auth-utama) !important;
    height: 3px !important;
    border-radius: 999px;
}}
.st-key-auth_card label p,
.st-key-auth_page label p {{
    font-weight: 700 !important;
    color: #243b53 !important;
    font-size: 0.88rem !important;
}}

/* Kolom isian: lebar penuh kartu, tinggi sekitar 46 px. */
.st-key-auth_card [data-baseweb="input"] > div,
.st-key-auth_page [data-baseweb="input"] > div {{
    border-radius: 10px !important;
    border: 1.5px solid #cbd9ea !important;
    background: #ffffff !important;
    min-height: 46px;
    transition: border-color 0.16s ease, box-shadow 0.16s ease;
}}
.st-key-auth_page [data-baseweb="input"]:focus-within > div {{
    border-color: var(--auth-utama) !important;
    box-shadow: 0 0 0 3px var(--auth-ring) !important;
}}
.st-key-auth_page [data-baseweb="input"] input {{
    background: transparent !important;
    color: #102a43 !important;
    font-weight: 600;
}}
.st-key-auth_page [data-testid="stTextInputRootElement"] {{
    border-radius: 10px !important;
}}
/* Baris password: tombol ikon mata melayang di sisi kanan isian. */
.st-key-auth_masuk_sandi_baris,
.st-key-auth_daftar_Mahasiswa_sandi_baris,
.st-key-auth_daftar_Mahasiswa_ulangi_baris,
.st-key-auth_daftar_Dosen_sandi_baris,
.st-key-auth_daftar_Dosen_ulangi_baris,
.st-key-auth_lupa_sandi_baris,
.st-key-auth_lupa_ulangi_baris {{
    position: relative;
}}
.st-key-auth_masuk_sandi_baris .st-key-auth_masuk_sandi_mata,
.st-key-auth_daftar_Mahasiswa_sandi_baris .st-key-auth_daftar_Mahasiswa_sandi_mata,
.st-key-auth_daftar_Mahasiswa_ulangi_baris .st-key-auth_daftar_Mahasiswa_ulangi_mata,
.st-key-auth_daftar_Dosen_sandi_baris .st-key-auth_daftar_Dosen_sandi_mata,
.st-key-auth_daftar_Dosen_ulangi_baris .st-key-auth_daftar_Dosen_ulangi_mata,
.st-key-auth_lupa_sandi_baris .st-key-auth_lupa_sandi_mata,
.st-key-auth_lupa_ulangi_baris .st-key-auth_lupa_ulangi_mata {{
    position: absolute;
    right: 6px;
    top: 27px;
    width: 38px;
    z-index: 5;
}}
.st-key-auth_masuk_sandi_baris button,
.st-key-auth_daftar_Mahasiswa_sandi_baris button,
.st-key-auth_daftar_Mahasiswa_ulangi_baris button,
.st-key-auth_daftar_Dosen_sandi_baris button,
.st-key-auth_daftar_Dosen_ulangi_baris button,
.st-key-auth_lupa_sandi_baris button,
.st-key-auth_lupa_ulangi_baris button {{
    min-height: 38px !important;
    width: 38px !important;
    height: 38px !important;
    padding: 0 !important;
    border: 0 !important;
    background: transparent !important;
    color: #334e68 !important;
    font-size: 1.05rem !important;
}}
.st-key-auth_masuk_sandi_baris input,
.st-key-auth_daftar_Mahasiswa_sandi_baris input,
.st-key-auth_daftar_Mahasiswa_ulangi_baris input,
.st-key-auth_daftar_Dosen_sandi_baris input,
.st-key-auth_daftar_Dosen_ulangi_baris input,
.st-key-auth_lupa_sandi_baris input,
.st-key-auth_lupa_ulangi_baris input {{
    padding-right: 46px !important;
}}

/* Validasi langsung: merah bila salah, hijau bila benar. */
.st-key-auth_masuk_nim_err [data-baseweb="input"] > div,
.st-key-auth_daftar_nim_err [data-baseweb="input"] > div,
.st-key-auth_masuk_username_err [data-baseweb="input"] > div,
.st-key-auth_daftar_username_err [data-baseweb="input"] > div {{
    border-color: #d32f2f !important;
    background: #fff5f5 !important;
    box-shadow: 0 0 0 3px rgba(211, 47, 47, 0.14) !important;
}}
.st-key-auth_masuk_nim_ok [data-baseweb="input"] > div,
.st-key-auth_daftar_nim_ok [data-baseweb="input"] > div,
.st-key-auth_masuk_username_ok [data-baseweb="input"] > div,
.st-key-auth_daftar_username_ok [data-baseweb="input"] > div {{
    border-color: #2e7d32 !important;
    background: #f3faf4 !important;
    box-shadow: 0 0 0 3px rgba(46, 125, 50, 0.14) !important;
}}
.auth-field-msg-err {{
    color: #b71c1c;
    font-size: 0.82rem;
    font-weight: 700;
    margin-top: -0.2rem;
}}
.auth-field-msg-ok {{
    color: #1b5e20;
    font-size: 0.82rem;
    font-weight: 700;
    margin-top: -0.2rem;
}}

/* Meter kekuatan password */
.auth-meter-wrap {{
    margin: -0.15rem 0 0.3rem;
}}
.auth-meter-bars {{
    display: flex;
    gap: 6px;
    margin-bottom: 0.25rem;
}}
.auth-meter-seg {{
    flex: 1;
    height: 7px;
    border-radius: 999px;
    background: #dde7f2;
}}
.auth-meter-seg.aktif-lemah {{ background: #d32f2f; }}
.auth-meter-seg.aktif-cukup {{ background: #e59400; }}
.auth-meter-seg.aktif-kuat {{ background: #2e7d32; }}
.auth-meter-label {{
    font-size: 0.8rem;
    font-weight: 700;
    color: #486581;
}}
.auth-meter-label strong.lemah {{ color: #b71c1c; }}
.auth-meter-label strong.cukup {{ color: #9a5b00; }}
.auth-meter-label strong.kuat {{ color: #1b5e20; }}
.auth-meter-help {{
    color: #486581;
    font-size: 0.78rem;
    margin-top: 0.1rem;
}}

/* Tombol utama biru/teal setinggi 46 px, lebar penuh. */
.st-key-auth_page .stButton > button,
.st-key-auth_page [data-testid="stFormSubmitButton"] > button {{
    min-height: 46px;
    border-radius: 10px !important;
    font-weight: 800 !important;
    width: 100%;
}}
.st-key-auth_page .stButton > button[kind="primary"],
.st-key-auth_page .stButton > button[kind="primaryFormSubmit"],
.st-key-auth_page [data-testid="stFormSubmitButton"] > button[kind="primaryFormSubmit"] {{
    background: var(--auth-utama) !important;
    border: 0 !important;
    color: #ffffff !important;
    box-shadow: 0 12px 24px -14px var(--auth-utama) !important;
}}
.st-key-auth_page .stButton > button[kind="primary"]:hover {{
    filter: brightness(1.06);
}}
.st-key-auth_page .stButton > button[kind="secondary"] {{
    background: #ffffff !important;
    border: 1.5px solid var(--auth-utama) !important;
    color: var(--auth-gelap) !important;
}}
.st-key-auth_page .stButton > button[kind="secondary"]:hover {{
    background: var(--auth-muda) !important;
}}
.st-key-auth_page .stButton > button[kind="tertiary"] {{
    min-height: 46px;
    padding: 0 !important;
    width: auto !important;
    font-size: 1.05rem !important;
    color: var(--auth-gelap) !important;
    background: transparent !important;
    border: 0 !important;
}}
/* Tautan kecil "Lupa password?" rata kanan di bawah isian password. */
.st-key-auth_page .st-key-auth_buka_lupa {{
    display: flex;
    justify-content: flex-end;
    margin-top: -0.45rem;
    margin-bottom: 0.15rem;
}}
.st-key-auth_page .st-key-auth_buka_lupa button {{
    min-height: 24px !important;
    height: 24px !important;
    padding: 0 2px !important;
    width: auto !important;
    font-size: 0.82rem !important;
    font-weight: 700 !important;
    color: var(--auth-gelap) !important;
    background: transparent !important;
    border: 0 !important;
    text-decoration: underline;
}}
.auth-link-note {{
    color: #486581;
    font-size: 0.82rem;
    text-align: right;
    margin-top: -0.25rem;
}}
.auth-divider-text {{
    display: flex;
    align-items: center;
    gap: 0.6rem;
    color: #486581;
    font-size: 0.78rem;
    font-weight: 700;
    text-transform: lowercase;
    letter-spacing: 0.04em;
    margin: 0.5rem 0 0.2rem;
}}
.auth-divider-text::before,
.auth-divider-text::after {{
    content: "";
    flex: 1;
    height: 1px;
    background: #dce6f2;
}}
.auth-guest-note {{
    color: #486581;
    text-align: center;
    font-size: 0.82rem;
    line-height: 1.45;
    margin-top: 0.55rem;
}}
.auth-recovery-box {{
    border: 1px dashed var(--auth-utama);
    background: var(--auth-muda);
    border-radius: 12px;
    padding: 0.85rem 1rem;
    margin: 0.35rem 0 0.5rem;
    text-align: center;
}}
.auth-recovery-label {{
    color: var(--auth-gelap);
    font-size: 0.82rem;
    font-weight: 700;
    margin-bottom: 0.35rem;
}}
.auth-recovery-code {{
    font-family: "Consolas", "Courier New", monospace;
    font-size: 1.35rem;
    font-weight: 800;
    letter-spacing: 0.12em;
    color: #102a43;
    background: #ffffff;
    border: 1px solid #cbd9ea;
    border-radius: 10px;
    padding: 0.55rem 0.7rem;
    user-select: all;
}}
.auth-recovery-warning {{
    color: #8a4b00;
    background: #fff6e5;
    border: 1px solid #f2d19b;
    border-radius: 10px;
    padding: 0.5rem 0.7rem;
    font-size: 0.83rem;
    font-weight: 700;
    margin: 0.45rem 0;
}}
.auth-section-title {{
    color: var(--auth-gelap);
    font-weight: 800;
    font-size: 1rem;
    margin: 0.2rem 0 0.1rem;
}}

/* ---------------- Layar sempit (<768 px): sisi kiri disembunyikan ------- */
@media (max-width: 768px) {{
    .st-key-auth_page [data-testid="stHorizontalBlock"] {{
        flex-direction: column !important;
        gap: 0.5rem !important;
    }}
    .st-key-auth_page [data-testid="stColumn"] {{
        width: 100% !important;
        flex: 1 1 100% !important;
        min-width: 100% !important;
    }}
    .st-key-auth_left {{
        display: none !important;
    }}
    .st-key-auth_right,
    .st-key-auth_role_switch,
    .st-key-auth_card {{
        max-width: 100%;
    }}
    .st-key-auth_card {{
        padding: 24px 18px !important;
        border-radius: 14px !important;
    }}
    .auth-left-greeting {{
        display: none !important;
    }}
}}
</style>"""


# ---------------------------------------------------------------------------
# KOMPONEN KECIL
# ---------------------------------------------------------------------------
def _pesan_validasi(hasil: dict, prefix_ok: str = "") -> None:
    if hasil["kosong"]:
        return
    if hasil["valid"]:
        st.markdown(
            f'<div class="auth-field-msg-ok">✓ {prefix_ok or hasil["pesan"]}'
            '</div>', unsafe_allow_html=True)
    else:
        st.markdown(
            f'<div class="auth-field-msg-err">{hasil["pesan"]}</div>',
            unsafe_allow_html=True)


def _naikkan_nim() -> None:
    """Callback: NIM otomatis dikapitalkan saat diketik."""
    for kunci in ("auth_masuk_nim", "auth_daftar_nim"):
        if kunci in st.session_state:
            st.session_state[kunci] = str(
                st.session_state.get(kunci) or "").strip().upper()


def _kecilkan_username() -> None:
    """Callback: username dosen otomatis huruf kecil."""
    for kunci in ("auth_masuk_username", "auth_daftar_username"):
        if kunci in st.session_state:
            st.session_state[kunci] = str(
                st.session_state.get(kunci) or "").strip().lower()


def _isian_id(label: str, kunci: str, placeholder: str, validator,
              max_chars: int | None = None) -> str:
    """Isian NIM/username dengan bingkai langsung merah/hijau."""
    ubah = _naikkan_nim if label == "NIM" else _kecilkan_username
    nilai = st.text_input(label, key=kunci, placeholder=placeholder,
                          max_chars=max_chars, on_change=ubah)
    hasil = validator(nilai)
    keadaan = ("ok" if hasil["valid"]
               else ("err" if not hasil["kosong"] else "kosong"))
    with st.container(key=f"{kunci}_{keadaan}"):
        _pesan_validasi(hasil)
    return nilai


def _input_sandi(label: str, kunci: str) -> str:
    """Isian password lebar penuh dengan ikon mata untuk menampilkan isinya."""
    kunci_tampil = f"{kunci}_tampil"
    tampil = bool(st.session_state.get(kunci_tampil, False))
    with st.container(key=f"{kunci}_baris"):
        nilai = st.text_input(
            label, type="default" if tampil else "password", key=kunci,
            placeholder="Tulis password" if tampil else "••••••••")
        if st.button("🙈" if tampil else "👁️", key=f"{kunci}_mata",
                     help=("Sembunyikan password" if tampil
                           else "Tampilkan password"),
                     type="tertiary"):
            st.session_state[kunci_tampil] = not tampil
            st.rerun()
    return nilai or ""


def _meter_password(password: str) -> None:
    info = auth.kekuatan_password(password)
    kelas = {"Lemah": "lemah", "Cukup": "cukup", "Kuat": "kuat"}
    aktif = kelas.get(info["level"], "")
    segmen = []
    for i in range(1, 4):
        kls = f"aktif-{aktif}" if aktif and i <= info["skor"] else ""
        segmen.append(f'<span class="auth-meter-seg {kls}"></span>')
    label = info["level"] or "-"
    kls_label = f' class="{aktif}"' if aktif else ""
    st.markdown(
        '<div class="auth-meter-wrap">'
        f'<div class="auth-meter-bars">{"".join(segmen)}</div>'
        f'<div class="auth-meter-label">Kekuatan password: '
        f'<strong{kls_label}>{label}</strong></div>'
        '<div class="auth-meter-help">Minimal 8 karakter, mengandung huruf '
        'dan angka.</div></div>',
        unsafe_allow_html=True)


def _tampilkan_kode_pemulihan(kode: str, kunci: str) -> bool:
    """Menampilkan kode pemulihan sekali + tombol salin + centang simpan."""
    st.markdown(
        '<div class="auth-recovery-box">'
        '<div class="auth-recovery-label">KODE PEMULIHAN</div>'
        f'<div class="auth-recovery-code">{kode}</div>'
        '</div>',
        unsafe_allow_html=True)
    st.markdown(
        f'<div class="auth-recovery-warning">⚠️ {PERINGATAN_KODE}</div>',
        unsafe_allow_html=True)
    if st.button("📋 Salin kode", key=f"{kunci}_salin", type="secondary",
                 width="stretch"):
        _salin_js(kode)
        st.success("Kode disalin. Tempel di tempat aman sebelum lanjut.")
    setuju = st.checkbox("Saya sudah menyimpan kode ini",
                         key=f"{kunci}_setuju")
    return bool(setuju)


def _salin_js(teks: str) -> None:
    """Menyalin teks ke papan klip lewat browser (dengan cadangan manual)."""
    aman = str(teks).replace("\\", "\\\\").replace("'", "\\'")
    st.html(
        f"""
        <script>
          (async () => {{
            try {{
              await navigator.clipboard.writeText('{aman}');
            }} catch (e) {{
              const ta = document.createElement('textarea');
              ta.value = '{aman}';
              document.body.appendChild(ta);
              ta.select();
              try {{ document.execCommand('copy'); }} catch (_) {{}}
              document.body.removeChild(ta);
            }}
          }})();
        </script>
        """,
        unsafe_allow_javascript=True,
    )


def _bersihkan_form_daftar(peran: str) -> None:
    kunci = [
        f"auth_daftar_{peran}_nama",
        f"auth_daftar_{peran}_sandi",
        f"auth_daftar_{peran}_ulangi",
        f"auth_daftar_{peran}_sandi_tampil",
        f"auth_daftar_{peran}_ulangi_tampil",
        "auth_daftar_undangan",
        "auth_daftar_nim" if peran == PERAN_MAHASISWA
        else "auth_daftar_username",
    ]
    for k in kunci:
        st.session_state.pop(k, None)


# ---------------------------------------------------------------------------
# HALAMAN MASUK / DAFTAR
# ---------------------------------------------------------------------------
def _pasang_identitas(peran: str, banner_uri: str,
                      background_uri: str) -> None:
    st.markdown(_css_halaman(peran, background_uri, banner_uri),
                unsafe_allow_html=True)
    st.markdown('<div class="auth-bg"></div>'
                '<div class="auth-bg-overlay"></div>', unsafe_allow_html=True)


def _format_peran(p) -> str:
    """Label tampilan peran; menerima nilai internal maupun label."""
    teks = str(p)
    if teks.startswith("🎓") or teks.startswith("🧑"):
        return teks
    baku = auth.normalisasi_peran(teks)
    if baku is None and teks in AKSEN_PERAN:
        baku = teks
    if baku is None and teks.strip().lower() in ("dosen wali",):
        baku = PERAN_DOSEN
    if baku in AKSEN_PERAN:
        return f"{AKSEN_PERAN[baku]['ikon']} {auth.label_peran(baku)}"
    return teks


def _pemilih_peran() -> None:
    with st.container(key="auth_role_switch"):
        st.segmented_control(
            "Pilih peran",
            [PERAN_MAHASISWA, PERAN_DOSEN],
            key=KUNCI_PERAN,
            default=PERAN_MAHASISWA,
            width="stretch",
            label_visibility="collapsed",
            format_func=_format_peran,
        )


def _kartu_kepala(peran: str) -> None:
    aksen = AKSEN_PERAN.get(peran, AKSEN_PERAN[PERAN_MAHASISWA])
    st.markdown(
        '<div class="auth-card-head">'
        f'<span class="auth-card-icon">{aksen["ikon"]}</span>'
        '<div>'
        f'<div class="auth-card-title">{aksen["judul"]}</div>'
        f'<div class="auth-card-sub">{aksen["penjelasan"]}</div>'
        '</div></div>'
        f'<div class="auth-note">{CATATAN_AKUN}</div>',
        unsafe_allow_html=True)


def _tab_masuk(peran: str) -> None:
    if peran == PERAN_MAHASISWA:
        nilai = _isian_id("NIM", "auth_masuk_nim",
                          placeholder=f"contoh: {auth.CONTOH_NIM}",
                          validator=auth.validasi_nim, max_chars=10)
    else:
        nilai = _isian_id("Username", "auth_masuk_username",
                          placeholder="contoh: dosen.fki",
                          validator=auth.validasi_username, max_chars=30)
    sandi = _input_sandi("Password", "auth_masuk_sandi")

    if st.button("Lupa password?", key="auth_buka_lupa",
                 type="tertiary"):
        st.session_state["auth_mode"] = "lupa"
        st.rerun()

    if st.button("Masuk", key="auth_tombol_masuk", type="primary",
                 width="stretch"):
        id_masuk = auth.normalisasi_id(peran, nilai)
        if not id_masuk:
            st.error("NIM/username belum diisi.")
        elif not sandi:
            st.error("Password belum diisi.")
        else:
            catatan_percobaan = st.session_state.setdefault(
                auth.KUNCI_PERCOBAAN_BELUM_TERDAFTAR, {})
            sisa_jeda = auth.sisa_jeda_belum_terdaftar(
                catatan_percobaan, peran, id_masuk)
            if sisa_jeda > 0:
                st.error(auth.pesan_jeda_belum_terdaftar(sisa_jeda))
            else:
                hasil = auth.verifikasi_login(peran, id_masuk, sandi)
                if hasil["ok"]:
                    auth.hapus_percobaan_belum_terdaftar(
                        catatan_percobaan, peran, id_masuk)
                    _masuk_sebagai(hasil["akun"])
                elif hasil.get("alasan") == "akun_belum_terdaftar":
                    hasil_catat = auth.catat_percobaan_belum_terdaftar(
                        catatan_percobaan, peran, id_masuk)
                    if hasil_catat.get("dijeda"):
                        st.error(auth.pesan_jeda_belum_terdaftar(
                            hasil_catat.get("sisa_detik", 0)))
                    else:
                        st.error(hasil["pesan"])
                else:
                    st.error(hasil["pesan"])

    st.markdown('<div class="auth-divider-text">atau</div>',
                unsafe_allow_html=True)
    if st.button("Coba tanpa akun", key="auth_tamu", type="secondary",
                 width="stretch"):
        masuk_tamu()
    st.markdown(
        '<div class="auth-guest-note">Mode tamu memakai kode unik di URL '
        '(?tamu=...). Data pribadi tetap bisa dihitung tanpa akun; akun '
        'diperlukan untuk menyimpan data atas namamu.</div>',
        unsafe_allow_html=True)


def _tab_daftar(peran: str) -> None:
    nama = st.text_input(
        "Nama lengkap", key=f"auth_daftar_{peran}_nama",
        placeholder=("Nama lengkap atau panggilan"
                     if peran == PERAN_MAHASISWA else "Nama lengkap dosen"))

    if peran == PERAN_MAHASISWA:
        nim = _isian_id("NIM", "auth_daftar_nim",
                        placeholder=f"contoh: {auth.CONTOH_NIM}",
                        validator=auth.validasi_nim, max_chars=10)
        cek_id = auth.validasi_nim(nim)
        id_daftar = auth.normalisasi_id(peran, nim)
    else:
        username = _isian_id("Username", "auth_daftar_username",
                             placeholder="contoh: dosen.fki",
                             validator=auth.validasi_username,
                             max_chars=30)
        cek_id = auth.validasi_username(username)
        id_daftar = auth.normalisasi_id(peran, username)

    sandi = _input_sandi("Password", f"auth_daftar_{peran}_sandi")
    _meter_password(sandi)
    ulangi = _input_sandi("Ulangi password", f"auth_daftar_{peran}_ulangi")

    kode_undangan = ""
    pendaftaran_dosen_ok = True
    if peran == PERAN_DOSEN:
        st.info(PENJELASAN_AKUN_DOSEN_WALI)
        status_undangan = auth.status_kode_undangan_dosen()
        if status_undangan.get("status") == "tidak_ada":
            pendaftaran_dosen_ok = False
            st.info(auth.PESAN_DOSEN_NONAKTIF)
        elif status_undangan.get("status") == "galat":
            pendaftaran_dosen_ok = False
            st.error(auth.PESAN_KONFIGURASI_UNDANGAN_GALAT)
        else:
            kode_undangan = st.text_input(
                "Kode undangan dosen wali (dari pengelola aplikasi)",
                key="auth_daftar_undangan", type="password",
                placeholder="Diberikan pengelola MyGPA")

    if peran == PERAN_MAHASISWA:
        st.markdown(
            f'<div class="auth-privacy">🔒 {CATATAN_PRIVASI}</div>',
            unsafe_allow_html=True)

    if st.button("Daftar", key="auth_tombol_daftar", type="primary",
                 width="stretch", disabled=not pendaftaran_dosen_ok):
        if peran == PERAN_DOSEN and not pendaftaran_dosen_ok:
            return
        galat = []
        if not str(nama or "").strip():
            galat.append("Nama lengkap belum diisi.")
        if peran == PERAN_MAHASISWA and not cek_id["valid"]:
            galat.append("NIM belum sesuai format (1 huruf + 9 angka).")
        if peran == PERAN_DOSEN and not cek_id["valid"]:
            galat.append("Username harus 4–30 karakter: huruf kecil, angka, "
                         "titik, garis bawah.")
        if not auth.aturan_password(sandi)["memenuhi"]:
            galat.append(auth.PESAN_PASSWORD_LEMAH)
        if sandi != ulangi:
            galat.append("Ulangi password tidak sama.")
        if peran == PERAN_DOSEN and pendaftaran_dosen_ok \
                and not str(kode_undangan or "").strip():
            galat.append("Kode undangan dosen wali belum diisi.")
        if galat:
            st.error(" ".join(galat))
            return

        hasil = auth.buat_akun(
            peran, id_daftar, nama, sandi, kode_undangan=kode_undangan)
        if not hasil["ok"]:
            st.error(hasil["pesan"])
            return
        _bersihkan_form_daftar(peran)
        st.session_state[KUNCI_KODE_PEMULIHAN] = {
            "akun": hasil["akun"],
            "kode": hasil["kode_pemulihan"],
            "dari": "daftar",
        }
        st.rerun()


def _layar_kode_pemulihan(banner_uri: str, background_uri: str) -> None:
    """Layar wajib setelah daftar/reset: kode pemulihan sekali tampil."""
    data = st.session_state.get(KUNCI_KODE_PEMULIHAN) or {}
    akun = data.get("akun") or {}
    kode = data.get("kode") or ""
    peran = akun.get("peran", PERAN_MAHASISWA)
    aksen = AKSEN_PERAN.get(peran, AKSEN_PERAN[PERAN_MAHASISWA])

    st.markdown(_css_halaman(peran, background_uri, banner_uri),
                unsafe_allow_html=True)
    st.markdown(
        '<div class="auth-card-head">'
        f'<span class="auth-card-icon">{aksen["ikon"]}</span>'
        '<div>'
        '<div class="auth-card-title">Simpan kode pemulihanmu</div>'
        '<div class="auth-card-sub">Kode ini dipakai jika kamu lupa '
        'password.</div>'
        '</div></div>',
        unsafe_allow_html=True)

    setuju = _tampilkan_kode_pemulihan(kode, "auth_kode_pemulihan_layar")
    if st.button("Lanjut ke MyGPA", key="auth_kode_lanjut", type="primary",
                 width="stretch", disabled=not setuju):
        st.session_state.pop(KUNCI_KODE_PEMULIHAN, None)
        if data.get("dari") == "daftar":
            _masuk_sebagai(akun)
        else:
            st.session_state["auth_mode"] = "masuk"
            st.session_state["auth_flash"] = (
                "sukses", "Password berhasil diganti. Silakan masuk dengan "
                "password baru.")
            st.rerun()


def _form_lupa_password(peran: str) -> None:
    st.markdown(
        '<div class="auth-section-title">Pulihkan akun</div>'
        '<div class="auth-card-sub">Masukkan '
        f'{("NIM" if peran == PERAN_MAHASISWA else "username")} dan kode '
        'pemulihan yang kamu simpan saat mendaftar.</div>',
        unsafe_allow_html=True)

    if peran == PERAN_MAHASISWA:
        id_user = st.text_input(
            "NIM", key="auth_lupa_id",
            placeholder=f"contoh: {auth.CONTOH_NIM}", max_chars=10)
    else:
        id_user = st.text_input(
            "Username", key="auth_lupa_id",
            placeholder="contoh: dosen.fki", max_chars=30)
    kode = st.text_input(
        "Kode pemulihan", key="auth_lupa_kode",
        placeholder="contoh: ABCD-EFGH-JKLM-NPQR")
    sandi_baru = _input_sandi("Password baru", "auth_lupa_sandi")
    _meter_password(sandi_baru)
    ulangi = _input_sandi("Ulangi password baru", "auth_lupa_ulangi")

    if st.button("Atur ulang password", key="auth_lupa_kirim",
                 type="primary", width="stretch"):
        if not str(id_user or "").strip():
            st.error("NIM/username belum diisi.")
        elif not str(kode or "").strip():
            st.error("Kode pemulihan belum diisi.")
        elif not auth.aturan_password(sandi_baru)["memenuhi"]:
            st.error(auth.PESAN_PASSWORD_LEMAH)
        elif sandi_baru != ulangi:
            st.error("Ulangi password tidak sama.")
        else:
            hasil = auth.reset_password(
                peran, id_user, kode, sandi_baru)
            if not hasil["ok"]:
                st.error(hasil["pesan"])
            else:
                st.session_state[KUNCI_KODE_PEMULIHAN] = {
                    "akun": hasil["akun"],
                    "kode": hasil["kode_pemulihan"],
                    "dari": "lupa",
                }
                st.rerun()

    if st.button("← Kembali ke masuk", key="auth_lupa_kembali",
                 type="secondary", width="stretch"):
        st.session_state["auth_mode"] = "masuk"
        st.rerun()


def _masuk_sebagai(akun: dict) -> None:
    """Menyimpan sesi login (session_state + token cookie) lalu ke Beranda."""
    st.session_state[KUNCI_PENGGUNA] = {
        "id": akun["id"],
        "nama": akun.get("nama") or akun["id"],
        "peran": akun["peran"],
    }
    st.session_state["auth_flash"] = (
        "sukses", f"Selamat datang, {akun.get('nama') or akun['id']}!")
    _simpan_token_cookie(auth.buat_token_sesi(akun))
    st.rerun()


def pastikan_kode_tamu() -> str:
    """Mengambil/membuat kode tamu di URL (?tamu=...)."""
    lama = st.query_params.get("tamu")
    if isinstance(lama, list):
        lama = lama[0] if lama else None
    if auth.kode_tamu_valid(lama):
        return str(lama)
    baru = auth.buat_kode_tamu()
    st.query_params["tamu"] = baru
    return baru


def masuk_tamu() -> None:
    """Masuk mode 'Coba tanpa akun' (data tersimpan lewat kode tamu URL)."""
    pastikan_kode_tamu()
    st.session_state[KUNCI_PENGGUNA] = {
        "id": "tamu", "nama": "Tamu", "peran": auth.PERAN_TAMU}
    st.session_state["auth_dari_tamu"] = True
    _hapus_token_cookie()
    st.rerun()


def baca_token_cookie() -> str:
    """Membaca token sesi dari cookie (aman bila context tidak tersedia)."""
    try:
        cookie = st.context.cookies
        mentah = cookie.get(auth.NAMA_COOKIE_SESI)
        if isinstance(mentah, (str, bytes)) and str(mentah):
            return str(mentah)
    except Exception:
        pass
    return ""


KUNCI_COOKIE_TERTUNDA = "_auth_cookie_tertunda"


def _jadwalkan_cookie(nilai: str) -> None:
    """Menyimpan perintah tulis/hapus cookie untuk dijalankan saat render."""
    st.session_state[KUNCI_COOKIE_TERTUNDA] = str(nilai or "")


def terapkan_cookie_tertunda() -> None:
    """Menulis/menghapus cookie sesi lewat JavaScript di browser."""
    if KUNCI_COOKIE_TERTUNDA not in st.session_state:
        return
    nilai = st.session_state.pop(KUNCI_COOKIE_TERTUNDA)
    if not nilai:
        st.html(
            f"""
            <script>
              document.cookie = "{auth.NAMA_COOKIE_SESI}=; path=/; "
                + "max-age=0; SameSite=Lax";
            </script>
            """,
            unsafe_allow_javascript=True,
        )
        return
    aman = str(nilai).replace("\\", "\\\\").replace("'", "\\'")
    st.html(
        f"""
        <script>
          document.cookie = "{auth.NAMA_COOKIE_SESI}={aman}; "
            + "path=/; max-age={auth.LAMA_SESI_HARI * 24 * 3600}; "
            + "SameSite=Lax";
        </script>
        """,
        unsafe_allow_javascript=True,
    )


def _simpan_token_cookie(token: str) -> None:
    st.session_state["_auth_token"] = token
    _jadwalkan_cookie(token)


def _hapus_token_cookie() -> None:
    st.session_state.pop("_auth_token", None)
    _jadwalkan_cookie("")


def tampilkan_halaman_masuk(banner_path: str, background_path: str) -> None:
    """Menampilkan halaman masuk/daftar/lupa password/mode tamu."""
    terapkan_cookie_tertunda()
    peran_mentah = st.session_state.get(KUNCI_PERAN) or PERAN_MAHASISWA
    peran = auth.normalisasi_peran(peran_mentah)
    if peran is None and peran_mentah in AKSEN_PERAN:
        peran = peran_mentah
    if peran is None and str(peran_mentah).strip().lower() in (
            "dosen wali", "🧑‍🏫 dosen wali"):
        peran = PERAN_DOSEN
    if peran not in AKSEN_PERAN:
        peran = PERAN_MAHASISWA
    aksen = AKSEN_PERAN[peran]

    background_uri = _data_uri(background_path)
    banner_uri = _data_uri(banner_path)
    _pasang_identitas(peran, banner_uri, background_uri)

    with st.container(key="auth_page"):
        # Layar kode pemulihan (setelah daftar / reset password).
        if st.session_state.get(KUNCI_KODE_PEMULIHAN):
            _, kolom_kanan = st.columns([1.15, 0.85], gap="large",
                                         vertical_alignment="center")
            with kolom_kanan:
                with st.container(key="auth_right"):
                    with st.container(key="auth_card"):
                        _layar_kode_pemulihan(banner_uri, background_uri)
            return

        kolom_kiri, kolom_kanan = st.columns([1.15, 0.85], gap="large",
                                             vertical_alignment="center")

        # ---------------- KIRI: banner + sapaan ----------------
        with kolom_kiri:
            with st.container(key="auth_left"):
                if banner_path and os.path.exists(banner_path):
                    with st.container(key="auth_banner"):
                        st.image(banner_path, width="stretch")
                st.markdown(
                    f'<div class="auth-left-greeting">'
                    f'{sapaan_sesuai_waktu()} selamat datang di My GPA'
                    '</div>'
                    '<div class="auth-left-sub">Catat IP, IPK, dan target '
                    'akademikmu dalam satu tempat. Punya akun supaya datamu '
                    'tersimpan atas namamu, atau coba dulu tanpa akun.</div>'
                    '<div class="auth-left-badge">🎓 My GPA · Kalkulator IP '
                    '&amp; IPK</div>',
                    unsafe_allow_html=True)

        # ---------------- KANAN: pemilih peran + kartu form ----------------
        with kolom_kanan:
            with st.container(key="auth_right"):
                _pemilih_peran()
                with st.container(key="auth_card"):
                    _kartu_kepala(peran)

                    pesan = st.session_state.pop("auth_flash", None)
                    if pesan:
                        tipe, teks = pesan
                        {"sukses": st.success, "peringatan": st.warning,
                         "galat": st.error}.get(tipe, st.info)(teks)

                    mode = st.session_state.get("auth_mode", "masuk")
                    if mode == "lupa":
                        _form_lupa_password(peran)
                    else:
                        tab_masuk, tab_daftar = st.tabs(
                            ["Masuk", "Daftar Akun"])
                        with tab_masuk:
                            _tab_masuk(peran)
                        with tab_daftar:
                            _tab_daftar(peran)

                    st.markdown(
                        '<div class="auth-guest-note">Dengan masuk atau '
                        'mendaftar, kamu setuju memakai My GPA untuk '
                        'kepentingan akademik pribadi.</div>',
                        unsafe_allow_html=True)
