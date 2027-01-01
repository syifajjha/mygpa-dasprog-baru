"""
dosen_page.py — Halaman sisi DOSEN WALI dan halaman mahasiswa "Kelas Bimbingan".

Semua pengambilan data lewat kelas.py yang memeriksa hak akses di sisi
server (mahasiswa harus berstatus aktif di kelas milik dosen). Dosen hanya
melihat; tidak ada fungsi yang mengubah data mahasiswa.

Warna aksen dosen: hijau teal (#0d9488). Tata letak menu sama dengan sisi
mahasiswa (sidebar dengan kotak cari menu, grup menu, tombol kartu putih).
"""

from __future__ import annotations

import os
from datetime import datetime

import altair as alt
import pandas as pd
import streamlit as st

import calc
import db
import kelas
import lampu
import ui_komponen

# ---------------------------------------------------------------------------
# KONSTANTA & GAYA
# ---------------------------------------------------------------------------
AKSEN_TEAL = "#0d9488"
AKSEN_TEAL_GELAP = "#115e59"
AKSEN_TEAL_MUDA = "#ccfbf1"

CATATAN_RESMI = kelas.CATATAN_DATA_BUKAN_RESMI

# Diisi oleh app.py dengan objek st.Page supaya switch_page memakai halaman
# yang sama dengan navigasi dosen.
HALAMAN_DOSEN: dict = {}
HALAMAN_MAHASISWA: dict = {}

KUNCI_DETAIL_NIM = "dosen_detail_nim"
KUNCI_DETAIL_KELAS = "dosen_detail_kelas"
KUNCI_FILTER_KELAS = "dosen_filter_kelas"

WARNA_STATUS = {
    lampu.STATUS_HIJAU: "#1b7f3b",
    lampu.STATUS_KUNING: "#b26a00",
    lampu.STATUS_MERAH: "#c62828",
    lampu.STATUS_BELUM: "#5b6b7c",
}

IKON_STATUS = {
    lampu.STATUS_HIJAU: "🟢",
    lampu.STATUS_KUNING: "🟡",
    lampu.STATUS_MERAH: "🔴",
    lampu.STATUS_BELUM: "⚪",
}


def css_dosen() -> str:
    """CSS aksen hijau teal untuk halaman & sidebar dosen."""
    return f"""<style>
:root {{
    --dosen-teal: {AKSEN_TEAL};
    --dosen-teal-gelap: {AKSEN_TEAL_GELAP};
    --dosen-teal-muda: {AKSEN_TEAL_MUDA};
}}
/* Sidebar & tombol menu dosen memakai aksen hijau teal. */
body:has(.st-key-dosen_shell) [data-testid="stSidebar"] {{
    background: linear-gradient(180deg, #ffffff 0%, #e6fffb 100%) !important;
    border-right: 1px solid #b8ece5 !important;
}}
body:has(.st-key-dosen_shell) [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] strong {{
    color: var(--dosen-teal-gelap) !important;
}}
body:has(.st-key-dosen_shell) [data-testid="stSidebar"] .stButton > button {{
    background: #ffffff !important;
    border: 1px solid #b8ece5 !important;
    color: #10403a !important;
    border-radius: 12px !important;
    font-weight: 700 !important;
    text-align: left !important;
    justify-content: flex-start !important;
}}
body:has(.st-key-dosen_shell) [data-testid="stSidebar"] .stButton > button:hover {{
    background: var(--dosen-teal-muda) !important;
    border-color: var(--dosen-teal) !important;
    color: var(--dosen-teal-gelap) !important;
}}
body:has(.st-key-dosen_shell) .stApp {{
    background:
        radial-gradient(900px 420px at 100% -10%, rgba(13, 148, 136, 0.14), transparent 60%),
        radial-gradient(800px 420px at 0% 0%, rgba(38, 198, 218, 0.12), transparent 60%),
        linear-gradient(180deg, #f6fffd 0%, #eefbf8 55%, #f3fbff 100%) !important;
}}
body:has(.st-key-dosen_shell) .stApp::before {{
    background: linear-gradient(90deg, var(--dosen-teal),
        #26c6da 50%, #ffca28) !important;
}}
body:has(.st-key-dosen_shell) .stButton > button[kind="primary"],
body:has(.st-key-dosen_shell) [data-testid="stFormSubmitButton"] > button {{
    background: linear-gradient(135deg, var(--dosen-teal),
        #26c6da) !important;
    border: 0 !important;
    color: #ffffff !important;
}}
body:has(.st-key-dosen_shell) [data-testid="stMetricValue"] {{
    color: var(--dosen-teal-gelap) !important;
}}
body:has(.st-key-dosen_shell) h1 {{
    color: var(--dosen-teal-gelap) !important;
}}
body:has(.st-key-dosen_shell) [data-testid="stSidebar"] .stButton > button[kind="secondary"] {{
    background: #f0fdfa !important;
    border-color: var(--dosen-teal) !important;
    color: var(--dosen-teal-gelap) !important;
    justify-content: center !important;
    text-align: center !important;
}}
.dosen-catatan-resmi {{
    background: #fff8e6;
    border: 1px solid #f2d19b;
    border-left: 4px solid #e59400;
    color: #6b4500;
    border-radius: 10px;
    padding: 0.55rem 0.8rem;
    font-size: 0.86rem;
    font-weight: 600;
    line-height: 1.45;
    margin: 0.15rem 0 0.6rem;
}}
.dosen-kartu-status {{
    border-radius: 14px;
    padding: 0.85rem 0.95rem;
    border: 1px solid #d6e9ff;
    background: #ffffff;
    box-shadow: 0 10px 22px -20px rgba(16, 42, 67, 0.5);
    height: 100%;
}}
.dosen-kartu-angka {{
    font-size: 1.9rem;
    font-weight: 800;
    line-height: 1.1;
}}
.dosen-kartu-label {{
    font-size: 0.86rem;
    font-weight: 700;
    color: #486581;
    margin-top: 0.15rem;
}}
.dosen-lampu-baris {{
    display: flex;
    gap: 0.65rem;
    align-items: flex-start;
    padding: 0.6rem 0.75rem;
    border-radius: 12px;
    border: 1px solid #dbe7f3;
    background: #ffffff;
    margin-bottom: 0.4rem;
}}
.dosen-lampu-nama {{
    font-weight: 800;
    color: #102a43;
}}
.dosen-lampu-alasan {{
    color: #334e68;
    font-size: 0.88rem;
    line-height: 1.4;
}}
.dosen-legenda {{
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
    margin: 0.3rem 0 0.6rem;
}}
.dosen-legenda-item {{
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
    padding: 0.3rem 0.65rem;
    border-radius: 999px;
    background: #ffffff;
    border: 1px solid #dbe7f3;
    font-size: 0.82rem;
    font-weight: 700;
    color: #334e68;
}}
.dosen-kode-kelas {{
    display: inline-block;
    font-family: "Consolas", "Courier New", monospace;
    font-size: 1.1rem;
    font-weight: 800;
    letter-spacing: 0.14em;
    background: #ffffff;
    border: 1px dashed var(--dosen-teal);
    color: var(--dosen-teal-gelap);
    border-radius: 10px;
    padding: 0.3rem 0.7rem;
}}
.dosen-kelas-kartu {{
    border: 1px solid #cdeae4;
    border-radius: 14px;
    background: #ffffff;
    padding: 0.9rem 1rem;
    margin-bottom: 0.6rem;
}}
.dosen-kelas-judul {{
    font-weight: 800;
    font-size: 1.02rem;
    color: #102a43;
}}
.dosen-kelas-sub {{
    color: #486581;
    font-size: 0.86rem;
}}
/* Peta Panas IP: layar sempit memakai gulir horizontal. */
.st-key-dosen_peta_panas_gulir {{
    overflow-x: auto;
    -webkit-overflow-scrolling: touch;
    max-width: 100%;
}}
.st-key-dosen_peta_panas_gulir [data-testid="stVegaLiteChart"],
.st-key-dosen_peta_panas_gulir [data-testid="stArrowVegaLiteChart"] {{
    min-width: 100%;
}}
@media (max-width: 768px) {{
    .st-key-dosen_peta_panas_gulir {{
        overflow-x: auto !important;
    }}
    .st-key-dosen_peta_panas_gulir canvas,
    .st-key-dosen_peta_panas_gulir svg {{
        min-width: 520px;
    }}
}}
/* ---------- Beranda Dosen Wali: tata letak pusat kendali ---------- */
.dosen-hero {{
    background: linear-gradient(135deg, #0d9488 0%, #26c6da 100%);
    color: #ffffff;
    border-radius: 18px;
    padding: 1.1rem 1.25rem;
    margin: 0.2rem 0 0.9rem;
    box-shadow: 0 18px 34px -24px rgba(13, 148, 136, 0.85);
}}
.dosen-hero-judul {{
    font-size: 1.35rem;
    font-weight: 800;
    line-height: 1.2;
    margin: 0;
    color: #ffffff;
}}
.dosen-hero-sub {{
    font-size: 0.88rem;
    color: #e6fffb;
    margin-top: 0.2rem;
}}
.dosen-hero-sapaan {{
    display: inline-block;
    font-size: 0.8rem;
    font-weight: 700;
    color: #10403a;
    background: #ffffff;
    border-radius: 999px;
    padding: 0.25rem 0.7rem;
    margin-bottom: 0.45rem;
}}
@media (max-width: 520px) {{
    .dosen-hero-judul {{ font-size: 1.1rem; }}
}}
</style>"""


CSS_IDENTITAS_DOSEN = """<style>
/* ===================================================================
   IDENTITAS VISUAL SISI DOSEN WALI (teal gelap) — sengaja dibedakan
   total dari tema biru cerah mahasiswa: sidebar gelap, banner teal,
   kartu metrik, form, tabel, tab, dan pautan memakai nuansa teal.
   Semua aturan dibatasi body:has(.st-key-dosen_shell) agar halaman
   mahasiswa & mode tamu tidak berubah sama sekali.
   =================================================================== */
/* ---------- Banner teal khas dosen ---------- */
.dosen-banner {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.9rem;
    flex-wrap: wrap;
    background: linear-gradient(120deg, #064e3b 0%, #0d9488 55%, #14b8a6 100%);
    border: 1px solid #0f766e;
    border-radius: 16px;
    padding: 0.9rem 1.1rem;
    margin-bottom: 0.9rem;
    box-shadow: 0 16px 32px -22px rgba(4, 47, 46, 0.85);
}
.dosen-banner-kiri {
    display: flex;
    align-items: center;
    gap: 0.75rem;
    min-width: 0;
}
.dosen-banner-ikon {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 2.6rem;
    height: 2.6rem;
    border-radius: 12px;
    background: #ffffff;
    font-size: 1.35rem;
    flex: 0 0 auto;
}
.dosen-banner-kicker {
    font-size: 0.66rem;
    font-weight: 800;
    letter-spacing: 0.16em;
    color: #99f6e4;
}
.dosen-banner-judul {
    font-size: 1.12rem;
    font-weight: 800;
    color: #ffffff;
    line-height: 1.2;
}
.dosen-banner-sub {
    font-size: 0.8rem;
    color: #ccfbf1;
    line-height: 1.3;
}
.dosen-banner-chip {
    display: inline-block;
    padding: 0.28rem 0.7rem;
    border-radius: 999px;
    background: #ffffff;
    color: #115e59;
    font-size: 0.74rem;
    font-weight: 800;
    white-space: nowrap;
}

/* ---------- Sidebar dosen gelap teal (mahasiswa tetap cerah) ---------- */
body:has(.st-key-dosen_shell) [data-testid="stSidebar"] {
    background: linear-gradient(180deg, #042f2e 0%, #115e59 52%, #0f766e 100%) !important;
    border-right: 1px solid #134e4a !important;
}
body:has(.st-key-dosen_shell) [data-testid="stSidebar"] h1,
body:has(.st-key-dosen_shell) [data-testid="stSidebar"] h2,
body:has(.st-key-dosen_shell) [data-testid="stSidebar"] h3,
body:has(.st-key-dosen_shell) [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
body:has(.st-key-dosen_shell) [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] strong {
    color: #ecfeff !important;
}
body:has(.st-key-dosen_shell) [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] strong {
    display: block;
    font-size: 0.7rem;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: #5eead4 !important;
    margin-top: 0.9rem;
    margin-bottom: 0.1rem;
    padding-bottom: 0.25rem;
    border-bottom: 1px dashed rgba(153, 246, 228, 0.35);
}
body:has(.st-key-dosen_shell) [data-testid="stSidebar"] .stCaption,
body:has(.st-key-dosen_shell) [data-testid="stSidebar"] [data-testid="stCaptionContainer"],
body:has(.st-key-dosen_shell) [data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {
    color: #a7f3d0 !important;
}
body:has(.st-key-dosen_shell) [data-testid="stSidebar"] label,
body:has(.st-key-dosen_shell) [data-testid="stSidebar"] [data-testid="stWidgetLabel"] p {
    color: #99f6e4 !important;
}
body:has(.st-key-dosen_shell) [data-testid="stSidebar"] [data-baseweb="input"] > div {
    background: rgba(4, 47, 46, 0.55) !important;
    border: 1px solid rgba(94, 234, 212, 0.45) !important;
    border-radius: 12px !important;
}
body:has(.st-key-dosen_shell) [data-testid="stSidebar"] [data-baseweb="input"] input {
    color: #ecfeff !important;
}
body:has(.st-key-dosen_shell) [data-testid="stSidebar"] [data-baseweb="input"] input::placeholder {
    color: #99f6e4 !important;
}
body:has(.st-key-dosen_shell) [data-testid="stSidebar"] .stButton > button,
body:has(.st-key-dosen_shell) [data-testid="stSidebar"] .stButton > button[kind="secondary"] {
    background: rgba(255, 255, 255, 0.08) !important;
    border: 1px solid rgba(94, 234, 212, 0.35) !important;
    color: #ecfeff !important;
    font-weight: 700 !important;
    text-align: left !important;
    justify-content: flex-start !important;
    box-shadow: none !important;
    transform: none !important;
}
body:has(.st-key-dosen_shell) [data-testid="stSidebar"] .stButton > button p,
body:has(.st-key-dosen_shell) [data-testid="stSidebar"] .stButton > button span,
body:has(.st-key-dosen_shell) [data-testid="stSidebar"] [data-baseweb="button"] p {
    color: #ecfeff !important;
}
body:has(.st-key-dosen_shell) [data-testid="stSidebar"] .stButton > button:hover,
body:has(.st-key-dosen_shell) [data-testid="stSidebar"] .stButton > button[kind="secondary"]:hover {
    background: rgba(20, 184, 166, 0.30) !important;
    border-color: #5eead4 !important;
    color: #ffffff !important;
    box-shadow: none !important;
    transform: none !important;
}
body:has(.st-key-dosen_shell) [data-testid="stSidebar"] .stButton > button:hover p,
body:has(.st-key-dosen_shell) [data-testid="stSidebar"] .stButton > button:hover span {
    color: #ffffff !important;
}
body:has(.st-key-dosen_shell) [data-testid="stSidebar"] .stButton > button[kind="primary"] {
    background: linear-gradient(135deg, #14b8a6, #facc15) !important;
    border: 0 !important;
    color: #042f2e !important;
    text-align: center !important;
    justify-content: center !important;
}
body:has(.st-key-dosen_shell) [data-testid="stSidebar"] hr {
    border-color: rgba(153, 246, 228, 0.28) !important;
}
body:has(.st-key-dosen_shell) [data-testid="stSidebar"] [data-testid="stSidebarHeader"] {
    background: transparent !important;
}
/* Logo UMS di sidebar dosen diberi kartu putih agar terbaca di latar gelap. */
body:has(.st-key-dosen_shell) .st-key-dosen_sidebar_logo {
    background: #ffffff;
    border-radius: 14px;
    padding: 0.55rem 0.7rem;
    border: 1px solid rgba(153, 246, 228, 0.65);
    box-shadow: 0 8px 20px -12px rgba(0, 0, 0, 0.5);
    margin-bottom: 0.35rem;
}
body:has(.st-key-dosen_shell) .st-key-dosen_sidebar_logo img {
    display: block;
    margin: 0 auto;
}

/* ---------- Badge dosen di sidebar ---------- */
body:has(.st-key-dosen_shell) .dosen-badge {
    background: #99f6e4 !important;
    color: #042f2e !important;
    border: 1px solid #5eead4 !important;
}

/* ---------- Judul & permukaan utama halaman dosen ---------- */
body:has(.st-key-dosen_shell) h1 {
    color: #115e59 !important;
    border-left: 6px solid #14b8a6;
    padding-left: 0.65rem;
    line-height: 1.25;
}
body:has(.st-key-dosen_shell) h2,
body:has(.st-key-dosen_shell) h3 {
    color: #0f766e !important;
}
body:has(.st-key-dosen_shell) [data-testid="stMetric"] {
    background: linear-gradient(150deg, #ffffff 0%, #e6fffb 100%) !important;
    border: 1px solid #99f6e4 !important;
    box-shadow: 0 12px 24px -20px rgba(4, 47, 46, 0.6) !important;
}
body:has(.st-key-dosen_shell) [data-testid="stMetricLabel"] {
    color: #115e59 !important;
}
body:has(.st-key-dosen_shell) [data-testid="stMetricValue"] {
    color: #042f2e !important;
}
body:has(.st-key-dosen_shell) [data-testid="stVerticalBlockBorderWrapper"] {
    border-color: #99f6e4 !important;
    background: rgba(255, 255, 255, 0.9) !important;
}
body:has(.st-key-dosen_shell) [data-testid="stExpander"] {
    border-color: #99f6e4 !important;
    background: #f0fdfa !important;
}
body:has(.st-key-dosen_shell) [data-testid="stForm"] {
    background: rgba(255, 255, 255, 0.92) !important;
    border: 1px solid #99f6e4 !important;
}
body:has(.st-key-dosen_shell) [data-baseweb="input"] > div,
body:has(.st-key-dosen_shell) [data-baseweb="select"] > div,
body:has(.st-key-dosen_shell) [data-baseweb="textarea"] > div {
    border-color: #5eead4 !important;
    background: #ffffff !important;
}
body:has(.st-key-dosen_shell) [data-testid="stDataFrame"] {
    border: 1px solid #99f6e4 !important;
}
body:has(.st-key-dosen_shell) [data-testid="stAlert"] {
    border-left: 4px solid #0d9488;
}
body:has(.st-key-dosen_shell) [data-testid="stMain"] .stTabs [data-baseweb="tab"] {
    background: #ccfbf1 !important;
    color: #115e59 !important;
    border: 1px solid #5eead4 !important;
}
body:has(.st-key-dosen_shell) [data-testid="stMain"] .stTabs [data-baseweb="tab"][aria-selected="true"] {
    background: linear-gradient(135deg, #0f766e, #14b8a6) !important;
    color: #ffffff !important;
    border-color: transparent !important;
}
body:has(.st-key-dosen_shell) [data-testid="stMain"] .stTabs [data-baseweb="tab"][aria-selected="true"] p {
    color: #ffffff !important;
}
body:has(.st-key-dosen_shell) [data-testid="stMain"] .stButton > button:not([kind="primary"]),
body:has(.st-key-dosen_shell) [data-testid="stMain"] .stDownloadButton > button:not([kind="primary"]) {
    background: #ffffff !important;
    border-color: #5eead4 !important;
    color: #115e59 !important;
}
body:has(.st-key-dosen_shell) [data-testid="stMain"] .stButton > button:not([kind="primary"]):hover,
body:has(.st-key-dosen_shell) [data-testid="stMain"] .stDownloadButton > button:not([kind="primary"]):hover {
    background: #ccfbf1 !important;
    border-color: #0d9488 !important;
}
body:has(.st-key-dosen_shell) [data-testid="stMain"] .stButton > button[kind="primary"],
body:has(.st-key-dosen_shell) [data-testid="stMain"] .stDownloadButton > button[kind="primary"],
body:has(.st-key-dosen_shell) [data-testid="stMain"] [data-testid="stFormSubmitButton"] > button {
    background: linear-gradient(135deg, #0d9488, #14b8a6) !important;
    border: 0 !important;
    color: #ffffff !important;
}
body:has(.st-key-dosen_shell) [data-testid="stMain"] .stProgress > div > div > div > div {
    background: linear-gradient(90deg, #0d9488, #5eead4) !important;
}
body:has(.st-key-dosen_shell) [data-testid="stMain"] .stProgress > div > div > div {
    background: #ccfbf1 !important;
}
/* Latar halaman dosen: gradasi teal-hati + pola halus, beda dari mahasiswa */
body:has(.st-key-dosen_shell) .stApp {
    background:
        radial-gradient(1000px 520px at 6% -10%, rgba(20, 184, 166, 0.22), transparent 62%),
        radial-gradient(900px 480px at 100% 0%, rgba(13, 148, 136, 0.18), transparent 58%),
        linear-gradient(180deg, #ecfdf9 0%, #d7f7f0 50%, #effbf9 100%) !important;
}
body:has(.st-key-dosen_shell) .stApp::before {
    background: linear-gradient(90deg, #0f766e, #14b8a6 50%, #facc15) !important;
    height: 5px !important;
}
/* Baris informasi fitur di Beranda dosen (pengganti hero mahasiswa) */
.dosen-info-strip {
    border: 1px dashed #5eead4;
    background: #f0fdfa;
    color: #115e59;
    border-radius: 12px;
    padding: 0.6rem 0.8rem;
    font-size: 0.86rem;
    line-height: 1.45;
}
/* Tombol di kolom kartu Beranda dosen: teks boleh 2 baris, tidak ellipsis. */
body:has(.st-key-dosen_shell) [data-testid="stMain"] [data-testid="stColumn"] .stButton > button {
    white-space: normal !important;
    line-height: 1.2 !important;
    font-size: 0.76rem !important;
    padding: 0.35rem 0.45rem !important;
    min-height: 0 !important;
    text-align: center !important;
    justify-content: center !important;
}
</style>"""


