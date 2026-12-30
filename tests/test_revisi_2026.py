"""Uji fitur revisi 2026: akun, aturan, cadangan, Rencana Studi, dll."""
from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import auth  # noqa: E402
import calc  # noqa: E402
import db  # noqa: E402


def test_ubah_password_dan_nama_akun_unit(tmp_path):
    store = auth.SQLiteAuthStore(tmp_path / "akun.db")
    daftar = auth.buat_akun("Mahasiswa", "L300260046", "Budi", "rahasia123",
                            store=store)
    assert daftar["ok"]
    salah = auth.ubah_password("Mahasiswa", "L300260046", "salah12345",
                               "baru12345", store=store)
    assert salah["ok"] is False
    assert auth.verifikasi_login("Mahasiswa", "L300260046", "rahasia123",
                                 store=store)["ok"] is True
    ok = auth.ubah_password("Mahasiswa", "L300260046", "rahasia123",
                            "baru12345", store=store)
    assert ok["ok"] and ok["kode_pemulihan"]
    assert auth.verifikasi_login("Mahasiswa", "L300260046", "rahasia123",
                                 store=store)["ok"] is False
    assert auth.verifikasi_login("Mahasiswa", "L300260046", "baru12345",
                                 store=store)["ok"] is True
    nama = auth.ubah_nama_akun("Mahasiswa", "L300260046", "Budi Baru",
                               store=store)
    assert nama["ok"] and nama["akun"]["nama"] == "Budi Baru"
    assert auth.daftar_sesi_akun("Mahasiswa", "L300260046", store=store) == []
    hapus = auth.hapus_akun_sendiri("Mahasiswa", "L300260046", store=store)
    assert hapus["ok"]
    assert auth.verifikasi_login("Mahasiswa", "L300260046", "baru12345",
                                 store=store)["ok"] is False


def test_nilai_akhir_multi_mk_dan_semester_antara(tmp_path):
    p = tmp_path / "uji.db"
    db.siapkan_database(p)
    assert db.daftar_nilai_akhir_mk(p) == []
    id1 = db.tambah_nilai_akhir_mk("Algoritma", 3, [{"nama": "UTS", "bobot": 100, "nilai": 80}], db_path=p)
    id2 = db.tambah_nilai_akhir_mk("Basis Data", 2, [{"nama": "UAS", "bobot": 100, "nilai": 90}], db_path=p)
    assert [m["nama_mk"] for m in db.daftar_nilai_akhir_mk(p)] == ["Algoritma", "Basis Data"]
    db.perbarui_nilai_akhir_mk(id1, nama_mk="Algoritma 2", db_path=p)
    assert db.daftar_nilai_akhir_mk(p)[0]["nama_mk"] == "Algoritma 2"
    db.hapus_nilai_akhir_mk(id2, db_path=p)
    assert len(db.daftar_nilai_akhir_mk(p)) == 1
    sem = db.tambah_semester("Semester Antara", db_path=p, jenis="antara")
    assert sem
    assert any(s["jenis"] == "antara" for s in db.ambil_semester(p))


def test_cadangan_impor_dan_reset_lengkap(tmp_path):
    p = tmp_path / "uji.db"
    db.siapkan_database(p)
    conn = db.koneksi(p); conn.execute("DELETE FROM semester"); conn.commit(); conn.close()
    db.siapkan_tabel_studi(p); db.siapkan_tabel_rencana(p)
    db.siapkan_tabel_batas_sks(p); db.siapkan_tabel_checklist(p)
    db.siapkan_kolom_target(p); db.siapkan_kolom_syarat_lulus(p)
    sid = db.tambah_semester("Semester 1", db_path=p)
    db.tambah_mata_kuliah(sid, "Algoritma", 3, "A", db_path=p)
    db.tambah_nilai_akhir_mk("Algoritma", 3, [{"nama": "UTS", "bobot": 100, "nilai": 90}], db_path=p)
    db.simpan_checklist_nilai("skpi_poin", "Cukup", {"poin": 120}, db_path=p)
    db.ganti_rencana([{"nama": "Fisika", "sks": 3, "target_nilai": "B"}], db_path=p)
    data = db.ambil_cadangan(p)
    q = tmp_path / "kosong.db"
    db.siapkan_database(q); db.siapkan_tabel_studi(q); db.siapkan_tabel_rencana(q)
    db.siapkan_tabel_batas_sks(q); db.siapkan_tabel_checklist(q)
    db.siapkan_kolom_target(q); db.siapkan_kolom_syarat_lulus(q)
    db.impor_semua_data(data, db_path=q)
    assert [s for s in db.ambil_semua_data(q) if s["mk"]][0]["mk"][0]["nama"] == "Algoritma"
    assert db.daftar_nilai_akhir_mk(q)[0]["nama_mk"] == "Algoritma"
    assert db.ambil_checklist_nilai(q)["skpi_poin"]["poin"] == 120
    assert db.ambil_rencana(q)[0]["nama"] == "Fisika"

    # reset menghapus rencana & checklist
    db.reset_semua(q)
    assert db.ambil_rencana(q) == []
    assert db.ambil_checklist(q) == []


def test_pengaturan_aturan_dan_pembulatan(tmp_path):
    p = tmp_path / "uji.db"
    db.siapkan_database(p)
    db.siapkan_tabel_batas_sks(p)
    db.siapkan_kolom_syarat_lulus(p)
    db.simpan_pengaturan(dict(calc.SKALA_DEFAULT), dict(calc.AMBANG_DEFAULT), desimal=1, db_path=p)
    assert db.ambil_pengaturan(p)["pembulatan"] == 1
    db.simpan_batas_beban(30, 24, db_path=p)
    assert db.ambil_batas_beban(p)["batas_maks"] == 30
    db.simpan_syarat_lulus({"skpi_poin_min": 150}, db_path=p)
    assert db.ambil_syarat_lulus(p)["skpi_poin_min"] == 150


def test_target_sync_dan_kelas_baru(tmp_path):
    p = tmp_path / "uji.db"
    db.siapkan_database(p)
    db.siapkan_kolom_target(p)
    db.siapkan_tabel_kelas(p)
    db.simpan_target(None, 3.8, "", None, db_path=p)
    assert db.ambil_profil(p)["target_ipk"] == 3.8
    db.simpan_profil("Budi", "S1 - Informatika", 3.6, db_path=p)
    assert db.ambil_target(p)["target_ipk"] == 3.6
    kid = db.buat_kelas("dosen.x", "Kelas A", "2026/2027", "ABC234", db_path=p)
    assert db.ubah_kelas(kid, "dosen.x", nama="Kelas B", db_path=p)
    assert db.ambil_kelas(kid, p)["nama"] == "Kelas B"
    assert db.arsipkan_kelas(kid, "dosen.x", db_path=p)
    assert db.ambil_kelas(kid, p)["selesai"] == 1
