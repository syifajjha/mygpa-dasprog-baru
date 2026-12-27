"""
hitung.py — Logika perhitungan My GPA (murni, tanpa Streamlit).

Semua fungsi di modul ini tidak menyentuh database maupun UI sehingga mudah
diuji dengan unit test. Semua aturan akademik (skala bobot, ambang nilai,
syarat predikat, batas SKS) berupa default yang dapat diubah pengguna di
halaman Pengaturan — sesuaikan dengan aturan kampus.
"""

from __future__ import annotations

from copy import deepcopy

# ---------------------------------------------------------------------------
# KONSTANTA DEFAULT (bisa diubah lewat halaman Pengaturan)
# ---------------------------------------------------------------------------
SKALA_DEFAULT = {"A": 4.0, "AB": 3.5, "B": 3.0, "BC": 2.5,
                 "C": 2.0, "D": 1.0, "E": 0.0}

AMBANG_DEFAULT = {"A": 85, "AB": 80, "B": 75, "BC": 70,
                  "C": 65, "D": 50, "E": 0}

# Syarat predikat kelulusan. semester_maks = batas semester ditempuh.
# CATATAN: angka-angka ini hanya contoh default — sesuaikan dengan aturan kampus.
SYARAT_PREDIKAT_DEFAULT = [
    {"Predikat": "Cumlaude", "IPK Minimal": 3.51, "Semester Maksimal": 8},
    {"Predikat": "Sangat Memuaskan", "IPK Minimal": 3.01, "Semester Maksimal": 8},
    {"Predikat": "Memuaskan", "IPK Minimal": 2.76, "Semester Maksimal": 8},
    {"Predikat": "Cukup", "IPK Minimal": 2.00, "Semester Maksimal": 8},
    {"Predikat": "Kurang", "IPK Minimal": 0.00, "Semester Maksimal": 14},
]

URUTAN_HURUF = ["E", "D", "C", "BC", "B", "AB", "A"]

PESAN_SESUAIKAN = "Sesuaikan dengan aturan kampus."


# ---------------------------------------------------------------------------
# STATE AWAL DAN PENGGABUNGAN DEFAULT
# ---------------------------------------------------------------------------
def pengaturan_default() -> dict:
    """Pengaturan akademik default (dapat diubah di halaman Pengaturan)."""
    return {
        "skala": dict(SKALA_DEFAULT),
        "ambang": dict(AMBANG_DEFAULT),
        "desimal": 2,
        "batas_sks_normal": 20,
        "batas_sks_tpb": 20,
        "batas_sks_maks": 24,
        "batas_sks_antara": 9,
        "syarat_predikat": deepcopy(SYARAT_PREDIKAT_DEFAULT),
    }


def state_awal() -> dict:
    """State kalkulator kosong untuk satu mahasiswa (mata kuliah kosong)."""
    return {
        "semester": [{"id": 1, "label": "Semester 1", "mk": []}],
        "semester_aktif": 1,
        # Profil akademik (fakultas & program studi). Hanya untuk tampilan
        # profil — tidak membuat daftar mata kuliah otomatis.
        "profil": {"fakultas": "", "prodi": "", "onboarding_selesai": False},
        "pengaturan": pengaturan_default(),
        "target": {
            "semester_saat_ini": 1,
            "ipk": 3.50,
            "ip_semester": 3.50,
            "predikat": "",
            "semester_lulus": 8,
            "sks_depan": 20,
        },
        "nilai_akhir": {
            "nama": "",
            "sks": 3,
            "komponen": [
                {"Komponen": "Tugas", "Bobot (%)": 20, "Nilai (0-100)": 80},
                {"Komponen": "Kuis", "Bobot (%)": 15, "Nilai (0-100)": 75},
                {"Komponen": "UTS", "Bobot (%)": 30, "Nilai (0-100)": 80},
                {"Komponen": "UAS", "Bobot (%)": 35, "Nilai (0-100)": 85},
            ],
        },
        "rencana": [],
        "rencana_multi": [],
        "whatif": {},
        "sim_ulang": {"kunci": "", "nilai": "", "mode": "ganti"},
    }


def gabung_default(data: dict | None) -> dict:
    """Melengkapi state lama/parsial dengan nilai default."""
    hasil = state_awal()
    if not isinstance(data, dict):
        return hasil
    for k, v in data.items():
        if isinstance(v, dict) and isinstance(hasil.get(k), dict):
            hasil[k] = _gabung_dict(hasil[k], v)
        else:
            hasil[k] = v
    return hasil


