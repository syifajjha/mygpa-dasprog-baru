"""
perwalian.py — Meja Perwalian, Ruang Simulasi Bantuan, Lembar Bimbingan,
dan Peta Panas IP untuk dosen wali.

Aturan privasi (sama seperti Tahap 1, diperiksa di sisi server):
- Dosen hanya membaca data mahasiswa yang berstatus AKTIF di kelas miliknya.
- Mahasiswa hanya bisa melihat kiriman rencana miliknya sendiri.
- Dosen hanya bisa memberi status & komentar pada kiriman; isi rencana
  tidak pernah diubah.
- Setiap pembukaan data mahasiswa untuk dosen (kiriman, simulasi, lembar
  bimbingan, peta panas) dicatat ke tabel jejak_akses.
- Simulasi dan lembar bimbingan tidak pernah menulis data mahasiswa.
- Peta panas tidak memuat mahasiswa di luar kelas (memakai daftar anggota
  aktif yang sama dengan Tahap 1).
"""

from __future__ import annotations

import math
from pathlib import Path

import bantuan
import calc
import db
import kelas
import lampu
import pdf_export

# Status kiriman rencana
STATUS_MENUNGGU = "menunggu"
STATUS_DISETUJUI = "disetujui"
STATUS_PERLU_REVISI = "perlu_revisi"

LABEL_STATUS = {
    STATUS_MENUNGGU: "Menunggu",
    STATUS_DISETUJUI: "Disetujui",
    STATUS_PERLU_REVISI: "Perlu revisi",
}

CATATAN_RESMI = kelas.CATATAN_DATA_BUKAN_RESMI
MIN_ANGKAT_PETA_PANAS = 5  # dokumentasi; peta panas tetap per mahasiswa


def _path(db_path=None) -> Path:
    path = Path(db_path) if db_path else db.path_utama()
    db.siapkan_tabel_kelas(path)
    return path


def format_waktu(teks: str | None) -> str:
    from datetime import datetime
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
# SISI MAHASISWA: KIRIM RENCANA KE DOSEN WALI
# ---------------------------------------------------------------------------
def buat_ringkasan_rencana(daftar_mk: list[dict], sks_total: float | None,
                           target_ip: float | None,
                           ipk_sekarang: float | None = None,
                           sks_sekarang: float | None = None,
                           ipk_proyeksi: float | None = None) -> dict:
    """Menyusun objek rencana yang dikirim mahasiswa (hanya data teks/angka)."""
    mk_bersih = []
    for item in daftar_mk or []:
        nama = str(item.get("nama") or item.get("mata_kuliah") or "").strip()
        if not nama:
            continue
        try:
            sks = float(item.get("sks") or 0)
        except (TypeError, ValueError):
            sks = 0.0
        mk_bersih.append({
            "nama": nama,
            "sks": max(0.0, sks),
            "nilai_target": str(item.get("nilai_target")
                                or item.get("nilai") or "").strip(),
        })
    try:
        sks_total = (float(sks_total) if sks_total is not None
                     else sum(m["sks"] for m in mk_bersih))
    except (TypeError, ValueError):
        sks_total = sum(m["sks"] for m in mk_bersih)
    return {
        "mata_kuliah": mk_bersih,
        "sks_total": sks_total,
        "target_ip": (float(target_ip) if target_ip is not None else None),
        "ipk_sekarang": (float(ipk_sekarang) if ipk_sekarang is not None
                         else None),
        "sks_sekarang": (float(sks_sekarang) if sks_sekarang is not None
                         else None),
        "ipk_proyeksi": (float(ipk_proyeksi)
                         if ipk_proyeksi is not None else None),
    }


def kelas_aktif_mahasiswa(nim: str, db_path=None) -> list[dict]:
    """Kelas yang berstatus AKTIF untuk mahasiswa ini."""
    return [k for k in kelas.daftar_kelas_mahasiswa(nim, _path(db_path))
            if k.get("status") == kelas.STATUS_AKTIF]