def pasang_gaya_dosen() -> None:
    st.markdown(css_dosen(), unsafe_allow_html=True)
    st.markdown(CSS_IDENTITAS_DOSEN, unsafe_allow_html=True)


def catatan_resmi() -> None:
    """Catatan wajib di semua halaman dosen."""
    st.markdown(
        f'<div class="dosen-catatan-resmi">ℹ️ {CATATAN_RESMI}</div>',
        unsafe_allow_html=True)


def _ke_halaman(nama: str) -> None:
    """Pindah ke salah satu halaman dosen yang terdaftar di app.py."""
    halaman = HALAMAN_DOSEN.get(nama)
    if halaman is not None:
        st.switch_page(halaman)
    else:
        st.rerun()


# ---------------------------------------------------------------------------
# HELPER TAMPILAN
# ---------------------------------------------------------------------------
def _buka_detail(dosen: str, nim: str, kelas_id: int | None,
                 halaman_sasaran) -> None:
    """Menyimpan pilihan mahasiswa lalu pindah ke halaman Detail."""
    st.session_state[KUNCI_DETAIL_NIM] = nim
    st.session_state[KUNCI_DETAIL_KELAS] = kelas_id
    st.switch_page(halaman_sasaran)


def _tombol_kembali() -> None:
    if st.button("← Beranda Dosen Wali", key="dosen_kembali_beranda"):
        _ke_halaman("beranda_dosen")


def _nama_kelas(kelas_id: int | None) -> str:
    if not kelas_id:
        return "-"
    kelas_baris = db.ambil_kelas(kelas_id)
    return kelas_baris["nama"] if kelas_baris else "-"


def _pilihan_kelas(dosen: str, kunci: str,
                   label: str = "Kelas") -> int | None:
    """Selectbox kelas milik dosen; None bila belum ada kelas."""
    kelas_list = kelas.daftar_kelas(dosen)
    if not kelas_list:
        return None
    opsi = {f"{k['nama']} · {k['tahun_ajaran'] or 'tanpa tahun'}": k["id"]
            for k in kelas_list}
    pilihan = st.selectbox(label, list(opsi.keys()), key=kunci)
    return opsi[pilihan]


def _tabel_ke_dataframe(daftar: list[dict]) -> pd.DataFrame:
    return pd.DataFrame([{
        "Nama": m["nama"],
        "NIM": m["nim"],
        "IPK": calc.format_angka(m.get("ipk"), 2),
        "IP terakhir": calc.format_angka(m.get("ip_terakhir"), 2),
        "SKS lulus": f"{float(m.get('sks_lulus') or 0):g}",
        "Status lampu": (f"{IKON_STATUS.get(m.get('status'), '')} "
                         f"{m.get('status')}"),
        "Pembaruan terakhir": m.get("waktu_pembaruan") or "-",
    } for m in daftar])


def _pindah(nama: str) -> None:
    """Callback pindah halaman dosen (untuk tombol di empty-state)."""
    _halaman = HALAMAN_DOSEN.get(nama)
    if _halaman is not None:
        st.switch_page(_halaman)


def tampilkan_profil_dosen(dosen: str) -> None:
    """Identitas singkat dosen wali (dipakai Beranda & Profil Dosen)."""
    profil = db.ambil_profil_dosen(dosen)
    k1, k2, k3 = st.columns(3)
    k1.metric("Nama dosen", profil.get("nama") or "-")
    k2.metric("NIDN/NIP", profil.get("nidn") or "-")
    k3.metric("Program studi", profil.get("prodi") or "-")
    baris = []
    if profil.get("fakultas"):
        baris.append(f"Fakultas: {profil['fakultas']}")
    if profil.get("kontak"):
        baris.append(f"Kontak: {profil['kontak']}")
    if profil.get("jam_konsultasi"):
        baris.append(f"Jam konsultasi: {profil['jam_konsultasi']}")
    if baris:
        st.caption(" · ".join(baris))


def _kosong_kelas(judul: str, penjelasan: str, contoh: str | None = None,
                  catatan: str | None = None) -> None:
    """Empty-state bersama saat dosen belum punya kelas."""
    ui_komponen.kartu_kosong(
        judul, penjelasan,
        langkah=["Buat kelas bimbingan & tahun ajaran.",
                 "Bagikan kode kelas / tautan undangan ke mahasiswa.",
                 "Setujui permintaan gabung; data langsung tampil di sini."],
        contoh=contoh,
        tombol=[
            ("➕ Buat kelas pertama", "dosen_kosong_buat_kelas",
             lambda: _pindah("kelas_bimbingan_dosen")),
            ("📖 Lihat panduan", "dosen_kosong_panduan",
             lambda: st.session_state.update({"dosen_panduan_buka": True})),
        ],
        catatan=catatan, ikon="📚")


def _kosong_detail() -> None:
    ui_komponen.kartu_kosong(
        "Belum ada mahasiswa dipilih",
        "Pilih satu mahasiswa dari Daftar Mahasiswa untuk melihat kartu "
        "detail: status lampu beserta alasannya, tren IP, nilai per semester, "
        "target vs capaian, dan syarat kelulusan yang belum terpenuhi.",
        langkah=["Buka Daftar Mahasiswa.",
                 "Pilih mahasiswa pada kolom “Pilih mahasiswa”.",
                 "Tekan tombol “👁️ Buka Detail”."],
        contoh="Status lampu + tren IP + target vs capaian + syarat belum.",
        tombol=[("👥 Buka Daftar Mahasiswa", "dosen_kosong_detail_daftar",
                 lambda: _pindah("daftar_mahasiswa"))])


def _kosong_anggota(judul: str, contoh: str | None = None,
                    catatan: str | None = None) -> None:
    """Empty-state saat kelas ada tetapi belum ada anggota aktif."""
    ui_komponen.kartu_kosong(
        judul,
        "Kelas sudah dibuat, tetapi belum ada mahasiswa yang aktif bergabung. "
        "Bagikan kode kelas Anda; setelah mahasiswa bergabung dan disetujui, "
        "halaman ini akan terisi otomatis.",
        langkah=["Salin kode kelas dari menu Kelas Bimbingan.",
                 "Mahasiswa memasukkan kode di menu Kelas Bimbingan miliknya.",
                 "Setujui permintaan bergabung; data langsung tampil."],
        contoh=contoh,
        tombol=[
            ("🏫 Buka Kelas Bimbingan", "dosen_kosong_kelas_anggota",
             lambda: _pindah("kelas_bimbingan_dosen")),
        ],
        catatan=catatan, ikon="👥")


# ===========================================================================
# SISI MAHASISWA: KELAS BIMBINGAN
# ===========================================================================
def hal_kelas_bimbingan(nim: str) -> None:
    """Menu mahasiswa 'Kelas Bimbingan' (grup Lainnya)."""
    st.title("🎓 Kelas Bimbingan")
    st.caption("Bergabung dengan kelas dosen wali dengan kode kelas. Kamu "
               "yang memutuskan data apa yang dibagikan, dan bisa keluar "
               "kapan saja.")
    st.info(
        "Kelas Bimbingan adalah fitur OPSIONAL untuk terhubung dengan "
        "dosen wali. Dosen wali hanya bisa melihat datamu setelah kamu "
        "menyetujui permintaan bergabung. Fitur ini tidak terhubung ke "
        "data resmi BAAK atau fakultas.")

    # ---------------- Kode kelas + layar persetujuan ----------------
    st.subheader("Gabung dengan kode kelas")
    kode_query = st.query_params.get("kelas")
    if isinstance(kode_query, list):
        kode_query = kode_query[0] if kode_query else ""
    if kode_query and not st.session_state.get("mhs_kode_kelas"):
        st.session_state["mhs_kode_kelas"] = str(kode_query).upper()[:6]
    kode = st.text_input(
        "Kode kelas", key="mhs_kode_kelas", max_chars=6,
        placeholder="contoh: AB2CDE",
        help="Minta kode kelas 6 karakter kepada dosen walimu.")
    kode_bersih = str(kode or "").strip().upper()
    if kode_bersih:
        kelas_ditemukan = kelas.cari_kelas_kode(kode_bersih)
        if not kelas_ditemukan:
            st.error("Kode kelas tidak ditemukan. Periksa lagi kodenya.")
        elif not int(kelas_ditemukan.get("terbuka") or 0):
            st.warning("Pendaftaran kelas ini sedang ditutup oleh dosen.")
        else:
            with st.container(border=True, key="mhs_layar_persetujuan"):
                st.markdown(
                    f"### Kelas: {kelas_ditemukan['nama']}")
                st.markdown(
                    f"**Dosen wali:** {kelas_ditemukan['nama_dosen']}  \n"
                    f"**Tahun ajaran:** "
                    f"{kelas_ditemukan['tahun_ajaran'] or '-'}")
                st.markdown("**Data yang akan terlihat oleh dosen wali:**")
                st.markdown(
                    f'<div class="dosen-kelas-sub">'
                    f'{kelas.PENJELASAN_PERSETUJUAN}</div>',
                    unsafe_allow_html=True)
                setuju = st.checkbox(
                    "Saya mengerti dan setuju data di atas dibagikan kepada "
                    "dosen wali ini.",
                    key="mhs_setuju_kelas")
                if st.button("Kirim permintaan bergabung",
                             key="mhs_kirim_gabung", type="primary",
                             disabled=not setuju):
                    hasil = kelas.ajukan_gabung(kode_bersih, nim, True)
                    if hasil.get("ok"):
                        st.session_state["flash"] = (
                            "sukses", "Permintaan bergabung dikirim. Tunggu "
                            "persetujuan dosen wali.")
                        st.rerun()
                    else:
                        st.error(hasil.get("pesan", "Gagal bergabung."))

    st.divider()
    st.subheader("Kelas yang kamu ikuti")
    daftar = kelas.daftar_kelas_mahasiswa(nim)
    if not daftar:
        st.info("Kamu belum bergabung dengan kelas bimbingan mana pun.")
    for item in daftar:
        status = item["status"]
        label_status = {
            "menunggu": "⏳ Menunggu persetujuan dosen wali",
            "aktif": "✅ Aktif",
            "ditolak": "❌ Ditolak",
        }.get(status, status)
        with st.container(border=True, key=f"mhs_kelas_{item['id']}"):
            st.markdown(
                f"**{item['nama']}** · {item['tahun_ajaran'] or '-'}  \n"
                f"Dosen wali: **{item['nama_dosen']}**  \n"
                f"Status: **{label_status}**")
            if status == "menunggu":
                st.caption("Data belum bisa dilihat dosen wali sampai "
                           "permintaan disetujui.")
            if status == "ditolak":
                st.caption("Ditolak oleh dosen wali. Kamu bisa mengajukan "
                           "ulang dengan kode yang sama bila pendaftaran "
                           "masih dibuka.")
            if st.button("Keluar dari kelas",
                         key=f"mhs_keluar_kelas_{item['id']}",
                         type="secondary"):
                if kelas.keluar_kelas(item["id"], nim):
                    st.session_state["flash"] = (
                        "sukses", "Kamu sudah keluar dari kelas. Dosen wali "
                        "langsung tidak bisa melihat datamu.")
                    st.rerun()

    st.divider()
    st.subheader("Siapa yang membuka datamu dan kapan")
    st.caption("Catatan ini transparan: setiap kali dosen wali membuka "
               "halaman Detail datamu, kejadiannya dicatat di sini.")
    jejak = kelas.jejak_akses_mahasiswa(nim)
    if not jejak:
        st.info("Belum ada dosen wali yang membuka datamu.")
    else:
        df = pd.DataFrame([{
            "Dosen Wali": j["nama_dosen"],
            "Halaman": j["halaman"],
            "Waktu": j["waktu_tampil"],
        } for j in jejak])
        st.dataframe(df, hide_index=True, width="stretch")


