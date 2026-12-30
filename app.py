"""
app.py — Antarmuka Streamlit aplikasi MyGPA.

Isi file ini:
- Konfigurasi halaman & tema sederhana
- Navigasi sidebar berkelompok (Utama, Hitung, Rencana, Lainnya) memakai
  st.navigation + kotak pencarian menu
- Semua data dibaca/ditulis lewat db.py (SQLite), bukan hanya session_state
- Semua perhitungan memakai fungsi murni di calc.py

Jalankan: streamlit run app.py
"""

from __future__ import annotations

import json
import os

import altair as alt
import pandas as pd
import streamlit as st

import auth
import auth_page
import calc
import db
import dosen_page
import excel_export
import jalur
import pdf_export
import perwalian
import tindak
import ui_komponen

# Pastikan modul calc terbaru dipakai (di Streamlit Cloud, modul yang sudah
# ter-cache kadang belum memuat fungsi baru setelah redeploy).
if not hasattr(calc, "daftar_fakultas"):
    import importlib
    calc = importlib.reload(calc)

# ---------------------------------------------------------------------------
# KONFIGURASI HALAMAN & DATABASE
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="MyGPA — Kalkulator IP & IPK",
    page_icon="🎓",
    layout="wide",
)

# Tabel akun & sesi (terpisah dari data akademik; selalu di database utama).
auth.siapkan_tabel()


def _siapkan_semua_tabel() -> None:
    """Membuat tabel database aktif + baris default bila belum ada."""
    db.siapkan_database()
    db.siapkan_tabel_studi()
    db.siapkan_tabel_rencana()
    db.siapkan_tabel_batas_sks()
    db.siapkan_kolom_target()
    db.siapkan_kolom_syarat_lulus()
    db.siapkan_tabel_checklist()
    db.siapkan_tabel_tugas_akhir()
    # Tabel kelas bimbingan hanya di database utama (lintas akun).
    db.siapkan_tabel_kelas(db.path_utama())
    db.siapkan_kolom_kelas_baru(db.path_utama())

# ---------------------------------------------------------------------------
# BANNER HEADER
# ---------------------------------------------------------------------------
# Gambar banner tampil paling atas di semua halaman. Path dibentuk dari
# lokasi app.py supaya tetap benar saat dijalankan dari folder lain.
HEADER_IMAGE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "assets", "banner_mygpa_1600x900.jpg")
BACKGROUND_LOGIN = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "assets", "background_2.jpg")


def tampilkan_header() -> None:
    """Menampilkan gambar banner di bagian paling atas halaman.

    Banner dibungkus container ber-key ``banner_mygpa`` supaya ukurannya
    bisa diatur lewat CSS (pita lebar/memanjang, seluruh gambar asli utuh
    tanpa terpotong dan tanpa celah di kiri-kanan).
    """
    if os.path.exists(HEADER_IMAGE):
        with st.container(key="banner_mygpa"):
            st.image(HEADER_IMAGE, width="stretch")

# ---------------------------------------------------------------------------
# TEMA WARNA CERAH & PENGATURAN JARAK (CSS)
# ---------------------------------------------------------------------------
# Warna utama: biru langit cerah, aksen kuning matahari & hijau mint, latar
# putih kebiruan. Aturan jarak (padding/margin/gap) dirapikan agar halaman
# terasa lega tapi tetap padat.
TEMA_CERAH_CSS = """<style>
:root {
    --cerah-biru: #1e88e5;
    --cerah-biru-muda: #e3f2fd;
    --cerah-kuning: #ffca28;
    --cerah-mint: #26c6da;
    --cerah-hijau: #43a047;
    --cerah-merah: #e53935;
    --cerah-teks: #102a43;
    --cerah-abu: #486581;
}

/* Latar halaman cerah dengan gradasi lembut */
.stApp {
    background:
        radial-gradient(900px 420px at 100% -10%, rgba(255, 202, 40, 0.18), transparent 60%),
        radial-gradient(800px 420px at 0% 0%, rgba(38, 198, 218, 0.16), transparent 60%),
        linear-gradient(180deg, #f7fbff 0%, #eaf6ff 55%, #f1fbf6 100%);
    color: var(--cerah-teks);
}

/* Garis warna cerah di tepi atas */
.stApp::before {
    content: "";
    position: fixed;
    top: 0; left: 0; right: 0;
    height: 4px;
    background: linear-gradient(90deg, var(--cerah-biru), var(--cerah-mint) 50%, var(--cerah-kuning));
    z-index: 999999;
}

/* Jarak konten utama: tidak menempel ke tepi, tetap nyaman dibaca */
.block-container, [data-testid="stMainBlockContainer"] {
    max-width: 1180px;
    padding-top: 1.8rem;
    padding-bottom: 3.2rem;
    padding-left: 2.2rem;
    padding-right: 2.2rem;
}

/* Judul & teks */
h1 {
    color: #0b4f8a;
    letter-spacing: -0.02em;
}
h2, h3 {
    color: #0d5c9e;
}
p, li, label, .stMarkdown {
    color: var(--cerah-teks);
}
.stCaption, [data-testid="stCaptionContainer"] {
    color: var(--cerah-abu);
}
hr {
    border-color: #d6e9ff;
    margin: 1.1rem 0;
}

/* ---------- Sidebar cerah ---------- */
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #ffffff 0%, #eaf6ff 100%);
    border-right: 1px solid #d6e9ff;
}
[data-testid="stSidebarUserContent"] {
    padding: 1.1rem 0.9rem 1.4rem;
}
/* Logo UMS di sidebar dinaikkan: rapat ke atas, jarak ke "Cari menu" tipis */
[data-testid="stSidebarHeader"] {
    height: auto !important;
    min-height: 0 !important;
    padding: 0 !important;
    margin-bottom: 0 !important;
}
[data-testid="stSidebarHeader"] [data-testid="stLogoSpacer"] {
    height: 0 !important;
    min-height: 0 !important;
}
[data-testid="stSidebarUserContent"] {
    padding-top: 0.25rem !important;
}
/* Jarak logo UMS ke kotak "Cari menu" dirapatkan */
[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] img {
    display: block;
    margin-bottom: 0 !important;
}
[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] > div:first-child {
    margin-bottom: 0.15rem !important;
}
/* Kotak pencarian menu */
[data-testid="stSidebar"] [data-baseweb="input"] > div {
    border-radius: 12px;
    border-color: #bfe0ff;
    background: #ffffff;
}
/* Label grup menu (Utama / Hitung / Rencana / Lainnya) */
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] strong {
    display: block;
    font-size: 0.76rem;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: var(--cerah-biru);
    margin-top: 0.85rem;
    margin-bottom: 0.15rem;
}
/* Tombol menu di sidebar */
[data-testid="stSidebar"] .stButton > button {
    background: #ffffff;
    border: 1px solid #cde4ff;
    color: var(--cerah-teks);
    border-radius: 12px;
    padding: 0.5rem 0.8rem;
    margin-bottom: 0.35rem;
    font-weight: 600;
    box-shadow: 0 1px 0 rgba(30, 136, 229, 0.06);
    transition: all 0.16s ease;
}
[data-testid="stSidebar"] .stButton > button:hover {
    background: var(--cerah-biru-muda);
    border-color: var(--cerah-biru);
    color: #0b4f8a;
    transform: translateY(-1px);
    box-shadow: 0 6px 14px -8px rgba(30, 136, 229, 0.55);
}

/* ---------- Tombol utama ---------- */
.stButton > button, .stDownloadButton > button,
[data-testid="stFormSubmitButton"] > button {
    border-radius: 12px;
    font-weight: 700;
    border-color: #bfe0ff;
    transition: transform 0.15s ease, box-shadow 0.15s ease, filter 0.15s ease;
}
.stButton > button:hover, .stDownloadButton > button:hover,
[data-testid="stFormSubmitButton"] > button:hover {
    transform: translateY(-1px);
    border-color: var(--cerah-biru);
}
.stButton > button[kind="primary"],
.stDownloadButton > button[kind="primary"],
[data-testid="stFormSubmitButton"] > button[kind="primary"],
[data-testid="stFormSubmitButton"] > button[kind="primaryFormSubmit"] {
    background: linear-gradient(135deg, var(--cerah-biru), var(--cerah-mint));
    border: 0;
    color: #ffffff;
    box-shadow: 0 10px 20px -12px rgba(30, 136, 229, 0.8);
}
.stButton > button[kind="primary"]:hover,
.stDownloadButton > button[kind="primary"]:hover,
[data-testid="stFormSubmitButton"] > button[kind="primary"]:hover,
[data-testid="stFormSubmitButton"] > button[kind="primaryFormSubmit"]:hover {
    filter: brightness(1.06);
}

/* ---------- Kartu & metrik ---------- */
[data-testid="stMetric"] {
    background: linear-gradient(150deg, #ffffff 0%, #f0f9ff 100%);
    border: 1px solid #cfe8ff;
    border-radius: 16px;
    padding: 0.9rem 1rem;
    box-shadow: 0 12px 24px -20px rgba(16, 42, 67, 0.45);
}
[data-testid="stMetricLabel"] {
    color: var(--cerah-abu);
    font-weight: 600;
}
[data-testid="stMetricValue"] {
    color: #0b4f8a;
    font-weight: 800;
}
[data-testid="stVerticalBlockBorderWrapper"] {
    border-radius: 16px !important;
    border-color: #d6e9ff !important;
    background: rgba(255, 255, 255, 0.86);
}

/* ---------- Form, tabel, expander, alert ---------- */
[data-testid="stForm"] {
    background: rgba(255, 255, 255, 0.9);
    border: 1px solid #d6e9ff;
    border-radius: 16px;
    padding: 1rem 1rem 0.6rem;
}
[data-baseweb="input"] > div,
[data-baseweb="select"] > div {
    border-radius: 10px !important;
    border-color: #bfe0ff !important;
    background: #ffffff !important;
}
[data-testid="stDataFrame"] {
    border: 1px solid #d6e9ff;
    border-radius: 14px;
    overflow: hidden;
}
[data-testid="stExpander"] {
    border: 1px solid #d6e9ff;
    border-radius: 14px;
    background: rgba(255, 255, 255, 0.85);
}
[data-testid="stAlert"] {
    border-radius: 12px;
}

/* Jarak antar elemen utama sedikit lebih lega */
[data-testid="stVerticalBlock"] {
    gap: 0.7rem;
}
[data-testid="stForm"] [data-testid="stVerticalBlock"] {
    gap: 0.55rem;
}
h1 + div, h2 + div, h3 + div {
    margin-top: 0.25rem;
}

/* Banner MyGPA: pita memanjang penuh tanpa celah di kiri-kanan.
   Gambar banner asli ditampilkan utuh (tidak dipotong) dan diregangkan
   proporsional mengikuti bingkai pita 4:1, sehingga seluruh gambar mengisi
   bingkai dari tepi ke tepi tanpa latar/blur tambahan di samping. */
.st-key-banner_mygpa {
    width: calc(100% + 4.4rem);
    max-width: none;
    margin-left: -2.2rem;
    margin-right: -2.2rem;
    aspect-ratio: 4 / 1;
    overflow: hidden;
    border-radius: 14px;
    border: 1px solid #d6e9ff;
    box-shadow: 0 10px 24px -18px rgba(16, 42, 67, 0.55);
    background: #1d5bb8;
    position: relative;
}
.st-key-banner_mygpa > div,
.st-key-banner_mygpa [data-testid="stElementContainer"],
.st-key-banner_mygpa [data-testid="stFullScreenFrame"],
.st-key-banner_mygpa [data-testid="stFullScreenFrame"] > div {
    width: 100% !important;
    height: 100% !important;
    max-width: 100% !important;
    max-height: 100% !important;
    margin: 0 !important;
}
.st-key-banner_mygpa [data-testid="stElementToolbar"] {
    display: none !important;
}
.st-key-banner_mygpa [data-testid="stImage"] {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    max-width: 100%;
    max-height: 100%;
    margin: 0;
}
.st-key-banner_mygpa img {
    position: absolute !important;
    inset: 0 !important;
    width: 100% !important;
    max-width: 100% !important;
    height: 100% !important;
    max-height: 100% !important;
    aspect-ratio: auto !important;
    object-fit: fill !important;
    object-position: center center;
    display: block;
    border-radius: 0;
    border: 0;
    box-shadow: none;
}

/* Responsif: di mobile banner tetap penuh selebar layar dan lebih ringkas,
   gambar tetap utuh tanpa terpotong. */
@media (max-width: 640px) {
    .block-container, [data-testid="stMainBlockContainer"] {
        padding-left: 0.9rem;
        padding-right: 0.9rem;
        padding-top: 1.2rem;
    }
    .st-key-banner_mygpa {
        width: calc(100% + 1.8rem);
        max-width: none;
        margin-left: -0.9rem;
        margin-right: -0.9rem;
        aspect-ratio: 10 / 3;
        border-radius: 12px;
    }
    .st-key-banner_mygpa [data-testid="stImage"],
    .st-key-banner_mygpa img {
        height: 100% !important;
        object-fit: fill !important;
    }
}
</style>"""

st.markdown(TEMA_CERAH_CSS, unsafe_allow_html=True)

# Lokasi gambar aset (dihitung dari folder app.py agar tetap benar saat
# dijalankan dari folder lain).
BASE_DIR_APP = os.path.dirname(os.path.abspath(__file__))
SIDEBAR_LOGO_UMS = os.path.join(BASE_DIR_APP, "assets", "logo_ums.webp")
BACKGROUND_UMS = os.path.join(BASE_DIR_APP, "assets", "background_ums.jpg")


def latar_beranda_css(path_gambar: str) -> str:
    """CSS latar Beranda dari file gambar (data URI agar aman di Streamlit)."""
    import base64
    import mimetypes
    mime = mimetypes.guess_type(path_gambar)[0] or "image/jpeg"
    with open(path_gambar, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("ascii")
    return f"""<style>
/* Latar khusus halaman Beranda (foto Gedung Edutorium UMS).
   CSS ini hanya disisipkan saat halaman Beranda aktif, sehingga halaman
   lain tetap memakai latar tema cerah seperti semula. */
.stApp {{
    background:
        linear-gradient(rgba(247, 251, 255, 0.78), rgba(234, 246, 255, 0.82)),
        url("data:{mime};base64,{b64}") center top / cover no-repeat fixed !important;
}}
</style>"""


# ---------------------------------------------------------------------------
# HELPER TAMPILAN
# ---------------------------------------------------------------------------
def fmt(nilai, desimal: int = 2) -> str:
    """Format angka untuk ditampilkan; None menjadi '-'."""
    if nilai is None:
        return "-"
    try:
        return f"{float(nilai):.{desimal}f}"
    except (TypeError, ValueError):
        return "-"


def pesan_flash() -> None:
    """Menampilkan notifikasi singkat yang disimpan fungsi flash()."""
    pesan = st.session_state.pop("flash", None)
    if not pesan:
        return
    tipe, teks = pesan
    fn = {"sukses": st.success, "peringatan": st.warning,
          "galat": st.error}.get(tipe, st.info)
    fn(teks)


def flash(tipe: str, teks: str) -> None:
    """Menyimpan notifikasi agar tetap tampil setelah rerun."""
    st.session_state["flash"] = (tipe, teks)


def bersihkan_cache() -> None:
    """Menghapus cache perhitungan (dipanggil setiap data disimpan)."""
    st.cache_data.clear()


def opsi_nilai(skala: dict, dengan_kosong: bool = True) -> list[str]:
    """Pilihan nilai huruf untuk selectbox (A, AB, ..., E, plus '-')."""
    urut = calc.huruf_terurut(skala)[::-1]  # A, AB, B, ...
    return ([calc.NILAI_KOSONG] if dengan_kosong else []) + urut


# ===========================================================================
# HALAMAN: BERANDA
# ===========================================================================
LOGO_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                         "assets", "logo_mygpa.png")


@st.cache_data(show_spinner=False)
def hitung_beranda(data_semester: list[dict], skala: dict,
                   target_ipk: float | None, batas_sks: float) -> dict:
    """Menghitung ringkasan Beranda (semua lewat calc.py, hasil di-cache)."""
    cum = calc.ipk_kumulatif(data_semester, skala)

    ip_terakhir = None
    nama_terakhir = ""
    for sem in reversed(data_semester or []):
        hasil_ip = calc.ip_semester(sem.get("mk", []) or [], skala)
        if hasil_ip["ip"] is not None:
            ip_terakhir = hasil_ip["ip"]
            nama_terakhir = sem.get("nama", "")
            break

    selisih = calc.selisih_ipk(cum["ipk"], target_ipk)
    saran = calc.saran_beranda(data_semester, skala, target_ipk, batas_sks)
    return {
        "ada_data": cum["ipk"] is not None,
        "ipk": cum["ipk"],
        "ip_terakhir": ip_terakhir,
        "semester_terakhir": nama_terakhir,
        "total_sks": cum["total_sks"],
        "target_ipk": target_ipk,
        "selisih": selisih,
        "saran": saran,
    }


def _tombol_menu(label: str, judul_menu: str, key: str,
                 type_: str = "secondary") -> None:
    """Tombol penunjuk ke menu lain lewat st.switch_page."""
    if st.button(label, key=key, type=type_):
        st.switch_page(HALAMAN[judul_menu])


def hal_beranda() -> None:
    if os.path.exists(LOGO_PATH):
        st.image(LOGO_PATH, width=64)
    st.title("MyGPA")
    if _peran_aktif == auth.PERAN_TAMU:
        st.caption("Pantau IP, IPK, dan target akademikmu. Mode tamu: data "
                   "tersimpan lewat kode tamu di URL (?tamu=...).")
    else:
        st.caption(f"Pantau IP, IPK, dan target akademikmu. Data tersimpan "
                   f"di akun {_pengguna_aktif.get('nama') or _id_aktif} "
                   f"({_id_aktif}).")

    profil = db.ambil_profil()
    pengaturan = db.ambil_pengaturan()
    batas = db.ambil_batas_beban()
    data_semester = db.ambil_semua_data()

    target_ipk = float(profil["target_ipk"] or 0)
    target_dipakai = target_ipk if target_ipk > 0 else None
    ringkasan = hitung_beranda(data_semester, pengaturan["skala"],
                               target_dipakai, float(batas["batas_maks"]))

    if not ringkasan["ada_data"]:
        st.subheader("Mulai dalam tiga langkah")
        profil_terisi = bool((profil["nama"] or "").strip()
                             or (profil["prodi"] or "").strip())
        langkah = [
            ("1", "Isi profil", "Atur nama, program studi, dan target IPK.",
             "Buka Profil", "👤 Profil", "beranda_ke_profil",
             "Sudah diisi." if profil_terisi else ""),
            ("2", "Isi semester pertama",
             "Tambahkan semester lalu masukkan mata kuliah, SKS, dan nilai.",
             "Buka IP Semester", "📝 IP Semester", "beranda_ke_ip_semester", ""),
            ("3", "Lihat hasil",
             "Buka IPK Kumulatif untuk melihat IPK dan rekap per semester.",
             "Buka IPK Kumulatif", "🎓 IPK Kumulatif",
             "beranda_ke_ipk_kumulatif", ""),
        ]
        kolom = st.columns(3)
        for kol, (nomor, judul, teks, label, menu, key, status) in zip(
                kolom, langkah):
            with kol:
                with st.container(border=True):
                    st.markdown(f"**Langkah {nomor} — {judul}**")
                    st.caption(teks)
                    if status:
                        st.caption(status)
                    _tombol_menu(label, menu, key,
                                 "primary" if nomor == "1" else "secondary")
    else:
        st.subheader("Ringkasan kamu")
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("IPK kumulatif", fmt(ringkasan["ipk"]))
        k2.metric("IP semester terakhir", fmt(ringkasan["ip_terakhir"]),
                  help=ringkasan["semester_terakhir"] or None)
        k3.metric("Total SKS dinilai", f"{ringkasan['total_sks']:g}")
        selisih = ringkasan["selisih"]
        if selisih is None:
            k4.metric("Selisih ke target IPK", "-",
                      help="Target IPK belum diatur di Profil.")
        else:
            k4.metric("Selisih ke target IPK", f"{selisih:+.2f}",
                      delta=f"target {fmt(ringkasan['target_ipk'])}",
                      delta_color="green" if selisih >= -0.005 else "red")
        if ringkasan["semester_terakhir"]:
            st.caption(f"IP semester terakhir dihitung dari "
                       f"{ringkasan['semester_terakhir']}.")

        saran = ringkasan["saran"]
        if saran["jenis"] == "peringatan":
            st.warning(saran["pesan"])
        else:
            st.info(saran["pesan"])
        if saran["halaman"] == "skenario":
            _tombol_menu("Buka Skenario Semester Depan",
                         "📊 Skenario Semester Depan",
                         "beranda_ke_skenario", "primary")
        elif saran["halaman"] == "pengaturan":
            _tombol_menu("Buka Pengaturan", "⚙️ Pengaturan",
                         "beranda_ke_pengaturan")

    if _peran_aktif == auth.PERAN_MAHASISWA and _id_aktif:
        dosen_page.panel_pengumuman_mahasiswa(_id_aktif)
        try:
            terbaru = perwalian.kiriman_terbaru_mahasiswa(_id_aktif)
        except Exception:
            terbaru = None
        if terbaru:
            with st.container(border=True, key="beranda_kiriman_perwalian"):
                st.markdown(
                    f"**Rencana ke dosen wali:** "
                    f"{terbaru.get('label_status')} · dikirim "
                    f"{terbaru.get('waktu_tampil')}")
                if terbaru.get("komentar_dosen"):
                    st.caption(f"Balasan dosen: {terbaru['komentar_dosen']}")
                if st.button("Lihat Meja Perwalian",
                             key="beranda_ke_meja_perwalian"):
                    st.switch_page(HALAMAN["📨 Meja Perwalian"])

    if _peran_aktif != auth.PERAN_TAMU:
        if st.button("🔐 Keamanan Akun (ganti sandi)", key="beranda_ke_akun"):
            st.switch_page(HALAMAN["🔐 Keamanan Akun"])

    st.caption("Angka aturan mengikuti menu Pengaturan. Cek ulang ke BAAK UMS "
               "sebelum dipakai untuk keputusan.")


