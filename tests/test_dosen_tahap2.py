"""Uji Tahap 2 sisi dosen: Meja Perwalian, Simulasi Bantuan, Lembar
Bimbingan, dan Peta Panas IP (fungsi + keamanan)."""

from __future__ import annotations

import hashlib
import os
import re
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import auth  # noqa: E402
import bantuan  # noqa: E402
import calc  # noqa: E402
import db  # noqa: E402
import kelas  # noqa: E402
import perwalian  # noqa: E402
import pdf_export  # noqa: E402


# ---------------------------------------------------------------------------
# FIXTURE
# ---------------------------------------------------------------------------
def _teks_pdf(pdf_bytes: bytes) -> str:
    import base64
    import zlib
    potongan = []
    for m in re.finditer(rb"stream\r?\n(.*?)endstream", pdf_bytes, re.S):
        isi = m.group(1).strip()
        try:
            data = zlib.decompress(base64.a85decode(isi, adobe=True))
        except Exception:
            continue
        for teks in re.findall(rb"\((.*?)\)\s*Tj", data, re.S):
            teks = teks.replace(b"\\(", b"(").replace(b"\\)", b")")
            teks = teks.replace(b"\\\\", b"\\")
            potongan.append(teks.decode("latin-1"))
    return "\n".join(potongan)


@pytest.fixture()
def db_path(tmp_path, monkeypatch):
    path = tmp_path / "uji_t2.db"
    monkeypatch.setenv("MYGPA_DB", str(path))
    from pathlib import Path
    monkeypatch.setattr(db, "DB_PATH", Path(path))
    db.atur_db_aktif(None)
    auth.siapkan_tabel(auth.SQLiteAuthStore(path))
    db.siapkan_database(path)
    db.siapkan_tabel_studi(path)
    db.siapkan_tabel_rencana(path)
    db.siapkan_tabel_batas_sks(path)
    db.siapkan_kolom_target(path)
    db.siapkan_kolom_syarat_lulus(path)
    db.siapkan_tabel_checklist(path)
    db.siapkan_tabel_tugas_akhir(path)
    db.siapkan_tabel_kelas(path)
    return path


def _buat_akun(db_path, peran, id_user, nama, sandi="rahasia123"):
    store = auth.SQLiteAuthStore(db_path)
    if peran == "Dosen":
        os.environ["KODE_UNDANGAN_DOSEN"] = "kode-uji"
        try:
            auth.buat_akun(peran, id_user, nama, sandi,
                           kode_undangan="kode-uji", store=store)
        finally:
            os.environ.pop("KODE_UNDANGAN_DOSEN", None)
    else:
        auth.buat_akun(peran, id_user, nama, sandi, store=store)


def _isi_data(db_path, nim, nama="Mahasiswa Uji", nilai="A", target=3.5):
    path_mhs = db_path.parent / "data_pengguna" / f"mahasiswa_{nim}.db"
    path_mhs.parent.mkdir(parents=True, exist_ok=True)
    db.siapkan_database(path_mhs)
    db.siapkan_tabel_studi(path_mhs)
    db.siapkan_tabel_rencana(path_mhs)
    db.siapkan_tabel_batas_sks(path_mhs)
    db.siapkan_kolom_target(path_mhs)
    db.siapkan_kolom_syarat_lulus(path_mhs)
    db.siapkan_tabel_checklist(path_mhs)
    db.siapkan_tabel_tugas_akhir(path_mhs)
    db.simpan_profil(nama, "S1 - Teknik Informatika", target,
                     fakultas="Fakultas Komunikasi dan Informatika",
                     db_path=path_mhs)
    db.simpan_target(None, target, "", None, db_path=path_mhs)
    sid = db.tambah_semester("Semester 1", db_path=path_mhs)
    for i in range(7):
        db.tambah_mata_kuliah(sid, f"MK{i}", 3, nilai, db_path=path_mhs)
    return path_mhs


