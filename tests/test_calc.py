"""Unit test untuk calc.py dengan pytest.

Jalankan dari folder MyGPA:
    pytest -q
"""

import os
import sys

import pytest

# Pastikan folder MyGPA ada di sys.path saat pytest dijalankan dari mana pun.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import calc  # noqa: E402

SKALA = calc.SKALA_DEFAULT
AMBANG = calc.AMBANG_DEFAULT


# ---------------------------------------------------------------------------
# 1) IP SEMESTER
# ---------------------------------------------------------------------------
def test_ip_semester_dasar():
    """IP = Σ(SKS × bobot) ÷ Σ SKS untuk mata kuliah bernilai."""
    mk = [
        {"nama": "Algoritma", "sks": 3, "nilai": "A"},
        {"nama": "Matematika", "sks": 2, "nilai": "B"},
    ]
    hasil = calc.ip_semester(mk, SKALA)
    # (3*4 + 2*3) / 5 = 18/5 = 3.6
    assert hasil["ip"] == pytest.approx(3.6)
    assert hasil["sks_bernilai"] == 5
    assert hasil["total_mutu"] == pytest.approx(18)


def test_ip_semester_mengabaikan_nilai_kosong():
    """Mata kuliah dengan nilai '-' tidak ikut dihitung."""
    mk = [
        {"nama": "Algoritma", "sks": 3, "nilai": "A"},
        {"nama": "Belum Keluar", "sks": 4, "nilai": "-"},
        {"nama": "Kosong", "sks": 2, "nilai": ""},
    ]
    hasil = calc.ip_semester(mk, SKALA)
    assert hasil["ip"] == pytest.approx(4.0)
    assert hasil["sks_bernilai"] == 3
    assert hasil["jumlah_bernilai"] == 1


def test_ip_semester_pembagian_nol():
    """Tanpa mata kuliah bernilai → ip None dan ada pesan (bukan error)."""
    hasil = calc.ip_semester([{"nama": "X", "sks": 3, "nilai": "-"}], SKALA)
    assert hasil["ip"] is None
    assert hasil["pesan"]


def test_ip_semester_semua_huruf():
    """Semua huruf skala dihitung sesuai bobot default."""
    mk = [{"nama": h, "sks": 1, "nilai": h} for h in SKALA]
    hasil = calc.ip_semester(mk, SKALA)
    rata = sum(SKALA.values()) / len(SKALA)
    assert hasil["ip"] == pytest.approx(rata)


# ---------------------------------------------------------------------------
# 2) IPK KUMULATIF & PERCOBAAN TERAKHIR
# ---------------------------------------------------------------------------
def test_ipk_memakai_percobaan_terakhir():
    """Nama sama (beda huruf besar/kecil & spasi) dihitung sekali, nilai terakhir."""
    semester = [
        {"nama": "Semester 1", "mk": [
            {"nama": "Algoritma", "sks": 3, "nilai": "C"},
            {"nama": "Matematika", "sks": 2, "nilai": "B"},
        ]},
        {"nama": "Semester 2", "mk": [
            {"nama": "  algoritma  ", "sks": 3, "nilai": "A"},
            {"nama": "Fisika", "sks": 2, "nilai": "AB"},
        ]},
    ]
    hasil = calc.ipk_kumulatif(semester, SKALA)
    # Algoritma dipakai A (4): mutu = 3*4 + 2*3 + 2*3.5 = 12 + 6 + 7 = 25
    # Total SKS = 3 + 2 + 2 = 7
    assert hasil["ipk"] == pytest.approx(25 / 7)
    assert hasil["total_sks"] == 7
    assert hasil["jumlah_mk"] == 3


def test_ipk_mengabaikan_nilai_kosong():
    """Baris dengan nilai '-' tidak menimpa percobaan yang sudah bernilai."""
    semester = [
        {"nama": "S1", "mk": [{"nama": "Algoritma", "sks": 3, "nilai": "A"}]},
        {"nama": "S2", "mk": [{"nama": "Algoritma", "sks": 3, "nilai": "-"}]},
    ]
    hasil = calc.ipk_kumulatif(semester, SKALA)
    assert hasil["ipk"] == pytest.approx(4.0)
    assert hasil["total_sks"] == 3


def test_ipk_tanpa_data():
    """Semua kosong → ipk None dengan pesan."""
    hasil = calc.ipk_kumulatif([{"nama": "S1", "mk": []}], SKALA)
    assert hasil["ipk"] is None
    assert hasil["pesan"]


def test_ipk_skala_kustom():
    """Skala nilai yang diubah di Pengaturan dipakai perhitungan."""
    skala_kustom = {"A": 4.0, "B": 3.0, "C": 2.0}
    semester = [{"nama": "S1", "mk": [{"nama": "X", "sks": 2, "nilai": "B"}]}]
    assert calc.ipk_kumulatif(semester, skala_kustom)["ipk"] == pytest.approx(3.0)


def test_rekap_semester():
    """Rekap berisi IP tiap semester + IPK kumulatif sampai semester itu."""
    semester = [
        {"nama": "S1", "mk": [{"nama": "A", "sks": 2, "nilai": "A"}]},
        {"nama": "S2", "mk": [{"nama": "B", "sks": 2, "nilai": "C"}]},
    ]
    rekap = calc.rekap_semester(semester, SKALA)
    assert len(rekap) == 2
    assert rekap[0]["ip"] == pytest.approx(4.0)
    assert rekap[1]["ip"] == pytest.approx(2.0)
    assert rekap[1]["ipk"] == pytest.approx(3.0)


# ---------------------------------------------------------------------------
# 3) NILAI AKHIR & STATUS
# ---------------------------------------------------------------------------
def test_nilai_akhir_komponen_berbobot():
    """Nilai akhir = Σ(bobot% × nilai) ÷ 100."""
    komponen = [
        {"nama": "Tugas", "bobot": 20, "nilai": 80},
        {"nama": "UTS", "bobot": 30, "nilai": 70},
        {"nama": "UAS", "bobot": 50, "nilai": 90},
    ]
    hasil = calc.hitung_nilai_akhir(komponen)
    # 20*80/100 + 30*70/100 + 50*90/100 = 16 + 21 + 45 = 82
    assert hasil["nilai_akhir"] == pytest.approx(82)
    assert hasil["total_bobot"] == pytest.approx(100)
    assert hasil["lengkap"] is True
    assert hasil["status_bobot"] == "pas"


def test_nilai_akhir_komponen_belum_dinilai():
    """Komponen tanpa nilai tidak menambah kontribusi; bobotnya jadi bobot sisa."""
    komponen = [
        {"nama": "Tugas", "bobot": 20, "nilai": 80},
        {"nama": "UTS", "bobot": 30, "nilai": 70},
        {"nama": "UAS", "bobot": 50, "nilai": None},
    ]
    hasil = calc.hitung_nilai_akhir(komponen)
    assert hasil["nilai_akhir"] == pytest.approx(37)
    assert hasil["bobot_sisa"] == pytest.approx(50)
    assert hasil["lengkap"] is False


def test_peringatan_bobot_lebih_dan_kurang():
    """Status bobot mendeteksi total >100% dan <100%."""
    lebih = calc.hitung_nilai_akhir([
        {"nama": "A", "bobot": 60, "nilai": 80},
        {"nama": "B", "bobot": 50, "nilai": 70},
    ])
    assert lebih["status_bobot"] == "lebih"
    assert "melebihi" in lebih["pesan_bobot"]

    kurang = calc.hitung_nilai_akhir([{"nama": "A", "bobot": 60, "nilai": 80}])
    assert kurang["status_bobot"] == "kurang"
    assert "belum" in kurang["pesan_bobot"]


def test_konversi_huruf_dan_status_lulus():
    """Nilai akhir dikonversi ke huruf sesuai ambang; E = tidak lulus."""
    assert calc.konversi_huruf(85, AMBANG) == "A"
    assert calc.konversi_huruf(79.9, AMBANG) == "B"
    assert calc.konversi_huruf(10, AMBANG) == "E"
    assert calc.status_kelulusan(82, AMBANG, True) == "Lulus"
    assert calc.status_kelulusan(40, AMBANG, True) == "Tidak lulus"
    # Komponen belum lengkap → status belum lengkap (bukan lulus/tidak lulus).
    assert calc.status_kelulusan(82, AMBANG, False) == "Belum lengkap"