def _gabung_dict(dasar: dict, baru: dict) -> dict:
    out = dict(dasar)
    for k, v in baru.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _gabung_dict(out[k], v)
        else:
            out[k] = v
    return out


# ---------------------------------------------------------------------------
# UTILITAS
# ---------------------------------------------------------------------------
def bulat(nilai: float | None, desimal: int = 2) -> float | None:
    """Membulatkan angka; None tetap None."""
    if nilai is None:
        return None
    try:
        return round(float(nilai), int(desimal))
    except (TypeError, ValueError):
        return None


def fmt(nilai: float | None, desimal: int = 2) -> str:
    """Format angka untuk tampilan; None menjadi '—'."""
    if nilai is None:
        return "—"
    return f"{float(nilai):.{int(desimal)}f}"


def sks_valid(sks) -> float:
    """Mengembalikan SKS sebagai angka >= 0 (0 bila tidak valid)."""
    try:
        return max(0.0, float(sks))
    except (TypeError, ValueError):
        return 0.0


def bobot_dari(nilai: str, skala: dict) -> float | None:
    """Bobot satu huruf nilai; None bila kosong/tidak dikenal."""
    if nilai is None:
        return None
    kunci = str(nilai).strip().upper()
    if not kunci or kunci == "-":
        return None
    b = skala.get(kunci)
    return float(b) if b is not None else None


def huruf_terurut(skala: dict) -> list[str]:
    """Daftar huruf dari bobot terkecil ke terbesar (mis. E..A)."""
    return [h for h in sorted(skala, key=lambda x: float(skala[x]))]


def huruf_naik_satu(nilai: str, skala: dict) -> str | None:
    """Huruf satu tingkat di atas nilai saat ini, atau None bila sudah tertinggi."""
    urut = huruf_terurut(skala)
    kunci = str(nilai).strip().upper()
    if kunci not in urut:
        return None
    i = urut.index(kunci)
    return urut[i + 1] if i + 1 < len(urut) else None


# ---------------------------------------------------------------------------
# IP SEMESTER DAN IPK KUMULATIF
# ---------------------------------------------------------------------------
def ip_semester(daftar_mk: list[dict], skala: dict) -> dict:
    """Menghitung IP satu semester.

    Rumus: IP = Σ(SKS × bobot nilai) ÷ Σ SKS untuk mata kuliah yang sudah
    bernilai. Pembagian nol ditangani dengan mengembalikan ip=None.
    """
    total_sks = 0.0
    total_mutu = 0.0
    sks_bernilai = 0.0
    jumlah_bernilai = 0
    for mk in daftar_mk or []:
        sks = sks_valid(mk.get("sks"))
        bobot = bobot_dari(mk.get("nilai"), skala)
        if bobot is None or sks <= 0:
            continue
        sks_bernilai += sks
        total_mutu += sks * bobot
        jumlah_bernilai += 1
    ip = (total_mutu / sks_bernilai) if sks_bernilai > 0 else None
    return {
        "ip": ip,
        "sks_bernilai": sks_bernilai,
        "total_mutu": total_mutu,
        "jumlah_bernilai": jumlah_bernilai,
        "pesan": ("Belum ada mata kuliah bernilai di semester ini."
                  if ip is None else ""),
    }


def _kunci_mk(mk: dict) -> str:
    """Kunci identitas mata kuliah: nama (huruf kecil, spasi dirapikan)."""
    nama = " ".join(str(mk.get("nama", "")).strip().lower().split())
    return nama


