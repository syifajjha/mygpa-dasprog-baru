"""
My GPA — Kalkulator Nilai, IP, IPK & Target Akademik
====================================================
Aplikasi web Streamlit untuk mahasiswa Universitas Muhammadiyah Surakarta.

Tanpa login/sign in: pengguna langsung memakai kalkulator. Data tiap
pengunjung disimpan di database SQLite (tabel kalkulator_state) dengan ID
tamu acak yang tercantum di URL (?tamu=...). Data orang lain tidak bisa
diakses dari sesi tamu ini.

Halaman: Beranda, Dashboard, IP Semester, IPK Kumulatif, Nilai Akhir,
Simulator, Target Akademik, Perencana, Analisis, Pengaturan.

Cara menjalankan:
    pip install -r requirements.txt
    streamlit run app.py
"""

import json
import os
import re
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path

import streamlit as st

import hitung as mod_hitung
import kalkulator_ui as ui

# ---------------------------------------------------------------------------
# 1. KONFIGURASI HALAMAN
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="My GPA — Kalkulator IPK & Target Akademik",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# 1a. TAMPILAN TEMA PKM
# ---------------------------------------------------------------------------
TEMA_BARU_CSS = """<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

html, body, [class*="css"], .stApp, button, input, textarea, select {
    font-family: 'Plus Jakarta Sans', 'Segoe UI', system-ui, -apple-system, sans-serif;
}

.stApp {
    background:
        radial-gradient(1100px 550px at 8% -8%, rgba(99, 102, 241, 0.16), transparent 60%),
        radial-gradient(900px 500px at 100% 0%, rgba(168, 85, 247, 0.14), transparent 55%),
        linear-gradient(180deg, #f8faff 0%, #eef2ff 100%);
    color: #1e1b4b;
}

.stApp::before {
    content: "";
    position: fixed;
    top: 0; left: 0; right: 0;
    height: 5px;
    background: linear-gradient(90deg, #4f46e5, #a855f7 50%, #ec4899);
    z-index: 999999;
}

header[data-testid="stHeader"] {
    background: transparent;
}

.block-container, [data-testid="stMainBlockContainer"] {
    max-width: 1180px;
    padding-top: 1.4rem;
    padding-bottom: 3rem;
}

/* ---------- Judul & teks ---------- */
h1 {
    color: #312e81;
    font-weight: 800;
    letter-spacing: -0.025em;
}

h2, h3 {
    color: #3730a3;
    font-weight: 700;
    letter-spacing: -0.015em;
}

p, li, label, .stMarkdown {
    color: #312e81;
}

.stCaption, [data-testid="stCaptionContainer"] {
    color: #6366f1;
}

hr {
    border-color: #dbe4ff;
}

/* ---------- Banner ---------- */
[data-testid="stImage"] img {
    border-radius: 22px;
    border: 1px solid rgba(99, 102, 241, 0.22);
    box-shadow: 0 22px 45px -26px rgba(49, 46, 129, 0.55);
}

/* ---------- Tab berbentuk pil ---------- */
.stTabs [data-baseweb="tab-list"] {
    gap: 0.45rem;
    flex-wrap: wrap;
    padding-bottom: 0.35rem;
    border-bottom: 0;
}

.stTabs [data-baseweb="tab"] {
    height: auto;
    min-height: 0;
    padding: 0.55rem 0.95rem;
    border-radius: 999px;
    background: #eef2ff;
    color: #3730a3;
    border: 1px solid #dbe4ff;
    transition: all 0.18s ease;
}

.stTabs [data-baseweb="tab"] p {
    font-weight: 600;
    font-size: 0.9rem;
    color: inherit;
}

.stTabs [data-baseweb="tab"]:hover {
    background: #e0e7ff;
    border-color: #a5b4fc;
}

.stTabs [data-baseweb="tab"][aria-selected="true"] {
    background: linear-gradient(135deg, #4f46e5, #9333ea);
    color: #ffffff;
    border-color: transparent;
    box-shadow: 0 10px 20px -12px rgba(79, 70, 229, 0.85);
}

.stTabs [data-baseweb="tab"][aria-selected="true"] p {
    color: #ffffff;
}

.stTabs [data-baseweb="tab-highlight"],
.stTabs [data-baseweb="tab-border"] {
    display: none;
}

/* ---------- Form & input ---------- */
[data-testid="stForm"] {
    background: rgba(255, 255, 255, 0.88);
    backdrop-filter: blur(10px);
    border: 1px solid #dbe4ff;
    border-radius: 20px;
    padding: 1.15rem 1.15rem 0.55rem;
    box-shadow: 0 18px 38px -26px rgba(49, 46, 129, 0.5);
}

[data-baseweb="input"] > div,
[data-baseweb="textarea"] > div,
[data-baseweb="select"] > div {
    border-radius: 12px !important;
    border-color: #c7d2fe !important;
    background: #ffffff !important;
}

[data-baseweb="input"]:focus-within,
[data-baseweb="textarea"]:focus-within,
[data-baseweb="select"]:focus-within {
    box-shadow: 0 0 0 3px rgba(99, 102, 241, 0.18);
    border-radius: 12px;
}

/* ---------- Tombol ---------- */
.stButton > button,
.stDownloadButton > button,
[data-testid="stFormSubmitButton"] > button {
    border-radius: 12px;
    font-weight: 700;
    border-color: #c7d2fe;
    transition: transform 0.15s ease, box-shadow 0.15s ease, filter 0.15s ease;
}

.stButton > button:hover,
.stDownloadButton > button:hover,
[data-testid="stFormSubmitButton"] > button:hover {
    transform: translateY(-1px);
    border-color: #818cf8;
}

[data-testid="stFormSubmitButton"] > button[kind="primaryFormSubmit"],
[data-testid="stFormSubmitButton"] > button[kind="primary"],
.stButton > button[kind="primary"],
.stDownloadButton > button[kind="primary"] {
    background: linear-gradient(135deg, #4f46e5, #9333ea);
    border: 0;
    color: #ffffff;
    box-shadow: 0 12px 24px -12px rgba(79, 70, 229, 0.8);
}

[data-testid="stFormSubmitButton"] > button[kind="primaryFormSubmit"]:hover,
[data-testid="stFormSubmitButton"] > button[kind="primary"]:hover,
.stButton > button[kind="primary"]:hover,
.stDownloadButton > button[kind="primary"]:hover {
    filter: brightness(1.06);
    box-shadow: 0 16px 30px -12px rgba(79, 70, 229, 0.9);
}

/* ---------- Kartu metrik ---------- */
[data-testid="stMetric"] {
    background: linear-gradient(145deg, #ffffff 0%, #eef2ff 100%);
    border: 1px solid #dbe4ff;
    border-radius: 18px;
    padding: 1rem 1.1rem;
    box-shadow: 0 14px 28px -20px rgba(49, 46, 129, 0.55);
}

[data-testid="stMetricLabel"] {
    color: #6366f1;
    font-weight: 600;
}

[data-testid="stMetricValue"] {
    color: #312e81;
    font-weight: 800;
}

/* ---------- Progress bar ---------- */
.stProgress > div > div > div > div {
    background: linear-gradient(90deg, #4f46e5, #a855f7);
    border-radius: 999px;
}

.stProgress > div > div > div {
    background: #e0e7ff;
    border-radius: 999px;
}

/* ---------- Expander, tabel, alert ---------- */
[data-testid="stExpander"] {
    border: 1px solid #dbe4ff;
    border-radius: 16px;
    background: rgba(255, 255, 255, 0.82);
    overflow: hidden;
}

[data-testid="stDataFrame"] {
    border: 1px solid #dbe4ff;
    border-radius: 16px;
    overflow: hidden;
    box-shadow: 0 12px 26px -22px rgba(49, 46, 129, 0.55);
}

[data-testid="stAlert"] {
    border-radius: 14px;
}

/* ---------- Sidebar ---------- */
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #1e1b4b 0%, #312e81 55%, #4c1d95 100%);
}

[data-testid="stSidebar"] .stMarkdown h3,
[data-testid="stSidebar"] .stMarkdown p,
[data-testid="stSidebar"] .stMarkdown {
    color: #eef2ff;
}

[data-testid="stSidebar"] .stCaption,
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] {
    color: #c7d2fe;
}

[data-testid="stSidebar"] hr {
    border-color: rgba(255, 255, 255, 0.16);
}

[data-testid="stSidebar"] .stButton > button {
    background: rgba(255, 255, 255, 0.1);
    color: #ffffff;
    border: 1px solid rgba(255, 255, 255, 0.24);
}

[data-testid="stSidebar"] .stButton > button:hover {
    background: rgba(255, 255, 255, 0.18);
    border-color: rgba(255, 255, 255, 0.45);
}

/* ---------- Responsif ---------- */
@media (max-width: 640px) {
    .block-container, [data-testid="stMainBlockContainer"] {
        padding-left: 0.9rem;
        padding-right: 0.9rem;
    }
    .stTabs [data-baseweb="tab"] {
        padding: 0.45rem 0.7rem;
    }
    .stTabs [data-baseweb="tab"] p {
        font-size: 0.8rem;
    }
}
</style>"""

