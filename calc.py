"""
calc.py — Fungsi perhitungan murni untuk aplikasi MyGPA.
(Daftar fakultas & prodi UMS ada di bagian 16.)

File ini sengaja TIDAK memakai Streamlit maupun SQLite supaya mudah diuji
dengan pytest. Semua rumus akademik ada di sini:

- IP semester  = Σ(SKS × bobot) ÷ Σ SKS untuk mata kuliah yang sudah bernilai
                 (mata kuliah dengan nilai "-" diabaikan).
- IPK kumulatif = Σ(SKS × bobot) seluruh semester ÷ total SKS; mata kuliah
                 dengan nama sama (tanpa beda huruf besar/kecil & spasi) hanya
                 memakai percobaan terakhir.
- Nilai akhir  = Σ(bobot% × nilai komponen) ÷ 100.
- Nilai minimum komponen sisa = (ambang − kontribusi komponen dinilai)
                                ÷ (bobot sisa ÷ 100).
- IPK maksimum semester depan = (total mutu + 4 × SKS depan)
                                ÷ (total SKS + SKS depan).
"""

from __future__ import annotations

# ---------------------------------------------------------------------------
# KONSTANTA DEFAULT (dapat diubah pengguna lewat menu Pengaturan)
# ---------------------------------------------------------------------------
SKALA_DEFAULT = {
    "A": 4.0,
    "AB": 3.5,
    "B": 3.0,
    "BC": 2.5,
    "C": 2.0,
    "D": 1.0,
    "E": 0.0,
}

# Ambang nilai huruf pada skala 0–100 (untuk nilai akhir & nilai minimum).
AMBANG_DEFAULT = {
    "A": 85,
    "AB": 80,
    "B": 75,
    "BC": 70,
    "C": 65,
    "D": 50,
    "E": 0,
}

# Penanda mata kuliah yang belum punya nilai huruf.
NILAI_KOSONG = "-"


# ---------------------------------------------------------------------------
# UTILITAS UMUM
# ---------------------------------------------------------------------------
def sks_valid(sks) -> float:
    """Mengubah masukan SKS menjadi angka >= 0 (0 bila tidak valid)."""
    try:
        return max(0.0, float(sks))
    except (TypeError, ValueError):
        return 0.0


def bobot_dari(nilai, skala: dict) -> float | None:
    """Bobot satu nilai huruf dari skala.

    Mengembalikan None bila nilai kosong ("-"), None, atau tidak ada di skala
    (misalnya mata kuliah yang belum dinilai → diabaikan dari perhitungan).
    """
    if nilai is None:
        return None
    kunci = str(nilai).strip().upper()
    if not kunci or kunci == NILAI_KOSONG:
        return None
    if kunci not in skala:
        return None
    try:
        return float(skala[kunci])
    except (TypeError, ValueError):
        return None


def huruf_terurut(skala: dict) -> list[str]:
    """Daftar huruf nilai dari bobot terkecil ke terbesar (mis. E … A)."""
    return [h for h in sorted(skala, key=lambda k: float(skala[k]))]


def normalisasi_nama(nama) -> str:
    """Merapikan nama mata kuliah: huruf kecil, spasi berlebih dirapatkan."""
    return " ".join(str(nama or "").strip().lower().split())


# ---------------------------------------------------------------------------
# 1) IP SEMESTER
# ---------------------------------------------------------------------------
def ip_semester(daftar_mk: list[dict], skala: dict | None = None) -> dict:
    """Menghitung IP satu semester.

    Rumus: IP = Σ(SKS × bobot nilai) ÷ Σ SKS.
    Hanya mata kuliah yang sudah bernilai (bukan "-") yang dihitung.
    Pembagian nol ditangani: ip = None dan pesan diisi.
    """
    skala = skala or SKALA_DEFAULT
    total_sks = 0.0
    total_mutu = 0.0
    jumlah_bernilai = 0

    for mk in daftar_mk or []:
        bobot = bobot_dari(mk.get("nilai"), skala)
        sks = sks_valid(mk.get("sks"))
        if bobot is None or sks <= 0:
            # Nilai "-" atau SKS tidak valid → diabaikan.
            continue
        total_sks += sks
        total_mutu += sks * bobot
        jumlah_bernilai += 1

    ip = (total_mutu / total_sks) if total_sks > 0 else None
    return {
        "ip": ip,
        "sks_bernilai": total_sks,
        "total_mutu": total_mutu,
        "jumlah_bernilai": jumlah_bernilai,
        "pesan": ("Belum ada mata kuliah bernilai di semester ini."
                  if ip is None else ""),
    }


# ---------------------------------------------------------------------------
# 2) IPK KUMULATIF
# ---------------------------------------------------------------------------
def ipk_kumulatif(daftar_semester: list[dict], skala: dict | None = None) -> dict:
    """Menghitung IPK dari seluruh semester.

    Aturan penting: jika nama mata kuliah sama (tanpa membedakan huruf besar/
    kecil dan spasi di depan-belakang), hanya PERCOBAAN TERAKHIR yang dihitung.
    Semester yang datang belakangan dianggap percobaan yang lebih baru.
    """
    skala = skala or SKALA_DEFAULT
    terakhir: dict[str, dict] = {}
    tanpa_nama: list[dict] = []

    for sem in daftar_semester or []:
        for mk in sem.get("mk", []) or []:
            bobot = bobot_dari(mk.get("nilai"), skala)
            sks = sks_valid(mk.get("sks"))
            if bobot is None or sks <= 0:
                continue  # belum bernilai → tidak ikut IPK
            kunci = normalisasi_nama(mk.get("nama"))
            if not kunci:
                # Baris tanpa nama tidak bisa dicocokkan → dihitung terpisah.
                tanpa_nama.append({"sks": sks, "bobot": bobot})
            else:
                # Menimpa percobaan sebelumnya dengan nama yang sama.
                terakhir[kunci] = {"sks": sks, "bobot": bobot}

    total_sks = 0.0
    total_mutu = 0.0
    jumlah_mk = 0
    for data in list(terakhir.values()) + tanpa_nama:
        total_sks += data["sks"]
        total_mutu += data["sks"] * data["bobot"]
        jumlah_mk += 1

    ipk = (total_mutu / total_sks) if total_sks > 0 else None
    return {
        "ipk": ipk,
        "total_sks": total_sks,
        "total_mutu": total_mutu,
        "jumlah_mk": jumlah_mk,
        "pesan": ("Belum ada nilai yang bisa dihitung." if ipk is None else ""),
    }


def rekap_semester(daftar_semester: list[dict], skala: dict | None = None) -> list[dict]:
    """Tabel rekap: IP tiap semester dan IPK kumulatif sampai semester itu."""
    skala = skala or SKALA_DEFAULT
    semester_list = list(daftar_semester or [])
    hasil = []
    for i, sem in enumerate(semester_list):
        t = ip_semester(sem.get("mk", []), skala)
        kum = ipk_kumulatif(semester_list[: i + 1], skala)
        hasil.append({
            "nama": sem.get("nama", f"Semester {i + 1}"),
            "sks": t["sks_bernilai"],
            "ip": t["ip"],
            "ipk": kum["ipk"],
        })
    return hasil


# ---------------------------------------------------------------------------
# 3) NILAI AKHIR BERBASIS KOMPONEN
# ---------------------------------------------------------------------------
def _angka_nilai(nilai) -> float | None:
    """Nilai komponen 0–100; None/kosong berarti belum dinilai."""
    if nilai is None:
        return None
    if isinstance(nilai, str):
        nilai = nilai.strip()
        if nilai == "":
            return None
    try:
        return max(0.0, min(100.0, float(nilai)))
    except (TypeError, ValueError):
        return None


def _bobot_persen(bobot) -> float:
    try:
        return max(0.0, float(bobot))
    except (TypeError, ValueError):
        return 0.0


def hitung_nilai_akhir(komponen: list[dict]) -> dict:
    """Menghitung nilai akhir dari komponen penilaian berbobot.

    Rumus: nilai akhir = Σ(bobot% × nilai) ÷ 100.
    Komponen yang belum ada nilainya dianggap belum dinilai (bobotnya masuk
    "bobot sisa" untuk perhitungan nilai minimum).
    """
    total_bobot = 0.0
    bobot_ada = 0.0
    bobot_sisa = 0.0
    kontribusi = 0.0
    rincian = []

    for item in komponen or []:
        nama = str(item.get("nama", "") or "").strip() or "(tanpa nama)"
        bobot = _bobot_persen(item.get("bobot"))
        nilai = _angka_nilai(item.get("nilai"))
        total_bobot += bobot
        if nilai is None:
            bobot_sisa += bobot
            kontribusi_komponen = 0.0
        else:
            bobot_ada += bobot
            kontribusi_komponen = bobot * nilai / 100.0
            kontribusi += kontribusi_komponen
        rincian.append({
            "nama": nama,
            "bobot": bobot,
            "nilai": nilai,
            "kontribusi": kontribusi_komponen,
            "sudah_dinilai": nilai is not None,
        })

    # Persentase kontribusi tiap komponen terhadap nilai akhir sementara.
    for r in rincian:
        r["persen"] = ((r["kontribusi"] / kontribusi * 100.0)
                       if (r["sudah_dinilai"] and kontribusi > 0) else None)

    selisih = total_bobot - 100.0
    if not komponen:
        status_bobot, pesan_bobot = "kosong", "Belum ada komponen penilaian."
    elif abs(selisih) <= 0.01:
        status_bobot, pesan_bobot = "pas", "Total bobot komponen sudah 100%."
    elif selisih > 0:
        status_bobot = "lebih"
        pesan_bobot = (f"Total bobot {total_bobot:g}% — melebihi 100%. "
                       "Periksa kembali bobot komponen.")
    else:
        status_bobot = "kurang"
        pesan_bobot = (f"Total bobot {total_bobot:g}% — belum 100%. "
                       "Periksa kembali bobot komponen.")

    lengkap = bool(komponen) and bobot_sisa <= 0.01
    return {
        "nilai_akhir": kontribusi,
        "total_bobot": total_bobot,
        "bobot_ada": bobot_ada,
        "bobot_sisa": bobot_sisa,
        "lengkap": lengkap,
        "ada_komponen": bool(komponen),
        "status_bobot": status_bobot,
        "pesan_bobot": pesan_bobot,
        "rincian": rincian,
    }


def konversi_huruf(nilai_akhir: float | None, ambang: dict | None = None) -> str:
    """Mengubah nilai akhir (0–100) menjadi indeks huruf memakai ambang."""
    ambang = ambang or AMBANG_DEFAULT
    if nilai_akhir is None:
        return NILAI_KOSONG
    urut = sorted(ambang.items(), key=lambda kv: float(kv[1]), reverse=True)
    for huruf, batas in urut:
        if float(nilai_akhir) >= float(batas):
            return huruf
    return urut[-1][0] if urut else NILAI_KOSONG