def ipk_kumulatif(daftar_semester: list[dict], skala: dict) -> dict:
    """Menghitung IPK seluruh semester.

    Rumus: IPK = Σ(SKS × bobot) seluruh semester ÷ total SKS.
    Mata kuliah dengan nama sama dihitung sekali memakai percobaan terakhir
    (semester dengan id lebih besar / urutan lebih belakang).
    """
    terakhir: dict[str, dict] = {}
    tanpa_nama: list[dict] = []
    urut = sorted(daftar_semester or [], key=lambda s: s.get("id", 0))
    for sem in urut:
        for mk in sem.get("mk", []) or []:
            bobot = bobot_dari(mk.get("nilai"), skala)
            sks = sks_valid(mk.get("sks"))
            if bobot is None or sks <= 0:
                continue
            kunci = _kunci_mk(mk)
            if not kunci:
                tanpa_nama.append({"sks": sks, "bobot": bobot})
                continue
            terakhir[kunci] = {"sks": sks, "bobot": bobot,
                               "semester": sem.get("id", 0)}
    total_sks = 0.0
    total_mutu = 0.0
    jumlah_mk = 0
    for v in terakhir.values():
        total_sks += v["sks"]
        total_mutu += v["sks"] * v["bobot"]
        jumlah_mk += 1
    for v in tanpa_nama:
        total_sks += v["sks"]
        total_mutu += v["sks"] * v["bobot"]
        jumlah_mk += 1
    ipk = (total_mutu / total_sks) if total_sks > 0 else None
    return {
        "ipk": ipk,
        "total_sks": total_sks,
        "total_mutu": total_mutu,
        "jumlah_mk": jumlah_mk,
        "pesan": ("Belum ada nilai yang bisa dihitung."
                  if ipk is None else ""),
    }


def rekap_per_semester(daftar_semester: list[dict], skala: dict) -> list[dict]:
    """Tabel rekap: SKS, IP, dan IPK kumulatif sampai semester tersebut."""
    urut = sorted(daftar_semester or [], key=lambda s: s.get("id", 0))
    hasil = []
    for i, sem in enumerate(urut):
        t = ip_semester(sem.get("mk", []), skala)
        kum = ipk_kumulatif(urut[:i + 1], skala)
        hasil.append({
            "id": sem.get("id"),
            "label": sem.get("label", f"Semester {sem.get('id')}"),
            "sks": t["sks_bernilai"],
            "ip": t["ip"],
            "ipk": kum["ipk"],
        })
    return hasil


def total_sks_semester(daftar_mk: list[dict]) -> float:
    """Total SKS semua mata kuliah (bernilai maupun belum)."""
    return sum(sks_valid(mk.get("sks")) for mk in (daftar_mk or []))


def semua_mk(daftar_semester: list[dict]) -> list[dict]:
    """Daftar datar semua mata kuliah beserta info semesternya."""
    out = []
    for sem in sorted(daftar_semester or [], key=lambda s: s.get("id", 0)):
        for idx, mk in enumerate(sem.get("mk", []) or []):
            out.append({
                "kunci": f"{sem.get('id')}:{idx}",
                "sem_id": sem.get("id"),
                "sem_label": sem.get("label", f"Semester {sem.get('id')}"),
                "indeks": idx,
                "nama": mk.get("nama", ""),
                "sks": mk.get("sks", 0),
                "nilai": mk.get("nilai", ""),
            })
    return out


# ---------------------------------------------------------------------------
# NILAI AKHIR BERBASIS KOMPONEN
# ---------------------------------------------------------------------------
def _angka_nilai(v) -> float | None:
    """Nilai komponen 0-100; None/'' berarti belum keluar."""
    if v is None:
        return None
    if isinstance(v, str):
        v = v.strip()
        if v == "":
            return None
    try:
        return max(0.0, min(100.0, float(v)))
    except (TypeError, ValueError):
        return None


def _bobot_persen(v) -> float:
    try:
        return max(0.0, float(v or 0))
    except (TypeError, ValueError):
        return 0.0