def terapkan_tema() -> None:
    """Menyisipkan CSS tema ke halaman."""
    st.markdown(TEMA_BARU_CSS, unsafe_allow_html=True)


terapkan_tema()

# ---------------------------------------------------------------------------
# 1a-2. WARNA TEKS SIDEBAR (latar gelap → teks terang)
# ---------------------------------------------------------------------------
# Judul & label menu memakai putih (#FFFFFF); teks deskripsi dan label
# "Navigasi" memakai abu-abu terang (#D0D0E0). Hanya menarget area sidebar,
# area utama halaman tidak diubah.
CSS_SIDEBAR_TERANG = """<style>
[data-testid="stSidebar"] h1,
[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3,
[data-testid="stSidebar"] h4,
[data-testid="stSidebar"] .stMarkdown h3,
[data-testid="stSidebar"] .stMarkdown p,
[data-testid="stSidebar"] .stMarkdown strong {
    color: #FFFFFF !important;
}

/* Label "Navigasi" (label widget radio di sidebar) */
[data-testid="stSidebar"] label,
[data-testid="stSidebar"] [data-testid="stWidgetLabel"],
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p {
    color: #D0D0E0 !important;
}

/* Teks deskripsi di bawah judul */
[data-testid="stSidebar"] .stCaption,
[data-testid="stSidebar"] [data-testid="stCaptionContainer"],
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {
    color: #D0D0E0 !important;
}

/* Pilihan menu (radio): tidak dipilih maupun sedang dipilih */
[data-testid="stSidebar"] [data-testid="stRadio"] p,
[data-testid="stSidebar"] [data-testid="stRadio"] span,
[data-testid="stSidebar"] [data-testid="stRadioOption"] p,
[data-testid="stSidebar"] [data-testid="stRadioOption"] span {
    color: #FFFFFF !important;
}
[data-testid="stSidebar"] [data-testid="stRadioOption"]:hover p,
[data-testid="stSidebar"] [data-testid="stRadioOption"]:hover span {
    color: #FFFFFF !important;
}
[data-testid="stSidebar"] [data-testid="stRadioOption"][aria-checked="true"] p,
[data-testid="stSidebar"] [data-testid="stRadioOption"][aria-checked="true"] span {
    color: #FFFFFF !important;
    font-weight: 700;
}
</style>"""

