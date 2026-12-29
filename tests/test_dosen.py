"""Uji fitur sisi dosen Tahap 1: lampu, hak akses, kelas, persetujuan, jejak."""

from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import auth  # noqa: E402
import calc  # noqa: E402
import db  # noqa: E402
import kelas  # noqa: E402
import lampu  # noqa: E402


# ---------------------------------------------------------------------------
# FIXTURE DATABASE TERISOLASI
# ---------------------------------------------------------------------------
@pytest.fixture()
def db_path(tmp_path, monkeypatch):
    path = tmp_path / "uji_dosen.db"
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


def _buat_akun(store_path, peran, id_user, nama, sandi="rahasia123"):
    store = auth.SQLiteAuthStore(store_path)
    if peran == "Dosen":
        os.environ["KODE_UNDANGAN_DOSEN"] = "kode-uji"
        try:
            auth.buat_akun(peran, id_user, nama, sandi,
                           kode_undangan="kode-uji", store=store)
        finally:
            os.environ.pop("KODE_UNDANGAN_DOSEN", None)
    else:
        auth.buat_akun(peran, id_user, nama, sandi, store=store)


def _isi_data_mahasiswa(db_path, nim, nama="Mahasiswa Uji",
                        nilai_per_semester=None, target=3.5):
    """Membuat database akademik mahasiswa + isi nilai (format sama app.py)."""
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
    for nomor, daftar in enumerate(nilai_per_semester or [], start=1):
        sid = db.tambah_semester(f"Semester {nomor}", db_path=path_mhs)
        for kode_mk, sks, nilai in daftar:
            db.tambah_mata_kuliah(sid, kode_mk, sks, nilai, db_path=path_mhs)
    return path_mhs


def _semester_aman():
    return [
        [("Algoritma", 3, "A"), ("Matematika", 3, "A"), ("Fisika", 3, "A"),
         ("Inggris", 3, "A"), ("Struktur Data", 3, "A"),
         ("Basis Data", 3, "A"), ("Jaringan", 3, "A")],
    ]


def _semester_turun_3():
    return [
        [("A1", 3, "A"), ("A2", 3, "A"), ("A3", 3, "A"), ("A4", 3, "A"),
         ("A5", 3, "A"), ("A6", 3, "A"), ("A7", 3, "A")],
        [("B1", 3, "A"), ("B2", 3, "A"), ("B3", 3, "A"), ("B4", 3, "AB"),
         ("B5", 3, "AB"), ("B6", 3, "AB"), ("B7", 3, "AB")],
        [("C1", 3, "AB"), ("C2", 3, "AB"), ("C3", 3, "B"), ("C4", 3, "AB"),
         ("C5", 3, "B"), ("C6", 3, "B"), ("C7", 3, "AB")],
        [("D1", 3, "B"), ("D2", 3, "BC"), ("D3", 3, "B"), ("D4", 3, "BC"),
         ("D5", 3, "BC"), ("D6", 3, "B"), ("D7", 3, "BC")],
    ]


def _semester_ipk_rendah():
    return [
        [("A1", 3, "C"), ("A2", 3, "D"), ("A3", 3, "D"), ("A4", 3, "E"),
         ("A5", 3, "C"), ("A6", 3, "D"), ("A7", 3, "D")],
    ]


def _semester_ipk_kuning():
    return [
        [("A1", 3, "B"), ("A2", 3, "BC"), ("A3", 3, "C"), ("A4", 3, "B"),
         ("A5", 3, "BC"), ("A6", 3, "C"), ("A7", 3, "B")],
    ]


def _semester_aman_target_tinggi():
    return [
        [("A1", 3, "A"), ("A2", 3, "AB"), ("A3", 3, "AB"), ("A4", 3, "A"),
         ("A5", 3, "B"), ("A6", 3, "B"), ("A7", 3, "AB")],
    ]


def _kelas_dengan_anggota(db_path, dosen="dosen.fki", nim_list=None):
    hasil = kelas.buat_kelas(dosen, "Kelas Wali A", "2026/2027")
    kode = hasil["kelas"]["kode"]
    kelas_id = hasil["kelas"]["id"]
    nim_list = nim_list or ["L300260001", "L300260002", "L300260003",
                            "L300260004", "L300260005"]
    for i, nim in enumerate(nim_list):
        _buat_akun(db_path, "Mahasiswa", nim, f"Mahasiswa {i + 1}")
        _isi_data_mahasiswa(db_path, nim, f"Mahasiswa {i + 1}",
                            _semester_aman())
        kelas.ajukan_gabung(kode, nim, True)
        kelas.setujui_permintaan(dosen, kelas_id, nim)
    return kelas_id, kode


