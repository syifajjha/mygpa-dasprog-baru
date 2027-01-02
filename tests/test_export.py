"""Uji ekspor rekap Excel & PDF MyGPA (data valid dan data kosong)."""

from __future__ import annotations

import base64
import io
import os
import re
import sys
import zlib
from datetime import datetime

import pytest
from openpyxl import load_workbook

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import excel_export  # noqa: E402
import pdf_export  # noqa: E402


def _data_contoh():
    return {
        "profil": {"nama": "Budi", "prodi": "Teknik Informatika",
                   "target_ipk": 3.50},
        "pengaturan": {
            "skala": {"A": 4.0, "AB": 3.5, "B": 3.0, "BC": 2.5,
                      "C": 2.0, "D": 1.0, "E": 0.0},
            "ambang": {"A": 85, "AB": 80, "B": 75, "BC": 70,
                       "C": 65, "D": 50, "E": 0},
        },
        "semester": [
            {"nama": "Semester 1", "mk": [
                {"nama": "Algoritma", "sks": 3, "nilai": "A"},
                {"nama": "Matematika", "sks": 2, "nilai": "B"},
                {"nama": "Fisika", "sks": 4, "nilai": "-"},
            ]},
            {"nama": "Semester 2", "mk": [
                {"nama": "Struktur Data", "sks": 3, "nilai": "AB"},
            ]},
        ],
        "nilai_akhir": {},
    }


def _teks_pdf(pdf_bytes: bytes) -> str:
    """Mengambil teks dari PDF ReportLab (ASCII85 + Flate) tanpa dependensi."""
    potongan = []
    for m in re.finditer(rb"stream\r?\n(.*?)endstream", pdf_bytes, re.S):
        isi = m.group(1).strip()
        try:
            mentah = base64.a85decode(isi, adobe=True)
            data = zlib.decompress(mentah)
        except Exception:
            continue
        if b"Tj" not in data and b"TJ" not in data:
            continue
        for teks in re.findall(rb"\((.*?)\)\s*Tj", data, re.S):
            teks = teks.replace(b"\\(", b"(").replace(b"\\)", b")")
            teks = teks.replace(b"\\\\", b"\\")
            potongan.append(teks.decode("latin-1"))
    return "\n".join(potongan)


# ---------------------------------------------------------------------------
# EXCEL
# ---------------------------------------------------------------------------
def test_excel_valid_dan_isi_sheet_sesuai():
    d = _data_contoh()
    hasil = excel_export.build_excel_rekap(
        d["profil"], d["pengaturan"], d["semester"])
    assert hasil[:4] == b"PK\x03\x04"
    wb = load_workbook(io.BytesIO(hasil))
    assert wb.sheetnames == ["Profil", "Nilai", "Rekap"]

    profil = wb["Profil"]
    assert [c.value for c in profil[1]] == ["Nama", "Program Studi",
                                           "Target IPK"]
    assert profil["A2"].value == "Budi"
    assert profil["B2"].value == "Teknik Informatika"
    assert profil["C2"].value == pytest.approx(3.50)

    nilai = wb["Nilai"]
    assert [c.value for c in nilai[1]] == [
        "Semester", "Mata Kuliah", "SKS", "Nilai Huruf", "Bobot", "Mutu"]
    baris = [list(r) for r in nilai.iter_rows(min_row=2, values_only=True)]
    assert baris[0] == ["Semester 1", "Algoritma", 3, "A", 4, 12]
    assert baris[1] == ["Semester 1", "Matematika", 2, "B", 3, 6]
    assert baris[2][3:6] == ["-", "-", "-"]
    assert baris[3] == ["Semester 2", "Struktur Data", 3, "AB", 3.5, 10.5]

    rekap = wb["Rekap"]
    assert [c.value for c in rekap[1]] == [
        "Semester", "SKS", "IP Semester", "IPK Kumulatif"]
    r1 = list(rekap.iter_rows(min_row=2, max_row=2, values_only=True))[0]
    assert r1[0] == "Semester 1"
    assert r1[1] == pytest.approx(5)
    assert r1[2] == pytest.approx(3.6)
    assert r1[3] == pytest.approx(3.6)
    r2 = list(rekap.iter_rows(min_row=3, max_row=3, values_only=True))[0]
    assert r2[0] == "Semester 2"
    assert r2[1] == pytest.approx(3)
    assert r2[2] == pytest.approx(3.5)
    # IPK kumulatif 2 semester = 28.5 / 8 = 3.5625 -> 3.56 (2 desimal)
    assert r2[3] == pytest.approx(3.56)


