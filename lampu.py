"""
lampu.py — Logika murni status "Lampu Lalu Lintas" mahasiswa & agregat kelas.

Modul ini sengaja TIDAK memakai Streamlit maupun SQLite supaya mudah diuji.

Aturan bawaan (semua bisa diubah per kelas lewat Pengaturan dosen):
- MERAH  : IPK < 2.00, ATAU IP turun 3 semester berturut-turut,
           ATAU SKS lulus tertinggal jauh dari rencana (>= 12 SKS).
- KUNING : IPK < 2.75, ATAU IP turun 2 semester berturut-turut,
           ATAU IPK tertinggal jauh dari target (>= 0.5).
- HIJAU  : selain itu.
- BELUM ADA DATA : mahasiswa belum punya nilai bernilai.

Ringkasan agregat kelas (rata-rata, sebaran, tren) hanya boleh tampil
bila anggota aktif minimal 5 orang.
"""

from __future__ import annotations

from collections import OrderedDict

import calc

# ---------------------------------------------------------------------------
# KONSTANTA
# ---------------------------------------------------------------------------
STATUS_HIJAU = "Hijau"
STATUS_KUNING = "Kuning"
STATUS_MERAH = "Merah"
STATUS_BELUM = "Belum ada data"

MIN_ANGGOTA_AGREGAT = 5
PESAN_AGREGAT_KURANG = "Data belum cukup untuk ringkasan kelas"

AMBANG_BAWAAN = {
    "ipk_merah": 2.00,
    "ipk_kuning": 2.75,
    "turun_merah": 3,
    "turun_kuning": 2,
    "sks_per_semester": 20.0,
    "sks_tertinggal_merah": 12.0,
    "selisih_target_kuning": 0.5,
}

_KUNCI_AMBANG = tuple(AMBANG_BAWAAN.keys())


# ---------------------------------------------------------------------------
# HELPER
# ---------------------------------------------------------------------------
def ambang_lengkap(ambang: dict | None = None) -> dict:
    """Menggabungkan ambang tersimpan dengan nilai bawaan (validasi angka)."""
    hasil = dict(AMBANG_BAWAAN)
    if not isinstance(ambang, dict):
        return hasil
    for kunci in _KUNCI_AMBANG:
        if kunci not in ambang or ambang[kunci] is None:
            continue
        try:
            if kunci in ("turun_merah", "turun_kuning"):
                hasil[kunci] = max(0, int(ambang[kunci]))
            else:
                hasil[kunci] = float(ambang[kunci])
        except (TypeError, ValueError):
            continue
    return hasil


def hitung_turun_berturut(daftar_ip: list[float | None]) -> int:
    """Jumlah penurunan IP berturut-turut sampai semester terakhir.

    Semester tanpa IP (None) dilewati. Contoh [3.5, 3.2, 3.0] -> 2 karena
    3.2 < 3.5 dan 3.0 < 3.2.
    """
    ip_valid = [float(x) for x in (daftar_ip or []) if x is not None]
    turun = 0
    for i in range(len(ip_valid) - 1, 0, -1):
        if ip_valid[i] < ip_valid[i - 1] - 1e-9:
            turun += 1
        else:
            break
    return turun


