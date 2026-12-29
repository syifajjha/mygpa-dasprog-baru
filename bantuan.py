"""
bantuan.py — Logika murni Ruang Simulasi Bantuan & Peta Panas IP.

Semua fungsi di sini TIDAK memakai Streamlit/SQLite dan TIDAK menulis data
mahasiswa. Simulasi hanya bekerja pada salinan data di memori dan memakai
fungsi perhitungan yang sudah ada di calc.py (tidak ada rumus baru).
"""

from __future__ import annotations

from collections import OrderedDict

import calc

# Label wajib di halaman Ruang Simulasi Bantuan.
LABEL_SIMULASI = "Simulasi, tidak mengubah data mahasiswa"


# ---------------------------------------------------------------------------
# RUANG SIMULASI BANTUAN
# ---------------------------------------------------------------------------
def daftar_mata_kuliah_bernilai(daftar_semester: list[dict],
                                skala: dict | None = None) -> list[dict]:
    """Daftar mata kuliah yang sudah bernilai huruf (untuk pilihan simulasi).

    Mengembalikan item: {"nama", "sks", "nilai", "semester"}.
    Nama yang sama di semester berbeda ditampilkan sekali (percobaan
    terakhir), sama seperti aturan IPK di calc.py.
    """
    skala = skala or calc.SKALA_DEFAULT
    terakhir: dict[str, dict] = OrderedDict()
    for indeks, sem in enumerate(daftar_semester or [], start=1):
        nama_sem = str(sem.get("nama") or f"Semester {indeks}")
        for mk in sem.get("mk") or []:
            bobot = calc.bobot_dari(mk.get("nilai"), skala)
            sks = calc.sks_valid(mk.get("sks"))
            nama = str(mk.get("nama") or "").strip()
            kunci = calc.normalisasi_nama(nama)
            if bobot is None or sks <= 0 or not kunci:
                continue
            terakhir[kunci] = {
                "nama": nama,
                "sks": sks,
                "nilai": str(mk.get("nilai") or "").strip().upper(),
                "semester": nama_sem,
            }
    return list(terakhir.values())