# ===========================================================================
# SISI DOSEN
# ===========================================================================
def hal_beranda_dosen(dosen: str, nama: str) -> None:
    """Beranda Dosen Wali — pusat kendali harian perwalian akademik."""
    jam = datetime.now().hour
    sapaan = ("Selamat pagi" if 4 <= jam < 11 else
              "Selamat siang" if 11 <= jam < 15 else
              "Selamat sore" if 15 <= jam < 18 else
              "Selamat malam")
    profil = db.ambil_profil_dosen(dosen)
    nama_tampil = profil.get("nama") or nama or dosen

    st.markdown(
        f'<div class="dosen-hero">'
        f'<div class="dosen-hero-sapaan">{sapaan}, {nama_tampil}</div>'
        f'<div class="dosen-hero-judul">Pusat Kendali Perwalian</div>'
        f'<div class="dosen-hero-sub">Pusat kendali perwalian akademik — '
        f'pantau kelas, lampu akademik, rencana studi, dan tindak lanjut '
        f'mahasiswa bimbinganmu.</div></div>',
        unsafe_allow_html=True)
    st.title("🏠 Beranda Dosen Wali")
    catatan_resmi()
    if st.button("👤 Profil Dosen", key="dosen_beranda_ke_profil"):
        _ke_halaman("profil_dosen")

    kelas_list = kelas.daftar_kelas(dosen)
    if not kelas_list:
        st.info(
            "**Kelas Bimbingan**: buat kelas dan bagikan kode kelas agar "
            "mahasiswa bimbingan bisa mengajukan bergabung. **Meja Perwalian**: "
            "lihat rencana studi mahasiswa lalu setujui atau minta revisi.")
        st.subheader("Mulai dalam tiga langkah")
        with st.container(border=True):
            st.markdown(
                "1. **Buat kelas + tahun ajaran** di menu Kelas Bimbingan.\n"
                "2. **Salin kode kelas/tautan undangan** dan bagikan ke "
                "mahasiswa bimbingan.\n"
                "3. **Setujui permintaan bergabung**; data mahasiswa aktif "
                "langsung tampil di beranda ini.")
        _kosong_kelas(
            "Belum ada kelas bimbingan",
            "Kelas adalah pintu masuk semua fitur perwalian: lampu, peta panas, "
            "meja perwalian, dan lembar bimbingan. Buat satu kelas, bagikan "
            "kodenya, lalu setujui mahasiswa yang bergabung.",
            contoh="Kartu “Perlu perhatian hari ini”, daftar kiriman rencana, "
                   "dan tindak lanjut belum selesai.")
        if st.button("➕ Buat kelas pertama",
                     key="dosen_buat_kelas_pertama", type="primary"):
            _ke_halaman("kelas_bimbingan_dosen")
        return

    st.subheader("Identitas dosen wali")
    tampilkan_profil_dosen(dosen)
    if not (profil.get("nama") or profil.get("fakultas")
            or profil.get("prodi")):
        st.caption("Lengkapi identitas di menu 👤 Profil Dosen agar tampil "
                   "di beranda dan lembar bimbingan.")

    perhatian = kelas.perhatian_hari_ini(dosen)
    kiriman_menunggu = perwalian.jumlah_menunggu_dosen(dosen)
    tindak_belum = tindak.jumlah_tindak_belum_selesai(dosen)

    st.subheader("Perlu perhatian hari ini")
    k1, k2, k3, k4, k5, k6 = st.columns(6)
    kartu = [
        (k1, "Status merah", perhatian["merah"], "#c62828",
         "Lihat Lampu Lalu Lintas", "dosen_ke_lampu"),
        (k2, "Status kuning", perhatian["kuning"], "#b26a00",
         "Lihat Lampu Lalu Lintas", "dosen_ke_lampu_kuning"),
        (k3, "Permintaan bergabung", perhatian["menunggu"], "#0d9488",
         "Buka Kelas Bimbingan", "dosen_ke_kelas"),
        (k4, "Belum mengisi data", perhatian["belum_ada_data"], "#5b6b7c",
         "Lihat Daftar Mahasiswa", "dosen_ke_daftar_belum"),
        (k5, "Kiriman rencana", kiriman_menunggu, "#0d9488",
         "Buka Meja Perwalian", "dosen_ke_meja_perwalian"),
        (k6, "Tindak lanjut belum selesai", tindak_belum, "#b26a00",
         "Buka Catatan & Tindak Lanjut", "dosen_ke_tindak"),
    ]
    for kol, label, angka, warna, teks_tombol, kunci in kartu:
        with kol:
            st.markdown(
                f'<div class="dosen-kartu-status">'
                f'<div class="dosen-kartu-angka" style="color:{warna};">'
                f'{angka}</div>'
                f'<div class="dosen-kartu-label">{label}</div>'
                '</div>',
                unsafe_allow_html=True)
            if st.button(teks_tombol, key=kunci, width="stretch"):
                if "lampu" in kunci:
                    if kunci == "dosen_ke_lampu_kuning":
                        st.session_state["dosen_filter_lampu"] = (
                            lampu.STATUS_KUNING)
                    else:
                        st.session_state["dosen_filter_lampu"] = (
                            lampu.STATUS_MERAH)
                    _ke_halaman("lampu_lalu_lintas")
                elif "kelas" in kunci:
                    _ke_halaman("kelas_bimbingan_dosen")
                elif kunci == "dosen_ke_meja_perwalian":
                    _ke_halaman("meja_perwalian_dosen")
                elif kunci == "dosen_ke_tindak":
                    _ke_halaman("catatan_tindak_lanjut")
                else:
                    st.session_state["dosen_filter_status"] = (
                        lampu.STATUS_BELUM)
                    _ke_halaman("daftar_mahasiswa")

    st.divider()
    st.subheader("Aksi cepat")
    a1, a2, a3, a4 = st.columns(4)
    with a1:
        if st.button("👥 Daftar Mahasiswa", key="dosen_aksi_daftar",
                     width="stretch"):
            _ke_halaman("daftar_mahasiswa")
    with a2:
        if st.button("🚦 Lampu Lalu Lintas", key="dosen_aksi_lampu",
                     width="stretch"):
            _ke_halaman("lampu_lalu_lintas")
    with a3:
        if st.button("📨 Meja Perwalian", key="dosen_aksi_meja",
                     width="stretch"):
            _ke_halaman("meja_perwalian_dosen")
    with a4:
        if st.button("📝 Catatan & Tindak Lanjut",
                     key="dosen_aksi_tindak", width="stretch"):
            _ke_halaman("catatan_tindak_lanjut")

    st.divider()
    st.subheader("Kelas bimbinganmu")
    for item in kelas_list:
        anggota = db.daftar_anggota_kelas(item["id"], kelas.STATUS_AKTIF)
        menunggu = db.daftar_anggota_kelas(item["id"], kelas.STATUS_MENUNGGU)
        with st.container(border=True, key=f"dosen_beranda_kelas_{item['id']}"):
            st.markdown(
                f"**{item['nama']}** · {item['tahun_ajaran'] or '-'} · "
                f"kode `{item['kode']}`")
            st.caption(f"{len(anggota)} anggota aktif · {len(menunggu)} "
                       f"permintaan menunggu · pendaftaran "
                       f"{'buka' if int(item['terbuka'] or 0) else 'tutup'}")

    st.divider()
    st.subheader("Aktivitas terbaru")
    aktivitas = []
    try:
        for k in perwalian.daftar_kiriman_dosen(dosen)[:5]:
            aktivitas.append((k.get("waktu_tampil", ""),
                              f"Kiriman rencana dari {k.get('nama_mahasiswa')} "
                              f"({k.get('status')})"))
    except Exception:
        pass
    for waktu, teks in sorted(aktivitas, reverse=True)[:5]:
        st.markdown(f"- {teks} · {waktu}")
    if not aktivitas:
        st.caption("Belum ada aktivitas tercatat. Aktivitas muncul setelah "
                   "mahasiswa mengirim rencana atau Anda menulis catatan.")

    if tindak_belum:
        st.divider()
        st.subheader("Tindak lanjut yang belum selesai")
        belum = [t for t in tindak.daftar_tindak_lanjut_dosen(dosen)
                 if t.get("status") != "Selesai"]
        st.dataframe(pd.DataFrame([{
            "Mahasiswa": t.get("nama_mahasiswa"),
            "NIM": t.get("nim"),
            "Isi": t.get("isi"),
            "Status": t.get("status"),
            "Tenggat": t.get("tenggat") or "-",
        } for t in belum[:8]]), hide_index=True, width="stretch")
        if st.button("Buka Catatan & Tindak Lanjut",
                     key="dosen_beranda_buka_tindak", type="secondary"):
            _ke_halaman("catatan_tindak_lanjut")

    if kiriman_menunggu:
        st.divider()
        st.subheader("Kiriman rencana menunggu balasan")
        for k in perwalian.daftar_kiriman_dosen(
                dosen, perwalian.STATUS_MENUNGGU)[:5]:
            st.markdown(
                f"- **{k.get('nama_mahasiswa')}** ({k.get('nim')}) · "
                f"{k.get('kelas_nama')} · {k.get('waktu_tampil')}")
        if st.button("Buka Meja Perwalian", key="dosen_beranda_buka_perwalian",
                     type="secondary"):
            _ke_halaman("meja_perwalian_dosen")


# ===========================================================================
# HALAMAN: PROFIL DOSEN WALI
# ===========================================================================
def hal_profil_dosen(dosen: str, nama: str = "") -> None:
    """Identitas dosen wali: tampil tersimpan, tombol Edit Profile."""
    st.title("👤 Profil Dosen")
    st.caption("Identitas dosen wali yang ditampilkan di beranda bimbingan.")
    catatan_resmi()
    _tombol_kembali()

    profil = db.ambil_profil_dosen(dosen)
    nama_lama = str(profil.get("nama") or "").strip()
    nidn_lama = str(profil.get("nidn") or "").strip()
    fak_lama = str(profil.get("fakultas") or "").strip()
    prodi_lama = str(profil.get("prodi") or "").strip()
    kontak_lama = str(profil.get("kontak") or "").strip()
    jam_lama = str(profil.get("jam_konsultasi") or "").strip()

    def _bersihkan_kunci_profil_dosen() -> None:
        for kunci in list(st.session_state.keys()):
            if (kunci.startswith("profil_dosen_prodi_")
                    or kunci in ("profil_dosen_fakultas",
                                 "profil_dosen_nama", "profil_dosen_nidn",
                                 "profil_dosen_kontak", "profil_dosen_jam")):
                st.session_state.pop(kunci, None)

    terisi = bool(nama_lama or nidn_lama or fak_lama or prodi_lama)
    sedang_edit = bool(st.session_state.get("_profil_dosen_mode_edit", False))
    if terisi and not sedang_edit:
        if st.button("Edit Profile", key="profil_dosen_tombol_edit",
                     type="primary"):
            _bersihkan_kunci_profil_dosen()
            st.session_state["_profil_dosen_mode_edit"] = True
            st.rerun()
        st.subheader("Identitas dosen wali")
        tampilkan_profil_dosen(dosen)
        if profil.get("diperbarui"):
            st.caption(f"Terakhir diperbarui: {profil['diperbarui']}")
        return

    if terisi:
        st.caption("Perbarui data lama lalu simpan.")

    daftar_fak = calc.daftar_fakultas()
    opsi_fak = ["— Pilih fakultas —"] + daftar_fak
    if fak_lama and fak_lama not in opsi_fak:
        opsi_fak.append(fak_lama)
    idx_fak = opsi_fak.index(fak_lama) if fak_lama in opsi_fak else 0
    fak_in = st.selectbox("Fakultas", opsi_fak, index=idx_fak,
                          key="profil_dosen_fakultas")
    fak_dipilih = "" if fak_in == "— Pilih fakultas —" else fak_in
    daftar_prodi = calc.daftar_prodi(fak_dipilih) if fak_dipilih else []
    opsi_prodi = ["— Pilih program studi —"] + daftar_prodi
    if prodi_lama and prodi_lama not in opsi_prodi:
        opsi_prodi.append(prodi_lama)
    idx_prodi = (opsi_prodi.index(prodi_lama)
                 if prodi_lama in opsi_prodi else 0)
    prodi_in = st.selectbox(
        "Program studi", opsi_prodi, index=idx_prodi,
        key=f"profil_dosen_prodi_{fak_dipilih or 'kosong'}",
        disabled=not fak_dipilih,
        help=("Pilih fakultas dulu untuk melihat daftar program studi."
              if not fak_dipilih else None))
    prodi_dipilih = "" if prodi_in.startswith("— Pilih") else prodi_in

    with st.form("form_profil_dosen"):
        c1, c2 = st.columns(2)
        nama_in = c1.text_input("Nama lengkap", value=profil["nama"] or nama,
                                placeholder="Nama lengkap dosen wali")
        nidn_in = c2.text_input("NIDN/NIP (opsional)", value=nidn_lama,
                                placeholder="contoh: 0612345678")
        d1, d2 = st.columns(2)
        kontak_in = d1.text_input("Kontak (email/WA, opsional)",
                                  value=kontak_lama,
                                  placeholder="contoh: nama@ums.ac.id")
        jam_in = d2.text_input("Jam konsultasi (opsional)", value=jam_lama,
                               placeholder="contoh: Senin 09.00–11.00")
        simpan = st.form_submit_button("💾 Simpan profil", type="primary")
    if simpan:
        db.simpan_profil_dosen(dosen, nama_in, nidn_in, fak_dipilih,
                               prodi_dipilih, kontak_in, jam_in)
        if nama_in.strip():
            try:
                import auth as _auth
                if hasattr(_auth, "ubah_nama_akun"):
                    _auth.ubah_nama_akun("Dosen", dosen, nama_in.strip())
            except Exception:
                pass
        _bersihkan_kunci_profil_dosen()
        st.session_state["_profil_dosen_mode_edit"] = False
        st.session_state["flash"] = ("sukses", "Profil dosen disimpan.")
        st.rerun()
    if terisi and st.button("Batal", key="profil_dosen_batal"):
        _bersihkan_kunci_profil_dosen()
        st.session_state["_profil_dosen_mode_edit"] = False
        st.rerun()