def status_kelulusan(nilai_akhir: float | None, ambang: dict | None = None,
                     lengkap: bool = True) -> str:
    """Status mata kuliah: 'Lulus', 'Tidak lulus', atau 'Belum lengkap'."""
    if not lengkap or nilai_akhir is None:
        return "Belum lengkap"
    huruf = konversi_huruf(nilai_akhir, ambang)
    return "Tidak lulus" if huruf == "E" else "Lulus"


# ---------------------------------------------------------------------------
# 4) NILAI MINIMUM KOMPONEN YANG BELUM DINILAI
# ---------------------------------------------------------------------------
def nilai_minimum_dibutuhkan(komponen: list[dict], ambang: dict | None = None,
                             skala: dict | None = None) -> list[dict]:
    """Nilai rata-rata minimum pada komponen sisa agar tiap huruf tercapai.

    Rumus:
        butuh = (ambang − kontribusi komponen yang sudah dinilai)
                ÷ (bobot sisa ÷ 100)

    Tiap baris hasil berisi huruf, ambang, nilai minimum, dan pesan status:
    "angka", "tercapai", "tidak_mungkin", atau "tidak_ada_sisa".
    """
    ambang = ambang or AMBANG_DEFAULT
    skala = skala or SKALA_DEFAULT
    hasil = hitung_nilai_akhir(komponen)
    kontribusi_ada = hasil["nilai_akhir"]
    bobot_sisa = hasil["bobot_sisa"]

    baris = []
    for huruf in huruf_terurut(skala)[::-1]:  # urut A, AB, B, ...
        batas = float(ambang.get(huruf, 0))
        if bobot_sisa <= 0.01:
            status = "tidak_ada_sisa"
            nilai, pesan = None, "Semua komponen sudah dinilai."
        else:
            butuh = (batas - kontribusi_ada) / (bobot_sisa / 100.0)
            if kontribusi_ada >= batas:
                status, nilai = "tercapai", 0.0
                pesan = "Sudah tercapai dengan nilai yang ada."
            elif butuh > 100.0:
                status, nilai = "tidak_mungkin", butuh
                pesan = (f"Tidak mungkin: butuh {butuh:.1f} pada komponen sisa "
                         "(maksimal 100).")
            else:
                status, nilai = "angka", butuh
                pesan = f"Butuh rata-rata {butuh:.2f} pada komponen sisa."
        baris.append({
            "huruf": huruf,
            "ambang": batas,
            "nilai_minimum": nilai,
            "status": status,
            "pesan": pesan,
        })
    return baris


# ---------------------------------------------------------------------------
# 5) IPK MAKSIMUM SEMESTER DEPAN
# ---------------------------------------------------------------------------
def ipk_maksimum(total_sks: float, total_mutu: float, sks_depan: float,
                 bobot_maks: float | None = None) -> float | None:
    """IPK maksimum yang mungkin dicapai setelah semester depan.

    Rumus: (total mutu + 4 × SKS semester depan) ÷ (total SKS + SKS depan).
    Angka 4 memakai bobot tertinggi pada skala (default 4.0).
    Mengembalikan None bila total SKS + SKS depan = 0 (pembagian nol).
    """
    total_sks = sks_valid(total_sks)
    sks_depan = sks_valid(sks_depan)
    if bobot_maks is None:
        bobot_maks = max(float(v) for v in SKALA_DEFAULT.values())
    penyebut = total_sks + sks_depan
    if penyebut <= 0:
        return None
    return (float(total_mutu) + float(bobot_maks) * sks_depan) / penyebut


def format_angka(nilai: float | None, desimal: int = 2) -> str:
    """Membantu tampilan: angka dibulatkan; None menjadi '-'. (opsional)"""
    if nilai is None:
        return "-"
    return f"{float(nilai):.{int(desimal)}f}"


# ---------------------------------------------------------------------------
# 7) TAMBAHAN UNTUK HALAMAN DASHBOARD (RINGKASAN STUDI)
# ---------------------------------------------------------------------------
# Batas default SKS per semester (sesuaikan dengan aturan kampus) dan target
# total SKS kelulusan default.
BATAS_SKS_SEMESTER_DEFAULT = 24
TARGET_SKS_KELULUSAN_DEFAULT = 144
SKS_SEMESTER_DEPAN_DEFAULT = 20

# Predikat kelulusan berdasarkan IPK (dari yang tertinggi ke terendah).
PREDIKAT_DEFAULT = [
    ("Cumlaude", 3.51),
    ("Sangat Memuaskan", 3.01),
    ("Memuaskan", 2.76),
    ("Cukup", 2.00),
    ("Kurang", 0.00),
]


def total_sks_lulus(daftar_semester: list[dict], skala: dict | None = None) -> float:
    """Total SKS yang sudah lulus (nilai bukan E), memakai percobaan terakhir.

    Aturan sama seperti IPK: nama mata kuliah yang sama (tanpa beda huruf
    besar/kecil & spasi) hanya dihitung sekali memakai nilai paling akhir.
    Nilai "-" (belum dinilai) dan nilai E tidak dihitung lulus.
    """
    skala = skala or SKALA_DEFAULT
    terakhir: dict[str, dict] = {}
    tanpa_nama: list[dict] = []
    for sem in daftar_semester or []:
        for mk in sem.get("mk", []) or []:
            bobot = bobot_dari(mk.get("nilai"), skala)
            sks = sks_valid(mk.get("sks"))
            if bobot is None or sks <= 0:
                continue  # belum dinilai / tidak valid → tidak dihitung
            kunci = normalisasi_nama(mk.get("nama"))
            data = {"sks": sks, "nilai": str(mk.get("nilai")).strip().upper()}
            if not kunci:
                tanpa_nama.append(data)
            else:
                terakhir[kunci] = data
    total = 0.0
    for data in list(terakhir.values()) + tanpa_nama:
        if data["nilai"] != "E":
            total += data["sks"]
    return total


def predikat_dari_ipk(ipk: float | None) -> str:
    """Predikat kelulusan dari IPK; '-' bila IPK belum ada."""
    if ipk is None:
        return NILAI_KOSONG
    for nama, batas in PREDIKAT_DEFAULT:
        if float(ipk) >= float(batas):
            return nama
    return "Kurang"


def selisih_ipk(ipk: float | None, target_ipk: float | None) -> float | None:
    """Selisih IPK terhadap target (positif = sudah melewati target)."""
    if ipk is None or target_ipk is None:
        return None
    return float(ipk) - float(target_ipk)


def ip_dibutuhkan_target(total_sks: float, total_mutu: float,
                         target_ipk: float, sks_depan: float,
                         bobot_maks: float | None = None) -> dict:
    """IP yang dibutuhkan semester depan agar target IPK tercapai.

    Rumus: (target × (SKS kini + SKS depan) − total mutu) ÷ SKS depan.
    IPK maksimum = (total mutu + bobot_maks × SKS depan) ÷ total SKS baru.
    Bila SKS depan 0 → ip_dibutuhkan None (pembagian nol) dengan pesan.
    Bila target melampaui kemampuan → bisa=False dengan pesan jelas.
    """
    total_sks = sks_valid(total_sks)
    sks_depan = sks_valid(sks_depan)
    try:
        target_ipk = float(target_ipk)
    except (TypeError, ValueError):
        target_ipk = 0.0
    if bobot_maks is None:
        bobot_maks = max(float(v) for v in SKALA_DEFAULT.values())

    if sks_depan <= 0:
        return {
            "ip_dibutuhkan": None,
            "ip_dibutuhkan_mentah": None,
            "ipk_maksimum": ipk_maksimum(total_sks, total_mutu, 0, bobot_maks),
            "bisa": False,
            "pesan": "SKS semester depan belum diisi (pembagian nol).",
        }

    total_baru = total_sks + sks_depan
    maks = ipk_maksimum(total_sks, total_mutu, sks_depan, bobot_maks)
    butuh = (target_ipk * total_baru - float(total_mutu)) / sks_depan

    if butuh > float(bobot_maks) + 1e-9:
        return {
            "ip_dibutuhkan": None,
            "ip_dibutuhkan_mentah": butuh,
            "ipk_maksimum": maks,
            "bisa": False,
            "pesan": (f"Target {target_ipk:.2f} belum bisa dicapai dalam satu "
                      f"semester: butuh IP {butuh:.2f}, di atas batas "
                      f"{float(bobot_maks):.2f}."),
        }
    if butuh <= 0:
        return {
            "ip_dibutuhkan": 0.0,
            "ip_dibutuhkan_mentah": butuh,
            "ipk_maksimum": maks,
            "bisa": True,
            "pesan": "Target sudah tercapai dengan IPK saat ini.",
        }
    return {
        "ip_dibutuhkan": butuh,
        "ip_dibutuhkan_mentah": butuh,
        "ipk_maksimum": maks,
        "bisa": True,
        "pesan": (f"Butuh IP sekitar {butuh:.2f} pada {sks_depan:g} SKS "
                  "semester depan."),
    }


def metrik_dashboard(daftar_semester: list[dict], skala: dict | None = None,
                     target_ipk: float = 3.5,
                     sks_depan: float = SKS_SEMESTER_DEPAN_DEFAULT,
                     batas_sks: float = BATAS_SKS_SEMESTER_DEFAULT) -> dict:
    """Mengumpulkan semua metrik utama untuk halaman Dashboard/Ringkasan Studi."""
    skala = skala or SKALA_DEFAULT
    daftar_semester = list(daftar_semester or [])
    maks_bobot = max(float(v) for v in skala.values()) if skala else 4.0

    # Semester aktif = semester terakhir yang ada di data.
    aktif = daftar_semester[-1] if daftar_semester else {"nama": "", "mk": []}
    hasil_ip = ip_semester(aktif.get("mk", []), skala)
    cum = ipk_kumulatif(daftar_semester, skala)
    lulus = total_sks_lulus(daftar_semester, skala)
    target = float(target_ipk or 0)
    rencana = ip_dibutuhkan_target(cum["total_sks"], cum["total_mutu"],
                                   target, sks_depan, maks_bobot)
    beban = sum(sks_valid(mk.get("sks")) for mk in (aktif.get("mk", []) or []))
    try:
        batas = float(batas_sks)
    except (TypeError, ValueError):
        batas = float(BATAS_SKS_SEMESTER_DEFAULT)

    ipk = cum["ipk"]
    return {
        "nama_semester": aktif.get("nama", ""),
        "ip_semester": hasil_ip["ip"],
        "ipk": ipk,
        "sks_lulus": lulus,
        "total_sks": cum["total_sks"],
        "total_mutu": cum["total_mutu"],
        "target_ipk": target,
        "sks_depan": sks_valid(sks_depan),
        "ip_dibutuhkan": rencana["ip_dibutuhkan"],
        "ip_dibutuhkan_mentah": rencana["ip_dibutuhkan_mentah"],
        "ipk_maksimum": rencana["ipk_maksimum"],
        "bisa_target": rencana["bisa"],
        "pesan_ip": rencana["pesan"],
        "selisih_ipk": selisih_ipk(ipk, target),
        "predikat": predikat_dari_ipk(ipk),
        "beban_sks_aktif": beban,
        "batas_sks": batas,
        "beban_lebih": beban > batas,
        "ada_data": ipk is not None,
        "bobot_maks": maks_bobot,
    }


