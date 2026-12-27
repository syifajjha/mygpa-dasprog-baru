"""
kalkulator_ui.py — Halaman-halaman kalkulator Mahasiswa untuk My GPA.

Semua teks, label, dan tampilan ditulis sendiri untuk aplikasi My GPA.
Perhitungan diambil dari modul hitung.py (fungsi murni yang teruji).
Data tiap pengunjung disimpan di SQLite dengan ID tamu (lihat app.py).
"""

from __future__ import annotations

import json

import pandas as pd
import streamlit as st

import data_kampus
import hitung

# Pilihan nilai untuk tabel: "-" berarti belum dinilai.
NILAI_KOSONG = "-"


# Prefiks kunci widget kalkulator (sama dengan daftar di app.py) agar setelah
# reset/impor nilai widget lama tidak menimpa data yang baru dimuat.
def bersihkan_widget() -> None:
    """Hapus semua widget kalkulator dari session_state."""
    prefiks = ("kalk_", "b_", "skala_", "ambang_", "pref_", "tgt_", "na_",
               "whatif_", "ulang_", "fut_", "est_", "editor_", "ip_", "an_",
               "awal_", "gc_", "multi_", "pred_", "sim_", "onb_", "profil_")
    # Kunci inti state & navigasi jangan ikut dihapus.
    jaga = {"kalk_state", "kalk_nim", "kalk_halaman", "_kalk_pindah"}
    for kunci in list(st.session_state.keys()):
        if str(kunci).startswith(prefiks) and str(kunci) not in jaga:
            st.session_state.pop(kunci, None)



def _slug(teks: str) -> str:
    """Slug aman untuk kunci widget Streamlit (huruf kecil, tanpa simbol)."""
    hasil = []
    for ch in str(teks or "").lower():
        hasil.append(ch if ch.isalnum() else "_")
    return "".join(hasil)[:40] or "x"


def _opsi_nilai(skala: dict, kosong: bool = True) -> list[str]:
    opsi = hitung.huruf_terurut(skala)[::-1]  # A, AB, B, ...
    return ([NILAI_KOSONG] if kosong else []) + opsi


def _semester_aktif(state: dict) -> dict:
    for s in state["semester"]:
        if s["id"] == state.get("semester_aktif"):
            return s
    if not state["semester"]:
        state["semester"].append({"id": 1, "label": "Semester 1", "mk": []})
    state["semester_aktif"] = state["semester"][0]["id"]
    return state["semester"][0]


def _label_semester(*args, **kwargs) -> str:
    return ""


def _dari_df_mk(df: pd.DataFrame) -> list[dict]:
    """DataFrame editor -> daftar mata kuliah (nilai '-' menjadi kosong)."""
    hasil = []
    df = df.fillna("")
    for _, r in df.iterrows():
        nama = str(r.get("Mata Kuliah", "") or "").strip()
        try:
            sks = int(float(r.get("SKS", 0) or 0))
        except (TypeError, ValueError):
            sks = 0
        nilai = str(r.get("Nilai", "") or "").strip()
        if nilai == NILAI_KOSONG:
            nilai = ""
        if not nama and sks == 0 and not nilai:
            continue  # buang baris kosong
        hasil.append({"nama": nama, "sks": max(0, sks),
                      "nilai": nilai.upper()})
    return hasil


def _df_mk(daftar: list[dict], skala: dict) -> pd.DataFrame:
    baris = []
    for mk in daftar or []:
        baris.append({
            "Mata Kuliah": mk.get("nama", ""),
            "SKS": int(mk.get("sks", 0) or 0),
            "Nilai": (mk.get("nilai") or NILAI_KOSONG).upper(),
        })
    return pd.DataFrame(baris, columns=["Mata Kuliah", "SKS", "Nilai"])


# ===========================================================================
# 0. ONBOARDING (POPUP LANGKAH 1: FAKULTAS & PROGRAM STUDI)
# ===========================================================================
@st.dialog("Selamat datang di My GPA", width="large")
def popup_onboarding() -> None:
    """Popup pengisian profil awal — Langkah 1: Fakultas & Program Studi.

    Kedua pilihan opsional. Program Studi difilter sesuai Fakultas yang
    dipilih dan kembali "Belum dipilih" bila Fakultas diganti. Data ini hanya
    untuk profil; tidak membuat daftar mata kuliah otomatis.
    """
    st.caption("Langkah 1 — Profil Akademik")
    st.markdown(
        "Pilih fakultas dan program studi agar profil akademikmu tercatat. "
        "**Keduanya opsional** — kamu bisa melewati langkah ini dan "
        "mengubahnya kapan saja di halaman Pengaturan."
    )
    fakultas = st.selectbox(
        "Fakultas", data_kampus.daftar_fakultas(), key="onb_fakultas")
    # Program studi difilter sesuai fakultas; pilihan di-reset saat fakultas berubah.
    daftar_prodi = data_kampus.daftar_prodi(fakultas)
    key_prodi = f"onb_prodi_{_slug(fakultas)}"
    prodi = st.selectbox("Program Studi", daftar_prodi, key=key_prodi)
    if fakultas == data_kampus.BELUM_DIPILIH:
        st.caption("Pilih fakultas dulu untuk melihat daftar program studi.")
    else:
        st.caption(f"{len(daftar_prodi) - 1} program studi tersedia di "
                   f"{fakultas}.")

    c1, c2 = st.columns(2)
    if c1.button("Lewati", width="stretch", key="onb_lewati"):
        st.session_state["_profil_onboarding"] = {"fakultas": "",
                                                  "prodi": ""}
        st.session_state["_profil_selesai"] = True
        st.rerun()
    if c2.button("Simpan profil", type="primary", width="stretch",
                 key="onb_simpan"):
        fak, prd = data_kampus.rapikan_profil(fakultas, prodi)
        st.session_state["_profil_onboarding"] = {"fakultas": fak,
                                                  "prodi": prd}
        st.session_state["_profil_selesai"] = True
        st.rerun()


def profil_dari_state(state: dict) -> dict:
    """Mengambil profil (fakultas, prodi) dari state dengan aman."""
    profil = state.get("profil") if isinstance(state.get("profil"), dict) else {}
    fak = str(profil.get("fakultas", "") or "")
    prd = str(profil.get("prodi", "") or "")
    return {"fakultas": fak, "prodi": prd}