def hal_ringkasan_kelas(dosen: str) -> None:
    st.title("📊 Ringkasan Kelas")
    st.caption("Ringkasan agregat kelas bimbingan. Tidak ada peringkat "
               "antarmahasiswa; hanya status dan sebaran.")
    catatan_resmi()
    _tombol_kembali()

    if not kelas.daftar_kelas(dosen):
        _kosong_kelas(
            "Belum ada kelas — fitur ini menunggu kelas pertamamu",
            "Halaman ini membaca data kelas bimbingan milikmu. Kelas adalah "
            "pintu masuk semua fitur perwalian.",
            contoh="Tabel mahasiswa aktif, status lampu, dan rekap kelas.")
        return

    kelas_id = _pilihan_kelas(dosen, "dosen_ringkasan_kelas")
    daftar = kelas.daftar_mahasiswa_dosen(dosen, kelas_id)
    ringkas = lampu.hitung_ringkasan(daftar)

    st.caption(f"Kelas: **{_nama_kelas(kelas_id)}**")
    k1, k2 = st.columns(2)
    k1.metric("Jumlah anggota aktif", ringkas["jumlah_anggota"])
    if ringkas["cukup"]:
        k2.metric("Rata-rata IPK",
                  calc.format_angka(ringkas["rata_ipk"], 2))
    else:
        k2.metric("Rata-rata IPK", "-")

    # Sebaran status lampu tetap ditampilkan (bukan statistik akademik).
    st.subheader("Sebaran status lampu")
    if ringkas["jumlah_per_status"]:
        df_status = pd.DataFrame([{
            "Status": st_nama,
            "Jumlah": ringkas["jumlah_per_status"].get(st_nama, 0),
        } for st_nama in (lampu.STATUS_HIJAU, lampu.STATUS_KUNING,
                          lampu.STATUS_MERAH, lampu.STATUS_BELUM)])
        st.dataframe(df_status, hide_index=True, width="stretch")

    berdata = sum(1 for m in daftar if m.get("ipk") is not None)
    st.progress(min(1.0, berdata / max(1, lampu.MIN_ANGGOTA_AGREGAT)),
                text=(f"{berdata} dari {lampu.MIN_ANGGOTA_AGREGAT} mahasiswa "
                      f"berdata (minimal {lampu.MIN_ANGGOTA_AGREGAT} untuk "
                      "ringkasan kelas)"))
    if not ringkas["cukup"]:
        st.warning(lampu.PESAN_AGREGAT_KURANG)
        sisa = max(0, lampu.MIN_ANGGOTA_AGREGAT - berdata)
        st.caption("Ringkasan rata-rata dan sebaran predikat akan tampil "
                   f"bila anggota aktif minimal {lampu.MIN_ANGGOTA_AGREGAT} "
                   f"orang. Tersisa {sisa} mahasiswa berdata lagi.")
        st.caption("Salin pengingat untuk mahasiswa yang belum mengisi data:")
        st.code("Halo! Jangan lupa isi nilai semester ini di MyGPA (menu IP "
                "Semester) supaya dosen wali bisa membantu memantau studi. "
                "Terima kasih.", language="text")
        return

    st.subheader("Sebaran predikat")
    if ringkas["sebaran_predikat"]:
        df_pred = pd.DataFrame([
            {"Predikat": nama, "Jumlah": jumlah}
            for nama, jumlah in ringkas["sebaran_predikat"].items()])
        grafik = (
            alt.Chart(df_pred)
            .mark_bar(color=AKSEN_TEAL)
            .encode(
                x=alt.X("Predikat:N", sort=list(
                    ringkas["sebaran_predikat"].keys()),
                    title="Predikat"),
                y=alt.Y("Jumlah:Q", title="Jumlah mahasiswa"),
                tooltip=["Predikat", "Jumlah"],
            )
            .properties(height=280)
        )
        st.altair_chart(grafik, width='stretch')
        st.dataframe(df_pred, hide_index=True, width="stretch")
    else:
        st.info("Belum ada data nilai untuk sebaran predikat.")

    st.subheader("Tren rata-rata IP kelas per semester")
    if ringkas["tren_rata_ip"]:
        df_tren = pd.DataFrame([
            {"Semester": nama, "Rata-rata IP": round(nilai, 2)}
            for nama, nilai in ringkas["tren_rata_ip"].items()])
        grafik2 = (
            alt.Chart(df_tren)
            .mark_line(point=True, color=AKSEN_TEAL)
            .encode(
                x=alt.X("Semester:N", sort=list(
                    ringkas["tren_rata_ip"].keys()), title="Semester"),
                y=alt.Y("Rata-rata IP:Q", title="Rata-rata IP",
                        scale=alt.Scale(domain=[0, 4])),
                tooltip=["Semester", "Rata-rata IP"],
            )
            .properties(height=280)
        )
        st.altair_chart(grafik2, width='stretch')
        st.dataframe(df_tren, hide_index=True, width="stretch")
    else:
        st.info("Belum ada data IP untuk grafik tren.")


def hal_kelas_bimbingan_dosen(dosen: str) -> None:
    st.title("🏫 Kelas Bimbingan")
    st.caption("Buat kelas, bagikan kode kelas, kelola permintaan bergabung, "
               "dan anggota aktif.")
    catatan_resmi()
    _tombol_kembali()

    # ---------------- Buat kelas baru ----------------
    with st.expander("➕ Buat kelas baru", expanded=not bool(
            kelas.daftar_kelas(dosen))):
        with st.form("form_buat_kelas_dosen", clear_on_submit=True):
            c1, c2 = st.columns([2, 1])
            nama_kelas = c1.text_input(
                "Nama kelas", placeholder="contoh: Kelas Wali A 2026")
            tahun = c2.text_input(
                "Tahun ajaran", placeholder="contoh: 2026/2027")
            kirim = st.form_submit_button("Buat kelas", type="primary")
        if kirim:
            hasil = kelas.buat_kelas(dosen, nama_kelas, tahun)
            if not hasil.get("ok"):
                st.error(hasil.get("pesan", "Gagal membuat kelas."))
            else:
                st.session_state["flash"] = (
                    "sukses", f"Kelas dibuat. Kode kelas: "
                    f"{hasil['kelas']['kode']}")
                st.rerun()

    daftar_kelas = kelas.daftar_kelas(dosen)
    if not daftar_kelas:
        _kosong_kelas(
            "Belum ada kelas bimbingan",
            "Gunakan formulir di atas untuk membuat kelas pertamamu, lalu "
            "bagikan kode kelas kepada mahasiswa wali.",
            contoh="Daftar kelas dengan kode 6 karakter dan tombol kelola.")
        return

    # ---------------- Daftar kelas ----------------
    st.subheader("Kelas milikmu")
    for item in daftar_kelas:
        status_buka = bool(int(item["terbuka"] or 0))
        anggota = db.daftar_anggota_kelas(item["id"], kelas.STATUS_AKTIF)
        menunggu = db.daftar_anggota_kelas(item["id"], kelas.STATUS_MENUNGGU)
        with st.container(border=True, key=f"dosen_kelas_{item['id']}"):
            st.markdown(
                f"<div class='dosen-kelas-judul'>{item['nama']}</div>"
                f"<div class='dosen-kelas-sub'>"
                f"Tahun ajaran: {item['tahun_ajaran'] or '-'} · "
                f"{len(anggota)} anggota aktif · {len(menunggu)} permintaan "
                f"menunggu</div>",
                unsafe_allow_html=True)
            kode_col, tombol_col = st.columns([2, 2])
            with kode_col:
                st.markdown(
                    f"Kode kelas: "
                    f"<span class='dosen-kode-kelas'>{item['kode']}</span>",
                    unsafe_allow_html=True)
                st.caption("Pendaftaran: "
                           f"{'BUKA' if status_buka else 'TUTUP'}"
                           + (f" · selesai {'ya' if item.get('selesai') else 'tidak'}")
                           + (f" · batas daftar {item.get('batas_daftar')}"
                              if item.get("batas_daftar") else ""))
                st.code(f"Kode kelas: {item['kode']}", language="text")
                tautan = f"?kelas={item['kode']}"
                st.caption(f"Tautan undangan: `{tautan}`")
            with tombol_col:
                if st.button("🔄 Buat ulang kode",
                             key=f"dosen_ganti_kode_{item['id']}",
                             width="stretch"):
                    kode_baru = kelas.ganti_kode_kelas(item["id"], dosen)
                    if kode_baru:
                        st.session_state["flash"] = (
                            "sukses", f"Kode kelas baru: {kode_baru}")
                        st.rerun()
                if status_buka:
                    if st.button("🔒 Tutup pendaftaran",
                                 key=f"dosen_tutup_{item['id']}",
                                 width="stretch"):
                        kelas.atur_pendaftaran(item["id"], dosen, False)
                        st.session_state["flash"] = (
                            "peringatan", "Pendaftaran kelas ditutup.")
                        st.rerun()
                else:
                    if st.button("🔓 Buka pendaftaran",
                                 key=f"dosen_buka_{item['id']}",
                                 width="stretch"):
                        kelas.atur_pendaftaran(item["id"], dosen, True)
                        st.session_state["flash"] = (
                            "sukses", "Pendaftaran kelas dibuka.")
                        st.rerun()

            # Permintaan bergabung
            if menunggu:
                st.markdown("**Permintaan bergabung**")
                for m in menunggu:
                    nama_mhs = kelas.nama_mahasiswa(m["nim"])
                    kol1, kol2, kol3 = st.columns([3, 1, 1])
                    kol1.markdown(f"**{nama_mhs}** — `{m['nim']}`")
                    if kol2.button("Setujui",
                                   key=f"dosen_setujui_{item['id']}_{m['nim']}",
                                   type="primary"):
                        if kelas.setujui_permintaan(
                                dosen, item["id"], m["nim"]):
                            st.session_state["flash"] = (
                                "sukses", f"{nama_mhs} disetujui bergabung.")
                            st.rerun()
                    if kol3.button("Tolak",
                                   key=f"dosen_tolak_{item['id']}_{m['nim']}"):
                        if kelas.tolak_permintaan(
                                dosen, item["id"], m["nim"]):
                            st.session_state["flash"] = (
                                "peringatan", f"Permintaan {nama_mhs} "
                                "ditolak.")
                            st.rerun()

            with st.expander(f"⚙️ Ubah / arsip kelas {item['nama']}"):
                kc1, kc2 = st.columns(2)
                nama_baru = kc1.text_input("Nama kelas baru",
                                           value=item["nama"],
                                           key=f"dosen_nama_kelas_{item['id']}")
                tahun_baru = kc2.text_input("Tahun ajaran",
                                            value=item["tahun_ajaran"] or "",
                                            key=f"dosen_tahun_kelas_{item['id']}")
                if st.button("💾 Simpan nama/tahun",
                             key=f"dosen_simpan_kelas_{item['id']}"):
                    db.ubah_kelas(item["id"], dosen, nama=nama_baru,
                                  tahun_ajaran=tahun_baru)
                    st.session_state["flash"] = ("sukses", "Kelas diperbarui.")
                    st.rerun()
                st.caption("Arsipkan kelas yang sudah selesai agar tidak "
                           "mengganggu daftar kelas aktif.")
                if st.button("📦 Arsipkan kelas ini",
                             key=f"dosen_arsip_kelas_{item['id']}"):
                    db.arsipkan_kelas(item["id"], dosen)
                    st.session_state["flash"] = ("peringatan",
                                                 "Kelas diarsipkan.")
                    st.rerun()

            # Anggota aktif
            if anggota:
                with st.expander(f"Anggota aktif ({len(anggota)})"):
                    for m in anggota:
                        nama_mhs = kelas.nama_mahasiswa(m["nim"])
                        kol1, kol2 = st.columns([3, 1])
                        kol1.markdown(
                            f"**{nama_mhs}** — `{m['nim']}`")
                        if kol2.button(
                                "Keluarkan",
                                key=f"dosen_keluarkan_{item['id']}_{m['nim']}"):
                            if kelas.keluarkan_anggota(
                                    dosen, item["id"], m["nim"]):
                                st.session_state["flash"] = (
                                    "peringatan", f"{nama_mhs} dikeluarkan "
                                    "dari kelas.")
                                st.rerun()


def hal_daftar_mahasiswa(dosen: str) -> None:
    st.title("👥 Daftar Mahasiswa")
    st.caption("Daftar mahasiswa aktif di kelas bimbinganmu. Pilih satu "
               "mahasiswa untuk membuka halaman Detail (hanya baca).")
    catatan_resmi()
    _tombol_kembali()

    if not kelas.daftar_kelas(dosen):
        _kosong_kelas(
            "Belum ada kelas — fitur ini menunggu kelas pertamamu",
            "Halaman ini membaca data kelas bimbingan milikmu. Kelas adalah "
            "pintu masuk semua fitur perwalian.",
            contoh="Tabel mahasiswa aktif, status lampu, dan rekap kelas.")
        return

    kelas_id = _pilihan_kelas(dosen, KUNCI_FILTER_KELAS)
    daftar = kelas.daftar_mahasiswa_dosen(dosen, kelas_id)
    if not daftar:
        _kosong_anggota(
            "Belum ada anggota aktif di kelas ini",
            contoh="Daftar mahasiswa aktif beserta status lampu & IPK.")
        return

    cari = st.text_input(
        "Cari nama atau NIM", key="dosen_cari_mahasiswa",
        placeholder="Ketik nama atau NIM…")
    opsi_status = ["Semua status", lampu.STATUS_MERAH, lampu.STATUS_KUNING,
                   lampu.STATUS_HIJAU, lampu.STATUS_BELUM]
    status_awal = st.session_state.pop("dosen_filter_status", "Semua status")
    if status_awal not in opsi_status:
        status_awal = "Semua status"
    idx_status = opsi_status.index(status_awal)
    filter_status = st.selectbox(
        "Filter status lampu", opsi_status, index=idx_status,
        key="dosen_filter_status_pilih")

    kata = str(cari or "").strip().lower()
    tersaring = []
    for m in daftar:
        if kata and (kata not in (m["nama"] or "").lower()
                     and kata not in (m["nim"] or "").lower()):
            continue
        if filter_status != "Semua status" and m["status"] != filter_status:
            continue
        tersaring.append(m)

    st.caption(f"Menampilkan {len(tersaring)} dari {len(daftar)} mahasiswa "
               f"aktif.")
    # Ringkasan angka kelas
    ringkasan_angka = {"Merah": 0, "Kuning": 0, "Hijau": 0, "Belum ada data": 0}
    for m in daftar:
        st_m = m.get("status", "Belum ada data")
        if st_m in ringkasan_angka:
            ringkasan_angka[st_m] += 1
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total aktif", len(daftar))
    c2.metric("Merah", ringkasan_angka["Merah"])
    c3.metric("Belum ada data", ringkasan_angka["Belum ada data"])
    c4.metric("Hijau", ringkasan_angka["Hijau"])

    if not tersaring:
        st.warning("Tidak ada mahasiswa yang cocok dengan pencarian/filter.")
        return

    df_tabel = _tabel_ke_dataframe(tersaring)
    st.dataframe(df_tabel, hide_index=True, width="stretch")
    st.download_button("⬇️ Unduh daftar mahasiswa (CSV)",
                       data=df_tabel.to_csv(index=False).encode("utf-8"),
                       file_name="daftar_mahasiswa.csv", mime="text/csv",
                       key="dosen_unduh_daftar_csv")

    st.subheader("Buka detail mahasiswa")
    pilihan = {
        f"{m['nama']} — {m['nim']} ({m['status']})": m
        for m in tersaring
    }
    label = st.selectbox("Pilih mahasiswa", list(pilihan.keys()),
                         key="dosen_pilih_mahasiswa")
    if st.button("👁️ Buka Detail", key="dosen_buka_detail",
                 type="primary"):
        m = pilihan[label]
        st.session_state[KUNCI_DETAIL_NIM] = m["nim"]
        st.session_state[KUNCI_DETAIL_KELAS] = m["kelas_id"]
        _ke_halaman("detail_mahasiswa")