# ===========================================================================
# HALAMAN: PROFIL
# ===========================================================================
def hal_profil() -> None:
    st.title("👤 Profil")
    st.caption("Isi profil singkat dan target IPK kamu.")
    profil = db.ambil_profil()
    if _peran_aktif != auth.PERAN_TAMU:
        st.markdown(
            f"- **Akun:** {_pengguna_aktif.get('nama', '-')}\n"
            f"- **Peran:** {auth.label_peran(_peran_aktif)}\n"
            f"- **ID login:** `{_id_aktif}`")
        if st.button("🔐 Keamanan Akun (ganti sandi)", key="profil_ke_akun"):
            st.switch_page(HALAMAN["🔐 Keamanan Akun"])

    # Pilihan fakultas & prodi dari daftar UMS (calc.FAKULTAS_PRODI).
    daftar_fak = calc.daftar_fakultas()
    fakultas_awal = (profil.get("fakultas") or "").strip()
    if not fakultas_awal and profil["prodi"]:
        fakultas_awal = calc.fakultas_dari_prodi(profil["prodi"])
    opsi_fak = ["— Pilih fakultas —"] + daftar_fak
    idx_fak = opsi_fak.index(fakultas_awal) if fakultas_awal in opsi_fak else 0

    fakultas = st.selectbox(
        "Fakultas", opsi_fak, index=idx_fak, key="profil_fakultas")
    fakultas_dipilih = "" if fakultas == "— Pilih fakultas —" else fakultas
    daftar_prodi = (calc.daftar_prodi(fakultas_dipilih)
                    if fakultas_dipilih else [])
    prodi_lama = (profil["prodi"] or "").strip()
    opsi_prodi = ["— Pilih program studi —"] + daftar_prodi
    if prodi_lama and prodi_lama not in daftar_prodi:
        # Data lama (atau prodi di luar daftar): tetap ditampilkan.
        opsi_prodi.append(prodi_lama)
    idx_prodi = (opsi_prodi.index(prodi_lama)
                 if prodi_lama in opsi_prodi else 0)
    prodi = st.selectbox(
        "Program studi", opsi_prodi, index=idx_prodi,
        key=f"profil_prodi_{fakultas_dipilih or 'kosong'}",
        disabled=not fakultas_dipilih,
        help=("Pilih fakultas dulu untuk melihat daftar program studi."
              if not fakultas_dipilih else None))
    prodi_dipilih = "" if prodi.startswith("— Pilih") else prodi

    with st.form("form_profil"):
        nama = st.text_input("Nama", value=profil["nama"],
                             placeholder="Nama lengkap atau panggilan")
        target_ipk = st.number_input(
            "Target IPK", min_value=0.0, max_value=4.0,
            value=float(profil["target_ipk"] or 3.5), step=0.01, format="%.2f",
            help="Target IPK yang ingin dicapai.")
        simpan = st.form_submit_button("💾 Simpan profil", type="primary")

    if simpan:
        db.simpan_profil(nama, prodi_dipilih, float(target_ipk),
                         fakultas=fakultas_dipilih)
        bersihkan_cache()
        flash("sukses", "Profil berhasil disimpan.")
        st.rerun()



# ===========================================================================
# HALAMAN: IP SEMESTER
# ===========================================================================
def hal_ip_semester() -> None:
    st.title("📝 IP Semester")
    st.caption("Tambah semester dan mata kuliah. IP dihitung langsung setiap "
               "ada perubahan.")
    pengaturan = db.ambil_pengaturan()
    skala = pengaturan["skala"]
    semester_list = db.ambil_semester()

    # --- Pilih / tambah / hapus semester ---------------------------------
    nama_ke_id = {s["nama"]: s["id"] for s in semester_list}
    pilihan = st.selectbox("Semester", list(nama_ke_id.keys()),
                           key="semester_pilih")
    semester_id = nama_ke_id[pilihan]

    kolom_tambah, kolom_antara, kolom_hapus = st.columns([3, 2, 1])
    with kolom_tambah:
        with st.expander("＋ Tambah semester baru"):
            with st.form("form_tambah_semester", clear_on_submit=True):
                nama_baru = st.text_input("Nama semester",
                                          placeholder="Contoh: Semester 2")
                kirim = st.form_submit_button("Tambah")
            if kirim:
                nama_baru = nama_baru.strip()
                if not nama_baru:
                    st.warning("Nama semester belum diisi.")
                elif nama_baru in nama_ke_id:
                    st.error("Nama semester sudah dipakai.")
                else:
                    db.tambah_semester(nama_baru)
                    bersihkan_cache()
                    flash("sukses", f"Semester {nama_baru} ditambahkan.")
                    st.rerun()
    with kolom_antara:
        st.write("")
        with st.expander("☀️ Tambah Semester Antara"):
            nama_antara = st.text_input(
                "Nama semester antara",
                placeholder="Contoh: Semester Antara 2025/2026", key="nama_antara")
            if st.button("☀️ Tambah semester antara",
                         key="btn_tambah_antara", width="stretch"):
                nm = nama_antara.strip() or "Semester Antara"
                if nm in nama_ke_id:
                    st.error("Nama semester sudah dipakai.")
                else:
                    db.tambah_semester(nm, jenis="antara")
                    bersihkan_cache()
                    flash("sukses", f"{nm} (semester antara) ditambahkan.")
                    st.rerun()
            st.caption("Semester antara dipakai untuk mengulang nilai D/E atau "
                       "mengejar SKS; rekap menandainya terpisah.")
    with kolom_hapus:
        st.write("")
        if st.button("🗑️ Hapus semester ini", disabled=len(semester_list) <= 1,
                     width="stretch",
                     help="Semester beserta mata kuliahnya akan dihapus."):
            db.hapus_semester(semester_id)
            bersihkan_cache()
            flash("peringatan", f"Semester {pilihan} dihapus.")
            st.rerun()

    # --- Tabel mata kuliah semester terpilih ------------------------------
    st.subheader(pilihan)
    _sem_terpilih = next((x for x in semester_list if x["id"] == semester_id), {})
    if _sem_terpilih.get("jenis") == "antara":
        st.info("☀️ Semester antara — rekap IPK menandainya terpisah dan tetap "
                "dihitung untuk IPK kumulatif.")
    mk_list = db.ambil_mata_kuliah(semester_id)
    _mk_lain = {
        calc.normalisasi_nama(m["nama"])
        for sm in semester_list if sm["id"] != semester_id
        for m in db.ambil_mata_kuliah(sm["id"])
        if m["nama"]
    }

    if mk_list:
        df = pd.DataFrame([{"Mata Kuliah": m["nama"], "SKS": m["sks"],
                            "Nilai": m["nilai"]} for m in mk_list])
        df_edit = st.data_editor(
            df, num_rows="dynamic", hide_index=True, width="stretch",
            key=f"editor_mk_{semester_id}",
            column_config={
                "Mata Kuliah": st.column_config.TextColumn("Mata Kuliah"),
                "SKS": st.column_config.NumberColumn("SKS", min_value=0,
                                                     max_value=24, step=1),
                "Nilai": st.column_config.SelectboxColumn(
                    "Nilai", options=opsi_nilai(skala)),
            },
        )
        # Simpan perubahan dari tabel ke database bila ada yang berubah.
        _simpan_perubahan_editor(semester_id, df_edit)
        mk_list = db.ambil_mata_kuliah(semester_id)
    else:
        st.info("Belum ada mata kuliah di semester ini.")

    # Form tambah satu mata kuliah (lebih mudah untuk isian cepat).
    with st.expander("＋ Tambah mata kuliah"):
        with st.form("form_tambah_mk", clear_on_submit=True):
            c1, c2, c3 = st.columns([3, 1, 1.2])
            nama_mk = c1.text_input("Nama mata kuliah",
                                    placeholder="Contoh: Algoritma")
            sks_mk = c2.number_input("SKS", min_value=1, max_value=24,
                                     value=3, step=1)
            nilai_mk = c3.selectbox("Nilai", opsi_nilai(skala))
            kirim_mk = st.form_submit_button("Tambahkan")
        if kirim_mk:
            if not nama_mk.strip():
                st.warning("Nama mata kuliah belum diisi.")
            else:
                db.tambah_mata_kuliah(semester_id, nama_mk, sks_mk, nilai_mk)
                bersihkan_cache()
                flash("sukses", f"Mata kuliah {nama_mk.strip()} ditambahkan.")
                st.rerun()

    # Tombol hapus mata kuliah (pilih dari daftar).
    if mk_list:
        with st.expander("🗑️ Hapus mata kuliah"):
            label_mk = {f"{m['nama'] or '(tanpa nama)'} — {m['sks']:g} SKS "
                        f"({m['nilai']})": m["id"] for m in mk_list}
            pilih_hapus = st.selectbox("Pilih mata kuliah",
                                       list(label_mk.keys()),
                                       key="hapus_mk_pilih")
            if st.button("Hapus mata kuliah ini"):
                db.hapus_mata_kuliah(label_mk[pilih_hapus])
                bersihkan_cache()
                flash("peringatan", "Mata kuliah dihapus.")
                st.rerun()

    # --- Hasil IP semester (dihitung langsung) ----------------------------
    st.divider()
    hasil = calc.ip_semester(mk_list, skala)
    k1, k2, k3 = st.columns(3)
    k1.metric("IP semester", fmt(hasil["ip"]))
    k2.metric("SKS bernilai", f"{hasil['sks_bernilai']:g}")
    k3.metric("Total mutu", fmt(hasil["total_mutu"]))
    if hasil["ip"] is None:
        st.caption(hasil["pesan"])
    # Peringatan beban SKS & ringkasan MK mengulang
    batas = db.ambil_batas_beban()
    beban_total = sum(float(m.get("sks") or 0) for m in mk_list)
    status_beban = calc.status_beban_sks(beban_total, batas["batas_maks"],
                                          batas["batas_normal"])
    if status_beban["status"] == "Melebihi batas":
        st.warning(f"⚠️ Total {beban_total:g} SKS melebihi batas maksimum "
                   f"{batas['batas_maks']:g} SKS per semester di Pengaturan. "
                   "Pertimbangkan mengurangi SKS atau sesuaikan batas.")
    elif status_beban["status"] == "Normal":
        st.caption(f"Total {beban_total:g} SKS masih dalam batas normal "
                   f"({batas['batas_normal']:g} SKS).")
    else:
        st.caption(f"Total {beban_total:g} SKS di atas batas normal "
                   f"({batas['batas_normal']:g}) tetapi masih di bawah batas "
                   f"maksimum ({batas['batas_maks']:g}).")


def _simpan_perubahan_editor(semester_id: int, df_edit: pd.DataFrame) -> None:
    """Membandingkan isi editor dengan database lalu menyimpan perubahannya."""
    lama = db.ambil_mata_kuliah(semester_id)
    baru = []
    for _, r in df_edit.fillna("").iterrows():
        nama = str(r.get("Mata Kuliah", "") or "").strip()
        try:
            sks = max(0.0, float(r.get("SKS", 0) or 0))
        except (TypeError, ValueError):
            sks = 0.0
        nilai = str(r.get("Nilai", "") or calc.NILAI_KOSONG).strip().upper()
        if nilai == "":
            nilai = calc.NILAI_KOSONG
        jika_kosong = (not nama and sks == 0)
        if jika_kosong:
            continue
        baru.append((nama, sks, nilai))
    data_lama = [(m["nama"], float(m["sks"]), m["nilai"]) for m in lama]
    if baru == data_lama:
        return
    # Baris lama yang jumlahnya sama diperbarui; selain itu diganti total
    # (tambah/hapus baris lewat editor).
    if len(baru) == len(lama):
        for m, (nama, sks, nilai) in zip(lama, baru):
            if (nama, sks, nilai) != (m["nama"], float(m["sks"]), m["nilai"]):
                db.perbarui_mata_kuliah(m["id"], nama=nama, sks=sks, nilai=nilai)
    else:
        for m in lama:
            db.hapus_mata_kuliah(m["id"])
        for nama, sks, nilai in baru:
            db.tambah_mata_kuliah(semester_id, nama, sks, nilai)
    bersihkan_cache()


# ===========================================================================
# HALAMAN: IPK KUMULATIF
# ===========================================================================
def hal_ipk_kumulatif() -> None:
    st.title("🎓 IPK Kumulatif")
    st.caption("IPK dihitung dari seluruh semester. Nama mata kuliah yang sama "
               "hanya dihitung sekali memakai nilai percobaan terakhir.")
    pengaturan = db.ambil_pengaturan()
    skala = pengaturan["skala"]
    data = db.ambil_semua_data()
    profil = db.ambil_profil()

    cum = calc.ipk_kumulatif(data, skala)
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("IPK", fmt(cum["ipk"]))
    k2.metric("Total SKS", f"{cum['total_sks']:g}")
    k3.metric("Jumlah mata kuliah", cum["jumlah_mk"])
    k4.metric("Target IPK", fmt(profil["target_ipk"]))

    if cum["ipk"] is None:
        st.info(cum["pesan"])
    elif profil["target_ipk"]:
        selisih = float(profil["target_ipk"]) - cum["ipk"]
        if selisih > 0.005:
            st.info(f"IPK kamu masih kurang **{selisih:.2f}** poin dari target "
                    f"{fmt(profil['target_ipk'])}.")
        elif selisih < -0.005:
            st.success(f"IPK kamu sudah melewati target {fmt(profil['target_ipk'])} "
                       f"sebesar {abs(selisih):.2f} poin.")
        else:
            st.success("IPK kamu tepat di target.")

    lulus_nilai = calc.total_sks_lulus(data, skala)
    jumlah_diulang = calc.jumlah_mata_kuliah_diulang(data)
    l1, l2 = st.columns(2)
    l1.metric("SKS lulus (nilai bukan E)", f"{lulus_nilai:g}")
    l2.metric("Mata kuliah diulang", jumlah_diulang)

    st.subheader("Rekap per semester")
    rekap = calc.rekap_semester(data, skala)
    if rekap:
        df = pd.DataFrame([{
            "Semester": r["nama"],
            "SKS": f"{r['sks']:g}",
            "IP Semester": fmt(r["ip"]),
            "IPK Kumulatif": fmt(r["ipk"]),
        } for r in rekap])
        st.dataframe(df, hide_index=True, width="stretch")
        grafik_ipk = df.copy()
        grafik_ipk["IPK Kumulatif"] = pd.to_numeric(
            grafik_ipk["IPK Kumulatif"], errors="coerce")
        grafik_ipk["IP Semester"] = pd.to_numeric(
            grafik_ipk["IP Semester"], errors="coerce")
        st.bar_chart(
            grafik_ipk.set_index("Semester")[["IP Semester", "IPK Kumulatif"]],
            height=260)
        st.download_button("⬇️ Unduh rekap IPK (CSV)",
                           data=df.to_csv(index=False).encode("utf-8"),
                           file_name="rekap_ipk_semester.csv", mime="text/csv")
    else:
        st.caption("Belum ada semester.")

    st.subheader("IPK maksimum semester depan")
    st.caption("Perkiraan IPK terbaik yang mungkin dicapai bila semester depan "
               "menempuh sejumlah SKS dengan nilai terbaik.")
    sks_depan = st.number_input("SKS semester depan", min_value=1, max_value=30,
                                value=20, step=1, key="ipk_sks_depan")
    bobot_maks = max(skala.values()) if skala else 4.0
    maks = calc.ipk_maksimum(cum["total_sks"], cum["total_mutu"], sks_depan,
                             bobot_maks)
    kmin = calc.ipk_maksimum(cum["total_sks"], cum["total_mutu"], sks_depan,
                             min(skala.values()) if skala else 0.0)
    c1, c2 = st.columns(2)
    c1.metric("IPK maksimum", fmt(maks))
    c2.metric("IPK minimum (semua nilai terendah)", fmt(kmin))


# ===========================================================================
# HALAMAN: NILAI AKHIR
# ===========================================================================
def hal_nilai_akhir() -> None:
    st.title("🧮 Nilai Akhir")
    st.caption("Kalkulator nilai akhir dari komponen berbobot untuk banyak "
               "mata kuliah. Simpan per MK, lalu kirim nilainya ke IP Semester.")
    pengaturan = db.ambil_pengaturan()
    skala = pengaturan["skala"]
    ambang = pengaturan["ambang"]
    daftar_mk = db.daftar_nilai_akhir_mk()

    if daftar_mk:
        k1, k2 = st.columns([2, 2])
        pilihan_nama = {f"{m['nama_mk'] or '(tanpa nama)'} — {m['sks']:g} SKS": m["id"]
                        for m in daftar_mk}
        nama_terpilih = k1.selectbox("Pilih mata kuliah tersimpan",
                                     list(pilihan_nama.keys()),
                                     key="na_pilih_mk")
        aktif_id = pilihan_nama[nama_terpilih]
        if k2.button("➕ Tambah mata kuliah baru",
                     key="na_tambah_mk_baru", width="stretch"):
            st.session_state["na_id_aktif"] = None
            st.session_state["na_nama"] = ""
            st.session_state["na_sks"] = 3
            st.rerun()
        st.session_state["na_id_aktif"] = aktif_id
    else:
        st.session_state["na_id_aktif"] = None
        st.session_state.setdefault("na_nama", "")
        st.session_state.setdefault("na_sks", 3)

    data_na = _data_nilai_akhir_aktif(daftar_mk)
    st.subheader("Mata kuliah")
    c1, c2 = st.columns([3, 1])
    nama_mk = c1.text_input("Nama mata kuliah", value=data_na["nama_mk"],
                            key="na_nama")
    sks = c2.number_input("SKS", min_value=0, max_value=12,
                          value=int(data_na["sks"] or 0), step=1,
                          key="na_sks")
    if _nilai_akhir_berubah(nama_mk, sks, data_na):
        _simpan_nilai_akhir_aktif(nama_mk, sks, data_na["komponen"])
        st.rerun()

    st.subheader("Komponen penilaian")
    st.caption("Isi bobot persen dan nilai 0–100. Kosongkan nilai bila "
               "komponen belum keluar.")
    df_komp = pd.DataFrame([
        {"Komponen": k.get("nama", ""), "Bobot (%)": k.get("bobot", 0),
         "Nilai (0-100)": (k.get("nilai") if k.get("nilai") is not None else None)}
        for k in data_na["komponen"]
    ], columns=["Komponen", "Bobot (%)", "Nilai (0-100)"])
    df_edit = st.data_editor(
        df_komp, num_rows="dynamic", hide_index=True, width="stretch",
        key="editor_komponen",
        column_config={
            "Komponen": st.column_config.TextColumn("Komponen"),
            "Bobot (%)": st.column_config.NumberColumn("Bobot (%)", min_value=0,
                                                       max_value=100, step=1),
            "Nilai (0-100)": st.column_config.NumberColumn(
                "Nilai (0-100)", min_value=0, max_value=100, step=1),
        },
    )
    komponen_baru = _komponen_dari_df(df_komp if df_edit is None else df_edit)
    if komponen_baru != data_na["komponen"]:
        _simpan_nilai_akhir_aktif(data_na["nama_mk"], data_na["sks"],
                                  komponen_baru)
        data_na = _data_nilai_akhir_aktif(db.daftar_nilai_akhir_mk())
        komponen_aktif = data_na["komponen"]
    else:
        komponen_aktif = data_na["komponen"]

    hasil = calc.hitung_nilai_akhir(komponen_aktif)
    indeks = calc.konversi_huruf(hasil["nilai_akhir"], ambang) \
        if hasil["bobot_ada"] > 0 or hasil["nilai_akhir"] > 0 else calc.NILAI_KOSONG
    status = calc.status_kelulusan(hasil["nilai_akhir"], ambang,
                                   hasil["lengkap"])

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Nilai akhir", fmt(hasil["nilai_akhir"]))
    k2.metric("Status", status)
    k3.metric("Total bobot", f"{hasil['total_bobot']:g}%")
    k4.metric("Indeks huruf", indeks)

    if hasil["status_bobot"] == "pas":
        st.success(hasil["pesan_bobot"])
    elif hasil["status_bobot"] == "lebih":
        st.error(hasil["pesan_bobot"])
    elif hasil["status_bobot"] == "kurang":
        st.warning(hasil["pesan_bobot"])
    else:
        st.info(hasil["pesan_bobot"])

    # Simulasi cepat: slider komponen nilai tanpa mengubah data
    with st.expander("🎚️ Simulasi geser nilai (tidak mengubah data)"):
        simulasi = []
        for idx_k, k in enumerate(komponen_aktif):
            nilai_awal = k.get("nilai") if k.get("nilai") is not None else 0
            nilai_sim = st.slider(
                f"Simulasi nilai {k.get('nama') or idx_k+1}",
                0, 100, int(round(float(nilai_awal or 0))),
                key=f"na_sim_{idx_k}")
            simulasi.append({"nama": k.get("nama"), "bobot": k.get("bobot"),
                              "nilai": nilai_sim})
        hasil_sim = calc.hitung_nilai_akhir(simulasi)
        s1, s2 = st.columns(2)
        s1.metric("Nilai akhir simulasi", fmt(hasil_sim["nilai_akhir"]))
        s2.metric("Huruf simulasi",
                  calc.konversi_huruf(hasil_sim["nilai_akhir"], ambang))

    if hasil["rincian"]:
        st.subheader("Kontribusi tiap komponen")
        df_rinci = pd.DataFrame([{
            "Komponen": r["nama"],
            "Bobot (%)": f"{r['bobot']:g}",
            "Nilai": (fmt(r["nilai"], 0) if r["sudah_dinilai"] else "belum ada"),
            "Kontribusi": fmt(r["kontribusi"]),
            "% nilai akhir": (f"{r['persen']:.1f}%" if r["persen"] is not None else "-"),
        } for r in hasil["rincian"]])
        st.dataframe(df_rinci, hide_index=True, width="stretch")

    st.subheader("Nilai minimum yang dibutuhkan")
    st.caption("Perkiraan nilai rata-rata pada komponen yang belum dinilai "
               "agar mencapai tiap huruf nilai.")
    baris = calc.nilai_minimum_dibutuhkan(komponen_aktif, ambang, skala)
    st.dataframe(pd.DataFrame([{
        "Huruf": b["huruf"],
        "Ambang": f"{b['ambang']:g}",
        "Nilai minimum": (
            fmt(b["nilai_minimum"]) if b["status"] == "nilai" and False
            else (fmt(b["nilai_minimum"]) if b["status"] == "angka"
                  else ("0.00 (sudah tercapai)" if b["status"] == "tercapai"
                        else ("tidak mungkin" if b["status"] == "tidak_mungkin"
                              else "-")))),
    } for b in baris]), hide_index=True, width="stretch")

    if hasil["bobot_ada"] > 0 and indeks != calc.NILAI_KOSONG:
        st.divider()
        st.subheader("Simpan ke IP Semester")
        semester_list = db.ambil_semester()
        if semester_list:
            map_sem = {s["nama"]: s["id"] for s in semester_list}
            sem_pilih = st.selectbox("Kirim nilai huruf ke semester",
                                     list(map_sem.keys()), key="na_semester_tujuan")
            if st.button("📨 Kirim ke IP Semester", key="na_kirim_semester"):
                db.tambah_mata_kuliah(map_sem[sem_pilih],
                                      data_na["nama_mk"] or "Mata kuliah",
                                      data_na["sks"] or 3, indeks)
                bersihkan_cache()
                st.success(f"Nilai {indeks} untuk {data_na['nama_mk']} "
                           f"ditambahkan ke {sem_pilih}.")
                st.rerun()
        else:
            st.info("Belum ada semester. Tambahkan dulu di IP Semester.")

    if daftar_mk:
        with st.expander("🗂️ Daftar mata kuliah tersimpan"):
            st.dataframe(pd.DataFrame([{
                "Nama": m["nama_mk"],
                "SKS": f"{m['sks']:g}",
                "Huruf": (calc.konversi_huruf(
                    calc.hitung_nilai_akhir(m["komponen"])["nilai_akhir"], ambang)
                    if m["komponen"] else "-"),
            } for m in daftar_mk]), hide_index=True, width="stretch")
            label_hapus = {f"{m['nama_mk'] or '(tanpa nama)'} — {m['sks']} SKS": m["id"]
                           for m in daftar_mk}
            pilih_hapus = st.selectbox("Hapus mata kuliah dari daftar",
                                       list(label_hapus.keys()), key="na_hapus_mk")
            if st.button("🗑️ Hapus dari daftar", key="na_hapus_btn"):
                db.hapus_nilai_akhir_mk(label_hapus[pilih_hapus])
                st.session_state["na_id_aktif"] = None
                st.rerun()