def _dampak_naik_satu_tingkat(daftar_mk: list[dict], skala: dict) -> dict | None:
    """Mata kuliah di satu semester dengan dampak kenaikan 1 tingkat terbesar."""
    t = ip_semester(daftar_mk, skala)
    if t["sks_bernilai"] <= 0:
        return None
    urut = huruf_terurut(skala)
    terbaik = None
    for mk in daftar_mk or []:
        bobot = bobot_dari(mk.get("nilai"), skala)
        sks = sks_valid(mk.get("sks"))
        if bobot is None or sks <= 0:
            continue
        nama = str(mk.get("nama", "") or "").strip() or "(tanpa nama)"
        huruf_sekarang = str(mk.get("nilai")).strip().upper()
        if huruf_sekarang not in urut:
            continue
        pos = urut.index(huruf_sekarang)
        if pos + 1 >= len(urut):
            continue  # sudah nilai tertinggi
        huruf_naik = urut[pos + 1]
        delta = sks * (float(skala[huruf_naik]) - bobot) / t["sks_bernilai"]
        if delta <= 0:
            continue
        if terbaik is None or delta > terbaik["delta"]:
            terbaik = {"nama": nama, "delta": delta, "naik_ke": huruf_naik}
    return terbaik


def catatan_otomatis(daftar_semester: list[dict], skala: dict | None = None,
                     target_ipk: float = 3.5,
                     sks_depan: float = SKS_SEMESTER_DEPAN_DEFAULT,
                     batas_sks: float = BATAS_SKS_SEMESTER_DEFAULT) -> list[str]:
    """Membuat 2–4 kalimat catatan bahasa Indonesia dari data pengguna."""
    skala = skala or SKALA_DEFAULT
    m = metrik_dashboard(daftar_semester, skala, target_ipk, sks_depan, batas_sks)
    if not m["ada_data"]:
        return [
            "Belum ada nilai yang bisa dirangkum untuk saat ini.",
            "Isi nilai mata kuliah di menu IP Semester agar catatan otomatis muncul.",
        ]

    kalimat: list[str] = []
    daftar = list(daftar_semester or [])
    aktif = daftar[-1] if daftar else {"mk": []}

    dampak = _dampak_naik_satu_tingkat(aktif.get("mk", []), skala)
    if dampak:
        kalimat.append(
            f"Jika nilai {dampak['nama']} naik menjadi {dampak['naik_ke']}, "
            f"IP semester aktif berpotensi bertambah sekitar {dampak['delta']:+.3f}."
        )

    if m["ipk"] is not None:
        sel = m["selisih_ipk"]
        if sel is not None and sel < -0.005:
            kalimat.append(
                f"IPK kamu {m['ipk']:.2f}, masih kurang {abs(sel):.2f} poin dari "
                f"target {m['target_ipk']:.2f}."
            )
        elif sel is not None and sel > 0.005:
            kalimat.append(
                f"IPK kamu {m['ipk']:.2f}, sudah melewati target "
                f"{m['target_ipk']:.2f} sebesar {sel:.2f} poin."
            )
        else:
            kalimat.append(
                f"IPK kamu {m['ipk']:.2f} sudah tepat di target "
                f"{m['target_ipk']:.2f}."
            )

    if m["ip_dibutuhkan"] is not None and m["ip_dibutuhkan"] > 0:
        kalimat.append(
            f"Dengan {m['sks_depan']:g} SKS semester depan, kamu butuh IP sekitar "
            f"{m['ip_dibutuhkan']:.2f} agar target IPK tercapai."
        )
    elif not m["bisa_target"]:
        kalimat.append(m["pesan_ip"])

    if m["beban_lebih"]:
        kalimat.append(
            f"Beban {m['beban_sks_aktif']:g} SKS semester ini melebihi batas "
            f"{m['batas_sks']:g} SKS, sebaiknya dikurangi."
        )
    else:
        kalimat.append(
            f"Beban {m['beban_sks_aktif']:g} SKS semester ini masih dalam batas "
            f"{m['batas_sks']:g} SKS."
        )
    return kalimat[:4]


def progres_studi(sks_lulus: float, target_sks_kelulusan: float | None) -> dict:
    """Persentase progres SKS lulus terhadap target total SKS kelulusan.

    Bila target belum diisi (None/<=0): persen None dan pesan meminta mengisi.
    """
    pesan_kosong = "Isi total SKS kelulusan di Pengaturan"
    try:
        target = float(target_sks_kelulusan) if target_sks_kelulusan is not None else 0.0
    except (TypeError, ValueError):
        target = 0.0
    if target <= 0:
        return {"persen": None, "sisa": None, "pesan": pesan_kosong}
    sks = sks_valid(sks_lulus)
    persen = min(100.0, sks / target * 100.0)
    return {"persen": persen, "sisa": max(0.0, target - sks), "pesan": ""}


def data_tren(daftar_semester: list[dict], skala: dict | None = None,
              target_ipk: float | None = None) -> list[dict]:
    """Data grafik tren: IP per semester dan IPK kumulatif sampai semester itu.

    Semester yang belum punya nilai bernilai tidak diikutkan. Hasil kosong
    berarti belum ada data semester yang bisa digambar.
    """
    skala = skala or SKALA_DEFAULT
    rekap = rekap_semester(daftar_semester, skala)
    hasil = []
    for r in rekap:
        if r["ip"] is None and r["ipk"] is None:
            continue
        hasil.append({
            "semester": r["nama"],
            "ip": r["ip"],
            "ipk": r["ipk"],
            "target": float(target_ipk) if target_ipk is not None else None,
        })
    return hasil


def buat_ringkasan_teks(profil: dict | None, daftar_semester: list[dict],
                        skala: dict | None = None,
                        target_sks_kelulusan: float | None = None) -> str:
    """Membuat isi file .txt ringkasan studi (metrik utama + catatan)."""
    profil = profil or {}
    skala = skala or SKALA_DEFAULT
    m = metrik_dashboard(daftar_semester, skala,
                         float(profil.get("target_ipk", 3.5) or 0))
    prog = progres_studi(m["sks_lulus"], target_sks_kelulusan)

    def angka(nilai):
        return format_angka(nilai, 2)

    baris = [
        "Ringkasan Studi — MyGPA",
        "=" * 32,
        f"Nama              : {profil.get('nama', '') or '-'}",
        f"Program studi     : {profil.get('prodi', '') or '-'}",
        f"Target IPK        : {angka(m['target_ipk'])}",
        f"Semester aktif    : {m['nama_semester'] or '-'}",
        f"IP semester aktif : {angka(m['ip_semester'])}",
        f"IPK kumulatif     : {angka(m['ipk'])}",
        f"Total SKS lulus   : {m['sks_lulus']:g}",
        f"Selisih ke target : {angka(m['selisih_ipk'])}",
        f"Predikat          : {m['predikat']}",
        f"IP dibutuhkan (semester depan): "
        f"{angka(m['ip_dibutuhkan']) if m['ip_dibutuhkan'] is not None else '-'}",
        f"IPK maksimum semester depan    : {angka(m['ipk_maksimum'])}",
    ]
    if prog["persen"] is None:
        baris.append("Progres studi     : -")
    else:
        baris.append(f"Progres studi     : {m['sks_lulus']:g} / "
                     f"{float(target_sks_kelulusan):g} SKS "
                     f"({prog['persen']:.1f}%)")
    baris.append("")
    baris.append("Catatan Otomatis:")
    for kalimat in catatan_otomatis(daftar_semester, skala, m["target_ipk"]):
        baris.append(f"- {kalimat}")
    return "\n".join(baris) + "\n"


# ---------------------------------------------------------------------------
# 8) SIMULASI WHAT-IF DARI TABEL ISIAN PENGGUNA
# ---------------------------------------------------------------------------
# Nama kolom tabel what-if di halaman Simulasi What-if.
KOLOM_WHATIF_NAMA = "Nama mata kuliah"
KOLOM_WHATIF_SKS = "SKS"
KOLOM_WHATIF_AWAL = "Nilai awal"
KOLOM_WHATIF_SIMULASI = "Nilai simulasi"


def baris_whatif_valid(baris_tabel: list[dict], kolom_nilai: str) -> list[dict]:
    """Mengambil baris tabel what-if yang layak dihitung.

    Baris diabaikan bila nama mata kuliah kosong, SKS tidak valid (<= 0),
    atau nilai pada ``kolom_nilai`` masih "-" (belum dinilai).
    Hasil berupa daftar {"nama", "sks", "nilai"} siap dipakai ip_semester().
    """
    hasil = []
    for baris in baris_tabel or []:
        if not isinstance(baris, dict):
            continue
        nama = str(baris.get(KOLOM_WHATIF_NAMA, "") or "").strip()
        if not nama:
            continue  # baris tanpa nama diabaikan
        sks = sks_valid(baris.get(KOLOM_WHATIF_SKS, 0))
        if sks <= 0:
            continue
        nilai = str(baris.get(kolom_nilai, NILAI_KOSONG) or NILAI_KOSONG)
        nilai = nilai.strip().upper()
        if nilai == "" or nilai == NILAI_KOSONG:
            continue  # nilai "-" diabaikan
        hasil.append({"nama": nama, "sks": sks, "nilai": nilai})
    return hasil


def hitung_whatif(baris_tabel: list[dict], skala: dict | None = None) -> dict:
    """Menghitung IP awal, IP simulasi, dan perubahan dari tabel what-if.

    - IP awal    = ip_semester dari kolom "Nilai awal".
    - IP simulasi = ip_semester dari kolom "Nilai simulasi".
    - Perubahan  = IP simulasi − IP awal.
    Pembagian nol ditangani: nilainya None dengan pesan yang jelas.
    """
    skala = skala or SKALA_DEFAULT
    baris_awal = baris_whatif_valid(baris_tabel, KOLOM_WHATIF_AWAL)
    baris_simulasi = baris_whatif_valid(baris_tabel, KOLOM_WHATIF_SIMULASI)
    awal = ip_semester(baris_awal, skala)
    simulasi = ip_semester(baris_simulasi, skala)

    perubahan = None
    if awal["ip"] is not None and simulasi["ip"] is not None:
        perubahan = simulasi["ip"] - awal["ip"]

    pesan = ""
    if awal["ip"] is None and simulasi["ip"] is None:
        pesan = "Isi minimal satu mata kuliah dengan nilai"
    elif awal["ip"] is None:
        pesan = "Isi kolom Nilai awal untuk membandingkan."
    elif simulasi["ip"] is None:
        pesan = "Isi kolom Nilai simulasi untuk melihat perubahannya."

    return {
        "ip_awal": awal["ip"],
        "ip_simulasi": simulasi["ip"],
        "perubahan": perubahan,
        "jumlah_awal": awal["jumlah_bernilai"],
        "jumlah_simulasi": simulasi["jumlah_bernilai"],
        "pesan": pesan,
    }