def hal_detail_mahasiswa(dosen: str) -> None:
    st.title("👁️ Detail Mahasiswa")
    catatan_resmi()
    _tombol_kembali()

    nim = str(st.session_state.get(KUNCI_DETAIL_NIM) or "").strip().upper()
    kelas_id = st.session_state.get(KUNCI_DETAIL_KELAS)
    if not nim:
        _kosong_detail()
        return

    # Pemeriksaan hak akses + pencatatan jejak akses di sisi server.
    data = kelas.data_mahasiswa_untuk_dosen(
        dosen, nim, kelas_id, catat_detail=True, halaman="Detail Mahasiswa")
    if data is None:
        st.error("Kamu tidak berhak melihat data mahasiswa ini. Pastikan "
                 "mahasiswa masih berstatus aktif di kelas bimbinganmu.")
        return

    st.subheader(f"{data['nama']} — {data['nim']}")
    st.caption(f"Kelas: {data['kelas_nama']} · pembaruan terakhir: "
               f"{data['waktu_pembaruan']}")
    aksi = st.columns(4)
    if aksi[0].button("✏️ Catatan", key="detail_ke_catatan"):
        _ke_halaman("catatan_tindak_lanjut")
    if aksi[1].button("📨 Meja Perwalian", key="detail_ke_meja"):
        _ke_halaman("meja_perwalian_dosen")
    if aksi[2].button("🎯 Target", key="detail_ke_jalur"):
        _ke_halaman("jalur_lulus")
    if aksi[3].button("🧪 Simulasi", key="detail_ke_simulasi"):
        _ke_halaman("ruang_simulasi_bantuan")

    status = data["status"]
    with st.container(border=True):
        st.markdown(
            f"**Status lampu:** {IKON_STATUS.get(status, '')} **{status}**")
        for alasan in data["alasan"]:
            st.markdown(f"- {alasan}")

    k1, k2, k3 = st.columns(3)
    k1.metric("IPK", calc.format_angka(data["ipk"], 2))
    k2.metric("IP terakhir", calc.format_angka(data["ip_terakhir"], 2))
    k3.metric("SKS lulus", f"{float(data['sks_lulus'] or 0):g}")

    # ---------------- Grafik tren IP per semester ----------------
    st.subheader("Tren IP per semester")
    if data["tren"]:
        df_tren = pd.DataFrame([{
            "Semester": titik["semester"],
            "IP": titik["ip"],
        } for titik in data["tren"] if titik.get("ip") is not None])
        if not df_tren.empty:
            grafik = (
                alt.Chart(df_tren)
                .mark_line(point=True, color=AKSEN_TEAL)
                .encode(
                    x=alt.X("Semester:N", title="Semester"),
                    y=alt.Y("IP:Q", title="IP", scale=alt.Scale(
                        domain=[0, 4])),
                    tooltip=["Semester", "IP"],
                )
                .properties(height=260)
            )
            st.altair_chart(grafik, width='stretch')
        else:
            st.info("Belum ada IP yang bisa digambarkan.")
    else:
        st.info("Belum ada data nilai per semester.")

    # ---------------- Nilai per semester ----------------
    st.subheader("Nilai per semester")
    if data["daftar_semester"]:
        for sem in data["daftar_semester"]:
            mk = sem.get("mk") or []
            with st.expander(
                    f"{sem.get('nama', 'Semester')} "
                    f"({len(mk)} mata kuliah)", expanded=False):
                if not mk:
                    st.caption("Belum ada mata kuliah.")
                    continue
                df_mk = pd.DataFrame([{
                    "Mata kuliah": m.get("nama", ""),
                    "SKS": f"{float(m.get('sks') or 0):g}",
                    "Nilai": m.get("nilai", "-") or "-",
                } for m in mk])
                st.dataframe(df_mk, hide_index=True, width="stretch")
    else:
        st.info("Belum ada data semester.")

    # ---------------- Target vs capaian ----------------
    st.subheader("Target vs capaian")
    target = data.get("target_ipk")
    ipk = data.get("ipk")
    if target is None:
        st.info("Mahasiswa belum mengisi target IPK.")
    else:
        capaian = calc.selisih_ipk(ipk, target)
        t1, t2, t3 = st.columns(3)
        t1.metric("Target IPK", calc.format_angka(target, 2))
        t2.metric("IPK sekarang", calc.format_angka(ipk, 2))
        t3.metric(
            "Selisih",
            "-" if capaian is None else f"{capaian:+.2f}",
            delta=(None if capaian is None else
                   ("sudah melewati target" if capaian >= 0
                    else "masih kurang")),
            delta_color="normal" if capaian is None or capaian >= 0
            else "inverse")
        st.caption("IPK dan predikat memakai fungsi perhitungan yang sama "
                   "dengan aplikasi mahasiswa (calc.py).")

    # ---------------- Syarat lulus yang belum terpenuhi ----------------
    st.subheader("Syarat lulus yang belum terpenuhi")
    if data["syarat_belum"]:
        for teks in data["syarat_belum"]:
            st.markdown(f"- {teks}")
    else:
        st.success("Semua syarat kelulusan akademik yang bisa dicek "
                   "otomatis sudah terpenuhi.")

    st.caption("Halaman ini hanya baca. Data diisi sendiri oleh mahasiswa.")

    if st.button("← Kembali ke Daftar Mahasiswa", key="dosen_kembali_daftar"):
        _ke_halaman("daftar_mahasiswa")


def hal_lampu_lalu_lintas(dosen: str) -> None:
    st.title("🚦 Lampu Lalu Lintas")
    st.caption("Status Hijau/Kuning/Merah tiap mahasiswa beserta alasannya. "
               "Aturan bisa diubah di menu Pengaturan.")
    catatan_resmi()
    _tombol_kembali()

    if not kelas.daftar_kelas(dosen):
        _kosong_kelas(
            "Belum ada kelas — fitur ini menunggu kelas pertamamu",
            "Halaman ini membaca data kelas bimbingan milikmu. Kelas adalah "
            "pintu masuk semua fitur perwalian.",
            contoh="Tabel mahasiswa aktif, status lampu, dan rekap kelas.")
        return

    kelas_id = _pilihan_kelas(dosen, "dosen_lampu_kelas")
    daftar = kelas.daftar_mahasiswa_dosen(dosen, kelas_id)

    # Legenda
    st.markdown(
        '<div class="dosen-legenda">'
        f'<span class="dosen-legenda-item">🟢 <b>Hijau</b> — aman</span>'
        f'<span class="dosen-legenda-item">🟡 <b>Kuning</b> — perlu '
        'perhatian</span>'
        f'<span class="dosen-legenda-item">🔴 <b>Merah</b> — perlu '
        'tindak lanjut</span>'
        f'<span class="dosen-legenda-item">⚪ <b>Belum ada data</b></span>'
        '</div>',
        unsafe_allow_html=True)

    opsi_filter = ["Semua status", lampu.STATUS_MERAH, lampu.STATUS_KUNING,
                   lampu.STATUS_HIJAU, lampu.STATUS_BELUM]
    awal = st.session_state.pop("dosen_filter_lampu", "Semua status")
    if awal not in opsi_filter:
        awal = "Semua status"
    filter_status = st.selectbox(
        "Filter status", opsi_filter, index=opsi_filter.index(awal),
        key="dosen_filter_lampu_pilih")

    if not daftar:
        _kosong_anggota(
            "Belum ada anggota aktif di kelas ini",
            contoh="Daftar mahasiswa aktif beserta status lampu & IPK.")
        return
    urutan_status = {lampu.STATUS_MERAH: 0, lampu.STATUS_KUNING: 1,
                     lampu.STATUS_HIJAU: 2, lampu.STATUS_BELUM: 3}
    daftar_urut = sorted(daftar, key=lambda m: urutan_status.get(m.get("status"), 9))
    hitung_status = {}
    for m in daftar:
        hitung_status[m.get("status")] = hitung_status.get(m.get("status"), 0) + 1
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("🔴 Merah", hitung_status.get(lampu.STATUS_MERAH, 0))
    c2.metric("🟡 Kuning", hitung_status.get(lampu.STATUS_KUNING, 0))
    c3.metric("🟢 Hijau", hitung_status.get(lampu.STATUS_HIJAU, 0))
    c4.metric("⚪ Belum ada data", hitung_status.get(lampu.STATUS_BELUM, 0))
    tampil = [m for m in daftar_urut
              if filter_status == "Semua status"
              or m["status"] == filter_status]
    if not tampil:
        st.info("Tidak ada mahasiswa dengan status tersebut.")
        return

    for m in tampil:
        ikon = IKON_STATUS.get(m["status"], "")
        warna = WARNA_STATUS.get(m["status"], "#334e68")
        alasan = "; ".join(m.get("alasan") or [])
        st.markdown(
            f'<div class="dosen-lampu-baris">'
            f'<div style="font-size:1.2rem;">{ikon}</div>'
            '<div style="flex:1;">'
            f'<div class="dosen-lampu-nama">{m["nama"]} '
            f'<span style="font-weight:600;color:#486581;">'
            f'({m["nim"]})</span> — '
            f'<span style="color:{warna};">{m["status"]}</span></div>'
            f'<div class="dosen-lampu-alasan">{alasan}</div>'
            '</div></div>',
            unsafe_allow_html=True)
        if st.button(f"Lihat detail {m['nama']}",
                     key=f"dosen_lampu_detail_{m['nim']}"):
            st.session_state[KUNCI_DETAIL_NIM] = m["nim"]
            st.session_state[KUNCI_DETAIL_KELAS] = m["kelas_id"]
            _ke_halaman("detail_mahasiswa")


def hal_pengaturan_dosen(dosen: str) -> None:
    st.title("⚙️ Pengaturan")
    st.caption("Atur ambang peringatan Lampu Lalu Lintas per kelas. "
               "Perubahan langsung dipakai di semua halaman.")
    catatan_resmi()
    _tombol_kembali()

    if not kelas.daftar_kelas(dosen):
        _kosong_kelas(
            "Belum ada kelas — fitur ini menunggu kelas pertamamu",
            "Halaman ini membaca data kelas bimbingan milikmu. Kelas adalah "
            "pintu masuk semua fitur perwalian.",
            contoh="Tabel mahasiswa aktif, status lampu, dan rekap kelas.")
        return

    kelas_id = _pilihan_kelas(dosen, "dosen_pengaturan_kelas")
    ambang = kelas.ambil_ambang(dosen, kelas_id)

    st.markdown(f"**Ambang untuk kelas: {_nama_kelas(kelas_id)}**")
    kunci_ambang = f"ambang_dosen_{kelas_id}"
    with st.form(f"form_ambang_dosen_{kelas_id}"):
        c1, c2 = st.columns(2)
        ipk_merah = c1.number_input(
            "IPK batas merah (di bawah nilai ini = merah)",
            min_value=0.0, max_value=4.0, step=0.05,
            value=float(ambang["ipk_merah"]), format="%.2f",
            key=f"{kunci_ambang}_ipk_merah")
        ipk_kuning = c2.number_input(
            "IPK batas kuning (di bawah nilai ini = kuning)",
            min_value=0.0, max_value=4.0, step=0.05,
            value=float(ambang["ipk_kuning"]), format="%.2f",
            key=f"{kunci_ambang}_ipk_kuning")
        turun_merah = c1.number_input(
            "IP turun berturut-turut untuk merah",
            min_value=0, max_value=10, step=1,
            value=int(ambang["turun_merah"]),
            key=f"{kunci_ambang}_turun_merah")
        turun_kuning = c2.number_input(
            "IP turun berturut-turut untuk kuning",
            min_value=0, max_value=10, step=1,
            value=int(ambang["turun_kuning"]),
            key=f"{kunci_ambang}_turun_kuning")
        sks_per_sem = c1.number_input(
            "Rencana SKS per semester",
            min_value=0.0, max_value=30.0, step=1.0,
            value=float(ambang["sks_per_semester"]),
            key=f"{kunci_ambang}_sks_per_semester")
        sks_tertinggal = c2.number_input(
            "SKS tertinggal dari rencana untuk merah (SKS)",
            min_value=0.0, max_value=100.0, step=1.0,
            value=float(ambang["sks_tertinggal_merah"]),
            key=f"{kunci_ambang}_sks_tertinggal_merah")
        selisih_target = c1.number_input(
            "Selisih IPK di bawah target untuk kuning",
            min_value=0.0, max_value=4.0, step=0.05,
            value=float(ambang["selisih_target_kuning"]), format="%.2f",
            key=f"{kunci_ambang}_selisih_target_kuning")
        simpan = st.form_submit_button("💾 Simpan ambang", type="primary")

    if simpan:
        berhasil = kelas.simpan_ambang(dosen, kelas_id, {
            "ipk_merah": ipk_merah,
            "ipk_kuning": ipk_kuning,
            "turun_merah": turun_merah,
            "turun_kuning": turun_kuning,
            "sks_per_semester": sks_per_sem,
            "sks_tertinggal_merah": sks_tertinggal,
            "selisih_target_kuning": selisih_target,
        })
        if berhasil:
            st.session_state["flash"] = (
                "sukses", "Ambang peringatan disimpan untuk kelas ini.")
            st.rerun()
        else:
            st.error("Gagal menyimpan ambang untuk kelas ini.")

    if st.button("↩️ Kembalikan ke bawaan", key="dosen_ambang_bawaan"):
        if kelas.kembalikan_ambang(dosen, kelas_id):
            st.session_state["flash"] = (
                "sukses", "Ambang peringatan dikembalikan ke bawaan.")
            st.rerun()

    st.divider()
    st.caption(
        "Bawaan: merah jika IPK < 2,00 atau IP turun 3 semester berturut-turut "
        "atau SKS lulus tertinggal >= 12 SKS dari rencana; kuning jika IPK "
        "< 2,75 atau IP turun 2 semester berturut-turut atau IPK tertinggal "
        ">= 0,50 dari target; selain itu hijau. Mahasiswa tanpa nilai "
        "berstatus 'Belum ada data'.")


# ===========================================================================
# TAHAP 2: MEJA PERWALIAN (SISI MAHASISWA & SISI DOSEN)
# ===========================================================================
import bantuan  # noqa: E402  (impor lokal untuk memudahkan uji)
import perwalian  # noqa: E402

KUNCI_SARAN_TEKS = "dosen_saran_teks"


def _label_status_kiriman(status: str) -> str:
    warna = {"menunggu": "#b26a00", "disetujui": "#1b7f3b",
             "perlu_revisi": "#c62828"}
    ikon = {"menunggu": "⏳", "disetujui": "✅", "perlu_revisi": "✏️"}
    return (f"{ikon.get(status, '')} "
            f"{perwalian.LABEL_STATUS.get(status, status)}")


def hal_meja_perwalian_mahasiswa(nim: str) -> None:
    """Menu mahasiswa 'Meja Perwalian': status kiriman rencana & balasan."""
    st.title("📨 Meja Perwalian")
    st.caption("Kirim rencana semester depan ke dosen wali dan lihat "
               "balasannya di sini.")
    if not perwalian.kelas_aktif_mahasiswa(nim):
        st.info("Fitur ini aktif setelah kamu bergabung ke kelas "
                "bimbingan. Buka menu Kelas Bimbingan untuk memasukkan "
                "kode kelas dari dosen wali.")
        if st.button("Buka Kelas Bimbingan", key="mhs_meja_ke_kelas",
                     type="primary"):
            halaman = HALAMAN_MAHASISWA.get("🏫 Kelas Bimbingan")
            if halaman is not None:
                st.switch_page(halaman)
            else:  # pragma: no cover - cadangan bila HALAMAN belum diisi
                st.session_state["flash"] = (
                    "peringatan", "Buka menu Kelas Bimbingan lewat sidebar.")
                st.rerun()
        return
    daftar = perwalian.kiriman_mahasiswa(nim)
    if not daftar:
        st.info("Belum ada kiriman. Buka menu **Skenario Semester Depan**, "
                "atur rencanamu, lalu tekan **Kirim ke dosen wali**.")
        return

    for item in daftar:
        status = item.get("status", "menunggu")
        with st.container(border=True, key=f"mhs_kiriman_{item['id']}"):
            st.markdown(
                f"**{item.get('kelas_nama', '-')}** · dosen wali "
                f"**{item.get('nama_dosen', '-')}**  \n"
                f"Dikirim: {item.get('waktu_tampil', '-')} · Status: "
                f"**{_label_status_kiriman(status)}**")
            rencana = item.get("rencana") or {}
            sks = rencana.get("sks_total")
            target = rencana.get("target_ip")
            st.caption(
                f"Target IP: {calc.format_angka(target, 2)} · "
                f"Total SKS rencana: {float(sks or 0):g} · "
                f"{len(rencana.get('mata_kuliah') or [])} mata kuliah")
            if rencana.get("mata_kuliah"):
                st.dataframe(pd.DataFrame([{
                    "Mata kuliah": m.get("nama", ""),
                    "SKS": f"{float(m.get('sks') or 0):g}",
                    "Nilai target": m.get("nilai_target") or "-",
                } for m in rencana["mata_kuliah"]]), hide_index=True,
                    width="stretch")
            if item.get("catatan_mahasiswa"):
                st.markdown(f"**Catatanmu:** {item['catatan_mahasiswa']}")
            if item.get("komentar_dosen"):
                st.markdown(
                    f"**Balasan dosen** "
                    f"({item.get('waktu_balasan_tampil', '-')}): "
                    f"{item['komentar_dosen']}")
            elif status == "menunggu":
                st.caption("Belum ada balasan dari dosen wali.")


def _ringkas_kondisi_mahasiswa(data: dict) -> None:
    """Ringkasan kondisi akademik mahasiswa untuk Meja Perwalian."""
    k1, k2, k3 = st.columns(3)
    k1.metric("IPK", calc.format_angka(data.get("ipk"), 2))
    k2.metric("IP terakhir", calc.format_angka(data.get("ip_terakhir"), 2))
    k3.metric("SKS lulus", f"{float(data.get('sks_lulus') or 0):g}")
    status = data.get("status")
    st.markdown(
        f"**Status lampu:** {IKON_STATUS.get(status, '')} **{status}**")
    for alasan in data.get("alasan") or []:
        st.markdown(f"- {alasan}")
    target = data.get("target_ipk")
    if target is not None:
        st.caption(
            f"Target IPK: {calc.format_angka(target, 2)} · capaian: "
            f"{calc.format_angka(data.get('ipk'), 2)}")
    if data.get("syarat_belum"):
        st.markdown("**Syarat lulus yang belum terpenuhi:**")
        for teks in data["syarat_belum"]:
            st.markdown(f"- {teks}")