def _data_nilai_akhir_aktif(daftar: list[dict]) -> dict:
    aktif_id = st.session_state.get("na_id_aktif")
    for m in daftar:
        if m["id"] == aktif_id:
            return {"id": m["id"], "nama_mk": m["nama_mk"],
                    "sks": m["sks"], "komponen": m["komponen"]}
    return {
        "id": None,
        "nama_mk": "",
        "sks": 3.0,
        "komponen": [
            {"nama": "Tugas", "bobot": 20, "nilai": None},
            {"nama": "Presensi", "bobot": 15, "nilai": None},
            {"nama": "UTS", "bobot": 30, "nilai": None},
            {"nama": "UAS", "bobot": 35, "nilai": None},
        ],
    }


def _nilai_akhir_berubah(nama: str, sks: float, data: dict) -> bool:
    if data.get("id") is None:
        return bool(str(nama or "").strip()) and float(sks or 0) > 0
    return (str(nama or "").strip() != data.get("nama_mk", "")
            or float(sks or 0) != float(data.get("sks") or 0))


def _simpan_nilai_akhir_aktif(nama: str, sks: float, komponen: list[dict]) -> None:
    aktif_id = st.session_state.get("na_id_aktif")
    if aktif_id is not None:
        db.perbarui_nilai_akhir_mk(aktif_id, nama_mk=nama, sks=sks,
                                   komponen=komponen)
    else:
        baru = db.tambah_nilai_akhir_mk(nama, sks, komponen)
        st.session_state["na_id_aktif"] = baru
    bersihkan_cache()


def _komponen_dari_df(df: pd.DataFrame) -> list[dict]:
    """Mengubah isi editor komponen menjadi daftar dict untuk disimpan."""
    hasil = []
    for _, r in df.fillna("").iterrows():
        nama = str(r.get("Komponen", "") or "").strip()
        try:
            bobot = float(r.get("Bobot (%)", 0) or 0)
        except (TypeError, ValueError):
            bobot = 0.0
        nilai_raw = r.get("Nilai (0-100)", "")
        nilai = None
        if str(nilai_raw).strip() != "":
            try:
                nilai = float(nilai_raw)
            except (TypeError, ValueError):
                nilai = None
        if not nama and bobot == 0 and nilai is None:
            continue
        hasil.append({"nama": nama, "bobot": bobot, "nilai": nilai})
    return hasil


# ===========================================================================
# HALAMAN: PENGATURAN
# ===========================================================================
def hal_pengaturan() -> None:
    st.title("⚙️ Pengaturan")
    st.caption("Atur skala bobot nilai dan ambang nilai huruf. Perubahan "
               "langsung dipakai di semua halaman.")
    pengaturan = db.ambil_pengaturan()
    skala = dict(pengaturan["skala"])
    ambang = dict(pengaturan["ambang"])

    st.subheader("Skala bobot nilai")
    st.caption("Bobot tiap huruf nilai yang dipakai untuk menghitung IP dan IPK.")
    kolom = st.columns(len(skala) if skala else 1)
    for i, huruf in enumerate(calc.huruf_terurut(skala)):
        with kolom[i]:
            skala[huruf] = st.number_input(
                f"Bobot {huruf}", min_value=0.0, max_value=4.0,
                value=float(skala[huruf]), step=0.1, format="%.1f",
                key=f"skala_{huruf}")

    st.subheader("Ambang nilai huruf (0–100)")
    st.caption("Batas nilai akhir minimum agar mendapat tiap huruf nilai.")
    kolom2 = st.columns(len(ambang) if ambang else 1)
    for i, huruf in enumerate(calc.huruf_terurut(ambang)):
        with kolom2[i]:
            ambang[huruf] = st.number_input(
                f"Min {huruf}", min_value=0, max_value=100,
                value=int(ambang[huruf]), step=1, key=f"ambang_{huruf}")

    st.subheader("Pembulatan angka")
    pembulatan = st.selectbox(
        "Jumlah desimal pembulatan", [0, 1, 2],
        index=[0, 1, 2].index(int(pengaturan.get("pembulatan", 2) or 2)),
        key="pengaturan_pembulatan",
        help="Dipakai pada laporan (Excel/PDF).")

    if st.button("💾 Simpan pengaturan", type="primary", key="simpan_pengaturan"):
        db.simpan_pengaturan(skala, ambang, desimal=pembulatan)
        bersihkan_cache()
        flash("sukses", "Pengaturan berhasil disimpan.")
        st.rerun()

    # ---------------- Aturan akademik ----------------
    st.divider()
    st.subheader("Aturan akademik")
    st.caption("Batas beban SKS dan ambang syarat kelulusan yang dipakai di "
               "IP Semester, Saran, Target, dan Syarat Lulus UMS.")
    batas = db.ambil_batas_beban()
    aturan = db.ambil_syarat_lulus()
    with st.form("form_aturan_akademik"):
        a1, a2 = st.columns(2)
        batas_maks_in = a1.number_input(
            "Batas SKS maksimum per semester", min_value=1.0, max_value=40.0,
            value=float(batas["batas_maks"]), step=1.0, key="at_maks")
        batas_normal_in = a2.number_input(
            "Batas SKS normal per semester", min_value=1.0, max_value=40.0,
            value=float(batas["batas_normal"]), step=1.0, key="at_normal")
        b1, b2, b3 = st.columns(3)
        sks_target_in = b1.number_input(
            "Target SKS lulus", min_value=100.0, max_value=200.0,
            value=float(aturan.get("sks_lulus_target") or 144),
            step=1.0, key="at_sks_target")
        ipk_min_in = b2.number_input(
            "IPK minimum kelulusan", min_value=0.0, max_value=4.0,
            value=float(aturan.get("ipk_lulus_min") or 2.0),
            step=0.05, format="%.2f", key="at_ipk_min")
        batas_d_in = b3.number_input(
            "Batas total SKS nilai D", min_value=0.0, max_value=100.0,
            value=float(aturan.get("batas_sks_d") or 14),
            step=1.0, key="at_batas_d")
        c1, c2, c3 = st.columns(3)
        similarity_in = c1.number_input(
            "Batas similarity tugas akhir (%)", min_value=1.0, max_value=100.0,
            value=float(aturan.get("similarity_maks") or 25),
            step=1.0, key="at_similarity")
        cumlaude_ipk_in = c2.number_input(
            "IPK minimum Cumlaude", min_value=0.0, max_value=4.0,
            value=float(aturan.get("cumlaude_ipk_min") or 3.51),
            step=0.01, format="%.2f", key="at_cum_ipk")
        cum_sem_in = c3.number_input(
            "Maksimal semester Cumlaude", min_value=1, max_value=14,
            value=int(aturan.get("cumlaude_semester_maks") or 8),
            step=1, key="at_cum_sem")
        d1, d2 = st.columns(2)
        skor_bahasa_in = d1.number_input(
            "Skor minimum bahasa Inggris", min_value=0.0, max_value=1000.0,
            value=float(aturan.get("skor_bahasa_min") or 500),
            step=10.0, key="at_bahasa")
        skpi_in = d2.number_input(
            "Poin minimal SKPI", min_value=0.0, max_value=1000.0,
            value=float(aturan.get("skpi_poin_min") or 100),
            step=10.0, key="at_skpi")
        simpan_aturan = st.form_submit_button("💾 Simpan aturan akademik",
                                              type="primary")
    if simpan_aturan:
        db.simpan_batas_beban(batas_maks_in, batas_normal_in)
        db.simpan_syarat_lulus({
            "sks_lulus_target": sks_target_in,
            "ipk_lulus_min": ipk_min_in,
            "batas_sks_d": batas_d_in,
            "similarity_maks": similarity_in,
            "cumlaude_ipk_min": cumlaude_ipk_in,
            "cumlaude_semester_maks": int(cum_sem_in),
            "skor_bahasa_min": skor_bahasa_in,
            "skpi_poin_min": skpi_poin_in,
        })
        bersihkan_cache()
        flash("sukses", "Aturan akademik berhasil disimpan.")
        st.rerun()

    if st.button("↩️ Kembalikan skala & ambang ke bawaan", key="reset_pengaturan"):
        db.simpan_pengaturan(dict(calc.SKALA_DEFAULT), dict(calc.AMBANG_DEFAULT),
                             desimal=2)
        bersihkan_cache()
        flash("sukses", "Skala & ambang dikembalikan ke bawaan.")
        st.rerun()

    st.divider()
    st.caption("Skala default: A=4.0, AB=3.5, B=3.0, BC=2.5, C=2.0, D=1.0, "
               "E=0.0. Sesuaikan dengan aturan kampusmu.")


# ===========================================================================
# HALAMAN: DATA (UNDUH REKAP & RESET)
# ===========================================================================
def _tampilkan_isi_data() -> None:
    """Menampilkan isi data tersimpan dalam bahasa yang mudah dipahami."""
    profil = db.ambil_profil()
    pengaturan = db.ambil_pengaturan()
    skala = pengaturan["skala"]
    desimal = excel_export.desimal_pembulatan(pengaturan)
    data_semester = db.ambil_semua_data()

    st.markdown("**Profil**")
    def _isi(teks) -> str:
        teks = str(teks or "").strip()
        return teks if teks else "Belum diisi"

    target_ipk = profil.get("target_ipk")
    target_teks = ("Belum diisi"
                   if target_ipk in (None, "") or float(target_ipk or 0) <= 0
                   else fmt(target_ipk, desimal))
    st.markdown(
        f"- **Nama:** {_isi(profil.get('nama'))}\n"
        f"- **Fakultas:** {_isi(profil.get('fakultas'))}\n"
        f"- **Program Studi:** {_isi(profil.get('prodi'))}\n"
        f"- **Target IPK:** {target_teks}")

    st.markdown("**Ringkasan akademik**")
    cum = calc.ipk_kumulatif(data_semester, skala)
    k1, k2, k3 = st.columns(3)
    k1.metric("IPK", fmt(cum["ipk"], desimal))
    k2.metric("Total SKS", f"{cum['total_sks']:g}")
    k3.metric("Jumlah semester", len(data_semester))

    st.markdown("**Nilai per semester**")
    ada_mk = any(sem.get("mk") for sem in data_semester)
    if not data_semester or not ada_mk:
        st.info("Belum ada data nilai. Mulai dari menu IP Semester.")
    else:
        rekap = {r["nama"]: r for r in calc.rekap_semester(data_semester,
                                                           skala)}
        for i_sem, sem in enumerate(data_semester, start=1):
            nama_sem = str(sem.get("nama") or f"Semester {i_sem}")
            r = rekap.get(nama_sem, {})
            ip_teks = fmt(r.get("ip"), desimal)
            with st.expander(f"{nama_sem} — IP Semester: {ip_teks}",
                             expanded=False):
                mk_list = sem.get("mk", []) or []
                if not mk_list:
                    st.caption("Belum ada mata kuliah di semester ini.")
                    continue
                df_sem = pd.DataFrame([{
                    "Mata Kuliah": mk.get("nama", "") or "-",
                    "SKS": mk.get("sks", 0),
                    "Nilai": mk.get("nilai", "-") or "-",
                } for mk in mk_list])
                st.dataframe(df_sem, hide_index=True, width="stretch")

    st.markdown("**Pengaturan**")
    st.caption("Skala nilai")
    df_skala = pd.DataFrame([
        {"Nilai": huruf, "Bobot": float(skala[huruf])}
        for huruf in calc.huruf_terurut(skala)[::-1]
    ], columns=["Nilai", "Bobot"])
    st.dataframe(df_skala, hide_index=True, width="stretch")

    batas = db.ambil_batas_beban()
    st.markdown(
        f"- **Pembulatan angka:** {desimal} angka di belakang koma\n"
        f"- **Batas SKS maksimum per semester:** {batas['batas_maks']:g} SKS\n"
        f"- **Batas SKS normal per semester:** {batas['batas_normal']:g} SKS")


def hal_data() -> None:
    st.title("💾 Data")
    st.caption("Unduh rekap akademikmu dalam format PDF atau Excel.")

    st.subheader("Unduh rekap (PDF & Excel)")
    st.caption("File Excel berisi sheet Profil, Nilai, dan Rekap. File PDF "
               "berisi rekap akademik lengkap yang tersimpan.")
    # Data akademik diambil lewat db.py lalu disusun oleh excel_export dan
    # pdf_export (tanpa query SQLite langsung di sini).
    data_rekap = {
        "profil": db.ambil_profil(),
        "pengaturan": db.ambil_pengaturan(),
        "semester": db.ambil_semua_data(),
        "nilai_akhir": db.ambil_nilai_akhir(),
    }
    kolom_excel, kolom_pdf = st.columns(2)
    with kolom_excel:
        isi_excel = excel_export.build_excel_rekap(
            data_rekap["profil"], data_rekap["pengaturan"],
            data_rekap["semester"])
        st.download_button(
            "⬇️ Unduh Excel (.xlsx)",
            data=isi_excel,
            file_name="rekap_mygpa.xlsx",
            mime=("application/vnd.openxmlformats-officedocument."
                  "spreadsheetml.sheet"),
            type="primary",
            width="stretch",
        )
    with kolom_pdf:
        isi_pdf = pdf_export.build_laporan_pdf(
            data_rekap["profil"], data_rekap["pengaturan"],
            data_rekap["semester"], data_rekap["nilai_akhir"])
        st.download_button(
            "⬇️ Unduh PDF",
            data=isi_pdf,
            file_name="rekap_mygpa.pdf",
            mime="application/pdf",
            width="stretch",
        )
    with st.expander("Lihat isi data saya"):
        _tampilkan_isi_data()

    st.divider()
    st.subheader("Cadangkan & pulihkan")
    st.warning(
        "Penyimpanan di Streamlit Cloud bersifat sementara — data dapat "
        "kembali kosong setiap layanan di-reboot/redeploy. Simpan file "
        "cadangan setiap selesai mengisi nilai agar tidak hilang.")
    if st.button("📦 Siapkan cadangan", key="siapkan_cadangan"):
        st.session_state["_cadangan_isi"] = json.dumps(
            db.ambil_cadangan(), ensure_ascii=False, indent=2)
    if st.session_state.get("_cadangan_isi"):
        st.download_button(
            "⬇️ Unduh file cadangan (.mygpa)",
            data=st.session_state["_cadangan_isi"].encode("utf-8"),
            file_name=f"cadangan_mygpa_{(st.session_state.get('auth_pengguna') or {}).get('id', 'data')}.mygpa",
            mime="text/plain",
        )
    with st.expander("♻️ Pulihkan dari file cadangan"):
        teks_cadangan = st.text_area(
            "Tempel isi file cadangan di sini",
            key="teks_cadangan", height=120,
            placeholder="Buka file .mygpa dengan Notepad, salin isinya, lalu "
                        "tempel di sini.")
        if st.button("♻️ Pulihkan data", key="pulihkan_cadangan"):
            if not teks_cadangan.strip():
                st.warning("Tempel isi cadangan dulu.")
            else:
                try:
                    data = json.loads(teks_cadangan)
                    db.impor_semua_data(data)
                except Exception as e:
                    st.error(f"Cadangan tidak valid: {e}")
                else:
                    bersihkan_cache()
                    st.success("Data berhasil dipulihkan dari cadangan.")
                    st.rerun()

    st.divider()
    st.subheader("Kosongkan data")
    st.caption("Menghapus semua semester, mata kuliah, profil, pengaturan, dan "
               "nilai akhir lalu kembali ke kondisi awal.")
    if st.button("🗑️ Reset semua data"):
        st.session_state["konfirmasi_reset"] = True
        st.rerun()
    if st.session_state.get("konfirmasi_reset"):
        st.warning("Semua data akan dihapus dan dikembalikan ke kondisi awal. "
                   "Lanjutkan?")
        c1, c2 = st.columns(2)
        if c1.button("Ya, reset", type="primary", key="reset_ya"):
            db.reset_semua()
            bersihkan_cache()
            st.session_state["konfirmasi_reset"] = False
            flash("sukses", "Data dikembalikan ke kondisi awal.")
            st.rerun()
        if c2.button("Batal", key="reset_batal"):
            st.session_state["konfirmasi_reset"] = False
            st.rerun()


# ===========================================================================
# HALAMAN: DASHBOARD (RINGKASAN STUDI)
# ===========================================================================
def _kartu_metrik(label: str, nilai: str, delta: str | None = None,
                  delta_color: str = "normal") -> None:
    """Menampilkan satu kartu metrik (dengan delta opsional)."""
    if delta is None:
        st.metric(label, nilai)
    else:
        st.metric(label, nilai, delta=delta, delta_color=delta_color)