def format_perubahan(nilai: float | None, desimal: int = 2) -> str:
    """Format perubahan dengan tanda + / − dan desimal tetap (mis. '+0.25')."""
    if nilai is None:
        return NILAI_KOSONG
    if abs(float(nilai)) < 0.005:
        return f"{0.0:.{desimal}f}"
    return f"{float(nilai):+.{desimal}f}"


# ---------------------------------------------------------------------------
# 9) SKENARIO SEMESTER DEPAN
# ---------------------------------------------------------------------------
# Baris skenario baku yang selalu ditampilkan di tabel hasil.
IP_SKENARIO_BAKU = (3.00, 3.50, 4.00)


def parse_angka_desimal(teks, default: float = 0.0) -> float:
    """Membaca angka desimal dari teks; menerima koma maupun titik.

    Contoh: "3,80" dan "3.80" sama-sama menghasilkan 3.8. Teks kosong atau
    tidak valid menghasilkan default.
    """
    if isinstance(teks, (int, float)):
        return float(teks)
    s = str(teks if teks is not None else "").strip().replace(" ", "")
    s = s.replace(",", ".")
    if s.count(".") > 1:
        return float(default)
    if s in ("", "-", "+", "."):
        return float(default)
    try:
        return float(s)
    except (TypeError, ValueError):
        return float(default)


def ipk_setelah_semester_depan(ipk_sekarang: float | None,
                               sks_sekarang: float | None,
                               sks_depan: float | None,
                               ip_depan: float | None) -> float:
    """IPK setelah semester depan dengan IP tertentu.

    Rumus: IPK baru = (IPK sekarang × SKS sekarang + IP depan × SKS depan)
                      ÷ (SKS sekarang + SKS depan).

    Mengembalikan None bila:
    - IPK sekarang / SKS sekarang belum ada (None), atau
    - SKS semester depan <= 0 (pembagian nol).
    """
    if ipk_sekarang is None or sks_sekarang is None or ip_depan is None:
        return None
    sks_kini = sks_valid(sks_sekarang)
    sks_baru = sks_valid(sks_depan)
    if sks_kini <= 0 and sks_baru <= 0:
        return None
    if sks_baru <= 0:
        return None
    try:
        ipk = float(ipk_sekarang)
        ip = float(ip_depan)
    except (TypeError, ValueError):
        return None
    total_sks = sks_kini + sks_baru
    if total_sks <= 0:
        return None
    return (ipk * sks_kini + ip * sks_baru) / total_sks


def tabel_skenario_semester_depan(ipk_sekarang: float | None,
                                  sks_sekarang: float | None,
                                  sks_depan: float | None,
                                  ip_skenario: float | None = None) -> dict:
    """Tabel skenario semester depan: baris baku + satu baris IP sendiri.

    Baris tetap: 3.00, 3.50, 4.00, dan ip_skenario (bila diisi). Hasil
    dibulatkan 2 desimal. Mengembalikan dict:
      - baris: list {"ip": float, "ipk": float|None, "ipk_2": str|None}
      - pesan: pesan jelas bila data kosong atau SKS semester depan 0
      - bisa: bool (apakah tabel bisa ditampilkan)
    """
    if ipk_sekarang is None or sks_sekarang is None:
        return {"baris": [], "pesan": "Belum ada data nilai", "bisa": False}
    sks_kini = sks_valid(sks_sekarang)
    sks_baru = sks_valid(sks_depan)
    if sks_kini <= 0:
        return {"baris": [], "pesan": "Belum ada data nilai", "bisa": False}
    if sks_baru <= 0:
        return {"baris": [],
                "pesan": "SKS semester depan harus lebih dari 0 agar skenario bisa dihitung.",
                "bisa": False}

    daftar_ip = list(IP_SKENARIO_BAKU)
    if ip_skenario is not None:
        try:
            ip_sendiri = max(0.0, min(4.0, float(ip_skenario)))
        except (TypeError, ValueError):
            ip_sendiri = None
        if ip_sendiri is not None:
            daftar_ip.append(ip_sendiri)

    baris = []
    for ip in daftar_ip:
        ipk_baru = ipk_setelah_semester_depan(ipk_sekarang, sks_kini,
                                              sks_baru, ip)
        baris.append({
            "ip": ip,
            "ipk": ipk_baru,
            "ipk_2": format_angka(ipk_baru, 2),
        })
    return {"baris": baris, "pesan": "", "bisa": True}


def format_ip_dua_desimal(nilai: float | None) -> str:
    """Format IP/angka skenario dengan tepat 2 desimal (None menjadi '-')."""
    if nilai is None:
        return NILAI_KOSONG
    try:
        return f"{float(nilai):.2f}"
    except (TypeError, ValueError):
        return NILAI_KOSONG


# ---------------------------------------------------------------------------
# 10) SIMULASI ULANG NILAI (NILAI BARU MENGGANTIKAN NILAI LAMA)
# ---------------------------------------------------------------------------
def ipk_jika_diulang(daftar_semester: list[dict], nama_mk: str,
                     nilai_baru: str, skala: dict | None = None) -> dict:
    """Menghitung IPK bila satu mata kuliah diulang dengan nilai baru.

    Aturan:
    - Pencocokan nama tidak peka huruf besar/kecil dan mengabaikan spasi
      depan/belakang (memakai normalisasi_nama).
    - Bila mata kuliah muncul lebih dari sekali (di semester berbeda), yang
      dipakai adalah PERCOBAAN TERAKHIR (berdasarkan urutan semester).
    - Nilai baru MENGGANTIKAN nilai lama; SKS tetap seperti di data.
    - Perhitungan akhir memakai ipk_kumulatif() pada salinan data.

    Mengembalikan dict:
      ditemukan           : bool
      ipk_sekarang        : IPK dari data tersimpan (None bila belum ada nilai)
      ipk_diulang         : IPK setelah nilai diganti (None bila tidak ditemukan)
      pesan               : pesan kesalahan/penjelas
      jumlah_kemunculan   : berapa kali nama itu muncul di data
      semester_terakhir   : nama semester percobaan terakhir yang dipakai
      nilai_lama          : nilai huruf lama pada percobaan terakhir
    """
    skala = skala or SKALA_DEFAULT
    daftar = list(daftar_semester or [])
    ipk_kini = ipk_kumulatif(daftar, skala)["ipk"]

    kunci_cari = normalisasi_nama(nama_mk)
    if not kunci_cari:
        return {
            "ditemukan": False,
            "ipk_sekarang": ipk_kini,
            "ipk_diulang": None,
            "pesan": "Isi nama mata kuliah",
            "jumlah_kemunculan": 0,
            "semester_terakhir": "",
            "nilai_lama": "",
        }

    # Cari semua kemunculan; simpan lokasi percobaan terakhir.
    jumlah = 0
    lokasi_terakhir = None  # (indeks_semester, indeks_mk)
    nilai_lama = ""
    label_semester = ""
    for i_sem, sem in enumerate(daftar):
        for i_mk, mk in enumerate(sem.get("mk", []) or []):
            if normalisasi_nama(mk.get("nama")) != kunci_cari:
                continue
            jumlah += 1
            # Urutan semester di daftar dianggap urutan percobaan (yang
            # belakangan = percobaan terbaru).
            lokasi_terakhir = (i_sem, i_mk)
            nilai_lama = str(mk.get("nilai", "") or "")
            label_semester = sem.get("nama", f"Semester {i_sem + 1}")

    if lokasi_terakhir is None:
        return {
            "ditemukan": False,
            "ipk_sekarang": ipk_kini,
            "ipk_diulang": None,
            "pesan": "Mata kuliah tidak ditemukan. Isi dulu di menu IP Semester.",
            "jumlah_kemunculan": 0,
            "semester_terakhir": "",
            "nilai_lama": "",
        }

    # Salinan dangkal yang cukup: daftar semester + mk disalin agar data asli
    # tidak berubah, lalu nilai percobaan terakhir diganti.
    salinan = []
    for sem in daftar:
        salin_sem = dict(sem)
        salin_sem["mk"] = [dict(mk) for mk in (sem.get("mk", []) or [])]
        salinan.append(salin_sem)
    i_sem, i_mk = lokasi_terakhir
    nilai_baru_bersih = str(nilai_baru or "").strip().upper()
    salinan[i_sem]["mk"][i_mk]["nilai"] = nilai_baru_bersih

    ipk_baru = ipk_kumulatif(salinan, skala)["ipk"]
    return {
        "ditemukan": True,
        "ipk_sekarang": ipk_kini,
        "ipk_diulang": ipk_baru,
        "pesan": "",
        "jumlah_kemunculan": jumlah,
        "semester_terakhir": label_semester,
        "nilai_lama": nilai_lama,
    }


# ---------------------------------------------------------------------------
# 11) RENCANA SEMESTER: STATUS BEBAN SKS & PROYEKSI IPK
# ---------------------------------------------------------------------------
# Nama kolom tabel rencana semester (dipakai app.py).
KOLOM_RENCANA_NAMA = "Nama mata kuliah"
KOLOM_RENCANA_SKS = "SKS"
KOLOM_RENCANA_NILAI = "Target nilai"


def status_beban_sks(total_sks: float, batas: float | None = None,
                     batas_normal: float | None = None) -> dict:
    """Status beban SKS rencana: 'Normal', 'Di atas normal', 'Melebihi batas'.

    - Melebihi batas : total_sks > batas (batas maksimum, default 24).
    - Di atas normal : total_sks > batas_normal (bila diberikan) atau
                       setara batas_normal = batas × 20/24 (20 jika batas 24).
    - Normal         : selain itu (termasuk total 0).
    """
    try:
        total = float(total_sks or 0)
    except (TypeError, ValueError):
        total = 0.0
    try:
        maks = float(batas) if batas is not None else float(BATAS_SKS_SEMESTER_DEFAULT)
    except (TypeError, ValueError):
        maks = float(BATAS_SKS_SEMESTER_DEFAULT)
    if maks <= 0:
        maks = float(BATAS_SKS_SEMESTER_DEFAULT)
    if batas_normal is None:
        normal = maks * (20.0 / 24.0)
    else:
        try:
            normal = float(batas_normal)
        except (TypeError, ValueError):
            normal = maks * (20.0 / 24.0)
    if normal <= 0 or normal > maks:
        normal = maks

    if total > maks:
        status, warna = "Melebihi batas", "merah"
    elif total > normal:
        status, warna = "Di atas normal", "oranye"
    else:
        status, warna = "Normal", "hijau"
    return {
        "total_sks": total,
        "batas": maks,
        "batas_normal": normal,
        "status": status,
        "warna": warna,
    }