def hal_meja_perwalian_dosen(dosen: str) -> None:
    """Menu dosen 'Meja Perwalian': daftar kiriman rencana mahasiswa."""
    st.title("📨 Meja Perwalian")
    st.caption("Kiriman rencana semester depan dari mahasiswa bimbinganmu. "
               "Dosen wali hanya dapat menyetujui atau meminta revisi; isi "
               "rencana tidak bisa diubah.")
    catatan_resmi()
    _tombol_kembali()

    if not kelas.daftar_kelas(dosen):
        _kosong_kelas(
            "Belum ada kelas — fitur ini menunggu kelas pertamamu",
            "Halaman ini membaca data kelas bimbingan milikmu. Kelas adalah "
            "pintu masuk semua fitur perwalian.",
            contoh="Tabel mahasiswa aktif, status lampu, dan rekap kelas.")
        return

    opsi_filter = ["Semua", "Menunggu", "Disetujui", "Perlu revisi"]
    peta_filter = {
        "Semua": None,
        "Menunggu": perwalian.STATUS_MENUNGGU,
        "Disetujui": perwalian.STATUS_DISETUJUI,
        "Perlu revisi": perwalian.STATUS_PERLU_REVISI,
    }
    pilihan_filter = st.selectbox(
        "Filter status", opsi_filter, key="dosen_filter_kiriman")
    daftar = perwalian.daftar_kiriman_dosen(
        dosen, peta_filter.get(pilihan_filter))
    semua = perwalian.daftar_kiriman_dosen(dosen)
    jumlah = {status: sum(1 for k in semua if k.get("status") == status)
              for status in perwalian.LABEL_STATUS}
    st.caption(
        f"Menunggu: {jumlah.get('menunggu', 0)} · "
        f"Disetujui: {jumlah.get('disetujui', 0)} · "
        f"Perlu revisi: {jumlah.get('perlu_revisi', 0)}")

    if not daftar:
        st.info("Belum ada kiriman rencana pada filter ini.")
        st.caption("Minta mahasiswa membuka Skenario Semester Depan lalu "
                   "menekan “Kirim ke dosen wali”. Kamu bisa mengirim "
                   "pengumuman pengingat lewat menu Pengumuman.")
        return

    df = pd.DataFrame([{
        "Tanggal": k.get("waktu_tampil", "-"),
        "Mahasiswa": k.get("nama_mahasiswa", "-"),
        "NIM": k.get("nim", "-"),
        "Kelas": k.get("kelas_nama", "-"),
        "Target IP": calc.format_angka(
            (k.get("rencana") or {}).get("target_ip"), 2),
        "Status": k.get("label_status", "-"),
    } for k in daftar])
    st.dataframe(df, hide_index=True, width="stretch")

    pilihan = {f"{k.get('nama_mahasiswa', '-')} — {k.get('nim')} — "
               f"{k.get('waktu_tampil')}": k for k in daftar}
    label = st.selectbox("Pilih kiriman", list(pilihan.keys()),
                        key="dosen_pilih_kiriman")
    kiriman_pilih = pilihan[label]

    kiriman = perwalian.ambil_kiriman_untuk_dosen(
        dosen, kiriman_pilih["id"], catat=True)
    if kiriman is None:
        st.error("Kamu tidak berhak melihat kiriman ini (mahasiswa tidak "
                 "berstatus aktif di kelasmu).")
        return
    if kiriman.get("jejak_dicatat"):
        st.caption("Pembukaan data ini dicatat di jejak akses mahasiswa.")

    with st.container(border=True):
        st.markdown(
            f"### {kiriman.get('nama_mahasiswa', '-')} "
            f"(`{kiriman.get('nim', '-')}`)")
        st.caption(
            f"Kelas: {kiriman.get('kelas_nama', '-')} · dikirim "
            f"{kiriman.get('waktu_tampil', '-')} · status: "
            f"**{kiriman.get('label_status', '-')}**")
        rencana = kiriman.get("rencana") or {}
        r1, r2, r3 = st.columns(3)
        r1.metric("Target IP", calc.format_angka(
            rencana.get("target_ip"), 2))
        r2.metric("Total SKS rencana", f"{float(rencana.get('sks_total') or 0):g}")
        r3.metric("IPK sekarang", calc.format_angka(
            rencana.get("ipk_sekarang"), 2))
        if rencana.get("mata_kuliah"):
            st.markdown("**Rencana mata kuliah (tidak dapat diubah dosen "
                        "wali):**")
            st.dataframe(pd.DataFrame([{
                "Mata kuliah": m.get("nama", ""),
                "SKS": f"{float(m.get('sks') or 0):g}",
                "Nilai target": m.get("nilai_target") or "-",
            } for m in rencana["mata_kuliah"]]), hide_index=True,
                width="stretch")
        else:
            st.caption("Rencana tidak memuat daftar mata kuliah.")
        if rencana.get("ipk_proyeksi") is not None:
            st.caption(f"Proyeksi IPK dari mahasiswa: "
                       f"{calc.format_angka(rencana.get('ipk_proyeksi'), 2)}")
        if kiriman.get("catatan_mahasiswa"):
            st.markdown(f"**Catatan mahasiswa:** "
                        f"{kiriman['catatan_mahasiswa']}")
        if kiriman.get("komentar_dosen"):
            st.markdown(
                f"**Keputusan sebelumnya** "
                f"({kiriman.get('waktu_balasan_tampil', '-')}): "
                f"{kiriman['komentar_dosen']}")

    # Ringkasan kondisi akademik mahasiswa (hanya baca; tercatat di server).
    st.subheader("Ringkasan kondisi akademik")
    data = kelas.data_mahasiswa_untuk_dosen(
        dosen, kiriman["nim"], kiriman["kelas_id"], catat_detail=False)
    if data is not None:
        _ringkas_kondisi_mahasiswa(data)
    else:
        st.warning("Data mahasiswa tidak bisa dibuka saat ini.")

    # Keputusan dosen: Setujui atau Perlu revisi (hanya status & komentar).
    st.subheader("Keputusan untuk kiriman ini")
    saran = st.session_state.get(KUNCI_SARAN_TEKS) or ""
    if saran:
        st.caption("Saran dari Ruang Simulasi Bantuan (opsional, bisa "
                   "disunting):")
    komentar = st.text_area(
        "Komentar untuk mahasiswa", value=saran,
        key="dosen_komentar_kiriman",
        placeholder="Tulis komentar/saran untuk mahasiswa…")
    k1, k2 = st.columns(2)
    if k1.button("✅ Setujui", key="dosen_setujui_kiriman",
                 type="primary", width="stretch"):
        hasil = perwalian.putuskan_kiriman(
            dosen, kiriman["id"], perwalian.STATUS_DISETUJUI, komentar)
        if hasil.get("ok"):
            st.session_state["flash"] = (
                "sukses", "Kiriman disetujui.")
            st.rerun()
        else:
            st.error(hasil.get("pesan", "Gagal menyimpan keputusan."))
    if k2.button("✏️ Perlu revisi", key="dosen_revisi_kiriman",
                 width="stretch"):
        hasil = perwalian.putuskan_kiriman(
            dosen, kiriman["id"], perwalian.STATUS_PERLU_REVISI, komentar)
        if hasil.get("ok"):
            st.session_state["flash"] = (
                "peringatan", "Mahasiswa diminta merevisi rencananya.")
            st.rerun()
        else:
            st.error(hasil.get("pesan", "Gagal menyimpan keputusan."))


# ===========================================================================
# TAHAP 2: RUANG SIMULASI BANTUAN (hanya baca; memori tampilan)
# ===========================================================================
def hal_ruang_simulasi_bantuan(dosen: str) -> None:
    st.title("🧪 Ruang Simulasi Bantuan")
    st.caption("Coba skenario perubahan nilai mahasiswa. Hasil simulasi hanya "
               "ada di tampilan dan tidak pernah menulis ke data mahasiswa.")
    catatan_resmi()
    _tombol_kembali()

    st.markdown(
        f'<div class="dosen-catatan-resmi" style="background:#e6fffb;'
        f'border-color:#b8ece5;border-left-color:{AKSEN_TEAL};color:#115e59;">'
        f'🧪 <b>{bantuan.LABEL_SIMULASI}</b></div>',
        unsafe_allow_html=True)

    if not kelas.daftar_kelas(dosen):
        _kosong_kelas(
            "Belum ada kelas — fitur ini menunggu kelas pertamamu",
            "Halaman ini membaca data kelas bimbingan milikmu. Kelas adalah "
            "pintu masuk semua fitur perwalian.",
            contoh="Tabel mahasiswa aktif, status lampu, dan rekap kelas.")
        return

    kelas_id = _pilihan_kelas(dosen, "dosen_simulasi_kelas")
    daftar = kelas.daftar_mahasiswa_dosen(dosen, kelas_id)
    if not daftar:
        _kosong_anggota(
            "Belum ada anggota aktif di kelas ini",
            contoh="Daftar mahasiswa aktif beserta status lampu & IPK.")
        return

    opsi_mhs = {f"{m['nama']} — {m['nim']}": m for m in daftar}
    label_mhs = st.selectbox("Pilih mahasiswa", list(opsi_mhs.keys()),
                             key="dosen_simulasi_mahasiswa")
    mhs = opsi_mhs[label_mhs]

    paket = perwalian.data_simulasi_untuk_dosen(
        dosen, mhs["nim"], catat=True)
    if paket is None:
        st.error("Kamu tidak berhak mengakses data mahasiswa ini.")
        return
    daftar_mk = paket["daftar_mk"]
    if not daftar_mk:
        st.info("Mahasiswa ini belum punya mata kuliah bernilai.")
        return

    skala = (paket["mahasiswa"].get("skala") or calc.SKALA_DEFAULT)
    opsi_nilai_daftar = [h for h in calc.huruf_terurut(skala)]
    opsi_mk = {
        f"{m['nama']} ({m['semester']}) — nilai {m['nilai']}": m
        for m in daftar_mk
    }
    c1, c2 = st.columns(2)
    pilih_mk = c1.selectbox("Mata kuliah", list(opsi_mk.keys()),
                            key="dosen_simulasi_mk")
    mhs_mk = opsi_mk[pilih_mk]
    nilai_awal_idx = (opsi_nilai_daftar.index(mhs_mk["nilai"])
                      if mhs_mk["nilai"] in opsi_nilai_daftar else 0)
    nilai_baru = c2.selectbox(
        "Nilai baru", opsi_nilai_daftar, index=nilai_awal_idx,
        key="dosen_simulasi_nilai",
        format_func=lambda h: f"{h} ({skala[h]:.1f})")

    kirim = st.button("Jalankan simulasi", key="dosen_jalankan_simulasi",
                     type="primary")
    if kirim or st.session_state.get("dosen_simulasi_aktif") == mhs["nim"]:
        if kirim:
            st.session_state["dosen_simulasi_aktif"] = mhs["nim"]
            st.session_state["dosen_simulasi_hasil"] = {
                "nim": mhs["nim"], "nama_mk": mhs_mk["nama"],
                "nilai_baru": nilai_baru}
        pilihan_simpan = st.session_state.get("dosen_simulasi_hasil") or {}
        if pilihan_simpan.get("nim") == mhs["nim"]:
            hasil = perwalian.jalankan_simulasi_untuk_dosen(
                dosen, mhs["nim"], pilihan_simpan.get("nama_mk", ""),
                pilihan_simpan.get("nilai_baru", ""))
            if hasil is None:
                st.error("Data mahasiswa tidak bisa diakses.")
                return
            st.markdown(
                f"### {hasil.get('nama_mahasiswa')} — "
                f"{hasil.get('nama_mk')} ({hasil.get('semester')})")
            st.caption(
                f"Nilai {hasil.get('nilai_lama')} → "
                f"**{hasil.get('nilai_baru')}**")
            h1, h2, h3, h4 = st.columns(4)
            h1.metric("IP semester", calc.format_angka(
                hasil.get("ip_baru"), 2),
                delta=(None if hasil.get("selisih_ip") is None
                       else calc.format_perubahan(hasil.get("selisih_ip"))))
            h2.metric("IPK", calc.format_angka(hasil.get("ipk_baru"), 2),
                      delta=(None if hasil.get("selisih_ipk") is None
                             else calc.format_perubahan(
                                 hasil.get("selisih_ipk"))))
            h3.metric("Predikat", hasil.get("predikat_baru") or "-",
                      delta=(None if hasil.get("predikat_awal") ==
                             hasil.get("predikat_baru")
                             else f"dari {hasil.get('predikat_awal')}"))
            h4.metric("Target IPK", calc.format_angka(
                hasil.get("target_ipk"), 2))
            saran = hasil.get("saran_teks") or ""
            st.text_area("Hasil simulasi (siap disalin)", value=saran,
                         key="dosen_hasil_simulasi_teks", height=140)
            if st.button("📋 Salin hasil sebagai saran",
                         key="dosen_salin_saran", type="secondary"):
                st.session_state[KUNCI_SARAN_TEKS] = saran
                st.success("Hasil simulasi disimpan sebagai saran. Buka "
                           "**Meja Perwalian** atau **Lembar Bimbingan** "
                           "untuk memakainya.")
            st.caption(f"🧪 {bantuan.LABEL_SIMULASI}. Data nilai mahasiswa "
                       "tidak berubah.")


# ===========================================================================
# TAHAP 2: LEMBAR BIMBINGAN (PDF satu halaman A4)
# ===========================================================================
def hal_lembar_bimbingan(dosen: str) -> None:
    st.title("📄 Lembar Bimbingan")
    st.caption("Ringkasan satu halaman A4 per mahasiswa untuk dibawa ke "
               "pertemuan perwalian. Pembuatan lembar dicatat di jejak akses "
               "mahasiswa.")
    catatan_resmi()
    _tombol_kembali()

    if not kelas.daftar_kelas(dosen):
        _kosong_kelas(
            "Belum ada kelas — fitur ini menunggu kelas pertamamu",
            "Halaman ini membaca data kelas bimbingan milikmu. Kelas adalah "
            "pintu masuk semua fitur perwalian.",
            contoh="Tabel mahasiswa aktif, status lampu, dan rekap kelas.")
        return

    kelas_id = _pilihan_kelas(dosen, "dosen_lembar_kelas")
    daftar = kelas.daftar_mahasiswa_dosen(dosen, kelas_id)
    if not daftar:
        _kosong_anggota(
            "Belum ada anggota aktif di kelas ini",
            contoh="Daftar mahasiswa aktif beserta status lampu & IPK.")
        return

    opsi_mhs = {f"{m['nama']} — {m['nim']}": m for m in daftar}
    label_mhs = st.selectbox("Pilih mahasiswa", list(opsi_mhs.keys()),
                             key="dosen_lembar_mahasiswa")
    mhs = opsi_mhs[label_mhs]

    saran = st.session_state.get(KUNCI_SARAN_TEKS) or ""
    catatan_pertemuan = st.text_area(
        "Catatan pertemuan (opsional)", value=saran,
        key="dosen_catatan_pertemuan",
        placeholder="Catatan singkat hasil pertemuan…")
    siapkan = st.button("📄 Buat Lembar Bimbingan (PDF)",
                        key="dosen_buat_lembar", type="primary")
    if siapkan or st.session_state.get("dosen_lembar_nim") == mhs["nim"]:
        if siapkan:
            st.session_state["dosen_lembar_nim"] = mhs["nim"]
        paket = perwalian.data_lembar_bimbingan(dosen, mhs["nim"])
        if paket is None:
            st.error("Kamu tidak berhak membuat lembar untuk mahasiswa ini.")
            return
        data = paket["data"]
        st.caption("Ringkasan yang masuk ke lembar:")
        _ringkas_kondisi_mahasiswa(data)
        import pdf_export as _pdf
        isi_pdf = _pdf.build_lembar_bimbingan_pdf(
            profil=data.get("profil"),
            mahasiswa={"nama": data["nama"], "nim": data["nim"],
                       "kelas": data["kelas_nama"]},
            pengaturan={"skala": data.get("skala") or calc.SKALA_DEFAULT},
            semester=data.get("daftar_semester") or [],
            status_lampu={"status": data.get("status"),
                          "alasan": data.get("alasan") or []},
            target_ipk=data.get("target_ipk"),
            syarat_belum=data.get("syarat_belum") or [],
            nama_dosen=paket.get("nama_dosen", ""),
            catatan_pertemuan=catatan_pertemuan,
        )
        st.download_button(
            "⬇️ Unduh Lembar Bimbingan (.pdf)",
            data=isi_pdf,
            file_name=f"lembar_bimbingan_{data['nim']}.pdf",
            mime="application/pdf",
            key="dosen_unduh_lembar",
            width="stretch",
        )
        st.caption("Pembuatan lembar ini dicatat di jejak akses mahasiswa.")


