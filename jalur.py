"""
jalur.py — Logika murni "Jalur Lulus" dan agregat "Mata Kuliah Penghambat".

Semua angka memakai fungsi yang sudah ada di calc.py (tidak ada rumus IP/IPK
baru). Modul ini tidak memakai Streamlit/SQLite sehingga mudah diuji.

Prinsip:
- Jalur Lulus hanya PERKIRAAN, bukan keputusan resmi.
- Mata Kuliah Penghambat hanya angka agregat TANPA nama mahasiswa, dan
  aturan ambang: perkuliahan minimal 5 mahasiswa berdata per kelas, satu mata
  kuliah hanya tampil jika diambil minimal 3 mahasiswa.
"""

from __future__ import annotations

from collections import OrderedDict

import calc

KATEGORI_DI_JALUR = "Di jalur"
KATEGORI_PERLU_DIPERCEPAT = "Perlu dipercepat"
KATEGORI_BERISIKO = "Berisiko"
KATEGORI_BELUM_DATA = "Belum ada data"

CATATAN_PERKIRAAN = (
    "Ini perkiraan berdasarkan kecepatan SKS dan syarat lulus yang tersimpan "
    "di aplikasi, bukan keputusan resmi kelulusan."
)

MIN_MAHASISWA_AGREGAT = 5
MIN_PENGAMBIL_MK = 3

# Ambang kategori (bawaan; bisa disesuaikan bila perlu).
SKS_PER_SEMESTER_DEFAULT = 20.0
BATAS_SEMESTER_NORMAL = 14  # 144 SKS / 20 SKS per semester ~ 7,2 semester;


def _aturan_lulus(aturan: dict | None) -> dict:
    a = dict(calc.SYARAT_LULUS_DEFAULT)
    if isinstance(aturan, dict):
        for k, v in aturan.items():
            if v is not None:
                a[k] = v
    return a


def daftar_syarat_belum(daftar_semester: list[dict],
                        skala: dict | None = None,
                        aturan: dict | None = None,
                        data_tambahan: dict | None = None) -> list[str]:
    """Daftar syarat lulus yang belum terpenuhi (memakai calc.py).

    ``data_tambahan`` opsional: {"nilai_ta", "similarity", "skpi_poin",
    "bahasa_skor"} untuk syarat non-akademik yang tersimpan.
    """
    skala = skala or calc.SKALA_DEFAULT
    a = _aturan_lulus(aturan)
    hasil = calc.cek_syarat_akademik(daftar_semester, skala, aturan)
    belum: list[str] = []
    if not hasil.get("ada_data"):
        belum.append("Belum ada nilai yang diisi")
        return belum
    if hasil["status_sks"] != "Terpenuhi":
        belum.append(
            f"SKS lulus {hasil['sks_lulus']:g} dari target "
            f"{hasil['target_sks']:g} SKS")
    if hasil["status_ipk"] != "Terpenuhi":
        belum.append(
            f"IPK {calc.format_angka(hasil['ipk'], 2)} di bawah minimum "
            f"{calc.format_angka(hasil['ipk_min'], 2)}")
    if hasil["status_e"] != "Terpenuhi":
        belum.append(f"Masih ada {hasil['jumlah_e']} mata kuliah bernilai E")
    if hasil["status_d"] != "Terpenuhi":
        belum.append(
            f"Total SKS nilai D {hasil['total_sks_d']:g} melebihi batas "
            f"{hasil['batas_d']:g} SKS")
    tambahan = data_tambahan or {}
    nilai_ta = str(tambahan.get("nilai_ta") or "").strip().upper()
    if nilai_ta and nilai_ta != calc.NILAI_KOSONG and nilai_ta != "A":
        belum.append(f"Nilai tugas akhir {nilai_ta} belum A")
    similarity = tambahan.get("similarity")
    if similarity is not None:
        cek_sim = calc.cek_similarity(similarity, a.get("similarity_maks"))
        if cek_sim["status"] != "Memenuhi":
            belum.append(
                f"Indeks kesamaan tugas akhir {float(similarity):g}% di atas "
                f"batas {a['similarity_maks']:g}%")
    poin = tambahan.get("skpi_poin")
    if poin is not None:
        try:
            poin_angka = float(poin)
            if poin_angka < float(a.get("skpi_poin_min") or 0) - 1e-9:
                belum.append(
                    f"Poin SKPI {poin_angka:g} di bawah minimum "
                    f"{float(a['skpi_poin_min']):g}")
        except (TypeError, ValueError):
            pass
    skor = tambahan.get("bahasa_skor")
    if skor is not None:
        try:
            skor_angka = float(skor)
            if skor_angka < float(a.get("skor_bahasa_min") or 0) - 1e-9:
                belum.append(
                    f"Skor bahasa Inggris {skor_angka:g} di bawah minimum "
                    f"{float(a['skor_bahasa_min']):g}")
        except (TypeError, ValueError):
            pass
    return belum