# ===========================================================================
# 1. BERANDA
# ===========================================================================
def halaman_beranda(state: dict, simpan, pilih_halaman) -> None:
    st.title("🎓 My GPA")
    st.caption("Kalkulator nilai, IP, IPK, dan target akademik untuk mahasiswa "
               "Universitas Muhammadiyah Surakarta.")
    st.markdown(
        "Hitung IP semester dan IPK otomatis, simulasikan perubahan nilai, "
        "rencanakan semester depan, dan pantau kesiapan kelulusanmu — "
        "semua data tersimpan otomatis di perangkat ini."
    )

    profil = profil_dari_state(state)
    st.info(f"Profil akademik: **{data_kampus.label_profil(profil)}** — "
            "ubah di halaman Pengaturan.")

    st.subheader("Aksi cepat")
    c1, c2, c3, c4 = st.columns(4)
    if c1.button("📝 IP Semester", width="stretch"):
        pilih_halaman("IP Semester")
    if c2.button("📈 Dashboard", width="stretch"):
        pilih_halaman("Dashboard")
    if c3.button("🎯 Target Akademik", width="stretch"):
        pilih_halaman("Target Akademik")
    if c4.button("🧮 Nilai Akhir", width="stretch"):
        pilih_halaman("Nilai Akhir")

    st.divider()
    st.subheader("Pengaturan awal")
    st.caption("Atur sekali di sini. Semua bisa diubah kapan pun di halaman "
               "Target Akademik dan Pengaturan. Sesuaikan dengan aturan kampus.")
    t = state["target"]
    with st.form("form_awal"):
        k1, k2 = st.columns(2)
        semester = k1.number_input("Semester saat ini", min_value=1, max_value=14,
                                   value=int(t.get("semester_saat_ini", 1)),
                                   step=1, key="awal_semester")
        target_ipk = k2.number_input("Target IPK", min_value=0.0, max_value=4.0,
                                     value=float(t.get("ipk", 3.5)), step=0.01,
                                     format="%.2f", key="awal_target_ipk")
        k3, k4 = st.columns(2)
        aturan = state["pengaturan"]["syarat_predikat"]
        opsi_pred = [data_kampus.BELUM_DIPILIH] + [r["Predikat"] for r in aturan]
        idx_pred = (opsi_pred.index(t.get("predikat"))
                    if t.get("predikat") in opsi_pred else 0)
        predikat_pilih = k3.selectbox("Target predikat kelulusan", opsi_pred,
                                      index=idx_pred, key="awal_predikat")
        predikat = ("" if predikat_pilih == data_kampus.BELUM_DIPILIH
                    else predikat_pilih)
        semester_lulus = k4.number_input(
            "Target semester lulus", min_value=4, max_value=20,
            value=int(t.get("semester_lulus", 8)), step=1, key="awal_semester_lulus")
        simpan_awal = st.form_submit_button("💾 Simpan pengaturan awal",
                                            type="primary")
    if simpan_awal:
        t["semester_saat_ini"] = int(semester)
        t["ipk"] = float(target_ipk)
        t["predikat"] = predikat
        t["semester_lulus"] = int(semester_lulus)
        simpan(state)
        st.success("Pengaturan awal disimpan.")

    st.divider()
    st.subheader("Isi aplikasi")
    fitur = [
        ("Dashboard", "Ringkasan IP, IPK, target, dan grafik tren."),
        ("IP Semester", "Tambah semester & mata kuliah, IP terhitung langsung."),
        ("IPK Kumulatif", "IPK semua semester + rekap per semester."),
        ("Nilai Akhir", "Nilai akhir dari komponen dan nilai minimum per huruf."),
        ("Simulator", "What-if nilai, prediksi IPK, dan simulasi mengulang."),
        ("Target Akademik", "Target IP, IPK, predikat, dan estimasi semester."),
        ("Perencana", "Rencana semester depan & proyeksi IPK."),
        ("Analisis", "Kontribusi mata kuliah, sensitivitas, distribusi nilai."),
        ("Pengaturan", "Skala bobot, ambang nilai, batas SKS, ekspor/impor data."),
    ]
    for i in range(0, len(fitur), 3):
        kolom = st.columns(3)
        for j, (nama, ket) in enumerate(fitur[i:i + 3]):
            with kolom[j]:
                with st.container(border=True):
                    st.markdown(f"**{nama}**")
                    st.caption(ket)
    st.info("Catatan: skala bobot, ambang nilai, batas SKS, dan syarat predikat "
            "adalah nilai default — sesuaikan dengan aturan kampus di halaman "
            "Pengaturan.")


# ===========================================================================
# 2. DASHBOARD
# ===========================================================================
def halaman_dashboard(state: dict) -> None:
    st.title("📈 Dashboard")
    st.caption("Ringkasan akademik dari seluruh semester yang kamu isi.")
    profil = profil_dari_state(state)
    p1, p2 = st.columns(2)
    p1.metric("Fakultas", profil["fakultas"] or data_kampus.BELUM_DIPILIH)
    p2.metric("Program Studi", profil["prodi"] or data_kampus.BELUM_DIPILIH)
    if not profil["fakultas"] and not profil["prodi"]:
        st.caption("Lengkapi profil akademik di halaman Pengaturan (opsional).")
    peng = state["pengaturan"]
    skala = peng["skala"]
    des = int(peng.get("desimal", 2))
    target = state["target"]

    urut = sorted(state["semester"], key=lambda s: s.get("id", 0))
    aktif = next((s for s in urut if s["id"] == state.get("semester_aktif")),
                 urut[-1] if urut else {"mk": []})
    ip_aktif = hitung.ip_semester(aktif.get("mk", []), skala)
    cum = hitung.ipk_kumulatif(state["semester"], skala)
    sks_depan = float(target.get("sks_depan", 20) or 20)
    target_ipk = float(target.get("ipk", 3.5) or 0)
    rencana = hitung.ip_dibutuhkan_target(target_ipk, cum["total_sks"],
                                          cum["total_mutu"], sks_depan,
                                          max(skala.values()))
    selisih = (target_ipk - cum["ipk"]) if cum["ipk"] is not None else None

    k = st.columns(4)
    k[0].metric("IP semester aktif", hitung.fmt(ip_aktif["ip"], des))
    k[1].metric("IPK kumulatif", hitung.fmt(cum["ipk"], des))
    k[2].metric("Total SKS", hitung.fmt(cum["total_sks"], 0)
                if cum["total_sks"] else "0")
    k[3].metric("Target IPK", hitung.fmt(target_ipk, des))
    k2 = st.columns(4)
    k2[0].metric("IP dibutuhkan semester depan",
                 hitung.fmt(rencana["ip_dibutuhkan"], des)
                 if rencana["bisa"] else ">4.00")
    k2[1].metric("IPK maksimum", hitung.fmt(rencana["ipk_maksimum"], des))
    k2[2].metric("Selisih ke target",
                 ("+" if (selisih or 0) >= 0 else "") + hitung.fmt(selisih, des)
                 if selisih is not None else "—")
    k2[3].metric("Predikat",
                 hitung.predikat_dari_ipk(cum["ipk"],
                                          peng["syarat_predikat"]))

    if cum["ipk"] is None:
        st.info("Belum ada nilai yang bisa dihitung. Isi nilai mata kuliah di "
                "halaman **IP Semester**.")

    st.subheader("Ringkasan Cerdas")
    for kalimat in hitung.ringkasan_cerdas(state["semester"], skala,
                                           target_ipk, sks_depan):
        st.markdown(f"- {kalimat}")

    st.subheader("Grafik IP per Semester")
    rekap = hitung.rekap_per_semester(state["semester"], skala)
    if len(rekap) and any(r["ip"] is not None for r in rekap):
        df = pd.DataFrame({
            "Semester": [r["label"] for r in rekap],
        })
        df["IP Semester"] = [r["ip"] for r in rekap]
        df["IPK Kumulatif"] = [r["ipk"] for r in rekap]
        df["Target IPK"] = [target_ipk for _ in rekap]
        st.line_chart(df.set_index("Semester"), height=320)
        st.caption("Garis putus-putus tidak tersedia di grafik bawaan; garis "
                   "Target IPK ditampilkan sebagai garis mendatar.")
    else:
        st.info("Grafik muncul setelah ada minimal satu semester bernilai.")


