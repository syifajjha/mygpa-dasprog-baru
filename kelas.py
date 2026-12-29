"""
kelas.py — Penyimpanan kelas bimbingan, pemeriksaan hak akses sisi server,
dan pengambilan data mahasiswa untuk dosen wali (HANYA BACA).

Prinsip privasi:
- Opt-in: dosen hanya bisa melihat data mahasiswa berstatus AKTIF di kelas
  miliknya. Semua fungsi pengambil data memeriksa keanggotaan di database.
- Mahasiswa yang keluar (status 'keluar') langsung tidak bisa dilihat.
- Dosen hanya membaca; modul ini tidak pernah mengubah data akademik
  mahasiswa. Pembukaan halaman Detail dicatat ke tabel jejak_akses.
- Semua tabel kelas berada di database utama (db.path_utama()).
"""

from __future__ import annotations

import re
import secrets
from datetime import datetime
from pathlib import Path

import auth
import calc
import db
import lampu

# Kode kelas: 6 karakter huruf kapital & angka TANPA karakter ambigu
# (0, O, 1, I).
ALFABET_KODE_KELAS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
PANJANG_KODE_KELAS = 6

STATUS_MENUNGGU = "menunggu"
STATUS_AKTIF = "aktif"
STATUS_KELUAR = "keluar"
STATUS_DITOLAK = "ditolak"

CATATAN_DATA_BUKAN_RESMI = (
    "Data diisi sendiri oleh mahasiswa, bukan data resmi BAAK. "
    "Jangan dijadikan dasar keputusan resmi."
)

PENJELASAN_PERSETUJUAN = (
    "Jika kamu bergabung, dosen wali ini bisa MELIHAT (tidak mengubah) "
    "data yang kamu isi sendiri di My GPA: profil singkatmu (nama, program "
    "studi), nilai dan IP/IPK per semester, target IPK-mu, serta skenario "
    "yang kamu simpan. Dosen juga bisa melihat kapan terakhir kamu "
    "memperbarui data. Kamu bisa keluar dari kelas kapan saja, dan setelah "
    "itu dosen langsung tidak bisa melihat datamu."
)


# ---------------------------------------------------------------------------
# HELPER PATH & WAKTU
# ---------------------------------------------------------------------------
def _path(db_path=None) -> Path:
    """Path database utama (tabel kelas) dan pastikan tabelnya sudah ada."""
    path = Path(db_path) if db_path else db.path_utama()
    db.siapkan_tabel_kelas(path)
    return path


def _path_data_mahasiswa(nim: str, db_path=None) -> Path:
    """Path database data akademik seorang mahasiswa."""
    nim_bersih = re.sub(r"[^A-Za-z0-9._-]", "_", str(nim or "")) or "user"
    return _path(db_path).parent / "data_pengguna" / f"mahasiswa_{nim_bersih}.db"


def _sekarang() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _format_waktu(teks: str | None) -> str:
    if not teks:
        return "-"
    try:
        dt = datetime.fromisoformat(str(teks))
        if dt.tzinfo is not None:
            dt = dt.astimezone()
        return dt.strftime("%d/%m/%Y %H:%M")
    except ValueError:
        return str(teks)


# ---------------------------------------------------------------------------
# KODE & KELAS
# ---------------------------------------------------------------------------
def buat_kode_kelas(db_path=None) -> str:
    """Kode kelas acak 6 karakter tanpa 0/O/1/I, unik di database."""
    for _ in range(200):
        kode = "".join(
            secrets.choice(ALFABET_KODE_KELAS)
            for _ in range(PANJANG_KODE_KELAS))
        if db.ambil_kelas_kode(kode, _path(db_path)) is None:
            return kode
    raise RuntimeError("Gagal membuat kode kelas unik.")