def hitung_jalur_lulus(daftar_semester: list[dict],
                       skala: dict | None = None,
                       aturan: dict | None = None,
                       sks_per_semester: float | None = None,
                       semester_maks_normal: int = 7,
                       data_tambahan: dict | None = None) -> dict:
    """Perkiraan kelulusan tepat waktu untuk satu mahasiswa.

    Memakai calc.total_sks_lulus, calc.cek_syarat_akademik,
    calc.jumlah_semester_ditempuh, calc.sks_valid (semua fungsi lama).

    Mengembalikan dict:
      kategori        : Di jalur / Perlu dipercepat / Berisiko / Belum ada data
      alasan          : list[str]
      sks_lulus, sks_kurang, sks_per_semester
      semester_ditempuh, sisa_semester, estimasi_semester_lulus
      syarat_belum    : list[str]
      tepat_waktu     : bool | None
    """
    skala = skala or calc.SKALA_DEFAULT
    a = _aturan_lulus(aturan)
    try:
        kecepatan = (float(sks_per_semester) if sks_per_semester
                     else SKS_PER_SEMESTER_DEFAULT)
    except (TypeError, ValueError):
        kecepatan = SKS_PER_SEMESTER_DEFAULT
    if kecepatan <= 0:
        kecepatan = SKS_PER_SEMESTER_DEFAULT

    jumlah_semester = calc.jumlah_semester_ditempuh(daftar_semester)
    sks_lulus = calc.total_sks_lulus(daftar_semester, skala)
    target_sks = float(a.get("sks_lulus_target") or 0)
    sks_kurang = max(0.0, target_sks - sks_lulus)
    syarat_belum = daftar_syarat_belum(daftar_semester, skala, aturan,
                                       data_tambahan)

    if not calc.cek_syarat_akademik(daftar_semester, skala, aturan)["ada_data"]:
        return {
            "kategori": KATEGORI_BELUM_DATA,
            "alasan": ["Belum ada nilai yang diisi."],
            "sks_lulus": 0.0,
            "sks_kurang": target_sks,
            "sks_per_semester": kecepatan,
            "semester_ditempuh": 0,
            "sisa_semester": semester_maks_normal,
            "estimasi_semester_lulus": None,
            "syarat_belum": [],
            "tepat_waktu": None,
            "catatan": CATATAN_PERKIRAAN,
        }

    # Perkiraan semester lulus memakai kecepatan SKS nyata mahasiswa:
    # rata-rata SKS lulus per semester ditempuh, tetapi minimal 1 SKS agar
    # pembagian aman.
    if jumlah_semester > 0 and sks_lulus > 0:
        kecepatan_nyata = sks_lulus / jumlah_semester
    else:
        kecepatan_nyata = kecepatan
    kecepatan_pakai = max(0.5, min(30.0, kecepatan_nyata
                                   if sks_per_semester is None
                                   else kecepatan))
    if sks_kurang <= 0:
        sisa_semester = 0
    else:
        import math
        sisa_semester = int(math.ceil(sks_kurang / kecepatan_pakai))
    estimasi = ((jumlah_semester + sisa_semester) if sks_kurang > 0
                else jumlah_semester)
    tepat_waktu = (target_sks > 0 and sks_kurang <= 0
                   and estimasi <= int(semester_maks_normal)
                   and not any("nilai E" in s or "SKS nilai D" in s
                               for s in syarat_belum))

    alasan: list[str] = []
    # Syarat kelulusan yang belum terpenuhi.
    syarat_berat = [s for s in syarat_belum
                    if "mata kuliah bernilai E" in s
                    or "SKS nilai D" in s or "minimum" in s and "IPK" in s]
    if sks_kurang > 0:
        alasan.append(
            f"Masih kurang {sks_kurang:g} SKS (SKS lulus {sks_lulus:g} dari "
            f"target {target_sks:g})")
        alasan.append(
            f"Estimasi lulus semester ke-{estimasi} "
            f"(sisa {sisa_semester} semester dengan kecepatan "
            f"{kecepatan_pakai:.1f} SKS/semester)")
    if syarat_belum:
        alasan.extend(syarat_belum)

    # Batas kategori:
    # - Berisiko     : syarat berat (E / SKS D berlebih), target SKS belum
    #                  diatur, atau estimasi lulus lebih dari 2 semester di
    #                  atas batas normal.
    # - Perlu dipercepat : estimasi lulus 1-2 semester di atas batas normal,
    #                  atau SKS sudah cukup tetapi masih ada syarat lain belum.
    # - Di jalur     : estimasi lulus <= batas normal dan tidak ada syarat berat.
    batas = int(semester_maks_normal)
    if syarat_berat:
        kategori = KATEGORI_BERISIKO
    elif target_sks <= 0:
        kategori = KATEGORI_BERISIKO
        alasan.append("Target SKS kelulusan belum diatur")
    elif estimasi > batas + 2:
        kategori = KATEGORI_BERISIKO
        alasan.append(
            f"Estimasi lulus semester ke-{estimasi}, lebih dari 2 semester "
            f"di atas batas normal {batas}")
    elif sks_kurang > 0:
        if estimasi > batas:
            kategori = KATEGORI_PERLU_DIPERCEPAT
            alasan.append(
                f"Estimasi lulus semester ke-{estimasi} (batas normal "
                f"{batas})")
        else:
            kategori = KATEGORI_DI_JALUR
    else:
        kategori = (KATEGORI_DI_JALUR if not syarat_belum
                    else KATEGORI_PERLU_DIPERCEPAT)
        if not alasan:
            alasan.append("SKS dan syarat akademik sudah terpenuhi.")

    return {
        "kategori": kategori,
        "alasan": alasan,
        "sks_lulus": sks_lulus,
        "sks_kurang": sks_kurang,
        "sks_per_semester": kecepatan_pakai,
        "semester_ditempuh": jumlah_semester,
        "sisa_semester": sisa_semester,
        "estimasi_semester_lulus": estimasi,
        "syarat_belum": syarat_belum,
        "tepat_waktu": bool(tepat_waktu),
        "catatan": CATATAN_PERKIRAAN,
    }


