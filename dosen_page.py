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

import altair as alt
import pandas as pd
import streamlit as st

import calc
import db
import kelas
import lampu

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
</style>"""


def pasang_gaya_dosen() -> None:
    st.markdown(css_dosen(), unsafe_allow_html=True)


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
    if st.button("← Beranda Dosen", key="dosen_kembali_beranda"):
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


# ===========================================================================
# SISI MAHASISWA: KELAS BIMBINGAN
# ===========================================================================
def hal_kelas_bimbingan(nim: str) -> None:
    """Menu mahasiswa 'Kelas Bimbingan' (grup Lainnya)."""
    st.title("🎓 Kelas Bimbingan")
    st.caption("Bergabung dengan kelas dosen wali dengan kode kelas. Kamu "
               "yang memutuskan data apa yang dibagikan, dan bisa keluar "
               "kapan saja.")

    # ---------------- Kode kelas + layar persetujuan ----------------
    st.subheader("Gabung dengan kode kelas")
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
            "menunggu": "⏳ Menunggu persetujuan dosen",
            "aktif": "✅ Aktif",
            "ditolak": "❌ Ditolak",
        }.get(status, status)
        with st.container(border=True, key=f"mhs_kelas_{item['id']}"):
            st.markdown(
                f"**{item['nama']}** · {item['tahun_ajaran'] or '-'}  \n"
                f"Dosen wali: **{item['nama_dosen']}**  \n"
                f"Status: **{label_status}**")
            if status == "menunggu":
                st.caption("Data belum bisa dilihat dosen sampai permintaan "
                           "disetujui.")
            if st.button("Keluar dari kelas",
                         key=f"mhs_keluar_kelas_{item['id']}",
                         type="secondary"):
                if kelas.keluar_kelas(item["id"], nim):
                    st.session_state["flash"] = (
                        "sukses", "Kamu sudah keluar dari kelas. Dosen "
                        "langsung tidak bisa melihat datamu.")
                    st.rerun()

    st.divider()
    st.subheader("Siapa yang membuka datamu dan kapan")
    st.caption("Catatan ini transparan: setiap kali dosen membuka halaman "
               "Detail datamu, kejadiannya dicatat di sini.")
    jejak = kelas.jejak_akses_mahasiswa(nim)
    if not jejak:
        st.info("Belum ada dosen yang membuka datamu.")
    else:
        df = pd.DataFrame([{
            "Dosen": j["nama_dosen"],
            "Halaman": j["halaman"],
            "Waktu": j["waktu_tampil"],
        } for j in jejak])
        st.dataframe(df, hide_index=True, width="stretch")


# ===========================================================================
# SISI DOSEN
# ===========================================================================
def hal_beranda_dosen(dosen: str, nama: str) -> None:
    st.title("🏠 Beranda Dosen")
    st.caption(f"Selamat datang, **{nama}**. Ringkasan kelas bimbinganmu.")
    catatan_resmi()

    kelas_list = kelas.daftar_kelas(dosen)
    if not kelas_list:
        st.markdown("### Belum ada kelas bimbingan")
        st.info("Ayo buat kelas pertamamu! Setelah itu bagikan kode kelas "
                "kepada mahasiswa wali supaya mereka bisa mengajukan "
                "bergabung.")
        if st.button("➕ Buat kelas pertama",
                     key="dosen_buat_kelas_pertama", type="primary"):
            _ke_halaman("kelas_bimbingan_dosen")
        return

    perhatian = kelas.perhatian_hari_ini(dosen)

    st.subheader("Perlu perhatian hari ini")
    k1, k2, k3, k4 = st.columns(4)
    kartu = [
        (k1, "Status merah", perhatian["merah"], "#c62828",
         "Lihat Lampu Lalu Lintas", "dosen_ke_lampu"),
        (k2, "Status kuning", perhatian["kuning"], "#b26a00",
         "Lihat Lampu Lalu Lintas", "dosen_ke_lampu_kuning"),
        (k3, "Permintaan bergabung", perhatian["menunggu"], "#0d9488",
         "Buka Kelas Bimbingan", "dosen_ke_kelas"),
        (k4, "Belum mengisi data", perhatian["belum_ada_data"], "#5b6b7c",
         "Lihat Daftar Mahasiswa", "dosen_ke_daftar_belum"),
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
                else:
                    st.session_state["dosen_filter_status"] = (
                        lampu.STATUS_BELUM)
                    _ke_halaman("daftar_mahasiswa")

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


def hal_ringkasan_kelas(dosen: str) -> None:
    st.title("📊 Ringkasan Kelas")
    st.caption("Ringkasan agregat kelas bimbingan. Tidak ada peringkat "
               "antarmahasiswa; hanya status dan sebaran.")
    catatan_resmi()
    _tombol_kembali()

    if not kelas.daftar_kelas(dosen):
        st.info("Belum ada kelas. Buat kelas di menu Kelas Bimbingan.")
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

    if not ringkas["cukup"]:
        st.warning(lampu.PESAN_AGREGAT_KURANG)
        st.caption("Ringkasan rata-rata dan sebaran predikat akan tampil "
                   f"bila anggota aktif minimal {lampu.MIN_ANGGOTA_AGREGAT} "
                   "orang.")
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
        st.info("Belum ada kelas bimbingan. Buat kelas pertamamu di atas.")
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
                           f"{'BUKA' if status_buka else 'TUTUP'}")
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
        st.info("Belum ada kelas. Buat kelas di menu Kelas Bimbingan.")
        return

    kelas_id = _pilihan_kelas(dosen, KUNCI_FILTER_KELAS)
    daftar = kelas.daftar_mahasiswa_dosen(dosen, kelas_id)
    if not daftar:
        st.info("Belum ada anggota aktif di kelas ini.")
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
    if not tersaring:
        st.warning("Tidak ada mahasiswa yang cocok dengan pencarian/filter.")
        return

    st.dataframe(_tabel_ke_dataframe(tersaring), hide_index=True,
                 width="stretch")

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
        st.info("Pilih mahasiswa dulu di menu Daftar Mahasiswa.")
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
        st.info("Belum ada kelas. Buat kelas di menu Kelas Bimbingan.")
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

    tampil = [m for m in daftar
              if filter_status == "Semua status"
              or m["status"] == filter_status]
    if not daftar:
        st.info("Belum ada anggota aktif di kelas ini.")
        return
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
        st.info("Belum ada kelas. Buat kelas di menu Kelas Bimbingan.")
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