def kirim_rencana(nim: str, kelas_id: int | None, daftar_mk: list[dict],
                  sks_total: float | None, target_ip: float | None,
                  catatan: str = "", ipk_sekarang: float | None = None,
                  sks_sekarang: float | None = None,
                  ipk_proyeksi: float | None = None,
                  db_path=None) -> dict:
    """Mahasiswa mengirim rencana semester depan ke dosen wali kelas aktifnya."""
    path = _path(db_path)
    kelas_aktif = kelas_aktif_mahasiswa(nim, path)
    if not kelas_aktif:
        return {"ok": False,
                "pesan": "Kamu belum berstatus aktif di kelas mana pun. "
                         "Bergabung dulu di menu Kelas Bimbingan."}
    pilihan = None
    if kelas_id is not None:
        pilihan = next((k for k in kelas_aktif if k["id"] == int(kelas_id)),
                       None)
        if not pilihan:
            return {"ok": False,
                    "pesan": "Kelas tidak ditemukan atau kamu bukan anggota "
                             "aktif kelas tersebut."}
    else:
        pilihan = kelas_aktif[0]

    rencana = buat_ringkasan_rencana(
        daftar_mk, sks_total, target_ip, ipk_sekarang, sks_sekarang,
        ipk_proyeksi)
    if not rencana["mata_kuliah"] and not rencana["sks_total"]:
        return {"ok": False,
                "pesan": "Belum ada rencana mata kuliah untuk dikirim."}

    kiriman_id = db.buat_kiriman_rencana(
        pilihan["id"], pilihan["dosen"], nim, rencana,
        str(catatan or "").strip(), path)
    return {"ok": True, "id": kiriman_id,
            "kelas": pilihan, "rencana": rencana}


def kiriman_mahasiswa(nim: str, db_path=None) -> list[dict]:
    """Semua kiriman milik mahasiswa ini (hanya miliknya sendiri)."""
    path = _path(db_path)
    hasil = []
    for baris in db.daftar_kiriman_rencana_mahasiswa(nim, path):
        kelas_baris = db.ambil_kelas(baris["kelas_id"], path)
        item = dict(baris)
        item["kelas_nama"] = (kelas_baris or {}).get("nama", "-")
        item["nama_dosen"] = _nama_dosen(baris.get("dosen", ""), path)
        item["label_status"] = LABEL_STATUS.get(
            baris.get("status"), baris.get("status"))
        item["waktu_tampil"] = format_waktu(baris.get("waktu"))
        item["waktu_balasan_tampil"] = format_waktu(
            baris.get("waktu_balasan"))
        hasil.append(item)
    return hasil


def kiriman_terbaru_mahasiswa(nim: str, db_path=None) -> dict | None:
    daftar = kiriman_mahasiswa(nim, db_path)
    return daftar[0] if daftar else None


def _nama_dosen(dosen: str, db_path=None) -> str:
    import auth
    akun = auth.SQLiteAuthStore(_path(db_path)).ambil_akun(
        auth.PERAN_DOSEN, dosen)
    return (akun or {}).get("nama") or dosen


# ---------------------------------------------------------------------------
# SISI DOSEN: DAFTAR & DETAIL KIRIMAN (hanya kelas miliknya)
# ---------------------------------------------------------------------------
def _kiriman_berhak(dosen: str, kiriman: dict, db_path=None) -> bool:
    """True bila dosen berhak melihat kiriman ini (server-side check)."""
    if not kiriman:
        return False
    if str(kiriman.get("dosen") or "").strip().lower() != \
            str(dosen or "").strip().lower():
        return False
    return kelas.dosen_boleh_melihat(dosen, kiriman.get("nim", ""), db_path)


def daftar_kiriman_dosen(dosen: str, status: str | None = None,
                         db_path=None) -> list[dict]:
    """Kiriman dari mahasiswa AKTIF di kelas dosen (opsional filter status)."""
    path = _path(db_path)
    hasil = []
    for baris in db.daftar_kiriman_rencana_dosen(dosen, path):
        if not kelas.dosen_boleh_melihat(dosen, baris.get("nim", ""), path):
            continue
        if status and status != "semua" and \
                baris.get("status") != status:
            continue
        item = dict(baris)
        item["nama_mahasiswa"] = kelas.nama_mahasiswa(baris["nim"], path)
        item["kelas_nama"] = (db.ambil_kelas(baris["kelas_id"], path)
                              or {}).get("nama", "-")
        item["label_status"] = LABEL_STATUS.get(
            baris.get("status"), baris.get("status"))
        item["waktu_tampil"] = format_waktu(baris.get("waktu"))
        hasil.append(item)
    return hasil