def buat_kelas(dosen: str, nama: str, tahun_ajaran: str,
               db_path=None) -> dict:
    """Membuat kelas baru milik dosen; mengembalikan dict kelas."""
    dosen_bersih = str(dosen or "").strip().lower()
    nama_bersih = str(nama or "").strip()
    if not dosen_bersih:
        return {"ok": False, "pesan": "Dosen tidak dikenali."}
    if not nama_bersih:
        return {"ok": False, "pesan": "Nama kelas belum diisi."}
    path = _path(db_path)
    kode = buat_kode_kelas(path)
    kelas_id = db.buat_kelas(
        dosen_bersih, nama_bersih, str(tahun_ajaran or "").strip(),
        kode, path)
    return {"ok": True, "kelas": db.ambil_kelas(kelas_id, path)}


def ganti_kode_kelas(kelas_id: int, dosen: str, db_path=None) -> str | None:
    """Membuat ulang kode kelas. None bila bukan milik dosen."""
    path = _path(db_path)
    kelas = db.ambil_kelas(kelas_id, path)
    if not kelas or kelas["dosen"] != str(dosen or "").strip().lower():
        return None
    kode_baru = buat_kode_kelas(path)
    if not db.perbarui_kelas(kelas_id, dosen, kode=kode_baru, db_path=path):
        return None
    return kode_baru


def atur_pendaftaran(kelas_id: int, dosen: str, terbuka: bool,
                     db_path=None) -> bool:
    path = _path(db_path)
    return db.perbarui_kelas(kelas_id, dosen, terbuka=bool(terbuka),
                             db_path=path)


def daftar_kelas(dosen: str, db_path=None) -> list[dict]:
    return db.daftar_kelas_dosen(dosen, _path(db_path))


def _nama_dosen(username: str, db_path=None) -> str:
    akun = auth.SQLiteAuthStore(_path(db_path)).ambil_akun(
        auth.PERAN_DOSEN, username)
    return (akun or {}).get("nama") or username


def _kelas_dengan_nama_dosen(kelas: dict, db_path=None) -> dict:
    hasil = dict(kelas)
    hasil["nama_dosen"] = _nama_dosen(kelas.get("dosen", ""), db_path)
    return hasil


# ---------------------------------------------------------------------------
# SISI MAHASISWA: AJUKAN, KELUAR, LIHAT KELAS & JEJAK
# ---------------------------------------------------------------------------
def cari_kelas_kode(kode: str, db_path=None) -> dict | None:
    """Mencari kelas dari kode (untuk layar persetujuan mahasiswa)."""
    kode_bersih = str(kode or "").strip().upper()
    if not kode_bersih:
        return None
    kelas = db.ambil_kelas_kode(kode_bersih, _path(db_path))
    if not kelas:
        return None
    return _kelas_dengan_nama_dosen(kelas, db_path)


def ajukan_gabung(kode: str, nim: str, setuju: bool,
                  db_path=None) -> dict:
    """Mahasiswa mengajukan bergabung ke kelas dengan kode + persetujuan."""
    path = _path(db_path)
    kelas = db.ambil_kelas_kode(str(kode or "").strip().upper(), path)
    if not kelas:
        return {"ok": False, "pesan": "Kode kelas tidak ditemukan."}
    if not int(kelas.get("terbuka") or 0):
        return {"ok": False, "pesan": "Pendaftaran kelas ini sedang ditutup."}
    if not setuju:
        return {"ok": False, "pesan": "Centang persetujuan dulu sebelum "
                                      "bergabung."}
    hasil = db.ajukan_keanggotaan(kelas["id"], nim, True, path)
    if hasil.get("ok"):
        hasil["kelas"] = _kelas_dengan_nama_dosen(kelas, db_path)
    return hasil


def keluar_kelas(kelas_id: int, nim: str, db_path=None) -> bool:
    """Mahasiswa keluar dari kelas (dosen langsung tidak bisa melihat)."""
    path = _path(db_path)
    anggota = db.ambil_keanggotaan(kelas_id, nim, path)
    if not anggota:
        return False
    return db.ubah_status_keanggotaan(kelas_id, nim, STATUS_KELUAR, path)