def hal_dashboard() -> None:
    st.title("📈 Ringkasan Studi")
    st.caption("Pantau IP, IPK, dan progres studi kamu dari satu tempat.")
    pesan_flash()

    pengaturan = db.ambil_pengaturan()
    skala = pengaturan["skala"]
    profil = db.ambil_profil()
    data_semester = db.ambil_semua_data()
    setelan = db.ambil_setelan_studi()

    # ------------------------------------------------------------------
    # 1) Pengaturan tampilan
    # ------------------------------------------------------------------
    st.subheader("Pengaturan tampilan")
    with st.expander("Atur tampilan & data ringkasan", expanded=False):
        c1, c2 = st.columns([1, 2])
        with c1:
            mode = st.radio("Mode tampilan", ["Ringkas", "Lengkap"],
                            index=(0 if setelan["mode_tampilan"] == "Ringkas" else 1),
                            horizontal=True, key="dash_mode")
        with c2:
            nama = st.text_input("Nama (opsional, hanya ditampilkan)",
                                 value=profil["nama"], key="dash_nama",
                                 placeholder="Nama kamu")
        target_sks_input = st.number_input(
            "Total SKS kelulusan (dipakai untuk Progres Studi)",
            min_value=0, max_value=300,
            value=(int(setelan["target_sks"]) if setelan["target_sks"] else None),
            step=1, placeholder="contoh: 144", key="dash_target_sks",
            help="Sesuaikan dengan aturan kampus. Kosongkan bila belum tahu.")
        st.caption("Tampilkan bagian:")
        k1, k2, k3, k4 = st.columns(4)
        tampil_metrik = k1.checkbox("Metrik", value=setelan["tampil_metrik"],
                                    key="dash_tampil_metrik")
        tampil_catatan = k2.checkbox("Catatan Otomatis",
                                     value=setelan["tampil_catatan"],
                                     key="dash_tampil_catatan")
        tampil_progres = k3.checkbox("Progres Studi",
                                     value=setelan["tampil_progres"],
                                     key="dash_tampil_progres")
        tampil_tren = k4.checkbox("Grafik Tren", value=setelan["tampil_tren"],
                                  key="dash_tampil_tren")

        setelan_baru = {
            "target_sks": (float(target_sks_input)
                           if target_sks_input not in (None, 0) else None),
            "mode_tampilan": mode,
            "tampil_metrik": bool(tampil_metrik),
            "tampil_catatan": bool(tampil_catatan),
            "tampil_progres": bool(tampil_progres),
            "tampil_tren": bool(tampil_tren),
        }
        if setelan_baru != {k: setelan[k] for k in setelan_baru}:
            # Simpan setelan + nama ke SQLite (lewat db.py).
            db.simpan_setelan_studi(**setelan_baru)
            db.simpan_profil(nama, profil["prodi"], profil["target_ipk"],
                             fakultas=profil.get("fakultas", ""))
            bersihkan_cache()
            st.rerun()

    # Muat ulang supaya perubahan langsung dipakai.
    profil = db.ambil_profil()
    setelan = db.ambil_setelan_studi()
    ringkas = setelan["mode_tampilan"] == "Ringkas"

    if profil["nama"]:
        st.markdown(f"**Halo, {profil['nama']}!**")
    if profil.get("fakultas") or profil["prodi"]:
        bagian = [x for x in (profil.get("fakultas"), profil["prodi"]) if x]
        st.caption(f"Program studi: {' · '.join(bagian)}")

    # ------------------------------------------------------------------
    # Hitung semua metrik lewat calc.py
    # ------------------------------------------------------------------
    target_ipk = float(profil["target_ipk"] or 0)
    m = calc.metrik_dashboard(data_semester, skala, target_ipk,
                              calc.SKS_SEMESTER_DEPAN_DEFAULT,
                              calc.BATAS_SKS_SEMESTER_DEFAULT)

    # ------------------------------------------------------------------
    # 2) Metrik utama — 2 baris × 4 kolom
    # ------------------------------------------------------------------
    if tampil_metrik or ringkas:
        st.subheader("Metrik utama")

        def angka(nilai):
            return calc.format_angka(nilai, 2)

        # Baris 1
        b1 = st.columns(4)
        with b1[0]:
            _kartu_metrik("IP semester aktif", angka(m["ip_semester"]))
        with b1[1]:
            _kartu_metrik("IPK kumulatif", angka(m["ipk"]))
        with b1[2]:
            _kartu_metrik("Total SKS lulus", f"{m['sks_lulus']:g}")
        with b1[3]:
            _kartu_metrik("Target IPK", angka(target_ipk))

        # Baris 2
        b2 = st.columns(4)
        with b2[0]:
            _kartu_metrik("IP dibutuhkan semester depan",
                          angka(m["ip_dibutuhkan"]))
        with b2[1]:
            _kartu_metrik("IPK maksimum semester depan",
                          angka(m["ipk_maksimum"]))
        with b2[2]:
            sel = m["selisih_ipk"]
            if sel is None:
                _kartu_metrik("Selisih IPK terhadap target", "-")
            elif sel >= 0:
                _kartu_metrik("Selisih IPK terhadap target", f"{sel:+.2f}",
                              delta="di atas target", delta_color="normal")
            else:
                _kartu_metrik("Selisih IPK terhadap target", f"{sel:+.2f}",
                              delta="di bawah target", delta_color="inverse")
        with b2[3]:
            _kartu_metrik("Prediksi predikat", m["predikat"])

        # Keterangan singkat bila ada pembagian nol / data belum cukup.
        if m["ip_semester"] is None:
            st.caption("IP semester aktif belum bisa dihitung (belum ada nilai).")
        if m["ipk"] is None:
            st.caption("IPK belum bisa dihitung (belum ada nilai).")
        if m["ip_dibutuhkan"] is None:
            st.caption(m["pesan_ip"])

    if ringkas:
        teks_ringkas = calc.buat_ringkasan_teks(
            profil, data_semester, pengaturan["skala"], setelan["target_sks"])
        st.download_button(
            "⬇️ Unduh ringkasan (teks)",
            data=teks_ringkas.encode("utf-8"),
            file_name="ringkasan_studi.txt",
            mime="text/plain",
        )
        return  # Mode Ringkas: hanya metrik utama (unduhan tetap tersedia).

    # ------------------------------------------------------------------
    # 3) Catatan Otomatis
    # ------------------------------------------------------------------
    if tampil_catatan:
        st.subheader("Catatan Otomatis")
        for kalimat in calc.catatan_otomatis(
                data_semester, skala, target_ipk,
                calc.SKS_SEMESTER_DEPAN_DEFAULT,
                calc.BATAS_SKS_SEMESTER_DEFAULT):
            st.markdown(f"- {kalimat}")

    # ------------------------------------------------------------------
    # 4) Progres Studi
    # ------------------------------------------------------------------
    if tampil_progres:
        st.subheader("Progres Studi")
        progres = calc.progres_studi(m["sks_lulus"], setelan["target_sks"])
        if progres["persen"] is None:
            st.info(progres["pesan"])
        else:
            st.progress(min(1.0, max(0.0, progres["persen"] / 100.0)),
                        text=(f"{m['sks_lulus']:g} / "
                              f"{setelan['target_sks']:g} SKS lulus "
                              f"({progres['persen']:.0f}%)"))
            st.caption(f"Sisa {progres['sisa']:g} SKS menuju target kelulusan.")

    # ------------------------------------------------------------------
    # 5) Grafik Tren (Altair)
    # ------------------------------------------------------------------
    if tampil_tren:
        st.subheader("Grafik Tren")
        tren = calc.data_tren(data_semester, skala, target_ipk)
        if not tren:
            st.info("Belum ada data semester")
        else:
            df_tren = pd.DataFrame(tren)
            urutan = list(df_tren["semester"])
            sumbu_x = alt.X("semester:N", sort=urutan, title="Semester")
            sumbu_y = alt.Y("nilai:Q", scale=alt.Scale(domain=[0, 4]),
                            title="IP / IPK (0–4)")

            # Data panjang: IP (batang), IPK kumulatif (garis), target (putus-putus)
            baris = []
            for _, r in df_tren.iterrows():
                baris.append({"semester": r["semester"],
                              "seri": "IP semester", "nilai": r["ip"]})
                baris.append({"semester": r["semester"],
                              "seri": "IPK kumulatif", "nilai": r["ipk"]})
                baris.append({"semester": r["semester"],
                              "seri": "Target IPK", "nilai": r["target"]})
            df_grafik = pd.DataFrame(baris)

            batang = (
                alt.Chart(df_grafik[df_grafik["seri"] == "IP semester"])
                .mark_bar(color="#1e88e5", opacity=0.85)
                .encode(x=sumbu_x, y=sumbu_y,
                        tooltip=["semester", "seri", "nilai"])
            )
            garis_ipk = (
                alt.Chart(df_grafik[df_grafik["seri"] == "IPK kumulatif"])
                .mark_line(color="#0d5c9e", point=True, strokeWidth=2.5)
                .encode(x=sumbu_x, y=sumbu_y,
                        tooltip=["semester", "seri", "nilai"])
            )
            garis_target = (
                alt.Chart(df_grafik[df_grafik["seri"] == "Target IPK"])
                .mark_line(color="#e67e22", strokeDash=[6, 4], strokeWidth=2)
                .encode(x=sumbu_x, y=sumbu_y,
                        tooltip=["semester", "seri", "nilai"])
            )
            grafik = alt.layer(batang, garis_ipk, garis_target).properties(
                height=320)
            st.altair_chart(grafik, use_container_width=True)
            st.caption("Batang: IP per semester · Garis: IPK kumulatif · "
                       "Garis putus-putus: target IPK.")

    # ------------------------------------------------------------------
    # 6) Tombol unduh ringkasan teks
    # ------------------------------------------------------------------
    teks_ringkasan = calc.buat_ringkasan_teks(
        profil, data_semester, skala, setelan["target_sks"])
    st.download_button(
        "⬇️ Unduh ringkasan (teks)",
        data=teks_ringkasan.encode("utf-8"),
        file_name="ringkasan_studi.txt",
        mime="text/plain",
        type="primary",
    )


# ===========================================================================
# HALAMAN: KONTRAK BELAJAR (fitur unik)
# ===========================================================================
def hal_kontrak_belajar() -> None:
    st.title("🤝 Kontrak Belajar")
    st.caption("Kesepakatan studi bersama dosen wali: pilih mata kuliah dan "
               "target huruf, lalu minta dosen wali menyetujuinya lewat Meja "
               "Perwalian. Kemajuan dihitung dari nilai aktual.")
    skala = db.ambil_pengaturan()["skala"]
    data_semester = db.ambil_semua_data()
    if not data_semester:
        st.info("Belum ada data semester. Isi nilai dulu di menu IP Semester.")
        return
    daftar_mk = []
    for sm in data_semester:
        for mk in sm.get("mk", []):
            nama = mk.get("nama") or ""
            if nama:
                daftar_mk.append({"nama": nama, "semester": sm.get("nama", "-"),
                                  "nilai": mk.get("nilai") or "-"})
    if not daftar_mk:
        st.info("Belum ada mata kuliah. Tambahkan di menu IP Semester.")
        return
    opsi_pilihan = calc.huruf_terurut(skala)[::-1]
    df_kontrak = pd.DataFrame([
        {"Mata kuliah": m["nama"], "Semester": m["semester"],
         "Nilai sekarang": m["nilai"],
         "Target huruf": "A" if m["nilai"] == "-" else m["nilai"]}
        for m in daftar_mk]
    )
    df_edit = st.data_editor(
        df_kontrak, hide_index=True, width="stretch", key="kontrak_editor",
        column_config={
            "Target huruf": st.column_config.SelectboxColumn(
                "Target huruf", options=opsi_pilihan),
        },
        disabled=["Mata kuliah", "Semester", "Nilai sekarang"],
    )
    if st.button("💾 Simpan kontrak sebagai rencana", key="kontrak_simpan"):
        rencana = [{"nama": r["Mata kuliah"], "sks": 3,
                    "target_nilai": r["Target huruf"]}
                   for r in df_edit.to_dict("records")]
        db.ganti_rencana(rencana)
        flash("sukses", "Kontrak belajar tersimpan sebagai rencana studi.")
        st.rerun()

    # hitung kemajuan
    tercapai = 0
    sudah_dinilai = 0
    for r in df_edit.to_dict("records"):
        if r["Nilai sekarang"] != "-":
            sudah_dinilai += 1
            if calc.bobot_dari(r["Nilai sekarang"], skala) >= calc.bobot_dari(r["Target huruf"], skala):
                tercapai += 1
    c1, c2, c3 = st.columns(3)
    c1.metric("MK dalam kontrak", len(df_edit))
    c2.metric("Sudah dinilai", sudah_dinilai)
    c3.metric("Target tercapai", tercapai)
    st.caption("Status persetujuan dosen wali terlihat di menu Meja Perwalian "
               "setelah kamu menekan “Kirim ke dosen wali” di Skenario "
               "Semester Depan.")

    if st.button("📨 Kirim ke dosen wali (dari Skenario)", key="kontrak_ke_skenario"):
        st.switch_page(HALAMAN["📊 Skenario Semester Depan"])


# ===========================================================================
# HALAMAN: RENCANA STUDI (RENCANA SEMESTER DEPAN)
# ===========================================================================
def hal_rencana_studi() -> None:
    st.title("🗓️ Rencana Studi")
    st.caption("Susun rencana mata kuliah semester depan: SKS, target nilai, "
               "status beban, dan proyeksi IPK. Rencana ini yang dikirim ke "
               "dosen wali lewat Skenario Semester Depan.")

    pengaturan = db.ambil_pengaturan()
    skala = pengaturan["skala"]
    batas = db.ambil_batas_beban()
    semester_data = db.ambil_semua_data()
    rencana_tersimpan = db.ambil_rencana()
    opsi_pilihan = opsi_nilai(skala)

    def _ke_tabel(rows):
        hasil = []
        for r in rows:
            hasil.append({
                "Mata kuliah": r.get("nama_mk") or r.get("nama") or "",
                "SKS": int(r.get("sks") or 0),
                "Target nilai": r.get("target_nilai") or r.get("nilai") or "-",
            })
        return pd.DataFrame(hasil, columns=["Mata kuliah", "SKS", "Target nilai"])

    awal_df = _ke_tabel(rencana_tersimpan)
    if awal_df.empty:
        awal_df = pd.DataFrame([
            {"Mata kuliah": "", "SKS": 3, "Target nilai": "-"} for _ in range(3)
        ])

    df_edit = st.data_editor(
        awal_df, num_rows="dynamic", hide_index=True, width="stretch",
        key="rencana_editor",
        column_config={
            "Mata kuliah": st.column_config.TextColumn("Mata kuliah"),
            "SKS": st.column_config.NumberColumn("SKS", min_value=0,
                                                 max_value=12, step=1),
            "Target nilai": st.column_config.SelectboxColumn(
                "Target nilai", options=opsi_pilihan),
        },
    )

    daftar_baru = []
    for _, r in df_edit.fillna("").iterrows():
        nama = str(r.get("Mata kuliah") or "").strip()
        try:
            sks = int(float(r.get("SKS") or 0))
        except (TypeError, ValueError):
            sks = 0
        target = str(r.get("Target nilai") or "-").strip().upper()
        if not nama and sks == 0:
            continue
        daftar_baru.append({"nama": nama, "sks": sks, "target_nilai": target})

    c1, c2 = st.columns([1, 1])
    if c1.button("💾 Simpan rencana studi", type="primary", key="rencana_simpan"):
        db.ganti_rencana([{"nama": d["nama"], "sks": d["sks"],
                           "target_nilai": d["target_nilai"]}
                          for d in daftar_baru if d["nama"]])
        bersihkan_cache()
        flash("sukses", "Rencana studi tersimpan.")
        st.rerun()
    if c2.button("🧹 Kosongkan rencana", key="rencana_kosong"):
        db.kosongkan_rencana()
        bersihkan_cache()
        flash("sukses", "Rencana studi dikosongkan.")
        st.rerun()

    total_sks = sum(d["sks"] for d in daftar_baru if d["nama"])
    status = calc.status_beban_sks(total_sks, batas["batas_maks"],
                                   batas["batas_normal"])
    k1, k2, k3 = st.columns(3)
    k1.metric("Total SKS rencana", f"{total_sks:g}")
    k2.metric("Status beban", status["status"])
    k3.metric("Target IP rata-rata", calc.format_angka(
        sum(d["sks"] * (calc.bobot_dari(d["target_nilai"], skala) or 0)
            for d in daftar_baru if d["nama"]) / total_sks if total_sks else None))

    if status["status"] == "Melebihi batas":
        st.warning(f"Total {total_sks:g} SKS melebihi batas maksimum "
                   f"{batas['batas_maks']:g} SKS.")
    elif status["status"] == "Di atas normal":
        st.info(f"Total {total_sks:g} SKS di atas batas normal "
                f"({batas['batas_normal']:g}) — masih di bawah batas maksimum.")

    hasil = calc.hitung_whatif([{"Nama mata kuliah": d["nama"], "SKS": d["sks"],
                                 "Nilai awal": "-", "Nilai simulasi": d["target_nilai"]}
                                for d in daftar_baru if d["nama"]], skala)
    st.subheader("Proyeksi IP Semester Depan")
    st.metric("Perkiraan IP semester depan", calc.format_angka(hasil["ip_simulasi"]))

    # Proyeksi IPK multisemester
    proyeksi = calc.tabel_proyeksi_ipk(
        semester_data,
        [{"label": "Semester depan", "sks": total_sks,
          "ip": hasil["ip_simulasi"] or 0.0}] if total_sks else [],
        skala)
    st.subheader("Proyeksi IPK")
    if proyeksi:
        st.dataframe(pd.DataFrame(proyeksi), hide_index=True, width="stretch")
    st.caption("Rencana disimpan di SQLite (tabel rencana_semester) dan "
               "digunakan saat mengirim rencana ke dosen wali.")
    if st.button("📨 Ke Skenario Semester Depan (kirim ke dosen wali)",
                 key="rencana_ke_skenario"):
        st.switch_page(HALAMAN["📊 Skenario Semester Depan"])


# ===========================================================================
# HALAMAN: KEAMANAN AKUN (GANTI SANDI, NAMA, SESI, HAPUS AKUN)
# ===========================================================================
def hal_keamanan_akun() -> None:
    st.title("🔐 Keamanan Akun")
    st.caption("Ganti password, ubah nama tampilan, kelola sesi, atau hapus "
               "akun. Mode tamu tidak memiliki akun untuk dikelola.")

    if _peran_aktif == auth.PERAN_TAMU:
        ui_komponen.kartu_kosong(
            "Mode tamu tidak punya akun",
            "Kamu sedang memakai MyGPA tanpa akun. Daftar akun gratis untuk "
            "menyimpan data atas namamu, mengelola sesi, dan mengganti sandi.",
            langkah=["Keluar dari mode tamu.", "Buat akun Mahasiswa/Dosen.",
                     "Login dengan NIM/username dan sandi baru."],
            contoh="Formulir ganti password & daftar perangkat aktif.",
            tombol=[("🚪 Keluar ke halaman login", "akun_keluar_tamu",
                     lambda: st.session_state.update({"auth_mode": "masuk"}))],
        )
        if st.button("🚪 Keluar", key="akun_keluar"):
            st.session_state.pop("auth_pengguna", None)
            st.rerun()
        return

    pengguna = st.session_state.get("auth_pengguna") or {}
    st.markdown(f"**Akun:** {pengguna.get('nama') or '-'} · "
                f"{auth.label_peran(pengguna.get('peran', ''))} · "
                f"`{pengguna.get('id', '-')}`")

    tab_ganti, tab_nama, tab_sesi, tab_hapus = st.tabs(
        ["🔑 Ganti Password", "🪪 Nama", "🖥️ Sesi", "🗑️ Hapus Akun"])

    with tab_ganti:
        st.subheader("Ganti password")
        with st.form("form_ganti_sandi"):
            lama = st.text_input("Password lama", type="password",
                                 key="akun_sandi_lama")
            baru = st.text_input("Password baru", type="password",
                                 key="akun_sandi_baru")
            ulang = st.text_input("Ulangi password baru", type="password",
                                  key="akun_sandi_ulang")
            kirim = st.form_submit_button("Simpan password baru",
                                          type="primary")
        if kirim:
            if not lama or not baru or not ulang:
                st.warning("Isi semua kolom dulu.")
            elif baru != ulang:
                st.error("Password baru dan ulangi tidak sama.")
            else:
                hasil = auth.ubah_password(pengguna.get("peran"),
                                           pengguna.get("id"), lama, baru)
                if hasil.get("ok"):
                    st.session_state["akun_pesan"] = hasil.get("pesan")
                    st.session_state["akun_kode_baru"] = hasil.get("kode_pemulihan")
                    st.rerun()
                else:
                    st.error(hasil.get("pesan", "Gagal mengganti password."))
        if st.session_state.get("akun_pesan"):
            st.success(st.session_state.pop("akun_pesan"))
        if st.session_state.get("akun_kode_baru"):
            st.warning("Simpan kode pemulihan baru ini (hanya tampil sekali):")
            st.code(st.session_state.pop("akun_kode_baru"))
            st.caption("Kode pemulihan baru menggantikan kode lama yang kamu "
                       "simpan sebelumnya.")

    with tab_nama:
        st.subheader("Nama tampilan")
        st.caption("Nama ini tampil di sidebar dan Beranda. NIM/username "
                   "tidak bisa diubah.")
        with st.form("form_ubah_nama"):
            nama_baru = st.text_input(
                "Nama", value=pengguna.get("nama", ""), key="akun_nama_baru")
            simpan_nama = st.form_submit_button("Simpan nama", type="primary")
        if simpan_nama:
            hasil = auth.ubah_nama_akun(pengguna.get("peran"),
                                        pengguna.get("id"), nama_baru)
            if hasil.get("ok"):
                pengguna["nama"] = hasil["akun"]["nama"]
                st.session_state["auth_pengguna"] = pengguna
                st.success("Nama berhasil diubah.")
                st.rerun()
            else:
                st.error(hasil.get("pesan", "Gagal mengubah nama."))

    with tab_sesi:
        st.subheader("Sesi aktif")
        st.caption("Sesi ini tersimpan 7 hari di cookie perangkat.")
        daftar_sesi = auth.daftar_sesi_akun(pengguna.get("peran"),
                                             pengguna.get("id"))
        if daftar_sesi:
            st.dataframe(pd.DataFrame(daftar_sesi), hide_index=True,
                         width="stretch")
        else:
            st.info("Tidak ada sesi aktif lain.")
        if st.button("🚪 Keluar semua perangkat", key="akun_keluar_semua"):
            auth.hapus_semua_sesi(pengguna.get("peran"), pengguna.get("id"))
            st.success("Semua sesi dihapus. Silakan login ulang.")
            st.session_state.pop("auth_pengguna", None)
            st.rerun()
        st.caption("Menghapus sesi akan mengeluarkanmu dari semua perangkat "
                   "yang masih login.")

    with tab_hapus:
        st.subheader("Hapus akun")
        st.warning("Akun yang dihapus tidak dapat dikembalikan. Data nilai "
                   "milikmu di database terpisah juga tetap tersimpan sampai "
                   "dibersihkan lewat halaman Data.")
        konfirm = st.text_input(
            'Ketik "HAPUS" untuk konfirmasi', key="akun_konfirm_hapus")
        if st.button("🗑️ Hapus akun saya", key="akun_hapus_btn",
                     disabled=konfirm.strip().upper() != "HAPUS"):
            hasil = auth.hapus_akun_sendiri(pengguna.get("peran"),
                                            pengguna.get("id"))
            if hasil.get("ok"):
                st.session_state.pop("auth_pengguna", None)
                st.success(hasil.get("pesan", "Akun dihapus."))
                st.rerun()
            else:
                st.error(hasil.get("pesan", "Gagal menghapus akun."))


# ===========================================================================
# HALAMAN: KHS & TRANSKRIP
# ===========================================================================
def hal_khs_transkrip() -> None:
    st.title("📜 KHS & Transkrip")
    st.caption("Kartu Hasil Studi per semester dan transkrip seluruh mata "
               "kuliah. Unduh sebagai CSV untuk dicetak atau dilampirkan.")
    skala = db.ambil_pengaturan()["skala"]
    data_semester = db.ambil_semua_data()
    profil = db.ambil_profil()
    if not data_semester or not any(s.get("mk") for s in data_semester):
        st.info("Belum ada data nilai. Isi dulu di menu IP Semester.")
        return
    cum = calc.ipk_kumulatif(data_semester, skala)
    st.write(f"**{profil.get('nama') or '-'}** · "
             f"{profil.get('prodi') or '-'} · IPK {calc.format_angka(cum['ipk'])}"
             f" · {cum['total_sks']:g} SKS")

    tab1, tab2 = st.tabs(["KHS per semester", "Transkrip lengkap"])
    rekap = {r["nama"]: r for r in calc.rekap_semester(data_semester, skala)}
    with tab1:
        pilihan_nama = [s["nama"] for s in data_semester]
        sem_pilih = st.selectbox("Pilih semester", pilihan_nama, key="khs_pilih")
        sem = next(s for s in data_semester if s["nama"] == sem_pilih)
        r = rekap.get(sem_pilih, {})
        c1, c2, c3 = st.columns(3)
        c1.metric("IP Semester", calc.format_angka(r.get("ip")))
        c2.metric("SKS", f"{r.get('sks', 0):g}")
        c3.metric("Jenis", "Antara" if sem.get("jenis") == "antara" else "Reguler")
        df_khs = pd.DataFrame([{
            "Semester": sem_pilih,
            "Mata Kuliah": mk.get("nama") or "-",
            "SKS": mk.get("sks", 0),
            "Nilai": mk.get("nilai") or "-",
        } for mk in sem.get("mk", [])])
        st.dataframe(df_khs, hide_index=True, width="stretch")
        st.download_button("⬇️ Unduh KHS semester ini (CSV)",
                           data=df_khs.to_csv(index=False).encode("utf-8"),
                           file_name=f"khs_{sem_pilih.replace(' ', '_')}.csv",
                           mime="text/csv", key="khs_unduh_csv")

    with tab2:
        baris = []
        for sem in data_semester:
            for mk in sem.get("mk", []):
                bobot = calc.bobot_dari(mk.get("nilai"), skala)
                baris.append({
                    "Semester": sem.get("nama", "-"),
                    "Mata Kuliah": mk.get("nama", "") or "-",
                    "SKS": mk.get("sks", 0),
                    "Nilai": mk.get("nilai") or "-",
                    "Bobot": bobot if bobot is not None else "-",
                    "Mutu": (float(mk.get("sks", 0)) * bobot
                             if bobot is not None else "-"),
                })
        df_trans = pd.DataFrame(baris)
        st.dataframe(df_trans, hide_index=True, width="stretch")
        st.download_button("⬇️ Unduh transkrip lengkap (CSV)",
                           data=df_trans.to_csv(index=False).encode("utf-8"),
                           file_name="transkrip_mygpa.csv", mime="text/csv",
                           key="transkrip_unduh_csv")
        st.caption("Nilai '-' belum dinilai. Mutu = bobot × SKS.")