# ---------------------------------------------------------------------------
# STATUS SATU MAHASISWA
# ---------------------------------------------------------------------------
def hitung_lampu(daftar_semester: list[dict], target_ipk: float | None = None,
                 ambang: dict | None = None,
                 skala: dict | None = None) -> dict:
    """Menghitung status lampu + alasan tertulis untuk satu mahasiswa.

    Semua perhitungan memakai fungsi yang sudah ada di calc.py.
    Mengembalikan dict:
      status     : Hijau / Kuning / Merah / Belum ada data
      alasan     : list[str] alasan yang bisa dibaca manusia
      ipk, ip_terakhir, sks_lulus, turun_berturut, target_ipk, predikat
    """
    a = ambang_lengkap(ambang)
    skala = skala or calc.SKALA_DEFAULT
    semester = list(daftar_semester or [])

    cum = calc.ipk_kumulatif(semester, skala)
    ipk = cum["ipk"]
    if ipk is None:
        return {
            "status": STATUS_BELUM,
            "alasan": ["Belum ada nilai yang diisi."],
            "ipk": None,
            "ip_terakhir": None,
            "sks_lulus": 0.0,
            "turun_berturut": 0,
            "target_ipk": float(target_ipk) if target_ipk else None,
            "predikat": calc.NILAI_KOSONG,
        }

    sks_lulus = calc.total_sks_lulus(semester, skala)
    rekap = calc.rekap_semester(semester, skala)
    daftar_ip = [r["ip"] for r in rekap]
    ip_terakhir = None
    for ip in reversed(daftar_ip):
        if ip is not None:
            ip_terakhir = ip
            break
    turun = hitung_turun_berturut(daftar_ip)
    jumlah_semester = calc.jumlah_semester_ditempuh(semester)

    alasan_merah: list[str] = []
    alasan_kuning: list[str] = []

    # --- Aturan merah --------------------------------------------------
    if ipk < float(a["ipk_merah"]) - 1e-9:
        alasan_merah.append(
            f"IPK {ipk:.2f} di bawah batas merah "
            f"{float(a['ipk_merah']):.2f}")
    if turun >= int(a["turun_merah"]) and int(a["turun_merah"]) > 0:
        alasan_merah.append(
            f"IP turun {turun} semester berturut-turut")
    rencana_sks = jumlah_semester * float(a["sks_per_semester"])
    tertinggal = rencana_sks - sks_lulus
    if (jumlah_semester > 0 and tertinggal >= float(a["sks_tertinggal_merah"])
            and float(a["sks_tertinggal_merah"]) > 0):
        alasan_merah.append(
            f"SKS lulus tertinggal {tertinggal:g} SKS dari rencana "
            f"{rencana_sks:g} SKS")

    # --- Aturan kuning -------------------------------------------------
    if ipk < float(a["ipk_kuning"]) - 1e-9:
        alasan_kuning.append(
            f"IPK {ipk:.2f} di bawah batas kuning "
            f"{float(a['ipk_kuning']):.2f}")
    if turun >= int(a["turun_kuning"]) and int(a["turun_kuning"]) > 0:
        alasan_kuning.append(
            f"IP turun {turun} semester berturut-turut")
    target = None
    try:
        target = float(target_ipk) if target_ipk not in (None, "", 0) else None
    except (TypeError, ValueError):
        target = None
    if target is not None and float(a["selisih_target_kuning"]) > 0:
        selisih = target - ipk
        if selisih >= float(a["selisih_target_kuning"]) - 1e-9:
            alasan_kuning.append(
                f"IPK {ipk:.2f} tertinggal {selisih:.2f} dari target "
                f"{target:.2f}")

    if alasan_merah:
        return {
            "status": STATUS_MERAH,
            "alasan": list(dict.fromkeys(alasan_merah)),
            "ipk": ipk,
            "ip_terakhir": ip_terakhir,
            "sks_lulus": sks_lulus,
            "turun_berturut": turun,
            "target_ipk": target,
            "predikat": calc.predikat_dari_ipk(ipk),
        }
    if alasan_kuning:
        return {
            "status": STATUS_KUNING,
            "alasan": list(dict.fromkeys(alasan_kuning)),
            "ipk": ipk,
            "ip_terakhir": ip_terakhir,
            "sks_lulus": sks_lulus,
            "turun_berturut": turun,
            "target_ipk": target,
            "predikat": calc.predikat_dari_ipk(ipk),
        }
    return {
        "status": STATUS_HIJAU,
        "alasan": ["IPK, tren IP, dan target dalam batas aman."],
        "ipk": ipk,
        "ip_terakhir": ip_terakhir,
        "sks_lulus": sks_lulus,
        "turun_berturut": turun,
        "target_ipk": target,
        "predikat": calc.predikat_dari_ipk(ipk),
    }