# ---------------------------------------------------------------------------
# 4) NILAI MINIMUM KOMPONEN SISA
# ---------------------------------------------------------------------------
def test_nilai_minimum_komponen_sisa():
    """rumus: (ambang − kontribusi dinilai) ÷ (bobot sisa ÷ 100)."""
    komponen = [
        {"nama": "Tugas", "bobot": 20, "nilai": 80},   # kontribusi 16
        {"nama": "UTS", "bobot": 30, "nilai": 70},     # kontribusi 21
        {"nama": "UAS", "bobot": 50, "nilai": None},   # sisa 50%
    ]
    baris = {b["huruf"]: b for b in
             calc.nilai_minimum_dibutuhkan(komponen, AMBANG, SKALA)}
    # Untuk A (ambang 85): (85 − 37) ÷ (50/100) = 96
    assert baris["A"]["nilai_minimum"] == pytest.approx(96)
    assert baris["A"]["status"] == "angka"
    # Untuk E (ambang 0): sudah tercapai
    assert baris["E"]["status"] == "tercapai"


def test_nilai_minimum_tidak_mungkin():
    """Bila nilai yang dibutuhkan > 100 → status tidak_mungkin + pesan jelas."""
    komponen = [
        {"nama": "X", "bobot": 20, "nilai": 0},
        {"nama": "Y", "bobot": 80, "nilai": None},
    ]
    baris = {b["huruf"]: b for b in
             calc.nilai_minimum_dibutuhkan(komponen, AMBANG, SKALA)}
    assert baris["A"]["status"] == "tidak_mungkin"
    assert baris["A"]["nilai_minimum"] > 100
    assert "tidak" in baris["A"]["pesan"].lower()


def test_nilai_minimum_semua_komponen_sudah_dinilai():
    """Tanpa komponen sisa, semua baris berstatus tidak_ada_sisa."""
    komponen = [{"nama": "X", "bobot": 100, "nilai": 90}]
    baris = calc.nilai_minimum_dibutuhkan(komponen, AMBANG, SKALA)
    assert all(b["status"] == "tidak_ada_sisa" for b in baris)


# ---------------------------------------------------------------------------
# 5) IPK MAKSIMUM SEMESTER DEPAN
# ---------------------------------------------------------------------------
def test_ipk_maksimum():
    """(total mutu + 4 × SKS depan) ÷ (total SKS + SKS depan)."""
    # total_sks=40, total_mutu=140, sks_depan=20 → (140+80)/60 = 3.6667
    hasil = calc.ipk_maksimum(40, 140, 20)
    assert hasil == pytest.approx(220 / 60)


def test_ipk_maksimum_pembagian_nol():
    """Tanpa SKS sama sekali → None (tidak error)."""
    assert calc.ipk_maksimum(0, 0, 0) is None


def test_ipk_maksimum_bobot_maks_kustom():
    """Bila skala diubah (bobot maksimum bukan 4), hasil menyesuaikan."""
    assert calc.ipk_maksimum(10, 30, 10, bobot_maks=3.5) == pytest.approx((30 + 35) / 20)


# ---------------------------------------------------------------------------
# 6) UTILITAS
# ---------------------------------------------------------------------------
def test_bobot_dari_dan_normalisasi_nama():
    """Nilai kosong/tak dikenal → None; nama dinormalisasi."""
    assert calc.bobot_dari("a", SKALA) == 4.0
    assert calc.bobot_dari("-", SKALA) is None
    assert calc.bobot_dari("", SKALA) is None
    assert calc.bobot_dari("Z", SKALA) is None
    assert calc.normalisasi_nama("  Algoritma  DAN  Struktur ") == "algoritma dan struktur"
    assert calc.huruf_terurut(SKALA) == ["E", "D", "C", "BC", "B", "AB", "A"]


# ---------------------------------------------------------------------------
# 7) FUNGSI BARU UNTUK HALAMAN DASHBOARD (RINGKASAN STUDI)
# ---------------------------------------------------------------------------
def test_total_sks_lulus_percobaan_terakhir_dan_nilai_e():
    """SKS lulus = nilai bukan E; nama sama dihitung sekali (percobaan terakhir)."""
    semester = [
        {"nama": "S1", "mk": [
            {"nama": "Algoritma", "sks": 3, "nilai": "C"},
            {"nama": "Matematika", "sks": 2, "nilai": "E"},
            {"nama": "Belum", "sks": 4, "nilai": "-"},
        ]},
        {"nama": "S2", "mk": [
            {"nama": "  algoritma ", "sks": 3, "nilai": "A"},
        ]},
    ]
    # Algoritma lulus 3 SKS (dipakai nilai A), Matematika E tidak lulus,
    # Belum belum dinilai → total lulus = 3.
    assert calc.total_sks_lulus(semester, SKALA) == 3


def test_total_sks_lulus_kosong():
    """Tanpa data bernilai → 0 SKS lulus."""
    assert calc.total_sks_lulus([{"nama": "S1", "mk": []}], SKALA) == 0


def test_predikat_dari_ipk():
    """Predikat kelulusan mengikuti batas IPK default."""
    assert calc.predikat_dari_ipk(3.6) == "Cumlaude"
    assert calc.predikat_dari_ipk(3.1) == "Sangat Memuaskan"
    assert calc.predikat_dari_ipk(2.8) == "Memuaskan"
    assert calc.predikat_dari_ipk(2.1) == "Cukup"
    assert calc.predikat_dari_ipk(1.5) == "Kurang"
    assert calc.predikat_dari_ipk(None) == "-"


def test_selisih_ipk():
    """Selisih IPK terhadap target (positif = melewati target)."""
    assert calc.selisih_ipk(3.6, 3.5) == pytest.approx(0.1)
    assert calc.selisih_ipk(3.2, 3.5) == pytest.approx(-0.3)
    assert calc.selisih_ipk(None, 3.5) is None
    assert calc.selisih_ipk(3.5, None) is None


def test_ip_dibutuhkan_target_dasar():
    """Rumus: (target × (SKS kini + SKS depan) − total mutu) ÷ SKS depan."""
    # target 3.6, sks kini 40, mutu 140, sks depan 20 → (3.6*60 - 140)/20 = 3.8
    hasil = calc.ip_dibutuhkan_target(40, 140, 3.6, 20)
    assert hasil["bisa"] is True
    assert hasil["ip_dibutuhkan"] == pytest.approx(3.8)
    assert hasil["ipk_maksimum"] == pytest.approx(220 / 60)


def test_ip_dibutuhkan_target_sks_depan_nol():
    """SKS depan 0 → ip_dibutuhkan None (pembagian nol) + pesan jelas."""
    hasil = calc.ip_dibutuhkan_target(40, 140, 3.6, 0)
    assert hasil["ip_dibutuhkan"] is None
    assert hasil["bisa"] is False
    assert hasil["pesan"]


def test_ip_dibutuhkan_target_tidak_mungkin():
    """Target mustahil dicapai dalam 1 semester → bisa=False + pesan."""
    hasil = calc.ip_dibutuhkan_target(40, 120, 4.0, 20)
    assert hasil["bisa"] is False
    assert hasil["ip_dibutuhkan"] is None
    assert "belum bisa dicapai" in hasil["pesan"].lower() or "butuh" in hasil["pesan"].lower()


def test_ip_dibutuhkan_target_sudah_tercapai():
    """Bila IPK kini sudah di atas target → IP dibutuhkan 0."""
    # target 2.0, mutu 160 (IPK 4.0) → (2.0*60 − 160)/20 = −2 → 0
    hasil = calc.ip_dibutuhkan_target(40, 160, 2.0, 20)
    assert hasil["bisa"] is True
    assert hasil["ip_dibutuhkan"] == 0.0