def daftar_kelas_mahasiswa(nim: str, db_path=None) -> list[dict]:
    """Kelas yang sedang diikuti/diajukan mahasiswa (dengan nama dosen)."""
    hasil = []
    for baris in db.kelas_mahasiswa(nim, _path(db_path)):
        hasil.append({
            "id": baris["id"],
            "nama": baris["nama"],
            "tahun_ajaran": baris["tahun_ajaran"],
            "kode": baris["kode"],
            "terbuka": bool(baris["terbuka"]),
            "dosen": baris["dosen"],
            "nama_dosen": _nama_dosen(baris["dosen"], db_path),
            "status": baris["status"],
            "persetujuan": bool(baris["persetujuan"]),
            "waktu": baris["waktu"],
        })
    return hasil


def jejak_akses_mahasiswa(nim: str, db_path=None) -> list[dict]:
    """Riwayat 'Siapa yang membuka datamu dan kapan'."""
    hasil = []
    for baris in db.jejak_akses_untuk_mahasiswa(nim, _path(db_path)):
        hasil.append({
            "dosen": baris["dosen"],
            "nama_dosen": _nama_dosen(baris["dosen"], db_path),
            "halaman": baris["halaman"],
            "waktu": baris["waktu"],
            "waktu_tampil": _format_waktu(baris["waktu"]),
        })
    return hasil


# ---------------------------------------------------------------------------
# SISI DOSEN: KELOLA PERMINTAAN & ANGGOTA (hanya kelas miliknya)
# ---------------------------------------------------------------------------
def _kelas_milik(dosen: str, kelas_id: int, db_path=None) -> dict | None:
    kelas = db.ambil_kelas(kelas_id, _path(db_path))
    if not kelas:
        return None
    if kelas["dosen"] != str(dosen or "").strip().lower():
        return None
    return kelas


def daftar_permintaan(dosen: str, kelas_id: int | None = None,
                      db_path=None) -> list[dict]:
    """Permintaan bergabung (status menunggu) di kelas milik dosen."""
    path = _path(db_path)
    kelas_list = ([_kelas_milik(dosen, kelas_id, path)]
                  if kelas_id is not None else daftar_kelas(dosen, path))
    hasil = []
    for kelas in kelas_list:
        if not kelas:
            continue
        for anggota in db.daftar_anggota_kelas(
                kelas["id"], STATUS_MENUNGGU, path):
            baris = dict(anggota)
            baris["kelas_id"] = kelas["id"]
            baris["kelas_nama"] = kelas["nama"]
            baris["nama_mahasiswa"] = nama_mahasiswa(anggota["nim"], path)
            baris["waktu_tampil"] = _format_waktu(anggota["waktu"])
            hasil.append(baris)
    return hasil


def setujui_permintaan(dosen: str, kelas_id: int, nim: str,
                       db_path=None) -> bool:
    path = _path(db_path)
    if not _kelas_milik(dosen, kelas_id, path):
        return False
    anggota = db.ambil_keanggotaan(kelas_id, nim, path)
    if not anggota or anggota["status"] != STATUS_MENUNGGU:
        return False
    return db.ubah_status_keanggotaan(kelas_id, nim, STATUS_AKTIF, path)


def tolak_permintaan(dosen: str, kelas_id: int, nim: str,
                     db_path=None) -> bool:
    path = _path(db_path)
    if not _kelas_milik(dosen, kelas_id, path):
        return False
    anggota = db.ambil_keanggotaan(kelas_id, nim, path)
    if not anggota or anggota["status"] != STATUS_MENUNGGU:
        return False
    return db.ubah_status_keanggotaan(kelas_id, nim, STATUS_DITOLAK, path)


def keluarkan_anggota(dosen: str, kelas_id: int, nim: str,
                      db_path=None) -> bool:
    """Mengeluarkan anggota aktif dari kelas milik dosen."""
    path = _path(db_path)
    if not _kelas_milik(dosen, kelas_id, path):
        return False
    anggota = db.ambil_keanggotaan(kelas_id, nim, path)
    if not anggota or anggota["status"] != STATUS_AKTIF:
        return False
    return db.ubah_status_keanggotaan(kelas_id, nim, STATUS_KELUAR, path)