# ---------------------------------------------------------------------------
# AGREGAT KELAS (minimal 5 anggota aktif)
# ---------------------------------------------------------------------------
def hitung_ringkasan(daftar_mahasiswa: list[dict]) -> dict:
    """Ringkasan agregat kelas dari daftar data mahasiswa aktif.

    Tiap item minimal berisi: ipk (float|None), predikat (str),
    tren (list dict {'semester','ip'}), status (str).

    Mengembalikan dict:
      jumlah_anggota, cukup (>= 5), pesan
      rata_ipk (None bila belum cukup / belum ada nilai)
      sebaran_predikat (OrderedDict nama->jumlah, kosong bila belum cukup)
      tren_rata_ip ({semester: rata-rata IP}, kosong bila belum cukup)
    """
    daftar = list(daftar_mahasiswa or [])
    jumlah = len(daftar)
    hasil = {
        "jumlah_anggota": jumlah,
        "cukup": jumlah >= MIN_ANGGOTA_AGREGAT,
        "pesan": ("" if jumlah >= MIN_ANGGOTA_AGREGAT
                  else PESAN_AGREGAT_KURANG),
        "rata_ipk": None,
        "sebaran_predikat": OrderedDict(),
        "tren_rata_ip": OrderedDict(),
        "jumlah_per_status": {},
    }

    # Jumlah per status tetap informatif (bukan statistik akademik).
    per_status: dict[str, int] = {}
    for m in daftar:
        st = str(m.get("status") or STATUS_BELUM)
        per_status[st] = per_status.get(st, 0) + 1
    hasil["jumlah_per_status"] = per_status

    if not hasil["cukup"]:
        return hasil

    nilai_ipk = [float(m["ipk"]) for m in daftar if m.get("ipk") is not None]
    if nilai_ipk:
        hasil["rata_ipk"] = sum(nilai_ipk) / len(nilai_ipk)

    sebaran: dict[str, int] = {}
    for m in daftar:
        pred = str(m.get("predikat") or calc.NILAI_KOSONG)
        if pred in ("", calc.NILAI_KOSONG):
            continue
        sebaran[pred] = sebaran.get(pred, 0) + 1
    urutan_predikat = [nama for nama, _ in calc.PREDIKAT_DEFAULT]
    terurut = OrderedDict()
    for nama in urutan_predikat + sorted(
            k for k in sebaran if k not in urutan_predikat):
        if nama in sebaran:
            terurut[nama] = sebaran[nama]
    hasil["sebaran_predikat"] = terurut

    tren: dict[str, list[float]] = OrderedDict()
    for m in daftar:
        for titik in m.get("tren") or []:
            ip = titik.get("ip")
            if ip is None:
                continue
            nama_sem = str(titik.get("semester") or "").strip()
            if not nama_sem:
                continue
            tren.setdefault(nama_sem, []).append(float(ip))
    hasil["tren_rata_ip"] = OrderedDict(
        (nama, sum(daftar_ip) / len(daftar_ip))
        for nama, daftar_ip in tren.items() if daftar_ip)
    return hasil


def ringkas_perhatian(daftar_mahasiswa: list[dict]) -> dict:
    """Hitungan kartu 'Perlu perhatian hari ini' di Beranda Dosen."""
    jumlah = {STATUS_MERAH: 0, STATUS_KUNING: 0, STATUS_HIJAU: 0,
              STATUS_BELUM: 0}
    for m in daftar_mahasiswa or []:
        st = str(m.get("status") or STATUS_BELUM)
        if st not in jumlah:
            jumlah[st] = 0
        jumlah[st] += 1
    return {
        "merah": jumlah[STATUS_MERAH],
        "kuning": jumlah[STATUS_KUNING],
        "hijau": jumlah[STATUS_HIJAU],
        "belum_ada_data": jumlah[STATUS_BELUM],
        "total": len(list(daftar_mahasiswa or [])),
    }