def hitung_nilai_akhir(komponen: list[dict]) -> dict:
    """Nilai akhir = Σ(bobot% × nilai komponen) ÷ 100.

    Komponen yang belum ada nilainya tidak dihitung (bobotnya dianggap
    tersisa). Total bobot diperiksa terhadap 100%.
    """
    total_bobot = 0.0
    bobot_ada = 0.0
    bobot_kosong = 0.0
    kontribusi = 0.0
    rincian = []
    for k in komponen or []:
        nama = str(k.get("Komponen", "") or "").strip() or "(tanpa nama)"
        bobot = _bobot_persen(k.get("Bobot (%)"))
        nilai = _angka_nilai(k.get("Nilai (0-100)"))
        total_bobot += bobot
        if nilai is None:
            bobot_kosong += bobot
            kontribusi_komponen = 0.0
            persen = None
        else:
            bobot_ada += bobot
            kontribusi_komponen = bobot * nilai / 100.0
            kontribusi += kontribusi_komponen
            persen = (kontribusi_komponen / kontribusi * 100.0) if kontribusi > 0 else 0.0
        rincian.append({
            "Komponen": nama,
            "Bobot (%)": bobot,
            "Nilai (0-100)": nilai,
            "Kontribusi": kontribusi_komponen,
            "Persen": persen,
            "Sudah Dinilai": nilai is not None,
        })
    # Total kontribusi tiap komponen dihitung ulang agar persen konsisten
    for r in rincian:
        if r["Sudah Dinilai"] and kontribusi > 0:
            r["Persen"] = r["Kontribusi"] / kontribusi * 100.0
    selisih = total_bobot - 100.0
    if abs(selisih) <= 0.01:
        status_bobot, pesan_bobot = "pas", "Total bobot komponen sudah 100%."
    elif selisih > 0:
        status_bobot = "lebih"
        pesan_bobot = (f"Total bobot komponen {total_bobot:.1f}% — "
                       f"melebihi 100%. Periksa kembali bobot.")
    else:
        status_bobot = "kurang"
        pesan_bobot = (f"Total bobot komponen {total_bobot:.1f}% — "
                       f"belum 100%. Periksa kembali bobot.")
    return {
        "nilai_akhir": kontribusi,
        "total_bobot": total_bobot,
        "bobot_ada": bobot_ada,
        "bobot_kosong": bobot_kosong,
        "lengkap": bobot_kosong <= 0.01 and len(komponen or []) > 0,
        "ada_komponen": len(komponen or []) > 0,
        "status_bobot": status_bobot,
        "pesan_bobot": pesan_bobot,
        "rincian": rincian,
    }


def konversi_huruf(nilai_akhir: float | None, ambang: dict) -> str:
    """Mengubah nilai 0-100 menjadi indeks huruf berdasarkan ambang."""
    if nilai_akhir is None:
        return "—"
    urut = sorted(ambang.items(), key=lambda kv: float(kv[1]), reverse=True)
    for huruf, batas in urut:
        if nilai_akhir >= float(batas):
            return huruf
    return urut[-1][0] if urut else "—"


def nilai_minimum_dibutuhkan(komponen: list[dict], ambang: dict,
                             skala: dict) -> list[dict]:
    """Nilai rata-rata minimum pada komponen yang belum keluar per huruf.

    Rumus: (ambang − kontribusi komponen yang sudah ada) ÷ (bobot sisa ÷ 100).
    """
    hasil = hitung_nilai_akhir(komponen)
    kontribusi_ada = hasil["nilai_akhir"]
    bobot_sisa = hasil["bobot_kosong"]
    rows = []
    for huruf in huruf_terurut(skala)[::-1]:  # A, AB, B, ...
        ambang_h = float(ambang.get(huruf, 0))
        if bobot_sisa <= 0.01:
            status, nilai, pesan = "selesai", None, "Semua komponen sudah dinilai."
        else:
            # Jika kontribusi yang sudah ada sudah melampaui ambang, tercapai
            butuh = (ambang_h - kontribusi_ada) / (bobot_sisa / 100.0)
            if kontribusi_ada >= ambang_h:
                status, nilai, pesan = "tercapai", 0.0, "Sudah tercapai."
            elif butuh > 100.0:
                status, nilai = "tidak_mungkin", butuh
                pesan = f"Tidak mungkin dicapai (butuh {butuh:.1f} pada komponen sisa)."
            elif butuh <= 0:
                status, nilai, pesan = "tercapai", 0.0, "Sudah tercapai."
            else:
                status, nilai = "angka", butuh
                pesan = f"Butuh rata-rata {butuh:.2f} pada komponen yang belum keluar."
        rows.append({
            "Huruf": huruf,
            "Ambang": ambang_h,
            "Nilai Minimum": nilai,
            "Status": status,
            "Pesan": pesan,
        })
    return rows