# ===========================================================================
# 3. IP SEMESTER
# ===========================================================================
def halaman_ip(state: dict, simpan) -> None:
    st.title("📝 IP Semester")
    st.caption("Pilih semester, lalu tambah atau hapus mata kuliah. IP dihitung "
               "otomatis setiap ada perubahan.")
    peng = state["pengaturan"]
    skala = peng["skala"]
    des = int(peng.get("desimal", 2))

    urut = sorted(state["semester"], key=lambda s: s.get("id", 0))
    label_ke_id = {s["label"]: s["id"] for s in urut}
    if not urut:
        state["semester"].append({"id": 1, "label": "Semester 1", "mk": []})
        urut = state["semester"]
        label_ke_id = {s["label"]: s["id"] for s in urut}
    aktif_id = state.get("semester_aktif", urut[0]["id"])
    label_aktif = next((s["label"] for s in urut if s["id"] == aktif_id),
                       urut[0]["label"])

    c1, c2, c3, c4 = st.columns([2, 1, 1, 1])
    pilih = c1.selectbox("Semester aktif", list(label_ke_id.keys()),
                         index=list(label_ke_id.values()).index(aktif_id),
                         key="ip_pilih_semester")
    if label_ke_id[pilih] != state.get("semester_aktif"):
        state["semester_aktif"] = label_ke_id[pilih]
        simpan(state)
        st.rerun()
    if c2.button("＋ Semester baru", width="stretch"):
        next_id = max((s["id"] for s in state["semester"]), default=0) + 1
        state["semester"].append({"id": next_id,
                                  "label": f"Semester {next_id}", "mk": []})
        state["semester_aktif"] = next_id
        simpan(state)
        st.rerun()
    if c3.button("＋ Semester antara", width="stretch"):
        # Semester antara memakai id desimal .5 setelah semester ganjil
        id_antara = None
        for kandidat in (2.5, 4.5, 6.5, 8.5):
            if not any(s["id"] == kandidat for s in state["semester"]):
                id_antara = kandidat
                break
        if id_antara is None:
            st.toast("Semua semester antara yang tersedia sudah ditambahkan.")
        else:
            state["semester"].append({"id": id_antara,
                                      "label": f"Semester Antara {id_antara}",
                                      "mk": []})
            state["semester_aktif"] = id_antara
            simpan(state)
            st.rerun()
    if c4.button("🗑️ Hapus semester ini", width="stretch"):
        if len(state["semester"]) <= 1:
            st.warning("Minimal harus ada satu semester.")
        else:
            state["semester"] = [s for s in state["semester"]
                                 if s["id"] != aktif_id]
            state["semester_aktif"] = state["semester"][0]["id"]
            simpan(state)
            st.rerun()

    aktif = next(s for s in state["semester"] if s["id"] == state["semester_aktif"])

    st.markdown(f"#### {aktif['label']}")
    df_awal = _df_mk(aktif.get("mk", []), skala)
    df_edit = st.data_editor(
        df_awal,
        num_rows="dynamic",
        hide_index=True,
        width="stretch",
        key=f"editor_mk_{aktif['id']}_{state.get('_revisi_editor', 0)}",
        column_config={
            "Mata Kuliah": st.column_config.TextColumn("Mata Kuliah"),
            "SKS": st.column_config.NumberColumn("SKS", min_value=0,
                                                 max_value=24, step=1),
            "Nilai": st.column_config.SelectboxColumn(
                "Nilai", options=_opsi_nilai(skala, True)),
        },
    )
    mk_baru = _dari_df_mk(df_edit)
    if mk_baru != aktif.get("mk", []):
        aktif["mk"] = mk_baru
        simpan(state)

    hasil = hitung.ip_semester(aktif.get("mk", []), skala)
    k1, k2, k3 = st.columns(3)
    k1.metric("IP semester ini", hitung.fmt(hasil["ip"], des))
    k2.metric("SKS bernilai", f"{hasil['sks_bernilai']:g}")
    k3.metric("Total mutu", hitung.fmt(hasil["total_mutu"], des))
    if hasil["ip"] is None:
        st.info("Belum ada mata kuliah bernilai. Pilih nilai huruf (A–E) untuk "
                "menghitung IP; biarkan '-' bila nilainya belum keluar.")
    total_sks = hitung.total_sks_semester(aktif.get("mk", []))
    st.caption("Total SKS semester ini: "
               f"{total_sks:g} SKS. "
               "Kosongkan nilai ('-') untuk mata kuliah yang belum keluar nilainya.")
    # Peringatan beban SKS berdasarkan batas di halaman Pengaturan.
    if total_sks > 0:
        is_antara = not float(aktif["id"]).is_integer()
        try:
            nomor_sem = int(float(aktif["id"]))
        except (TypeError, ValueError):
            nomor_sem = 1
        if is_antara:
            batas = float(peng.get("batas_sks_antara", 9))
            nama_batas = "semester antara"
        elif nomor_sem <= 2:
            batas = float(peng.get("batas_sks_tpb", 20))
            nama_batas = "semester awal (TPB)"
        else:
            batas = float(peng.get("batas_sks_maks", 24))
            nama_batas = "semester 3+"
        batas_normal = float(peng.get("batas_sks_normal", 20))
        if total_sks > batas:
            st.error(f"Beban {total_sks:g} SKS melebihi batas maksimum {nama_batas} "
                     f"({batas:g} SKS). Sesuaikan dengan aturan kampus.")
        elif not is_antara and total_sks > batas_normal:
            st.warning(f"Beban {total_sks:g} SKS di atas beban normal "
                       f"({batas_normal:g} SKS) — biasanya perlu persetujuan "
                       "pembimbing akademik.")


# ===========================================================================
# 4. IPK KUMULATIF
# ===========================================================================
def halaman_ipk(state: dict) -> None:
    st.title("🎓 IPK Kumulatif")
    st.caption("IPK dihitung dari seluruh semester. Mata kuliah dengan nama yang "
               "sama dihitung sekali memakai percobaan terakhir.")
    peng = state["pengaturan"]
    skala = peng["skala"]
    des = int(peng.get("desimal", 2))
    cum = hitung.ipk_kumulatif(state["semester"], skala)

    k1, k2, k3 = st.columns(3)
    k1.metric("IPK", hitung.fmt(cum["ipk"], des))
    k2.metric("Total SKS", f"{cum['total_sks']:g}")
    k3.metric("Jumlah Mata Kuliah", cum["jumlah_mk"])
    if cum["ipk"] is None:
        st.info("Belum ada nilai yang bisa dihitung.")

    st.subheader("Rekap per Semester")
    rekap = hitung.rekap_per_semester(state["semester"], skala)
    if rekap:
        df = pd.DataFrame([{
            "Semester": r["label"],
            "SKS": f"{r['sks']:g}",
            "IP Semester": hitung.fmt(r["ip"], des),
            "IPK Kumulatif": hitung.fmt(r["ipk"], des),
        } for r in rekap])
        st.dataframe(df, hide_index=True, width="stretch")
    else:
        st.info("Belum ada semester.")