def daftar_anggota_aktif(dosen: str, kelas_id: int | None = None,
                         db_path=None) -> list[dict]:
    """Anggota aktif di kelas milik dosen (hanya NIM + nama + waktu)."""
    path = _path(db_path)
    kelas_list = ([_kelas_milik(dosen, kelas_id, path)]
                  if kelas_id is not None else daftar_kelas(dosen, path))
    hasil = []
    for kelas in kelas_list:
        if not kelas:
            continue
        for anggota in db.daftar_anggota_kelas(kelas["id"], STATUS_AKTIF, path):
            hasil.append({
                "kelas_id": kelas["id"],
                "kelas_nama": kelas["nama"],
                "nim": anggota["nim"],
                "nama": nama_mahasiswa(anggota["nim"], path),
                "waktu": anggota["waktu"],
                "waktu_tampil": _format_waktu(anggota["waktu"]),
            })
    return hasil


def nama_mahasiswa(nim: str, db_path=None) -> str:
    """Nama mahasiswa dari database akun (bukan data akademik)."""
    akun = auth.SQLiteAuthStore(_path(db_path)).ambil_akun(
        auth.PERAN_MAHASISWA, nim)
    return (akun or {}).get("nama") or nim


# ---------------------------------------------------------------------------
# PEMERIKSAAN HAK AKSES SISI SERVER
# ---------------------------------------------------------------------------
def keanggotaan_aktif_dosen(dosen: str, nim: str, db_path=None) -> dict | None:
    """Kembalikan baris kelas bila dosen berhak melihat mahasiswa ini.

    Hak akses HANYA ada bila mahasiswa berstatus 'aktif' di salah satu kelas
    milik dosen tersebut. Selain itu None.
    """
    dosen_bersih = str(dosen or "").strip().lower()
    nim_bersih = str(nim or "").strip().upper()
    if not dosen_bersih or not nim_bersih:
        return None
    path = _path(db_path)
    for kelas in db.daftar_kelas_dosen(dosen_bersih, path):
        anggota = db.ambil_keanggotaan(kelas["id"], nim_bersih, path)
        if anggota and anggota["status"] == STATUS_AKTIF:
            return {"kelas": kelas, "anggota": anggota}
    return None


def dosen_boleh_melihat(dosen: str, nim: str, db_path=None) -> bool:
    return keanggotaan_aktif_dosen(dosen, nim, db_path) is not None


# ---------------------------------------------------------------------------
# PENGAMBILAN DATA MAHASISWA (HANYA BACA)
# ---------------------------------------------------------------------------
def _baca_mahasiswa(nim: str, db_path=None) -> dict:
    """Membaca seluruh data akademik satu mahasiswa dari databasenya."""
    path_mhs = _path_data_mahasiswa(nim, db_path)
    if not path_mhs.exists():
        return {"ada_file": False, "path": path_mhs}
    return {
        "ada_file": True,
        "path": path_mhs,
        "profil": db.ambil_profil(path_mhs),
        "pengaturan": db.ambil_pengaturan(path_mhs),
        "semester": db.ambil_semua_data(path_mhs),
        "target": db.ambil_target(path_mhs),
        "syarat_lulus": db.ambil_syarat_lulus(path_mhs),
        "checklist": {c["kode"]: c for c in db.ambil_checklist(path_mhs)},
        "tugas_akhir": db.ambil_tugas_akhir(path_mhs),
        "waktu_pembaruan": datetime.fromtimestamp(
            path_mhs.stat().st_mtime).isoformat(timespec="seconds"),
    }


def _target_ipk_mahasiswa(data_mhs: dict) -> float | None:
    target = (data_mhs.get("target") or {}).get("target_ipk")
    if target is None:
        profil = data_mhs.get("profil") or {}
        try:
            nilai = float(profil.get("target_ipk") or 0)
            target = nilai if nilai > 0 else None
        except (TypeError, ValueError):
            target = None
    try:
        return float(target) if target is not None else None
    except (TypeError, ValueError):
        return None