def simulasi_ubah_nilai(daftar_semester: list[dict], nama_mk: str,
                        nilai_baru: str, skala: dict | None = None,
                        target_ipk: float | None = None,
                        semester_target: str | None = None) -> dict:
    """Simulasi "kalau mata kuliah X menjadi nilai Y" di memori saja.

    Semua perhitungan memakai fungsi calc.py:
    - IP semester target dihitung dengan calc.ip_semester()
    - IPK dihitung dengan calc.ipk_kumulatif()
    - predikat memakai calc.predikat_dari_ipk()

    ``daftar_semester`` TIDAK pernah diubah (dibuat salinan baru).
    Mengembalikan dict:
      ditemukan, pesan, nama_mk, nilai_lama, nilai_baru, semester,
      ip_awal, ip_baru, ipk_awal, ipk_baru, predikat_awal, predikat_baru,
      selisih_ip, selisih_ipk, target_ipk
    """
    skala = skala or calc.SKALA_DEFAULT
    salinan = [
        {"nama": sem.get("nama", ""),
         "mk": [dict(mk) for mk in (sem.get("mk") or [])]}
        for sem in (daftar_semester or [])
    ]
    cum_awal = calc.ipk_kumulatif(salinan, skala)
    kunci_cari = calc.normalisasi_nama(nama_mk)
    nilai_baru_bersih = str(nilai_baru or "").strip().upper()

    hasil = {
        "ditemukan": False,
        "pesan": "",
        "nama_mk": str(nama_mk or "").strip(),
        "nilai_lama": "",
        "nilai_baru": nilai_baru_bersih,
        "semester": "",
        "ip_awal": None,
        "ip_baru": None,
        "ipk_awal": cum_awal["ipk"],
        "ipk_baru": cum_awal["ipk"],
        "predikat_awal": calc.predikat_dari_ipk(cum_awal["ipk"]),
        "predikat_baru": calc.predikat_dari_ipk(cum_awal["ipk"]),
        "selisih_ip": None,
        "selisih_ipk": 0.0,
        "target_ipk": (float(target_ipk)
                       if target_ipk not in (None, "") else None),
    }

    if not kunci_cari:
        hasil["pesan"] = "Pilih mata kuliah terlebih dahulu."
        return hasil
    if not nilai_baru_bersih or nilai_baru_bersih == calc.NILAI_KOSONG:
        hasil["pesan"] = "Pilih nilai baru terlebih dahulu."
        return hasil
    if nilai_baru_bersih not in skala:
        hasil["pesan"] = f"Nilai {nilai_baru_bersih} tidak ada di skala nilai."
        return hasil

    # Cari percobaan terakhir mata kuliah tersebut (urutan semester).
    lokasi = None
    for i_sem in range(len(salinan) - 1, -1, -1):
        sem = salinan[i_sem]
        nama_sem = str(sem.get("nama") or "")
        if semester_target and calc.normalisasi_nama(nama_sem) != \
                calc.normalisasi_nama(semester_target):
            continue
        for i_mk in range(len(sem.get("mk") or []) - 1, -1, -1):
            mk = sem["mk"][i_mk]
            if calc.normalisasi_nama(mk.get("nama")) != kunci_cari:
                continue
            if calc.bobot_dari(mk.get("nilai"), skala) is None:
                continue
            lokasi = (i_sem, i_mk)
            break
        if lokasi:
            break
    if not lokasi:
        hasil["pesan"] = ("Mata kuliah belum ditemukan atau belum punya "
                          "nilai huruf.")
        return hasil

    i_sem, i_mk = lokasi
    sem_target = salinan[i_sem]
    mk_target = sem_target["mk"][i_mk]
    nilai_lama = str(mk_target.get("nilai") or "").strip().upper()
    nama_sem = str(sem_target.get("nama") or "")
    ip_awal = calc.ip_semester(sem_target.get("mk"), skala)["ip"]

    # Ganti nilai HANYA pada salinan di memori.
    mk_target["nilai"] = nilai_baru_bersih
    ip_baru = calc.ip_semester(sem_target.get("mk"), skala)["ip"]
    cum_baru = calc.ipk_kumulatif(salinan, skala)

    hasil.update({
        "ditemukan": True,
        "pesan": "",
        "nama_mk": str(mk_target.get("nama") or hasil["nama_mk"]),
        "nilai_lama": nilai_lama,
        "nilai_baru": nilai_baru_bersih,
        "semester": nama_sem,
        "ip_awal": ip_awal,
        "ip_baru": ip_baru,
        "ipk_awal": cum_awal["ipk"],
        "ipk_baru": cum_baru["ipk"],
        "predikat_awal": calc.predikat_dari_ipk(cum_awal["ipk"]),
        "predikat_baru": calc.predikat_dari_ipk(cum_baru["ipk"]),
        "selisih_ip": (None if ip_awal is None or ip_baru is None
                       else ip_baru - ip_awal),
        "selisih_ipk": (None if cum_awal["ipk"] is None
                        or cum_baru["ipk"] is None
                        else cum_baru["ipk"] - cum_awal["ipk"]),
    })
    return hasil