# ===========================================================================
# 5. NILAI AKHIR & NILAI MINIMUM
# ===========================================================================
def _komponen_df(komponen: list[dict]) -> pd.DataFrame:
    return pd.DataFrame(komponen or [],
                        columns=["Komponen", "Bobot (%)", "Nilai (0-100)"])


def _komponen_dari_df(df: pd.DataFrame) -> list[dict]:
    hasil = []
    df = df.fillna("")
    for _, r in df.iterrows():
        nama = str(r.get("Komponen", "") or "").strip()
        bobot_raw = r.get("Bobot (%)", 0)
        nilai_raw = r.get("Nilai (0-100)", "")
        try:
            bobot = float(bobot_raw or 0)
        except (TypeError, ValueError):
            bobot = 0.0
        nilai = None
        if str(nilai_raw).strip() != "":
            try:
                nilai = float(nilai_raw)
            except (TypeError, ValueError):
                nilai = None
        if not nama and bobot == 0 and nilai is None:
            continue
        hasil.append({"Komponen": nama, "Bobot (%)": bobot,
                      "Nilai (0-100)": nilai if nilai is not None else ""})
    return hasil


def halaman_nilai_akhir(state: dict, simpan) -> None:
    st.title("🧮 Nilai Akhir & Nilai Minimum")
    st.caption("Susun komponen penilaian mata kuliah (bobot persen dan nilai "
               "0–100). Nilai akhir, indeks huruf, dan nilai minimum dihitung "
               "otomatis.")
    peng = state["pengaturan"]
    skala = peng["skala"]
    ambang = peng["ambang"]
    des = int(peng.get("desimal", 2))
    info = state["nilai_akhir"]

    c1, c2 = st.columns(2)
    nama = c1.text_input("Nama mata kuliah (opsional)", value=info.get("nama", ""),
                         key="na_nama")
    sks = c2.number_input("SKS", min_value=1, max_value=24,
                          value=int(info.get("sks", 3) or 3), step=1,
                          key="na_sks")
    if nama != info.get("nama", "") or int(sks) != int(info.get("sks", 3) or 3):
        info["nama"] = nama
        info["sks"] = int(sks)
        simpan(state)

    df_komp = st.data_editor(
        _komponen_df(info.get("komponen", [])),
        num_rows="dynamic",
        hide_index=True,
        width="stretch",
        key="editor_komponen",
        column_config={
            "Komponen": st.column_config.TextColumn("Komponen"),
            "Bobot (%)": st.column_config.NumberColumn("Bobot (%)", min_value=0,
                                                       max_value=100, step=1),
            "Nilai (0-100)": st.column_config.NumberColumn(
                "Nilai (0-100)", min_value=0, max_value=100, step=1),
        },
    )
    komp_baru = _komponen_dari_df(df_komp)
    if komp_baru != info.get("komponen", []):
        info["komponen"] = komp_baru
        simpan(state)

    hasil = hitung.hitung_nilai_akhir(info.get("komponen", []))
    indeks = hitung.konversi_huruf(hasil["nilai_akhir"], ambang)
    status = ("Lengkap" if hasil["lengkap"]
              else "Belum lengkap" if hasil["ada_komponen"] else "—")
    k1, k2, k3 = st.columns(3)
    k1.metric("Nilai akhir", hitung.fmt(hasil["nilai_akhir"], des))
    k2.metric("Indeks huruf", indeks)
    k3.metric("Status", status)

    if hasil["status_bobot"] == "pas":
        st.success(hasil["pesan_bobot"])
    elif hasil["status_bobot"] == "lebih":
        st.error(hasil["pesan_bobot"])
    elif hasil["ada_komponen"]:
        st.warning(hasil["pesan_bobot"])
    else:
        st.info("Tambahkan komponen penilaian terlebih dahulu.")

    st.subheader("Kontribusi tiap komponen")
    if hasil["rincian"]:
        df_kont = pd.DataFrame([{
            "Komponen": r["Komponen"],
            "Bobot (%)": f"{r['Bobot (%)']:g}",
            "Nilai": hitung.fmt(r["Nilai (0-100)"], 0) if r["Sudah Dinilai"] else "belum ada",
            "Kontribusi": hitung.fmt(r["Kontribusi"], des),
            "% dari nilai akhir": (f"{r['Persen']:.1f}%" if r["Persen"] is not None else "—"),
        } for r in hasil["rincian"]])
        st.dataframe(df_kont, hide_index=True, width="stretch")
    else:
        st.caption("Belum ada komponen.")

    st.subheader("Nilai minimum yang dibutuhkan")
    st.caption("Nilai rata-rata yang dibutuhkan pada komponen yang belum keluar "
               "untuk mencapai tiap huruf. Ambang huruf dapat diubah di halaman "
               "Pengaturan (sesuaikan dengan aturan kampus).")
    rows = hitung.nilai_minimum_dibutuhkan(info.get("komponen", []), ambang, skala)
    df_min = pd.DataFrame([{
        "Huruf": r["Huruf"],
        "Ambang": f"{r['Ambang']:g}",
        "Nilai rata-rata dibutuhkan": (
            r["Pesan"] if r["Status"] in ("tidak_mungkin", "tercapai", "selesai")
            else f"{r['Nilai Minimum']:.2f}"),
    } for r in rows])
    st.dataframe(df_min, hide_index=True, width="stretch")