# ---------------------------------------------------------------------------
# ATURAN LAMPU LALU LINTAS (FUNGSI MURNI)
# ---------------------------------------------------------------------------
def test_lampu_hijau_kuning_merah_dan_alasan():
    # Hijau: IPK aman, IP stabil.
    # Satu semester 21 SKS supaya rencana SKS terpenuhi (tidak tertinggal).
    def _satu_semester(nilai_mk: str) -> list[dict]:
        return [{"nama": f"S1", "mk": [
            {"nama": f"MK{i}", "sks": 3, "nilai": nilai_mk}
            for i in range(1, 8)]}]

    hijau = lampu.hitung_lampu(_satu_semester("A"), target_ipk=3.5)
    assert hijau["status"] == lampu.STATUS_HIJAU
    assert "dalam batas aman" in hijau["alasan"][0]

    # Merah: IPK di bawah 2.00.
    merah_ipk = lampu.hitung_lampu(_satu_semester("D"), target_ipk=2.0)
    assert merah_ipk["status"] == lampu.STATUS_MERAH
    assert any("IPK" in a and "di bawah batas merah" in a
               for a in merah_ipk["alasan"])
    # Alasan kuning tidak diulang saat sudah merah.
    assert not any("batas kuning" in a for a in merah_ipk["alasan"])

    # Kuning: IPK di bawah 2.75 tapi >= 2.00.
    kuning_ipk = lampu.hitung_lampu(_satu_semester("C"), target_ipk=2.0)
    assert kuning_ipk["status"] == lampu.STATUS_KUNING
    assert any("di bawah batas kuning" in a for a in kuning_ipk["alasan"])

    # Kuning: IP turun 2 semester berturut-turut (2 semester x 21 SKS).
    def _turun(daftar_nilai: list[str]) -> list[dict]:
        hasil = []
        for nomor, nilai in enumerate(daftar_nilai, start=1):
            hasil.append({"nama": f"S{nomor}", "mk": [
                {"nama": f"MK{nomor}_{i}", "sks": 3, "nilai": nilai}
                for i in range(1, 8)]})
        return hasil

    turun_2 = lampu.hitung_lampu(
        _turun(["A", "AB", "B"]), target_ipk=3.0)
    assert turun_2["status"] == lampu.STATUS_KUNING
    assert any("IP turun 2 semester berturut-turut" in a
               for a in turun_2["alasan"])

    # Merah: IP turun 3 semester berturut-turut.
    turun_3 = lampu.hitung_lampu(
        _turun(["A", "AB", "B", "BC"]), target_ipk=2.0)
    assert turun_3["status"] == lampu.STATUS_MERAH
    assert any("IP turun 3 semester berturut-turut" in a
               for a in turun_3["alasan"])

    # Belum ada data.
    kosong = lampu.hitung_lampu([])
    assert kosong["status"] == lampu.STATUS_BELUM
    assert kosong["alasan"]


def test_lampu_aturan_sks_tertinggal_dan_target():
    # Merah: SKS lulus tertinggal jauh dari rencana (5 semester, 6 SKS).
    sks_kurang = lampu.hitung_lampu(
        [{"nama": f"S{i}", "mk": [{"nama": f"MK{i}", "sks": 2, "nilai": "A"}]}
         for i in range(1, 6)],
        target_ipk=2.0)
    assert sks_kurang["status"] == lampu.STATUS_MERAH
    assert any("SKS lulus tertinggal" in a for a in sks_kurang["alasan"])

    # Kuning: IPK tertinggal jauh dari target (IPK 3.86, target 4.00 -> 0.14
    # belum cukup; pakai target 4.00 dengan IPK ~3.36).
    nilai_mk = ["A", "AB", "AB", "B", "B", "B", "B"]
    target_tinggi = lampu.hitung_lampu(
        [{"nama": "S1", "mk": [
            {"nama": f"MK{i}", "sks": 3, "nilai": nilai}
            for i, nilai in enumerate(nilai_mk, start=1)]}],
        target_ipk=4.0)
    assert target_tinggi["status"] == lampu.STATUS_KUNING
    assert any("tertinggal" in a and "target" in a
               for a in target_tinggi["alasan"])