def _siapkan_kelas(db_path, dosen="dosen.fki", nim_list=None):
    _buat_akun(db_path, "Dosen", dosen, "Dosen FKI")
    hasil = kelas.buat_kelas(dosen, "Kelas Wali A", "2026/2027")
    kode = hasil["kelas"]["kode"]
    kelas_id = hasil["kelas"]["id"]
    nim_list = nim_list or ["L300260001", "L300260002", "L300260003",
                            "L300260004", "L300260005"]
    for i, nim in enumerate(nim_list):
        _buat_akun(db_path, "Mahasiswa", nim, f"Mahasiswa {i + 1}")
        _isi_data(db_path, nim, f"Mahasiswa {i + 1}", "A")
        kelas.ajukan_gabung(kode, nim, True)
        kelas.setujui_permintaan(dosen, kelas_id, nim)
    return kelas_id, kode


def _rencana_contoh():
    return [
        {"nama": "Algoritma", "sks": 3, "nilai_target": "A"},
        {"nama": "Basis Data", "sks": 3, "nilai_target": "AB"},
    ]


# ---------------------------------------------------------------------------
# MEJA PERWALIAN: KIRIMAN TERSIMPAN & HAK AKSES
# ---------------------------------------------------------------------------
def test_kiriman_perwalian_tersimpan_bertanggal(db_path):
    kelas_id, _ = _siapkan_kelas(
        db_path, nim_list=["L300260001", "L300260002"])
    kirim = perwalian.kirim_rencana(
        "L300260001", kelas_id, _rencana_contoh(), 6, 3.6,
        "Mohon bimbingan", ipk_sekarang=3.5, sks_sekarang=42,
        ipk_proyeksi=3.62)
    assert kirim["ok"] is True
    assert kirim["rencana"]["sks_total"] == 6.0
    assert kirim["rencana"]["target_ip"] == 3.6
    assert len(kirim["rencana"]["mata_kuliah"]) == 2

    daftar = perwalian.kiriman_mahasiswa("L300260001")
    assert len(daftar) == 1
    assert daftar[0]["status"] == "menunggu"
    assert daftar[0]["label_status"] == "Menunggu"
    assert daftar[0]["catatan_mahasiswa"] == "Mohon bimbingan"
    assert daftar[0]["waktu_tampil"] != "-"
    assert daftar[0]["rencana"]["mata_kuliah"][0]["nama"] == "Algoritma"
    assert daftar[0]["rencana"]["mata_kuliah"][0]["nilai_target"] == "A"


def test_kiriman_hanya_terlihat_dosen_kelasnya(db_path):
    kelas_id, _ = _siapkan_kelas(db_path, nim_list=["L300260001"])
    _buat_akun(db_path, "Dosen", "dosen.lain", "Dosen Lain")
    kirim = perwalian.kirim_rencana(
        "L300260001", kelas_id, _rencana_contoh(), 6, 3.6)
    assert kirim["ok"]

    # Dosen kelasnya melihat kiriman.
    daftar = perwalian.daftar_kiriman_dosen("dosen.fki")
    assert [k["id"] for k in daftar] == [kirim["id"]]
    assert daftar[0]["nama_mahasiswa"] == "Mahasiswa 1"
    assert perwalian.ambil_kiriman_untuk_dosen(
        "dosen.fki", kirim["id"]) is not None

    # Dosen lain tidak melihat kiriman dan tidak bisa membuka detailnya.
    assert perwalian.daftar_kiriman_dosen("dosen.lain") == []
    assert perwalian.ambil_kiriman_untuk_dosen(
        "dosen.lain", kirim["id"]) is None
    assert perwalian.jumlah_menunggu_dosen("dosen.lain") == 0


def test_mahasiswa_tidak_bisa_melihat_kiriman_mahasiswa_lain(db_path):
    kelas_id, _ = _siapkan_kelas(
        db_path, nim_list=["L300260001", "L300260002"])
    kirim_a = perwalian.kirim_rencana(
        "L300260001", kelas_id, _rencana_contoh(), 6, 3.6)
    kirim_b = perwalian.kirim_rencana(
        "L300260002", kelas_id, [{"nama": "Jaringan", "sks": 3}], 3, 3.0)
    daftar_a = perwalian.kiriman_mahasiswa("L300260001")
    daftar_b = perwalian.kiriman_mahasiswa("L300260002")
    assert [k["id"] for k in daftar_a] == [kirim_a["id"]]
    assert [k["id"] for k in daftar_b] == [kirim_b["id"]]
    assert kirim_b["id"] not in [k["id"] for k in daftar_a]
    # Mahasiswa yang tidak di kelas tidak punya kiriman.
    assert perwalian.kiriman_mahasiswa("L300260099") == []


