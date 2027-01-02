"""
tindak.py — Catatan & Tindak Lanjut, Pengumuman, Jejak Akses, dan Ekspor
rekap kelas untuk dosen wali.

Semua fungsi memeriksa hak akses di sisi server:
- Catatan & tindak lanjut hanya milik dosen yang menulisnya.
- Pengumuman hanya untuk anggota aktif kelas yang diumumkan.
- Jejak akses hanya menampilkan catatan milik dosen sendiri (tabel yang sama
  dengan tampilan mahasiswa "Siapa yang membuka datamu").
- Ekspor hanya anggota aktif kelas milik dosen dan mencatat jejak akses.
"""

from __future__ import annotations

from pathlib import Path

import calc
import db
import excel_export
import kelas
import pdf_export
import waktu

CATATAN_RESMI = kelas.CATATAN_DATA_BUKAN_RESMI
PERINGATAN_EKSPOR = (
    "File ini berisi data pribadi mahasiswa, simpan dan bagikan dengan "
    "hati-hati."
)
JENIS_CATATAN = ("Pertemuan", "Telepon/WhatsApp", "Catatan Akademik",
                 "Lainnya")
STATUS_TINDAK = ("Belum", "Proses", "Selesai")


def _path(db_path=None) -> Path:
    path = Path(db_path) if db_path else db.path_utama()
    db.siapkan_tabel_kelas(path)
    return path


def format_waktu(teks: str | None) -> str:
    """Format waktu/tanggal ke WIB; tanggal WIB ditampilkan tanpa jam."""
    if not teks:
        return "-"
    teks_bersih = str(teks).strip()
    if len(teks_bersih) == 10 and teks_bersih[4:5] == "-":
        dt = waktu.parse_waktu(teks_bersih)
        if dt is not None:
            return f"{dt.strftime('%d/%m/%Y')} {waktu.LABEL_WIB}"
    return waktu.format_waktu_wib(teks_bersih)


def _nama_mahasiswa(nim: str, db_path=None) -> str:
    return kelas.nama_mahasiswa(nim, _path(db_path))


# ---------------------------------------------------------------------------
# CATATAN PERTEMUAN (hanya dosen penulis)
# ---------------------------------------------------------------------------
def _kelas_berhak(dosen: str, kelas_id: int, db_path=None) -> dict | None:
    kelas_baris = db.ambil_kelas(int(kelas_id), _path(db_path))
    if not kelas_baris:
        return None
    if kelas_baris["dosen"] != str(dosen or "").strip().lower():
        return None
    return kelas_baris


def tambah_catatan(dosen: str, kelas_id: int, nim: str, tanggal: str,
                   jenis: str, isi: str, db_path=None) -> dict:
    """Menyimpan catatan pertemuan untuk mahasiswa aktif di kelas dosen."""
    path = _path(db_path)
    kelas_baris = _kelas_berhak(dosen, kelas_id, path)
    if not kelas_baris:
        return {"ok": False,
                "pesan": "Kelas tidak ditemukan atau bukan milikmu."}
    anggota = db.ambil_keanggotaan(kelas_id, nim, path)
    if not anggota or anggota["status"] != kelas.STATUS_AKTIF:
        return {"ok": False,
                "pesan": "Mahasiswa tidak berstatus aktif di kelas ini."}
    tanggal_bersih = str(tanggal or "").strip()
    if not tanggal_bersih:
        tanggal_bersih = waktu.sekarang_wib().strftime("%Y-%m-%d")
    isi_bersih = str(isi or "").strip()
    if not isi_bersih:
        return {"ok": False, "pesan": "Isi catatan belum diisi."}
    jenis_bersih = str(jenis or "Pertemuan").strip()
    if jenis_bersih not in JENIS_CATATAN:
        jenis_bersih = "Lainnya"
    catatan_id = db.buat_catatan_bimbingan(
        dosen, kelas_id, nim, tanggal_bersih, jenis_bersih, isi_bersih,
        path)
    return {"ok": True, "id": catatan_id}