def jumlah_menunggu_dosen(dosen: str, db_path=None) -> int:
    return len(daftar_kiriman_dosen(dosen, STATUS_MENUNGGU, db_path))


def ambil_kiriman_untuk_dosen(dosen: str, kiriman_id: int,
                              catat: bool = True,
                              db_path=None) -> dict | None:
    """Detail satu kiriman untuk dosen (dengan catat jejak akses)."""
    path = _path(db_path)
    kiriman = db.ambil_kiriman_rencana(kiriman_id, path)
    if not _kiriman_berhak(dosen, kiriman, path):
        return None
    item = dict(kiriman)
    item["nama_mahasiswa"] = kelas.nama_mahasiswa(kiriman["nim"], path)
    item["kelas_nama"] = (db.ambil_kelas(kiriman["kelas_id"], path)
                          or {}).get("nama", "-")
    item["label_status"] = LABEL_STATUS.get(
        kiriman.get("status"), kiriman.get("status"))
    item["waktu_tampil"] = format_waktu(kiriman.get("waktu"))
    item["waktu_balasan_tampil"] = format_waktu(
        kiriman.get("waktu_balasan"))
    if catat:
        db.catat_jejak_akses(
            str(dosen).strip().lower(), kiriman["nim"],
            "Meja Perwalian", path)
        item["jejak_dicatat"] = True
    return item


def putuskan_kiriman(dosen: str, kiriman_id: int, status: str,
                     komentar: str, db_path=None) -> dict:
    """Dosen menyetujui / meminta revisi. Isi rencana TIDAK diubah."""
    path = _path(db_path)
    status_baku = str(status or "").strip().lower()
    if status_baku not in (STATUS_DISETUJUI, STATUS_PERLU_REVISI):
        return {"ok": False, "pesan": "Keputusan tidak dikenali."}
    kiriman = db.ambil_kiriman_rencana(kiriman_id, path)
    if not _kiriman_berhak(dosen, kiriman, path):
        return {"ok": False,
                "pesan": "Kamu tidak berhak memberi keputusan pada kiriman "
                         "ini."}
    komentar_bersih = str(komentar or "").strip()
    if status_baku == STATUS_PERLU_REVISI and not komentar_bersih:
        return {"ok": False,
                "pesan": "Tulis komentar revisi untuk mahasiswa."}
    berhasil = db.perbarui_kiriman_status(
        kiriman_id, dosen, status_baku, komentar_bersih, path)
    if not berhasil:
        return {"ok": False, "pesan": "Gagal menyimpan keputusan."}
    return {"ok": True, "status": status_baku,
            "label_status": LABEL_STATUS.get(status_baku, status_baku)}


# ---------------------------------------------------------------------------
# RUANG SIMULASI BANTUAN (hanya baca; tidak menulis data mahasiswa)
# ---------------------------------------------------------------------------
def data_simulasi_untuk_dosen(dosen: str, nim: str,
                              catat: bool = True,
                              db_path=None) -> dict | None:
    """Data model simulasi untuk satu mahasiswa aktif di kelas dosen.

    Tidak menulis apa pun ke database data mahasiswa; hanya membaca salinan.
    """
    path = _path(db_path)
    cek = kelas.keanggotaan_aktif_dosen(dosen, nim, path)
    if not cek:
        return None
    data = kelas.data_mahasiswa_untuk_dosen(
        dosen, nim, cek["kelas"]["id"], db_path=path, catat_detail=False)
    if data is None:
        return None
    daftar_mk = bantuan.daftar_mata_kuliah_bernilai(
        data.get("daftar_semester") or [], data.get("skala")
        or calc.SKALA_DEFAULT)
    if catat:
        db.catat_jejak_akses(
            str(dosen).strip().lower(), str(nim).strip().upper(),
            "Ruang Simulasi Bantuan", path)
    return {
        "mahasiswa": data,
        "daftar_mk": daftar_mk,
        "nama_mahasiswa": data["nama"],
        "nim": data["nim"],
        "kelas_id": data["kelas_id"],
    }