def baris_rencana_valid(baris_tabel: list[dict], skala: dict | None = None) -> list[dict]:
    """Baris rencana yang dihitung IP-nya (target nilai bukan '-' dan nama ada)."""
    skala = skala or SKALA_DEFAULT
    hasil = []
    for baris in baris_tabel or []:
        if not isinstance(baris, dict):
            continue
        # Terima nama kunci versi tabel editor maupun versi database.
        nama = baris.get(KOLOM_RENCANA_NAMA, baris.get("nama", ""))
        nama = str(nama or "").strip()
        if not nama:
            continue
        sks = sks_valid(baris.get(KOLOM_RENCANA_SKS, baris.get("sks", 0)))
        if sks <= 0:
            continue
        nilai = baris.get(KOLOM_RENCANA_NILAI,
                          baris.get("target_nilai", baris.get("nilai", NILAI_KOSONG)))
        nilai = str(nilai or NILAI_KOSONG).strip().upper()
        if nilai == "" or nilai == NILAI_KOSONG:
            continue  # target belum ditentukan → tidak dihitung IP rencana
        if bobot_dari(nilai, skala) is None:
            continue
        hasil.append({"nama": nama, "sks": sks, "nilai": nilai})
    return hasil


def proyeksi_ipk(daftar_semester: list[dict], rencana_semester: list[dict],
                 skala: dict | None = None) -> list[dict]:
    """Proyeksi IPK kumulatif di akhir tiap semester rencana.

    rencana_semester: daftar {"label", "sks", "ip"} (target IP 0.00–4.00).
    Mulai dari IPK dan total SKS yang sudah ada di data tersimpan, lalu
    menambah SKS dan mutu (SKS × target IP) tiap semester rencana.
    """
    skala = skala or SKALA_DEFAULT
    cum = ipk_kumulatif(daftar_semester, skala)
    sks = cum["total_sks"]
    mutu = cum["total_mutu"]

    hasil = [{
        "label": "Sekarang",
        "sks": sks,
        "ip": cum["ipk"],
        "ipk": cum["ipk"],
    }]
    for i, r in enumerate(rencana_semester or [], start=1):
        if not isinstance(r, dict):
            continue
        label = str(r.get("label", "") or "").strip() or f"Semester {i}"
        sks_baru = sks_valid(r.get("sks", r.get("SKS", 0)))
        try:
            ip = float(r.get("ip", r.get("target_ip", 0)) or 0)
        except (TypeError, ValueError):
            ip = 0.0
        ip = max(0.0, min(4.0, ip))
        sks += sks_baru
        mutu += sks_baru * ip
        ipk = (mutu / sks) if sks > 0 else None
        hasil.append({"label": label, "sks": sks_baru, "ip": ip, "ipk": ipk})
    return hasil


def tabel_proyeksi_ipk(daftar_semester: list[dict],
                       rencana_semester: list[dict],
                       skala: dict | None = None) -> list[dict]:
    """Tabel proyeksi siap tampil: Label, SKS, Target IP (2 desimal), IPK."""
    proyeksi = proyeksi_ipk(daftar_semester, rencana_semester, skala)
    baris = []
    for i, p in enumerate(proyeksi):
        baris.append({
            "Semester": p["label"] if i > 0 else "Sekarang (data tersimpan)",
            "SKS semester": "-" if i == 0 else f"{p['sks']:g}",
            "Target IP": "-" if i == 0 or p["ip"] is None else f"{p['ip']:.2f}",
            "IPK kumulatif": format_angka(p["ipk"], 2),
        })
    return baris


# ---------------------------------------------------------------------------
# 12) TARGET SAYA: TARGET IP, TARGET IPK, PREDIKAT, PERKIRAAN SEMESTER
# ---------------------------------------------------------------------------
# Default syarat predikat (dapat diubah di Pengaturan). Angka default ini
# adalah contoh awal — pengguna harus memastikan sesuai peraturan UMS.
PREDIKAT_KELULUSAN_DEFAULT = [
    {"predikat": "Summa Cum Laude", "ipk_min": 3.85, "semester_maks": 9,
     "tanpa_mengulang": True},
    {"predikat": "Magna Cum Laude", "ipk_min": 3.75, "semester_maks": 9,
     "tanpa_mengulang": False},
    {"predikat": "Cum Laude", "ipk_min": 3.50, "semester_maks": 9,
     "tanpa_mengulang": False},
    {"predikat": "Sangat Memuaskan", "ipk_min": 2.75, "semester_maks": 11,
     "tanpa_mengulang": False},
]

BATAS_ITERASI_SEMESTER = 60


def ip_dibutuhkan_sisa(daftar_mk: list[dict], skala: dict | None = None,
                       target_ip: float = 3.5) -> dict:
    """IP rata-rata yang dibutuhkan dari mata kuliah yang belum dinilai ("-").

    Rumus: (target × total SKS termasuk yang belum dinilai − total mutu yang
    sudah ada) ÷ SKS mata kuliah belum dinilai.
    Mengembalikan dict: dibutuhkan (None bila tidak ada MK kosong), sks_belum,
    huruf_setara, pesan.
    """
    skala = skala or SKALA_DEFAULT
    hasil = ip_semester(daftar_mk, skala)
    sks_belum = 0.0
    for mk in daftar_mk or []:
        nama = str(mk.get("nama", "") or "").strip()
        sks = sks_valid(mk.get("sks"))
        if not nama or sks <= 0:
            continue
        if bobot_dari(mk.get("nilai"), skala) is None:
            sks_belum += sks
    if sks_belum <= 0:
        return {"dibutuhkan": None, "sks_belum": 0.0, "huruf_setara": NILAI_KOSONG,
                "pesan": "Tidak ada mata kuliah yang belum dinilai di semester aktif"}
    try:
        target = float(target_ip)
    except (TypeError, ValueError):
        target = 0.0
    total_sks = hasil["sks_bernilai"] + sks_belum
    butuh = (target * total_sks - hasil["total_mutu"]) / sks_belum
    maks = max(float(v) for v in skala.values()) if skala else 4.0
    if butuh > maks + 1e-9:
        return {"dibutuhkan": butuh, "sks_belum": sks_belum,
                "huruf_setara": NILAI_KOSONG,
                "pesan": (f"Target tidak mungkin dicapai: butuh rata-rata "
                          f"{butuh:.2f} (di atas {maks:.2f}).")}
    if butuh <= 0:
        return {"dibutuhkan": 0.0, "sks_belum": sks_belum,
                "huruf_setara": NILAI_KOSONG,
                "pesan": "Target sudah tercapai dengan nilai yang ada."}
    # Saran huruf setara dari skala: bobot terdekat di atas/di bawah butuh.
    kandidat = sorted(skala.items(), key=lambda kv: float(kv[1]))
    huruf = min(kandidat, key=lambda kv: abs(float(kv[1]) - butuh))[0]
    return {"dibutuhkan": butuh, "sks_belum": sks_belum, "huruf_setara": huruf,
            "pesan": (f"Butuh rata-rata {butuh:.2f} pada {sks_belum:g} SKS "
                      "yang belum dinilai.")}


def hitung_ip_dan_maks(total_sks: float, total_mutu: float,
                       target_ipk: float, sks_depan: float,
                       bobot_maks: float | None = None) -> dict:
    """IP dibutuhkan semester depan & IPK maksimum (pembungkus ip_dibutuhkan_target).

    Bila total SKS = 0 → pesan "Isi data nilai dulu" dan angka None.
    Bila IP dibutuhkan > bobot_maks → pesan "Target tidak mungkin dicapai semester depan".
    """
    sks = sks_valid(total_sks)
    if sks <= 0 and sks_valid(sks_depan) <= 0:
        return {"total_sks": 0.0, "ip_dibutuhkan": None, "ipk_maksimum": None,
                "bisa": False, "mungkin": False,
                "pesan": "Isi data nilai dulu"}
    if sks <= 0:
        return {"total_sks": 0.0, "ip_dibutuhkan": None, "ipk_maksimum": None,
                "bisa": False, "mungkin": False,
                "pesan": "Isi data nilai dulu"}
    hasil = ip_dibutuhkan_target(sks, total_mutu, target_ipk, sks_depan,
                                 bobot_maks)
    maks_bobot = (float(bobot_maks) if bobot_maks is not None
                  else max(float(v) for v in SKALA_DEFAULT.values()))
    if not hasil["bisa"]:
        return {"total_sks": sks, "ip_dibutuhkan": None,
                "ipk_maksimum": hasil["ipk_maksimum"], "bisa": False,
                "mungkin": False,
                "pesan": "Target tidak mungkin dicapai semester depan"}
    return {"total_sks": sks, "ip_dibutuhkan": hasil["ip_dibutuhkan"],
            "ipk_maksimum": hasil["ipk_maksimum"], "bisa": True,
            "mungkin": True, "pesan": hasil["pesan"]}


def jumlah_mata_kuliah_diulang(daftar_semester: list[dict]) -> int:
    """Jumlah nama mata kuliah yang muncul lebih dari sekali di data."""
    hitungan: dict[str, int] = {}
    for sem in daftar_semester or []:
        for mk in sem.get("mk", []) or []:
            kunci = normalisasi_nama(mk.get("nama"))
            if not kunci:
                continue
            hitungan[kunci] = hitungan.get(kunci, 0) + 1
    return sum(1 for v in hitungan.values() if v > 1)


def jumlah_semester_ditempuh(daftar_semester: list[dict]) -> int:
    """Banyaknya semester yang memiliki minimal satu mata kuliah bernilai."""
    n = 0
    for sem in daftar_semester or []:
        for mk in sem.get("mk", []) or []:
            if bobot_dari(mk.get("nilai"), SKALA_DEFAULT) is not None:
                n += 1
                break
    return n