def _ringkas_satu_mahasiswa(nim: str, nama: str, kelas: dict,
                            db_path=None, nama_tampil: str | None = None) -> dict:
    """Menghitung ringkasan satu mahasiswa memakai calc.py + lampu.py.

    ``nama_tampil`` (bila diisi) dipakai sebagai nama di daftar; nama asli
    dari profil mahasiswa tetap ada di kunci ``profil``.
    """
    path = _path(db_path)
    data = _baca_mahasiswa(nim, path)
    nama_pilihan = (str(nama_tampil).strip()
                    if nama_tampil and str(nama_tampil).strip() else None)
    ambang = db.ambil_ambang_peringatan(kelas["id"], path)
    if not data.get("ada_file"):
        return {
            "nim": nim, "nama": (nama_pilihan or nama), "kelas_id": kelas["id"],
            "kelas_nama": kelas["nama"],
            "ipk": None, "ip_terakhir": None, "sks_lulus": 0.0,
            "predikat": calc.NILAI_KOSONG,
            "status": lampu.STATUS_BELUM,
            "alasan": ["Belum ada data yang diisi."],
            "target_ipk": None,
            "tren": [], "daftar_semester": [], "skala": calc.SKALA_DEFAULT,
            "waktu_pembaruan": "-", "profil": {},
            "syarat_akademik": None, "syarat_belum": [],
            "ambang": lampu.ambang_lengkap(ambang),
        }

    skala = (data.get("pengaturan") or {}).get("skala") or calc.SKALA_DEFAULT
    semester = data.get("semester") or []
    target_ipk = _target_ipk_mahasiswa(data)
    status = lampu.hitung_lampu(semester, target_ipk, ambang, skala)

    tren = calc.data_tren(semester, skala, target_ipk)
    rekap = calc.rekap_semester(semester, skala)
    syarat = calc.cek_syarat_akademik(
        semester, skala, data.get("syarat_lulus") or {})
    syarat_belum = []
    if syarat.get("ada_data"):
        if syarat["status_ipk"] != "Terpenuhi":
            syarat_belum.append(
                f"IPK minimum {calc.format_angka(syarat['ipk_min'], 2)} "
                f"(IPK sekarang {calc.format_angka(syarat['ipk'], 2)})")
        if syarat["status_sks"] != "Terpenuhi":
            syarat_belum.append(
                f"Target SKS lulus {syarat['target_sks']:g} SKS "
                f"(baru {syarat['sks_lulus']:g} SKS)")
        if syarat["status_e"] != "Terpenuhi":
            syarat_belum.append(
                f"Masih ada {syarat['jumlah_e']} mata kuliah bernilai E")
        if syarat["status_d"] != "Terpenuhi":
            syarat_belum.append(
                f"Total SKS nilai D {syarat['total_sks_d']:g} SKS "
                f"melebihi batas {syarat['batas_d']:g} SKS")
    profil = data.get("profil") or {}
    return {
        "nim": nim,
        "nama": (nama_pilihan or str(nama or "").strip()
                 or str(profil.get("nama") or "").strip() or nim),
        "kelas_id": kelas["id"],
        "kelas_nama": kelas["nama"],
        "ipk": status["ipk"],
        "ip_terakhir": status["ip_terakhir"],
        "sks_lulus": status["sks_lulus"],
        "predikat": status["predikat"],
        "status": status["status"],
        "alasan": status["alasan"],
        "target_ipk": target_ipk,
        "tren": tren,
        "rekap": rekap,
        "daftar_semester": semester,
        "skala": skala,
        "waktu_pembaruan": _format_waktu(data.get("waktu_pembaruan")),
        "profil": profil,
        "syarat_akademik": syarat,
        "syarat_belum": syarat_belum,
        "ambang": lampu.ambang_lengkap(ambang),
        "syarat_lulus": data.get("syarat_lulus") or {},
    }