def test_lampu_ambang_bisa_diubah():
    # Dengan ambang bawaan: IPK 3.0 (7 MK @3 SKS: 4 B + 3 A) -> Hijau.
    nilai = ["B", "B", "B", "B", "A", "A", "A"]
    semester = [{"nama": "S1", "mk": [
        {"nama": f"MK{i}", "sks": 3, "nilai": nilai[i - 1]}
        for i in range(1, 8)]}]
    bawaan = lampu.hitung_lampu(semester, target_ipk=2.0)
    assert bawaan["status"] == lampu.STATUS_HIJAU
    # Ambang kuning dinaikkan ke 3.5 -> Kuning.
    diubah = lampu.hitung_lampu(
        semester, target_ipk=2.0, ambang={"ipk_kuning": 3.5})
    assert diubah["status"] == lampu.STATUS_KUNING
    assert any("3.50" in a for a in diubah["alasan"])


def test_hitung_turun_berturut():
    assert lampu.hitung_turun_berturut([3.5, 3.2, 3.0]) == 2
    assert lampu.hitung_turun_berturut([3.0, 3.2, 3.5]) == 0
    assert lampu.hitung_turun_berturut([3.5, None, 3.2, 3.0]) == 2
    assert lampu.hitung_turun_berturut([]) == 0


# ---------------------------------------------------------------------------
# AGREGAT: MINIMAL 5 ANGGOTA
# ---------------------------------------------------------------------------
def test_ringkasan_kelas_minimal_5_anggota():
    empat = [
        {"ipk": 3.5, "predikat": "Sangat Memuaskan",
         "status": lampu.STATUS_HIJAU,
         "tren": [{"semester": "S1", "ip": 3.5}]},
    ] * 4
    ringkas = lampu.hitung_ringkasan(empat)
    assert ringkas["cukup"] is False
    assert ringkas["pesan"] == "Data belum cukup untuk ringkasan kelas"
    assert ringkas["rata_ipk"] is None
    assert len(ringkas["sebaran_predikat"]) == 0
    assert len(ringkas["tren_rata_ip"]) == 0

    lima = empat + [{"ipk": 3.0, "predikat": "Memuaskan",
                     "status": lampu.STATUS_KUNING,
                     "tren": [{"semester": "S1", "ip": 3.0}]}]
    ringkas5 = lampu.hitung_ringkasan(lima)
    assert ringkas5["cukup"] is True
    assert ringkas5["rata_ipk"] == pytest.approx(3.4)
    assert ringkas5["sebaran_predikat"]["Sangat Memuaskan"] == 4
    assert ringkas5["sebaran_predikat"]["Memuaskan"] == 1
    assert ringkas5["tren_rata_ip"]["S1"] == pytest.approx(3.4)


# ---------------------------------------------------------------------------
# KODE KELAS & ALUR PERSETUJUAN
# ---------------------------------------------------------------------------
def test_kode_kelas_6_karakter_tanpa_ambigu():
    for _ in range(30):
        kode = kelas.buat_kode_kelas()
        assert len(kode) == 6
        assert kode.isalnum() and kode.upper() == kode
        for huruf in "01IO":
            assert huruf not in kode


def test_kode_kelas_berbeda_saat_dibuat_ulang(db_path):
    _buat_akun(db_path, "Dosen", "dosen.fki", "Dosen FKI")
    hasil = kelas.buat_kelas("dosen.fki", "Kelas A", "2026/2027")
    kelas_id = hasil["kelas"]["id"]
    kode_awal = hasil["kelas"]["kode"]
    kode_baru = kelas.ganti_kode_kelas(kelas_id, "dosen.fki")
    assert kode_baru and kode_baru != kode_awal
    assert kelas.ganti_kode_kelas(kelas_id, "dosen.lain") is None