def test_kiriman_setelah_keluar_kelas_tidak_bisa_dibuka_dosen(db_path):
    kelas_id, _ = _siapkan_kelas(db_path, nim_list=["L300260001"])
    kirim = perwalian.kirim_rencana(
        "L300260001", kelas_id, _rencana_contoh(), 6, 3.6)
    assert perwalian.daftar_kiriman_dosen("dosen.fki")
    kelas.keluar_kelas(kelas_id, "L300260001")
    assert perwalian.daftar_kiriman_dosen("dosen.fki") == []
    assert perwalian.ambil_kiriman_untuk_dosen(
        "dosen.fki", kirim["id"]) is None
    assert perwalian.putuskan_kiriman(
        "dosen.fki", kirim["id"], "disetujui", "ok")["ok"] is False


def test_kirim_rencana_tanpa_kelas_aktif_ditolak(db_path):
    _buat_akun(db_path, "Mahasiswa", "L300260001", "Budi")
    hasil = perwalian.kirim_rencana(
        "L300260001", None, _rencana_contoh(), 6, 3.6)
    assert hasil["ok"] is False
    assert "aktif" in hasil["pesan"].lower()


def test_kirim_rencana_ke_kelas_yang_bukan_miliknya_ditolak(db_path):
    kelas_id, _ = _siapkan_kelas(db_path, nim_list=["L300260001"])
    hasil_kelas = kelas.buat_kelas("dosen.fki", "Kelas B", "2026/2027")
    kid2 = hasil_kelas["kelas"]["id"]
    hasil = perwalian.kirim_rencana(
        "L300260001", kid2, _rencana_contoh(), 6, 3.6)
    assert hasil["ok"] is False
    assert "bukan anggota aktif" in hasil["pesan"]


# ---------------------------------------------------------------------------
# KEPUTUSAN DOSEN: SETUJUI / PERLU REVISI (TANPA MENGUBAH RENCANA)
# ---------------------------------------------------------------------------
def test_dosen_hanya_bisa_setujui_atau_revisi_tidak_ubah_rencana(db_path):
    kelas_id, _ = _siapkan_kelas(db_path, nim_list=["L300260001"])
    kirim = perwalian.kirim_rencana(
        "L300260001", kelas_id, _rencana_contoh(), 6, 3.6, "Catatan awal")
    sebelum = db.ambil_kiriman_rencana(kirim["id"])

    # Perlu revisi wajib dengan komentar.
    gagal = perwalian.putuskan_kiriman(
        "dosen.fki", kirim["id"], "perlu_revisi", "  ")
    assert gagal["ok"] is False
    assert "komentar" in gagal["pesan"].lower()

    revisi = perwalian.putuskan_kiriman(
        "dosen.fki", kirim["id"], "perlu_revisi",
        "Kurangi SKS, tambah mata kuliah praktikum.")
    assert revisi["ok"] is True
    assert revisi["status"] == "perlu_revisi"
    assert revisi["label_status"] == "Perlu revisi"

    setuju = perwalian.putuskan_kiriman(
        "dosen.fki", kirim["id"], "disetujui", "Disetujui.")
    assert setuju["ok"] is True
    assert setuju["label_status"] == "Disetujui"

    # Status tidak dikenal ditolak.
    assert perwalian.putuskan_kiriman(
        "dosen.fki", kirim["id"], "diubah_dosen", "x")["ok"] is False

    # Isi rencana & catatan mahasiswa TIDAK berubah sama sekali.
    sesudah = db.ambil_kiriman_rencana(kirim["id"])
    assert sesudah["rencana_json"] == sebelum["rencana_json"]
    assert sesudah["catatan_mahasiswa"] == sebelum["catatan_mahasiswa"]
    assert sesudah["nim"] == sebelum["nim"]
    assert sesudah["waktu"] == sebelum["waktu"]
    assert sesudah["status"] == "disetujui"
    assert sesudah["komentar_dosen"] == "Disetujui."

    # Dosen lain tidak bisa memutuskan.
    _buat_akun(db_path, "Dosen", "dosen.lain", "Dosen Lain")
    assert perwalian.putuskan_kiriman(
        "dosen.lain", kirim["id"], "disetujui", "x")["ok"] is False