def test_excel_header_tebal_dan_lebar_kolom():
    d = _data_contoh()
    wb = load_workbook(io.BytesIO(excel_export.build_excel_rekap(
        d["profil"], d["pengaturan"], d["semester"])))
    for ws in wb:
        for sel in ws[1]:
            assert sel.font.bold is True
        for kolom in ws.column_dimensions:
            assert ws.column_dimensions[kolom].width >= 10


def test_excel_pembulatan_mengikuti_pengaturan():
    d = _data_contoh()
    pengaturan = dict(d["pengaturan"], pembulatan=1)
    wb = load_workbook(io.BytesIO(excel_export.build_excel_rekap(
        d["profil"], pengaturan, d["semester"])))
    rekap = wb["Rekap"]
    r1 = list(rekap.iter_rows(min_row=2, max_row=2, values_only=True))[0]
    # IP semester 1 = 3.6; IPK semester 2 = 28.5/8 = 3.5625 -> 3.6 (1 desimal)
    assert r1[2] == pytest.approx(3.6)
    r2 = list(rekap.iter_rows(min_row=3, max_row=3, values_only=True))[0]
    assert r2[3] == pytest.approx(3.6)

    # Pembulatan default 2 desimal -> 3.56
    wb2 = load_workbook(io.BytesIO(excel_export.build_excel_rekap(
        d["profil"], d["pengaturan"], d["semester"])))
    r2_default = list(wb2["Rekap"].iter_rows(
        min_row=3, max_row=3, values_only=True))[0]
    assert r2_default[3] == pytest.approx(3.56)


def test_excel_data_kosong_tidak_error():
    hasil = excel_export.build_excel_rekap({}, {}, [])
    assert hasil[:4] == b"PK\x03\x04"
    wb = load_workbook(io.BytesIO(hasil))
    assert wb.sheetnames == ["Profil", "Nilai", "Rekap"]
    for ws in wb:
        semua = " ".join(str(c) for r in ws.iter_rows(values_only=True)
                         for c in r if c is not None)
        assert "Belum ada data" in semua

    hasil2 = excel_export.build_excel_rekap(None, None, None)
    assert hasil2[:4] == b"PK\x03\x04"


# ---------------------------------------------------------------------------
# PDF
# ---------------------------------------------------------------------------
def test_pdf_rekap_berjudul_dan_berisi_data():
    d = _data_contoh()
    hasil = pdf_export.build_laporan_pdf(
        d["profil"], d["pengaturan"], d["semester"], d["nilai_akhir"])
    assert hasil[:4] == b"%PDF"
    assert len(hasil) > 1000

    # A4 (595 x 842 pt) ada di MediaBox
    assert re.search(rb"/MediaBox\s*\[\s*0\s+0\s+595", hasil)

    teks = _teks_pdf(hasil)
    assert "Rekap Akademik My GPA" in teks
    assert "Budi" in teks
    assert "Teknik Informatika" in teks
    assert "Tanggal cetak" in teks
    import waktu
    assert waktu.sekarang_wib().strftime("%d-%m-%Y") in teks
    assert "WIB" in teks
    assert "Semester 1" in teks and "Semester 2" in teks
    assert "Algoritma" in teks and "Struktur Data" in teks
    assert "IP Semester" in teks and "Rekap per semester" in teks
    assert "3.60" in teks  # IP Semester 1
    assert "IPK akhir" in teks
    # Teks bahasa Indonesia tidak rusak (tidak ada pengganti '?')
    assert "Dibuat oleh MyGPA" in teks


def test_pdf_data_kosong_tidak_error():
    hasil = pdf_export.build_laporan_pdf({}, {}, [], {})
    assert hasil[:4] == b"%PDF"
    teks = _teks_pdf(hasil)
    assert "Rekap Akademik My GPA" in teks
    assert "Belum ada data" in teks

    hasil2 = pdf_export.build_laporan_pdf(None, None, None, None)
    assert hasil2[:4] == b"%PDF"
    assert "Belum ada data" in _teks_pdf(hasil2)