def test_pendaftaran_tutup_buka_kelas(db_path):
    _buat_akun(db_path, "Dosen", "dosen.fki", "Dosen FKI")
    _buat_akun(db_path, "Mahasiswa", "L300260001", "Budi")
    hasil = kelas.buat_kelas("dosen.fki", "Kelas A", "2026/2027")
    kelas_id = hasil["kelas"]["id"]
    kode = hasil["kelas"]["kode"]

    assert kelas.atur_pendaftaran(kelas_id, "dosen.fki", False) is True
    tolak = kelas.ajukan_gabung(kode, "L300260001", True)
    assert tolak["ok"] is False
    assert "ditutup" in tolak["pesan"].lower()

    kelas.atur_pendaftaran(kelas_id, "dosen.fki", True)
    assert kelas.ajukan_gabung(kode, "L300260001", True)["ok"] is True


def test_persetujuan_eksplisit_wajib_sebelum_gabung(db_path):
    _buat_akun(db_path, "Dosen", "dosen.fki", "Dosen FKI")
    _buat_akun(db_path, "Mahasiswa", "L300260001", "Budi")
    hasil = kelas.buat_kelas("dosen.fki", "Kelas A", "2026/2027")
    kode = hasil["kelas"]["kode"]

    tolak = kelas.ajukan_gabung(kode, "L300260001", False)
    assert tolak["ok"] is False
    assert "persetujuan" in tolak["pesan"].lower()

    setuju = kelas.ajukan_gabung(kode, "L300260001", True)
    assert setuju["ok"] is True
    assert setuju["status"] == kelas.STATUS_MENUNGGU
    # Sebelum disetujui dosen, data belum boleh dilihat.
    assert kelas.dosen_boleh_melihat("dosen.fki", "L300260001") is False


def test_alur_permintaan_setujui_tolak_keluarkan(db_path):
    _buat_akun(db_path, "Dosen", "dosen.fki", "Dosen FKI")
    _buat_akun(db_path, "Mahasiswa", "L300260001", "Budi")
    _buat_akun(db_path, "Mahasiswa", "L300260002", "Ani")
    _isi_data_mahasiswa(db_path, "L300260001", "Budi", _semester_aman())
    _isi_data_mahasiswa(db_path, "L300260002", "Ani", _semester_aman())
    hasil = kelas.buat_kelas("dosen.fki", "Kelas A", "2026/2027")
    kelas_id = hasil["kelas"]["id"]
    kode = hasil["kelas"]["kode"]

    kelas.ajukan_gabung(kode, "L300260001", True)
    kelas.ajukan_gabung(kode, "L300260002", True)
    permintaan = kelas.daftar_permintaan("dosen.fki")
    assert {p["nim"] for p in permintaan} == {"L300260001", "L300260002"}

    # Dosen lain tidak bisa menyetujui permintaan kelas ini.
    assert kelas.setujui_permintaan("dosen.lain", kelas_id,
                                    "L300260001") is False
    assert kelas.setujui_permintaan("dosen.fki", kelas_id,
                                    "L300260001") is True
    assert kelas.tolak_permintaan("dosen.fki", kelas_id,
                                  "L300260002") is True

    assert kelas.dosen_boleh_melihat("dosen.fki", "L300260001") is True
    assert kelas.dosen_boleh_melihat("dosen.fki", "L300260002") is False
    # Mahasiswa yang ditolak melihat statusnya 'ditolak'.
    ditolak = kelas.daftar_kelas_mahasiswa("L300260002")
    assert ditolak and ditolak[0]["status"] == "ditolak"
    aktif = kelas.daftar_anggota_aktif("dosen.fki")
    assert [a["nim"] for a in aktif] == ["L300260001"]

    # Mahasiswa yang ditolak bisa mengajukan ulang.
    assert kelas.ajukan_gabung(kode, "L300260002", True)["ok"] is True
    # Dosen mengeluarkan anggota aktif.
    assert kelas.keluarkan_anggota("dosen.fki", kelas_id,
                                   "L300260001") is True
    assert kelas.dosen_boleh_melihat("dosen.fki", "L300260001") is False