# ===========================================================================
# HALAMAN: KESIAPAN BEASISWA
# ===========================================================================
BEASISWA_CONTOH = [
    {"nama": "KIP-Kuliah", "ipk_min": 3.00, "sks_min": 0, "semester_maks": 0,
     "catatan": "Syarat umum: aktif, IPK dan SKS minimum dapat berubah tiap tahun."},
    {"nama": "Beasiswa Prestasi Akademik", "ipk_min": 3.50, "sks_min": 12,
     "semester_maks": 8, "catatan": "Contoh skema; sesuaikan dengan aturan kampus."},
    {"nama": "Beasiswa Bank Indonesia", "ipk_min": 3.00, "sks_min": 0,
     "semester_maks": 6, "catatan": "Contoh skema."},
]


def hal_kesiapan_beasiswa() -> None:
    st.title("💰 Kesiapan Beasiswa")
    st.caption("Cek apakah kamu memenuhi syarat minimum beberapa skema "
               "beasiswa berdasarkan data nilai tersimpan. Skema ini contoh "
               "— sesuaikan dengan aturan kampus.")
    skala = db.ambil_pengaturan()["skala"]
    data_semester = db.ambil_semua_data()
    cum = calc.ipk_kumulatif(data_semester, skala)
    ipk = cum["ipk"]
    sks_lulus = calc.total_sks_lulus(data_semester, skala)
    semester_ditempuh = calc.jumlah_semester_ditempuh(data_semester)
    if ipk is None:
        st.info("Belum ada data nilai. Isi dulu di menu IP Semester.")
        return

    st.markdown(f"**IPK sekarang:** {calc.format_angka(ipk)} · "
                f"**SKS lulus:** {sks_lulus:g} · "
                f"**Semester ditempuh:** {semester_ditempuh}")
    baris = []
    for skema in BEASISWA_CONTOH:
        kurang = []
        if ipk < skema["ipk_min"]:
            kurang.append(f"IPK kurang {skema['ipk_min'] - ipk:.2f}")
        if sks_lulus < skema["sks_min"]:
            kurang.append(f"SKS kurang {skema['sks_min'] - sks_lulus}")
        if skema["semester_maks"] and semester_ditempuh > skema["semester_maks"]:
            kurang.append(f"semester sudah {semester_ditempuh} "
                          f"(maks {skema['semester_maks']})")
        baris.append({
            "Beasiswa": skema["nama"],
            "IPK min": skema["ipk_min"],
            "SKS min": skema["sks_min"],
            "Status": "Memenuhi" if not kurang else "Belum",
            "Kekurangan": "; ".join(kurang) if kurang else "-",
            "Catatan": skema["catatan"],
        })
    st.dataframe(pd.DataFrame(baris), hide_index=True, width="stretch")
    st.caption("Kepercayaan: aplikasi hanya membaca data milikmu; tidak "
               "mengirim data ke pihak luar.")


# ===========================================================================
# HALAMAN: KARTU TERBANG & PETA PANAS PRIBADI
# ===========================================================================
def hal_kartu_terbang() -> None:
    st.title("🎫 Kartu Terbang (Boarding Pass)")
    st.caption("Ringkasan studi bergaya boarding pass yang bisa diunduh "
               "sebagai HTML lalu dicetak/dibagikan tanpa memuat NIM lengkap.")
    skala = db.ambil_pengaturan()["skala"]
    data_semester = db.ambil_semua_data()
    profil = db.ambil_profil()
    cum = calc.ipk_kumulatif(data_semester, skala)
    if cum["ipk"] is None:
        st.info("Belum ada data nilai untuk membuat kartu.")
        return
    ipk = cum["ipk"]
    predikat = calc.predikat_dari_ipk(ipk)
    target = float(profil.get("target_ipk") or 0)
    nama = profil.get("nama") or "Mahasiswa"
    prodi = profil.get("prodi") or "-"
    html = f"""<!doctype html><html lang="id"><head><meta charset="utf-8">
<title>Kartu Terbang MyGPA</title>
<style>
body{{font-family:Segoe UI,Arial,sans-serif;background:#eef6ff;padding:24px}}
.card{{max-width:760px;margin:auto;background:linear-gradient(135deg,#0b4f8a,#1f7ae0);
border-radius:18px;color:white;padding:26px;box-shadow:0 16px 32px rgba(0,0,0,.15)}}
.row{{display:flex;justify-content:space-between;margin-top:14px}}
.big{{font-size:42px;font-weight:800;margin:0}} .label{{font-size:12px;opacity:.8}}
.code{{font-family:monospace;background:rgba(255,255,255,.15);padding:8px 14px;border-radius:8px}}
</style></head><body>
<div class="card">
 <div style="display:flex;justify-content:space-between;align-items:center">
  <h2 style="margin:0">MyGPA · Boarding Pass Akademik</h2>
  <span class="code">GATE {predikat}</span>
 </div>
 <div class="row"><div><div class="label">NAMA</div><div>{nama}</div></div>
 <div><div class="label">PRODI</div><div>{prodi}</div></div>
 <div><div class="label">TUJUAN</div><div>LULUS</div></div></div>
 <div class="row">
  <div><div class="label">IPK</div><div class="big">{calc.format_angka(ipk)}</div></div>
  <div><div class="label">TARGET IPK</div><div class="big">{calc.format_angka(target)}</div></div>
  <div><div class="label">SKS</div><div class="big">{cum['total_sks']:g}</div></div>
 </div>
 <div class="row"><div><div class="label">PREDIKAT</div><div>{predikat}</div></div>
 <div><div class="label">DIBUAT</div><div>{__import__('datetime').datetime.now().strftime('%d %b %Y')}</div></div></div>
</div></body></html>"""
    st.download_button("⬇️ Unduh Kartu Terbang (HTML)", data=html.encode("utf-8"),
                       file_name="kartu_terbang_mygpa.html", mime="text/html",
                       key="kartu_unduh")
    st.caption("Buka file HTML di browser lalu tekan Ctrl+P untuk mencetak.")


def hal_peta_panas_pribadi() -> None:
    st.title("🌡️ Peta Panas Pribadi")
    st.caption("Suhu belajarmu: kisi mata kuliah × semester dengan warna "
               "nilai. Klik legenda untuk melihat rentang nilainya.")
    skala = db.ambil_pengaturan()["skala"]
    data_semester = db.ambil_semua_data()
    baris = []
    for sm in data_semester:
        for mk in sm.get("mk", []):
            nilai = str(mk.get("nilai") or "-")
            bobot = calc.bobot_dari(nilai, skala)
            if bobot is None:
                continue
            baris.append({"Mata Kuliah": mk.get("nama") or "-",
                          "Semester": sm.get("nama", "-"),
                          "Nilai": nilai, "Bobot": bobot})
    if not baris:
        st.info("Belum ada nilai untuk peta panas.")
        return
    df = pd.DataFrame(baris)
    peta = (alt.Chart(df).mark_rect().encode(
        x=alt.X("Semester:N", title="Semester"),
        y=alt.Y("Mata Kuliah:N", title="Mata kuliah"),
        color=alt.Color("Bobot:Q", scale=alt.Scale(domain=[0, 4],
                                                    range=["#fee2e2", "#fef9c3", "#bbf7d0", "#2563eb"]),
                        legend=alt.Legend(title="Bobot nilai (0–4)")),
        tooltip=["Mata Kuliah", "Semester", "Nilai", "Bobot"],
    ).properties(height=max(260, 26 * len(df["Mata Kuliah"].unique()))))
    st.altair_chart(peta, use_container_width=True)
    st.caption("Warna biru = nilai tinggi; merah = nilai rendah. Geser kursor "
               "untuk melihat detail tiap kotak.")


# ===========================================================================
# NAVIGASI UTAMA
# ===========================================================================
# Halaman "segera hadir" untuk menu yang belum dibuat.
def _halaman_segera(judul: str) -> None:
    st.title(judul)
    st.info("Segera hadir")


def _tabel_whatif_awal() -> pd.DataFrame:
    """Tabel awal Simulasi What-if: 3 baris kosong dengan nama placeholder."""
    return pd.DataFrame([
        {calc.KOLOM_WHATIF_NAMA: "", calc.KOLOM_WHATIF_SKS: None,
         calc.KOLOM_WHATIF_AWAL: calc.NILAI_KOSONG,
         calc.KOLOM_WHATIF_SIMULASI: calc.NILAI_KOSONG}
        for _ in range(3)
    ])


def hal_simulasi() -> None:
    st.title("🧪 Simulasi What-if")
    st.caption("Isi mata kuliah sendiri untuk mencoba berbagai nilai. Data ini "
               "tidak disimpan ke database.")

    # Skala nilai diambil dari Pengaturan yang tersimpan di SQLite (db.py).
    skala = db.ambil_pengaturan()["skala"]
    opsi = opsi_nilai(skala)  # "-", A, AB, B, BC, C, D, E

    # Tabel disimpan di session_state (bukan SQLite) agar tidak hilang saat
    # pengguna berpindah menu.
    kunci_tabel = "whatif_tabel"
    kunci_editor = "whatif_editor"
    if kunci_tabel not in st.session_state:
        st.session_state[kunci_tabel] = _tabel_whatif_awal()
    if kunci_editor not in st.session_state:
        st.session_state[kunci_editor] = 0

    df_awal = st.session_state[kunci_tabel]
    df_edit = st.data_editor(
        df_awal,
        num_rows="dynamic",
        hide_index=True,
        width="stretch",
        key=f"whatif_data_editor_{st.session_state[kunci_editor]}",
        column_config={
            calc.KOLOM_WHATIF_NAMA: st.column_config.TextColumn(
                "Nama mata kuliah"),
            calc.KOLOM_WHATIF_SKS: st.column_config.NumberColumn(
                "SKS", min_value=1, max_value=6, step=1),
            calc.KOLOM_WHATIF_AWAL: st.column_config.SelectboxColumn(
                "Nilai awal", options=opsi),
            calc.KOLOM_WHATIF_SIMULASI: st.column_config.SelectboxColumn(
                "Nilai simulasi", options=opsi),
        },
    )
    # Simpan isi tabel terbaru ke session_state (tidak ke SQLite).
    if isinstance(df_edit, pd.DataFrame):
        st.session_state[kunci_tabel] = df_edit.copy()

    # Tombol kembalikan tabel ke kondisi awal dan muat dari semester aktif.
    kol_whatif = st.columns(2)
    if kol_whatif[0].button("🧹 Kosongkan tabel", key="whatif_kosong"):
        st.session_state[kunci_tabel] = _tabel_whatif_awal()
        st.session_state[kunci_editor] += 1
        st.rerun()
    if kol_whatif[1].button("📥 Muat dari semester aktif",
                            key="whatif_muat_semester"):
        data_semua = db.ambil_semua_data()
        if data_semua:
            aktif_mk = (data_semua[-1].get("mk") or [])
            if aktif_mk:
                st.session_state[kunci_tabel] = pd.DataFrame([
                    {calc.KOLOM_WHATIF_NAMA: m.get("nama", ""),
                     calc.KOLOM_WHATIF_SKS: m.get("sks", 0),
                     calc.KOLOM_WHATIF_AWAL: m.get("nilai", "-") or "-",
                     calc.KOLOM_WHATIF_SIMULASI: m.get("nilai", "-") or "-"}
                    for m in aktif_mk
                ])
                st.session_state[kunci_editor] += 1
                st.rerun()
            else:
                st.info("Semester aktif belum punya mata kuliah.")
        else:
            st.info("Belum ada semester.")

    # Hasil simulasi (semua perhitungan lewat calc.py).
    baris = st.session_state[kunci_tabel].to_dict("records")
    hasil = calc.hitung_whatif(baris, skala)
    k1, k2, k3 = st.columns(3)
    if hasil["ip_awal"] is None and hasil["ip_simulasi"] is None:
        k1.metric("IP awal", "-")
        k2.metric("IP simulasi", "-")
        k3.metric("Perubahan", "-")
        st.caption(hasil["pesan"])
    else:
        k1.metric("IP awal",
                  calc.format_angka(hasil["ip_awal"], 2)
                  if hasil["ip_awal"] is not None else "-")
        k2.metric("IP simulasi",
                  calc.format_angka(hasil["ip_simulasi"], 2)
                  if hasil["ip_simulasi"] is not None else "-")
        k3.metric("Perubahan", calc.format_perubahan(hasil["perubahan"], 2))
        if hasil["pesan"]:
            st.caption(hasil["pesan"])

    st.caption("Nilai huruf dan bobotnya mengikuti Pengaturan yang tersimpan. "
               "Data simulasi tidak disimpan ke database.")


def _panel_kirim_rencana_ke_dosen(dosen_page_mod, calc_mod, db_mod,
                                  perwalian_mod, skala, sks_depan,
                                  ip_skenario) -> None:
    """Panel 'Kirim ke dosen wali' di halaman Skenario Semester Depan."""
    if _peran_aktif != auth.PERAN_MAHASISWA or not _id_aktif:
        return
    kelas_aktif = perwalian_mod.kelas_aktif_mahasiswa(_id_aktif)
    st.divider()
    st.subheader("Kirim ke dosen wali")
    if not kelas_aktif:
        st.info(
            "Fitur ini aktif setelah kamu bergabung ke kelas bimbingan. "
            "Buka menu Kelas Bimbingan untuk memasukkan kode kelas dari "
            "dosen wali. Saat ini kamu belum berstatus aktif di kelas mana "
            "pun.")
        if st.button("Buka Kelas Bimbingan", key="skn_ke_kelas_bimbingan",
                     type="secondary"):
            st.switch_page(HALAMAN["🏫 Kelas Bimbingan"])
        return

    daftar = db_mod.ambil_semua_data()
    cum = calc_mod.ipk_kumulatif(daftar, skala)
    ipk_proyeksi = None
    if ip_skenario is not None and cum["ipk"] is not None:
        ipk_proyeksi = calc_mod.ipk_setelah_semester_depan(
            cum["ipk"], cum["total_sks"], sks_depan, ip_skenario)
    ipk_terpakai = (ip_skenario if ip_skenario is not None
                    else (3.50 if cum["ipk"] is not None else None))
    # pratinjau daftar MK yang akan dilihat dosen

    # Rencana mata kuliah semester depan diambil dari menu Target Saya
    # (tabel rencana_semester) bila sudah diisi; kalau kosong, pakai baris
    # sederhana berisi SKS semester depan.
    rencana_tersimpan = db_mod.ambil_rencana()
    daftar_mk = []
    if rencana_tersimpan:
        for item in rencana_tersimpan:
            daftar_mk.append({
                "nama": item.get("nama_mk") or item.get("nama") or "",
                "sks": item.get("sks") or 0,
                "nilai_target": item.get("target_nilai")
                or item.get("nilai") or "",
            })
    target_ip = float(ipk_terpakai) if ipk_terpakai is not None else None
    sks_total = (sum(float(m["sks"] or 0) for m in daftar_mk)
                 if daftar_mk else float(sks_depan))

    pilihan_kelas = {
        f"{k['nama']} · dosen {k['nama_dosen']}": k for k in kelas_aktif
    }
    label_kelas = st.selectbox("Kirim ke kelas", list(pilihan_kelas.keys()),
                               key="skn_kelas_tujuan")
    kelas_tujuan = pilihan_kelas[label_kelas]
    catatan = st.text_area(
        "Catatan untuk dosen wali (opsional)", key="skn_catatan_dosen",
        placeholder="Contoh: saya berencana mengambil 20 SKS dan target IP "
                    "3,50 semester depan.")
    if daftar_mk:
        st.caption("Mata kuliah dalam rencana yang akan dikirim:")
        st.dataframe(pd.DataFrame([{
            "Mata kuliah": m["nama"], "SKS": m["sks"],
            "Target nilai": m["nilai_target"] or "-"
        } for m in daftar_mk]), hide_index=True, width="stretch")
    else:
        st.caption("Belum ada daftar mata kuliah di Rencana Studi. Isi dulu "
                   "halaman Rencana Studi agar dosen wali melihat detail.")
    if st.button("📨 Kirim ke dosen wali", key="skn_kirim_rencana",
                 type="primary"):
        kirim = perwalian_mod.kirim_rencana(
            _id_aktif, kelas_tujuan["id"], daftar_mk, sks_total, target_ip,
            catatan, ipk_sekarang=cum["ipk"],
            sks_sekarang=cum["total_sks"], ipk_proyeksi=ipk_proyeksi)
        if kirim.get("ok"):
            flash("sukses", "Rencana terkirim ke dosen wali. Lihat status "
                            "dan balasannya di menu Meja Perwalian.")
            st.rerun()
        else:
            st.error(kirim.get("pesan", "Gagal mengirim rencana."))

    terbaru = perwalian_mod.kiriman_terbaru_mahasiswa(_id_aktif)
    if terbaru:
        st.markdown(
            f"**Status kiriman terakhir:** {terbaru.get('label_status')} · "
            f"{terbaru.get('waktu_tampil')} · kelas "
            f"**{terbaru.get('kelas_nama')}** (dosen "
            f"{terbaru.get('nama_dosen')})")
        if terbaru.get("komentar_dosen"):
            st.info(f"Balasan dosen: {terbaru['komentar_dosen']}")
    st.caption("Kiriman disimpan bertanggal dan hanya terlihat oleh dosen "
               "wali kelas tujuan. Kamu bisa melihat semuanya di menu "
               "**Meja Perwalian**.")


def hal_skenario() -> None:
    """Halaman Skenario Semester Depan."""
    st.title("📊 Skenario Semester Depan")
    st.caption("IPK dan total SKS saat ini diambil dari data tersimpan. Hasil "
               "ini hanya simulasi.")

    # Ambil data dari SQLite lewat db.py (tidak query langsung di sini).
    skala = db.ambil_pengaturan()["skala"]
    cum = calc.ipk_kumulatif(db.ambil_semua_data(), skala)

    # Ringkasan data saat ini (hanya baca, tidak bisa diubah di sini).
    st.subheader("Data saat ini")
    k1, k2 = st.columns(2)
    k1.metric("IPK kumulatif sekarang", calc.format_angka(cum["ipk"], 2))
    k2.metric("Total SKS yang sudah dinilai", f"{cum['total_sks']:g}")

    if cum["ipk"] is None or cum["total_sks"] <= 0:
        st.info("Belum ada data nilai")
        _panel_kirim_rencana_ke_dosen(dosen_page, calc, db, perwalian, skala,
                                      20, None)
        return

    st.subheader("Atur skenario")
    c1, c2 = st.columns(2)
    sks_depan = c1.number_input("SKS semester depan", min_value=1, max_value=30,
                                value=20, step=1, key="skn_sks_depan")
    ip_teks = c2.text_input("IP skenario sendiri (0.00–4.00)", value="",
                            placeholder="mis. 3,80 atau 3.80",
                            key="skn_ip_sendiri")
    ip_sendiri = calc.parse_angka_desimal(ip_teks, default=0.0)
    # Batasi ke rentang 0.00–4.00 sesuai ketentuan.
    if ip_teks.strip() == "":
        ip_skenario = None
    else:
        ip_skenario = max(0.0, min(4.0, ip_sendiri))
        if ip_sendiri > 4.0 or ip_sendiri < 0.0:
            st.warning("IP skenario dibatasi ke rentang 0.00–4.00.")

    hasil = calc.tabel_skenario_semester_depan(
        cum["ipk"], cum["total_sks"], sks_depan, ip_skenario)

    st.subheader("Tabel skenario")
    if not hasil["bisa"]:
        st.warning(hasil["pesan"])
        return

    df = pd.DataFrame([{
        "Jika IP semester depan": calc.format_ip_dua_desimal(b["ip"]),
        "IPK menjadi": b["ipk_2"],
    } for b in hasil["baris"]])
    st.dataframe(df, hide_index=True, width="stretch")
    st.caption("Baris 3.00, 3.50, dan 4.00 selalu ditampilkan; baris terakhir "
               "memakai IP skenario yang kamu isi. Semua angka 2 desimal. "
               "Data skenario tidak disimpan ke database.")

    # Batas beban SKS & IP minimum agar target tercapai
    batas = db.ambil_batas_beban()
    status_beban = calc.status_beban_sks(sks_depan, batas["batas_maks"],
                                         batas["batas_normal"])
    if status_beban["status"] == "Melebihi batas":
        st.warning(f"⚠️ {sks_depan:g} SKS melebihi batas maksimum "
                   f"{batas['batas_maks']:g} SKS per semester.")
    target_ipk = float(db.ambil_profil().get("target_ipk") or 0)
    if target_ipk > 0:
        ip_min = None
        for kandidat in [x / 100 for x in range(400, -1, -1)]:
            if (ipk_set := calc.ipk_setelah_semester_depan(
                    cum["ipk"], cum["total_sks"], sks_depan, kandidat)) is not None \
                    and ipk_set >= target_ipk:
                ip_min = kandidat
                break
        if ip_min is None:
            st.info(f"IPK {target_ipk:.2f} tidak tercapai dengan {sks_depan:g} "
                    "SKS semester depan.")
        else:
            st.metric(f"IP minimum agar IPK ≥ {target_ipk:.2f}",
                      f"{ip_min:.2f}")

    _panel_kirim_rencana_ke_dosen(dosen_page, calc, db, perwalian, skala,
                                  sks_depan, ip_skenario)