# ---------------------------------------------------------------------------
# SIMULASI, TARGET, DAN PREDIKSI
# ---------------------------------------------------------------------------
def ipk_semester_depan(total_sks: float, total_mutu: float,
                       sks_baru: float, ip_baru: float) -> dict:
    """IPK semester depan = (total mutu + SKS baru × IP baru) ÷ (total SKS + SKS baru)."""
    sks_baru = sks_valid(sks_baru)
    total_akhir = sks_valid(total_sks) + sks_baru
    if sks_baru <= 0:
        ipk_sekarang = (total_mutu / total_sks) if total_sks else None
        return {"ipk": None, "pesan": "SKS semester depan harus lebih dari 0.",
                "ipk_sekarang": ipk_sekarang}
    if total_akhir <= 0:
        return {"ipk": None, "pesan": "Belum ada data SKS.", "ipk_sekarang": None}
    ipk = (float(total_mutu) + sks_baru * float(ip_baru)) / total_akhir
    return {"ipk": ipk, "pesan": "", "ipk_sekarang": None}


def ip_dibutuhkan_target(target: float, total_sks: float,
                         total_mutu: float, sks_depan: float,
                         bobot_maks: float = 4.0) -> dict:
    """IP yang dibutuhkan semester depan dan IPK maksimum yang bisa dicapai.

    Rumus:
      butuh = (target × (SKS kini + SKS depan) − total mutu) ÷ SKS depan
      IPK maksimum = (mutu + bobot_maks × SKS depan) ÷ (SKS kini + SKS depan)
    """
    sks_depan = sks_valid(sks_depan)
    total_sks = sks_valid(total_sks)
    total_baru = total_sks + sks_depan
    if sks_depan <= 0:
        return {"ip_dibutuhkan": None, "ipk_maksimum": None,
                "bisa": False, "pesan": "Isi SKS semester depan lebih dari 0."}
    if total_baru <= 0:
        return {"ip_dibutuhkan": None, "ipk_maksimum": None,
                "bisa": False, "pesan": "Belum ada data SKS."}
    ipk_maks = (float(total_mutu) + bobot_maks * sks_depan) / total_baru
    if ipk_maks < float(target) - 1e-9:
        butuh = (float(target) * total_baru - float(total_mutu)) / sks_depan
        return {"ip_dibutuhkan": None, "ipk_maksimum": ipk_maks,
                "bisa": False,
                "pesan": ("Target tidak mungkin dicapai pada semester depan. "
                          f"IPK maksimum yang bisa dicapai {ipk_maks:.2f}; "
                          f"butuh IP {butuh:.2f} (di atas {bobot_maks:.2f}).")}
    butuh = (float(target) * total_baru - float(total_mutu)) / sks_depan
    if butuh <= 0:
        pesan = "Target sudah tercapai dengan IPK saat ini."
        butuh_hasil = 0.0
    else:
        pesan = f"IP semester depan minimal {butuh:.2f} agar target tercapai."
        butuh_hasil = butuh
    return {"ip_dibutuhkan": butuh_hasil, "ipk_maksimum": ipk_maks,
            "bisa": True, "pesan": pesan}


def target_ip_semester(daftar_mk: list[dict], skala: dict,
                       target: float) -> dict:
    """Rata-rata bobot yang dibutuhkan untuk mata kuliah yang belum dinilai."""
    t = ip_semester(daftar_mk, skala)
    sks_kosong = 0.0
    for mk in daftar_mk or []:
        if bobot_dari(mk.get("nilai"), skala) is None:
            sks_kosong += sks_valid(mk.get("sks"))
    if sks_kosong <= 0:
        return {"dibutuhkan": None, "sks_kosong": 0,
                "pesan": "Tidak ada mata kuliah bernilai kosong di semester aktif."}
    total_sks = t["sks_bernilai"] + sks_kosong
    butuh = (float(target) * total_sks - t["total_mutu"]) / sks_kosong
    bobot_maks = max(float(v) for v in skala.values()) if skala else 4.0
    if butuh > bobot_maks + 1e-9:
        pesan = (f"Target tidak mungkin dicapai: butuh rata-rata bobot "
                 f"{butuh:.2f} (di atas {bobot_maks:.2f}) pada mata kuliah "
                 "yang belum dinilai.")
        huruf = "—"
    elif butuh <= 0:
        pesan = "Target sudah pasti tercapai dengan nilai yang sudah ada."
        huruf = "—"
    else:
        huruf = min(skala, key=lambda h: abs(float(skala[h]) - butuh))
        pesan = (f"Rata-rata bobot minimal {butuh:.2f} (setara nilai {huruf} "
                 f"ke atas) untuk {sks_kosong:g} SKS yang belum dinilai.")
    return {"dibutuhkan": butuh, "sks_kosong": sks_kosong,
            "huruf_setara": huruf, "pesan": pesan}