def daftar_catatan_dosen(dosen: str, nim: str | None = None,
                         db_path=None) -> list[dict]:
    """Catatan milik dosen ini saja (tidak pernah melihat catatan dosen lain)."""
    path = _path(db_path)
    if nim:
        nim_bersih = str(nim).strip().upper()
        cek = kelas.keanggotaan_aktif_dosen(dosen, nim_bersih, path)
        if not cek:
            return []
    hasil = []
    for baris in db.daftar_catatan_bimbingan(dosen, nim, path):
        item = dict(baris)
        item["nama_mahasiswa"] = _nama_mahasiswa(baris["nim"], path)
        item["tanggal_tampil"] = format_waktu(baris.get("tanggal"))
        hasil.append(item)
    return hasil


def hapus_catatan(dosen: str, catatan_id: int, db_path=None) -> bool:
    path = _path(db_path)
    catatan = db.ambil_catatan_bimbingan(catatan_id, path)
    if not catatan or catatan["dosen"] != str(dosen or "").strip().lower():
        return False
    return db.hapus_catatan_bimbingan(catatan_id, dosen, path)


# ---------------------------------------------------------------------------
# TINDAK LANJUT (Belum / Proses / Selesai + tenggat opsional)
# ---------------------------------------------------------------------------
def tambah_tindak_lanjut(dosen: str, kelas_id: int, nim: str, isi: str,
                         tenggat: str = "", db_path=None) -> dict:
    path = _path(db_path)
    if not _kelas_berhak(dosen, kelas_id, path):
        return {"ok": False,
                "pesan": "Kelas tidak ditemukan atau bukan milikmu."}
    anggota = db.ambil_keanggotaan(kelas_id, nim, path)
    if not anggota or anggota["status"] != kelas.STATUS_AKTIF:
        return {"ok": False,
                "pesan": "Mahasiswa tidak berstatus aktif di kelas ini."}
    isi_bersih = str(isi or "").strip()
    if not isi_bersih:
        return {"ok": False, "pesan": "Isi tindak lanjut belum diisi."}
    tid = db.buat_tindak_lanjut(
        dosen, kelas_id, nim, isi_bersih, str(tenggat or "").strip(), path)
    return {"ok": True, "id": tid}


def daftar_tindak_lanjut_dosen(dosen: str, nim: str | None = None,
                               db_path=None) -> list[dict]:
    path = _path(db_path)
    if nim:
        nim_bersih = str(nim).strip().upper()
        if not kelas.keanggotaan_aktif_dosen(dosen, nim_bersih, path):
            return []
    hasil = []
    for baris in db.daftar_tindak_lanjut(dosen, nim, path):
        item = dict(baris)
        item["nama_mahasiswa"] = _nama_mahasiswa(baris["nim"], path)
        item["tenggat_tampil"] = (format_waktu(baris.get("tenggat"))
                                  if baris.get("tenggat") else "-")
        hasil.append(item)
    return hasil


def perbarui_tindak_lanjut(dosen: str, tindak_id: int, isi: str | None = None,
                           status: str | None = None,
                           tenggat: str | None = None,
                           db_path=None) -> dict:
    path = _path(db_path)
    lama = db.ambil_tindak_lanjut(tindak_id, path)
    if not lama or lama["dosen"] != str(dosen or "").strip().lower():
        return {"ok": False, "pesan": "Tindak lanjut tidak ditemukan."}
    if status is not None and str(status).strip() not in STATUS_TINDAK:
        return {"ok": False, "pesan": "Status tidak dikenali."}
    berhasil = db.perbarui_tindak_lanjut(
        tindak_id, dosen, isi, status, tenggat, path)
    return {"ok": bool(berhasil),
            "pesan": "" if berhasil else "Gagal memperbarui tindak lanjut."}