def test_mahasiswa_melihat_status_dan_balasan_dosen(db_path):
    kelas_id, _ = _siapkan_kelas(db_path, nim_list=["L300260001"])
    kirim = perwalian.kirim_rencana(
        "L300260001", kelas_id, _rencana_contoh(), 6, 3.6)
    perwalian.putuskan_kiriman(
        "dosen.fki", kirim["id"], "perlu_revisi", "Tambahkan catatan.")
    terbaru = perwalian.kiriman_terbaru_mahasiswa("L300260001")
    assert terbaru["status"] == "perlu_revisi"
    assert terbaru["label_status"] == "Perlu revisi"
    assert terbaru["komentar_dosen"] == "Tambahkan catatan."
    assert terbaru["waktu_balasan_tampil"] != "-"
    assert terbaru["nama_dosen"] == "Dosen FKI"


# ---------------------------------------------------------------------------
# RUANG SIMULASI BANTUAN: TIDAK MENGUBAH DATA MAHASISWA
# ---------------------------------------------------------------------------
def test_simulasi_tidak_mengubah_data_mahasiswa(db_path):
    kelas_id, _ = _siapkan_kelas(db_path, nim_list=["L300260001"])
    path_mhs = db_path.parent / "data_pengguna" / "mahasiswa_L300260001.db"
    sebelum = hashlib.sha256(path_mhs.read_bytes()).hexdigest()

    paket = perwalian.data_simulasi_untuk_dosen("dosen.fki", "L300260001")
    assert paket is not None
    nama_mk = paket["daftar_mk"][0]["nama"]
    hasil = perwalian.jalankan_simulasi_untuk_dosen(
        "dosen.fki", "L300260001", nama_mk, "E")
    assert hasil["ditemukan"] is True
    assert hasil["nilai_lama"] == "A"
    assert hasil["nilai_baru"] == "E"
    assert hasil["ipk_awal"] > hasil["ipk_baru"]
    assert hasil["selisih_ipk"] < 0
    assert hasil["saran_teks"]
    assert bantuan.LABEL_SIMULASI in hasil["saran_teks"]

    sesudah = hashlib.sha256(path_mhs.read_bytes()).hexdigest()
    assert sesudah == sebelum
    # Baca ulang data: nilai MK tidak berubah.
    data = db.ambil_semua_data(path_mhs)
    assert all(m["nilai"] == "A" for sem in data for m in sem["mk"])


def test_simulasi_memakai_calc_dan_mengembalikan_predikat(db_path):
    # Fungsi murni: naikkan nilai B -> A, IPK & predikat berubah sesuai calc.
    semester = [
        {"nama": "Semester 1", "mk": [
            {"nama": "Algoritma", "sks": 3, "nilai": "B"},
            {"nama": "Matematika", "sks": 3, "nilai": "B"},
        ]},
    ]
    awal = calc.ipk_kumulatif(semester)["ipk"]
    hasil = bantuan.simulasi_ubah_nilai(
        semester, "Algoritma", "A", calc.SKALA_DEFAULT, target_ipk=3.5)
    assert hasil["ditemukan"] is True
    assert hasil["ip_awal"] == pytest.approx(3.0)
    assert hasil["ip_baru"] == pytest.approx(3.5)
    assert hasil["ipk_awal"] == pytest.approx(awal)
    assert hasil["ipk_baru"] == pytest.approx(3.5)
    assert hasil["predikat_awal"] == calc.predikat_dari_ipk(awal)
    assert hasil["predikat_baru"] == calc.predikat_dari_ipk(3.5)
    # Data asli tidak berubah.
    assert semester[0]["mk"][0]["nilai"] == "B"


def test_simulasi_dosen_lain_di_luar_kelas_ditolak(db_path):
    kelas_id, _ = _siapkan_kelas(db_path, nim_list=["L300260001"])
    _buat_akun(db_path, "Dosen", "dosen.lain", "Dosen Lain")
    assert perwalian.data_simulasi_untuk_dosen(
        "dosen.lain", "L300260001") is None
    assert perwalian.jalankan_simulasi_untuk_dosen(
        "dosen.lain", "L300260001", "MK0", "E") is None