def jalankan_simulasi_untuk_dosen(dosen: str, nim: str, nama_mk: str,
                                  nilai_baru: str, db_path=None) -> dict | None:
    """Menjalankan simulasi di memori. None bila mahasiswa di luar kelas."""
    path = _path(db_path)
    cek = kelas.keanggotaan_aktif_dosen(dosen, nim, path)
    if not cek:
        return None
    data = kelas.data_mahasiswa_untuk_dosen(
        dosen, nim, cek["kelas"]["id"], db_path=path, catat_detail=False)
    if data is None:
        return None
    hasil = bantuan.simulasi_ubah_nilai(
        data.get("daftar_semester") or [], nama_mk, nilai_baru,
        skala=data.get("skala") or calc.SKALA_DEFAULT,
        target_ipk=data.get("target_ipk"))
    hasil["nama_mahasiswa"] = data["nama"]
    hasil["nim"] = data["nim"]
    hasil["saran_teks"] = bantuan.teks_saran_simulasi(
        hasil, data["nama"])
    return hasil


# ---------------------------------------------------------------------------
# LEMBAR BIMBINGAN (PDF A4 satu halaman)
# ---------------------------------------------------------------------------
def data_lembar_bimbingan(dosen: str, nim: str, db_path=None) -> dict | None:
    """Mengambil data untuk Lembar Bimbingan (mencatat jejak akses)."""
    path = _path(db_path)
    cek = kelas.keanggotaan_aktif_dosen(dosen, nim, path)
    if not cek:
        return None
    data = kelas.data_mahasiswa_untuk_dosen(
        dosen, nim, cek["kelas"]["id"], db_path=path, catat_detail=False)
    if data is None:
        return None
    db.catat_jejak_akses(
        str(dosen).strip().lower(), str(nim).strip().upper(),
        "Lembar Bimbingan", path)
    return {
        "data": data,
        "nama_dosen": _nama_dosen(dosen, path),
        "nama_mahasiswa": data["nama"],
        "nim": data["nim"],
        "kelas_nama": data["kelas_nama"],
    }


def buat_pdf_lembar_bimbingan(dosen: str, nim: str,
                              db_path=None) -> bytes | None:
    """Membuat PDF Lembar Bimbingan (None bila di luar kelas dosen)."""
    paket = data_lembar_bimbingan(dosen, nim, db_path)
    if paket is None:
        return None
    data = paket["data"]
    return pdf_export.build_lembar_bimbingan_pdf(
        profil=data.get("profil"),
        mahasiswa={"nama": data["nama"], "nim": data["nim"],
                   "kelas": data["kelas_nama"]},
        pengaturan={"skala": data.get("skala") or calc.SKALA_DEFAULT},
        semester=data.get("daftar_semester") or [],
        status_lampu={"status": data.get("status"),
                      "alasan": data.get("alasan") or []},
        target_ipk=data.get("target_ipk"),
        syarat_belum=data.get("syarat_belum") or [],
        nama_dosen=paket.get("nama_dosen", ""),
    )


# ---------------------------------------------------------------------------
# PETA PANAS IP (hanya anggota aktif di kelas milik dosen)
# ---------------------------------------------------------------------------
def data_peta_panas_dosen(dosen: str, kelas_id: int | None = None,
                          urutkan: str = "nama", db_path=None,
                          catat: bool = True) -> dict:
    """Peta Panas IP untuk mahasiswa aktif di kelas milik dosen.

    Urutan baris berdasarkan nama atau NIM (bukan IP) supaya tidak menjadi
    peringkat. Setiap mahasiswa yang datanya dibuka lewat peta dicatat ke
    jejak_akses.
    """
    path = _path(db_path)
    daftar = kelas.daftar_mahasiswa_dosen(dosen, kelas_id, path)
    hasil = bantuan.siapkan_peta_panas(daftar, urutkan=urutkan)
    if catat:
        for m in daftar:
            db.catat_jejak_akses(
                str(dosen).strip().lower(), m["nim"], "Peta Panas IP", path)
    return hasil