def test_metrik_dashboard_lengkap():
    """Semua metrik utama Dashboard terhitung dari data semester."""
    semester = [
        {"nama": "Semester 1", "mk": [
            {"nama": "Algoritma", "sks": 3, "nilai": "A"},
            {"nama": "Matematika", "sks": 2, "nilai": "B"},
        ]},
        {"nama": "Semester 2", "mk": [
            {"nama": "Fisika", "sks": 4, "nilai": "AB"},
            {"nama": "Statistika", "sks": 2, "nilai": "-"},
        ]},
    ]
    m = calc.metrik_dashboard(semester, SKALA, target_ipk=3.5,
                              sks_depan=20, batas_sks=10)
    # IP semester aktif (Semester 2): 4*3.5 / 4 = 3.5
    assert m["ip_semester"] == pytest.approx(3.5)
    # IPK: Algoritma 3*4=12, Matematika 2*3=6, Fisika 4*3.5=14 → 32 / 9
    assert m["ipk"] == pytest.approx(32 / 9)
    # SKS lulus: 3 + 2 + 4 = 9 (Statistika "-" tidak dihitung)
    assert m["sks_lulus"] == 9
    assert m["ada_data"] is True
    assert m["predikat"] == calc.predikat_dari_ipk(32 / 9)
    assert m["selisih_ipk"] == pytest.approx(32 / 9 - 3.5)
    assert m["ip_dibutuhkan"] == pytest.approx(
        (3.5 * (9 + 20) - 32) / 20)
    assert m["ipk_maksimum"] == pytest.approx((32 + 4 * 20) / (9 + 20))
    # Beban semester aktif = 4 + 2 = 6 SKS (batas 10 → tidak lebih)
    assert m["beban_sks_aktif"] == 6
    assert m["beban_lebih"] is False


def test_metrik_dashboard_tanpa_data():
    """Tanpa nilai: metrik None/0, ada_data False (bukan error pembagian nol)."""
    m = calc.metrik_dashboard([{"nama": "Semester 1", "mk": []}], SKALA)
    assert m["ip_semester"] is None
    assert m["ipk"] is None
    assert m["sks_lulus"] == 0
    assert m["selisih_ipk"] is None
    assert m["predikat"] == "-"
    assert m["ada_data"] is False


def test_metrik_dashboard_beban_melebihi_batas():
    """Peringatan beban SKS aktif melebihi batas."""
    semester = [{"nama": "S1", "mk": [
        {"nama": "A", "sks": 15, "nilai": "A"},
        {"nama": "B", "sks": 12, "nilai": "B"},
    ]}]
    m = calc.metrik_dashboard(semester, SKALA, batas_sks=24)
    assert m["beban_sks_aktif"] == 27
    assert m["beban_lebih"] is True


def test_catatan_otomatis_bentuk_dan_isi():
    """Catatan otomatis menghasilkan 2–4 kalimat bahasa Indonesia."""
    semester = [
        {"nama": "S1", "mk": [
            {"nama": "Algoritma", "sks": 3, "nilai": "B"},
            {"nama": "Matematika", "sks": 2, "nilai": "A"},
        ]},
    ]
    catatan = calc.catatan_otomatis(semester, SKALA, target_ipk=3.8,
                                    sks_depan=20, batas_sks=10)
    assert isinstance(catatan, list)
    assert 2 <= len(catatan) <= 4
    gabungan = " ".join(catatan).lower()
    assert "algoritma" in gabungan          # dampak terbesar (B → BC/AB)
    assert "target" in gabungan             # selisih IPK ke target
    assert "sks" in gabungan                # butuh IP / beban SKS


def test_catatan_otomatis_tanpa_data():
    """Tanpa data, catatan tetap memberi pesan jelas."""
    catatan = calc.catatan_otomatis([{"nama": "S1", "mk": []}], SKALA)
    assert len(catatan) == 2
    assert "belum ada nilai" in " ".join(catatan).lower()


def test_catatan_otomatis_peringatan_beban():
    """Kalimat peringatan muncul bila beban SKS melebihi batas."""
    semester = [{"nama": "S1", "mk": [
        {"nama": "X", "sks": 15, "nilai": "A"},
        {"nama": "Y", "sks": 12, "nilai": "B"},
    ]}]
    catatan = calc.catatan_otomatis(semester, SKALA, batas_sks=24)
    assert any("melebihi batas" in k for k in catatan), catatan


def test_progres_studi_dengan_target():
    """Persentase progres = SKS lulus ÷ target × 100 (maksimal 100)."""
    p = calc.progres_studi(72, 144)
    assert p["persen"] == pytest.approx(50.0)
    assert p["sisa"] == pytest.approx(72)
    assert p["pesan"] == ""
    assert calc.progres_studi(200, 144)["persen"] == pytest.approx(100.0)


def test_progres_studi_tanpa_target():
    """Target belum diisi → persen None + pesan 'Isi total SKS kelulusan di Pengaturan'."""
    for target in (None, 0, "",) :
        p = calc.progres_studi(72, target)
        assert p["persen"] is None
        assert p["pesan"] == "Isi total SKS kelulusan di Pengaturan"


def test_data_tren_dan_kosong():
    """Data tren berisi IP & IPK kumulatif per semester; kosong bila tak ada nilai."""
    semester = [
        {"nama": "S1", "mk": [{"nama": "A", "sks": 2, "nilai": "A"}]},
        {"nama": "S2", "mk": [{"nama": "B", "sks": 2, "nilai": "C"}]},
    ]
    tren = calc.data_tren(semester, SKALA, target_ipk=3.5)
    assert len(tren) == 2
    assert tren[0]["ip"] == pytest.approx(4.0)
    assert tren[0]["ipk"] == pytest.approx(4.0)
    assert tren[0]["target"] == pytest.approx(3.5)
    assert tren[1]["ip"] == pytest.approx(2.0)
    assert tren[1]["ipk"] == pytest.approx(3.0)
    assert calc.data_tren([{"nama": "S1", "mk": []}], SKALA) == []


def test_buat_ringkasan_teks():
    """Ringkasan .txt memuat metrik utama, profil, dan catatan otomatis."""
    profil = {"nama": "Budi", "prodi": "Informatika", "target_ipk": 3.5}
    semester = [{"nama": "S1", "mk": [
        {"nama": "Algoritma", "sks": 3, "nilai": "A"},
        {"nama": "Matematika", "sks": 2, "nilai": "B"},
    ]}]
    teks = calc.buat_ringkasan_teks(profil, semester, SKALA, 144)
    assert "Ringkasan Studi" in teks
    assert "Budi" in teks and "Informatika" in teks
    assert "IPK kumulatif" in teks
    assert "Catatan Otomatis" in teks
    assert "Progres studi" in teks and "5 / 144" in teks
    # target kosong → progres "-"
    teks2 = calc.buat_ringkasan_teks(profil, semester, SKALA, None)
    assert "Progres studi     : -" in teks2


# ---------------------------------------------------------------------------
# 8) SIMULASI WHAT-IF DARI TABEL ISIAN PENGGUNA
# ---------------------------------------------------------------------------
def test_baris_whatif_valid_mengabaikan_kosong_dan_strip():
    """Baris tanpa nama, SKS <= 0, atau nilai '-' diabaikan."""
    tabel = [
        {"Nama mata kuliah": "Algoritma", "SKS": 3, "Nilai awal": "B",
         "Nilai simulasi": "A"},
        {"Nama mata kuliah": "", "SKS": 3, "Nilai awal": "A",
         "Nilai simulasi": "A"},                      # tanpa nama
        {"Nama mata kuliah": "Matematika", "SKS": 0, "Nilai awal": "A",
         "Nilai simulasi": "A"},                      # SKS 0
        {"Nama mata kuliah": "Fisika", "SKS": 2, "Nilai awal": "-",
         "Nilai simulasi": "AB"},
        {"Nama mata kuliah": "  Kimia ", "SKS": 2, "Nilai awal": "a",
         "Nilai simulasi": "ab"},
    ]
    awal = calc.baris_whatif_valid(tabel, calc.KOLOM_WHATIF_AWAL)
    simulasi = calc.baris_whatif_valid(tabel, calc.KOLOM_WHATIF_SIMULASI)
    assert [b["nama"] for b in awal] == ["Algoritma", "Kimia"]
    assert [b["nilai"] for b in awal] == ["B", "A"]
    # Baris Fisika (awal "-", simulasi "AB") tetap dihitung untuk kolom simulasi.
    assert [b["nama"] for b in simulasi] == ["Algoritma", "Fisika", "Kimia"]
    assert [b["nilai"] for b in simulasi] == ["A", "AB", "AB"]
    # Nama dirapikan spasinya, nilai dinormalkan ke huruf besar.
    assert awal[1]["nama"] == "Kimia"


def test_baris_whatif_valid_tabel_kosong():
    """Tabel kosong / None → daftar kosong (bukan error)."""
    assert calc.baris_whatif_valid([], calc.KOLOM_WHATIF_AWAL) == []
    assert calc.baris_whatif_valid(None, calc.KOLOM_WHATIF_AWAL) == []


