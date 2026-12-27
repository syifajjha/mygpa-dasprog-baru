"""
test_profil_onboarding.py — Uji AppTest langkah 1 onboarding (Fakultas & Prodi).

Memeriksa: pilihan prodi difilter sesuai fakultas, ganti fakultas mereset
prodi, "Belum dipilih" tetap bisa dilanjutkan, pilihan tersimpan di SQLite
(kalkulator_state), dan tampil di Dashboard & Pengaturan.

Jalankan: python test_profil_onboarding.py
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import data_kampus
from streamlit.testing.v1 import AppTest

BASE = Path(__file__).parent
AT_APP = BASE / "app.py"
DB = BASE / "data_ipk_baru.db"
TAMU = "abcdef9876543210"
KUNCI = f"tamu_{TAMU}"

HASIL: list[tuple[str, bool]] = []


def cek(nama: str, kondisi: bool, detail: str = "") -> None:
    HASIL.append((nama, bool(kondisi)))
    print(f"[{'PASS' if kondisi else 'FAIL'}] {nama}"
          + (f" — {detail}" if detail and not kondisi else ""))


def jalan(at: AppTest) -> AppTest:
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def buka_app(tamu: str | None = None) -> AppTest:
    """Membuka aplikasi tanpa login (opsional dengan ID tamu tertentu)."""
    at = AppTest.from_file(str(AT_APP), default_timeout=90)
    if tamu:
        at.query_params["tamu"] = tamu
    return jalan(at)


def baca_profil_db(kunci: str) -> dict:
    con = sqlite3.connect(DB)
    row = con.execute("SELECT data_json FROM kalkulator_state WHERE nim = ?",
                      (kunci,)).fetchone()
    con.close()
    return json.loads(row[0]).get("profil", {}) if row else {}


def main() -> int:
    con = sqlite3.connect(DB)
    con.execute("CREATE TABLE IF NOT EXISTS kalkulator_state "
                "(nim TEXT PRIMARY KEY, data_json TEXT NOT NULL, updated_at TEXT NOT NULL)")
    con.execute("DELETE FROM kalkulator_state WHERE nim = ?", (KUNCI,))
    con.commit(); con.close()

    # --- Konstanta data kampus -------------------------------------------
    cek("data_kampus punya 12 fakultas", len(data_kampus.FAKULTAS_PRODI) == 12)
    cek("pilihan awal fakultas 'Belum dipilih'",
        data_kampus.daftar_fakultas()[0] == data_kampus.BELUM_DIPILIH)
    cek("fakultas tidak dikenal -> hanya 'Belum dipilih'",
        data_kampus.daftar_prodi("Tidak Ada") == [data_kampus.BELUM_DIPILIH])

    at = buka_app(TAMU)

    # --- Popup onboarding langkah 1 muncul -------------------------------
    keys = [s.key for s in at.selectbox]
    cek("popup onboarding muncul dengan selectbox fakultas",
        "onb_fakultas" in keys, str(keys))
    key_prodi_awal = f"onb_prodi_{__import__('kalkulator_ui')._slug(data_kampus.BELUM_DIPILIH)}"
    cek("selectbox prodi tersedia sejak awal",
        key_prodi_awal in keys, str(keys))
    opsi_prodi_awal = list(at.selectbox(key=key_prodi_awal).options)
    cek("saat fakultas belum dipilih, prodi hanya 'Belum dipilih'",
        opsi_prodi_awal == [data_kampus.BELUM_DIPILIH], str(opsi_prodi_awal))

    # --- Memilih fakultas membatasi pilihan prodi ------------------------
    at.selectbox(key="onb_fakultas").select("Fakultas Teknik")
    jalan(at)
    key_prodi_teknik = "onb_prodi_fakultas_teknik"
    sel_prodi = at.selectbox(key=key_prodi_teknik)
    opsi_teknik = list(sel_prodi.options)
    cek("prodi terfilter sesuai Fakultas Teknik",
        "S1 - Teknik Sipil" in opsi_teknik
        and "S1 - Arsitektur" in opsi_teknik
        and "S1 - Akuntansi" not in opsi_teknik,
        str(opsi_teknik))
    cek("prodi diawali 'Belum dipilih'",
        opsi_teknik[0] == data_kampus.BELUM_DIPILIH)

    # pilih prodi Teknik Sipil lalu ganti fakultas -> prodi kembali reset
    sel_prodi.select("S1 - Teknik Sipil")
    jalan(at)
    cek("prodi Teknik Sipil terpilih",
        at.selectbox(key=key_prodi_teknik).value == "S1 - Teknik Sipil")
    at.selectbox(key="onb_fakultas").select("Fakultas Ekonomi dan Bisnis")
    jalan(at)
    key_prodi_feb = "onb_prodi_fakultas_ekonomi_dan_bisnis"
    sel_feb = at.selectbox(key=key_prodi_feb)
    opsi_feb = list(sel_feb.options)
    cek("ganti fakultas -> prodi kembali 'Belum dipilih'",
        sel_feb.value == data_kampus.BELUM_DIPILIH, str(sel_feb.value))
    cek("prodi FEB terfilter (tanpa Teknik Sipil)",
        "S1 - Manajemen" in opsi_feb and "S1 - Teknik Sipil" not in opsi_feb,
        str(opsi_feb))

    # --- Simpan pilihan fakultas + prodi ---------------------------------
    sel_feb.select("S1 - Manajemen")
    jalan(at)
    [b for b in at.button if b.key == "onb_simpan"][0].click()
    jalan(at)
    profil = baca_profil_db(KUNCI)
    cek("profil fakultas tersimpan di SQLite",
        profil.get("fakultas") == "Fakultas Ekonomi dan Bisnis", str(profil))
    cek("profil prodi tersimpan di SQLite",
        profil.get("prodi") == "S1 - Manajemen", str(profil))
    cek("onboarding_selesai ditandai", profil.get("onboarding_selesai") is True)
    cek("popup tidak muncul lagi setelah disimpan",
        "onb_fakultas" not in [s.key for s in at.selectbox],
        str([s.key for s in at.selectbox]))

    # --- Tampil di Dashboard & Pengaturan --------------------------------
    at.sidebar.radio(key="kalk_halaman").set_value("Dashboard")
    jalan(at)
    nilai_metric = {m.label: m.value for m in at.metric}
    cek("Dashboard menampilkan Fakultas",
        nilai_metric.get("Fakultas") == "Fakultas Ekonomi dan Bisnis", str(nilai_metric))
    cek("Dashboard menampilkan Program Studi",
        nilai_metric.get("Program Studi") == "S1 - Manajemen", str(nilai_metric))

    at.sidebar.radio(key="kalk_halaman").set_value("Pengaturan")
    jalan(at)
    cek("Pengaturan menampilkan selectbox fakultas & prodi",
        "profil_fakultas" in [s.key for s in at.selectbox])
    at.selectbox(key="profil_fakultas").select("Fakultas Agama Islam")
    jalan(at)
    key_prd_agama = "profil_prodi_fakultas_agama_islam"
    opsi_agama = list(at.selectbox(key=key_prd_agama).options)
    cek("Pengaturan: prodi terfilter sesuai fakultas baru",
        "S1 - Hukum Ekonomi Syari'ah" in opsi_agama
        and "S1 - Manajemen" not in opsi_agama, str(opsi_agama))
    cek("Pengaturan: ganti fakultas mereset prodi",
        at.selectbox(key=key_prd_agama).value == data_kampus.BELUM_DIPILIH)
    at.selectbox(key=key_prd_agama).select("S1 - Pendidikan Agama Islam")
    jalan(at)
    profil = baca_profil_db(KUNCI)
    cek("perubahan profil dari Pengaturan tersimpan",
        profil.get("fakultas") == "Fakultas Agama Islam"
        and profil.get("prodi") == "S1 - Pendidikan Agama Islam", str(profil))

    # --- "Belum dipilih" tetap bisa dilanjutkan --------------------------
    at.selectbox(key="profil_fakultas").select(data_kampus.BELUM_DIPILIH)
    jalan(at)
    profil = baca_profil_db(KUNCI)
    cek("memilih 'Belum dipilih' mengosongkan profil",
        profil.get("fakultas", "") == "" and profil.get("prodi", "") == "",
        str(profil))

    # Pengunjung kedua (ID tamu baru): langsung klik "Lewati" saat popup muncul
    tamu2 = "abcdef1234509876"
    con = sqlite3.connect(DB)
    con.execute("DELETE FROM kalkulator_state WHERE nim = ?", (f"tamu_{tamu2}",))
    con.commit(); con.close()
    at2 = buka_app(tamu2)
    cek("pengunjung kedua melihat popup onboarding",
        "onb_fakultas" in [s.key for s in at2.selectbox],
        str([s.key for s in at2.selectbox]))
    [b for b in at2.button if b.key == "onb_lewati"][0].click()
    jalan(at2)
    profil2 = baca_profil_db(f"tamu_{tamu2}")
    cek("'Lewati' dengan 'Belum dipilih' tetap bisa dilanjutkan",
        profil2.get("onboarding_selesai") is True
        and profil2.get("fakultas", "") == ""
        and profil2.get("prodi", "") == "", str(profil2))
    cek("halaman Beranda tetap tampil setelah Lewati",
        any("My GPA" in t.value for t in at2.title))

    print(f"\n{sum(1 for _, ok in HASIL if ok)}/{len(HASIL)} pengujian lulus")
    return 0 if all(ok for _, ok in HASIL) else 1


if __name__ == "__main__":
    raise SystemExit(main())