def data_mahasiswa_untuk_dosen(dosen: str, nim: str, kelas_id: int | None = None,
                               db_path=None, catat_detail: bool = False,
                               halaman: str = "Detail Mahasiswa") -> dict | None:
    """Mengambil data satu mahasiswa HANYA bila berhak (server-side check).

    Mengembalikan None bila mahasiswa tidak berstatus aktif di kelas milik
    dosen. Bila ``catat_detail`` True dan diizinkan, mencatat jejak_akses.
    """
    cek = keanggotaan_aktif_dosen(dosen, nim, db_path)
    if not cek:
        return None
    kelas = cek["kelas"]
    if kelas_id is not None:
        kelas_minta = _kelas_milik(dosen, kelas_id, db_path)
        if not kelas_minta:
            return None
        anggota = db.ambil_keanggotaan(kelas_id, nim, _path(db_path))
        if not anggota or anggota["status"] != STATUS_AKTIF:
            return None
        kelas = kelas_minta
    nama = nama_mahasiswa(nim, db_path)
    hasil = _ringkas_satu_mahasiswa(nim, nama, kelas, db_path,
                                    nama_tampil=nama)
    if catat_detail:
        db.catat_jejak_akses(
            str(dosen).strip().lower(), str(nim).strip().upper(),
            halaman, _path(db_path))
        hasil["jejak_dicatat"] = True
    return hasil


def daftar_mahasiswa_dosen(dosen: str, kelas_id: int | None = None,
                           db_path=None) -> list[dict]:
    """Data mahasiswa AKTIF di kelas milik dosen (untuk tabel & lampu)."""
    path = _path(db_path)
    kelas_list = ([_kelas_milik(dosen, kelas_id, path)]
                  if kelas_id is not None else daftar_kelas(dosen, path))
    hasil = []
    dilihat = set()
    for kelas in kelas_list:
        if not kelas:
            continue
        for anggota in db.daftar_anggota_kelas(kelas["id"], STATUS_AKTIF, path):
            nim = anggota["nim"]
            if nim in dilihat:
                continue
            dilihat.add(nim)
            nama_akun = nama_mahasiswa(nim, path)
            hasil.append(_ringkas_satu_mahasiswa(
                nim, nama_akun, kelas, path, nama_tampil=nama_akun))
    hasil.sort(key=lambda x: (x["nama"] or x["nim"]).lower())
    return hasil


def ringkasan_kelas_dosen(dosen: str, kelas_id: int | None = None,
                          db_path=None) -> dict:
    """Ringkasan agregat kelas; hanya dihitung penuh jika anggota >= 5."""
    daftar = daftar_mahasiswa_dosen(dosen, kelas_id, db_path)
    return lampu.hitung_ringkasan(daftar)


def ambil_ambang(dosen: str, kelas_id: int, db_path=None) -> dict:
    """Ambang peringatan kelas milik dosen (default bawaan bila belum ada)."""
    path = _path(db_path)
    if not _kelas_milik(dosen, kelas_id, path):
        return lampu.ambang_lengkap(None)
    return lampu.ambang_lengkap(db.ambil_ambang_peringatan(kelas_id, path))


def simpan_ambang(dosen: str, kelas_id: int, ambang: dict,
                  db_path=None) -> bool:
    path = _path(db_path)
    if not _kelas_milik(dosen, kelas_id, path):
        return False
    db.simpan_ambang_peringatan(kelas_id, ambang, path)
    return True


def kembalikan_ambang(dosen: str, kelas_id: int, db_path=None) -> bool:
    path = _path(db_path)
    if not _kelas_milik(dosen, kelas_id, path):
        return False
    db.reset_ambang_peringatan(kelas_id, path)
    return True


def perhatian_hari_ini(dosen: str, db_path=None) -> dict:
    """Hitungan kartu 'Perlu perhatian hari ini' untuk Beranda Dosen."""
    daftar = daftar_mahasiswa_dosen(dosen, None, db_path)
    ringkas = lampu.ringkas_perhatian(daftar)
    ringkas["menunggu"] = len(daftar_permintaan(dosen, None, db_path))
    ringkas["jumlah_kelas"] = len(daftar_kelas(dosen, db_path))
    return ringkas
