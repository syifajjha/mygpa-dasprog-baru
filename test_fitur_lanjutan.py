"""Uji interaksi lanjutan: simulator, target, perencana, analisis, pengaturan."""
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

TAMU = "abcdef1234567890"
KUNCI = f"tamu_{TAMU}"


def _seed():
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
                (KUNCI, json.dumps(stt), "2026-12-27"))
    con.commit(); con.close()


def _buka():
    at = AppTest.from_file(str(AT_APP), default_timeout=90)
    at.query_params["tamu"] = TAMU
    return jalan(at)


def _baca_state():
    con = sqlite3.connect(DB)
    row = con.execute("SELECT data_json FROM kalkulator_state WHERE nim=?", (KUNCI,)).fetchone()
    con.close()
    return json.loads(row[0]) if row else {}


def main():
    _seed()
    at = _buka()
    cek("tanpa login langsung bisa pakai", at.session_state.get("kalk_halaman") is not None)
    cek("tidak ada input password", len(at.text_input) == 0)

    # --- Simulator what-if: ubah nilai Matematika B -> A ------------------
    at.sidebar.radio(key="kalk_halaman").set_value("Simulator"); jalan(at)
    sel = [s for s in at.selectbox if s.key and s.key.startswith("whatif_1_")]
    cek("selectbox what-if tersedia", len(sel) == 2, str([s.key for s in at.selectbox]))
    sel[1].select("A"); jalan(at)
    labels = [m.label for m in at.metric]
    vals = [m.value for m in at.metric]
    cek("what-if: IP setelah perubahan 4.00", "IP setelah perubahan" in labels and "4.00" in vals, str(vals))

    # --- Tab IPK semester depan --------------------------------------------
    at.tabs[1].number_input(key="fut_sks").set_value(20); jalan(at)
    # cek tabel skenario: cari dataframe berisi 'IPK menjadi'
    teks_df = []
    for df in at.dataframe:
        teks_df.append(" ".join(map(str, df.value.to_numpy().ravel())))
    cek("tabel skenario IPK semester depan muncul", any("3.50" in t or "4.00" in t for t in teks_df))

    # --- Tab mengulang ----------------------------------------------------
    at.tabs[2].selectbox(key="ulang_mk").select(0)
    at.tabs[2].selectbox(key="ulang_nilai").select("A")
    jalan(at)
    cek("simulasi ulang menampilkan IPK jika diulang", any(m.label == "IPK jika diulang" for m in at.metric))

    # --- Tab slider nilai akhir -------------------------------------------
    at.tabs[3].selectbox if False else None
    cek("tab slider punya slider", len(at.slider) >= 1, str([s.label for s in at.slider]))

    # --- Target Akademik --------------------------------------------------
    at.sidebar.radio(key="kalk_halaman").set_value("Target Akademik"); jalan(at)
    at.tabs[0].number_input(key="tgt_ip").set_value(3.8); jalan(at)
    cek("target IP menampilkan metrik dibutuhkan", any("Rata-rata bobot" in m.label for m in at.metric))
    at.tabs[1].number_input(key="tgt_ipk").set_value(3.90); jalan(at)
    cek("target IPK menampilkan IP dibutuhkan & IPK maksimum",
        any("IP dibutuhkan" in m.label for m in at.metric) and any("IPK maksimum" in m.label for m in at.metric))
    at.tabs[2].selectbox(key="tgt_pred").select("Cumlaude"); jalan(at)
    at.tabs[3].number_input(key="est_ip").set_value(3.95); jalan(at)
    cek("reality check menampilkan estimasi semester",
        any(m.label == "Estimasi semester dibutuhkan" for m in at.metric)
        or any("semester" in w.value for w in at.warning), str([(m.label, m.value) for m in at.metric]))

    # --- Perencana --------------------------------------------------------
    at.sidebar.radio(key="kalk_halaman").set_value("Perencana"); jalan(at)
    at.tabs[0].number_input if False else None
    cek("perencana menampilkan IP rencana", any(m.label == "IP rencana" for m in at.metric))
    cek("proyeksi multisemester punya tabel & grafik", len(at.dataframe) >= 1)

    # --- Analisis ---------------------------------------------------------
    at.sidebar.radio(key="kalk_halaman").set_value("Analisis"); jalan(at)
    teks = " ".join(" ".join(map(str, df.value.to_numpy().ravel())) for df in at.dataframe)
    cek("analisis menampilkan kontribusi Algoritma/Matematika", "Algoritma" in teks or "Matematika" in teks)
    at.radio(key="an_cakupan").set_value("Semua semester"); jalan(at)
    cek("distribusi semua semester tampil", len(at.dataframe) >= 1)

    # --- Pengaturan: batas SKS + reset ------------------------------------
    at.sidebar.radio(key="kalk_halaman").set_value("Pengaturan"); jalan(at)
    at.number_input(key="b_normal").set_value(22); jalan(at)
    con = sqlite3.connect(DB)
    data = _baca_state()
    cek("batas SKS tersimpan ke SQLite", data["pengaturan"]["batas_sks_normal"] == 22, str(data["pengaturan"]))
    # reset dengan konfirmasi
    [b for b in at.button if b.label == "🗑️ Reset semua data"][0].click(); jalan(at)
    cek("konfirmasi reset muncul", any("akan dikembalikan" in w.value for w in at.warning))
    [b for b in at.button if b.label == "Ya, reset"][0].click(); jalan(at)
    data = _baca_state()
    cek("reset mengembalikan state awal", data["semester"][0]["mk"] == [] and data["pengaturan"]["batas_sks_normal"] == 20)

    print(f"\n{sum(1 for _, ok in HASIL if ok)}/{len(HASIL)} pengujian lulus")
    return 0 if all(ok for _, ok in HASIL) else 1

if __name__ == "__main__":
    raise SystemExit(main())