# ===========================================================================
# TAHAP 2: PETA PANAS IP
# ===========================================================================
def hal_peta_panas(dosen: str) -> None:
    st.title("🗺️ Peta Panas IP")
    st.caption("Kisi warna IP per semester. Baris diurutkan berdasarkan nama "
               "atau NIM (bukan IP) supaya bukan peringkat. Angka IP tertulis "
               "di dalam sel agar terbaca tanpa warna.")
    catatan_resmi()
    _tombol_kembali()

    if not kelas.daftar_kelas(dosen):
        _kosong_kelas(
            "Belum ada kelas — fitur ini menunggu kelas pertamamu",
            "Halaman ini membaca data kelas bimbingan milikmu. Kelas adalah "
            "pintu masuk semua fitur perwalian.",
            contoh="Tabel mahasiswa aktif, status lampu, dan rekap kelas.")
        return

    c1, c2 = st.columns(2)
    kelas_id = _pilihan_kelas(dosen, "dosen_panas_kelas")
    urutkan = c1.selectbox(
        "Urutkan baris", ["Nama", "NIM"], key="dosen_panas_urut")
    peta = perwalian.data_peta_panas_dosen(
        dosen, kelas_id, urutkan=("nim" if urutkan == "NIM" else "nama"),
        catat=True)
    if not peta["baris"]:
        _kosong_anggota(
            "Belum ada anggota aktif di kelas ini",
            contoh="Kisi warna IP tiap mahasiswa per semester.")
        return

    # Legenda warna.
    legenda_html = "".join(
        f'<span class="dosen-legenda-item">'
        f'<span style="display:inline-block;width:12px;height:12px;'
        f'border-radius:3px;background:{l["warna"]};'
        f'border:1px solid #cbd5e1;"></span>{l["label"]}</span>'
        for l in bantuan.legenda_peta_panas())
    st.markdown(f'<div class="dosen-legenda">{legenda_html}</div>',
                unsafe_allow_html=True)

    # Data bagi Altair: baris (nama/NIM) x semester x IP + teks angka.
    baris_data = []
    for b in peta["baris"]:
        for sem in peta["kolom"]:
            ip = b["nilai"].get(sem)
            baris_data.append({
                "Mahasiswa": f"{b['nama']} ({b['nim']})",
                "NIM": b["nim"],
                "Semester": sem,
                "IP": ip,
                "Label": bantuan.panjang_format_sel(ip),
            })
    if not baris_data:
        st.info("Belum ada data semester untuk peta panas.")
        return
    df = pd.DataFrame(baris_data)
    urutan_baris = [f"{b['nama']} ({b['nim']})" for b in peta["baris"]]
    skala_warna = alt.Scale(
        domain=[0, 2.0, 2.75, 3.5, 4.0],
        range=["#f6c9c9", "#fde3b3", "#c9ecd2", "#7fd3a3", "#3fa66f"],
        clamp=True,
    )
    dasar = alt.Chart(df).encode(
        y=alt.Y("Mahasiswa:N", sort=urutan_baris, title="Mahasiswa",
                axis=alt.Axis(labelLimit=220)),
        x=alt.X("Semester:N", sort=peta["kolom"], title="Semester"),
    )
    kotak = dasar.mark_rect(stroke="#ffffff", strokeWidth=1).encode(
        color=alt.condition(
            alt.datum.IP != None,  # noqa: E711
            alt.Color("IP:Q", scale=skala_warna,
                      legend=alt.Legend(title="IP (rendah→tinggi)")),
            alt.value("#e9eef5")),
        tooltip=["Mahasiswa", "Semester", "Label"],
    )
    teks = dasar.mark_text(fontSize=12, fontWeight="bold").encode(
        text=alt.Text("Label:N"),
        color=alt.condition(
            alt.datum.IP != None, alt.value("#102a43"),
            alt.value("#5b6b7c")),  # noqa: E711
    )
    grafik = (kotak + teks).properties(
        height=max(240, 34 * len(urutan_baris)),
        width=max(420, 115 * len(peta["kolom"])),
    )
    with st.container(key="dosen_peta_panas_gulir"):
        st.altair_chart(grafik, width="stretch")
    # Tabel teks pendamping (cadangan agar tetap terbaca di layar sempit).
    with st.expander("Lihat tabel IP (teks)"):
        baris_tabel = []
        for b in peta["baris"]:
            baris_tabel.append({
                "NIM": b["nim"],
                "Nama": b["nama"],
                **{sem: bantuan.panjang_format_sel(b["nilai"].get(sem))
                   for sem in peta["kolom"]},
            })
        st.dataframe(pd.DataFrame(baris_tabel), hide_index=True,
                     width="stretch")
    st.caption("Sel kosong berwarna netral. Layar sempit dapat digulir "
               "horizontal. Pembukaan peta ini dicatat di jejak akses "
               "masing-masing mahasiswa.")


# ===========================================================================
# TAHAP 3
# ===========================================================================
import jalur  # noqa: E402
import tindak  # noqa: E402

KUNCI_CATATAN_PILIH = "dosen_catatan_mhs"


def _label_kategori_jalur(kategori: str) -> str:
    ikon = {
        jalur.KATEGORI_DI_JALUR: "🟢",
        jalur.KATEGORI_PERLU_DIPERCEPAT: "🟡",
        jalur.KATEGORI_BERISIKO: "🔴",
        jalur.KATEGORI_BELUM_DATA: "⚪",
    }
    return f"{ikon.get(kategori, '')} {kategori}"


def _data_tambahan_syarat(data: dict) -> dict:
    """Data non-akademik tersimpan untuk cek syarat lulus (jika ada)."""
    return {
        "nilai_ta": (data.get("tugas_akhir") or {}).get("nilai_ta"),
        "similarity": (data.get("tugas_akhir") or {}).get("similarity"),
    }


def hal_jalur_lulus(dosen: str) -> None:
    st.title("🎓 Jalur Lulus")
    st.caption("Perkiraan kelulusan tepat waktu dari kecepatan SKS dan "
               "syarat lulus UMS yang tersimpan di aplikasi.")
    catatan_resmi()
    _tombol_kembali()
    st.markdown(
        f'<div class="dosen-catatan-resmi" style="background:#e6fffb;'
        f'border-color:#b8ece5;border-left-color:{AKSEN_TEAL};color:#115e59;">'
        f'ℹ️ <b>{jalur.CATATAN_PERKIRAAN}</b></div>',
        unsafe_allow_html=True)

    if not kelas.daftar_kelas(dosen):
        _kosong_kelas(
            "Belum ada kelas — fitur ini menunggu kelas pertamamu",
            "Halaman ini membaca data kelas bimbingan milikmu. Kelas adalah "
            "pintu masuk semua fitur perwalian.",
            contoh="Tabel mahasiswa aktif, status lampu, dan rekap kelas.")
        return

    kelas_id = _pilihan_kelas(dosen, "dosen_jalur_kelas")
    daftar = kelas.daftar_mahasiswa_dosen(dosen, kelas_id)
    if not daftar:
        _kosong_anggota(
            "Belum ada anggota aktif di kelas ini",
            contoh="Daftar mahasiswa aktif beserta status lampu & IPK.")
        return

    baris = []
    for m in daftar:
        info = jalur.hitung_jalur_lulus(
            m.get("daftar_semester") or [],
            skala=m.get("skala") or calc.SKALA_DEFAULT,
            aturan=m.get("syarat_lulus") or {},
            data_tambahan=_data_tambahan_syarat(m))
        baris.append((m, info))

    rekap_kategori = {k: sum(1 for _, i in baris if i["kategori"] == k)
                      for k in (jalur.KATEGORI_DI_JALUR,
                                jalur.KATEGORI_PERLU_DIPERCEPAT,
                                jalur.KATEGORI_BERISIKO,
                                jalur.KATEGORI_BELUM_DATA)}
    k1, k2, k3, k4 = st.columns(4)
    for kol, (nama, warna) in zip(
            (k1, k2, k3, k4),
            ((jalur.KATEGORI_DI_JALUR, "#1b7f3b"),
             (jalur.KATEGORI_PERLU_DIPERCEPAT, "#b26a00"),
             (jalur.KATEGORI_BERISIKO, "#c62828"),
             (jalur.KATEGORI_BELUM_DATA, "#5b6b7c"))):
        with kol:
            st.markdown(
                f'<div class="dosen-kartu-status">'
                f'<div class="dosen-kartu-angka" style="color:{warna};">'
                f'{rekap_kategori[nama]}</div>'
                f'<div class="dosen-kartu-label">{nama}</div></div>',
                unsafe_allow_html=True)

    opsi = ["Semua kategori", jalur.KATEGORI_DI_JALUR,
            jalur.KATEGORI_PERLU_DIPERCEPAT, jalur.KATEGORI_BERISIKO,
            jalur.KATEGORI_BELUM_DATA]
    filter_k = st.selectbox("Filter kategori", opsi, key="dosen_jalur_filter")
    tampil = [(m, i) for m, i in baris
              if filter_k == "Semua kategori" or i["kategori"] == filter_k]
    if not tampil:
        st.info("Tidak ada mahasiswa pada kategori tersebut.")
        return

    for m, info in tampil:
        with st.container(border=True, key=f"dosen_jalur_{m['nim']}"):
            st.markdown(
                f"**{m['nama']}** ({m['nim']}) — "
                f"**{_label_kategori_jalur(info['kategori'])}**")
            k = st.columns(3)
            k[0].metric("SKS lulus",
                        f"{float(info.get('sks_lulus') or 0):g}")
            k[1].metric("SKS masih kurang",
                        f"{float(info.get('sks_kurang') or 0):g}")
            k[2].metric("Estimasi semester lulus",
                        str(info.get("estimasi_semester_lulus") or "-"))
            for alasan in info.get("alasan") or []:
                st.markdown(f"- {alasan}")
            if info.get("syarat_belum"):
                st.caption("Syarat yang belum terpenuhi: "
                           + "; ".join(info["syarat_belum"]))
            if st.button(f"Lihat detail {m['nama']}",
                         key=f"dosen_jalur_detail_{m['nim']}"):
                st.session_state[KUNCI_DETAIL_NIM] = m["nim"]
                st.session_state[KUNCI_DETAIL_KELAS] = m["kelas_id"]
                _ke_halaman("detail_mahasiswa")


def hal_penghambat(dosen: str) -> None:
    st.title("📉 Mata Kuliah Penghambat")
    st.caption("Mata kuliah yang paling banyak mendapat nilai D/E atau "
               "diulang di kelas. Ditampilkan sebagai angka agregat tanpa "
               "nama mahasiswa.")
    catatan_resmi()
    _tombol_kembali()

    if not kelas.daftar_kelas(dosen):
        _kosong_kelas(
            "Belum ada kelas — fitur ini menunggu kelas pertamamu",
            "Halaman ini membaca data kelas bimbingan milikmu. Kelas adalah "
            "pintu masuk semua fitur perwalian.",
            contoh="Tabel mahasiswa aktif, status lampu, dan rekap kelas.")
        return
    kelas_id = _pilihan_kelas(dosen, "dosen_hambat_kelas")
    daftar = kelas.daftar_mahasiswa_dosen(dosen, kelas_id)
    hasil = jalur.hitung_penghambat(daftar)
    st.caption(f"Kelas: **{_nama_kelas(kelas_id)}** · mahasiswa berdata: "
               f"{hasil['jumlah_berdata']}")

    if not hasil["cukup"]:
        st.warning(hasil["pesan"])
        return
    if not hasil["mata_kuliah"]:
        st.info(f"Belum ada mata kuliah penghambat yang memenuhi syarat "
                f"(diambil minimal {jalur.MIN_PENGAMBIL_MK} mahasiswa).")
        return

    st.caption(f"Aturan: hanya tampil jika mahasiswa berdata minimal "
               f"{jalur.MIN_MAHASISWA_AGREGAT} orang dan satu mata kuliah "
               f"diambil minimal {jalur.MIN_PENGAMBIL_MK} mahasiswa. Tidak ada "
               f"nama mahasiswa di tabel ini.")
    df = pd.DataFrame([{
        "Mata kuliah": row["nama"],
        "Jumlah pengambil": row["jumlah_pengambil"],
        "Jumlah nilai D": row["jumlah_de"],
        "Jumlah nilai E": row["jumlah_e"],
        "Jumlah diulang": row["jumlah_diulang"],
        "Mahasiswa terdampak": row["jumlah_penghambat"],
    } for row in hasil["mata_kuliah"]])
    st.dataframe(df, hide_index=True, width="stretch")
    st.caption("Catatan: tabel ini angka agregat, bukan peringkat mahasiswa. "
               "Nama mahasiswa sengaja tidak ditampilkan.")


