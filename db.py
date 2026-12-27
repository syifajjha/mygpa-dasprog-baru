"""
db.py — Lapisan penyimpanan SQLite untuk aplikasi MyGPA.

Semua data pengguna (profil, pengaturan, semester, mata kuliah, nilai akhir)
disimpan di file database lokal `mygpa.db` yang dibuat otomatis saat aplikasi
pertama kali dijalankan. File ini tidak memakai Streamlit supaya bisa diuji
terpisah.

Struktur tabel:
- profil        : satu baris (id=1) berisi nama, prodi, target IPK
- pengaturan    : satu baris (id=1) berisi skala nilai & ambang huruf (JSON)
- semester      : daftar semester (nama, urutan)
- mata_kuliah   : mata kuliah milik suatu semester (nama, sks, nilai huruf)
- nilai_akhir   : satu baris (id=1) kalkulator nilai akhir (komponen JSON)
"""

from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path

import calc

# Lokasi file database. Bisa dioverride lewat environment variable MYGPA_DB
# (berguna untuk pengujian) — default di folder yang sama dengan db.py.
BASE_DIR = Path(__file__).resolve().parent
DB_PATH = Path(os.environ.get("MYGPA_DB", BASE_DIR / "mygpa.db"))


# ---------------------------------------------------------------------------
# KONEKSI & INISIALISASI TABEL
# ---------------------------------------------------------------------------
def koneksi(db_path: str | os.PathLike | None = None) -> sqlite3.Connection:
    """Membuka koneksi SQLite (foreign key aktif, baris bisa diakses by name)."""
    path = Path(db_path) if db_path else DB_PATH
    conn = sqlite3.connect(str(path), timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def siapkan_database(db_path: str | os.PathLike | None = None) -> None:
    """Membuat tabel bila belum ada + baris default profil/pengaturan."""
    with koneksi(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS profil (
                id         INTEGER PRIMARY KEY CHECK (id = 1),
                nama       TEXT    NOT NULL DEFAULT '',
                prodi      TEXT    NOT NULL DEFAULT '',
                target_ipk REAL    NOT NULL DEFAULT 3.50
            );

            CREATE TABLE IF NOT EXISTS pengaturan (
                id         INTEGER PRIMARY KEY CHECK (id = 1),
                skala_json TEXT NOT NULL,
                ambang_json TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS semester (
                id      INTEGER PRIMARY KEY AUTOINCREMENT,
                nama    TEXT    NOT NULL,
                urutan  INTEGER NOT NULL DEFAULT 1
            );

            CREATE TABLE IF NOT EXISTS mata_kuliah (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                semester_id INTEGER NOT NULL
                            REFERENCES semester(id) ON DELETE CASCADE,
                nama        TEXT    NOT NULL,
                sks         REAL    NOT NULL DEFAULT 0,
                nilai       TEXT    NOT NULL DEFAULT '-'
            );

            CREATE TABLE IF NOT EXISTS nilai_akhir (
                id            INTEGER PRIMARY KEY CHECK (id = 1),
                nama_mk       TEXT NOT NULL DEFAULT '',
                sks           REAL NOT NULL DEFAULT 0,
                komponen_json TEXT NOT NULL
            );
            """
        )
        # Baris default (dibuat sekali bila belum ada).
        conn.execute(
            "INSERT OR IGNORE INTO profil (id, nama, prodi, target_ipk) "
            "VALUES (1, '', '', 3.50)"
        )
        conn.execute(
            "INSERT OR IGNORE INTO pengaturan (id, skala_json, ambang_json) "
            "VALUES (1, ?, ?)",
            (json.dumps(calc.SKALA_DEFAULT), json.dumps(calc.AMBANG_DEFAULT)),
        )
        # Semua semester baru harus unik namanya; jangan sampai tabel kosong
        # menghalangi pengguna menambah semester pertama.
        jml = conn.execute("SELECT COUNT(*) FROM semester").fetchone()[0]
        if jml == 0:
            conn.execute(
                "INSERT INTO semester (nama, urutan) VALUES ('Semester 1', 1)"
            )


def _parse_json(teks: str, default):
    """Helper: parse JSON dengan aman, kembalikan default bila gagal."""
    try:
        return json.loads(teks)
    except (TypeError, ValueError):
        return default


# ---------------------------------------------------------------------------
# PROFIL
# ---------------------------------------------------------------------------
def ambil_profil(db_path=None) -> dict:
    """Mengembalikan profil pengguna: nama, prodi, target_ipk."""
    with koneksi(db_path) as conn:
        row = conn.execute("SELECT nama, prodi, target_ipk FROM profil WHERE id = 1").fetchone()
    if not row:
        return {"nama": "", "prodi": "", "target_ipk": 3.50}
    return {"nama": row["nama"], "prodi": row["prodi"],
            "target_ipk": float(row["target_ipk"])}


def simpan_profil(nama: str, prodi: str, target_ipk: float, db_path=None) -> None:
    """Menyimpan profil pengguna (satu baris)."""
    with koneksi(db_path) as conn:
        conn.execute(
            "INSERT INTO profil (id, nama, prodi, target_ipk) VALUES (1, ?, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET nama = excluded.nama, "
            "prodi = excluded.prodi, target_ipk = excluded.target_ipk",
            (str(nama or "").strip(), str(prodi or "").strip(),
             float(target_ipk or 0)),
        )


# ---------------------------------------------------------------------------
# PENGATURAN (SKALA NILAI & AMBANG HURUF)
# ---------------------------------------------------------------------------
def ambil_pengaturan(db_path=None) -> dict:
    """Mengembalikan {'skala': {...}, 'ambang': {...}}."""
    with koneksi(db_path) as conn:
        row = conn.execute("SELECT skala_json, ambang_json FROM pengaturan WHERE id = 1").fetchone()
    if not row:
        return {"skala": dict(calc.SKALA_DEFAULT),
                "ambang": dict(calc.AMBANG_DEFAULT)}
    skala = _parse_json(row["skala_json"], dict(calc.SKALA_DEFAULT))
    ambang = _parse_json(row["ambang_json"], dict(calc.AMBANG_DEFAULT))
    return {"skala": {str(k): float(v) for k, v in skala.items()},
            "ambang": {str(k): float(v) for k, v in ambang.items()}}


def simpan_pengaturan(skala: dict, ambang: dict, db_path=None) -> None:
    """Menyimpan skala nilai dan ambang huruf ke database."""
    with koneksi(db_path) as conn:
        conn.execute(
            "INSERT INTO pengaturan (id, skala_json, ambang_json) VALUES (1, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET skala_json = excluded.skala_json, "
            "ambang_json = excluded.ambang_json",
            (json.dumps({str(k): float(v) for k, v in skala.items()}),
             json.dumps({str(k): float(v) for k, v in ambang.items()})),
        )


# ---------------------------------------------------------------------------
# SEMESTER
# ---------------------------------------------------------------------------
def ambil_semester(db_path=None) -> list[dict]:
    """Semua semester, terurut dari urutan lalu id."""
    with koneksi(db_path) as conn:
        rows = conn.execute(
            "SELECT id, nama, urutan FROM semester ORDER BY urutan, id"
        ).fetchall()
    return [dict(r) for r in rows]


def tambah_semester(nama: str, db_path=None) -> int:
    """Menambah semester baru; mengembalikan id-nya."""
    nama = str(nama or "").strip()
    with koneksi(db_path) as conn:
        urutan = conn.execute(
            "SELECT COALESCE(MAX(urutan), 0) + 1 FROM semester"
        ).fetchone()[0]
        cur = conn.execute(
            "INSERT INTO semester (nama, urutan) VALUES (?, ?)", (nama, urutan)
        )
        return int(cur.lastrowid)


def hapus_semester(semester_id: int, db_path=None) -> None:
    """Menghapus semester beserta seluruh mata kuliahnya (ON DELETE CASCADE)."""
    with koneksi(db_path) as conn:
        conn.execute("DELETE FROM semester WHERE id = ?", (int(semester_id),))


# ---------------------------------------------------------------------------
# MATA KULIAH
# ---------------------------------------------------------------------------
def ambil_mata_kuliah(semester_id: int, db_path=None) -> list[dict]:
    """Daftar mata kuliah milik satu semester (urut id)."""
    with koneksi(db_path) as conn:
        rows = conn.execute(
            "SELECT id, semester_id, nama, sks, nilai FROM mata_kuliah "
            "WHERE semester_id = ? ORDER BY id",
            (int(semester_id),),
        ).fetchall()
    return [dict(r) for r in rows]


def tambah_mata_kuliah(semester_id: int, nama: str, sks: float,
                       nilai: str = "-", db_path=None) -> int:
    """Menambah mata kuliah pada semester; mengembalikan id barisnya."""
    nilai = (str(nilai or "-").strip().upper() or "-")
    with koneksi(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO mata_kuliah (semester_id, nama, sks, nilai) "
            "VALUES (?, ?, ?, ?)",
            (int(semester_id), str(nama or "").strip(), float(sks or 0), nilai),
        )
        return int(cur.lastrowid)


def perbarui_mata_kuliah(mk_id: int, nama: str | None = None,
                         sks: float | None = None,
                         nilai: str | None = None, db_path=None) -> None:
    """Mengubah sebagian kolom mata kuliah (null berarti tidak diubah)."""
    with koneksi(db_path) as conn:
        row = conn.execute(
            "SELECT nama, sks, nilai FROM mata_kuliah WHERE id = ?", (int(mk_id),)
        ).fetchone()
        if not row:
            return
        nama_baru = row["nama"] if nama is None else str(nama).strip()
        sks_baru = float(row["sks"]) if sks is None else float(sks or 0)
        nilai_baru = (row["nilai"] if nilai is None
                      else (str(nilai).strip().upper() or "-"))
        conn.execute(
            "UPDATE mata_kuliah SET nama = ?, sks = ?, nilai = ? WHERE id = ?",
            (nama_baru, sks_baru, nilai_baru, int(mk_id)),
        )


def hapus_mata_kuliah(mk_id: int, db_path=None) -> None:
    """Menghapus satu mata kuliah."""
    with koneksi(db_path) as conn:
        conn.execute("DELETE FROM mata_kuliah WHERE id = ?", (int(mk_id),))


def ambil_semua_data(db_path=None) -> list[dict]:
    """Semua semester beserta daftar mata kuliahnya (format siap untuk calc)."""
    hasil = []
    for sem in ambil_semester(db_path):
        hasil.append({
            "id": sem["id"],
            "nama": sem["nama"],
            "mk": [
                {"id": mk["id"], "nama": mk["nama"], "sks": mk["sks"],
                 "nilai": mk["nilai"]}
                for mk in ambil_mata_kuliah(sem["id"], db_path)
            ],
        })
    return hasil


# ---------------------------------------------------------------------------
# NILAI AKHIR (KALKULATOR KOMPONEN)
# ---------------------------------------------------------------------------
def ambil_nilai_akhir(db_path=None) -> dict:
    """Mengembalikan {'nama_mk', 'sks', 'komponen': [...]}."""
    with koneksi(db_path) as conn:
        row = conn.execute(
            "SELECT nama_mk, sks, komponen_json FROM nilai_akhir WHERE id = 1"
        ).fetchone()
    if not row:
        # Komponen awal: empat komponen umum dengan bobot total 100%.
        return {
            "nama_mk": "",
            "sks": 0.0,
            "komponen": [
                {"nama": "Tugas", "bobot": 20, "nilai": None},
                {"nama": "Kuis", "bobot": 15, "nilai": None},
                {"nama": "UTS", "bobot": 30, "nilai": None},
                {"nama": "UAS", "bobot": 35, "nilai": None},
            ],
        }
    return {
        "nama_mk": row["nama_mk"],
        "sks": float(row["sks"]),
        "komponen": _parse_json(row["komponen_json"], []),
    }


def simpan_nilai_akhir(nama_mk: str, sks: float, komponen: list[dict],
                       db_path=None) -> None:
    """Menyimpan kalkulator nilai akhir (satu baris, id=1)."""
    with koneksi(db_path) as conn:
        conn.execute(
            "INSERT INTO nilai_akhir (id, nama_mk, sks, komponen_json) "
            "VALUES (1, ?, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET nama_mk = excluded.nama_mk, "
            "sks = excluded.sks, komponen_json = excluded.komponen_json",
            (str(nama_mk or "").strip(), float(sks or 0),
             json.dumps(komponen or [])),
        )


# ---------------------------------------------------------------------------
# EKSPOR / IMPOR SEMUA DATA (maskot JSON untuk menu Data)
# ---------------------------------------------------------------------------
def ekspor_semua(db_path=None) -> dict:
    """Mengambil seluruh data untuk diunduh sebagai JSON."""
    return {
        "aplikasi": "MyGPA",
        "versi": 1,
        "profil": ambil_profil(db_path),
        "pengaturan": ambil_pengaturan(db_path),
        "semester": ambil_semua_data(db_path),
        "nilai_akhir": ambil_nilai_akhir(db_path),
    }


def impor_semua(data: dict, db_path=None) -> None:
    """Mengganti seluruh isi database dengan data hasil ekspor (JSON)."""
    if not isinstance(data, dict):
        raise ValueError("Format data tidak dikenali (harus objek JSON).")

    profil = data.get("profil") or {}
    pengaturan = data.get("pengaturan") or {}
    if not isinstance(profil, dict) or not isinstance(pengaturan, dict):
        raise ValueError("Bagian profil/pengaturan pada data tidak valid.")

    skala = pengaturan.get("skala") or calc.SKALA_DEFAULT
    ambang = pengaturan.get("ambang") or calc.AMBANG_DEFAULT
    if not isinstance(skala, dict) or not isinstance(ambang, dict):
        raise ValueError("Skala atau ambang nilai tidak valid.")
    try:
        skala = {str(k): float(v) for k, v in skala.items()}
        ambang = {str(k): float(v) for k, v in ambang.items()}
    except (TypeError, ValueError):
        raise ValueError("Skala atau ambang nilai berisi angka yang tidak valid.")

    semester_list = data.get("semester")
    if not isinstance(semester_list, list):
        raise ValueError("Bagian semester pada data tidak valid.")

    na = data.get("nilai_akhir") or {}
    if not isinstance(na, dict):
        raise ValueError("Bagian nilai_akhir pada data tidak valid.")

    with koneksi(db_path) as conn:
        # Ganti isi tabel satu per satu dalam satu transaksi.
        conn.execute("DELETE FROM mata_kuliah")
        conn.execute("DELETE FROM semester")
        for urutan, sem in enumerate(semester_list, start=1):
            if not isinstance(sem, dict):
                raise ValueError("Data semester tidak valid.")
            nama_sem = str(sem.get("nama", f"Semester {urutan}") or f"Semester {urutan}")
            cur = conn.execute(
                "INSERT INTO semester (nama, urutan) VALUES (?, ?)",
                (nama_sem, urutan),
            )
            sem_id = cur.lastrowid
            for mk in sem.get("mk", []) or []:
                if not isinstance(mk, dict):
                    raise ValueError("Data mata kuliah tidak valid.")
                try:
                    sks = float(mk.get("sks", 0) or 0)
                except (TypeError, ValueError):
                    sks = 0.0
                nilai = str(mk.get("nilai", "-") or "-").strip().upper() or "-"
                conn.execute(
                    "INSERT INTO mata_kuliah (semester_id, nama, sks, nilai) "
                    "VALUES (?, ?, ?, ?)",
                    (sem_id, str(mk.get("nama", "") or "").strip(),
                     max(0.0, sks), nilai),
                )

        conn.execute(
            "INSERT INTO profil (id, nama, prodi, target_ipk) VALUES (1, ?, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET nama = excluded.nama, "
            "prodi = excluded.prodi, target_ipk = excluded.target_ipk",
            (str(profil.get("nama", "") or "").strip(),
             str(profil.get("prodi", "") or "").strip(),
             float(profil.get("target_ipk", 3.50) or 0)),
        )
        conn.execute(
            "INSERT INTO pengaturan (id, skala_json, ambang_json) VALUES (1, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET skala_json = excluded.skala_json, "
            "ambang_json = excluded.ambang_json",
            (json.dumps(skala), json.dumps(ambang)),
        )
        komponen = na.get("komponen") if isinstance(na.get("komponen"), list) else []
        conn.execute(
            "INSERT INTO nilai_akhir (id, nama_mk, sks, komponen_json) "
            "VALUES (1, ?, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET nama_mk = excluded.nama_mk, "
            "sks = excluded.sks, komponen_json = excluded.komponen_json",
            (str(na.get("nama_mk", "") or "").strip(),
             float(na.get("sks", 0) or 0), json.dumps(komponen)),
        )


def reset_semua(db_path=None) -> None:
    """Mengembalikan database ke kondisi awal (kosong dengan Semester 1)."""
    with koneksi(db_path) as conn:
        conn.execute("DELETE FROM mata_kuliah")
        conn.execute("DELETE FROM semester")
        conn.execute("DELETE FROM nilai_akhir")
        conn.execute("DELETE FROM profil")
        conn.execute("DELETE FROM pengaturan")
    siapkan_database(db_path)


# ---------------------------------------------------------------------------
# TAMBAHAN: SETELAN STUDI & DASHBOARD (target SKS kelulusan, mode tampilan)
# ---------------------------------------------------------------------------
def siapkan_tabel_studi(db_path=None) -> None:
    """Membuat tabel pengaturan studi (dipanggil dari app.py, tidak mengubah
    siapkan_database yang lama)."""
    with koneksi(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS pengaturan_studi (
                id             INTEGER PRIMARY KEY CHECK (id = 1),
                target_sks     REAL,
                mode_tampilan  TEXT    NOT NULL DEFAULT 'Ringkas',
                tampil_metrik  INTEGER NOT NULL DEFAULT 1,
                tampil_catatan INTEGER NOT NULL DEFAULT 1,
                tampil_progres INTEGER NOT NULL DEFAULT 1,
                tampil_tren    INTEGER NOT NULL DEFAULT 1
            )
            """
        )


def ambil_setelan_studi(db_path=None) -> dict:
    """Mengembalikan setelan studi: target_sks (None bila belum diisi) dan
    preferensi tampilan Dashboard."""
    with koneksi(db_path) as conn:
        row = conn.execute(
            "SELECT target_sks, mode_tampilan, tampil_metrik, tampil_catatan, "
            "tampil_progres, tampil_tren FROM pengaturan_studi WHERE id = 1"
        ).fetchone()
    if not row:
        return {
            "target_sks": None,
            "mode_tampilan": "Ringkas",
            "tampil_metrik": True,
            "tampil_catatan": True,
            "tampil_progres": True,
            "tampil_tren": True,
        }
    return {
        "target_sks": (float(row["target_sks"])
                       if row["target_sks"] is not None else None),
        "mode_tampilan": row["mode_tampilan"] or "Ringkas",
        "tampil_metrik": bool(row["tampil_metrik"]),
        "tampil_catatan": bool(row["tampil_catatan"]),
        "tampil_progres": bool(row["tampil_progres"]),
        "tampil_tren": bool(row["tampil_tren"]),
    }


def simpan_setelan_studi(target_sks: float | None, mode_tampilan: str,
                         tampil_metrik: bool, tampil_catatan: bool,
                         tampil_progres: bool, tampil_tren: bool,
                         db_path=None) -> None:
    """Menyimpan setelan studi & preferensi tampilan Dashboard."""
    nilai_target = None
    if target_sks is not None:
        try:
            if float(target_sks) > 0:
                nilai_target = float(target_sks)
        except (TypeError, ValueError):
            nilai_target = None
    with koneksi(db_path) as conn:
        conn.execute(
            "INSERT INTO pengaturan_studi (id, target_sks, mode_tampilan, "
            "tampil_metrik, tampil_catatan, tampil_progres, tampil_tren) "
            "VALUES (1, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET target_sks = excluded.target_sks, "
            "mode_tampilan = excluded.mode_tampilan, "
            "tampil_metrik = excluded.tampil_metrik, "
            "tampil_catatan = excluded.tampil_catatan, "
            "tampil_progres = excluded.tampil_progres, "
            "tampil_tren = excluded.tampil_tren",
            (nilai_target, str(mode_tampilan or "Ringkas"),
             int(bool(tampil_metrik)), int(bool(tampil_catatan)),
             int(bool(tampil_progres)), int(bool(tampil_tren))),
        )


def ambil_semua_nilai_urut(db_path=None) -> list[dict]:
    """Semua semester + mata kuliah dalam format siap pakai untuk calc."""
    return ambil_semua_data(db_path)