st.markdown(CSS_SIDEBAR_TERANG, unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# 1b. HEADER BANNER
# ---------------------------------------------------------------------------
HEADER_IMAGE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "banner.jpeg")
if not os.path.exists(HEADER_IMAGE):
    _alt = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "IMAGE_DASPROG.jpeg")
    if os.path.exists(_alt):
        HEADER_IMAGE = _alt


def tampilkan_header() -> None:
    """Tampilkan gambar banner di bagian paling atas tampilan."""
    if os.path.exists(HEADER_IMAGE):
        st.image(HEADER_IMAGE, use_container_width=True)


def set_flash(pesan: str, tipe: str = "success") -> None:
    """Menyimpan pesan singkat agar tetap tampil setelah halaman di-reload."""
    st.session_state["flash"] = (tipe, pesan)


def tampilkan_flash() -> None:
    """Menampilkan lalu menghapus pesan yang disimpan set_flash()."""
    flash = st.session_state.pop("flash", None)
    if flash:
        tipe, pesan = flash
        getattr(st, tipe if tipe in {"success", "warning", "error", "info"}
                else "info")(pesan)


def _hari_ini() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# ---------------------------------------------------------------------------
# 2. DATABASE (SQLite)
# ---------------------------------------------------------------------------
# Database SQLite disimpan di folder aplikasi. Tabel lama (mahasiswa, nilai,
# dosen) dibiarkan apa adanya agar data lama tidak rusak; kalkulator ini
# memakai tabel kalkulator_state dengan kunci ID tamu.
DB_PATH = Path(__file__).parent / "data_ipk_baru.db"