def cek_predikat(daftar_semester: list[dict], skala: dict | None = None,
                 aturan_predikat: list[dict] | None = None,
                 ipk: float | None = None,
                 semester_ditempuh: int | None = None) -> list[dict]:
    """Tabel syarat predikat dan status pemenuhannya.

    Status: "Terpenuhi", "Belum", atau "Tidak memenuhi syarat semester".
    Syarat tanpa mengulang (mis. Summa Cum Laude) diperiksa dari data mata
    kuliah yang diulang (nama sama muncul >1 kali).
    """
    skala = skala or SKALA_DEFAULT
    aturan = aturan_predikat or PREDIKAT_KELULUSAN_DEFAULT
    if ipk is None:
        ipk = ipk_kumulatif(daftar_semester, skala)["ipk"]
    if semester_ditempuh is None:
        semester_ditempuh = jumlah_semester_ditempuh(daftar_semester)
    mengulang = jumlah_mata_kuliah_diulang(daftar_semester)

    rows = []
    for r in aturan or []:
        nama = str(r.get("predikat", r.get("nama", "")) or "")
        try:
            ipk_min = float(r.get("ipk_min", r.get("ipk minimal", 0)) or 0)
        except (TypeError, ValueError):
            ipk_min = 0.0
        try:
            sem_maks = int(r.get("semester_maks", r.get("semester maksimal", 0)) or 0)
        except (TypeError, ValueError):
            sem_maks = 0
        tanpa_mengulang = bool(r.get("tanpa_mengulang", False))

        if ipk is None or float(ipk) < ipk_min - 1e-9:
            status = "Belum"
            ket = "IPK belum mencapai syarat."
        elif sem_maks > 0 and semester_ditempuh > sem_maks:
            status = "Tidak memenuhi syarat semester"
            ket = (f"Semester ditempuh {semester_ditempuh} > maksimal "
                   f"{sem_maks}.")
        elif tanpa_mengulang and mengulang > 0:
            status = "Belum"
            ket = "Pernah mengulang mata kuliah, syarat tanpa mengulang belum terpenuhi."
        else:
            status = "Terpenuhi"
            ket = "Semua syarat terpenuhi."
        rows.append({
            "predikat": nama,
            "ipk_min": ipk_min,
            "semester_maks": sem_maks,
            "tanpa_mengulang": tanpa_mengulang,
            "status": status,
            "keterangan": ket,
            "mengulang": mengulang,
        })
    return rows


def semester_untuk_target(total_sks: float, total_mutu: float,
                          target_ipk: float, asumsi_ip: float,
                          sks_per_semester: float,
                          maks_semester: int = BATAS_ITERASI_SEMESTER) -> dict:
    """Perkiraan semester agar IPK kumulatif mencapai target_ipk.

    Iterasi per semester (maksimal ``maks_semester``, default 60).
    Mengembalikan dict:
      semester : 0 jika sudah tercapai, int > 0 bila tercapai, None bila tidak
      pesan    : "Target sudah tercapai" / "Target tidak tercapai dengan asumsi ini"
    """
    sks = sks_valid(total_sks)
    mutu = float(total_mutu or 0)
    target = float(target_ipk or 0)
    asumsi = float(asumsi_ip or 0)
    per_semester = sks_valid(sks_per_semester)

    ipk_kini = (mutu / sks) if sks > 0 else None
    if ipk_kini is not None and ipk_kini >= target - 1e-9:
        return {"semester": 0, "ipk_kini": ipk_kini,
                "pesan": "Target sudah tercapai"}
    if per_semester <= 0 or asumsi <= target + 1e-9:
        return {"semester": None, "ipk_kini": ipk_kini,
                "pesan": "Target tidak tercapai dengan asumsi ini"}

    for n in range(1, int(maks_semester) + 1):
        sks += per_semester
        mutu += per_semester * asumsi
        if sks > 0 and (mutu / sks) >= target - 1e-9:
            return {"semester": n, "ipk_kini": ipk_kini,
                    "pesan": (f"Perkiraan {n} semester lagi dengan asumsi IP "
                              f"{asumsi:.2f} dan {per_semester:g} SKS per semester.")}
    return {"semester": None, "ipk_kini": ipk_kini,
            "pesan": "Target tidak tercapai dengan asumsi ini"}


def persen_progres(sekarang: float | None, target: float | None) -> float | None:
    """Persentase progres (0–100) = sekarang ÷ target × 100, dibatasi 0..100.

    Mengembalikan None bila target belum diisi/tidak valid (<= 0).
    """
    if target is None:
        return None
    try:
        t = float(target)
    except (TypeError, ValueError):
        return None
    if t <= 0:
        return None
    if sekarang is None:
        return 0.0
    try:
        s = float(sekarang)
    except (TypeError, ValueError):
        return 0.0
    return min(100.0, max(0.0, s / t * 100.0))


# ---------------------------------------------------------------------------
# 13) STATISTIK NILAI: SEBARAN, KONTRIBUSI, DAMPAK PERBAIKAN NILAI
# ---------------------------------------------------------------------------
def sebaran_sks_per_huruf(daftar_mk: list[dict],
                          skala: dict | None = None) -> dict:
    """Jumlah SKS per huruf nilai untuk daftar mata kuliah.

    Mengembalikan dict:
      - sks_per_huruf : {huruf: total SKS} (semua huruf pada skala, 0 bila kosong)
      - total_sks     : total SKS mata kuliah bernilai
      - jumlah_mk     : banyaknya mata kuliah bernilai (abaikan nilai "-")
      - ada_data      : True bila minimal satu mata kuliah bernilai
    """
    skala = skala or SKALA_DEFAULT
    urut = huruf_terurut(skala)[::-1]  # A, AB, B, BC, C, D, E
    sks_per_huruf = {h: 0.0 for h in urut}
    total_sks = 0.0
    jumlah_mk = 0
    for mk in daftar_mk or []:
        bobot = bobot_dari(mk.get("nilai"), skala)
        sks = sks_valid(mk.get("sks"))
        if bobot is None or sks <= 0:
            continue  # nilai "-" atau SKS tidak valid diabaikan
        huruf = str(mk.get("nilai")).strip().upper()
        if huruf not in sks_per_huruf:
            continue
        sks_per_huruf[huruf] += sks
        total_sks += sks
        jumlah_mk += 1
    return {"sks_per_huruf": sks_per_huruf, "total_sks": total_sks,
            "jumlah_mk": jumlah_mk, "ada_data": jumlah_mk > 0,
            "urutan_huruf": urut}


def kontribusi_mata_kuliah(daftar_mk: list[dict],
                           skala: dict | None = None) -> list[dict]:
    """Kontribusi tiap mata kuliah bernilai terhadap total mutu semester.

    Kolom hasil: nama, sks, huruf, mutu (SKS × bobot), kontribusi (%).
    Mata kuliah bernilai "-" diabaikan. Jumlah seluruh kontribusi = 100%.
    Diurutkan dari kontribusi terbesar ke terkecil.
    Jika tidak ada data bernilai → daftar kosong (tanpa pembagian nol).
    """
    skala = skala or SKALA_DEFAULT
    hasil = ip_semester(daftar_mk, skala)
    total_mutu = hasil["total_mutu"]
    if total_mutu <= 0:
        return []
    rows = []
    for mk in daftar_mk or []:
        bobot = bobot_dari(mk.get("nilai"), skala)
        sks = sks_valid(mk.get("sks"))
        if bobot is None or sks <= 0:
            continue  # "-" diabaikan
        mutu = sks * bobot
        rows.append({
            "mata_kuliah": str(mk.get("nama", "") or "").strip() or "(tanpa nama)",
            "sks": sks,
            "huruf": str(mk.get("nilai")).strip().upper(),
            "mutu": mutu,
            "kontribusi": mutu / total_mutu * 100.0,
        })
    rows.sort(key=lambda r: r["kontribusi"], reverse=True)
    # Normalisasi kecil agar jumlah persis 100% setelah pembulatan tampilan.
    return rows


def dampak_naik_satu_tingkat(daftar_mk: list[dict],
                             skala: dict | None = None) -> list[dict]:
    """Dampak kenaikan satu tingkat nilai terhadap IP semester.

    Untuk setiap mata kuliah bernilai yang belum A (bukan huruf tertinggi),
    hitung kenaikan IP = SKS × (bobot berikutnya − bobot sekarang) ÷ total SKS
    bernilai. Kolom: mata_kuliah, huruf_sekarang, huruf_berikutnya, kenaikan_ip.
    Diurutkan dari kenaikan terbesar. Mata kuliah bernilai A tidak disertakan.
    """
    skala = skala or SKALA_DEFAULT
    hasil_ip = ip_semester(daftar_mk, skala)
    total_sks = hasil_ip["sks_bernilai"]
    if total_sks <= 0:
        return []
    urut = huruf_terurut(skala)  # E, D, C, BC, B, AB, A
    rows = []
    for mk in daftar_mk or []:
        bobot = bobot_dari(mk.get("nilai"), skala)
        sks = sks_valid(mk.get("sks"))
        if bobot is None or sks <= 0:
            continue
        huruf = str(mk.get("nilai")).strip().upper()
        if huruf not in urut:
            continue
        pos = urut.index(huruf)
        if pos + 1 >= len(urut):
            continue  # sudah huruf tertinggi (A) → tidak masuk tabel
        berikutnya = urut[pos + 1]
        delta = sks * (float(skala[berikutnya]) - bobot) / total_sks
        if delta <= 0:
            continue
        rows.append({
            "mata_kuliah": str(mk.get("nama", "") or "").strip() or "(tanpa nama)",
            "huruf_sekarang": huruf,
            "huruf_berikutnya": berikutnya,
            "kenaikan_ip": delta,
            "sks": sks,
        })
    rows.sort(key=lambda r: r["kenaikan_ip"], reverse=True)
    return rows


def semester_aktif_dari(daftar_semester: list[dict]) -> dict:
    """Semester aktif = semester terakhir yang ada di data (atau dummy kosong)."""
    daftar = list(daftar_semester or [])
    if not daftar:
        return {"nama": "", "mk": []}
    return daftar[-1]


def semua_mk_semua_semester(daftar_semester: list[dict]) -> list[dict]:
    """Daftar datar semua mata kuliah dari seluruh semester."""
    hasil = []
    for sem in daftar_semester or []:
        for mk in sem.get("mk", []) or []:
            hasil.append(mk)
    return hasil


# ---------------------------------------------------------------------------
# 14) SYARAT LULUS UMS: CEK AKADEMIK, BATAS D, SIMILARITY, CUM LAUDE
# ---------------------------------------------------------------------------
# Default aturan (dapat diubah lewat Pengaturan). Angka ini hanya default —
# pengguna harus memastikan sesuai ketentuan UMS.
SYARAT_LULUS_DEFAULT = {
    "sks_lulus_target": 144.0,
    "ipk_lulus_min": 2.00,
    "batas_sks_d": 14.0,
    "similarity_maks": 25.0,
    "cumlaude_ipk_min": 3.51,
    "cumlaude_semester_maks": 8,
    "skor_bahasa_min": 500.0,
    "skpi_poin_min": 100.0,
}

# Daftar jenis luaran pengganti tugas akhir (teks ditulis sendiri).
JENIS_LUARAN_DEFAULT = [
    "Publikasi jurnal",
    "Prosiding seminar",
    "HAKI atau paten",
    "Produk teknologi tepat guna",
    "PKM tingkat nasional",
]

# Daftar dasar aturan (nomor & nama peraturan saja, tanpa menyalin pasal).
DASAR_ATURAN_DEFAULT = [
    "Peraturan Rektor UMS tentang pembimbingan dan penilaian tugas akhir berbasis keluaran",
    "Keputusan Rektor UMS tentang tata tertib mahasiswa",
    "SK Rektor UMS tentang pedoman kegiatan kemahasiswaan",
    "Peraturan Rektor UMS tentang pola hidup Islami",
]