def hapus_tindak_lanjut(dosen: str, tindak_id: int, db_path=None) -> bool:
    path = _path(db_path)
    lama = db.ambil_tindak_lanjut(tindak_id, path)
    if not lama or lama["dosen"] != str(dosen or "").strip().lower():
        return False
    return db.hapus_tindak_lanjut(tindak_id, dosen, path)


def jumlah_tindak_belum_selesai(dosen: str, db_path=None) -> int:
    daftar = daftar_tindak_lanjut_dosen(dosen, None, db_path)
    return sum(1 for t in daftar if t.get("status") != "Selesai")


# ---------------------------------------------------------------------------
# PENGUMUMAN (satu arah, hanya anggota aktif, bisa ditutup per mahasiswa)
# ---------------------------------------------------------------------------
def buat_pengumuman(dosen: str, kelas_id: int, judul: str, isi: str,
                    berlaku: str = "", db_path=None) -> dict:
    path = _path(db_path)
    if not _kelas_berhak(dosen, kelas_id, path):
        return {"ok": False,
                "pesan": "Kelas tidak ditemukan atau bukan milikmu."}
    judul_bersih = str(judul or "").strip()
    isi_bersih = str(isi or "").strip()
    if not judul_bersih:
        return {"ok": False, "pesan": "Judul pengumuman belum diisi."}
    if not isi_bersih:
        return {"ok": False, "pesan": "Isi pengumuman belum diisi."}
    pid = db.buat_pengumuman(kelas_id, dosen, judul_bersih, isi_bersih,
                             str(berlaku or "").strip(), path)
    return {"ok": True, "id": pid}


def daftar_pengumuman_dosen(dosen: str, db_path=None) -> list[dict]:
    path = _path(db_path)
    hasil = []
    for baris in db.daftar_pengumuman_dosen(dosen, path):
        item = dict(baris)
        kelas_baris = db.ambil_kelas(baris["kelas_id"], path)
        item["kelas_nama"] = (kelas_baris or {}).get("nama", "-")
        item["berlaku_tampil"] = format_waktu(baris.get("berlaku"))
        item["dibuat_tampil"] = format_waktu(baris.get("dibuat"))
        hasil.append(item)
    return hasil


def hapus_pengumuman(dosen: str, pengumuman_id: int, db_path=None) -> bool:
    path = _path(db_path)
    data = db.ambil_pengumuman(pengumuman_id, path)
    if not data or data["dosen"] != str(dosen or "").strip().lower():
        return False
    return db.hapus_pengumuman(pengumuman_id, dosen, path)


def pengumuman_untuk_mahasiswa(nim: str, db_path=None) -> list[dict]:
    """Pengumuman yang terlihat mahasiswa (hanya dari kelas aktif & belum
    ditutup oleh mahasiswa tersebut)."""
    path = _path(db_path)
    hasil = []
    for baris in db.pengumuman_untuk_mahasiswa(nim, path):
        item = dict(baris)
        item["nama_dosen"] = _nama_dosen(baris.get("dosen", ""), path)
        item["kelas_nama"] = (db.ambil_kelas(baris["kelas_id"], path)
                              or {}).get("nama", "-")
        item["berlaku_tampil"] = format_waktu(baris.get("berlaku"))
        hasil.append(item)
    return hasil


def tutup_pengumuman(pengumuman_id: int, nim: str, db_path=None) -> bool:
    return db.tutup_pengumuman(pengumuman_id, nim, _path(db_path))


def _nama_dosen(dosen: str, db_path=None) -> str:
    import auth
    akun = auth.SQLiteAuthStore(_path(db_path)).ambil_akun(
        auth.PERAN_DOSEN, dosen)
    return (akun or {}).get("nama") or dosen