def hal_ulang_nilai() -> None:
    st.title("🔁 Simulasi Ulang Nilai")
    st.caption("Pilih mata kuliah dari data tersimpan, lalu pilih nilai "
               "barunya. Hasil ini hanya simulasi dan tidak mengubah data.")
    skala = db.ambil_pengaturan()["skala"]
    data_semester = db.ambil_semua_data()
    opsi = opsi_nilai(skala, dengan_kosong=False)

    # peta MK unik (nama tampil + semester terakhir)
    mk_map = {}
    for sm in data_semester:
        for mk in sm.get("mk", []):
            nm = calc.normalisasi_nama(mk.get("nama"))
            if not nm:
                continue
            mk_map[nm] = (mk.get("nama"), sm.get("nama", ""), mk.get("nilai"))
    if not mk_map:
        st.info("Belum ada mata kuliah di data. Isi nilai dulu di menu "
                "IP Semester.")
        return
    label_map = {f"{v[0]} — {v[1]} (nilai {v[2]})": k
                 for k, v in sorted(mk_map.items())}
    pilih = st.selectbox("Mata kuliah", list(label_map.keys()),
                         key="ulang_pilih_mk")
    nama_mk = mk_map[label_map[pilih]][0]
    c1, c2 = st.columns(2)
    nilai_baru = c1.selectbox("Nilai baru", opsi, key="ulang_nilai_baru")
    target_ipk = float(db.ambil_profil().get("target_ipk") or 0)
    st.caption("Simulasi memakai nilai percobaan terakhir; nilai lama tidak "
               "diubah.")

    hasil = calc.ipk_jika_diulang(data_semester, nama_mk, nilai_baru, skala)
    if not hasil["ditemukan"]:
        st.warning(hasil["pesan"])
        if hasil["ipk_sekarang"] is not None:
            st.metric("IPK sekarang", calc.format_angka(hasil["ipk_sekarang"], 2))
    else:
        k1, k2, k3 = st.columns(3)
        k1.metric("IPK sekarang", calc.format_angka(hasil["ipk_sekarang"], 2))
        k2.metric("IPK jika diulang", calc.format_angka(hasil["ipk_diulang"], 2))
        selisih = (hasil["ipk_diulang"] - hasil["ipk_sekarang"]
                   if hasil["ipk_sekarang"] is not None else None)
        k3.metric("Perubahan", (f"{selisih:+.2f}" if selisih is not None else "-"))
        pred_sebelum = calc.predikat_dari_ipk(hasil["ipk_sekarang"])
        pred_sesudah = calc.predikat_dari_ipk(hasil["ipk_diulang"])
        st.caption(f"Predikat: {pred_sebelum} → {pred_sesudah}" +
                   (f" · target IPK {target_ipk:.2f}" if target_ipk else ""))
        if hasil["jumlah_kemunculan"] > 1:
            st.caption(f"Mata kuliah ini muncul {hasil['jumlah_kemunculan']} kali "
                       f"di data; yang dipakai adalah percobaan terakhir "
                       f"({hasil['semester_terakhir']}, nilai lama "
                       f"{hasil.get('nilai_lama') or '-'}). Data tidak diubah.")
        st.caption("Catatan aturan kampus: aplikasi memakai aturan percobaan "
                   "terakhir (nilai baru menggantikan nilai lama).")


def _simpan_kembali_ke_ip(data_semester: list[dict], nama_mk: str,
                          nilai_baru: str) -> None:
    """Mengembalikan daftar (semester_id, mk_id) untuk MK tertentu."""
    hasil = []
    for sm in data_semester:
        for mk in sm.get("mk", []):
            if calc.normalisasi_nama(mk.get("nama")) == calc.normalisasi_nama(nama_mk):
                hasil.append((sm.get("id"), mk.get("id")))
    return hasil


def _input_desimal_persen(label: str, nilai_awal, kunci: str):
    """Input angka desimal 0.00–4.00 yang menerima titik maupun koma.

    Memakai text_input + calc.parse_angka_desimal agar pengguna bisa mengetik
    "3,50" ataupun "3.50" (number_input bisa menolak koma).
    """
    teks_awal = "" if nilai_awal is None else f"{float(nilai_awal):.2f}"
    teks = st.text_input(label, value=teks_awal, key=kunci,
                         placeholder="mis. 3,50 atau 3.50")
    if teks.strip() == "":
        return None
    angka = calc.parse_angka_desimal(teks, default=0.0)
    angka = max(0.0, min(4.0, angka))
    return angka


def hal_target() -> None:
    """Halaman Target Saya — target IP, IPK, predikat, dan perkiraan semester."""
    st.title("🎯 Target Saya")
    st.caption("Pantau target IP dan IPK, lihat syarat predikat, dan perkirakan "
               "berapa semester lagi dibutuhkan. Semua angka dihitung dari data "
               "nilai yang tersimpan.")

    # Semua data, skala, dan syarat predikat diambil lewat db.py.
    skala = db.ambil_pengaturan()["skala"]
    data_semester = db.ambil_semua_data()
    setelan = db.ambil_setelan_studi()
    profil = db.ambil_profil()
    target_db = db.ambil_target()
    batas = db.ambil_batas_beban()
    batas_maks = float(batas["batas_maks"])
    batas_normal = float(batas["batas_normal"])

    cum = calc.ipk_kumulatif(data_semester, skala)
    ipk_kini = cum["ipk"]
    total_sks = cum["total_sks"]
    total_mutu = cum["total_mutu"]

    # Semester aktif = semester terakhir di data; beban SKS-nya dihitung.
    aktif = data_semester[-1] if data_semester else {"nama": "", "mk": []}
    mk_aktif = aktif.get("mk", []) or []
    ip_aktif = calc.ip_semester(mk_aktif, skala)["ip"]
    semester_ditempuh = calc.jumlah_semester_ditempuh(data_semester)

    # Nilai target tersimpan (dari Pengaturan) atau default tampilan.
    target_ip_awal = target_db["target_ip"]
    target_ipk_awal = target_db["target_ipk"] if target_db["target_ipk"] is not None else profil["target_ipk"]
    target_predikat = target_db["target_predikat"] or ""
    target_sem_awal = target_db["target_semester"]
    syarat_predikat = target_db["syarat_predikat"] or db.SYARAT_PREDIKAT_DEFAULT

    # Pisahkan lima bagian ke dalam tab (sesuai permintaan).
    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "Ringkasan Target", "Target IP Semester", "Target IPK dan Maksimum",
        "Syarat Predikat dan Kelulusan", "Perkiraan Jangka Panjang",
    ])

    # ------------------------------------------------------------------
    # 1) Ringkasan Target
    # ------------------------------------------------------------------
    with tab1:
        st.subheader("Ringkasan Target")
        st.caption("Progres tiap target. Persentase dibatasi 0–100%.")

        # Target IP semester aktif
        target_ip = target_ip_awal
        if target_ip is None:
            st.markdown("**Target IP semester aktif**")
            st.info("Belum ditentukan")
        else:
            persen = calc.persen_progres(ip_aktif, target_ip)
            sekarang = calc.format_angka(ip_aktif, 2) if ip_aktif is not None else "-"
            st.markdown(f"**Target IP semester aktif** — {sekarang} / "
                        f"{calc.format_angka(target_ip, 2)}")
            st.progress(min(1.0, max(0.0, (persen or 0) / 100.0)),
                        text=f"{sekarang} / {calc.format_angka(target_ip, 2)} · "
                             f"{persen:.0f}%")

        # Target IPK
        if target_ipk_awal is None or float(target_ipk_awal) <= 0:
            st.markdown("**Target IPK**")
            st.info("Belum ditentukan")
        else:
            persen = calc.persen_progres(ipk_kini, target_ipk_awal)
            sekarang = calc.format_angka(ipk_kini, 2) if ipk_kini is not None else "-"
            st.markdown(f"**Target IPK** — {sekarang} / "
                        f"{calc.format_angka(target_ipk_awal, 2)}")
            st.progress(min(1.0, max(0.0, (persen or 0) / 100.0)),
                        text=f"{sekarang} / {calc.format_angka(target_ipk_awal, 2)} · "
                             f"{persen:.0f}%")

        # Progres semester lulus
        if target_sem_awal is None or int(target_sem_awal) <= 0:
            st.markdown("**Target semester lulus**")
            st.info("Belum ditentukan")
        else:
            persen = calc.persen_progres(semester_ditempuh, target_sem_awal)
            st.markdown(f"**Target semester lulus** — {semester_ditempuh} / "
                        f"{int(target_sem_awal)} semester")
            st.progress(min(1.0, max(0.0, (persen or 0) / 100.0)),
                        text=f"{semester_ditempuh} / {int(target_sem_awal)} semester · "
                             f"{persen:.0f}%")
        st.caption("Atur target IP, IPK, predikat, dan semester lulus di tab "
                   "Target IP Semester / Target IPK dan Maksimum / Syarat Predikat.")

        # Simpan target dari tab-tab lain (dilakukan di bawah setelah input).

    # ------------------------------------------------------------------
    # 2) Target IP Semester
    # ------------------------------------------------------------------
    with tab2:
        st.subheader("Target IP Semester")
        target_ip_baru = _input_desimal_persen(
            "Target IP semester ini (0.00–4.00)", target_ip_awal, "tgt_ip_teks")
        if target_ip_baru != target_ip_awal:
            db.simpan_target(target_ip_baru, target_db["target_ipk"],
                             target_predikat, target_sem_awal)
            bersihkan_cache()

        target_dipakai = target_ip_baru if target_ip_baru is not None else 3.5
        hasil_ip = calc.ip_dibutuhkan_sisa(mk_aktif, skala, target_dipakai)
        if hasil_ip["dibutuhkan"] is None:
            st.info(hasil_ip["pesan"])
        else:
            st.metric("IP yang dibutuhkan rata-rata dari mata kuliah yang belum dinilai",
                      calc.format_angka(hasil_ip["dibutuhkan"], 2))
            st.caption(f"SKS belum dinilai: {hasil_ip['sks_belum']:g} SKS")
            if hasil_ip["huruf_setara"] != calc.NILAI_KOSONG:
                st.caption(f"Saran huruf setara (skala Pengaturan): "
                           f"**{hasil_ip['huruf_setara']}**")
            if hasil_ip["pesan"]:
                st.caption(hasil_ip["pesan"])
        st.caption("Nilai '-' di menu IP Semester dianggap belum dinilai. "
                   "Gunakan titik atau koma untuk angka desimal.")

    # ------------------------------------------------------------------
    # 3) Target IPK dan Maksimum
    # ------------------------------------------------------------------
    with tab3:
        st.subheader("Target IPK dan Maksimum")
        c1, c2 = st.columns(2)
        with c1:
            target_ipk_baru = _input_desimal_persen(
                "Target IPK akhir (0.00–4.00)", target_ipk_awal, "tgt_ipk_teks")
        with c2:
            sks_depan = st.number_input("SKS yang akan ditempuh", min_value=1,
                                        max_value=30, value=20, step=1,
                                        key="tgt_sks_depan")
        if target_ipk_baru != target_ipk_awal:
            db.simpan_target(target_db["target_ip"], target_ipk_baru,
                             target_predikat, target_sem_awal)
            bersihkan_cache()

        target_ipk_dipakai = target_ipk_baru if target_ipk_baru is not None else 3.5
        bobot_maks = max(float(v) for v in skala.values()) if skala else 4.0
        hasil_ipk = calc.hitung_ip_dan_maks(total_sks, total_mutu,
                                            target_ipk_dipakai, sks_depan,
                                            bobot_maks)
        if hasil_ipk["pesan"] == "Isi data nilai dulu":
            st.info("Isi data nilai dulu")
        else:
            k1, k2 = st.columns(2)
            if hasil_ipk["mungkin"]:
                k1.metric("IP yang dibutuhkan semester depan",
                          calc.format_angka(hasil_ipk["ip_dibutuhkan"], 2))
            else:
                k1.metric("IP yang dibutuhkan semester depan", ">4.00")
                st.warning("Target tidak mungkin dicapai semester depan")
            k2.metric("IPK maksimum yang bisa dicapai",
                      calc.format_angka(hasil_ipk["ipk_maksimum"], 2))
            if target_ipk_dipakai is not None and ipk_kini is not None:
                st.caption(f"IPK sekarang {calc.format_angka(ipk_kini, 2)} · "
                           f"{total_sks:g} SKS sudah dinilai.")
        st.caption("Semua hitungan memakai rumus di calc.py.")

    # ------------------------------------------------------------------
    # 4) Syarat Predikat dan Kelulusan
    # ------------------------------------------------------------------
    with tab4:
        st.subheader("Syarat Predikat dan Kelulusan")
        nama_predikat = ["Belum ditentukan"] + [
            str(r.get("predikat", "")) for r in syarat_predikat]
        idx_pred = 0
        if target_predikat and target_predikat in nama_predikat:
            idx_pred = nama_predikat.index(target_predikat)
        pred_pilih = st.selectbox("Target predikat", nama_predikat,
                                  index=idx_pred, key="tgt_predikat_pilih")
        target_predikat_baru = "" if pred_pilih == "Belum ditentukan" else pred_pilih
        c1, c2 = st.columns(2)
        with c1:
            target_sem = st.number_input(
                "Target semester lulus", min_value=1, max_value=14,
                value=int(target_sem_awal) if target_sem_awal else 8,
                step=1, key="tgt_semester_lulus")
        if (target_predikat_baru != target_predikat
                or (target_sem_awal is not None and int(target_sem) != int(target_sem_awal))
                or target_sem_awal is None):
            db.simpan_target(target_db["target_ip"], target_db["target_ipk"],
                             target_predikat_baru, int(target_sem))
            bersihkan_cache()
            target_sem_awal = int(target_sem)

        rows_pred = calc.cek_predikat(data_semester, skala, syarat_predikat,
                                      ipk_kini, semester_ditempuh)
        df_pred = pd.DataFrame([{
            "Predikat": r["predikat"],
            "Syarat IPK": f"≥ {r['ipk_min']:.2f}",
            "Maksimal semester": (f"{r['semester_maks']}" if r["semester_maks"] else "-"),
            "Status kamu": r["status"],
        } for r in rows_pred])
        st.dataframe(df_pred, hide_index=True, width="stretch")
        st.caption("Syarat tanpa mengulang (Summa Cum Laude) diperiksa dari data "
                   "mata kuliah yang diulang. Pastikan syarat predikat sesuai "
                   "peraturan UMS yang berlaku — sesuaikan di bawah bila perlu.")

        with st.expander("Sesuaikan syarat predikat (default Peraturan UMS)"):
            df_edit = st.data_editor(
                pd.DataFrame([{
                    "Predikat": r["predikat"], "Syarat IPK": r["ipk_min"],
                    "Maksimal semester": r["semester_maks"],
                    "Tanpa mengulang": bool(r.get("tanpa_mengulang", False)),
                } for r in syarat_predikat]),
                num_rows="dynamic", hide_index=True, width="stretch",
                key="editor_syarat_predikat",
                column_config={
                    "Predikat": st.column_config.TextColumn("Predikat"),
                    "Syarat IPK": st.column_config.NumberColumn(
                        "Syarat IPK", min_value=0.0, max_value=4.0, step=0.01,
                        format="%.2f"),
                    "Maksimal semester": st.column_config.NumberColumn(
                        "Maksimal semester", min_value=1, max_value=14, step=1),
                    "Tanpa mengulang": st.column_config.CheckboxColumn(
                        "Tanpa mengulang"),
                },
            )
            if st.button("💾 Simpan syarat predikat", key="btn_simpan_syarat"):
                baru = []
                for _, r in df_edit.fillna("").iterrows():
                    nama_p = str(r.get("Predikat", "") or "").strip()
                    if not nama_p:
                        continue
                    baru.append({
                        "predikat": nama_p,
                        "ipk_min": float(r.get("Syarat IPK", 0) or 0),
                        "semester_maks": int(r.get("Maksimal semester", 0) or 0),
                        "tanpa_mengulang": bool(r.get("Tanpa mengulang", False)),
                    })
                if baru:
                    db.simpan_syarat_predikat(baru)
                    bersihkan_cache()
                    flash("sukses", "Syarat predikat disimpan.")
                    st.rerun()

        if target_sem_awal:
            sisa = max(0, int(target_sem_awal) - semester_ditempuh)
            if sisa > 0:
                st.info(f"Sisa {sisa} semester lagi menuju target lulus")
            else:
                st.success("Semester ditempuh sudah mencapai target lulus")

    # ------------------------------------------------------------------
    # 5) Perkiraan Jangka Panjang
    # ------------------------------------------------------------------
    with tab5:
        st.subheader("Perkiraan Jangka Panjang")
        c1, c2 = st.columns(2)
        with c1:
            asumsi_ip = _input_desimal_persen(
                "Asumsi IP rata-rata per semester (0.00–4.00)", 3.5, "tgt_asumsi_ip")
        with c2:
            sks_per = st.number_input("SKS per semester", min_value=1,
                                      max_value=30, value=20, step=1,
                                      key="tgt_sks_per_semester")
        bobot_maks = max(float(v) for v in skala.values()) if skala else 4.0
        target_ipk_dipakai = (target_ipk_awal if target_ipk_awal is not None
                              else float(profil["target_ipk"] or 3.5))
        if asumsi_ip is None:
            st.info("Isi asumsi IP rata-rata per semester")
        else:
            hasil_sem = calc.semester_untuk_target(
                total_sks, total_mutu, target_ipk_dipakai, asumsi_ip,
                float(sks_per))
            if hasil_sem["semester"] is None:
                st.warning("Target tidak tercapai dengan asumsi ini")
            elif hasil_sem["semester"] == 0:
                st.metric("Perkiraan semester dibutuhkan", "0")
                st.success("Target sudah tercapai")
            else:
                st.metric("Perkiraan semester dibutuhkan",
                          f"{hasil_sem['semester']} semester")
                st.caption(hasil_sem["pesan"])
        st.caption("Perhitungan dibatasi maksimal 60 semester. Penyesuaian "
                   "dilakukan tiap semester dengan penambahan SKS × asumsi IP.")