# ===========================================================================
# 6. SIMULATOR
# ===========================================================================
def halaman_simulator(state: dict, simpan) -> None:
    st.title("🧪 Simulator")
    st.caption("Coba berbagai skenario tanpa mengubah data asli milikmu.")
    peng = state["pengaturan"]
    skala = peng["skala"]
    ambang = peng["ambang"]
    des = int(peng.get("desimal", 2))
    urut = sorted(state["semester"], key=lambda s: s.get("id", 0))
    aktif = next((s for s in urut if s["id"] == state.get("semester_aktif")),
                 urut[-1] if urut else {"id": 1, "label": "Semester 1", "mk": []})

    tab1, tab2, tab3, tab4 = st.tabs(
        ["Ubah nilai (what-if)", "IPK semester depan", "Mengulang mata kuliah",
         "Slider nilai akhir"])

    # (a) What-if nilai huruf semester aktif --------------------------------
    with tab1:
        st.subheader("What-if: ubah nilai di semester aktif")
        mk_aktif = aktif.get("mk", []) or []
        if not mk_aktif:
            st.info("Belum ada mata kuliah di semester aktif.")
        else:
            overrides = state.setdefault("whatif", {})
            baru = dict(overrides)
            for i, mk in enumerate(mk_aktif):
                nama_mk = mk.get("nama") or f"Mata kuliah {i + 1}"
                nilai_awal = mk.get("nilai") or NILAI_KOSONG
                pilihan = (nilai_awal if nilai_awal in _opsi_nilai(skala)
                           else NILAI_KOSONG)
                c1, c2, c3 = st.columns([3, 1.2, 1.5])
                c1.markdown(f"**{nama_mk}** · {mk.get('sks', 0)} SKS")
                c2.caption(f"Nilai sekarang: {nilai_awal}")
                pilih_nilai = c3.selectbox(
                    "Nilai simulasi", _opsi_nilai(skala),
                    index=_opsi_nilai(skala).index(pilihan),
                    key=f"whatif_{aktif['id']}_{i}",
                    label_visibility="collapsed")
                if pilih_nilai == nilai_awal and str(i) in baru:
                    baru.pop(str(i), None)
                elif pilih_nilai != nilai_awal:
                    baru[str(i)] = pilih_nilai
            if baru != overrides:
                state["whatif"] = baru
                simpan(state)
            hasil = hitung.simulasi_whatif(mk_aktif, skala, baru)
            k1, k2, k3 = st.columns(3)
            k1.metric("IP semester awal", hitung.fmt(hasil["ip_awal"], des))
            k2.metric("IP setelah perubahan", hitung.fmt(hasil["ip_setelah"], des))
            delta = hasil["perubahan"]
            k3.metric("Perubahan",
                      ("+" if (delta or 0) >= 0 else "") + hitung.fmt(delta, des)
                      if delta is not None else "—")
            if st.button("↺ Reset simulasi what-if", key="reset_whatif"):
                state["whatif"] = {}
                simpan(state)
                st.rerun()

    # (b) Simulasi IPK semester depan ---------------------------------------
    with tab2:
        st.subheader("Simulasi IPK semester depan")
        cum = hitung.ipk_kumulatif(state["semester"], skala)
        st.caption(f"IPK saat ini {hitung.fmt(cum['ipk'], des)} · "
                   f"{cum['total_sks']:g} SKS")
        c1, c2 = st.columns(2)
        sks_depan = c1.number_input("SKS semester depan", min_value=1,
                                    max_value=30, value=20, step=1,
                                    key="fut_sks")
        custom = c2.number_input("Skenario IP custom", min_value=0.0,
                                 max_value=float(max(skala.values())),
                                 value=3.30, step=0.01, format="%.2f",
                                 key="fut_custom")
        bobot_maks = max(float(v) for v in skala.values())
        skenario = [3.00, 3.50, 4.00, custom]
        rows = []
        for ip in skenario:
            h = hitung.ipk_semester_depan(cum["total_sks"], cum["total_mutu"],
                                          sks_depan, ip)
            rows.append({"IP semester depan": f"{ip:.2f}",
                         "IPK menjadi": hitung.fmt(h["ipk"], des)})
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        if cum["ipk"] is None:
            st.info("Isi nilai terlebih dahulu agar simulasi bermakna.")

    # (c) Mengulang mata kuliah ---------------------------------------------
    with tab3:
        st.subheader("Simulasi mengulang mata kuliah")
        semua = hitung.semua_mk(state["semester"])
        if not semua:
            st.info("Belum ada mata kuliah.")
        else:
            label = [f"{m['sem_label']} — {m['nama'] or '(tanpa nama)'} "
                     f"({m['nilai'] or '-'}, {m['sks']} SKS)" for m in semua]
            idx_mk = st.selectbox("Pilih mata kuliah", range(len(semua)),
                                  format_func=lambda i: label[i],
                                  key="ulang_mk")
            c1, c2 = st.columns(2)
            nilai_baru = c1.selectbox("Nilai baru", _opsi_nilai(skala, False),
                                      index=len(_opsi_nilai(skala, False)) - 1,
                                      key="ulang_nilai")
            mode = c2.radio("Mode", ["ganti", "rata-rata"],
                            format_func=lambda m: ("Ganti nilai" if m == "ganti"
                                                   else "Rata-rata nilai lama & baru"),
                            horizontal=True, key="ulang_mode")
            m = semua[idx_mk]
            hasil = hitung.simulasi_ulang(state["semester"], skala,
                                          m["sem_id"], m["indeks"], nilai_baru, mode)
            k1, k2 = st.columns(2)
            k1.metric("IPK sekarang", hitung.fmt(hasil["ipk_sekarang"], des))
            k2.metric("IPK jika diulang", hitung.fmt(hasil["ipk_baru"], des))
            st.caption('"Ganti nilai": nilai baru menggantikan nilai lama. '
                       '"Rata-rata": nilai lama dan baru dirata-ratakan.')
            if hasil["pesan"]:
                st.info(hasil["pesan"])

    # (d) Slider komponen nilai akhir ---------------------------------------
    with tab4:
        st.subheader("Slider komponen nilai akhir")
        info = state["nilai_akhir"]
        komp = info.get("komponen", [])
        if not komp:
            st.info("Tambahkan komponen di halaman Nilai Akhir terlebih dahulu.")
        else:
            simulasi = []
            for i, k in enumerate(komp):
                nama_k = k.get("Komponen") or f"Komponen {i + 1}"
                awal = k.get("Nilai (0-100)", "")
                try:
                    awal = float(awal) if str(awal).strip() != "" else 70.0
                except (TypeError, ValueError):
                    awal = 70.0
                nilai_sim = st.slider(
                    f"{nama_k} — bobot {float(k.get('Bobot (%)', 0) or 0):g}%",
                    0.0, 100.0, min(100.0, max(0.0, awal)), 1.0,
                    key=f"slider_komp_{i}")
                simulasi.append({"Komponen": nama_k,
                                 "Bobot (%)": k.get("Bobot (%)", 0),
                                 "Nilai (0-100)": nilai_sim})
            asli = hitung.hitung_nilai_akhir(komp)
            hasil_sim = hitung.hitung_nilai_akhir(simulasi)
            k1, k2 = st.columns(2)
            k1.metric("Nilai akhir awal",
                      hitung.fmt(asli["nilai_akhir"], des))
            k2.metric("Nilai akhir simulasi",
                      hitung.fmt(hasil_sim["nilai_akhir"], des))
            st.caption("Data asli tidak berubah. Indeks simulasi: "
                       f"**{hitung.konversi_huruf(hasil_sim['nilai_akhir'], ambang)}**")