def simulasi_whatif(daftar_mk: list[dict], skala: dict,
                    overrides: dict) -> dict:
    """Simulasi mengubah nilai huruf pada semester aktif."""
    awal = ip_semester(daftar_mk, skala)
    mk_baru = []
    for i, mk in enumerate(daftar_mk or []):
        salin = dict(mk)
        if str(i) in overrides and overrides[str(i)] not in (None, ""):
            salin["nilai"] = overrides[str(i)]
        mk_baru.append(salin)
    akhir = ip_semester(mk_baru, skala)
    delta = None
    if awal["ip"] is not None and akhir["ip"] is not None:
        delta = akhir["ip"] - awal["ip"]
    return {"ip_awal": awal["ip"], "ip_setelah": akhir["ip"],
            "perubahan": delta, "pesan": awal["pesan"]}


def simulasi_ulang(daftar_semester: list[dict], skala: dict,
                   sem_id, indeks: int, nilai_baru: str,
                   mode: str = "ganti") -> dict:
    """Simulasi mengulang satu mata kuliah.

    mode "ganti": bobot baru menggantikan bobot lama.
    mode "rata-rata": bobot lama dan baru dirata-ratakan.
    """
    cum = ipk_kumulatif(daftar_semester, skala)
    mk_target = None
    for sem in daftar_semester or []:
        if sem.get("id") == sem_id:
            daftar = sem.get("mk", []) or []
            if 0 <= indeks < len(daftar):
                mk_target = daftar[indeks]
            break
    if mk_target is None:
        return {"ipk_sekarang": cum["ipk"], "ipk_baru": None,
                "pesan": "Mata kuliah tidak ditemukan."}
    old = bobot_dari(mk_target.get("nilai"), skala)
    new = bobot_dari(nilai_baru, skala)
    if new is None:
        return {"ipk_sekarang": cum["ipk"], "ipk_baru": None,
                "pesan": "Pilih nilai baru terlebih dahulu."}
    if cum["total_sks"] <= 0:
        return {"ipk_sekarang": None, "ipk_baru": None,
                "pesan": "Belum ada nilai yang bisa dihitung."}
    sks = sks_valid(mk_target.get("sks"))
    if old is None:
        # Mata kuliah yang belum dinilai: tambahkan sebagai nilai baru
        total_sks = cum["total_sks"] + sks
        total_mutu = cum["total_mutu"] + sks * new
        return {"ipk_sekarang": cum["ipk"],
                "ipk_baru": (total_mutu / total_sks) if total_sks > 0 else None,
                "pesan": "Mata kuliah sebelumnya belum bernilai; nilai baru ditambahkan."}
    final = (old + new) / 2.0 if mode == "rata-rata" else new
    total_mutu = cum["total_mutu"] - sks * old + sks * final
    ipk_baru = total_mutu / cum["total_sks"]
    return {"ipk_sekarang": cum["ipk"], "ipk_baru": ipk_baru, "pesan": ""}


def predikat_dari_ipk(ipk: float | None, aturan: list[dict]) -> str:
    """Predikat kelulusan berdasarkan IPK (aturan terurut dari IPK tertinggi)."""
    if ipk is None:
        return "—"
    urut = sorted(aturan or [], key=lambda r: float(r.get("IPK Minimal", 0)),
                  reverse=True)
    for r in urut:
        if ipk >= float(r.get("IPK Minimal", 0)):
            return str(r.get("Predikat", "—"))
    return "—"


def tabel_predikat(ipk: float | None, semester: int,
                   aturan: list[dict]) -> list[dict]:
    """Tabel syarat predikat dan status pemenuhan saat ini."""
    rows = []
    for r in aturan or []:
        min_ipk = float(r.get("IPK Minimal", 0))
        maks_sem = r.get("Semester Maksimal", 0) or 0
        ok_ipk = ipk is not None and ipk >= min_ipk
        try:
            ok_sem = int(semester) <= int(maks_sem) if int(maks_sem) > 0 else True
        except (TypeError, ValueError):
            ok_sem = True
        rows.append({
            "Predikat": r.get("Predikat", ""),
            "Syarat IPK": f"≥ {min_ipk:.2f}",
            "Syarat Semester": f"≤ {maks_sem}" if int(maks_sem) > 0 else "—",
            "Terpenuhi": bool(ok_ipk and ok_sem),
            "Status": "Terpenuhi" if (ok_ipk and ok_sem) else "Belum",
        })
    return rows