def hal_syarat_lulus() -> None:
    """Halaman Syarat Lulus UMS — 4 tab pemeriksaan kelulusan."""
    st.title("🎓 Syarat Lulus UMS")
    st.caption("Cek syarat akademik dan non-akademik kelulusan berdasarkan "
               "aturan yang dicatat di Pengaturan. Pemeriksaan kualitatif "
               "dilakukan manual oleh kamu.")

    skala = db.ambil_pengaturan()["skala"]
    data_semester = db.ambil_semua_data()
    aturan = db.ambil_syarat_lulus()
    ta = db.ambil_tugas_akhir()
    checklist = {c["kode"]: c for c in db.ambil_checklist()}
    cek_nilai = db.ambil_checklist_nilai()

    tab1, tab2, tab3, tab4 = st.tabs([
        "Ringkasan Akademik", "Syarat Non-Akademik", "Tugas Akhir",
        "Predikat dan Dasar Aturan",
    ])

    # --------------------------------------------------------------
    # 1) Ringkasan Akademik
    # --------------------------------------------------------------
    with tab1:
        st.subheader("Ringkasan Akademik")
        hasil = calc.cek_syarat_akademik(data_semester, skala, aturan)
        if not hasil["ada_data"]:
            st.info("Belum ada data nilai")
        else:
            st.markdown(f"**Progres SKS lulus: {hasil['sks_lulus']:g} / "
                        f"{hasil['target_sks']:g} SKS — "
                        f"{hasil['persen_sks']:.0f}%**")
            st.progress(min(1.0, max(0.0, (hasil["persen_sks"] or 0) / 100.0)),
                        text=(f"{hasil['sks_lulus']:g} / "
                              f"{hasil['target_sks']:g} SKS lulus "
                              f"({hasil['persen_sks']:.0f}%)"))
            df_ak = pd.DataFrame([
                {"Pemeriksaan": "Progres SKS lulus",
                 "Angka": f"{hasil['sks_lulus']:g} / {hasil['target_sks']:g} SKS",
                 "Status": hasil["status_sks"]},
                {"Pemeriksaan": "IPK minimum kelulusan",
                 "Angka": f"IPK {calc.format_angka(hasil['ipk'], 2)} "
                          f"(min {calc.format_angka(hasil['ipk_min'], 2)})",
                 "Status": hasil["status_ipk"]},
                {"Pemeriksaan": "Tidak ada nilai E",
                 "Angka": f"{hasil['jumlah_e']} mata kuliah bernilai E",
                 "Status": hasil["status_e"]},
                {"Pemeriksaan": "Total SKS nilai D",
                 "Angka": f"{hasil['total_sks_d']:g} / {hasil['batas_d']:g} SKS",
                 "Status": hasil["status_d"]},
            ])
            st.dataframe(df_ak, hide_index=True, width="stretch")
            st.caption("Semua batas diambil dari Pengaturan; sesuaikan dengan "
                       "aturan UMS. Nilai D dihitung dari percobaan terakhir.")

    # --------------------------------------------------------------
    # 2) Syarat Non-Akademik
    # --------------------------------------------------------------
    with tab2:
        st.subheader("Syarat Non-Akademik")
        st.caption("Checklist manual — keabsahan sertifikat dan kegiatan "
                   "diperiksa manual.")

        # --- SKPI ---
        with st.expander("SKPI (poin keaktifan)", expanded=True):
            c1, c2 = st.columns(2)
            poin_skpi_awal = float(cek_nilai.get("skpi_poin", {}).get("poin", 0.0) or 0.0)
            poin_skpi = c1.number_input(
                "Poin keaktifan tercatat (STAR UMS)", min_value=0.0,
                max_value=1000.0, step=1.0,
                value=poin_skpi_awal, key="sl_skpi_poin")
            ambang_skpi = c2.number_input(
                "Ambang minimum fakultas (dari Pengaturan)", min_value=0.0,
                max_value=1000.0, step=1.0,
                value=float(aturan.get("skpi_poin_min") or 0.0),
                key="sl_skpi_ambang", disabled=True)
            validasi_awal = bool(cek_nilai.get("skpi_poin", {}).get("validasi", 0))
            validasi_skpi = st.checkbox("Sudah divalidasi Kaprodi",
                                        value=validasi_awal,
                                        key="sl_skpi_validasi")
            status_skpi = calc.cek_skpi_kualitatif(poin_skpi, ambang_skpi,
                                                   validasi_skpi)
            st.caption(f"Keterangan: poin {poin_skpi:g} / ambang "
                       f"{ambang_skpi:g} · validasi Kaprodi "
                       f"{'sudah' if validasi_skpi else 'belum'}.")
            st.markdown(f"**Status: {status_skpi['status']}**")
            if st.button("💾 Simpan checklist SKPI", key="btn_simpan_skpi"):
                db.simpan_checklist_nilai(
                    "skpi_poin", status_skpi["status"],
                    {"poin": float(poin_skpi), "ambang": float(ambang_skpi),
                     "validasi": 1 if validasi_skpi else 0})
                bersihkan_cache()
                flash("sukses", "Checklist SKPI disimpan.")
                st.rerun()

        # --- Sertifikat bahasa Inggris ---
        with st.expander("Sertifikat bahasa Inggris", expanded=True):
            c1, c2 = st.columns(2)
            skor_bahasa_awal = float(cek_nilai.get("bahasa_skor", {}).get("skor", 0.0) or 0.0)
            skor_bahasa = c1.number_input(
                "Skor bahasa Inggris", min_value=0.0, max_value=1000.0,
                step=1.0, value=skor_bahasa_awal, key="sl_skor_bahasa")
            minimum_bahasa = c2.number_input(
                "Skor minimum (dari Pengaturan)", min_value=0.0,
                max_value=1000.0, step=1.0,
                value=float(aturan.get("skor_bahasa_min") or 0.0),
                key="sl_min_bahasa", disabled=True)
            sertif_awal = bool(cek_nilai.get("bahasa_skor", {}).get("sertifikat", 0))
            sertifikat_ada = st.checkbox(
                "Sertifikat dari LBIPU sudah dimiliki",
                value=sertif_awal, key="sl_bahasa_ada")
            status_bahasa = calc.cek_bahasa_skor(skor_bahasa, minimum_bahasa,
                                                 sertifikat_ada)
            st.markdown(f"**Status: {status_bahasa['status']}**")
            if st.button("💾 Simpan checklist bahasa", key="btn_simpan_bahasa"):
                db.simpan_checklist_nilai(
                    "bahasa_skor", status_bahasa["status"],
                    {"skor": float(skor_bahasa),
                     "min": float(minimum_bahasa),
                     "sertifikat": 1 if sertifikat_ada else 0})
                bersihkan_cache()
                flash("sukses", "Checklist bahasa disimpan.")
                st.rerun()

        # --- AIK ---
        with st.expander("AIK (Agama Islam) dan kegiatan wajib", expanded=True):
            aik = calc.cek_aik(data_semester, skala, "C")
            if not aik["ada_aik"]:
                st.info("Belum ada mata kuliah AIK di data.")
            else:
                st.caption("Cek otomatis: semua mata kuliah bertanda AIK "
                           "bernilai minimal C.")
                df_aik = pd.DataFrame([{
                    "Mata kuliah": m["nama"], "SKS": f"{m['sks']:g}",
                    "Nilai": m["nilai"] or "-",
                    "Status": "Memenuhi" if m.get("memenuhi") else "Belum",
                } for m in aik["daftar_mk_aik"]])
                st.dataframe(df_aik, hide_index=True, width="stretch")
                st.markdown(f"**Status AIK: {aik['status']}**")
            kegiatan = {}
            k1, k2, k3 = st.columns(3)
            keg_awal = cek_nilai.get("aik_dan_kegiatan", {})
            kegiatan["mentoring"] = k1.checkbox(
                "Mentoring", value=bool(keg_awal.get("mentoring", 0)),
                key="sl_keg_mentoring")
            kegiatan["masta"] = k2.checkbox(
                "Masta", value=bool(keg_awal.get("masta", 0)),
                key="sl_keg_masta")
            kegiatan["baitul_arqom"] = k3.checkbox(
                "Baitul Arqom", value=bool(keg_awal.get("baitul", 0)),
                key="sl_keg_baitul")
            semua_kegiatan = all(kegiatan.values())
            st.markdown(f"**Status kegiatan wajib: "
                        f"{'Sudah' if semua_kegiatan else 'Belum'}**")
            if st.button("💾 Simpan checklist AIK & kegiatan", key="btn_simpan_aik"):
                db.simpan_checklist_nilai(
                    "aik_dan_kegiatan",
                    ("Sudah" if semua_kegiatan and
                     (not aik["ada_aik"] or aik["semua_minimal_c"]) else "Belum"),
                    {"mentoring": 1 if kegiatan["mentoring"] else 0,
                     "masta": 1 if kegiatan["masta"] else 0,
                     "baitul": 1 if kegiatan["baitul_arqom"] else 0})
                bersihkan_cache()
                flash("sukses", "Checklist AIK & kegiatan disimpan.")
                st.rerun()

        # --- Bebas tanggungan ---
        with st.expander("Bebas tanggungan administrasi", expanded=True):
            b1, b2, b3 = st.columns(3)
            t1 = b1.checkbox("Tidak ada tunggakan administrasi",
                             key="sl_adm")
            t2 = b2.checkbox("Tidak ada pinjaman buku perpustakaan",
                             key="sl_perpus")
            t3 = b3.checkbox("Softcopy karya ilmiah sudah diunggah ke repositori",
                             key="sl_repo")
            status_tanggungan = ("Sudah" if (t1 and t2 and t3) else "Belum")
            st.markdown(f"**Status bebas tanggungan: {status_tanggungan}**")
            if st.button("💾 Simpan checklist tanggungan", key="btn_simpan_tangg"):
                db.simpan_checklist_nilai(
                    "bebas_tanggungan", status_tanggungan,
                    {"adm": 1 if t1 else 0, "perpus": 1 if t2 else 0,
                     "repo": 1 if t3 else 0})
                bersihkan_cache()
                flash("sukses", "Checklist bebas tanggungan disimpan.")
                st.rerun()

        st.warning("Keabsahan sertifikat dan kegiatan diperiksa manual oleh "
                   "pihak berwenang (Kaprodi/BAAK). Simpan keterangan sesuai "
                   "bukti yang kamu miliki.")

    # --------------------------------------------------------------
    # 3) Tugas Akhir
    # --------------------------------------------------------------
    with tab3:
        st.subheader("Tugas Akhir")
        jalur = st.radio("Jalur tugas akhir", ["Skripsi", "Luaran pengganti"],
                         index=(1 if ta["jalur"] == "Luaran pengganti" else 0),
                         horizontal=True, key="ta_jalur")
        jenis_luaran = ta["jenis_luaran"] or ""
        if jalur == "Luaran pengganti":
            pilihan_luaran = list(calc.JENIS_LUARAN_DEFAULT)
            if jenis_luaran and jenis_luaran not in pilihan_luaran:
                pilihan_luaran.append(jenis_luaran)
            idx = (pilihan_luaran.index(jenis_luaran)
                   if jenis_luaran in pilihan_luaran else 0)
            jenis_luaran = st.selectbox("Jenis luaran", pilihan_luaran,
                                        index=idx, key="ta_jenis_luaran")

        c1, c2 = st.columns(2)
        with c1:
            sim_teks = st.text_input(
                "Indeks kesamaan (similarity) dalam %", value=(
                    f"{ta['similarity']:.0f}" if ta["similarity"] is not None else ""),
                placeholder="mis. 20 atau 20,5", key="ta_similarity_teks")
            sim = calc.parse_angka_desimal(sim_teks, default=0.0) if sim_teks.strip() else None
        with c2:
            opsi_ta = ["-", "A", "AB", "B", "BC", "C", "D", "E"]
            nilai_ta = st.selectbox(
                "Nilai tugas akhir (huruf)", opsi_ta,
                index=(opsi_ta.index(ta["nilai_ta"]) if ta["nilai_ta"] in opsi_ta else 0),
                key="ta_nilai_ta")
        status_validasi = st.radio(
            "Status validasi luaran",
            ["Belum", "Sudah divalidasi Kaprodi", "Sudah divalidasi Dekan"],
            index=(0 if ta["status_validasi"] not in (
                "Belum", "Sudah divalidasi Kaprodi", "Sudah divalidasi Dekan")
                else ["Belum", "Sudah divalidasi Kaprodi",
                      "Sudah divalidasi Dekan"].index(ta["status_validasi"])),
            horizontal=True, key="ta_status_validasi")

        if (jalur != ta["jalur"] or jenis_luaran != ta["jenis_luaran"]
                or sim != ta["similarity"]
                or nilai_ta != ta["nilai_ta"]
                or status_validasi != ta["status_validasi"]):
            db.simpan_tugas_akhir(jalur, jenis_luaran, sim, nilai_ta,
                                  status_validasi)
            bersihkan_cache()

        st.divider()
        st.markdown("**Cek indeks kesamaan**")
        hasil_sim = calc.cek_similarity(sim, aturan["similarity_maks"])
        k1, k2 = st.columns(2)
        k1.metric("Indeks kesamaan", f"{hasil_sim['similarity']:g}%" if hasil_sim["similarity"] is not None else "-")
        k2.metric("Status", hasil_sim["status"])
        st.caption(f"Batas maksimum dari Pengaturan: "
                   f"{hasil_sim['batas']:g}%. Memenuhi bila maksimal batas ini.")
        if jalur == "Luaran pengganti":
            st.info(f"Jalur luaran pengganti dipilih: {jenis_luaran or '-'} · "
                    f"validasi: {status_validasi}")
        st.caption("Data tugas akhir disimpan di SQLite; verifikasi aturan "
                   "ke prodi/BAAK UMS.")

    # --------------------------------------------------------------
    # 4) Predikat dan Dasar Aturan
    # --------------------------------------------------------------
    with tab4:
        st.subheader("Predikat dan Dasar Aturan")
        st.caption("Hanya predikat Cumlaude yang ditampilkan sebagai default "
                   "(syarat dari Pengaturan). Predikat lain tidak ditambahkan "
                   "di sini.")
        cek_cum = calc.cek_predikat_cumlaude(
            data_semester, skala, aturan, {"nilai_ta": ta["nilai_ta"]})
        df_cum = pd.DataFrame([{
            "Predikat": "Cumlaude",
            "Syarat IPK": f">= {cek_cum['ipk_min']:.2f} (sampai 4.00)",
            "Maksimal semester": f"{cek_cum['semester_maks']} (boleh diubah ke 10 sesuai ketentuan fakultas)",
            "Tidak ada MK diulang": next(
                (s["status"] for s in cek_cum["syarat"]
                 if s["syarat"] == "Tidak ada mata kuliah diulang"), "Belum"),
            "Nilai tugas akhir A": next(
                (s["status"] for s in cek_cum["syarat"]
                 if s["syarat"] == "Nilai tugas akhir A"), "Tidak bisa dicek otomatis"),
            "Status IPK": next(
                (s["status"] for s in cek_cum["syarat"]
                 if s["syarat"] == "IPK minimum"), "Belum"),
            "Status semester": next(
                (s["status"] for s in cek_cum["syarat"]
                 if s["syarat"] == "Maksimal semester"), "Belum"),
        }])
        st.dataframe(df_cum, hide_index=True, width="stretch")
        st.caption(f"IPK kamu saat ini: {calc.format_angka(cek_cum['ipk'], 2)} · "
                   f"semester ditempuh: {cek_cum['semester']} · "
                   f"mata kuliah diulang: {cek_cum['mengulang']}.")

        st.subheader("Dasar aturan")
        st.markdown("\n".join(f"- {a}" for a in calc.DASAR_ATURAN_DEFAULT))
        st.caption("Daftar nomor dan nama peraturan saja; isi pasal tidak "
                   "disalin. Sesuaikan dengan dokumen resmi UMS.")
        st.warning("Verifikasi ulang syarat ini ke BAAK UMS atau Buku Panduan "
                   "Akademik sebelum dipakai untuk keputusan.")


def hal_statistik() -> None:
    """Halaman Statistik Nilai: sebaran, kontribusi, dampak perbaikan."""
    st.title("📊 Statistik Nilai")
    st.caption("Lihat pola nilai dari data yang tersimpan: sebaran huruf, "
               "kontribusi tiap mata kuliah, dan dampak perbaikan nilai.")

    # Data & skala hanya lewat db.py.
    skala = db.ambil_pengaturan()["skala"]
    data_semester = db.ambil_semua_data()
    aktif = calc.semester_aktif_dari(data_semester)
    mk_aktif = aktif.get("mk", []) or []
    mk_semua = calc.semua_mk_semua_semester(data_semester)

    tab1, tab2, tab3, tab4 = st.tabs(
        ["Sebaran Nilai", "Kontribusi Mata Kuliah", "Dampak Perbaikan Nilai",
         "MK Diulang & Penghambat"])

    # --------------------------------------------------------------
    # 1) Sebaran Nilai (Altair)
    # --------------------------------------------------------------
    with tab1:
        st.subheader("Sebaran Nilai")
        cakupan = st.radio("Cakupan", ["Semester aktif", "Semua semester"],
                           horizontal=True, key="stat_cakupan")
        pool = mk_aktif if cakupan == "Semester aktif" else mk_semua
        sebaran = calc.sebaran_sks_per_huruf(pool, skala)
        if not sebaran["ada_data"]:
            st.info("Belum ada data nilai")
        else:
            urutan = sebaran["urutan_huruf"]  # A, AB, B, ...
            df_sebaran = pd.DataFrame({
                "Huruf": urutan,
                "SKS": [sebaran["sks_per_huruf"].get(h, 0) for h in urutan],
            })
            grafik = (
                alt.Chart(df_sebaran)
                .mark_bar(color="#1e88e5")
                .encode(
                    x=alt.X("Huruf:N", sort=urutan, title="Huruf nilai"),
                    y=alt.Y("SKS:Q", title="Jumlah SKS"),
                    tooltip=["Huruf", "SKS"],
                )
                .properties(height=320)
            )
            st.altair_chart(grafik, use_container_width=True)
            k1, k2 = st.columns(2)
            k1.metric("Total SKS bernilai", f"{sebaran['total_sks']:g}")
            k2.metric("Jumlah mata kuliah bernilai", sebaran["jumlah_mk"])
            st.caption(f"Cakupan: {cakupan.lower()} · semester aktif: "
                       f"{aktif.get('nama') or '-'}")

    # --------------------------------------------------------------
    # 2) Kontribusi Mata Kuliah
    # --------------------------------------------------------------
    with tab2:
        st.subheader("Kontribusi Mata Kuliah")
        st.caption(f"Semester aktif: **{aktif.get('nama') or '-'}**. Kontribusi "
                   "dihitung dari total mutu semester aktif; jumlah seluruh "
                   "kontribusi 100%. Nilai '-' tidak dihitung.")
        rows = calc.kontribusi_mata_kuliah(mk_aktif, skala)
        if not rows:
            st.info("Belum ada data nilai di semester aktif.")
        else:
            df_kont = pd.DataFrame([{
                "Mata kuliah": r["mata_kuliah"],
                "SKS": f"{r['sks']:g}",
                "Huruf": r["huruf"],
                "Mutu (SKS × bobot)": calc.format_angka(r["mutu"], 2),
                "Kontribusi (%)": f"{r['kontribusi']:.2f}%",
            } for r in rows])
            st.dataframe(df_kont, hide_index=True, width="stretch")
            st.caption(f"Total kontribusi: "
                       f"{sum(r['kontribusi'] for r in rows):.2f}%")

    # --------------------------------------------------------------
    # 3) Dampak Perbaikan Nilai
    # --------------------------------------------------------------
    with tab3:
        st.subheader("Dampak Perbaikan Nilai")
        st.caption("Kenaikan IP semester aktif jika nilai naik satu tingkat "
                   "pada skala yang tersimpan di Pengaturan. Diurutkan dari "
                   "kenaikan terbesar.")
        dampak = calc.dampak_naik_satu_tingkat(mk_aktif, skala)
        if not mk_aktif or all(
                calc.bobot_dari(mk.get("nilai"), skala) is None
                for mk in mk_aktif):
            st.info("Belum ada data nilai di semester aktif.")
        elif not dampak:
            st.info("Semua mata kuliah di semester ini sudah A")
        else:
            df_dampak = pd.DataFrame([{
                "Mata kuliah": r["mata_kuliah"],
                "Huruf sekarang": r["huruf_sekarang"],
                "Huruf berikutnya": r["huruf_berikutnya"],
                "Kenaikan IP": f"+{r['kenaikan_ip']:.3f}",
            } for r in dampak])
            st.dataframe(df_dampak, hide_index=True, width="stretch")


    with tab4:
        st.subheader("MK Diulang & Penghambat")
        diulang = calc.jumlah_mata_kuliah_diulang(data_semester)
        st.write(f"Jumlah mata kuliah yang diulang (muncul lebih dari sekali): "
                 f"**{diulang}**")
        nama_terakhir = {}
        for sm in data_semester:
            for mk in sm.get("mk", []):
                nm = calc.normalisasi_nama(mk.get("nama"))
                if nm:
                    nama_terakhir[nm] = (mk.get("nama"), mk.get("nilai"),
                                         sm.get("nama"))
        freq = {}
        for sm in data_semester:
            for mk in sm.get("mk", []):
                nm = calc.normalisasi_nama(mk.get("nama"))
                if nm:
                    freq[nm] = freq.get(nm, 0) + 1
        baris = []
        for nm, jumlah in sorted(freq.items(), key=lambda x: -x[1]):
            if jumlah > 1:
                nm_tampil, nilai, sm_nama = nama_terakhir[nm]
                baris.append({"Mata kuliah": nm_tampil, "Diambil": jumlah,
                              "Nilai terakhir": nilai, "Semester terakhir": sm_nama})
        if baris:
            st.dataframe(pd.DataFrame(baris), hide_index=True, width="stretch")
            st.download_button("⬇️ Unduh MK diulang (CSV)",
                               data=pd.DataFrame(baris).to_csv(index=False).encode("utf-8"),
                               file_name="mk_diulang.csv", mime="text/csv")
        else:
            st.info("Tidak ada mata kuliah yang diulang.")

        d_e = []
        for nm, (nm_tampil, nilai, sm_nama) in nama_terakhir.items():
            if str(nilai or "").upper() in ("D", "E"):
                d_e.append({"Mata kuliah": nm_tampil, "Nilai": nilai,
                            "Semester terakhir": sm_nama})
        st.markdown("**Mata kuliah bernilai D/E (percobaan terakhir)**")
        if d_e:
            st.dataframe(pd.DataFrame(d_e), hide_index=True, width="stretch")
        else:
            st.success("Tidak ada mata kuliah bernilai D/E.")


def hal_kelas_bimbingan() -> None:
    """Menu mahasiswa 'Kelas Bimbingan' (dosen wali)."""
    dosen_page.hal_kelas_bimbingan(_id_aktif)


def hal_meja_perwalian_mahasiswa() -> None:
    """Menu mahasiswa 'Meja Perwalian' (status kiriman rencana)."""
    dosen_page.hal_meja_perwalian_mahasiswa(_id_aktif)


# Definisi halaman per grup. Kunci = label grup, nilai = list (judul, fungsi).
GRUP_MENU = {
    "Utama": [
        ("🏠 Beranda", hal_beranda),
        ("📈 Dashboard", hal_dashboard),
        ("👤 Profil", hal_profil),
    ],
    "Hitung": [
        ("📝 IP Semester", hal_ip_semester),
        ("🎓 IPK Kumulatif", hal_ipk_kumulatif),
        ("🧮 Nilai Akhir", hal_nilai_akhir),
    ],
    "Rencana": [
        ("🧪 Simulasi What-if", hal_simulasi),
        ("📊 Skenario Semester Depan", hal_skenario),
        ("🔁 Simulasi Ulang Nilai", hal_ulang_nilai),
        ("🎯 Target Saya", hal_target),
        ("🗓️ Rencana Studi", hal_rencana_studi),
        ("🤝 Kontrak Belajar", hal_kontrak_belajar),
        ("📊 Statistik Nilai", hal_statistik),
    ],
    "Lainnya": [
        ("🏫 Kelas Bimbingan", hal_kelas_bimbingan),
        ("📨 Meja Perwalian", hal_meja_perwalian_mahasiswa),
        ("🎓 Syarat Lulus UMS", hal_syarat_lulus),
        ("📜 KHS & Transkrip", hal_khs_transkrip),
        ("💰 Kesiapan Beasiswa", hal_kesiapan_beasiswa),
        ("🎫 Kartu Terbang", hal_kartu_terbang),
        ("🌡️ Peta Panas Pribadi", hal_peta_panas_pribadi),
        ("⚙️ Pengaturan", hal_pengaturan),
        ("💾 Data", hal_data),
        ("🔐 Keamanan Akun", hal_keamanan_akun),
    ],
}

# Buat objek st.Page sekali untuk tiap halaman (dibutuhkan st.navigation).
SLUG_HALAMAN = {
    "🏠 Beranda": "beranda",
    "📈 Dashboard": "dashboard",
    "👤 Profil": "profil",
    "📝 IP Semester": "ip-semester",
    "🎓 IPK Kumulatif": "ipk-kumulatif",
    "🧮 Nilai Akhir": "nilai-akhir",
    "🧪 Simulasi What-if": "simulasi-what-if",
    "📊 Skenario Semester Depan": "skenario-semester-depan",
    "🔁 Simulasi Ulang Nilai": "simulasi-ulang-nilai",
    "🎯 Target Saya": "target-saya",
    "🗓️ Rencana Studi": "rencana-studi",
    "🤝 Kontrak Belajar": "kontrak-belajar",
    "📊 Statistik Nilai": "statistik-nilai",
    "🏫 Kelas Bimbingan": "kelas-bimbingan",
    "📨 Meja Perwalian": "meja-perwalian",
    "🎓 Syarat Lulus UMS": "syarat-lulus-ums",
    "📜 KHS & Transkrip": "khs-transkrip",
    "💰 Kesiapan Beasiswa": "kesiapan-beasiswa",
    "🎫 Kartu Terbang": "kartu-terbang",
    "🌡️ Peta Panas Pribadi": "peta-panas-pribadi",
    "⚙️ Pengaturan": "pengaturan",
    "💾 Data": "data",
    "🔐 Keamanan Akun": "keamanan-akun",
}

HALAMAN = {
    judul: st.Page(fungsi, title=judul,
                   url_path=SLUG_HALAMAN.get(judul, judul.lower()),
                   default=(judul == "🏠 Beranda"))
    for grup in GRUP_MENU.values()
    for judul, fungsi in grup
}

# Dipakai dosen_page untuk berpindah ke halaman mahasiswa (mis. tombol dari
# keadaan kosong Meja Perwalian ke Kelas Bimbingan).
dosen_page.HALAMAN_MAHASISWA = HALAMAN