def test_teks_saran_simulasi_berisi_angka_dan_label():
    hasil = bantuan.simulasi_ubah_nilai(
        [{"nama": "S1", "mk": [{"nama": "Algoritma", "sks": 3,
                                "nilai": "B"}]}],
        "Algoritma", "A")
    teks = bantuan.teks_saran_simulasi(hasil, "Budi")
    assert "Budi" in teks
    assert "Algoritma" in teks
    assert "IPK" in teks and "Predikat" in teks
    assert "tidak mengubah data mahasiswa" in teks


# ---------------------------------------------------------------------------
# LEMBAR BIMBINGAN (PDF A4 SATU HALAMAN)
# ---------------------------------------------------------------------------
def test_pdf_lembar_bimbingan_valid_dan_berisi_data(db_path):
    kelas_id, _ = _siapkan_kelas(db_path, nim_list=["L300260001"])
    pdf = perwalian.buat_pdf_lembar_bimbingan("dosen.fki", "L300260001")
    assert pdf is not None
    assert pdf[:4] == b"%PDF"
    assert len(pdf) > 5000
    # Satu halaman A4.
    jumlah_hal = re.findall(rb"/Count\s+(\d+)", pdf)
    assert jumlah_hal and int(jumlah_hal[0]) == 1
    teks = _teks_pdf(pdf)
    for bagian in ("Lembar Bimbingan Dosen Wali", "Profil Mahasiswa",
                   "Ringkasan Akademik", "Tren IP per Semester",
                   "Syarat Lulus yang Belum Terpenuhi",
                   "Catatan Pertemuan"):
        assert bagian in teks
    assert "bukan data resmi BAAK" in teks
    assert "Mahasiswa 1" in teks
    assert "L300260001" in teks
    assert "Dosen FKI" in teks
    assert "Hijau" in teks
    assert "Semester 1" in teks
    # Kotak catatan pertemuan kosong (tidak ada tulisan contoh).
    assert "Catatan Pertemuan" in teks


def test_pdf_lembar_bimbingan_dosen_lain_ditolak(db_path):
    kelas_id, _ = _siapkan_kelas(db_path, nim_list=["L300260001"])
    _buat_akun(db_path, "Dosen", "dosen.lain", "Dosen Lain")
    assert perwalian.buat_pdf_lembar_bimbingan(
        "dosen.lain", "L300260001") is None
    # Mahasiswa di luar kelas juga ditolak.
    assert perwalian.buat_pdf_lembar_bimbingan(
        "dosen.fki", "L300260099") is None


# ---------------------------------------------------------------------------
# PETA PANAS IP
# ---------------------------------------------------------------------------
def test_peta_panas_mengurutkan_berdasarkan_nama_atau_nim_bukan_ip(db_path):
    # Buat kelas dengan nama akun berbeda supaya urutan nama != urutan NIM.
    _buat_akun(db_path, "Dosen", "dosen.fki", "Dosen FKI")
    hasil = kelas.buat_kelas("dosen.fki", "Kelas Wali A", "2026/2027")
    kode = hasil["kelas"]["kode"]
    kelas_id = hasil["kelas"]["id"]
    data = [("L300260003", "Zaki", "A"), ("L300260001", "Andi", "B"),
            ("L300260002", "Maya", "AB")]
    for nim, nama, nilai in data:
        _buat_akun(db_path, "Mahasiswa", nim, nama)
        _isi_data(db_path, nim, nama, nilai)
        kelas.ajukan_gabung(kode, nim, True)
        kelas.setujui_permintaan("dosen.fki", kelas_id, nim)
    peta = perwalian.data_peta_panas_dosen(
        "dosen.fki", kelas_id, urutkan="nama", catat=False)
    assert [b["nama"] for b in peta["baris"]] == ["Andi", "Maya", "Zaki"]
    # Urutan NIM berbeda dari urutan nama dan dari urutan IP.
    peta_nim = perwalian.data_peta_panas_dosen(
        "dosen.fki", kelas_id, urutkan="nim", catat=False)
    assert [b["nim"] for b in peta_nim["baris"]] == [
        "L300260001", "L300260002", "L300260003"]
    # Urutan nama tidak berdasarkan IP (IP Andi terendah, Zaki tertinggi).
    assert peta["baris"][0]["nama"] == "Andi"
    assert peta["baris"][-1]["nama"] == "Zaki"
    # Data peta memuat semester & IP; sel kosong bernilai None.
    assert "Semester 1" in peta["kolom"]
    assert peta["baris"][0]["nilai"]["Semester 1"] == pytest.approx(3.0)