def estimasi_semester(target_ipk: float, total_sks: float, total_mutu: float,
                      asumsi_ip: float, sks_per_semester: float,
                      maks_semester: int = 60) -> dict:
    """Estimasi berapa semester lagi untuk mencapai target IPK.

    Mengasumsikan IP rata-rata dan SKS per semester ke depan. Mengembalikan
    semester=None dengan pesan jelas bila target tidak mungkin tercapai.
    """
    if total_sks > 0:
        ipk_sekarang = total_mutu / total_sks
        if ipk_sekarang >= target_ipk:
            return {"semester": 0, "pesan": "Target sudah tercapai saat ini.",
                    "ipk_sekarang": ipk_sekarang}
    else:
        ipk_sekarang = None
    sks_per_semester = sks_valid(sks_per_semester)
    if sks_per_semester <= 0:
        return {"semester": None, "ipk_sekarang": ipk_sekarang,
                "pesan": "SKS per semester harus lebih dari 0."}
    if float(asumsi_ip) <= float(target_ipk) and total_sks > 0:
        return {"semester": None, "ipk_sekarang": ipk_sekarang,
                "pesan": (f"Dengan asumsi IP rata-rata {float(asumsi_ip):.2f} "
                          f"(tidak lebih tinggi dari target {float(target_ipk):.2f}), "
                          "target tidak akan pernah tercapai. Naikkan asumsi IP.")}
    sks = float(total_sks)
    mutu = float(total_mutu)
    n = 0
    while n < maks_semester:
        n += 1
        sks += sks_per_semester
        mutu += sks_per_semester * float(asumsi_ip)
        if mutu / sks >= float(target_ipk) - 1e-9:
            return {"semester": n, "ipk_sekarang": ipk_sekarang,
                    "pesan": (f"Estimasi {n} semester lagi dengan asumsi IP "
                              f"{float(asumsi_ip):.2f} dan {sks_per_semester:g} "
                              "SKS per semester.")}
    return {"semester": None, "ipk_sekarang": ipk_sekarang,
            "pesan": (f"Lebih dari {maks_semester} semester dengan asumsi tersebut — "
                      "target kurang realistis. Naikkan asumsi IP.")}


# ---------------------------------------------------------------------------
# PERENCANA DAN ANALISIS
# ---------------------------------------------------------------------------
def proyeksi_multisemester(daftar_semester: list[dict], skala: dict,
                           rencana: list[dict]) -> list[dict]:
    """Proyeksi IPK dari kondisi aktual + rencana semester demi semester."""
    cum = ipk_kumulatif(daftar_semester, skala)
    sks = cum["total_sks"]
    mutu = cum["total_mutu"]
    hasil = [{"Label": "Sekarang", "SKS": sks, "Target IP": None,
              "Proyeksi IPK": cum["ipk"]}]
    for p in rencana or []:
        sks_baru = sks_valid(p.get("sks"))
        ip = p.get("ip", 0)
        try:
            ip = float(ip or 0)
        except (TypeError, ValueError):
            ip = 0.0
        sks += sks_baru
        mutu += sks_baru * ip
        hasil.append({
            "Label": str(p.get("label", "") or "Semester rencana"),
            "SKS": sks_baru,
            "Target IP": ip,
            "Proyeksi IPK": (mutu / sks) if sks > 0 else None,
        })
    return hasil


def rencana_ip(daftar_rencana: list[dict], skala: dict) -> dict:
    """IP rencana dari daftar mata kuliah rencana semester depan."""
    return ip_semester(daftar_rencana, skala)


def analisis_kontribusi(daftar_mk: list[dict], skala: dict) -> list[dict]:
    """Kontribusi tiap mata kuliah bernilai terhadap IP semester aktif."""
    t = ip_semester(daftar_mk, skala)
    rows = []
    for mk in daftar_mk or []:
        bobot = bobot_dari(mk.get("nilai"), skala)
        sks = sks_valid(mk.get("sks"))
        if bobot is None or sks <= 0:
            continue
        mutu = sks * bobot
        rows.append({
            "Mata Kuliah": str(mk.get("nama", "") or "").strip() or "(tanpa nama)",
            "SKS": sks,
            "Mutu": mutu,
            "Persen": (mutu / t["total_mutu"] * 100.0) if t["total_mutu"] > 0 else 0.0,
        })
    rows.sort(key=lambda r: r["Mutu"], reverse=True)
    return rows