# ---------------------------------------------------------------------------
# HALAMAN SISI DOSEN (DOSEN WALI) — aksen hijau teal
# ---------------------------------------------------------------------------
GRUP_MENU_DOSEN = {
    "UTAMA": [
        ("🏠 Beranda Dosen Wali", "beranda_dosen"),
        ("📊 Ringkasan Kelas", "ringkasan_kelas"),
    ],
    "KELAS": [
        ("🏫 Kelas Bimbingan", "kelas_bimbingan_dosen"),
        ("👥 Daftar Mahasiswa", "daftar_mahasiswa"),
    ],
    "PANTAU": [
        ("🚦 Lampu Lalu Lintas", "lampu_lalu_lintas"),
        ("🎓 Jalur Lulus", "jalur_lulus"),
        ("📉 Mata Kuliah Penghambat", "penghambat"),
    ],
    "BIMBING": [
        ("📨 Meja Perwalian", "meja_perwalian_dosen"),
        ("🧪 Ruang Simulasi Bantuan", "ruang_simulasi_bantuan"),
        ("📄 Lembar Bimbingan", "lembar_bimbingan"),
        ("🗺️ Peta Panas IP", "peta_panas"),
        ("📝 Catatan & Tindak Lanjut", "catatan_tindak_lanjut"),
    ],
    "LAINNYA": [
        ("📢 Pengumuman", "pengumuman_dosen"),
        ("🕵️ Jejak Akses", "jejak_akses_dosen"),
        ("📦 Ekspor", "ekspor_dosen"),
        ("⚙️ Pengaturan", "pengaturan_dosen"),
        ("🔐 Keamanan Akun", "keamanan_akun_dosen"),
    ],
}

SLUG_HALAMAN_DOSEN = {
    "🏠 Beranda Dosen Wali": "beranda-dosen",
    "📊 Ringkasan Kelas": "ringkasan-kelas",
    "🏫 Kelas Bimbingan": "kelas-bimbingan-dosen",
    "👥 Daftar Mahasiswa": "daftar-mahasiswa",
    "🚦 Lampu Lalu Lintas": "lampu-lalu-lintas",
    "🎓 Jalur Lulus": "jalur-lulus",
    "📉 Mata Kuliah Penghambat": "mata-kuliah-penghambat",
    "📨 Meja Perwalian": "meja-perwalian-dosen",
    "🧪 Ruang Simulasi Bantuan": "ruang-simulasi-bantuan",
    "📄 Lembar Bimbingan": "lembar-bimbingan",
    "🗺️ Peta Panas IP": "peta-panas-ip",
    "📝 Catatan & Tindak Lanjut": "catatan-tindak-lanjut",
    "📢 Pengumuman": "pengumuman-dosen",
    "🕵️ Jejak Akses": "jejak-akses-dosen",
    "📦 Ekspor": "ekspor-dosen",
    "⚙️ Pengaturan": "pengaturan-dosen",
    "🔐 Keamanan Akun": "keamanan-akun-dosen",
}


def _halaman_dosen_beranda() -> None:
    dosen_page.hal_beranda_dosen(_id_aktif, _pengguna_aktif.get("nama") or "")


def _halaman_dosen_ringkasan() -> None:
    dosen_page.hal_ringkasan_kelas(_id_aktif)


def _halaman_dosen_kelas() -> None:
    dosen_page.hal_kelas_bimbingan_dosen(_id_aktif)


def _halaman_dosen_daftar() -> None:
    dosen_page.hal_daftar_mahasiswa(_id_aktif)


def _halaman_dosen_detail() -> None:
    dosen_page.hal_detail_mahasiswa(_id_aktif)


def _halaman_dosen_lampu() -> None:
    dosen_page.hal_lampu_lalu_lintas(_id_aktif)


def _halaman_dosen_pengaturan() -> None:
    dosen_page.hal_pengaturan_dosen(_id_aktif)


def _halaman_dosen_meja_perwalian() -> None:
    dosen_page.hal_meja_perwalian_dosen(_id_aktif)


def _halaman_dosen_simulasi_bantuan() -> None:
    dosen_page.hal_ruang_simulasi_bantuan(_id_aktif)


def _halaman_dosen_lembar_bimbingan() -> None:
    dosen_page.hal_lembar_bimbingan(_id_aktif)


def _halaman_dosen_peta_panas() -> None:
    dosen_page.hal_peta_panas(_id_aktif)


def _halaman_mhs_meja_perwalian() -> None:
    dosen_page.hal_meja_perwalian_mahasiswa(_id_aktif)


def _halaman_dosen_jalur() -> None:
    dosen_page.hal_jalur_lulus(_id_aktif)


def _halaman_dosen_penghambat() -> None:
    dosen_page.hal_penghambat(_id_aktif)


def _halaman_dosen_catatan() -> None:
    dosen_page.hal_catatan_tindak_lanjut(_id_aktif)


def _halaman_dosen_pengumuman() -> None:
    dosen_page.hal_pengumuman_dosen(_id_aktif)


def _halaman_dosen_jejak() -> None:
    dosen_page.hal_jejak_akses_dosen(_id_aktif)


def _halaman_dosen_ekspor() -> None:
    dosen_page.hal_ekspor_dosen(_id_aktif)


def _halaman_keamanan_akun() -> None:
    hal_keamanan_akun()


HALAMAN_DOSEN = {
    "beranda_dosen": st.Page(
        _halaman_dosen_beranda, title="🏠 Beranda Dosen Wali",
        url_path=SLUG_HALAMAN_DOSEN["🏠 Beranda Dosen Wali"], default=True),
    "ringkasan_kelas": st.Page(
        _halaman_dosen_ringkasan, title="📊 Ringkasan Kelas",
        url_path=SLUG_HALAMAN_DOSEN["📊 Ringkasan Kelas"]),
    "kelas_bimbingan_dosen": st.Page(
        _halaman_dosen_kelas, title="🏫 Kelas Bimbingan",
        url_path=SLUG_HALAMAN_DOSEN["🏫 Kelas Bimbingan"]),
    "daftar_mahasiswa": st.Page(
        _halaman_dosen_daftar, title="👥 Daftar Mahasiswa",
        url_path=SLUG_HALAMAN_DOSEN["👥 Daftar Mahasiswa"]),
    "detail_mahasiswa": st.Page(
        _halaman_dosen_detail, title="👁️ Detail Mahasiswa",
        url_path="detail-mahasiswa"),
    "lampu_lalu_lintas": st.Page(
        _halaman_dosen_lampu, title="🚦 Lampu Lalu Lintas",
        url_path=SLUG_HALAMAN_DOSEN["🚦 Lampu Lalu Lintas"]),
    "meja_perwalian_dosen": st.Page(
        _halaman_dosen_meja_perwalian, title="📨 Meja Perwalian",
        url_path=SLUG_HALAMAN_DOSEN["📨 Meja Perwalian"]),
    "ruang_simulasi_bantuan": st.Page(
        _halaman_dosen_simulasi_bantuan,
        title="🧪 Ruang Simulasi Bantuan",
        url_path=SLUG_HALAMAN_DOSEN["🧪 Ruang Simulasi Bantuan"]),
    "lembar_bimbingan": st.Page(
        _halaman_dosen_lembar_bimbingan, title="📄 Lembar Bimbingan",
        url_path=SLUG_HALAMAN_DOSEN["📄 Lembar Bimbingan"]),
    "peta_panas": st.Page(
        _halaman_dosen_peta_panas, title="🗺️ Peta Panas IP",
        url_path=SLUG_HALAMAN_DOSEN["🗺️ Peta Panas IP"]),
    "jalur_lulus": st.Page(
        _halaman_dosen_jalur, title="🎓 Jalur Lulus",
        url_path=SLUG_HALAMAN_DOSEN["🎓 Jalur Lulus"]),
    "penghambat": st.Page(
        _halaman_dosen_penghambat, title="📉 Mata Kuliah Penghambat",
        url_path=SLUG_HALAMAN_DOSEN["📉 Mata Kuliah Penghambat"]),
    "catatan_tindak_lanjut": st.Page(
        _halaman_dosen_catatan, title="📝 Catatan & Tindak Lanjut",
        url_path=SLUG_HALAMAN_DOSEN["📝 Catatan & Tindak Lanjut"]),
    "pengumuman_dosen": st.Page(
        _halaman_dosen_pengumuman, title="📢 Pengumuman",
        url_path=SLUG_HALAMAN_DOSEN["📢 Pengumuman"]),
    "jejak_akses_dosen": st.Page(
        _halaman_dosen_jejak, title="🕵️ Jejak Akses",
        url_path=SLUG_HALAMAN_DOSEN["🕵️ Jejak Akses"]),
    "ekspor_dosen": st.Page(
        _halaman_dosen_ekspor, title="📦 Ekspor",
        url_path=SLUG_HALAMAN_DOSEN["📦 Ekspor"]),
    "pengaturan_dosen": st.Page(
        _halaman_dosen_pengaturan, title="⚙️ Pengaturan",
        url_path=SLUG_HALAMAN_DOSEN["⚙️ Pengaturan"]),
    "keamanan_akun_dosen": st.Page(
        _halaman_keamanan_akun, title="🔐 Keamanan Akun",
        url_path=SLUG_HALAMAN_DOSEN["🔐 Keamanan Akun"]),
}

# Dipakai dosen_page untuk berpindah halaman tanpa nama halaman di dalam file.
dosen_page.HALAMAN_DOSEN = HALAMAN_DOSEN


# ---------------------------------------------------------------------------
# SESI LOGIN, MODE TAMU, DAN PENGALIHAN PERAN
# ---------------------------------------------------------------------------
# Sesi disimpan di session_state; bila halaman di-refresh, token sesi acak
# bertanda tangan (berlaku 7 hari) di cookie dipulihkan menjadi sesi baru.
KUNCI_PENGGUNA = "auth_pengguna"


def _token_dari_cookie() -> str:
    return auth_page.baca_token_cookie()


def _pulihkan_sesi() -> None:
    if st.session_state.get(KUNCI_PENGGUNA):
        return
    token = _token_dari_cookie()
    if not token:
        return
    akun = auth.verifikasi_token_sesi(token)
    if akun:
        st.session_state[KUNCI_PENGGUNA] = akun
        st.session_state["_auth_token"] = token
    else:
        auth_page._hapus_token_cookie()


def _keluar() -> None:
    """Menghapus sesi (database + cookie) dan kembali ke halaman masuk."""
    token = st.session_state.get("_auth_token") or _token_dari_cookie()
    if token:
        try:
            auth.hapus_sesi(token)
        except Exception:
            pass
    for kunci in (KUNCI_PENGGUNA, "_auth_token", "auth_mode",
                  "auth_kode_pemulihan", "auth_dari_tamu",
                  "auth_tawaran_tamu", "auth_sudah_tawar_tamu"):
        st.session_state.pop(kunci, None)
    auth_page._hapus_token_cookie()
    db.atur_db_aktif(None)
    st.rerun()


def _pindah_data_tamu() -> None:
    """Menyalin data mode tamu ke database akun mahasiswa yang login."""
    akun = st.session_state.get(KUNCI_PENGGUNA) or {}
    tujuan = db.path_data_akun("Mahasiswa", akun.get("id", ""))
    db.salin_data_akademik(db.path_utama(), tujuan)
    _siapkan_semua_tabel()
    bersihkan_cache()
    st.session_state["auth_tawaran_tamu"] = False
    flash("sukses", "Data tamu berhasil dipindahkan ke akunmu.")


_pulihkan_sesi()
auth_page.terapkan_cookie_tertunda()

if not st.session_state.get(KUNCI_PENGGUNA):
    db.atur_db_aktif(None)
    _siapkan_semua_tabel()
    auth_page.tampilkan_halaman_masuk(HEADER_IMAGE, BACKGROUND_LOGIN)
    st.stop()

_pengguna_aktif = dict(st.session_state[KUNCI_PENGGUNA])
_peran_aktif = _pengguna_aktif.get("peran")
_id_aktif = str(_pengguna_aktif.get("id") or "")

# PENGUATAN GERBANG URL: mahasiswa/tamu yang mencoba membuka URL halaman
# dosen apa pun (mis. /jalur-lulus, /ekspor-dosen, /detail-mahasiswa)
# dikembalikan ke Beranda mahasiswa. Semua halaman dosen hanya didaftarkan
# pada navigasi dosen setelah peran diverifikasi.
def _jalur_url_sekarang() -> str:
    """Path URL halaman yang sedang dibuka (aman di AppTest & browser)."""
    try:
        from urllib.parse import urlparse
        url = str(st.context.url or "")
        if url:
            bagian = urlparse(url)
            jalur = bagian.path or ""
            # URL Streamlit berbentuk /<url_path> atau /~/+/<url_path>.
            jalur = jalur.replace("/~/+/", "/").replace("/~/", "/")
            return jalur.strip("/").lower()
    except Exception:
        pass
    return ""


_URL_DOSEN = (set(SLUG_HALAMAN_DOSEN.values())
              | {"detail-mahasiswa", "detail-mahasiswa-dosen"})
_lintasan_url = _jalur_url_sekarang()
# Redirect cukup sekali per URL (mencegah loop bila URL tidak berubah,
# misalnya di AppTest).
_kunci_redirect = f"_url_dosen_ditolak:{_lintasan_url}"
if (_peran_aktif != auth.PERAN_DOSEN and _lintasan_url in _URL_DOSEN
        and not st.session_state.get(_kunci_redirect)):
    st.session_state[_kunci_redirect] = True
    st.session_state["flash"] = (
        "peringatan", "Halaman dosen wali tidak bisa dibuka dari akun ini.")
    st.switch_page(HALAMAN["🏠 Beranda"])
if _peran_aktif == auth.PERAN_TAMU:
    _id_aktif = auth_page.pastikan_kode_tamu()

# Data akademik terikat ke akun: mahasiswa memakai database milik NIM-nya;
# mode tamu memakai database utama seperti sebelumnya.
if _peran_aktif == auth.PERAN_MAHASISWA:
    db.atur_db_aktif(db.path_data_akun(auth.PERAN_MAHASISWA, _id_aktif))
else:
    db.atur_db_aktif(None)
_siapkan_semua_tabel()


def tampilkan_identitas_sidebar() -> None:
    """Nama, peran, dan tombol Keluar di bagian paling bawah sidebar."""
    nama = _pengguna_aktif.get("nama") or _id_aktif or "Pengguna"
    peran = auth.label_peran(_peran_aktif or "Tamu")
    with st.sidebar:
        if _peran_aktif != auth.PERAN_TAMU:
            if st.button("🔐 Keamanan Akun", key="sidebar_ke_keamanan",
                         width="stretch"):
                st.switch_page(HALAMAN["🔐 Keamanan Akun"])
        st.caption("Tampilan")
        pilihan_tema = st.selectbox(
            "Tema", ["Terang", "Gelap (beta)"], key="pengaturan_tema",
            index=0, label_visibility="collapsed")
        if pilihan_tema.startswith("Gelap"):
            st.markdown("""<style>
.stApp { filter: invert(0.92) hue-rotate(180deg); }
.stApp img, .stApp video { filter: invert(1) hue-rotate(180deg); }
</style>""", unsafe_allow_html=True)
        st.divider()
        if _peran_aktif == auth.PERAN_TAMU:
            st.caption(f"Kode data tamu: `{_id_aktif}`")
        st.markdown(
            f"<div style='padding:0.55rem 0.7rem;border-radius:10px;"
            "background:rgba(255,255,255,0.16);border:1px solid "
            "rgba(255,255,255,0.28);margin-bottom:0.5rem;'>"
            f"<div style='font-weight:800;color:#ffffff;font-size:0.95rem;'>"
            f"{nama}</div>"
            f"<div style='font-size:0.8rem;color:#dcebff;'>{peran}"
            f"{' · ' + _id_aktif if peran != auth.PERAN_TAMU else ''}</div>"
            "</div>",
            unsafe_allow_html=True,
        )
        if st.button("🚪 Keluar", key="tombol_keluar", width="stretch"):
            _keluar()


# ---------------------------------------------------------------------------
# NAVIGASI SISI DOSEN (DOSEN WALI)
# ---------------------------------------------------------------------------
if _peran_aktif == auth.PERAN_DOSEN:
    with st.container(key="dosen_shell"):
        dosen_page.pasang_gaya_dosen()
        dosen_page.pasang_css_hp()
        if os.path.exists(SIDEBAR_LOGO_UMS):
            st.sidebar.image(SIDEBAR_LOGO_UMS, width="stretch")
        cari_dosen = st.sidebar.text_input(
            "Cari menu", placeholder="Ketik nama menu…", key="cari_menu_dosen")
        semua_judul_dosen = {
            judul: nama for judul_grup in GRUP_MENU_DOSEN.values()
            for judul, nama in judul_grup
        }
        ada_hasil_dosen = False
        for nama_grup, daftar in GRUP_MENU_DOSEN.items():
            cocok = [(judul, nama) for judul, nama in daftar
                     if not cari_dosen.strip()
                     or cari_dosen.strip().lower() in judul.lower()]
            if not cocok:
                continue
            ada_hasil_dosen = True
            st.sidebar.markdown(f"**{nama_grup}**")
            for judul, nama in cocok:
                if st.sidebar.button(
                        judul, key=f"nav_dosen_{nama}", width="stretch"):
                    st.switch_page(HALAMAN_DOSEN[nama])
        if not ada_hasil_dosen:
            st.sidebar.caption("Menu tidak ditemukan.")

        # Nama, peran, dan tombol Keluar di bagian paling bawah sidebar.
        tampilkan_identitas_sidebar()

        # Halaman Detail tidak tampil di menu sidebar, tetapi tetap
        # didaftarkan di navigasi supaya st.switch_page bisa membukanya.
        peta_navigasi_dosen = {
            nama_grup: [HALAMAN_DOSEN[nama] for _, nama in daftar]
            for nama_grup, daftar in GRUP_MENU_DOSEN.items()
        }
        peta_navigasi_dosen["KELAS"].append(
            HALAMAN_DOSEN["detail_mahasiswa"])
        # Navigasi dosen hanya memuat halaman dosen. Bila dosen membuka URL
        # halaman mahasiswa, Streamlit otomatis menampilkan halaman default
        # Beranda Dosen (halaman mahasiswa tidak terdaftar di sini).
        halaman_dosen = st.navigation(
            peta_navigasi_dosen,
            position="hidden",
        )
        tampilkan_header()
        pesan_flash()
        halaman_dosen.run()
    st.stop()

# Identitas akun/tamu + tombol Keluar dipindahkan ke bagian paling bawah
# sidebar (di bawah semua kelompok menu).

# Logo UMS di sidebar, tepat di atas kotak "Cari menu".
if os.path.exists(SIDEBAR_LOGO_UMS):
    st.sidebar.image(SIDEBAR_LOGO_UMS, width="stretch")

# Kotak pencarian menu di bagian atas sidebar.
cari_menu = st.sidebar.text_input(
    "Cari menu", placeholder="Ketik nama menu…", key="cari_menu")

# Tampilkan menu bergrup yang cocok dengan teks pencarian.
ada_hasil = False
for nama_grup, daftar in GRUP_MENU.items():
    cocok = [(judul, HALAMAN[judul]) for judul, _ in daftar
             if not cari_menu.strip()
             or cari_menu.strip().lower() in judul.lower()]
    if not cocok:
        continue
    ada_hasil = True
    st.sidebar.markdown(f"**{nama_grup}**")
    for judul, halaman in cocok:
        if st.sidebar.button(judul, key=f"nav_{SLUG_HALAMAN.get(judul, judul)}",
                             width="stretch"):
            st.switch_page(halaman)
if not ada_hasil:
    st.sidebar.caption("Menu tidak ditemukan.")

# Nama, peran, dan tombol Keluar di bagian paling bawah sidebar.
tampilkan_identitas_sidebar()

# st.navigation dengan sections (Streamlit 1.69 mendukung Mapping section →
# daftar halaman). Posisi disembunyikan karena sidebar sudah memakai tombol
# menu bergrup + pencarian di atas.
halaman_aktif = st.navigation(
    {nama: [HALAMAN[judul] for judul, _ in daftar]
     for nama, daftar in GRUP_MENU.items()},
    position="hidden",
)

# Banner MyGPA tampil di bagian paling atas untuk SEMUA menu (termasuk
# Beranda). Judul khusus tiap halaman tampil dari fungsi halamannya masing-masing.
tampilkan_header()
if halaman_aktif.url_path != "":
    latar_beranda = False
else:
    # Di Beranda: pasang latar background_ums.jpg (bila file tersedia).
    latar_beranda = os.path.exists(BACKGROUND_UMS)
    if latar_beranda:
        st.markdown(latar_beranda_css(BACKGROUND_UMS), unsafe_allow_html=True)
pesan_flash()


def _tawaran_pindah_data_tamu() -> None:
    """Menawarkan sekali pemindahan data tamu ke akun mahasiswa.

    Tawaran hanya muncul bila sesi datang dari mode tamu (kode tamu ada di
    URL ?tamu=... atau baru saja dari tombol Coba tanpa akun) dan database
    tamu berisi data, sedangkan database akun masih kosong.
    """
    if _peran_aktif != auth.PERAN_MAHASISWA:
        return
    if st.session_state.get("auth_sudah_tawar_tamu"):
        return
    kode_tamu = st.query_params.get("tamu")
    if isinstance(kode_tamu, list):
        kode_tamu = kode_tamu[0] if kode_tamu else None
    dari_tamu = bool(st.session_state.get("auth_dari_tamu")) or (
        auth.kode_tamu_valid(kode_tamu))
    if not dari_tamu:
        st.session_state["auth_sudah_tawar_tamu"] = True
        return
    if not db.ada_data_akademik(db.path_utama()):
        st.session_state["auth_sudah_tawar_tamu"] = True
        return
    if db.ada_data_akademik(db.path_data_akun("Mahasiswa", _id_aktif)):
        st.session_state["auth_sudah_tawar_tamu"] = True
        return
    st.session_state["auth_sudah_tawar_tamu"] = True
    st.session_state["auth_tawaran_tamu"] = True


_tawaran_pindah_data_tamu()
if st.session_state.get("auth_tawaran_tamu"):
    with st.container(border=True, key="tawaran_pindah_tamu"):
        st.markdown("### Pindahkan data tamu ke akunku?")
        st.caption("Kami menemukan data dari mode tamu. Salin datanya ke "
                   "akunmu sekarang? Data tamu tetap ada sampai kamu "
                   "mengosongkannya.")
        kolom_ya, kolom_nanti = st.columns(2)
        if kolom_ya.button("Ya, pindahkan", key="tawaran_pindah_ya",
                           type="primary", width="stretch"):
            _pindah_data_tamu()
            st.rerun()
        if kolom_nanti.button("Nanti saja", key="tawaran_pindah_nanti",
                              width="stretch"):
            st.session_state["auth_tawaran_tamu"] = False
            st.rerun()

halaman_aktif.run()