def koneksi() -> sqlite3.Connection:
    """Membuka koneksi database."""
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


@st.cache_resource
def siapkan_database() -> bool:
    """Membuat tabel database bila belum ada."""
    with koneksi() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS mahasiswa (
                nim           TEXT PRIMARY KEY,
                nama          TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                pertanyaan    TEXT,
                jawaban_hash  TEXT
            );
            CREATE TABLE IF NOT EXISTS nilai (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                nim         TEXT NOT NULL,
                semester    INTEGER NOT NULL,
                mata_kuliah TEXT NOT NULL,
                sks         INTEGER NOT NULL,
                nilai       TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS dosen (
                username      TEXT PRIMARY KEY,
                nama          TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                pertanyaan    TEXT,
                jawaban_hash  TEXT
            );
            CREATE TABLE IF NOT EXISTS kalkulator_state (
                nim        TEXT PRIMARY KEY,
                data_json  TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )
    return True


# ---------------------------------------------------------------------------
# 3. ID TAMU DAN STATE KALKULATOR
# ---------------------------------------------------------------------------
# Tanpa login: setiap pengunjung mendapat ID tamu acak yang disimpan di URL
# (?tamu=...) sehingga data bisa dimuat ulang di browser yang sama.
_ID_TAMU_BAKU = re.compile(r"^[a-f0-9]{12,32}$")


def ambil_id_tamu() -> str:
    """Mengambil/membuat ID tamu dari query parameter URL."""
    lama = st.query_params.get("tamu")
    if lama and _ID_TAMU_BAKU.match(str(lama)):
        return str(lama)
    baru = uuid.uuid4().hex[:16]
    st.query_params["tamu"] = baru
    return baru


siapkan_database()


def muat_state(kunci: str) -> dict:
    """Membaca state kalkulator dari SQLite (default bila belum ada)."""
    with koneksi() as conn:
        row = conn.execute(
            "SELECT data_json FROM kalkulator_state WHERE nim = ?", (kunci,)
        ).fetchone()
    if not row:
        return mod_hitung.state_awal()
    try:
        return mod_hitung.gabung_default(json.loads(row["data_json"]))
    except (ValueError, TypeError):
        return mod_hitung.state_awal()


def simpan_state_db(kunci: str, state: dict) -> None:
    """Menyimpan state kalkulator ke SQLite."""
    data = json.dumps(state, ensure_ascii=False)
    with koneksi() as conn:
        conn.execute(
            "INSERT INTO kalkulator_state (nim, data_json, updated_at) "
            "VALUES (?, ?, ?) "
            "ON CONFLICT(nim) DO UPDATE SET data_json = excluded.data_json, "
            "updated_at = excluded.updated_at",
            (kunci, data, _hari_ini()),
        )


def state_tamu(id_tamu: str):
    """Ambil state kalkulator tamu dari sesi; simpan() menulis ke SQLite."""
    kunci = f"tamu_{id_tamu}"
    if st.session_state.get("kalk_nim") != kunci:
        ui.bersihkan_widget()
        st.session_state.kalk_state = muat_state(kunci)
        st.session_state.kalk_nim = kunci

    def simpan(state: dict | None = None) -> None:
        if state is not None:
            st.session_state.kalk_state = state
        simpan_state_db(kunci, st.session_state.kalk_state)

    return st.session_state.kalk_state, simpan


# ---------------------------------------------------------------------------
# 4. ROUTER UTAMA (TANPA LOGIN)
# ---------------------------------------------------------------------------
tampilkan_header()

id_tamu = ambil_id_tamu()
state, simpan = state_tamu(id_tamu)

st.title("🎓 My GPA")
st.caption("Kalkulator nilai, IP, IPK, dan target akademik — Universitas "
           "Muhammadiyah Surakarta. Tanpa login, langsung pakai.")
tampilkan_flash()

menu = [
    "Beranda", "Dashboard", "IP Semester", "IPK Kumulatif", "Nilai Akhir",
    "Simulator", "Target Akademik", "Perencana", "Analisis", "Pengaturan",
]
if st.session_state.get("kalk_halaman") not in menu:
    st.session_state.kalk_halaman = "Beranda"
# Pindah halaman dari tombol aksi cepat: dilakukan SEBELUM widget radio
# dibuat (aman terhadap aturan session_state Streamlit).
if st.session_state.get("_kalk_pindah") in menu:
    st.session_state.kalk_halaman = st.session_state.pop("_kalk_pindah")

with st.sidebar:
    st.markdown("### 🎓 My GPA")
    st.caption("Tanpa login · data tersimpan di perangkat ini")
    st.divider()
    pilihan = st.sidebar.radio(
        "Navigasi", menu, key="kalk_halaman",
        format_func=lambda x: {
            "Beranda": "🏠 Beranda",
            "Dashboard": "📈 Dashboard",
            "IP Semester": "📝 IP Semester",
            "IPK Kumulatif": "🎓 IPK Kumulatif",
            "Nilai Akhir": "🧮 Nilai Akhir & Nilai Minimum",
            "Simulator": "🧪 Simulator",
            "Target Akademik": "🎯 Target Akademik",
            "Perencana": "🗓️ Perencana",
            "Analisis": "🔍 Analisis",
            "Pengaturan": "⚙️ Pengaturan",
        }.get(x, x),
    )


def pilih_halaman(nama: str) -> None:
    """Navigasi dari tombol aksi cepat di Beranda."""
    st.session_state["_kalk_pindah"] = nama
    st.rerun()


# Popup onboarding Langkah 1 (Fakultas & Prodi) — tampil sekali sampai
# pengguna menyimpan atau melewatinya.
if not state.get("profil", {}).get("onboarding_selesai"):
    ui.popup_onboarding()
    hasil_onb = st.session_state.pop("_profil_onboarding", None)
    if st.session_state.pop("_profil_selesai", False) and hasil_onb is not None:
        state.setdefault("profil", {})
        state["profil"]["fakultas"] = hasil_onb.get("fakultas", "")
        state["profil"]["prodi"] = hasil_onb.get("prodi", "")
        state["profil"]["onboarding_selesai"] = True
        simpan(state)
        st.rerun()

if pilihan == "Beranda":
    ui.halaman_beranda(state, simpan, pilih_halaman)
elif pilihan == "Dashboard":
    ui.halaman_dashboard(state)
elif pilihan == "IP Semester":
    ui.halaman_ip(state, simpan)
elif pilihan == "IPK Kumulatif":
    ui.halaman_ipk(state)
elif pilihan == "Nilai Akhir":
    ui.halaman_nilai_akhir(state, simpan)
elif pilihan == "Simulator":
    ui.halaman_simulator(state, simpan)
elif pilihan == "Target Akademik":
    ui.halaman_target(state, simpan)
elif pilihan == "Perencana":
    ui.halaman_perencana(state, simpan)
elif pilihan == "Analisis":
    ui.halaman_analisis(state)
else:
    ui.halaman_pengaturan(state, simpan, id_tamu)