# ===========================================================================
# 7. TARGET AKADEMIK
# ===========================================================================
def halaman_target(state: dict, simpan) -> None:
    st.title("🎯 Target Akademik")
    st.caption("Rencanakan target IP semester ini, IPK, predikat, dan semester "
               "lulus. Sesuaikan aturan dengan kampusmu.")
    peng = state["pengaturan"]
    skala = peng["skala"]
    des = int(peng.get("desimal", 2))
    t = state["target"]
    urut = sorted(state["semester"], key=lambda s: s.get("id", 0))
    aktif = next((s for s in urut if s["id"] == state.get("semester_aktif")),
                 urut[-1] if urut else {"mk": []})
    cum = hitung.ipk_kumulatif(state["semester"], skala)

    tab1, tab2, tab3, tab4 = st.tabs(
        ["Target IP semester", "Target IPK", "Target predikat & lulus",
         "Estimasi semester"])

    with tab1:
        st.subheader("Target IP semester aktif")
        st.caption("Mata kuliah dengan nilai '-' (belum dinilai) di halaman IP "
                   "Semester dihitung di sini.")
        target_ip = st.number_input("Target IP semester ini", min_value=0.0,
                                    max_value=float(max(skala.values())),
                                    value=float(t.get("ip_semester", 3.5) or 3.5),
                                    step=0.01, format="%.2f",
                                    key="tgt_ip")
        if abs(target_ip - float(t.get("ip_semester", 0))) > 1e-9:
            t["ip_semester"] = float(target_ip)
            simpan(state)
        hasil = hitung.target_ip_semester(aktif.get("mk", []), skala, target_ip)
        st.metric("Rata-rata bobot dibutuhkan (matkul belum dinilai)",
                  hitung.fmt(hasil["dibutuhkan"], des)
                  if hasil["dibutuhkan"] is not None else "—")
        if hasil["pesan"]:
            st.info(hasil["pesan"])
        st.caption("Gunakan titik (.) untuk angka desimal, contoh 3.50.")

    with tab2:
        st.subheader("Target & IPK maksimum")
        st.caption(f"IPK saat ini {hitung.fmt(cum['ipk'], des)} · "
                   f"{cum['total_sks']:g} SKS")
        c1, c2 = st.columns(2)
        target_ipk = c1.number_input("Target IPK akhir", min_value=0.0,
                                     max_value=float(max(skala.values())),
                                     value=float(t.get("ipk", 3.5) or 3.5),
                                     step=0.01, format="%.2f", key="tgt_ipk")
        sks_depan = c2.number_input("SKS yang akan ditempuh", min_value=1,
                                    max_value=30,
                                    value=int(t.get("sks_depan", 20) or 20),
                                    step=1, key="tgt_sks_depan")
        if (abs(target_ipk - float(t.get("ipk", 0))) > 1e-9
                or int(sks_depan) != int(t.get("sks_depan", 20) or 20)):
            t["ipk"] = float(target_ipk)
            t["sks_depan"] = int(sks_depan)
            simpan(state)
        hasil = hitung.ip_dibutuhkan_target(target_ipk, cum["total_sks"],
                                            cum["total_mutu"], sks_depan,
                                            max(float(v) for v in skala.values()))
        k1, k2 = st.columns(2)
        k1.metric("IP dibutuhkan semester depan",
                  hitung.fmt(hasil["ip_dibutuhkan"], des)
                  if hasil["bisa"] else ">4.00")
        k2.metric("IPK maksimum bisa dicapai",
                  hitung.fmt(hasil["ipk_maksimum"], des))
        if hasil["pesan"]:
            (st.success if hasil["bisa"] else st.warning)(hasil["pesan"])

    with tab3:
        st.subheader("Target predikat & semester lulus")
        aturan = peng["syarat_predikat"]
        opsi = [""] + [r["Predikat"] for r in aturan]
        idx = opsi.index(t["predikat"]) if t.get("predikat") in opsi else 0
        pred = st.selectbox("Target predikat kelulusan", opsi, index=idx,
                            key="tgt_pred")
        semester_lulus = st.number_input("Target semester lulus", min_value=4,
                                         max_value=20,
                                         value=int(t.get("semester_lulus", 8)),
                                         step=1, key="tgt_sem_lulus")
        if pred != t.get("predikat") or int(semester_lulus) != int(t.get("semester_lulus", 8)):
            t["predikat"] = pred
            t["semester_lulus"] = int(semester_lulus)
            simpan(state)
        sem_berjalan = int(t.get("semester_saat_ini", 1) or 1)
        if sem_berjalan >= int(semester_lulus):
            st.caption("Kamu sudah mencapai atau melewati target semester lulus.")
        else:
            st.caption(f"Sisa {int(semester_lulus) - sem_berjalan} semester menuju "
                       "target semester lulus.")
        st.markdown("**IPK yang dibutuhkan per predikat**")
        rows = hitung.tabel_predikat(cum["ipk"], sem_berjalan, aturan)
        st.dataframe(pd.DataFrame([{
            "Predikat": r["Predikat"],
            "Syarat IPK": r["Syarat IPK"],
            "Syarat Semester": r["Syarat Semester"],
            "Status kamu": r["Status"],
        } for r in rows]), hide_index=True, width="stretch")
        st.caption("Syarat predikat adalah default — sesuaikan dengan aturan "
                   "kampus di halaman Pengaturan.")

    with tab4:
        st.subheader("Estimasi berapa semester dibutuhkan")
        st.caption("Dipakai bila target IPK belum tercapai dalam satu semester.")
        c1, c2 = st.columns(2)
        asumsi_ip = c1.number_input("Asumsi IP rata-rata per semester",
                                    min_value=0.0,
                                    max_value=float(max(skala.values())),
                                    value=3.50, step=0.01, format="%.2f",
                                    key="est_ip")
        sks_per = c2.number_input("SKS per semester (asumsi)", min_value=1,
                                  max_value=30, value=20, step=1, key="est_sks")
        target_ipk = float(t.get("ipk", 3.5) or 3.5)
        hasil = hitung.estimasi_semester(target_ipk, cum["total_sks"],
                                         cum["total_mutu"], asumsi_ip, sks_per)
        if hasil["semester"] is None:
            st.warning(hasil["pesan"])
        elif hasil["semester"] == 0:
            st.success(hasil["pesan"])
        else:
            st.metric("Estimasi semester dibutuhkan", f"{hasil['semester']} semester")
            st.info(hasil["pesan"])