def cek_batas_d(daftar_semester: list[dict], skala: dict | None = None,
                batas: float | None = None) -> dict:
    """Menghitung total SKS bernilai D (percobaan terakhir) dan status batas.

    Status "Terpenuhi" bila total SKS D <= batas.
    """
    skala = skala or SKALA_DEFAULT
    try:
        batas = float(batas) if batas is not None else SYARAT_LULUS_DEFAULT["batas_sks_d"]
    except (TypeError, ValueError):
        batas = SYARAT_LULUS_DEFAULT["batas_sks_d"]
    # Percobaan terakhir per nama mata kuliah (sama seperti hitung IPK).
    terakhir: dict[str, dict] = {}
    for sem in daftar_semester or []:
        for mk in sem.get("mk", []) or []:
            kunci = normalisasi_nama(mk.get("nama"))
            sks = sks_valid(mk.get("sks"))
            nilai = str(mk.get("nilai", "") or "").strip().upper()
            if not kunci or sks <= 0 or not nilai or nilai == NILAI_KOSONG:
                continue
            terakhir[kunci] = {"sks": sks, "nilai": nilai}
    total_d = sum(v["sks"] for v in terakhir.values() if v["nilai"] == "D")
    status = "Terpenuhi" if total_d <= batas + 1e-9 else "Belum terpenuhi"
    return {"total_sks_d": total_d, "batas": batas, "status": status}


def cek_ada_nilai_e(daftar_semester: list[dict],
                    skala: dict | None = None) -> dict:
    """Cek apakah ada nilai E (pada percobaan terakhir). Harus 0."""
    terakhir: dict[str, dict] = {}
    for sem in daftar_semester or []:
        for mk in sem.get("mk", []) or []:
            kunci = normalisasi_nama(mk.get("nama"))
            sks = sks_valid(mk.get("sks"))
            nilai = str(mk.get("nilai", "") or "").strip().upper()
            if not kunci or sks <= 0 or not nilai or nilai == NILAI_KOSONG:
                continue
            terakhir[kunci] = {"sks": sks, "nilai": nilai}
    jumlah_e = sum(1 for v in terakhir.values() if v["nilai"] == "E")
    return {
        "ada_e": jumlah_e > 0,
        "jumlah_e": jumlah_e,
        "status": "Terpenuhi" if jumlah_e == 0 else "Belum terpenuhi",
    }


def cek_syarat_akademik(daftar_semester: list[dict],
                        skala: dict | None = None,
                        aturan: dict | None = None) -> dict:
    """Ringkasan akademik kelulusan: SKS lulus, IPK minimum, nilai E, SKS D.

    Mengembalikan dict dengan:
      ada_data, sks_lulus, target_sks, persen_sks (None bila belum ada data),
      ipk, ipk_min, status_ipk, status_e, status_d, total_sks_d, batas_d,
      semua_terpenuhi.
    """
    skala = skala or SKALA_DEFAULT
    a = dict(SYARAT_LULUS_DEFAULT)
    if aturan:
        a.update({k: v for k, v in aturan.items() if v is not None})
    cum = ipk_kumulatif(daftar_semester, skala)
    ipk = cum["ipk"]
    ada_data = ipk is not None and cum["total_sks"] > 0
    sks_lulus = total_sks_lulus(daftar_semester, skala)
    target_sks = float(a["sks_lulus_target"] or 0)
    if not ada_data:
        return {
            "ada_data": False, "sks_lulus": 0.0, "target_sks": target_sks,
            "persen_sks": None, "ipk": None,
            "ipk_min": float(a["ipk_lulus_min"] or 0),
            "status_ipk": "Belum terpenuhi",
            "status_sks": "Belum terpenuhi",
            "status_e": "Belum terpenuhi",
            "status_d": "Belum terpenuhi",
            "total_sks_d": 0.0, "batas_d": float(a["batas_sks_d"] or 0),
            "jumlah_e": 0,
            "semua_terpenuhi": False,
        }
    persen = None
    if target_sks > 0:
        persen = min(100.0, max(0.0, sks_lulus / target_sks * 100.0))
    ipk_min = float(a["ipk_lulus_min"] or 0)
    status_ipk = "Terpenuhi" if ipk >= ipk_min - 1e-9 else "Belum terpenuhi"
    status_sks = ("Terpenuhi" if sks_lulus >= target_sks - 1e-9
                  else "Belum terpenuhi")
    e = cek_ada_nilai_e(daftar_semester, skala)
    d = cek_batas_d(daftar_semester, skala, a["batas_sks_d"])
    semua = (status_ipk == "Terpenuhi" and status_sks == "Terpenuhi"
             and e["status"] == "Terpenuhi" and d["status"] == "Terpenuhi")
    return {
        "ada_data": True, "sks_lulus": sks_lulus, "target_sks": target_sks,
        "persen_sks": persen, "ipk": ipk, "ipk_min": ipk_min,
        "status_ipk": status_ipk, "status_sks": status_sks,
        "status_e": e["status"], "status_d": d["status"],
        "total_sks_d": d["total_sks_d"], "batas_d": d["batas"],
        "jumlah_e": e["jumlah_e"],
        "semua_terpenuhi": semua,
    }


def cek_similarity(similarity: float | None,
                   batas: float | None = None) -> dict:
    """Cek indeks kesamaan tugas akhir (%). Memenuhi bila <= batas (default 25)."""
    try:
        batas = float(batas) if batas is not None else SYARAT_LULUS_DEFAULT["similarity_maks"]
    except (TypeError, ValueError):
        batas = SYARAT_LULUS_DEFAULT["similarity_maks"]
    if similarity is None:
        return {"similarity": None, "batas": batas, "status": "Belum terpenuhi"}
    try:
        s = float(similarity)
    except (TypeError, ValueError):
        return {"similarity": None, "batas": batas, "status": "Belum terpenuhi"}
    return {"similarity": s, "batas": batas,
            "status": "Memenuhi" if s <= batas + 1e-9 else "Tidak memenuhi"}


def cek_aik(daftar_semester: list[dict], skala: dict | None = None,
            minimal: str = "C") -> dict:
    """Cek mata kuliah AIK (nama mengandung 'AIK' atau 'Agama Islam').

    Semua mata kuliah bertanda AIK harus bernilai minimal C (bobot >= C).
    Mengembalikan: daftar_mk_aik, ada_aik, semua_minimal_c, status.
    """
    skala = skala or SKALA_DEFAULT
    batas_bobot = float(skala.get(str(minimal).upper(), 2.0))
    terakhir: dict[str, dict] = {}
    for sem in daftar_semester or []:
        for mk in sem.get("mk", []) or []:
            nama = str(mk.get("nama", "") or "").strip()
            kunci = normalisasi_nama(nama)
            nilai = str(mk.get("nilai", "") or "").strip().upper()
            sks = sks_valid(mk.get("sks"))
            if not kunci or sks <= 0:
                continue
            is_aik = ("aik" in kunci or "agama islam" in kunci
                      or "al-islam" in kunci)
            if is_aik:
                terakhir[kunci] = {"nama": nama, "nilai": nilai, "sks": sks}
    daftar = list(terakhir.values())
    if not daftar:
        return {"daftar_mk_aik": [], "ada_aik": False,
                "semua_minimal_c": None, "status": "Tidak bisa dicek otomatis"}
    semua = True
    for mk in daftar:
        bobot = bobot_dari(mk["nilai"], skala)
        if bobot is None or bobot < batas_bobot - 1e-9:
            semua = False
            mk["memenuhi"] = False
        else:
            mk["memenuhi"] = True
    return {"daftar_mk_aik": daftar, "ada_aik": True,
            "semua_minimal_c": semua,
            "status": "Terpenuhi" if semua else "Belum terpenuhi"}


def cek_predikat_cumlaude(daftar_semester: list[dict],
                          skala: dict | None = None,
                          aturan: dict | None = None,
                          cek_manual: dict | None = None) -> dict:
    """Cek syarat Cumlaude saja (tingkat predikat lain tidak ditambahkan).

    Syarat (dari Pengaturan):
      - IPK >= cumlaude_ipk_min (default 3.51, maksimal 4.00)
      - semester ditempuh <= cumlaude_semester_maks (default 8, bisa diubah ke 10)
      - tidak ada mata kuliah yang diulang
      - nilai tugas akhir A
    Status tiap syarat: "Terpenuhi", "Belum", atau "Tidak bisa dicek otomatis".
    """
    skala = skala or SKALA_DEFAULT
    a = dict(SYARAT_LULUS_DEFAULT)
    if aturan:
        a.update({k: v for k, v in aturan.items() if v is not None})
    cek_manual = cek_manual or {}
    cum = ipk_kumulatif(daftar_semester, skala)
    ipk = cum["ipk"]
    semester = jumlah_semester_ditempuh(daftar_semester)
    mengulang = jumlah_mata_kuliah_diulang(daftar_semester)

    ipk_min = float(a["cumlaude_ipk_min"] or 0)
    sem_maks = int(a["cumlaude_semester_maks"] or 0)
    status_ipk = ("Terpenuhi" if ipk is not None and ipk >= ipk_min - 1e-9
                  else "Belum")
    status_sem = ("Terpenuhi" if semester <= sem_maks else "Belum")
    status_ulang = "Terpenuhi" if mengulang == 0 else "Belum"
    nilai_ta = str(cek_manual.get("nilai_ta", "") or "").strip().upper()
    if not nilai_ta or nilai_ta == NILAI_KOSONG:
        status_ta = "Tidak bisa dicek otomatis"
    else:
        status_ta = "Terpenuhi" if nilai_ta == "A" else "Belum"

    syarat = [
        {"syarat": "IPK minimum", "nilai": ipk, "syarat_nilai": ipk_min,
         "status": status_ipk},
        {"syarat": "Maksimal semester", "nilai": semester,
         "syarat_nilai": sem_maks, "status": status_sem},
        {"syarat": "Tidak ada mata kuliah diulang", "nilai": mengulang,
         "syarat_nilai": 0, "status": status_ulang},
        {"syarat": "Nilai tugas akhir A", "nilai": nilai_ta or "-",
         "syarat_nilai": "A", "status": status_ta},
    ]
    semua_terpenuhi = all(s["status"] == "Terpenuhi" for s in syarat)
    return {"ipk": ipk, "ipk_min": ipk_min, "semester": semester,
            "semester_maks": sem_maks, "mengulang": mengulang,
            "nilai_ta": nilai_ta, "syarat": syarat,
            "semua_terpenuhi": semua_terpenuhi}


def cek_skpi_kualitatif(poin: float | None, ambang: float | None,
                        divalidasi: bool) -> dict:
    """Status checklist SKPI: poin >= ambang dan sudah divalidasi Kaprodi."""
    if poin is None or ambang is None:
        return {"status": "Belum", "poin": poin, "ambang": ambang}
    try:
        ok_poin = float(poin) >= float(ambang) - 1e-9
    except (TypeError, ValueError):
        ok_poin = False
    return {"status": "Sudah" if (ok_poin and bool(divalidasi)) else "Belum",
            "poin": poin, "ambang": ambang, "poin_cukup": ok_poin}


