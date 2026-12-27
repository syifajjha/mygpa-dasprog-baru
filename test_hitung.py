"""
test_hitung.py — Uji unit modul hitung.py (tanpa Streamlit).

Jalankan: python test_hitung.py
"""

from __future__ import annotations

import hitung as h

LULUS = 0
TOTAL = 0


def cek(nama: str, kondisi: bool, detail: str = "") -> None:
    global LULUS, TOTAL
    TOTAL += 1
    ok = bool(kondisi)
    LULUS += 1 if ok else 0
    print(f"[{'PASS' if ok else 'FAIL'}] {nama}" + (f" — {detail}" if detail and not ok else ""))


def main() -> int:
    skala = h.SKALA_DEFAULT
    ambang = h.AMBANG_DEFAULT

    # --- IP semester -------------------------------------------------------
    mk = [{"nama": "Algoritma", "sks": 3, "nilai": "A"},
          {"nama": "Matematika", "sks": 2, "nilai": "B"},
          {"nama": "Belum Ada", "sks": 4, "nilai": ""}]
    t = h.ip_semester(mk, skala)
    cek("IP = (3*4 + 2*3) / 5 = 3.60", abs(t["ip"] - 3.6) < 1e-9, str(t))
    cek("SKS bernilai = 5", t["sks_bernilai"] == 5)
    cek("Total mutu = 18", abs(t["total_mutu"] - 18) < 1e-9)
    cek("Mata kuliah kosong tidak dihitung", t["jumlah_bernilai"] == 2)

    kosong = h.ip_semester([{"nama": "X", "sks": 3, "nilai": ""}], skala)
    cek("Pembagian nol: IP None + pesan", kosong["ip"] is None and kosong["pesan"])

    # --- IPK kumulatif: percobaan terakhir dihitung sekali -----------------
    sem = [
        {"id": 1, "label": "Semester 1", "mk": [
            {"nama": "Algoritma", "sks": 3, "nilai": "C"},
            {"nama": "Matematika", "sks": 2, "nilai": "B"}]},
        {"id": 2, "label": "Semester 2", "mk": [
            {"nama": "algoritma ", "sks": 3, "nilai": "A"},
            {"nama": "Fisika", "sks": 2, "nilai": "AB"}]},
    ]
    cum = h.ipk_kumulatif(sem, skala)
    # Algoritma dipakai A (4) saja; total SKS = 3+2+2 = 7; mutu = 12+6+7 = 25
    cek("IPK pakai percobaan terakhir (A, bukan C)", abs(cum["ipk"] - 25 / 7) < 1e-9, str(cum))
    cek("Total SKS unik = 7", cum["total_sks"] == 7)

    kosong2 = h.ipk_kumulatif([{"id": 1, "mk": []}], skala)
    cek("IPK tanpa data: None + pesan", kosong2["ipk"] is None and kosong2["pesan"])

    # --- Rekap per semester ------------------------------------------------
    rekap = h.rekap_per_semester(sem, skala)
    cek("Rekap 2 semester", len(rekap) == 2)
    cek("IPK semester 2 = IPK kumulatif", abs(rekap[1]["ipk"] - cum["ipk"]) < 1e-9)

    # --- Nilai akhir -------------------------------------------------------
    komp = [
        {"Komponen": "Tugas", "Bobot (%)": 20, "Nilai (0-100)": 80},
        {"Komponen": "UTS", "Bobot (%)": 30, "Nilai (0-100)": 70},
        {"Komponen": "UAS", "Bobot (%)": 50, "Nilai (0-100)": ""},
    ]
    ha = h.hitung_nilai_akhir(komp)
    # 20*80/100 + 30*70/100 = 16 + 21 = 37
    cek("Nilai akhir = 37 (komponen kosong diabaikan)", abs(ha["nilai_akhir"] - 37) < 1e-9, str(ha["nilai_akhir"]))
    cek("Bobot kosong = 50", abs(ha["bobot_kosong"] - 50) < 1e-9)
    cek("Total bobot 100% -> status pas", ha["status_bobot"] == "pas")
    cek("Belum lengkap", ha["lengkap"] is False)

    lebih = h.hitung_nilai_akhir([{"Komponen": "A", "Bobot (%)": 60, "Nilai (0-100)": 80},
                                  {"Komponen": "B", "Bobot (%)": 50, "Nilai (0-100)": 70}])
    cek("Peringatan total bobot > 100%", lebih["status_bobot"] == "lebih" and "melebihi" in lebih["pesan_bobot"])
    kurang = h.hitung_nilai_akhir([{"Komponen": "A", "Bobot (%)": 60, "Nilai (0-100)": 80}])
    cek("Peringatan total bobot < 100%", kurang["status_bobot"] == "kurang" and "belum 100" in kurang["pesan_bobot"])

    # --- Konversi huruf ----------------------------------------------------
    cek("Nilai 85 -> A", h.konversi_huruf(85, ambang) == "A")
    cek("Nilai 79.9 -> B", h.konversi_huruf(79.9, ambang) == "B")
    cek("Nilai 10 -> E", h.konversi_huruf(10, ambang) == "E")

    # --- Nilai minimum dibutuhkan -----------------------------------------
    rows = {r["Huruf"]: r for r in h.nilai_minimum_dibutuhkan(komp, ambang, skala)}
    # Untuk A (ambang 85): (85 - 37) / (50/100) = 96
    cek("Minimum untuk A = 96", abs(rows["A"]["Nilai Minimum"] - 96) < 1e-9, str(rows["A"]))
    # Untuk E (ambang 0): 37 >= 0 -> sudah tercapai
    cek("E sudah tercapai", rows["E"]["Status"] == "tercapai")
    # Untuk A bila kurang dari ambang? tidak mungkin jika ambang > butuh maks
    rows2 = {r["Huruf"]: r for r in h.nilai_minimum_dibutuhkan(
        [{"Komponen": "X", "Bobot (%)": 20, "Nilai (0-100)": 0},
         {"Komponen": "Y", "Bobot (%)": 80, "Nilai (0-100)": ""}], ambang, skala)}
    cek("Minimum > 100 -> tidak mungkin", rows2["A"]["Status"] == "tidak_mungkin", str(rows2["A"]))
    rows3 = {r["Huruf"]: r for r in h.nilai_minimum_dibutuhkan(
        [{"Komponen": "X", "Bobot (%)": 100, "Nilai (0-100)": 90}], ambang, skala)}
    cek("Semua komponen sudah dinilai", rows3["A"]["Status"] == "selesai")

    # --- IPK semester depan ------------------------------------------------
    sf = h.ipk_semester_depan(40, 140, 20, 3.5)
    # (140 + 70) / 60 = 3.5
    cek("IPK semester depan = 3.5", abs(sf["ipk"] - 3.5) < 1e-9, str(sf))
    sf0 = h.ipk_semester_depan(40, 140, 0, 3.5)
    cek("SKS depan 0 -> pesan", sf0["ipk"] is None and sf0["pesan"])

    # --- Target IPK: IP dibutuhkan & IPK maksimum --------------------------
    td = h.ip_dibutuhkan_target(3.6, 40, 140, 20)
    # (3.6*60 - 140) / 20 = 3.8
    cek("IP dibutuhkan = 3.8", abs(td["ip_dibutuhkan"] - 3.8) < 1e-9, str(td))
    cek("IPK maksimum = (140+80)/60 = 3.67", abs(td["ipk_maksimum"] - 220 / 60) < 1e-9)
    tdk = h.ip_dibutuhkan_target(4.0, 40, 120, 20)
    # maks = (120+80)/60 = 3.33 < 4.0 -> tidak mungkin
    cek("Target tidak mungkin -> pesan jelas", tdk["bisa"] is False and "tidak mungkin" in tdk["pesan"].lower())
    tdk0 = h.ip_dibutuhkan_target(3.5, 40, 140, 0)
    cek("SKS depan 0 -> tidak bisa", tdk0["bisa"] is False and tdk0["pesan"])

    # --- Target IP semester ------------------------------------------------
    tip = h.target_ip_semester(mk, skala, 3.5)
    # total sks = 9; mutu = 18; kosong = 4 -> (3.5*9 - 18)/4 = 3.375
    cek("Target IP: butuh 3.375", abs(tip["dibutuhkan"] - 3.375) < 1e-9, str(tip))
    tip_tinggi = h.target_ip_semester(mk, skala, 4.0)
    cek("Target IP mustahil -> pesan", "tidak mungkin" in tip_tinggi["pesan"].lower())
    tip_nol = h.target_ip_semester([{"nama": "X", "sks": 3, "nilai": "A"}], skala, 3.5)
    cek("Tidak ada MK kosong -> pesan", "tidak ada" in tip_nol["pesan"].lower())

    # --- What-if -----------------------------------------------------------
    wi = h.simulasi_whatif(mk[:2], skala, {"1": "A"})
    # awal = 3.6; setelah Matematika jadi A: (12+8)/5 = 4.0
    cek("What-if naik ke 4.00", abs(wi["ip_awal"] - 3.6) < 1e-9 and abs(wi["ip_setelah"] - 4.0) < 1e-9)
    cek("Perubahan what-if = +0.40", abs(wi["perubahan"] - 0.4) < 1e-9)

    # --- Simulasi mengulang ------------------------------------------------
    ul = h.simulasi_ulang(sem, skala, 1, 0, "A", "ganti")
    # ganti C->A: total mutu = 25 - 3*2 + 3*4 = 31; SKS 7 -> 31/7
    cek("Ulang mode ganti", abs(ul["ipk_baru"] - 31 / 7) < 1e-9, str(ul))
    ul2 = h.simulasi_ulang(sem, skala, 1, 0, "A", "rata-rata")
    # rata-rata (2+4)/2=3: mutu = 25 - 6 + 9 = 28 -> 28/7 = 4
    cek("Ulang mode rata-rata", abs(ul2["ipk_baru"] - 4.0) < 1e-9, str(ul2))

    # --- Predikat & tabel predikat -----------------------------------------
    cek("Predikat IPK 3.6 -> Cumlaude", h.predikat_dari_ipk(3.6, h.SYARAT_PREDIKAT_DEFAULT) == "Cumlaude")
    cek("Predikat None -> '—'", h.predikat_dari_ipk(None, h.SYARAT_PREDIKAT_DEFAULT) == "—")
    tp = h.tabel_predikat(3.6, 6, h.SYARAT_PREDIKAT_DEFAULT)
    cek("Tabel predikat baris pertama Cumlaude terpenuhi", tp[0]["Predikat"] == "Cumlaude" and tp[0]["Terpenuhi"])

    # --- Estimasi semester -------------------------------------------------
    est = h.estimasi_semester(3.6, 40, 140, 3.7, 20)
    cek("Estimasi tercapai dalam >0 semester", isinstance(est["semester"], int) and est["semester"] == 2, str(est))
    est0 = h.estimasi_semester(3.0, 40, 140, 3.7, 20)
    cek("Target sudah tercapai -> 0 semester", est0["semester"] == 0)
    est_tdk = h.estimasi_semester(3.9, 40, 140, 3.5, 20)
    cek("Asumsi IP <= target -> tidak pernah tercapai", est_tdk["semester"] is None and "tidak akan pernah" in est_tdk["pesan"])

    # --- Proyeksi multisemester --------------------------------------------
    proy = h.proyeksi_multisemester(sem, skala, [{"label": "Depan", "sks": 20, "ip": 3.5}])
    # IPK awal 25/7; tambah 70 mutu, sks 27 -> 95/27
    cek("Proyeksi multisemester", abs(proy[1]["Proyeksi IPK"] - (25 + 70) / 27) < 1e-9, str(proy))
    cek("Baris 'Sekarang' ada", proy[0]["Label"] == "Sekarang")

    # --- Analisis ----------------------------------------------------------
    kontrib = h.analisis_kontribusi(mk[:2], skala)
    cek("Kontribusi terurut terbesar", kontrib[0]["Mata Kuliah"] == "Algoritma" and abs(kontrib[0]["Persen"] - 12 / 18 * 100) < 1e-9)
    dampak = h.dampak_naik_tingkat(mk[:2], skala)
    cek("Dampak naik satu tingkat terurut", dampak[0]["Mata Kuliah"] == "Matematika" and dampak[0]["Naik ke"] == "AB", str(dampak))
    cek("Mata kuliah nilai A tidak punya dampak", all(d["Nilai Sekarang"] != "A" for d in dampak))
    dist = h.distribusi_nilai(mk, skala)
    cek("Distribusi: A=3, B=2", dist["A"] == 3 and dist["B"] == 2)

    # --- Ringkasan cerdas --------------------------------------------------
    ring = h.ringkasan_cerdas(sem, skala, 3.5, 20)
    cek("Ringkasan cerdas berupa daftar kalimat", isinstance(ring, list) and len(ring) >= 2)

    # --- State default -----------------------------------------------------
    sw = h.state_awal()
    cek("State awal: mata kuliah kosong", sw["semester"][0]["mk"] == [])
    cek("Skala default sesuai ketentuan", sw["pengaturan"]["skala"] == h.SKALA_DEFAULT)
    gab = h.gabung_default({"semester": []})
    cek("gabung_default melengkapi field", "pengaturan" in gab and "target" in gab)

    print(f"\n{LULUS}/{TOTAL} pengujian lulus")
    return 0 if LULUS == TOTAL else 1


if __name__ == "__main__":
    raise SystemExit(main())
