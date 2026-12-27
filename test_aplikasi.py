"""Uji AppTest aplikasi My GPA (tanpa login): halaman, simpan SQLite, kalkulasi."""
import json, sqlite3
from pathlib import Path
import hitung
from streamlit.testing.v1 import AppTest

BASE = Path(__file__).parent
AT_APP = BASE / "app.py"
DB = BASE / "data_ipk_baru.db"

HASIL = []
def cek(nama, kondisi, detail=""):
    HASIL.append((nama, bool(kondisi)))
    print(f"[{'PASS' if kondisi else 'FAIL'}] {nama}" + (f" — {detail}" if detail and not kondisi else ""))

def jalan(at):
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    return at

def main():
    at = jalan(AppTest.from_file(str(AT_APP), default_timeout=90))
    # Tanpa login: tidak ada form login/password
    semua = " ".join([m.value for m in at.markdown] + [t.value for t in at.title])
    cek("tidak ada halaman login", not any("Masuk sebagai" in b.label for b in at.button))
    cek("langsung di Beranda", at.session_state.get("kalk_halaman") in (None, "Beranda"))
    cek("tidak ada input password", len(at.text_input) == 0)

    # Popup onboarding muncul; simpan "Belum dipilih" lewat tombol Lewati
    cek("popup onboarding muncul", "onb_fakultas" in [s.key for s in at.selectbox])
    [b for b in at.button if b.key == "onb_lewati"][0].click()
    jalan(at)
    cek("onboarding selesai setelah Lewati",
        "onb_fakultas" not in [s.key for s in at.selectbox])

    id_tamu = at.query_params.get("tamu")
    cek("ID tamu ada di URL (?tamu=...)", bool(id_tamu) and len(str(id_tamu)) >= 12, str(id_tamu))
    kunci = f"tamu_{id_tamu}"

    # Semua halaman bisa dibuka tanpa error
    for nama in ["Beranda","Dashboard","IP Semester","IPK Kumulatif","Nilai Akhir","Simulator",
                 "Target Akademik","Perencana","Analisis","Pengaturan"]:
        at.sidebar.radio(key="kalk_halaman").set_value(nama)
        jalan(at)
        cek(f"halaman {nama} tampil tanpa error", True)

    # Isi state lewat SQLite (seperti impor), lalu cek perhitungan
    stt = hitung.state_awal()
    stt["profil"]["onboarding_selesai"] = True
    stt["semester"][0]["mk"] = [
        {"nama": "Algoritma", "sks": 3, "nilai": "A"},
        {"nama": "Matematika", "sks": 2, "nilai": "B"},
    ]
    con = sqlite3.connect(DB)
    con.execute("CREATE TABLE IF NOT EXISTS kalkulator_state "
                "(nim TEXT PRIMARY KEY, data_json TEXT NOT NULL, updated_at TEXT NOT NULL)")
    con.execute("INSERT INTO kalkulator_state (nim, data_json, updated_at) VALUES (?,?,?) "
                "ON CONFLICT(nim) DO UPDATE SET data_json=excluded.data_json",
                (kunci, json.dumps(stt), "2026-12-27"))
    con.commit(); con.close()
    # buat sesi baru (muat ulang dari URL yang sama)
    at2 = AppTest.from_file(str(AT_APP), default_timeout=90)
    at2.query_params["tamu"] = id_tamu
    jalan(at2)
    at2.sidebar.radio(key="kalk_halaman").set_value("IP Semester"); jalan(at2)
    cek("IP semester terhitung 3.60", "3.60" in [m.value for m in at2.metric], str([m.value for m in at2.metric]))
    at2.sidebar.radio(key="kalk_halaman").set_value("IPK Kumulatif"); jalan(at2)
    cek("IPK kumulatif 3.60", "3.60" in [m.value for m in at2.metric], str([m.value for m in at2.metric]))
    at2.sidebar.radio(key="kalk_halaman").set_value("Dashboard"); jalan(at2)
    cek("Dashboard menampilkan Ringkasan Cerdas",
        any("Ringkasan Cerdas" in m.value for m in list(at2.markdown) + list(at2.subheader)))
    at2.sidebar.radio(key="kalk_halaman").set_value("Target Akademik"); jalan(at2)
    cek("Target Akademik tampil", len(at2.tabs) >= 4)
    # Pembulatan 1 desimal lewat Pengaturan
    at2.sidebar.radio(key="kalk_halaman").set_value("Pengaturan"); jalan(at2)
    at2.radio(key="pref_desimal").set_value(1); jalan(at2)
    at2.sidebar.radio(key="kalk_halaman").set_value("IPK Kumulatif"); jalan(at2)
    cek("pembulatan 1 desimal dipakai", "3.6" in [m.value for m in at2.metric], str([m.value for m in at2.metric]))
    # Nilai Akhir (default 81.00)
    at2.sidebar.radio(key="kalk_halaman").set_value("Pengaturan"); jalan(at2)
    at2.radio(key="pref_desimal").set_value(2); jalan(at2)
    at2.sidebar.radio(key="kalk_halaman").set_value("Nilai Akhir"); jalan(at2)
    cek("Nilai Akhir tampil nilai 81.00", "81.00" in [m.value for m in at2.metric], str([m.value for m in at2.metric]))
    at2.sidebar.radio(key="kalk_halaman").set_value("Simulator"); jalan(at2)
    cek("Simulator punya 4 tab", len(at2.tabs) >= 4)
    at2.sidebar.radio(key="kalk_halaman").set_value("Analisis"); jalan(at2)
    cek("Analisis tampil", len(at2.tabs) >= 3)
    cek("tidak ada ranking di tampilan tamu",
        not any("Peringkat" in m.value or "Ranking" in m.value for m in at2.markdown))

    print(f"\n{sum(1 for _, ok in HASIL if ok)}/{len(HASIL)} pengujian lulus")
    return 0 if all(ok for _, ok in HASIL) else 1

if __name__ == "__main__":
    raise SystemExit(main())