def test_pdf_nama_karakter_khusus_dan_tanpa_rusak():
    d = _data_contoh()
    d["semester"][0]["mk"].append(
        {"nama": "Pemrograman <C++> & \"Python\" / O'Reilly ~ 100%",
         "sks": 2, "nilai": "A"})
    hasil = pdf_export.build_laporan_pdf(
        d["profil"], d["pengaturan"], d["semester"], d["nilai_akhir"])
    assert hasil[:4] == b"%PDF"
    teks = _teks_pdf(hasil)
    assert "Pemrograman <C++>" in teks
    assert "Rekap Akademik My GPA" in teks


NIM_UJI = "L300260046"


def _app_login(at, db_path):
    """Siapkan akun mahasiswa uji lalu tandai sesi sudah login."""
    import auth
    import db as _db

    os.environ["MYGPA_DB"] = str(db_path)
    if "db" in sys.modules:
        from pathlib import Path as _Path
        sys.modules["db"].DB_PATH = _Path(db_path)
        sys.modules["db"].atur_db_aktif(None)
    store = auth.SQLiteAuthStore(db_path)
    auth.siapkan_tabel(store)
    if not store.ambil_akun("Mahasiswa", NIM_UJI):
        auth.buat_akun("Mahasiswa", NIM_UJI, "Budi", "rahasia123",
                       store=store)
    at.session_state["auth_pengguna"] = {
        "id": NIM_UJI, "nama": "Budi", "peran": "Mahasiswa"}
    return _db.path_data_akun("Mahasiswa", NIM_UJI)


def test_app_tidak_menampilkan_header_dihapus():
    """Teks header lama & bagian Ringkasan di Profil tidak muncul di UI."""
    import tempfile
    from pathlib import Path as _Path
    db_path = os.path.join(tempfile.mkdtemp(), "uji.db")
    os.environ["MYGPA_DB"] = db_path
    if "db" in sys.modules:
        sys.modules["db"].DB_PATH = _Path(db_path)
    from streamlit.testing.v1 import AppTest

    teks_terlarang = [
        "Kalkulator IP & IPK — data tersimpan otomatis di SQLite.",
        "data tersimpan otomatis di SQLite",
    ]

    for tombol in ("nav_beranda", "nav_dashboard", "nav_profil",
                   "nav_ip-semester", "nav_ipk-kumulatif",
                   "nav_nilai-akhir", "nav_pengaturan", "nav_data"):
        at = AppTest.from_file(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app.py"), default_timeout=30)
        _app_login(at, db_path)
        at.run()
        if tombol != "nav_beranda":
            at.sidebar.button(key=tombol).click().run()
        assert not at.exception, at.exception
        semua = []
        for jenis in ("title", "header", "subheader", "markdown", "caption",
                      "info", "text"):
            try:
                semua.extend(str(getattr(e, "value", ""))
                             for e in at.get(jenis))
            except Exception:
                pass
        gabung = "\n".join(semua)
        for terlarang in teks_terlarang:
            assert terlarang not in gabung
        if tombol == "nav_profil":
            assert "Ringkasan" not in gabung
            assert [t.value for t in at.title] == ["👤 Profil"]
        else:
            assert "🎓 MyGPA" not in [t.value for t in at.title]
        # Banner tetap ada di atas (elemen gambar header)
        assert not at.exception


def _jalankan_halaman_data(db_path):
    """Buka app (sudah login) lalu berpindah ke menu Data."""
    import db as _db
    from pathlib import Path as _Path
    os.environ["MYGPA_DB"] = db_path
    if "db" in sys.modules:
        sys.modules["db"].DB_PATH = _Path(db_path)
        sys.modules["db"].atur_db_aktif(None)
    from streamlit.testing.v1 import AppTest

    app_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "app.py")
    at = AppTest.from_file(app_path, default_timeout=30)
    db_akun = _app_login(at, db_path)
    at.run()
    # Pindahkan data yang sudah disiapkan di db_path ke database akun.
    _salin_isian_ke_akun(_Path(db_path), db_akun)
    at.run()
    at.sidebar.button(key="nav_data").click().run()
    assert not at.exception, at.exception
    return at