def cek_bahasa_skor(skor: float | None, minimum: float | None,
                    sertifikat_ada: bool) -> dict:
    """Status checklist sertifikat bahasa Inggris."""
    if skor is None or minimum is None:
        return {"status": "Belum", "skor": skor, "minimum": minimum}
    try:
        cukup = float(skor) >= float(minimum) - 1e-9
    except (TypeError, ValueError):
        cukup = False
    return {"status": "Sudah" if (cukup and bool(sertifikat_ada)) else "Belum",
            "skor": skor, "minimum": minimum, "skor_cukup": cukup}


# ---------------------------------------------------------------------------
# 15) SARAN SINGKAT UNTUK HALAMAN BERANDA
# ---------------------------------------------------------------------------
def saran_beranda(daftar_semester: list[dict], skala: dict | None = None,
                  target_ipk: float | None = None,
                  batas_sks: float | None = None) -> dict:
    """Membuat satu saran otomatis untuk halaman Beranda.

    Aturan:
    - Bila beban SKS semester aktif melebihi ``batas_sks`` -> peringatan.
    - Bila IPK di bawah ``target_ipk`` -> sarankan Skenario Semester Depan.
    - Bila keduanya terjadi -> pesan memuat keduanya.
    """
    skala = skala or SKALA_DEFAULT
    daftar = list(daftar_semester or [])
    cum = ipk_kumulatif(daftar, skala)
    ipk = cum["ipk"]

    aktif = semester_aktif_dari(daftar)
    mk_aktif = aktif.get("mk", []) or []
    beban = sum(sks_valid(mk.get("sks")) for mk in mk_aktif)

    try:
        batas = (float(batas_sks) if batas_sks is not None
                 else float(BATAS_SKS_SEMESTER_DEFAULT))
    except (TypeError, ValueError):
        batas = float(BATAS_SKS_SEMESTER_DEFAULT)
    if batas <= 0:
        batas = float(BATAS_SKS_SEMESTER_DEFAULT)

    try:
        target = float(target_ipk) if target_ipk is not None else None
    except (TypeError, ValueError):
        target = None
    if target is not None and target <= 0:
        target = None

    beban_lebih = beban > batas
    kurang_target = (ipk is not None and target is not None
                     and ipk < target - 0.005)
    kurang_poin = (target - ipk) if kurang_target else None

    if ipk is None:
        if beban_lebih:
            pesan = (f"Beban {beban:g} SKS semester aktif melebihi batas "
                     f"{batas:g} SKS di Pengaturan. Pertimbangkan mengurangi "
                     "SKS atau sesuaikan batas di Pengaturan.")
            return {
                "jenis": "peringatan", "judul": "Peringatan beban SKS",
                "pesan": pesan, "halaman": "pengaturan",
                "beban_lebih": True, "ipk_di_bawah_target": False,
                "beban_sks": beban, "batas_sks": batas,
                "ipk": None, "target_ipk": target,
            }
        return {
            "jenis": "info", "judul": "Belum ada nilai",
            "pesan": ("Belum ada nilai yang bisa disarankan. Isi nilai mata "
                      "kuliah di menu IP Semester agar saran muncul."),
            "halaman": None, "beban_lebih": False,
            "ipk_di_bawah_target": False, "beban_sks": beban,
            "batas_sks": batas, "ipk": None, "target_ipk": target,
        }

    if beban_lebih and kurang_target:
        pesan = (
            f"Beban {beban:g} SKS semester aktif melebihi batas {batas:g} SKS "
            f"di Pengaturan. IPK {ipk:.2f} juga masih {kurang_poin:.2f} di "
            f"bawah target {target:.2f}; buka Skenario Semester Depan untuk "
            "melihat cara mencapainya."
        )
        return {
            "jenis": "peringatan", "judul": "Peringatan beban SKS",
            "pesan": pesan, "halaman": "skenario",
            "beban_lebih": True, "ipk_di_bawah_target": True,
            "beban_sks": beban, "batas_sks": batas,
            "ipk": ipk, "target_ipk": target,
        }
    if beban_lebih:
        pesan = (
            f"Beban {beban:g} SKS semester aktif melebihi batas {batas:g} SKS "
            "di Pengaturan. Pertimbangkan mengurangi SKS atau sesuaikan batas "
            "di Pengaturan."
        )
        return {
            "jenis": "peringatan", "judul": "Peringatan beban SKS",
            "pesan": pesan, "halaman": "pengaturan",
            "beban_lebih": True, "ipk_di_bawah_target": False,
            "beban_sks": beban, "batas_sks": batas,
            "ipk": ipk, "target_ipk": target,
        }
    if kurang_target:
        pesan = (
            f"IPK {ipk:.2f} masih {kurang_poin:.2f} di bawah target "
            f"{target:.2f} dari Profil. Buka Skenario Semester Depan untuk "
            "melihat target IP semester depan."
        )
        return {
            "jenis": "saran", "judul": "Saran untuk target IPK",
            "pesan": pesan, "halaman": "skenario",
            "beban_lebih": False, "ipk_di_bawah_target": True,
            "beban_sks": beban, "batas_sks": batas,
            "ipk": ipk, "target_ipk": target,
        }

    if target is not None:
        pesan = (f"IPK {ipk:.2f} sudah memenuhi target {target:.2f} dari "
                 f"Profil. Beban {beban:g} SKS semester aktif masih dalam "
                 f"batas {batas:g} SKS.")
    else:
        pesan = (f"Beban {beban:g} SKS semester aktif masih dalam batas "
                 f"{batas:g} SKS.")
    return {
        "jenis": "info", "judul": "Kondisi aman", "pesan": pesan,
        "halaman": None, "beban_lebih": False,
        "ipk_di_bawah_target": False, "beban_sks": beban,
        "batas_sks": batas, "ipk": ipk, "target_ipk": target,
    }


# ---------------------------------------------------------------------------
# 16) DAFTAR FAKULTAS & PROGRAM STUDI UMS
# ---------------------------------------------------------------------------
FAKULTAS_PRODI = {
    "Fakultas Agama Islam": [
        "S1 - Hukum Ekonomi Syari'ah",
        "S1 - Ilmu Al-Quran dan Tafsir",
        "S1 - Pendidikan Agama Islam",
        "S2 - Hukum Ekonomi Syari'ah",
        "S2 - Pendidikan Agama Islam",
        "S3 - Pendidikan Agama Islam",
    ],
    "Fakultas Ekonomi dan Bisnis": [
        "S1 - Akuntansi",
        "S1 - Bisnis Digital",
        "S1 - Ekonomi Pembangunan",
        "S1 - Manajemen",
        "S2 - Akuntansi",
        "S2 - Manajemen",
        "S3 - Ilmu Manajemen",
    ],
    "Fakultas Farmasi": [
        "S1 - Farmasi",
        "Profesi - Apoteker",
        "S2 - Farmasi",
        "S3 - Farmasi",
    ],
    "Fakultas Geografi": [
        "S1 - Geografi",
        "S1 - Sains Informasi Geografi",
    ],
    "Fakultas Hukum dan Ilmu Politik": [
        "S1 - Administrasi Publik",
        "S1 - Hubungan Internasional",
        "S1 - Ilmu Hukum",
        "S2 - Ilmu Hukum",
        "S3 - Ilmu Hukum",
    ],
    "Fakultas Ilmu Kesehatan": [
        "S1 - Fisioterapi",
        "S1 - Ilmu Gizi",
        "S1 - Keperawatan",
        "S1 - Kesehatan Masyarakat",
        "Profesi - Dietisien",
        "Profesi - Fisioterapi",
        "Profesi - Ners",
        "S2 - Keperawatan",
        "S2 - Fisioterapi",
    ],
    "Fakultas Kedokteran": [
        "S1 - Kedokteran",
        "Profesi - Dokter",
        "S2 - Administrasi Rumah Sakit",
    ],
    "Fakultas Kedokteran Gigi": [
        "S1 - Pendidikan Dokter Gigi",
        "Profesi - Dokter Gigi",
    ],
    "Fakultas Keguruan dan Ilmu Pendidikan": [
        "S1 - Pendidikan Akuntansi",
        "S1 - Pendidikan Bahasa Inggris",
        "S1 - Pendidikan Bahasa dan Sastra Indonesia",
        "S1 - Pendidikan Biologi",
        "S1 - Pendidikan Geografi",
        "S1 - Pendidikan Guru Sekolah Dasar",
        "S1 - Pendidikan Guru Pendidikan Anak Usia Dini",
        "S1 - Pendidikan Matematika",
        "S1 - Pendidikan Teknik Informatika",
        "S1 - Pendidikan Jasmani",
        "S1 - Pendidikan Pancasila dan Kewarganegaraan",
        "Profesi - Pendidikan Profesi Guru",
        "S2 - Administrasi Pendidikan",
        "S2 - Pendidikan Bahasa Indonesia",
        "S2 - Pendidikan Bahasa Inggris",
        "S2 - Pendidikan Dasar",
        "S2 - Pendidikan Matematika",
        "S3 - Ilmu Pendidikan",
    ],
    "Fakultas Komunikasi dan Informatika": [
        "S1 - Ilmu Komunikasi",
        "S1 - Sistem Informasi",
        "S1 - Teknik Informatika",
        "S2 - Informatika",
    ],
    "Fakultas Psikologi": [
        "S1 - Psikologi",
        "Pendidikan Profesi Psikologi",
        "S2 - Psikologi",
        "S3 - Psikologi",
    ],
    "Fakultas Teknik": [
        "S1 - Arsitektur",
        "S1 - Teknik Elektro",
        "S1 - Teknik Industri",
        "S1 - Teknik Kimia",
        "S1 - Teknik Mesin",
        "S1 - Teknik Sipil",
        "Profesi - Profesi Insinyur",
        "S2 - Teknik Kimia",
        "S2 - Teknik Mesin",
        "S2 - Teknik Sipil",
        "S3 - Teknik Mesin",
    ],
}


def daftar_fakultas() -> list[str]:
    """Daftar nama fakultas di UMS (urutan sesuai FAKULTAS_PRODI)."""
    return list(FAKULTAS_PRODI.keys())


def daftar_prodi(fakultas: str) -> list[str]:
    """Daftar program studi milik satu fakultas (kosong bila tidak dikenal)."""
    return list(FAKULTAS_PRODI.get(str(fakultas or "").strip(), []))


def fakultas_dari_prodi(prodi: str) -> str:
    """Mencari nama fakultas dari nama program studi; '' bila tidak ada."""
    target = str(prodi or "").strip()
    if not target:
        return ""
    for fakultas, prodi_list in FAKULTAS_PRODI.items():
        if target in prodi_list:
            return fakultas
    return ""