# ===========================================================================
# 8. PERENCANA
# ===========================================================================
def halaman_perencana(state: dict, simpan) -> None:
    st.title("🗓️ Perencana")
    st.caption("Susun rencana mata kuliah semester depan dan lihat proyeksi IPK "
               "beberapa semester ke depan.")
    skala = state["pengaturan"]["skala"]
    des = int(state["pengaturan"].get("desimal", 2))

    tab1, tab2 = st.tabs(["Rencana semester depan", "Proyeksi multisemester"])

    with tab1:
        st.subheader("Rencana mata kuliah semester depan")
        df_awal = _df_mk(state.get("rencana", []), skala)
        df_edit = st.data_editor(
            df_awal, num_rows="dynamic", hide_index=True, width="stretch",
            key="editor_rencana",
            column_config={
                "Mata Kuliah": st.column_config.TextColumn("Mata Kuliah"),
                "SKS": st.column_config.NumberColumn("SKS", min_value=0,
                                                     max_value=24, step=1),
                "Nilai": st.column_config.SelectboxColumn(
                    "Nilai", options=_opsi_nilai(skala, True)),
            },
        )
        rencana_baru = _dari_df_mk(df_edit)
        if rencana_baru != state.get("rencana", []):
            state["rencana"] = rencana_baru
            simpan(state)
        hasil = hitung.rencana_ip(rencana_baru, skala)
        st.metric("IP rencana", hitung.fmt(hasil["ip"], des))
        if hasil["ip"] is None:
            st.caption("Isi nilai huruf pada rencana untuk melihat IP rencana.")

    with tab2:
        st.subheader("Proyeksi IPK multisemester")
        cum = hitung.ipk_kumulatif(state["semester"], skala)
        st.caption(f"Dimulai dari kondisi saat ini: IPK "
                   f"{hitung.fmt(cum['ipk'], des)} · {cum['total_sks']:g} SKS")
        df_multi = pd.DataFrame(
            state.get("rencana_multi", []) or [{"label": "", "sks": 20, "ip": 3.5}],
            columns=["label", "sks", "ip"])
        df_edit = st.data_editor(
            df_multi, num_rows="dynamic", hide_index=True, width="stretch",
            key="editor_multi",
            column_config={
                "label": st.column_config.TextColumn("Label semester"),
                "sks": st.column_config.NumberColumn("SKS", min_value=0,
                                                     max_value=30, step=1),
                "ip": st.column_config.NumberColumn("Target IP", min_value=0.0,
                                                    max_value=4.0, step=0.01,
                                                    format="%.2f"),
            },
        )
        multi_baru = []
        for _, r in df_edit.fillna("").iterrows():
            label_m = str(r.get("label", "") or "").strip()
            try:
                sks_m = int(float(r.get("sks", 0) or 0))
            except (TypeError, ValueError):
                sks_m = 0
            try:
                ip_m = float(r.get("ip", 0) or 0)
            except (TypeError, ValueError):
                ip_m = 0.0
            if label_m or sks_m:
                multi_baru.append({"label": label_m, "sks": sks_m, "ip": ip_m})
        if multi_baru != state.get("rencana_multi", []):
            state["rencana_multi"] = multi_baru
            simpan(state)
        proyeksi = hitung.proyeksi_multisemester(state["semester"], skala,
                                                  multi_baru)
        df_proy = pd.DataFrame([{
            "Semester rencana": p["Label"],
            "SKS": f"{p['SKS']:g}",
            "Target IP": (f"{p['Target IP']:.2f}" if p["Target IP"] is not None else "—"),
            "Proyeksi IPK": hitung.fmt(p["Proyeksi IPK"], des),
        } for p in proyeksi])
        st.dataframe(df_proy, hide_index=True, width="stretch")
        grafik = pd.DataFrame([{
            "Skenario": p["Label"],
            "Proyeksi IPK": p["Proyeksi IPK"],
        } for p in proyeksi])
        if grafik["Proyeksi IPK"].notna().any():
            st.line_chart(grafik.set_index("Skenario"), height=300,
                          y_label="IPK Proyeksi (0-4)")


# ===========================================================================
# 9. ANALISIS
# ===========================================================================
def halaman_analisis(state: dict) -> None:
    st.title("🔍 Analisis")
    st.caption("Kontribusi mata kuliah, dampak kenaikan nilai, dan distribusi "
               "nilai pada semester aktif.")
    peng = state["pengaturan"]
    skala = peng["skala"]
    des = int(peng.get("desimal", 2))
    urut = sorted(state["semester"], key=lambda s: s.get("id", 0))
    aktif = next((s for s in urut if s["id"] == state.get("semester_aktif")),
                 urut[-1] if urut else {"mk": []})
    mk = aktif.get("mk", [])

    tab1, tab2, tab3 = st.tabs(
        ["Kontribusi", "Dampak naik satu tingkat", "Distribusi nilai"])

    with tab1:
        st.subheader("Kontribusi mata kuliah terhadap IP (semester aktif)")
        rows = hitung.analisis_kontribusi(mk, skala)
        if rows:
            df = pd.DataFrame([{
                "Mata Kuliah": r["Mata Kuliah"],
                "SKS": f"{r['SKS']:g}",
                "Mutu": hitung.fmt(r["Mutu"], des),
                "% kontribusi": f"{r['Persen']:.1f}%",
            } for r in rows])
            st.dataframe(df, hide_index=True, width="stretch")
        else:
            st.info("Belum ada mata kuliah bernilai di semester aktif.")

    with tab2:
        st.subheader("Dampak kenaikan satu tingkat nilai (semester aktif)")
        st.caption("Diurutkan dari dampak terbesar terhadap IP. Mata kuliah "
                   "yang sudah bernilai tertinggi tidak ditampilkan.")
        rows = hitung.dampak_naik_tingkat(mk, skala)
        if rows:
            df = pd.DataFrame([{
                "Mata Kuliah": r["Mata Kuliah"],
                "Nilai sekarang": r["Nilai Sekarang"],
                "Naik ke": r["Naik ke"],
                "Perubahan IP": f"+{r['Perubahan IP']:.3f}",
            } for r in rows])
            st.dataframe(df, hide_index=True, width="stretch")
        else:
            st.info("Semua mata kuliah sudah bernilai tertinggi, atau belum ada "
                    "nilai di semester aktif.")

    with tab3:
        st.subheader("Distribusi nilai")
        cakupan = st.radio("Cakupan", ["Semester aktif", "Semua semester"],
                           horizontal=True, key="an_cakupan")
        if cakupan == "Semua semester":
            pool = [mk2 for s in urut for mk2 in (s.get("mk", []) or [])]
        else:
            pool = mk
        dist = hitung.distribusi_nilai(pool, skala)
        urut_huruf = hitung.huruf_terurut(skala)[::-1]
        df_dist = pd.DataFrame({"Nilai Huruf": urut_huruf,
                                "SKS": [dist.get(h, 0) for h in urut_huruf]})
        if df_dist["SKS"].sum() > 0:
            st.bar_chart(df_dist.set_index("Nilai Huruf"), height=300)
            st.dataframe(df_dist, hide_index=True, width="stretch")
        else:
            st.info("Belum ada nilai untuk dibuat distribusi.")