def hal_catatan_tindak_lanjut(dosen: str) -> None:
    st.title("📝 Catatan dan Tindak Lanjut")
    st.caption("Catatan pertemuan dan daftar tindak lanjut per mahasiswa. "
               "Catatan hanya terlihat oleh dosen yang menulisnya.")
    catatan_resmi()
    _tombol_kembali()

    if not kelas.daftar_kelas(dosen):
        _kosong_kelas(
            "Belum ada kelas — fitur ini menunggu kelas pertamamu",
            "Halaman ini membaca data kelas bimbingan milikmu. Kelas adalah "
            "pintu masuk semua fitur perwalian.",
            contoh="Tabel mahasiswa aktif, status lampu, dan rekap kelas.")
        return
    kelas_id = _pilihan_kelas(dosen, "dosen_catatan_kelas")
    daftar = kelas.daftar_mahasiswa_dosen(dosen, kelas_id)
    if not daftar:
        _kosong_anggota(
            "Belum ada anggota aktif di kelas ini",
            contoh="Daftar mahasiswa aktif beserta status lampu & IPK.")
        return

    opsi_mhs = {f"{m['nama']} — {m['nim']}": m for m in daftar}
    awal = 0
    nim_awal = st.session_state.pop(KUNCI_CATATAN_PILIH, None)
    if nim_awal:
        keys = list(opsi_mhs.keys())
        for i, k in enumerate(keys):
            if nim_awal in k:
                awal = i
                break
    label_mhs = st.selectbox("Mahasiswa", list(opsi_mhs.keys()),
                             index=awal, key="dosen_catatan_mahasiswa")
    mhs = opsi_mhs[label_mhs]

    tab_catatan, tab_tindak = st.tabs(["Catatan Pertemuan",
                                       "Tindak Lanjut"])

    with tab_catatan:
        st.subheader("Tambah catatan pertemuan")
        c1, c2 = st.columns(2)
        tanggal = c1.date_input("Tanggal", key="dosen_catatan_tanggal")
        jenis = c2.selectbox("Jenis", list(tindak.JENIS_CATATAN),
                             key="dosen_catatan_jenis")
        isi = st.text_area("Isi catatan", key="dosen_catatan_isi",
                           placeholder="Ringkasan pembahasan pertemuan…")
        if st.button("💾 Simpan catatan", key="dosen_simpan_catatan",
                     type="primary"):
            hasil = tindak.tambah_catatan(
                dosen, kelas_id, mhs["nim"],
                tindak.konversi_filter_tanggal(tanggal), jenis, isi)
            if hasil.get("ok"):
                st.session_state["flash"] = ("sukses", "Catatan disimpan.")
                st.rerun()
            else:
                st.error(hasil.get("pesan", "Gagal menyimpan catatan."))

        st.subheader("Catatan milikmu untuk mahasiswa ini")
        catatan = tindak.daftar_catatan_dosen(dosen, mhs["nim"])
        if not catatan:
            st.info("Belum ada catatan untuk mahasiswa ini.")
        for c in catatan:
            with st.container(border=True,
                              key=f"dosen_catatan_item_{c['id']}"):
                st.markdown(
                    f"**{c.get('tanggal_tampil')}** · {c.get('jenis')}")
                st.markdown(c.get("isi") or "-")
                if st.button("Hapus catatan",
                             key=f"dosen_hapus_catatan_{c['id']}",
                             type="secondary"):
                    if tindak.hapus_catatan(dosen, c["id"]):
                        st.session_state["flash"] = (
                            "peringatan", "Catatan dihapus.")
                        st.rerun()

    with tab_tindak:
        st.subheader("Tambah tindak lanjut")
        c1, c2 = st.columns([3, 1])
        isi_tl = c1.text_input(
            "Isi tindak lanjut", key="dosen_tl_isi",
            placeholder="Contoh: minta jadwal konsultasi target IPK")
        tenggat = c2.text_input(
            "Tenggat (opsional, YYYY-MM-DD)", key="dosen_tl_tenggat",
            placeholder="2027-01-15")
        if st.button("➕ Tambah tindak lanjut", key="dosen_tambah_tl",
                     type="primary"):
            hasil = tindak.tambah_tindak_lanjut(
                dosen, kelas_id, mhs["nim"], isi_tl, tenggat)
            if hasil.get("ok"):
                st.session_state["flash"] = (
                    "sukses", "Tindak lanjut ditambahkan.")
                st.rerun()
            else:
                st.error(hasil.get("pesan", "Gagal menambah tindak lanjut."))

        st.subheader("Tindak lanjut mahasiswa ini")
        daftar_tl = tindak.daftar_tindak_lanjut_dosen(dosen, mhs["nim"])
        if not daftar_tl:
            st.info("Belum ada tindak lanjut.")
        for t in daftar_tl:
            with st.container(border=True, key=f"dosen_tl_item_{t['id']}"):
                st.markdown(
                    f"**{t.get('isi') or '-'}**  \n"
                    f"Status: **{t.get('status')}** · tenggat "
                    f"{t.get('tenggat') or '-'}")
                c1, c2, c3 = st.columns([2, 2, 1])
                status_baru = c1.selectbox(
                    "Ubah status", list(tindak.STATUS_TINDAK),
                    index=list(tindak.STATUS_TINDAK).index(t["status"])
                    if t["status"] in tindak.STATUS_TINDAK else 0,
                    key=f"dosen_tl_status_{t['id']}")
                tenggat_baru = c2.text_input(
                    "Tenggat", value=t.get("tenggat") or "",
                    key=f"dosen_tl_tenggat_{t['id']}")
                if c3.button("Simpan", key=f"dosen_tl_simpan_{t['id']}"):
                    hasil = tindak.perbarui_tindak_lanjut(
                        dosen, t["id"], status=status_baru,
                        tenggat=tenggat_baru)
                    if hasil.get("ok"):
                        st.session_state["flash"] = (
                            "sukses", "Tindak lanjut diperbarui.")
                        st.rerun()
                    else:
                        st.error(hasil.get("pesan"))
                if st.button("Hapus", key=f"dosen_tl_hapus_{t['id']}",
                             type="secondary"):
                    if tindak.hapus_tindak_lanjut(dosen, t["id"]):
                        st.session_state["flash"] = (
                            "peringatan", "Tindak lanjut dihapus.")
                        st.rerun()

    st.divider()
    st.subheader("Semua tindak lanjut yang belum selesai di kelasmu")
    belum = [t for t in tindak.daftar_tindak_lanjut_dosen(dosen)
             if t.get("status") != "Selesai"]
    if not belum:
        st.success("Tidak ada tindak lanjut yang belum selesai.")
    else:
        st.dataframe(pd.DataFrame([{
            "Mahasiswa": t.get("nama_mahasiswa"),
            "NIM": t.get("nim"),
            "Isi": t.get("isi"),
            "Status": t.get("status"),
            "Tenggat": t.get("tenggat") or "-",
        } for t in belum]), hide_index=True, width="stretch")


def hal_pengumuman_dosen(dosen: str) -> None:
    st.title("📢 Pengumuman")
    st.caption("Tulis pesan satu arah untuk seluruh anggota aktif kelas. "
               "Mahasiswa melihatnya di Beranda dan bisa menutup kartunya. "
               "Tidak ada balasan atau obrolan.")
    catatan_resmi()
    _tombol_kembali()

    daftar_kelas = kelas.daftar_kelas(dosen)
    if not daftar_kelas:
        _kosong_kelas(
            "Belum ada kelas — pengumuman belum bisa dikirim",
            "Pengumuman adalah pesan satu arah ke seluruh anggota aktif kelas. "
            "Ia tampil di Beranda mahasiswa dan bisa mereka tutup.",
            contoh="Kartu pengumuman “Jadwal perwalian” di Beranda mahasiswa.")
        return

    opsi = {f"{k['nama']} · {k['tahun_ajaran'] or '-'}": k["id"]
            for k in daftar_kelas}
    label_kelas = st.selectbox("Kelas tujuan", list(opsi.keys()),
                               key="dosen_pengumuman_kelas")
    kelas_id = opsi[label_kelas]

    # Template pengumuman siap pakai
    template = st.selectbox(
        "Template (opsional)", ["(tulis sendiri)",
                                "Jangan lupa isi data kuliah",
                                "Jadwal perwalian"],
        key="dosen_pengumuman_template")
    teks_template_judul, teks_template_isi = "", ""
    if template == "Jangan lupa isi data kuliah":
        teks_template_judul = "Jangan lupa isi nilai di MyGPA"
        teks_template_isi = ("Halo! Mohon lengkapi nilai semester ini di "
                             "menu IP Semester agar dosen wali bisa memantau "
                             "perkembangan studi.")
    elif template == "Jadwal perwalian":
        teks_template_judul = "Jadwal perwalian"
        teks_template_isi = ("Jadwal pertemuan perwalian akan diumumkan. "
                             "Silakan cek jadwal dan hadir tepat waktu.")
    if template != "(tulis sendiri)":
        st.caption(f"Judul: {teks_template_judul} — Isi: {teks_template_isi}")

    with st.form("form_pengumuman_dosen", clear_on_submit=True):
        judul = st.text_input("Judul", placeholder="Contoh: Jadwal perwalian")
        isi = st.text_area("Isi pengumuman",
                           placeholder="Isi pesan untuk mahasiswa…")
        berlaku = st.text_input(
            "Tanggal berlaku (opsional, YYYY-MM-DD)",
            placeholder="Contoh: 2027-01-10")
        kirim = st.form_submit_button("📢 Kirim pengumuman", type="primary")
    if kirim:
        hasil = tindak.buat_pengumuman(dosen, kelas_id, judul, isi, berlaku)
        if hasil.get("ok"):
            st.session_state["flash"] = ("sukses", "Pengumuman dikirim.")
            st.rerun()
        else:
            st.error(hasil.get("pesan", "Gagal mengirim pengumuman."))

    st.divider()
    st.subheader("Pengumuman yang sudah kamu kirim")
    daftar_p = tindak.daftar_pengumuman_dosen(dosen)
    if not daftar_p:
        st.info("Belum ada pengumuman.")
    for p in daftar_p:
        with st.container(border=True, key=f"dosen_pengumuman_{p['id']}"):
            st.markdown(f"**{p.get('judul')}** · kelas **{p.get('kelas_nama')}**")
            st.markdown(p.get("isi") or "-")
            st.caption(
                f"Dikirim {p.get('dibuat_tampil')} · berlaku "
                f"{p.get('berlaku_tampil') if p.get('berlaku') else '-'} · "
                f"anggota aktif {len(db.daftar_anggota_kelas(p['kelas_id'], 'aktif'))}")
            if st.button("Hapus pengumuman",
                         key=f"dosen_hapus_pengumuman_{p['id']}",
                         type="secondary"):
                if tindak.hapus_pengumuman(dosen, p["id"]):
                    st.session_state["flash"] = (
                        "peringatan", "Pengumuman dihapus.")
                    st.rerun()


def hal_jejak_akses_dosen(dosen: str) -> None:
    st.title("🕵️ Jejak Akses")
    st.caption("Catatan halaman data mahasiswa yang kamu buka. Tabel ini "
               "sama dengan yang dilihat mahasiswa di 'Siapa yang membuka "
               "datamu'.")
    catatan_resmi()
    _tombol_kembali()

    c1, c2 = st.columns(2)
    mulai = c1.date_input("Dari tanggal", key="dosen_jejak_mulai")
    selesai = c2.date_input("Sampai tanggal", key="dosen_jejak_selesai")
    mulai_teks = tindak.konversi_filter_tanggal(mulai)
    selesai_teks = tindak.konversi_filter_tanggal(selesai)
    if mulai_teks and selesai_teks and mulai_teks > selesai_teks:
        st.warning("Tanggal 'Dari' lebih besar dari 'Sampai'.")
    daftar = tindak.jejak_akses_dosen(dosen, mulai_teks, selesai_teks)
    if not daftar:
        ui_komponen.kartu_kosong(
            "Belum ada jejak akses pada rentang tanggal ini",
            "Setiap kali Anda membuka Detail Mahasiswa, Ruang Simulasi, "
            "Lembar Bimbingan, Peta Panas, Meja Perwalian, atau Ekspor, "
            "kejadiannya dicatat di sini dan bisa dilihat mahasiswa.",
            contoh="Tabel waktu, mahasiswa, NIM, dan halaman yang dibuka.",
            tombol=[("👥 Buka Daftar Mahasiswa", "dosen_kosong_jejak",
                     lambda: _pindah("daftar_mahasiswa"))])
        return
    st.caption(f"{len(daftar)} catatan akses.")
    df_jejak = pd.DataFrame([{
        "Waktu": j.get("waktu_tampil"),
        "Mahasiswa": j.get("nama_mahasiswa"),
        "NIM": j.get("mahasiswa"),
        "Halaman": j.get("halaman"),
    } for j in daftar])
    st.dataframe(df_jejak, hide_index=True, width="stretch")
    st.download_button("⬇️ Unduh jejak akses (CSV)",
                       data=df_jejak.to_csv(index=False).encode("utf-8"),
                       file_name="jejak_akses.csv", mime="text/csv",
                       key="dosen_unduh_jejak_csv")
    st.caption("Halaman yang tercatat: Detail Mahasiswa, Ruang Simulasi "
               "Bantuan, Lembar Bimbingan, Peta Panas, Meja Perwalian, "
               "Ekspor. Catatan ini juga bisa dilihat mahasiswa di menu "
               "Kelas Bimbingan.")


def hal_ekspor_dosen(dosen: str) -> None:
    st.title("📦 Ekspor")
    st.caption("Rekap kelas dalam Excel (.xlsx) dan PDF satu dokumen. Rekap "
               "tidak memuat peringkat.")
    catatan_resmi()
    _tombol_kembali()

    if not kelas.daftar_kelas(dosen):
        _kosong_kelas(
            "Belum ada kelas — fitur ini menunggu kelas pertamamu",
            "Halaman ini membaca data kelas bimbingan milikmu. Kelas adalah "
            "pintu masuk semua fitur perwalian.",
            contoh="Tabel mahasiswa aktif, status lampu, dan rekap kelas.")
        return
    kelas_id = _pilihan_kelas(dosen, "dosen_ekspor_kelas")

    st.markdown(
        f'<div class="dosen-catatan-resmi" style="background:#fdecec;'
        f'border-color:#f3b8b8;border-left-color:#c62828;color:#8a1c1c;">'
        f'⚠️ <b>{tindak.PERINGATAN_EKSPOR}</b></div>',
        unsafe_allow_html=True)

    st.markdown("**Isi berkas Excel:** sheet **Daftar** (nama, NIM, IPK, IP "
                "terakhir, SKS lulus, status lampu), **Per Semester** (IP tiap "
                "semester), dan **Tindak Lanjut**. Tanpa peringkat.")
    st.caption("Ekspor mencatat jejak akses untuk setiap mahasiswa yang "
               "datanya ikut diekspor.")

    if st.button("📊 Siapkan rekap Excel (.xlsx)", key="dosen_ekspor_excel",
                 type="primary"):
        isi_xlsx = tindak.buat_excel_rekap_kelas(dosen, kelas_id)
        if isi_xlsx is None:
            st.error("Gagal membuat rekap Excel.")
        else:
            st.session_state["_ekspor_xlsx"] = isi_xlsx
            st.session_state["_ekspor_kelas"] = kelas_id
    if st.session_state.get("_ekspor_kelas") == kelas_id and \
            st.session_state.get("_ekspor_xlsx"):
        st.download_button(
            "⬇️ Unduh rekap Excel (.xlsx)",
            data=st.session_state["_ekspor_xlsx"],
            file_name=f"rekap_kelas_{kelas_id}.xlsx",
            mime=("application/vnd.openxmlformats-officedocument."
                  "spreadsheetml.sheet"),
            key="dosen_unduh_excel", width="stretch")

    if st.button("📄 Siapkan rekap PDF", key="dosen_ekspor_pdf",
                 type="secondary"):
        isi_pdf = tindak.buat_pdf_rekap_kelas(dosen, kelas_id)
        if isi_pdf is None:
            st.error("Gagal membuat rekap PDF.")
        else:
            st.session_state["_ekspor_pdf"] = isi_pdf
            st.session_state["_ekspor_kelas_pdf"] = kelas_id
    if st.session_state.get("_ekspor_kelas_pdf") == kelas_id and \
            st.session_state.get("_ekspor_pdf"):
        st.download_button(
            "⬇️ Unduh rekap PDF",
            data=st.session_state["_ekspor_pdf"],
            file_name=f"rekap_kelas_{kelas_id}.pdf",
            mime="application/pdf",
            key="dosen_unduh_pdf", width="stretch")


def panel_pengumuman_mahasiswa(nim: str) -> None:
    """Kartu pengumuman di Beranda mahasiswa (bisa ditutup per mahasiswa)."""
    if not nim:
        return
    try:
        daftar = tindak.pengumuman_untuk_mahasiswa(nim)
    except Exception:
        daftar = []
    for p in daftar:
        with st.container(border=True,
                          key=f"mhs_pengumuman_{p['id']}"):
            st.markdown(f"### 📢 {p.get('judul')}")
            st.markdown(p.get("isi") or "-")
            st.caption(
                f"Dari {p.get('nama_dosen', '-')} · kelas "
                f"{p.get('kelas_nama', '-')} · berlaku "
                f"{p.get('berlaku_tampil') if p.get('berlaku') else '-'}")
            if st.button("Tutup pengumuman",
                         key=f"mhs_tutup_pengumuman_{p['id']}",
                         type="secondary"):
                if tindak.tutup_pengumuman(p["id"], nim):
                    st.rerun()


# CSS tambahan Tahap 3: kerapian di layar HP + pencegahan tombol terpotong.
CSS_HP_TAHAP3 = """<style>
@media (max-width: 768px) {
    .block-container, [data-testid="stMainBlockContainer"] {
        padding-left: 0.8rem !important;
        padding-right: 0.8rem !important;
        padding-top: 1.0rem !important;
    }
    .st-key-banner_mygpa {
        width: calc(100% + 1.6rem) !important;
        margin-left: -0.8rem !important;
        margin-right: -0.8rem !important;
        max-height: 120px !important;
    }
    /* Menu dosen di HP: tombol menu bisa digulir horizontal rapi. */
    .st-key-dosen_shell [data-testid="stSidebar"] .stButton > button {
        width: 100% !important;
        font-size: 0.9rem !important;
        padding: 0.45rem 0.6rem !important;
    }
    .st-key-dosen_shell [data-testid="stHorizontalBlock"] {
        flex-wrap: wrap !important;
        gap: 0.5rem !important;
    }
    .st-key-dosen_shell [data-testid="stColumn"] {
        min-width: 140px !important;
        flex: 1 1 140px !important;
    }
    .dosen-kartu-angka { font-size: 1.45rem !important; }
    .dosen-kartu-status { padding: 0.65rem 0.75rem !important; }
    .st-key-dosen_shell .stButton > button {
        white-space: normal !important;
        min-height: 44px !important;
    }
    .st-key-dosen_shell [data-testid="stDataFrame"] {
        max-width: 100% !important;
        overflow-x: auto !important;
    }
    .st-key-dosen_shell h1 { font-size: 1.5rem !important; }
}
/* Layar sempit: peta panas & tabel lebar bisa digulir horizontal. */
.st-key-dosen_peta_panas_gulir { overflow-x: auto !important; }
</style>"""


def pasang_css_hp() -> None:
    st.markdown(CSS_HP_TAHAP3, unsafe_allow_html=True)