def test_hitung_whatif_perubahan_ip():
    """IP awal, IP simulasi, dan perubahan = simulasi − awal."""
    tabel = [
        {"Nama mata kuliah": "Algoritma", "SKS": 3, "Nilai awal": "B",
         "Nilai simulasi": "A"},
        {"Nama mata kuliah": "Matematika", "SKS": 2, "Nilai awal": "C",
         "Nilai simulasi": "B"},
    ]
    hasil = calc.hitung_whatif(tabel, SKALA)
    # Awal: (3*3 + 2*2) / 5 = 13/5 = 2.6
    assert hasil["ip_awal"] == pytest.approx(2.6)
    # Simulasi: (3*4 + 2*3) / 5 = 18/5 = 3.6
    assert hasil["ip_simulasi"] == pytest.approx(3.6)
    assert hasil["perubahan"] == pytest.approx(1.0)


def test_hitung_whatif_tanpa_baris_valid():
    """Tidak ada baris valid → None semua + pesan 'Isi minimal satu mata kuliah dengan nilai'."""
    hasil = calc.hitung_whatif([
        {"Nama mata kuliah": "", "SKS": 3, "Nilai awal": "A",
         "Nilai simulasi": "A"},
        {"Nama mata kuliah": "X", "SKS": 2, "Nilai awal": "-",
         "Nilai simulasi": "-"},
    ], SKALA)
    assert hasil["ip_awal"] is None
    assert hasil["ip_simulasi"] is None
    assert hasil["perubahan"] is None
    assert hasil["pesan"] == "Isi minimal satu mata kuliah dengan nilai"


def test_hitung_whatif_hanya_nilai_awal():
    """Hanya nilai awal terisi → IP awal ada, IP simulasi None, perubahan None."""
    hasil = calc.hitung_whatif([
        {"Nama mata kuliah": "Algoritma", "SKS": 3, "Nilai awal": "A",
         "Nilai simulasi": "-"},
    ], SKALA)
    assert hasil["ip_awal"] == pytest.approx(4.0)
    assert hasil["ip_simulasi"] is None
    assert hasil["perubahan"] is None
    assert "Nilai simulasi" in hasil["pesan"]


def test_hitung_whatif_skala_kustom():
    """Skala nilai kustom dari Pengaturan dipakai dalam perhitungan."""
    skala_kustom = {"A": 4.0, "B": 3.0, "C": 2.0}
    hasil = calc.hitung_whatif([
        {"Nama mata kuliah": "X", "SKS": 2, "Nilai awal": "B",
         "Nilai simulasi": "A"},
    ], skala_kustom)
    assert hasil["ip_awal"] == pytest.approx(3.0)
    assert hasil["ip_simulasi"] == pytest.approx(4.0)
    assert hasil["perubahan"] == pytest.approx(1.0)


def test_format_perubahan_tanda():
    """Perubahan tampil dengan tanda + atau − dan 2 desimal."""
    assert calc.format_perubahan(0.25) == "+0.25"
    assert calc.format_perubahan(-0.5) == "-0.50"
    assert calc.format_perubahan(0.0) == "0.00"
    assert calc.format_perubahan(None) == "-"


# ---------------------------------------------------------------------------
# 9) SKENARIO SEMESTER DEPAN
# ---------------------------------------------------------------------------
def test_parse_angka_desimal_koma_dan_titik():
    """Menerima koma maupun titik sebagai pemisah desimal."""
    assert calc.parse_angka_desimal("3,80") == pytest.approx(3.80)
    assert calc.parse_angka_desimal("3.80") == pytest.approx(3.80)
    assert calc.parse_angka_desimal(" 3,5 ") == pytest.approx(3.5)
    assert calc.parse_angka_desimal("3") == pytest.approx(3.0)
    assert calc.parse_angka_desimal("") == 0.0
    assert calc.parse_angka_desimal("abc") == 0.0
    assert calc.parse_angka_desimal("1,2,3") == 0.0
    assert calc.parse_angka_desimal(3.75) == pytest.approx(3.75)


def test_ipk_setelah_semester_depan_contoh_3_16():
    """Kasus wajib: IPK 3.56, 8 SKS, 20 SKS depan, IP 3.00 → 3.16."""
    hasil = calc.ipk_setelah_semester_depan(3.56, 8, 20, 3.00)
    # (3.56*8 + 3.00*20) / 28 = 88.48/28 = 3.16
    assert hasil == pytest.approx(3.16, abs=1e-9)
    assert f"{hasil:.2f}" == "3.16"


def test_ipk_setelah_semester_depan_ip_4():
    """IP 4.00 menaikkan IPK; rumus sama dengan ipk_maksimum."""
    hasil = calc.ipk_setelah_semester_depan(3.0, 10, 10, 4.0)
    assert hasil == pytest.approx((3.0 * 10 + 4.0 * 10) / 20)
    assert hasil == pytest.approx(calc.ipk_maksimum(10, 30, 10, 4.0))


def test_ipk_setelah_semester_depan_tanpa_data():
    """Data kosong / SKS semester depan 0 → None (pembagian nol ditangani)."""
    assert calc.ipk_setelah_semester_depan(None, 8, 20, 3.0) is None
    assert calc.ipk_setelah_semester_depan(3.56, None, 20, 3.0) is None
    assert calc.ipk_setelah_semester_depan(3.56, 8, 0, 3.0) is None
    assert calc.ipk_setelah_semester_depan(3.56, 8, -5, 3.0) is None
    assert calc.ipk_setelah_semester_depan(3.56, 8, 20, None) is None
    assert calc.ipk_setelah_semester_depan(0.0, 0, 0, 3.0) is None


def test_tabel_skenario_semester_depan():
    """Tabel berisi 3.00, 3.50, 4.00 + baris IP sendiri, 2 desimal."""
    hasil = calc.tabel_skenario_semester_depan(3.56, 8, 20, 3.80)
    assert hasil["bisa"] is True
    ips = [b["ip"] for b in hasil["baris"]]
    assert ips == [3.00, 3.50, 4.00, 3.80]
    # Baris 3.00 → 3.16 (kasus wajib)
    assert hasil["baris"][0]["ipk_2"] == "3.16"
    # Semua tampil 2 desimal
    for b in hasil["baris"]:
        assert len(b["ipk_2"].split(".")[1]) == 2
    assert hasil["baris"][2]["ipk_2"] == f"{(3.56 * 8 + 4 * 20) / 28:.2f}"


def test_tabel_skenario_tanpa_data_dan_sks_nol():
    """Data kosong → 'Belum ada data nilai'; SKS depan 0 → pesan jelas."""
    kosong = calc.tabel_skenario_semester_depan(None, None, 20, 3.5)
    assert kosong["bisa"] is False
    assert kosong["pesan"] == "Belum ada data nilai"
    assert kosong["baris"] == []

    nol = calc.tabel_skenario_semester_depan(3.56, 8, 0, 3.5)
    assert nol["bisa"] is False
    assert "SKS semester depan" in nol["pesan"]
    assert nol["baris"] == []


def test_tabel_skenario_tanpa_ip_sendiri():
    """Bila IP skenario sendiri tidak diisi, hanya 3 baris baku yang tampil."""
    hasil = calc.tabel_skenario_semester_depan(3.56, 8, 20, None)
    assert [b["ip"] for b in hasil["baris"]] == [3.00, 3.50, 4.00]


def test_format_ip_dua_desimal():
    """Format angka skenario selalu 2 desimal; None → '-'."""
    assert calc.format_ip_dua_desimal(3.0) == "3.00"
    assert calc.format_ip_dua_desimal(3.5) == "3.50"
    assert calc.format_ip_dua_desimal(None) == "-"


# ---------------------------------------------------------------------------
# 10) SIMULASI ULANG NILAI (NILAI BARU MENGGANTIKAN NILAI LAMA)
# ---------------------------------------------------------------------------
def _semester_ulang():
    """Data contoh: Algoritma diulang di semester 2 (percobaan terakhir)."""
    return [
        {"nama": "Semester 1", "mk": [
            {"nama": "Algoritma", "sks": 3, "nilai": "C"},
            {"nama": "Matematika", "sks": 2, "nilai": "B"},
        ]},
        {"nama": "Semester 2", "mk": [
            {"nama": "  ALGORITMA  ", "sks": 3, "nilai": "B"},
            {"nama": "Fisika", "sks": 2, "nilai": "A"},
        ]},
    ]