def teks_saran_simulasi(hasil: dict, nama_mahasiswa: str = "") -> str:
    """Teks siap salin untuk komentar perwalian / lembar bimbingan."""
    if not hasil or not hasil.get("ditemukan"):
        return ""
    nama = hasil.get("nama_mk") or "-"
    baris = []
    if nama_mahasiswa:
        baris.append(f"Saran simulasi untuk {nama_mahasiswa}:")
    baris.append(
        f"Jika {nama} ({hasil.get('semester') or '-'}) diubah dari "
        f"{hasil.get('nilai_lama') or '-'} menjadi "
        f"{hasil.get('nilai_baru') or '-'}:")
    baris.append(
        f"- IP semester: {calc.format_angka(hasil.get('ip_awal'), 2)} -> "
        f"{calc.format_angka(hasil.get('ip_baru'), 2)}")
    baris.append(
        f"- IPK: {calc.format_angka(hasil.get('ipk_awal'), 2)} -> "
        f"{calc.format_angka(hasil.get('ipk_baru'), 2)}")
    baris.append(
        f"- Predikat: {hasil.get('predikat_awal') or '-'} -> "
        f"{hasil.get('predikat_baru') or '-'}")
    baris.append("(Simulasi, tidak mengubah data mahasiswa.)")
    return "\n".join(baris)


# ---------------------------------------------------------------------------
# PETA PANAS IP
# ---------------------------------------------------------------------------
def siapkan_peta_panas(daftar_mahasiswa: list[dict],
                       urutkan: str = "nama") -> dict:
    """Menyusun data Peta Panas IP: baris mahasiswa, kolom semester, isi IP.

    URUTAN BARIS SELALU BERDASARKAN NAMA ATAU NIM — BUKAN IP — supaya tidak
    menjadi peringkat. Sel kosong bernilai None (warna netral di tampilan).

    ``daftar_mahasiswa``: item minimal {"nim", "nama", "rekap"} atau "tren"
    (list {"semester", "ip"}).
    Mengembalikan dict: kolom (list nama semester), baris (list dict
    {"nim","nama","nilai": {semester: ip|None}}), urutkan.
    """
    daftar = list(daftar_mahasiswa or [])
    if str(urutkan).strip().lower() == "nim":
        daftar.sort(key=lambda m: str(m.get("nim") or "").upper())
        urut = "nilai"
        kunci_urut = "nim"
    else:
        daftar.sort(key=lambda m: (str(m.get("nama") or "").lower(),
                                   str(m.get("nim") or "").upper()))
        urut = "nama"
        kunci_urut = "nama"

    kolom: list[str] = []
    peta: list[list] = []
    for m in daftar:
        rekap = m.get("rekap")
        if not rekap:
            rekap = m.get("tren") or []
        nilai_per_sem: dict[str, float | None] = {}
        for titik in rekap:
            nama_sem = str(titik.get("semester")
                           or titik.get("nama") or "").strip()
            if not nama_sem:
                continue
            if nama_sem not in kolom:
                kolom.append(nama_sem)
            ip = titik.get("ip")
            try:
                nilai_per_sem[nama_sem] = (float(ip)
                                           if ip is not None else None)
            except (TypeError, ValueError):
                nilai_per_sem[nama_sem] = None
        peta.append((m, nilai_per_sem))

    baris = []
    for m, nilai_per_sem in peta:
        baris.append({
            "nim": str(m.get("nim") or ""),
            "nama": str(m.get("nama") or ""),
            "nilai": {nama_sem: nilai_per_sem.get(nama_sem)
                      for nama_sem in kolom},
        })
    return {"kolom": kolom, "baris": baris, "urutkan": urut,
            "kunci_urut": kunci_urut}


def panjang_format_sel(ip: float | None) -> str:
    """Teks angka IP di dalam sel (agar terbaca tanpa warna)."""
    if ip is None:
        return "-"
    return f"{float(ip):.2f}"


def legenda_peta_panas() -> list[dict]:
    """Legenda skala warna rendah -> tinggi untuk Peta Panas IP."""
    return [
        {"label": "Rendah (< 2.00)", "warna": "#f6c9c9"},
        {"label": "Cukup (2.00–2.74)", "warna": "#fde3b3"},
        {"label": "Baik (2.75–3.49)", "warna": "#c9ecd2"},
        {"label": "Tinggi (>= 3.50)", "warna": "#7fd3a3"},
        {"label": "Belum ada data", "warna": "#e9eef5"},
    ]