def _salin_isian_ke_akun(sumber, tujuan):
    """Menyalin profil/semester yang disiapkan uji ke database akun."""
    import sqlite3
    import db as _db
    _db.siapkan_database(tujuan)
    _db.siapkan_tabel_studi(tujuan)
    _db.siapkan_tabel_rencana(tujuan)
    _db.siapkan_tabel_batas_sks(tujuan)
    _db.siapkan_kolom_target(tujuan)
    _db.siapkan_kolom_syarat_lulus(tujuan)
    _db.siapkan_tabel_checklist(tujuan)
    _db.siapkan_tabel_tugas_akhir(tujuan)
    if not str(sumber) or not os.path.exists(str(sumber)):
        return
    conn = sqlite3.connect(str(sumber))
    conn.row_factory = sqlite3.Row
    try:
        tabel = {r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'")}
        if "profil" not in tabel:
            return
        row = conn.execute("SELECT * FROM profil WHERE id = 1").fetchone()
        if row and (str(row["nama"] or "").strip()
                    or str(row["prodi"] or "").strip()):
            _db.simpan_profil(row["nama"], row["prodi"],
                              float(row["target_ipk"] or 3.5),
                              fakultas=(row["fakultas"]
                                        if "fakultas" in row.keys() else ""),
                              db_path=tujuan)
        if "semester" not in tabel or "mata_kuliah" not in tabel:
            return
        for sem in conn.execute(
                "SELECT id, nama, jenis FROM semester ORDER BY urutan, id"
        ).fetchall():
            sem_id = None
            for s in _db.ambil_semester(tujuan):
                if s["nama"] == sem["nama"]:
                    sem_id = s["id"]
                    break
            if sem_id is None:
                sem_id = _db.tambah_semester(
                    sem["nama"], db_path=tujuan,
                    jenis=(sem["jenis"] if "jenis" in sem.keys() else "biasa"))
            for mk in conn.execute(
                    "SELECT nama, sks, nilai FROM mata_kuliah "
                    "WHERE semester_id = ?", (sem["id"],)).fetchall():
                _db.tambah_mata_kuliah(sem_id, mk["nama"], mk["sks"],
                                       mk["nilai"], db_path=tujuan)
    finally:
        conn.close()


def _gabung_teks_halaman(at):
    potongan = []
    for jenis in ("title", "header", "subheader", "markdown", "caption",
                  "info", "warning", "success", "text"):
        try:
            for e in at.get(jenis):
                nilai = str(getattr(e, "value", ""))
                # Lewati blok CSS (memang berisi kurung kurawal) agar
                # pemeriksaan "tanpa JSON" hanya menilai teks yang terlihat.
                if nilai.lstrip().startswith("<style>"):
                    continue
                potongan.append(nilai)
        except Exception:
            pass
    return "\n".join(potongan)


def test_app_data_kosong_tanpa_json_dan_fitur_lama():
    """Data kosong: halaman Data tidak error, tanpa tampilan JSON."""
    import tempfile
    at = _jalankan_halaman_data(
        os.path.join(tempfile.mkdtemp(), "data_kosong.db"))

    # Pengantar baru, tanpa kalimat tentang file cadangan JSON.
    caption = [c.value for c in at.caption]
    assert any(c == "Unduh rekap akademikmu dalam format PDF atau Excel."
               for c in caption)
    assert all("cadangan JSON" not in c and "pulihkan" not in c
               for c in caption)

    # Hanya dua tombol unduh PDF & Excel.
    unduhan = at.get("download_button")
    label = [d.proto.label for d in unduhan]
    assert len(label) == 2
    assert any("Excel" in x for x in label)
    assert any("PDF" in x for x in label)
    assert all("JSON" not in x and "CSV" not in x for x in label)

    # Tidak ada elemen JSON, uploader JSON, atau bagian impor.
    assert len(at.get("json")) == 0
    assert len(at.get("file_uploader")) == 0
    assert len(at.get("code")) == 0
    teks = _gabung_teks_halaman(at)
    for terlarang in ("Impor data", "impor_json", "mygpa_data.json",
                      '"aplikasi"', '"versi"', "Cadangkan seluruh data"):
        assert terlarang not in teks
    assert "{" not in teks

    # Expander tetap sama judulnya, berisi tampilan awam.
    assert any(e.label == "Lihat isi data saya" for e in at.expander)
    markdown = "\n".join(str(m.value) for m in at.markdown)
    assert "Nama:" in markdown and "Belum diisi" in markdown
    assert "Fakultas:" in markdown and "Program Studi:" in markdown
    assert "Target IPK:" in markdown

    # Tiga metrik ringkasan akademik.
    metrik = {m.label: m.value for m in at.metric}
    assert set(metrik) == {"IPK", "Total SKS", "Jumlah semester"}
    assert metrik["IPK"] == "-"
    assert metrik["Total SKS"] == "0"

    # Pesan ramah data kosong.
    assert any("Belum ada data nilai. Mulai dari menu IP Semester."
               in i.value for i in at.info)

    # Tabel skala nilai dua kolom (Nilai, Bobot).
    skala_tabel = [d.value for d in at.dataframe]
    assert any(list(df.columns) == ["Nilai", "Bobot"]
               and len(df) == 7 for df in skala_tabel)
    assert "Pembulatan angka:" in markdown and "Batas SKS" in markdown

    # Fitur reset data tetap ada.
    assert any("Kosongkan data" in s.value for s in at.subheader)
    assert any("Reset semua data" in b.label for b in at.button)


def test_app_data_terisi_tanpa_json():
    """Data terisi: tabel per semester, metrik, dan pengaturan tampil benar."""
    import tempfile
    db_path = os.path.join(tempfile.mkdtemp(), "data_isi.db")
    sys.path.insert(0, os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))))
    import db

    os.environ["MYGPA_DB"] = db_path
    if "db" in sys.modules:
        from pathlib import Path
        sys.modules["db"].DB_PATH = Path(db_path)
    db.siapkan_database(db_path)
    db.siapkan_tabel_studi(db_path)
    db.siapkan_tabel_rencana(db_path)
    db.siapkan_tabel_batas_sks(db_path)
    db.siapkan_kolom_target(db_path)
    db.siapkan_kolom_syarat_lulus(db_path)
    db.siapkan_tabel_checklist(db_path)
    db.siapkan_tabel_tugas_akhir(db_path)
    db.simpan_profil("Budi", "S1 - Teknik Informatika", 3.5,
                     fakultas="Fakultas Komunikasi dan Informatika",
                     db_path=db_path)
    sid = db.ambil_semester(db_path)[0]["id"]
    db.tambah_mata_kuliah(sid, "Algoritma", 3, "A", db_path=db_path)
    db.tambah_mata_kuliah(sid, "Matematika", 2, "B", db_path=db_path)

    at = _jalankan_halaman_data(db_path)

    assert len(at.get("json")) == 0
    assert len(at.get("file_uploader")) == 0
    teks = _gabung_teks_halaman(at)
    assert "{" not in teks and "\"aplikasi\"" not in teks

    metrik = {m.label: m.value for m in at.metric}
    assert metrik["IPK"] == "3.60"
    assert metrik["Total SKS"] == "5"
    assert metrik["Jumlah semester"] == "1"

    markdown = "\n".join(str(m.value) for m in at.markdown)
    assert "Budi" in markdown
    assert "Fakultas Komunikasi dan Informatika" in markdown
    assert "S1 - Teknik Informatika" in markdown
    assert "3.50" in markdown
    assert "Belum diisi" not in markdown

    # Expander semester dengan IP semester di judul dan tabel mata kuliah.
    assert any(e.label == "Semester 1 — IP Semester: 3.60"
               for e in at.expander)
    tabel = [d.value for d in at.dataframe]
    mk_tabel = [df for df in tabel if list(df.columns) == [
        "Mata Kuliah", "SKS", "Nilai"]]
    assert len(mk_tabel) == 1
    assert list(mk_tabel[0]["Mata Kuliah"]) == ["Algoritma", "Matematika"]
    assert list(mk_tabel[0]["SKS"]) == [3, 2]
    assert list(mk_tabel[0]["Nilai"]) == ["A", "B"]

    # Pengaturan: skala dua kolom & batas berlabel bahasa awam.
    assert any(list(df.columns) == ["Nilai", "Bobot"] for df in tabel)
    assert "Pembulatan angka:" in markdown
    assert "Batas SKS maksimum per semester:" in markdown
    for kunci_teknis in ("aplikasi", "versi", "skala_json", "ambang_json"):
        assert kunci_teknis not in teks
        assert kunci_teknis not in markdown