# ---------------------------------------------------------------------------
# HAK AKSES SISI SERVER
# ---------------------------------------------------------------------------
def test_dosen_tidak_bisa_melihat_mahasiswa_di_luar_kelasnya(db_path):
    _buat_akun(db_path, "Dosen", "dosen.fki", "Dosen FKI")
    _buat_akun(db_path, "Dosen", "dosen.lain", "Dosen Lain")
    _buat_akun(db_path, "Mahasiswa", "L300260001", "Budi")
    _buat_akun(db_path, "Mahasiswa", "L300260002", "Ani")
    _isi_data_mahasiswa(db_path, "L300260001", "Budi", _semester_aman())
    _isi_data_mahasiswa(db_path, "L300260002", "Ani", _semester_aman())
    hasil = kelas.buat_kelas("dosen.fki", "Kelas A", "2026/2027")
    kode = hasil["kelas"]["kode"]
    kelas_id = hasil["kelas"]["id"]
    kelas.ajukan_gabung(kode, "L300260001", True)
    kelas.setujui_permintaan("dosen.fki", kelas_id, "L300260001")

    # Mahasiswa di kelas dosen.fki.
    assert kelas.dosen_boleh_melihat("dosen.fki", "L300260001") is True
    # Mahasiswa yang tidak pernah bergabung -> ditolak.
    assert kelas.dosen_boleh_melihat("dosen.fki", "L300260002") is False
    assert kelas.data_mahasiswa_untuk_dosen(
        "dosen.fki", "L300260002", catat_detail=True) is None
    # Dosen lain walaupun mahasiswa aktif di kelas dosen.fki -> ditolak.
    assert kelas.dosen_boleh_melihat("dosen.lain", "L300260001") is False
    assert kelas.data_mahasiswa_untuk_dosen(
        "dosen.lain", "L300260001", catat_detail=True) is None
    # Jejak akses tidak bertambah saat akses ditolak.
    assert db.jejak_akses_dosen("dosen.fki") == []
    assert db.jejak_akses_dosen("dosen.lain") == []


def test_mahasiswa_keluar_kelas_langsung_hilang_dari_dosen(db_path):
    _buat_akun(db_path, "Dosen", "dosen.fki", "Dosen FKI")
    _buat_akun(db_path, "Mahasiswa", "L300260001", "Budi")
    _isi_data_mahasiswa(db_path, "L300260001", "Budi", _semester_aman())
    kelas_id, kode = _kelas_dengan_anggota(db_path, nim_list=["L300260001"])
    assert kelas.dosen_boleh_melihat("dosen.fki", "L300260001") is True
    assert len(kelas.daftar_mahasiswa_dosen("dosen.fki")) == 1

    assert kelas.keluar_kelas(kelas_id, "L300260001") is True
    assert kelas.dosen_boleh_melihat("dosen.fki", "L300260001") is False
    assert kelas.daftar_mahasiswa_dosen("dosen.fki") == []
    assert kelas.data_mahasiswa_untuk_dosen(
        "dosen.fki", "L300260001", catat_detail=True) is None
    # Kelas mahasiswa tidak lagi menampilkan kelas yang sudah ditinggalkan.
    assert kelas.daftar_kelas_mahasiswa("L300260001") == []
    # Jejak akses tidak bertambah setelah keluar.
    assert db.jejak_akses_dosen("dosen.fki") == []


# ---------------------------------------------------------------------------
# JEJAK AKSES
# ---------------------------------------------------------------------------
def test_jejak_akses_tercatat_saat_buka_detail(db_path):
    _buat_akun(db_path, "Dosen", "dosen.fki", "Dosen FKI")
    kelas_id, _ = _kelas_dengan_anggota(db_path, nim_list=["L300260001"])
    data = kelas.data_mahasiswa_untuk_dosen(
        "dosen.fki", "L300260001", catat_detail=True,
        halaman="Detail Mahasiswa")
    assert data is not None
    assert data["jejak_dicatat"] is True
    jejak = kelas.jejak_akses_mahasiswa("L300260001")
    assert len(jejak) == 1
    assert jejak[0]["dosen"] == "dosen.fki"
    assert jejak[0]["halaman"] == "Detail Mahasiswa"
    assert jejak[0]["waktu_tampil"]

    # Membuka tanpa catat_detail=True tidak menambah jejak.
    kelas.data_mahasiswa_untuk_dosen(
        "dosen.fki", "L300260001", catat_detail=False)
    assert len(kelas.jejak_akses_mahasiswa("L300260001")) == 1