# ---------------------------------------------------------------------------
# MATA KULIAH PENGHAMBAT (AGREGAT ANONIM)
# ---------------------------------------------------------------------------
def hitung_penghambat(daftar_mahasiswa: list[dict]) -> dict:
    """Agregat mata kuliah yang paling banyak bernilai D/E atau diulang.

    Aturan:
    - Hanya dihitung bila mahasiswa yang PUNYA DATA NILAI minimal 5 orang.
    - Satu mata kuliah hanya tampil bila diambil minimal 3 mahasiswa berbeda.
    - Tidak pernah memuat nama/NIM mahasiswa (hanya angka agregat).

    ``daftar_mahasiswa``: item {"daftar_semester": list[dict]} (format yang
    sama dengan calc).
    Mengembalikan dict:
      cukup, jumlah_berdata, pesan,
      mata_kuliah: list {"nama", "jumlah_pengambil", "jumlah_de",
                         "jumlah_e", "jumlah_diulang", "pemilik_de_e",
                         "pemilik_diulang", "jumlah_penghambat"}
    """
    daftar = list(daftar_mahasiswa or [])
    berdata = []
    for m in daftar:
        semester = m.get("daftar_semester") or []
        if any(calc.bobot_dari(mk.get("nilai"), calc.SKALA_DEFAULT) is not None
               for sem in semester for mk in (sem.get("mk") or [])):
            berdata.append(m)
    jumlah_berdata = len(berdata)
    if jumlah_berdata < MIN_MAHASISWA_AGREGAT:
        return {
            "cukup": False,
            "jumlah_berdata": jumlah_berdata,
            "pesan": "Data belum cukup untuk agregat mata kuliah penghambat "
                     f"(minimal {MIN_MAHASISWA_AGREGAT} mahasiswa berdata).",
            "mata_kuliah": [],
        }

    # Kumpulkan per nama mata kuliah (normalisasi).
    peta: dict[str, dict] = OrderedDict()
    for m in berdata:
        semester = m.get("daftar_semester") or []
        nama_tampil: dict[str, str] = {}
        jumlah_kemunculan: dict[str, int] = {}
        nilai_terakhir: dict[str, str] = {}
        for sem in semester:
            for mk in sem.get("mk") or []:
                kunci = calc.normalisasi_nama(mk.get("nama"))
                if not kunci:
                    continue
                nama_tampil.setdefault(kunci, str(mk.get("nama") or "").strip())
                jumlah_kemunculan[kunci] = jumlah_kemunculan.get(kunci, 0) + 1
                nilai_terakhir[kunci] = str(mk.get("nilai") or "").strip().upper()
        for kunci, nama in nama_tampil.items():
            if kunci not in peta:
                peta[kunci] = {
                    "nama": nama,
                    "mahasiswa": set(),
                    "de": set(),
                    "e": set(),
                    "ulang": set(),
                }
            data = peta[kunci]
            data["mahasiswa"].add(id(m))
            if nilai_terakhir.get(kunci) == "D":
                data["de"].add(id(m))
            if nilai_terakhir.get(kunci) == "E":
                data["e"].add(id(m))
            if jumlah_kemunculan.get(kunci, 0) > 1:
                data["ulang"].add(id(m))

    hasil = []
    for data in peta.values():
        jumlah_pengambil = len(data["mahasiswa"])
        if jumlah_pengambil < MIN_PENGAMBIL_MK:
            continue
        jumlah_de = len(data["de"])
        jumlah_e = len(data["e"])
        jumlah_diulang = len(data["ulang"])
        # Mahasiswa yang pernah D/E atau mengulang (gabungan himpunan).
        pemilik = data["de"] | data["e"] | data["ulang"]
        jumlah_penghambat = len(pemilik)
        if jumlah_penghambat == 0:
            continue
        hasil.append({
            "nama": data["nama"],
            "jumlah_pengambil": jumlah_pengambil,
            "jumlah_de": jumlah_de,
            "jumlah_e": jumlah_e,
            "jumlah_diulang": jumlah_diulang,
            "pemilik_de_e": len(data["de"] | data["e"]),
            "pemilik_diulang": jumlah_diulang,
            "jumlah_penghambat": jumlah_penghambat,
        })
    hasil.sort(key=lambda x: (-x["jumlah_penghambat"],
                              -x["jumlah_de"] - x["jumlah_e"],
                              -x["jumlah_diulang"], x["nama"].lower()))
    return {
        "cukup": True,
        "jumlah_berdata": jumlah_berdata,
        "pesan": "",
        "mata_kuliah": hasil,
    }