# ---------------------------------------------------------------------------
# JEJAK AKSES (tabel yang sama dengan sisi mahasiswa) + filter tanggal
# ---------------------------------------------------------------------------
def jejak_akses_dosen(dosen: str, mulai: str | None = None,
                      selesai: str | None = None, db_path=None) -> list[dict]:
    path = _path(db_path)
    mulai_bersih = str(mulai or "").strip() or None
    selesai_bersih = str(selesai or "").strip() or None
    hasil = []
    for baris in db.jejak_akses_dosen_rentang(
            dosen, mulai_bersih, selesai_bersih, path):
        item = dict(baris)
        item["nama_mahasiswa"] = _nama_mahasiswa(baris.get("mahasiswa", ""),
                                                 path)
        item["waktu_tampil"] = format_waktu(baris.get("waktu"))
        item["tanggal"] = (waktu.tanggal_wib(baris.get("waktu"))
                           or str(baris.get("waktu") or "")[:10])
        hasil.append(item)
    return hasil


def konversi_filter_tanggal(nilai) -> str | None:
    """Mengubah input tanggal Streamlit / teks YYYY-MM-DD menjadi teks."""
    if nilai is None:
        return None
    if hasattr(nilai, "strftime"):
        return nilai.strftime("%Y-%m-%d")
    teks = str(nilai).strip()
    return teks or None


# ---------------------------------------------------------------------------
# EKSPOR REKAP KELAS (Excel + PDF, tanpa peringkat, catat jejak akses)
# ---------------------------------------------------------------------------
def data_ekspor_kelas(dosen: str, kelas_id: int | None = None,
                      db_path=None) -> dict | None:
    """Data rekap kelas (hanya anggota aktif kelas milik dosen).

    Mencatat jejak_akses untuk tiap mahasiswa yang datanya diekspor.
    """
    path = _path(db_path)
    if not kelas.daftar_kelas(dosen, path):
        return None
    if kelas_id is not None and not _kelas_berhak(dosen, kelas_id, path):
        return None
    daftar = kelas.daftar_mahasiswa_dosen(dosen, kelas_id, path)
    per_semester = {}
    for m in daftar:
        for titik in m.get("rekap") or []:
            nama_sem = str(titik.get("nama") or "").strip()
            if not nama_sem:
                continue
            per_semester.setdefault(nama_sem, {})
            per_semester[nama_sem][m["nim"]] = titik.get("ip")
    tindak = daftar_tindak_lanjut_dosen(dosen, None, path)
    nama_kelas = "-"
    if kelas_id is not None:
        kelas_baris = db.ambil_kelas(kelas_id, path)
        nama_kelas = (kelas_baris or {}).get("nama", "-")
    elif daftar:
        nama_kelas = daftar[0].get("kelas_nama", "-")
    for m in daftar:
        db.catat_jejak_akses(
            str(dosen).strip().lower(), m["nim"], "Ekspor Kelas", path)
    return {
        "nama_kelas": nama_kelas,
        "nama_dosen": _nama_dosen(dosen, path),
        "daftar": daftar,
        "per_semester": per_semester,
        "tindak_lanjut": tindak,
    }


def buat_excel_rekap_kelas(dosen: str, kelas_id: int | None = None,
                           db_path=None) -> bytes | None:
    paket = data_ekspor_kelas(dosen, kelas_id, db_path)
    if paket is None:
        return None
    return excel_export.build_rekap_kelas_excel(
        paket["daftar"], paket["per_semester"], paket["tindak_lanjut"],
        nama_kelas=paket["nama_kelas"], nama_dosen=paket["nama_dosen"])


def buat_pdf_rekap_kelas(dosen: str, kelas_id: int | None = None,
                         db_path=None) -> bytes | None:
    paket = data_ekspor_kelas(dosen, kelas_id, db_path)
    if paket is None:
        return None
    return pdf_export.build_rekap_kelas_pdf(
        paket["daftar"], paket["per_semester"], paket["tindak_lanjut"],
        nama_kelas=paket["nama_kelas"], nama_dosen=paket["nama_dosen"])