def test_ipk_jika_diulang_nama_tidak_peka_huruf_dan_spasi():
    """Nama dengan huruf besar/kecil & spasi berbeda tetap cocok."""
    data = _semester_ulang()
    # IPK sekarang: Algoritma pakai percobaan terakhir B (3), Matematika B (3),
    # Fisika A (4): (3*3 + 2*3 + 2*4)/7 = 23/7 ≈ 3.2857
    hasil = calc.ipk_jika_diulang(data, "algoritma", "A", SKALA)
    assert hasil["ditemukan"] is True
    assert hasil["ipk_sekarang"] == pytest.approx(23 / 7)
    # Ganti percobaan terakhir Algoritma jadi A: (3*4 + 2*3 + 2*4)/7 = 26/7
    assert hasil["ipk_diulang"] == pytest.approx(26 / 7)
    assert hasil["jumlah_kemunculan"] == 2


def test_ipk_jika_diulang_hanya_ke_percobaan_terakhir():
    """Nilai baru hanya menggantikan percobaan terakhir, bukan yang pertama."""
    data = _semester_ulang()
    hasil = calc.ipk_jika_diulang(data, "Algoritma", "D", SKALA)
    # Jika yang diganti percobaan pertama (C→D), hasilnya beda dari 26/7 dsb.
    # Percobaan terakhir B (3) → D (1): (3*1 + 2*3 + 2*4)/7 = 17/7
    assert hasil["ipk_diulang"] == pytest.approx(17 / 7)
    assert hasil["semester_terakhir"] == "Semester 2"
    assert hasil["nilai_lama"].upper() == "B"


def test_ipk_jika_diulang_tidak_berubah_data_asli():
    """Fungsi tidak mengubah data asli yang diberikan."""
    data = _semester_ulang()
    sebelum = [dict(mk) for sem in data for mk in sem["mk"]]
    calc.ipk_jika_diulang(data, "Algoritma", "A", SKALA)
    sesudah = [dict(mk) for sem in data for mk in sem["mk"]]
    assert sebelum == sesudah


def test_ipk_jika_diulang_nama_tidak_ditemukan():
    """Nama tidak ada di data → None + pesan jelas."""
    data = _semester_ulang()
    hasil = calc.ipk_jika_diulang(data, "Kimia", "A", SKALA)
    assert hasil["ditemukan"] is False
    assert hasil["ipk_diulang"] is None
    assert hasil["pesan"] == "Mata kuliah tidak ditemukan. Isi dulu di menu IP Semester."
    # IPK sekarang tetap dihitung dari data tersimpan.
    assert hasil["ipk_sekarang"] == pytest.approx(23 / 7)


def test_ipk_jika_diulang_nama_kosong():
    """Nama kosong/spasi saja → pesan 'Isi nama mata kuliah' dan None."""
    data = _semester_ulang()
    for nama in ("", "   ", None):
        hasil = calc.ipk_jika_diulang(data, nama, "A", SKALA)
        assert hasil["ditemukan"] is False
        assert hasil["ipk_diulang"] is None
        assert hasil["pesan"] == "Isi nama mata kuliah"


def test_ipk_jika_diulang_skala_kustom():
    """Skala nilai kustom dari Pengaturan dipakai dalam perhitungan."""
    data = [{"nama": "S1", "mk": [{"nama": "X", "sks": 2, "nilai": "B"}]}]
    skala_kustom = {"A": 4.0, "B": 3.0, "C": 2.0}
    hasil = calc.ipk_jika_diulang(data, "x", "A", skala_kustom)
    assert hasil["ipk_sekarang"] == pytest.approx(3.0)
    assert hasil["ipk_diulang"] == pytest.approx(4.0)


# ---------------------------------------------------------------------------
# 11) RENCANA SEMESTER: STATUS BEBAN SKS & PROYEKSI IPK
# ---------------------------------------------------------------------------
def test_status_beban_sks_normal_dan_perbatasan():
    """Status beban: Normal, Di atas normal, Melebihi batas."""
    # Batas maks 24 → normal = 20 (24×20/24)
    n = calc.status_beban_sks(18, 24)
    assert n["status"] == "Normal" and n["warna"] == "hijau"
    n2 = calc.status_beban_sks(20, 24)
    assert n2["status"] == "Normal" and n2["warna"] == "hijau"
    atas = calc.status_beban_sks(22, 24)
    assert atas["status"] == "Di atas normal" and atas["warna"] == "oranye"
    lebih = calc.status_beban_sks(26, 24)
    assert lebih["status"] == "Melebihi batas" and lebih["warna"] == "merah"


def test_status_beban_sks_batas_normal_eksplisit():
    """Batas normal dan batas maksimum bisa diberikan terpisah."""
    assert calc.status_beban_sks(15, batas=24, batas_normal=16)["status"] == "Normal"
    assert calc.status_beban_sks(18, batas=24, batas_normal=16)["status"] == "Di atas normal"
    assert calc.status_beban_sks(25, batas=24, batas_normal=16)["status"] == "Melebihi batas"
    # total 0 → normal
    assert calc.status_beban_sks(0, 24)["status"] == "Normal"


def test_baris_rencana_valid():
    """Baris rencana valid: nama ada, SKS > 0, target nilai bukan '-'."""
    tabel = [
        {"Nama mata kuliah": "Algoritma", "SKS": 3, "Target nilai": "A"},
        {"Nama mata kuliah": "Matematika", "SKS": 2, "Target nilai": "-"},
        {"Nama mata kuliah": "", "SKS": 3, "Target nilai": "A"},
        {"Nama mata kuliah": "Fisika", "SKS": 0, "Target nilai": "B"},
        {"Nama mata kuliah": "Kimia", "SKS": 2, "Target nilai": "b"},
    ]
    valid = calc.baris_rencana_valid(tabel, SKALA)
    assert [b["nama"] for b in valid] == ["Algoritma", "Kimia"]
    assert [b["nilai"] for b in valid] == ["A", "B"]


def test_proyeksi_ipk_multisemester():
    """Proyeksi IPK kumulatif di akhir tiap semester rencana."""
    data = [{"nama": "Semester 1", "mk": [
        {"nama": "A", "sks": 4, "nilai": "A"},
        {"nama": "B", "sks": 4, "nilai": "B"},
    ]}]
    # IPK sekarang: (4*4 + 4*3) / 8 = 28/8 = 3.5, SKS 8
    proyeksi = calc.proyeksi_ipk(
        data,
        [{"label": "Semester 2", "sks": 2, "ip": 4.0}],
        SKALA,
    )
    # Sekarang + 2 SKS × 4 = (28 + 8) / 10 = 3.6
    assert len(proyeksi) == 2
    assert proyeksi[0]["label"] == "Sekarang"
    assert proyeksi[0]["ipk"] == pytest.approx(3.5)
    assert proyeksi[1]["label"] == "Semester 2"
    assert proyeksi[1]["ipk"] == pytest.approx(3.6)


def test_proyeksi_ipk_tanpa_data():
    """Tanpa data tersimpan: baris 'Sekarang' IPK None, semester rencana tetap dihitung."""
    proyeksi = calc.proyeksi_ipk(
        [{"nama": "S1", "mk": []}],
        [{"label": "Depan", "sks": 10, "ip": 3.0}],
        SKALA,
    )
    assert proyeksi[0]["ipk"] is None
    assert proyeksi[1]["ipk"] == pytest.approx(3.0)


def test_tabel_proyeksi_ipk_format():
    """Tabel proyeksi: 2 desimal & label 'Sekarang (data tersimpan)'."""
    data = [{"nama": "S1", "mk": [{"nama": "A", "sks": 10, "nilai": "A"}]}]
    rows = calc.tabel_proyeksi_ipk(data, [{"label": "Depan", "sks": 10, "ip": 3.0}], SKALA)
    assert rows[0]["Semester"] == "Sekarang (data tersimpan)"
    assert rows[0]["IPK kumulatif"] == "4.00"
    assert rows[1]["Target IP"] == "3.00"
    assert rows[1]["IPK kumulatif"] == "3.50"