def test_ringkasan_kelas_dosen_minimal_lima_anggota(db_path):
    _buat_akun(db_path, "Dosen", "dosen.fki", "Dosen FKI")
    _kelas_dengan_anggota(db_path, nim_list=[
        "L300260001", "L300260002", "L300260003", "L300260004"])
    ringkas4 = kelas.ringkasan_kelas_dosen("dosen.fki")
    assert ringkas4["cukup"] is False
    assert ringkas4["pesan"] == "Data belum cukup untuk ringkasan kelas"

    _buat_akun(db_path, "Mahasiswa", "L300260005", "Mahasiswa 5")
    _isi_data_mahasiswa(db_path, "L300260005", "Mahasiswa 5",
                        _semester_aman())
    kelas_id = kelas.daftar_kelas("dosen.fki")[0]["id"]
    kelas.ajukan_gabung(kelas.daftar_kelas("dosen.fki")[0]["kode"],
                       "L300260005", True)
    kelas.setujui_permintaan("dosen.fki", kelas_id, "L300260005")
    ringkas5 = kelas.ringkasan_kelas_dosen("dosen.fki")
    assert ringkas5["cukup"] is True
    assert ringkas5["rata_ipk"] == pytest.approx(4.0)
    assert ringkas5["sebaran_predikat"]


def test_ambang_peringatan_per_kelas(db_path):
    _buat_akun(db_path, "Dosen", "dosen.fki", "Dosen FKI")
    hasil = kelas.buat_kelas("dosen.fki", "Kelas A", "2026/2027")
    kelas_id = hasil["kelas"]["id"]
    awal = kelas.ambil_ambang("dosen.fki", kelas_id)
    assert awal["ipk_merah"] == pytest.approx(lampu.AMBANG_BAWAAN["ipk_merah"])

    assert kelas.simpan_ambang("dosen.fki", kelas_id,
                               {"ipk_merah": 2.5, "turun_merah": 4})
    baru = kelas.ambil_ambang("dosen.fki", kelas_id)
    assert baru["ipk_merah"] == pytest.approx(2.5)
    assert baru["turun_merah"] == 4
    # Dosen lain tidak bisa mengubah ambang kelas ini.
    assert kelas.simpan_ambang("dosen.lain", kelas_id,
                               {"ipk_merah": 1.0}) is False

    assert kelas.kembalikan_ambang("dosen.fki", kelas_id) is True
    bawaan = kelas.ambil_ambang("dosen.fki", kelas_id)
    assert bawaan["ipk_merah"] == pytest.approx(lampu.AMBANG_BAWAAN["ipk_merah"])


def test_data_mahasiswa_dosen_tidak_mengubah_data_mahasiswa(db_path):
    """Dosen hanya membaca: membuka data tidak mengubah isi database akun."""
    _buat_akun(db_path, "Dosen", "dosen.fki", "Dosen FKI")
    _buat_akun(db_path, "Mahasiswa", "L300260001", "Budi")
    path_mhs = _isi_data_mahasiswa(
        db_path, "L300260001", "Budi", _semester_aman())
    sebelum = path_mhs.read_bytes()
    hasil = kelas.buat_kelas("dosen.fki", "Kelas Wali A", "2026/2027")
    kode = hasil["kelas"]["kode"]
    kelas_id = hasil["kelas"]["id"]
    kelas.ajukan_gabung(kode, "L300260001", True)
    kelas.setujui_permintaan("dosen.fki", kelas_id, "L300260001")
    data = kelas.data_mahasiswa_untuk_dosen(
        "dosen.fki", "L300260001", catat_detail=True)
    assert data["nama"] == "Budi"
    assert data["ipk"] == pytest.approx(4.0)
    assert data["sks_lulus"] == 21.0
    assert path_mhs.read_bytes() == sebelum


def test_skrip_seed_demo_tidak_berjalan_otomatis_dan_palsu():
    akar = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    path = os.path.join(akar, "tools", "seed_demo.py")
    assert os.path.isfile(path)
    isi = open(path, encoding="utf-8").read()
    assert "Mahasiswa Contoh" in isi
    assert "T00000000" in isi
    assert "HANYA untuk uji lokal" in isi
    assert "if __name__" in isi
    # Tidak diimpor oleh app.py maupun modul lain.
    for nama in ("app.py", "auth.py", "kelas.py", "dosen_page.py", "db.py"):
        isi_modul = open(os.path.join(akar, nama), encoding="utf-8").read()
        assert "seed_demo" not in isi_modul