def dampak_naik_tingkat(daftar_mk: list[dict], skala: dict) -> list[dict]:
    """Dampak kenaikan satu tingkat nilai terhadap IP semester aktif.

    Diurutkan dari dampak terbesar ke terkecil. Mata kuliah yang sudah
    bernilai tertinggi tidak diikutkan.
    """
    t = ip_semester(daftar_mk, skala)
    if t["sks_bernilai"] <= 0:
        return []
    rows = []
    for mk in daftar_mk or []:
        bobot = bobot_dari(mk.get("nilai"), skala)
        sks = sks_valid(mk.get("sks"))
        if bobot is None or sks <= 0:
            continue
        naik = huruf_naik_satu(mk.get("nilai"), skala)
        if naik is None:
            continue
        bobot_baru = float(skala[naik])
        delta = sks * (bobot_baru - bobot) / t["sks_bernilai"]
        rows.append({
            "Mata Kuliah": str(mk.get("nama", "") or "").strip() or "(tanpa nama)",
            "Nilai Sekarang": str(mk.get("nilai", "")).upper(),
            "Naik ke": naik,
            "Perubahan IP": delta,
        })
    rows.sort(key=lambda r: r["Perubahan IP"], reverse=True)
    return rows


def distribusi_nilai(daftar_mk: list[dict], skala: dict) -> dict[str, float]:
    """Total SKS per huruf nilai (hanya mata kuliah bernilai)."""
    hasil = {h: 0.0 for h in huruf_terurut(skala)}
    for mk in daftar_mk or []:
        bobot = bobot_dari(mk.get("nilai"), skala)
        if bobot is None:
            continue
        sks = sks_valid(mk.get("sks"))
        huruf = str(mk.get("nilai")).strip().upper()
        if huruf in hasil:
            hasil[huruf] += sks
    return hasil


def ringkasan_cerdas(daftar_semester: list[dict], skala: dict,
                     target_ipk: float, sks_depan: float) -> list[str]:
    """Ringkasan teks otomatis dalam bahasa natural untuk halaman Dashboard."""
    pesan: list[str] = []
    cum = ipk_kumulatif(daftar_semester, skala)
    if cum["ipk"] is None:
        return ["Belum ada nilai yang bisa dirangkum. Mulai isi nilai di halaman IP Semester."]
    urut = sorted(daftar_semester or [], key=lambda s: s.get("id", 0))
    aktif = urut[-1] if urut else {"mk": []}
    t = ip_semester(aktif.get("mk", []), skala)
    if t["ip"] is not None:
        pesan.append(
            f"IP semester aktif saat ini {t['ip']:.2f} dari {t['sks_bernilai']:g} SKS bernilai."
        )
    dampak = dampak_naik_tingkat(aktif.get("mk", []), skala)
    if dampak:
        d = dampak[0]
        pesan.append(
            f"Jika nilai {d['Mata Kuliah']} naik ke {d['Naik ke']}, IP semester "
            f"berpotensi naik sekitar +{d['Perubahan IP']:.3f} — dampak terbesar saat ini."
        )
    selisih = float(target_ipk) - cum["ipk"]
    if abs(selisih) > 0.005:
        if selisih > 0:
            pesan.append(
                f"IPK saat ini {cum['ipk']:.2f}, masih kurang {selisih:.2f} poin dari target {float(target_ipk):.2f}."
            )
        else:
            pesan.append(
                f"IPK saat ini {cum['ipk']:.2f}, sudah melewati target {float(target_ipk):.2f} "
                f"sebesar {abs(selisih):.2f} poin."
            )
    else:
        pesan.append(f"IPK saat ini tepat di target {float(target_ipk):.2f}.")
    rencana = ip_dibutuhkan_target(float(target_ipk), cum["total_sks"],
                                   cum["total_mutu"], sks_depan)
    pesan.append(rencana["pesan"])
    if rencana.get("ipk_maksimum") is not None:
        pesan.append(
            f"Dengan {sks_valid(sks_depan):g} SKS semester depan, IPK maksimum "
            f"yang bisa dicapai sekitar {rencana['ipk_maksimum']:.2f}."
        )
    return pesan