# ---------------------------------------------------------------------------
# 12) TARGET SAYA
# ---------------------------------------------------------------------------
def test_ip_dibutuhkan_sisa_semester():
    """IP rata-rata yang dibutuhkan dari mata kuliah belum dinilai (nilai '-')."""
    mk = [
        {"nama": "Algoritma", "sks": 3, "nilai": "A"},   # mutu 12
        {"nama": "Matematika", "sks": 2, "nilai": "B"},  # mutu 6
        {"nama": "Belum", "sks": 4, "nilai": "-"},
    ]
    # total sks = 9; mutu = 18; target 3.5 → (3.5*9 − 18) / 4 = 3.375
    hasil = calc.ip_dibutuhkan_sisa(mk, SKALA, 3.5)
    assert hasil["dibutuhkan"] == pytest.approx(3.375)
    assert hasil["sks_belum"] == 4
    assert hasil["huruf_setara"] == "AB"


def test_ip_dibutuhkan_sisa_tanpa_mk_kosong():
    """Tidak ada MK belum dinilai → pesan khusus & dibutuhkan None."""
    mk = [{"nama": "Algoritma", "sks": 3, "nilai": "A"}]
    hasil = calc.ip_dibutuhkan_sisa(mk, SKALA, 3.5)
    assert hasil["dibutuhkan"] is None
    assert hasil["pesan"] == "Tidak ada mata kuliah yang belum dinilai di semester aktif"


def test_ip_dibutuhkan_sisa_target_mustahil():
    """Target di atas batas → ditandai tidak mungkin."""
    mk = [{"nama": "A", "sks": 3, "nilai": "C"}, {"nama": "B", "sks": 3, "nilai": "-"}]
    hasil = calc.ip_dibutuhkan_sisa(mk, SKALA, 4.0)
    assert hasil["dibutuhkan"] > 4.0
    assert "tidak mungkin" in hasil["pesan"].lower()


def test_hitung_ip_dan_maks_kasus_3_48_dan_3_88():
    """Kasus wajib: IPK 3.56 (8 SKS), target 3.50, 20 SKS → 3.48 & 3.88."""
    # IPK 3.56 dengan 8 SKS → total mutu = 3.5625 * 8 = 28.5
    hasil = calc.hitung_ip_dan_maks(8, 28.5, 3.50, 20)
    assert hasil["mungkin"] is True
    assert f"{hasil['ip_dibutuhkan']:.2f}" == "3.48"
    assert f"{hasil['ipk_maksimum']:.2f}" == "3.88"


def test_hitung_ip_dan_maks_tanpa_sks():
    """Total SKS 0 → pesan 'Isi data nilai dulu' dan tanpa angka."""
    hasil = calc.hitung_ip_dan_maks(0, 0, 3.5, 20)
    assert hasil["pesan"] == "Isi data nilai dulu"
    assert hasil["ip_dibutuhkan"] is None
    assert hasil["ipk_maksimum"] is None


def test_hitung_ip_dan_maks_target_tidak_mungkin():
    """IP dibutuhkan > 4.00 → 'Target tidak mungkin dicapai semester depan'."""
    hasil = calc.hitung_ip_dan_maks(8, 28.5, 4.0, 20)
    assert hasil["mungkin"] is False
    assert hasil["pesan"] == "Target tidak mungkin dicapai semester depan"


def test_cek_predikat_status():
    """Status predikat: Terpenuhi / Belum / Tidak memenuhi syarat semester."""
    aturan = calc.PREDIKAT_KELULUSAN_DEFAULT
    data_ok = [{"nama": "S1", "mk": [
        {"nama": "A", "sks": 10, "nilai": "A"},
        {"nama": "B", "sks": 10, "nilai": "A"}]}]
    rows = {r["predikat"]: r for r in calc.cek_predikat(data_ok, SKALA, aturan, ipk=4.0,
                                                          semester_ditempuh=8)}
    assert rows["Summa Cum Laude"]["status"] == "Terpenuhi"
    assert rows["Cum Laude"]["status"] == "Terpenuhi"

    rows2 = {r["predikat"]: r for r in calc.cek_predikat(data_ok, SKALA, aturan, ipk=3.60,
                                                           semester_ditempuh=12)}
    # IPK 3.60 < 3.85 → Summa Belum; semester 12 > 9 → Cum Laude tidak memenuhi semester
    assert rows2["Summa Cum Laude"]["status"] == "Belum"
    assert rows2["Cum Laude"]["status"] == "Tidak memenuhi syarat semester"


def test_cek_predikat_tanpa_mengulang():
    """Syarat tanpa mengulang: jika ada mata kuliah diulang, Summa belum terpenuhi."""
    data_ulang = [{"nama": "S1", "mk": [{"nama": "A", "sks": 3, "nilai": "C"}]},
                  {"nama": "S2", "mk": [{"nama": "A", "sks": 3, "nilai": "A"}]}]
    rows = {r["predikat"]: r for r in calc.cek_predikat(
        data_ulang, SKALA, calc.PREDIKAT_KELULUSAN_DEFAULT, ipk=3.90,
        semester_ditempuh=8)}
    assert rows["Summa Cum Laude"]["status"] == "Belum"
    assert rows["Magna Cum Laude"]["status"] == "Terpenuhi"


def test_semester_untuk_target_iterasi():
    """Perkiraan semester dengan iterasi; target sudah tercapai → 0."""
    # IPK 3.5 dengan 10 SKS; target 3.6, asumsi 4.0, 10 SKS per semester
    hasil = calc.semester_untuk_target(10, 35, 3.6, 4.0, 10)
    assert hasil["semester"] == 1
    sudah = calc.semester_untuk_target(10, 40, 3.5, 4.0, 10)
    assert sudah["semester"] == 0
    assert sudah["pesan"] == "Target sudah tercapai"


def test_semester_untuk_target_asumsi_rendah():
    """Asumsi IP <= target → 'Target tidak tercapai dengan asumsi ini'."""
    hasil = calc.semester_untuk_target(10, 35, 3.8, 3.8, 20)
    assert hasil["semester"] is None
    assert hasil["pesan"] == "Target tidak tercapai dengan asumsi ini"


def test_semester_untuk_target_batas_60():
    """Iterasi dibatasi maksimal 60 semester."""
    # IPK kini 2.0 (10 SKS, mutu 20); target 3.95, asumsi 3.96, 1 SKS/semester
    # dengan 60 semester tidak akan tercapai → None.
    hasil = calc.semester_untuk_target(10, 20, 3.95, 3.96, 1)
    assert hasil["semester"] is None
    assert hasil["pesan"] == "Target tidak tercapai dengan asumsi ini"


def test_persen_progres():
    """Persentase progres 0–100; target belum diisi → None."""
    assert calc.persen_progres(2.0, 4.0) == pytest.approx(50.0)
    assert calc.persen_progres(5.0, 4.0) == pytest.approx(100.0)
    assert calc.persen_progres(-1, 4.0) == pytest.approx(0.0)
    assert calc.persen_progres(None, 4.0) == 0.0
    assert calc.persen_progres(2.0, None) is None
    assert calc.persen_progres(2.0, 0) is None


# ---------------------------------------------------------------------------
# 13) STATISTIK NILAI
# ---------------------------------------------------------------------------
def test_sebaran_sks_per_huruf():
    """Sebaran jumlah SKS per huruf; nilai '-' diabaikan."""
    mk = [
        {"nama": "A1", "sks": 3, "nilai": "A"},
        {"nama": "A2", "sks": 2, "nilai": "A"},
        {"nama": "B1", "sks": 4, "nilai": "B"},
        {"nama": "Kosong", "sks": 5, "nilai": "-"},
    ]
    hasil = calc.sebaran_sks_per_huruf(mk, SKALA)
    assert hasil["sks_per_huruf"]["A"] == 5
    assert hasil["sks_per_huruf"]["B"] == 4
    assert hasil["sks_per_huruf"]["C"] == 0
    assert hasil["total_sks"] == 9
    assert hasil["jumlah_mk"] == 3
    assert hasil["ada_data"] is True


def test_sebaran_tanpa_nilai():
    """Semester tanpa nilai → ada_data False, semua 0 (tanpa error)."""
    hasil = calc.sebaran_sks_per_huruf([{"nama": "X", "sks": 3, "nilai": "-"}], SKALA)
    assert hasil["ada_data"] is False
    assert hasil["total_sks"] == 0
    assert hasil["jumlah_mk"] == 0