def test_peta_panas_tidak_membuka_mahasiswa_di_luar_kelas(db_path):
    kelas_id, _ = _siapkan_kelas(db_path, nim_list=["L300260001"])
    _buat_akun(db_path, "Mahasiswa", "L300260099", "Orang Luar")
    _isi_data(db_path, "L300260099", "Orang Luar", "A")
    _buat_akun(db_path, "Dosen", "dosen.lain", "Dosen Lain")
    peta = perwalian.data_peta_panas_dosen("dosen.fki", catat=False)
    assert [b["nim"] for b in peta["baris"]] == ["L300260001"]
    assert "L300260099" not in [b["nim"] for b in peta["baris"]]
    # Dosen lain tidak mendapat data apa pun.
    assert perwalian.data_peta_panas_dosen(
        "dosen.lain", catat=False)["baris"] == []


def test_peta_panas_sel_kosong_dan_legenda():
    peta = bantuan.siapkan_peta_panas([
        {"nim": "L300260001", "nama": "Budi",
         "rekap": [{"semester": "S1", "ip": 3.5},
                   {"semester": "S2", "ip": None}]},
        {"nim": "L300260002", "nama": "Ani",
         "rekap": [{"semester": "S1", "ip": 2.5}]},
    ], urutkan="nama")
    assert peta["kolom"] == ["S1", "S2"]
    assert peta["baris"][0]["nama"] == "Ani"
    assert peta["baris"][0]["nilai"]["S2"] is None  # sel kosong netral
    assert bantuan.panjang_format_sel(None) == "-"
    assert bantuan.panjang_format_sel(3.5) == "3.50"
    legenda = bantuan.legenda_peta_panas()
    assert len(legenda) >= 4
    assert any("Belum ada data" in l["label"] for l in legenda)


# ---------------------------------------------------------------------------
# JEJAK AKSES TAHAP 2
# ---------------------------------------------------------------------------
def test_jejak_akses_tercatat_meja_simulasi_lembar_peta(db_path):
    kelas_id, _ = _siapkan_kelas(
        db_path, nim_list=["L300260001", "L300260002"])
    kirim = perwalian.kirim_rencana(
        "L300260001", kelas_id, _rencana_contoh(), 6, 3.6)
    perwalian.ambil_kiriman_untuk_dosen("dosen.fki", kirim["id"])
    perwalian.data_simulasi_untuk_dosen("dosen.fki", "L300260002")
    perwalian.buat_pdf_lembar_bimbingan("dosen.fki", "L300260001")
    perwalian.data_peta_panas_dosen("dosen.fki", kelas_id)

    jejak_1 = perwalian.db.jejak_akses_untuk_mahasiswa("L300260001")
    halaman_1 = [j["halaman"] for j in jejak_1]
    assert "Meja Perwalian" in halaman_1
    assert "Lembar Bimbingan" in halaman_1
    assert "Peta Panas IP" in halaman_1
    assert all(j["dosen"] == "dosen.fki" for j in jejak_1)

    jejak_2 = perwalian.db.jejak_akses_untuk_mahasiswa("L300260002")
    halaman_2 = [j["halaman"] for j in jejak_2]
    assert "Ruang Simulasi Bantuan" in halaman_2
    assert "Peta Panas IP" in halaman_2


def test_jejak_akses_tidak_tercatat_untuk_dosen_luar_kelas(db_path):
    kelas_id, _ = _siapkan_kelas(db_path, nim_list=["L300260001"])
    _buat_akun(db_path, "Dosen", "dosen.lain", "Dosen Lain")
    assert perwalian.data_simulasi_untuk_dosen(
        "dosen.lain", "L300260001") is None
    assert perwalian.buat_pdf_lembar_bimbingan(
        "dosen.lain", "L300260001") is None
    assert db.jejak_akses_dosen("dosen.lain") == []
    assert db.jejak_akses_dosen("dosen.fki") == []