# ===========================================================================
# 10. PENGATURAN
# ===========================================================================
def halaman_pengaturan(state: dict, simpan, id_tamu: str,
                       muat_state=None) -> None:
    st.title("⚙️ Pengaturan")
    st.caption("Ubah aturan perhitungan dan kelola datamu. Semua aturan di "
               "bawah adalah default — sesuaikan dengan aturan kampus.")
    peng = state["pengaturan"]

    # --- Profil akademik (opsional; hanya untuk tampilan profil) ---
    st.subheader("Profil akademik")
    st.caption("Fakultas dan program studi hanya untuk profil — mata kuliah "
               "tetap diisi manual di halaman IP Semester.")
    profil = profil_dari_state(state)
    fak_awal = profil["fakultas"] if profil["fakultas"] in data_kampus.FAKULTAS_PRODI else ""
    daftar_fak = data_kampus.daftar_fakultas()
    idx_fak = (daftar_fak.index(fak_awal) if fak_awal else
               daftar_fak.index(data_kampus.BELUM_DIPILIH))
    fak_pilih = st.selectbox("Fakultas", daftar_fak, index=idx_fak,
                             key="profil_fakultas")
    daftar_prd = data_kampus.daftar_prodi(fak_pilih)
    prd_awal = profil["prodi"] if profil["prodi"] in daftar_prd else ""
    idx_prd = (daftar_prd.index(prd_awal) if prd_awal else
               daftar_prd.index(data_kampus.BELUM_DIPILIH))
    prd_pilih = st.selectbox("Program Studi", daftar_prd, index=idx_prd,
                             key=f"profil_prodi_{_slug(fak_pilih)}")
    fak_baru, prd_baru = data_kampus.rapikan_profil(fak_pilih, prd_pilih)
    if (fak_baru != profil["fakultas"] or prd_baru != profil["prodi"]):
        state.setdefault("profil", {})
        state["profil"]["fakultas"] = fak_baru
        state["profil"]["prodi"] = prd_baru
        simpan(state)
        st.toast("Profil akademik tersimpan.")
    st.caption(f"Profil tersimpan: **{data_kampus.label_profil(profil_dari_state(state))}**")
    st.divider()

    st.subheader("Skala bobot nilai")
    skala = dict(peng["skala"])
    kolom = st.columns(len(skala) if skala else 1)
    for i, huruf in enumerate(hitung.huruf_terurut(skala)):
        with kolom[i]:
            nilai_baru = st.number_input(huruf, min_value=0.0, max_value=4.0,
                                        value=float(skala[huruf]), step=0.1,
                                        format="%.1f",
                                        key=f"skala_{huruf}")
            skala[huruf] = nilai_baru

    st.subheader("Ambang nilai huruf (0–100)")
    ambang = dict(peng["ambang"])
    kolom2 = st.columns(len(ambang) if ambang else 1)
    for i, huruf in enumerate(hitung.huruf_terurut(ambang)):
        with kolom2[i]:
            ambang[huruf] = st.number_input(
                f"Min {huruf}", min_value=0, max_value=100,
                value=int(ambang[huruf]), step=1, key=f"ambang_{huruf}")

    st.subheader("Preferensi")
    desimal = st.radio("Pembulatan angka desimal", [2, 1],
                       index=0 if int(peng.get("desimal", 2)) == 2 else 1,
                       format_func=lambda d: f"{d} desimal", horizontal=True,
                       key="pref_desimal")

    st.subheader("Batas SKS")
    st.caption("Sesuaikan dengan aturan kampus.")
    b1, b2, b3, b4 = st.columns(4)
    b_normal = b1.number_input("Normal / semester", min_value=1, max_value=30,
                               value=int(peng.get("batas_sks_normal", 20)),
                               step=1, key="b_normal")
    b_tpb = b2.number_input("Maks. semester awal (TPB)", min_value=1, max_value=30,
                            value=int(peng.get("batas_sks_tpb", 20)),
                            step=1, key="b_tpb")
    b_maks = b3.number_input("Maks. semester 3+", min_value=1, max_value=30,
                             value=int(peng.get("batas_sks_maks", 24)),
                             step=1, key="b_maks")
    b_antara = b4.number_input("Maks. semester antara", min_value=1, max_value=30,
                               value=int(peng.get("batas_sks_antara", 9)),
                               step=1, key="b_antara")

    st.subheader("Syarat predikat kelulusan")
    df_pred = pd.DataFrame(peng.get("syarat_predikat", []))
    if df_pred.empty:
        df_pred = pd.DataFrame(hitung.SYARAT_PREDIKAT_DEFAULT)
    df_pred_edit = st.data_editor(
        df_pred, num_rows="dynamic", hide_index=True, width="stretch",
        key="editor_predikat",
        column_config={
            "Predikat": st.column_config.TextColumn("Predikat"),
            "IPK Minimal": st.column_config.NumberColumn("IPK Minimal", min_value=0.0,
                                                         max_value=4.0, step=0.01,
                                                         format="%.2f"),
            "Semester Maksimal": st.column_config.NumberColumn("Semester Maksimal",
                                                               min_value=0,
                                                               max_value=20, step=1),
        },
    )
    syarat_baru = []
    for _, r in df_pred_edit.fillna("").iterrows():
        nama_p = str(r.get("Predikat", "") or "").strip()
        if not nama_p:
            continue
        try:
            ipk_min = float(r.get("IPK Minimal", 0) or 0)
        except (TypeError, ValueError):
            ipk_min = 0.0
        try:
            sem_maks = int(r.get("Semester Maksimal", 0) or 0)
        except (TypeError, ValueError):
            sem_maks = 0
        syarat_baru.append({"Predikat": nama_p, "IPK Minimal": ipk_min,
                            "Semester Maksimal": sem_maks})

    peng_baru = {
        "skala": skala,
        "ambang": ambang,
        "desimal": int(desimal),
        "batas_sks_normal": int(b_normal),
        "batas_sks_tpb": int(b_tpb),
        "batas_sks_maks": int(b_maks),
        "batas_sks_antara": int(b_antara),
        "syarat_predikat": syarat_baru or hitung.SYARAT_PREDIKAT_DEFAULT,
    }
    if peng_baru != state["pengaturan"]:
        state["pengaturan"] = peng_baru
        simpan(state)
        st.toast("Pengaturan tersimpan.")

    st.divider()
    st.subheader("Data")
    st.caption("Data tersimpan otomatis di perangkat ini "
               f"(kode data: {id_tamu}). Unduh berkala sebagai cadangan.")
    c1, c2 = st.columns(2)
    with c1:
        st.download_button(
            "⬇️ Ekspor data (JSON)",
            data=json.dumps(state, ensure_ascii=False, indent=2).encode("utf-8"),
            file_name=f"mygpa_{id_tamu}.json",
            mime="application/json",
            width="stretch",
        )
    with c2:
        berkas = st.file_uploader("Impor data (JSON)", type=["json"],
                                  key="impor_json")
        if berkas is not None and st.button("⬆️ Terapkan impor", width="stretch"):
            try:
                data = json.loads(berkas.read().decode("utf-8"))
                if not isinstance(data, dict):
                    raise ValueError("Format tidak dikenal")
                state.clear()
                state.update(hitung.gabung_default(data))
                simpan(state)
                bersihkan_widget()
                st.success("Data berhasil diimpor.")
                st.rerun()
            except Exception as exc:  # noqa: BLE001
                st.error(f"Gagal mengimpor data: {exc}")

    if "konfirmasi_reset" not in st.session_state:
        st.session_state.konfirmasi_reset = False
    if not st.session_state.konfirmasi_reset:
        if st.button("🗑️ Reset semua data", width="stretch"):
            st.session_state.konfirmasi_reset = True
            st.rerun()
    else:
        st.warning("Semua data kalkulator (semester, nilai, rencana, pengaturan) "
                   "akan dikembalikan ke kondisi awal. Lanjutkan?")
        rc1, rc2 = st.columns(2)
        if rc1.button("Ya, reset", key="btn_reset_ya", type="primary",
                      width="stretch"):
            state.clear()
            state.update(hitung.state_awal())
            simpan(state)
            bersihkan_widget()
            st.session_state.konfirmasi_reset = False
            st.session_state.reset_selesai = True
            st.rerun()
        if rc2.button("Batal", width="stretch"):
            st.session_state.konfirmasi_reset = False
            st.rerun()
    # Pesan sukses muncul setelah rerun (flash sesi).
    if st.session_state.pop("reset_selesai", False):
        st.success("Data dikembalikan ke kondisi awal.")