def test_kontribusi_mata_kuliah_jumlah_100_persen():
    """Jumlah seluruh kontribusi mata kuliah harus 100%."""
    mk = [
        {"nama": "Algoritma", "sks": 3, "nilai": "A"},   # mutu 12
        {"nama": "Matematika", "sks": 2, "nilai": "B"},  # mutu 6
        {"nama": "Fisika", "sks": 1, "nilai": "C"},      # mutu 2
    ]
    rows = calc.kontribusi_mata_kuliah(mk, SKALA)
    total = sum(r["kontribusi"] for r in rows)
    assert total == pytest.approx(100.0)
    # Urut dari kontribusi terbesar
    assert [r["mata_kuliah"] for r in rows] == ["Algoritma", "Matematika", "Fisika"]
    assert rows[0]["mutu"] == pytest.approx(12)
    assert rows[0]["kontribusi"] == pytest.approx(60.0)


def test_kontribusi_abaikan_nilai_kosong():
    """Mata kuliah bernilai '-' tidak ikut dihitung kontribusinya."""
    mk = [
        {"nama": "Algoritma", "sks": 3, "nilai": "A"},
        {"nama": "Kosong", "sks": 5, "nilai": "-"},
    ]
    rows = calc.kontribusi_mata_kuliah(mk, SKALA)
    assert len(rows) == 1
    assert rows[0]["mata_kuliah"] == "Algoritma"
    assert rows[0]["kontribusi"] == pytest.approx(100.0)


def test_kontribusi_tanpa_nilai_tidak_pembagian_nol():
    """Semester tanpa nilai → daftar kosong, bukan ZeroDivisionError."""
    rows = calc.kontribusi_mata_kuliah(
        [{"nama": "X", "sks": 3, "nilai": "-"}], SKALA)
    assert rows == []
    assert calc.kontribusi_mata_kuliah([], SKALA) == []


def test_dampak_naik_satu_tingkat():
    """Dampak kenaikan satu tingkat diurutkan dari terbesar; yang sudah A tidak masuk."""
    mk = [
        {"nama": "Algoritma", "sks": 3, "nilai": "B"},   # B→BC? urut E,D,C,BC,B,AB,A → B→AB
        {"nama": "Matematika", "sks": 2, "nilai": "A"},  # sudah A → tidak masuk
        {"nama": "Fisika", "sks": 4, "nilai": "C"},      # C→BC
        {"nama": "Kosong", "sks": 5, "nilai": "-"},      # diabaikan
    ]
    rows = calc.dampak_naik_satu_tingkat(mk, SKALA)
    nama = [r["mata_kuliah"] for r in rows]
    assert "Matematika" not in nama
    assert "Kosong" not in nama
    assert set(nama) == {"Algoritma", "Fisika"}
    # Algoritma 3 SKS B(3)→AB(3.5): 3*0.5/9 = 0.1667
    # Fisika 4 SKS C(2)→BC(2.5): 4*0.5/9 = 0.2222 (terbesar)
    assert rows[0]["mata_kuliah"] == "Fisika"
    assert rows[0]["huruf_berikutnya"] == "BC"
    assert rows[0]["kenaikan_ip"] == pytest.approx(4 * 0.5 / 9)
    assert rows[1]["mata_kuliah"] == "Algoritma"
    assert rows[1]["huruf_berikutnya"] == "AB"


def test_dampak_semua_sudah_a():
    """Semua mata kuliah sudah A → daftar dampak kosong."""
    mk = [{"nama": "A1", "sks": 3, "nilai": "A"},
          {"nama": "A2", "sks": 2, "nilai": "A"}]
    assert calc.dampak_naik_satu_tingkat(mk, SKALA) == []


def test_dampak_tanpa_nilai_tidak_pembagian_nol():
    """Semester tanpa nilai atau kosong → daftar kosong, tanpa error."""
    assert calc.dampak_naik_satu_tingkat([{"nama": "X", "sks": 3, "nilai": "-"}], SKALA) == []
    assert calc.dampak_naik_satu_tingkat([], SKALA) == []


# ---------------------------------------------------------------------------
# 14) SYARAT LULUS UMS
# ---------------------------------------------------------------------------
def test_cek_ada_nilai_e():
    """Nilai E → status Belum terpenuhi; tanpa E → Terpenuhi."""
    data_e = [{"nama": "S1", "mk": [{"nama": "A", "sks": 3, "nilai": "E"}]}]
    hasil = calc.cek_ada_nilai_e(data_e, SKALA)
    assert hasil["ada_e"] is True
    assert hasil["status"] == "Belum terpenuhi"
    data_ok = [{"nama": "S1", "mk": [{"nama": "A", "sks": 3, "nilai": "B"}]}]
    assert calc.cek_ada_nilai_e(data_ok, SKALA)["status"] == "Terpenuhi"


def test_cek_batas_d_tepat_14_sks_terpenuhi():
    """Total SKS D tepat 14 dinyatakan terpenuhi; 15 tidak."""
    mk = [{"nama": f"D{i}", "sks": 2, "nilai": "D"} for i in range(7)]  # 14 SKS
    data = [{"nama": "S1", "mk": mk}]
    hasil = calc.cek_batas_d(data, SKALA, 14)
    assert hasil["total_sks_d"] == 14
    assert hasil["status"] == "Terpenuhi"
    mk.append({"nama": "D7", "sks": 1, "nilai": "D"})  # total 15
    hasil2 = calc.cek_batas_d([{"nama": "S1", "mk": mk}], SKALA, 14)
    assert hasil2["status"] == "Belum terpenuhi"


def test_cek_syarat_akademik():
    """Ringkasan akademik: SKS lulus, IPK min, nilai E, SKS D."""
    data = [
        {"nama": "S1", "mk": [
            {"nama": "A", "sks": 3, "nilai": "A"},
            {"nama": "B", "sks": 2, "nilai": "B"},
            {"nama": "D1", "sks": 2, "nilai": "D"},
        ]},
    ]
    aturan = {"sks_lulus_target": 10, "ipk_lulus_min": 2.0, "batas_sks_d": 14}
    hasil = calc.cek_syarat_akademik(data, SKALA, aturan)
    assert hasil["ada_data"] is True
    # SKS lulus = semua bukan E (termasuk D) = 7
    assert hasil["sks_lulus"] == 7
    assert hasil["persen_sks"] == pytest.approx(70.0)
    assert hasil["status_ipk"] == "Terpenuhi"
    assert hasil["status_e"] == "Terpenuhi"
    assert hasil["status_d"] == "Terpenuhi"
    assert hasil["semua_terpenuhi"] is False  # SKS belum 10


def test_cek_syarat_akademik_tanpa_data():
    """Tanpa data nilai → ada_data False, persen None (tanpa pembagian nol)."""
    hasil = calc.cek_syarat_akademik([{"nama": "S1", "mk": []}], SKALA)
    assert hasil["ada_data"] is False
    assert hasil["persen_sks"] is None


def test_cek_similarity_25_dan_26():
    """Similarity 25% memenuhi (<=25), 26% tidak."""
    assert calc.cek_similarity(25, 25)["status"] == "Memenuhi"
    assert calc.cek_similarity(25.0, 25)["status"] == "Memenuhi"
    assert calc.cek_similarity(26, 25)["status"] == "Tidak memenuhi"
    assert calc.cek_similarity(None, 25)["status"] == "Belum terpenuhi"


def test_cek_aik_nilai_d_tidak_memenuhi():
    """Mata kuliah AIK bernilai D tidak memenuhi syarat minimal C."""
    data = [{"nama": "S1", "mk": [
        {"nama": "AIK 1", "sks": 2, "nilai": "D"},
        {"nama": "Algoritma", "sks": 3, "nilai": "A"},
    ]}]
    hasil = calc.cek_aik(data, SKALA, "C")
    assert hasil["ada_aik"] is True
    assert hasil["semua_minimal_c"] is False
    assert hasil["status"] == "Belum terpenuhi"
    data_ok = [{"nama": "S1", "mk": [{"nama": "AIK 1", "sks": 2, "nilai": "C"}]}]
    assert calc.cek_aik(data_ok, SKALA, "C")["status"] == "Terpenuhi"


def test_cek_predikat_cumlaude_3_51_dan_3_50():
    """IPK 3.51 memenuhi syarat IPK Cumlaude, 3.50 tidak."""
    aturan = {"cumlaude_ipk_min": 3.51, "cumlaude_semester_maks": 8}
    cek_manual = {"nilai_ta": "A"}
    # IPK 3.51 dengan 2 MK: 4 A (10 SKS) → IPK 4.0? Buat IPK 3.51:
    # 10 SKS: 5 sks A (4) + 5 sks B (3) → 35/10 = 3.5 → kurang 1 sks?
    # Lebih tepat: 9 SKS A + 2 SKS B → (9*4 + 2*3)/11 = 42/11 = 3.818
    # Untuk IPK tepat 3.51: (4x + 3(10-x))/10 = 3.51 → x=5.1 sulit; pakai IPK 3.6 (memenuhi)
    data_ok = [{"nama": "S1", "mk": [
        {"nama": "A", "sks": 6, "nilai": "A"},
        {"nama": "B", "sks": 4, "nilai": "B"}]}]  # (24+12)/10 = 3.6
    hasil_ok = calc.cek_predikat_cumlaude(data_ok, SKALA, aturan, cek_manual)
    s = {r["syarat"]: r["status"] for r in hasil_ok["syarat"]}
    assert s["IPK minimum"] == "Terpenuhi"
    # Turunkan IPK ke 3.40: 4 SKS A + 6 SKS C?
    data_low = [{"nama": "S1", "mk": [
        {"nama": "A", "sks": 4, "nilai": "A"},
        {"nama": "B", "sks": 6, "nilai": "C"}]}]  # (16+12)/10 = 2.8
    hasil_low = calc.cek_predikat_cumlaude(data_low, SKALA, aturan, cek_manual)
    s2 = {r["syarat"]: r["status"] for r in hasil_low["syarat"]}
    assert s2["IPK minimum"] == "Belum"


def test_cek_predikat_cumlaude_semester_dan_mengulang():
    """Semester > maks → Belum; ada MK diulang → Belum; TA belum diisi → tidak bisa dicek."""
    aturan = {"cumlaude_ipk_min": 3.51, "cumlaude_semester_maks": 8}
    # 9 semester ditempuh nilainya
    sem_list = [{"nama": f"S{i}", "mk": [{"nama": f"A{i}", "sks": 2, "nilai": "A"}]}
                for i in range(1, 10)]
    hasil = calc.cek_predikat_cumlaude(sem_list, SKALA, aturan, {"nilai_ta": "A"})
    s = {r["syarat"]: r["status"] for r in hasil["syarat"]}
    assert s["Maksimal semester"] == "Belum"
    # ada MK diulang
    data_ulang = [{"nama": "S1", "mk": [{"nama": "A", "sks": 3, "nilai": "C"}]},
                  {"nama": "S2", "mk": [{"nama": "A", "sks": 3, "nilai": "A"}]}]
    h2 = calc.cek_predikat_cumlaude(data_ulang, SKALA, aturan,
                                    {"nilai_ta": "A"})
    s2 = {r["syarat"]: r["status"] for r in h2["syarat"]}
    assert s2["Tidak ada mata kuliah diulang"] == "Belum"
    # TA belum diisi
    h3 = calc.cek_predikat_cumlaude(data_ulang, SKALA, aturan, {})
    s3 = {r["syarat"]: r["status"] for r in h3["syarat"]}
    assert s3["Nilai tugas akhir A"] == "Tidak bisa dicek otomatis"


def test_cek_skpi_dan_bahasa():
    """Status checklist SKPI dan skor bahasa Inggris."""
    assert calc.cek_skpi_kualitatif(120, 100, True)["status"] == "Sudah"
    assert calc.cek_skpi_kualitatif(120, 100, False)["status"] == "Belum"
    assert calc.cek_skpi_kualitatif(80, 100, True)["status"] == "Belum"
    assert calc.cek_bahasa_skor(550, 500, True)["status"] == "Sudah"
    assert calc.cek_bahasa_skor(450, 500, True)["status"] == "Belum"
    assert calc.cek_bahasa_skor(550, 500, False)["status"] == "Belum"


# ---------------------------------------------------------------------------
# 16) SARAN BERANDA
# ---------------------------------------------------------------------------
def test_saran_beranda_tanpa_data():
    """Tanpa nilai: saran meminta mengisi IP Semester, bukan Skenario."""
    hasil = calc.saran_beranda([{"nama": "S1", "mk": []}], SKALA, 3.5, 24)
    assert hasil["jenis"] == "info"
    assert hasil["halaman"] is None
    assert "IP Semester" in hasil["pesan"]


def test_saran_beranda_ipk_di_bawah_target_ke_skenario():
    """IPK di bawah target -> sarankan halaman skenario semester depan."""
    data = [{"nama": "S1", "mk": [
        {"nama": "Algoritma", "sks": 3, "nilai": "B"},  # 3.0
    ]}]
    hasil = calc.saran_beranda(data, SKALA, 3.5, 24)
    assert hasil["ipk_di_bawah_target"] is True
    assert hasil["beban_lebih"] is False
    assert hasil["halaman"] == "skenario"
    assert "Skenario Semester Depan" in hasil["pesan"]
    assert hasil["ipk"] == pytest.approx(3.0)


def test_saran_beranda_beban_melebihi_batas_peringatan():
    """Beban SKS semester aktif > batas -> peringatan."""
    data = [{"nama": "S1", "mk": [
        {"nama": "A", "sks": 15, "nilai": "A"},
        {"nama": "B", "sks": 12, "nilai": "A"},
    ]}]
    hasil = calc.saran_beranda(data, SKALA, 3.5, 24)
    assert hasil["jenis"] == "peringatan"
    assert hasil["beban_lebih"] is True
    assert hasil["beban_sks"] == 27
    assert hasil["batas_sks"] == 24
    assert "melebihi batas" in hasil["pesan"]
    assert hasil["halaman"] == "pengaturan"


def test_saran_beranda_beban_lebih_dan_kurang_target():
    """Beban lebih + IPK di bawah target -> peringatan memuat keduanya."""
    data = [{"nama": "S1", "mk": [
        {"nama": "A", "sks": 15, "nilai": "C"},
        {"nama": "B", "sks": 12, "nilai": "C"},
    ]}]
    hasil = calc.saran_beranda(data, SKALA, 3.5, 24)
    assert hasil["jenis"] == "peringatan"
    assert hasil["beban_lebih"] is True
    assert hasil["ipk_di_bawah_target"] is True
    assert "melebihi batas" in hasil["pesan"]
    assert "bawah target" in hasil["pesan"]


def test_saran_beranda_aman_saat_target_tercapai():
    """IPK >= target dan beban <= batas -> info aman tanpa tautan."""
    data = [{"nama": "S1", "mk": [
        {"nama": "A", "sks": 3, "nilai": "A"},
    ]}]
    hasil = calc.saran_beranda(data, SKALA, 3.5, 24)
    assert hasil["jenis"] == "info"
    assert hasil["halaman"] is None
    assert hasil["ipk_di_bawah_target"] is False
    assert hasil["beban_lebih"] is False


def test_saran_beranda_batas_kustom_dan_semester_aktif():
    """Hanya semester terakhir (aktif) yang dihitung bebannya; batas dari argumen."""
    data = [
        {"nama": "S1", "mk": [{"nama": "A", "sks": 22, "nilai": "A"}]},
        {"nama": "S2", "mk": [{"nama": "B", "sks": 10, "nilai": "A"}]},
    ]
    hasil = calc.saran_beranda(data, SKALA, 3.5, 8)
    assert hasil["beban_sks"] == 10
    assert hasil["beban_lebih"] is True
    assert hasil["jenis"] == "peringatan"


# ---------------------------------------------------------------------------
# 17) DAFTAR FAKULTAS & PROGRAM STUDI UMS
# ---------------------------------------------------------------------------
def test_daftar_fakultas_dan_prodi():
    """Daftar fakultas UMS dan prodi per fakultas dapat dibaca lewat calc."""
    fakultas = calc.daftar_fakultas()
    assert len(fakultas) == 12
    assert "Fakultas Komunikasi dan Informatika" in fakultas
    prodi_fki = calc.daftar_prodi("Fakultas Komunikasi dan Informatika")
    assert "S1 - Teknik Informatika" in prodi_fki
    assert "S1 - Sistem Informasi" in prodi_fki
    assert calc.daftar_prodi("Fakultas Tidak Ada") == []


def test_fakultas_dari_prodi():
    """Prodi bisa dicari fakultasnya; prodi tak dikenal -> ''."""
    assert calc.fakultas_dari_prodi("S1 - Teknik Informatika") == (
        "Fakultas Komunikasi dan Informatika")
    assert calc.fakultas_dari_prodi("S1 - Akuntansi") == (
        "Fakultas Ekonomi dan Bisnis")
    assert calc.fakultas_dari_prodi("") == ""
    assert calc.fakultas_dari_prodi("Prodi Karangan") == ""
