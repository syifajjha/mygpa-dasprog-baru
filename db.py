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

import contextvars
import json
import os
import re
import sqlite3
from datetime import datetime
from pathlib import Path

import calc

# Lokasi file database. Bisa dioverride lewat environment variable MYGPA_DB
# (berguna untuk pengujian) — default di folder yang sama dengan db.py.
BASE_DIR = Path(__file__).resolve().parent

# Database aktif per sesi (contextvar) supaya sesi mahasiswa yang login
# tidak saling menimpa dengan sesi tamu saat berjalan bersamaan.
_DB_AKTIF: contextvars.ContextVar = contextvars.ContextVar(
    "mygpa_db_aktif", default=None)
_DB_BAWAAN = BASE_DIR / "mygpa.db"
DB_PATH = Path(os.environ.get("MYGPA_DB", _DB_BAWAAN))


def path_utama() -> Path:
    """Path database utama (akun, sesi login, dan data tamu/legacy)."""
    env = os.environ.get("MYGPA_DB")
    if env:
        return Path(env)
    return Path(DB_PATH)


def db_aktif() -> Path:
    """Path database yang sedang dipakai sesi ini."""
    pilihan = _DB_AKTIF.get()
    if pilihan is not None:
        return Path(pilihan)
    return path_utama()


def path_data_akun(peran: str, id_user: str) -> Path:
    """Path database data akademik milik satu akun pengguna."""
    peran_bersih = re.sub(r"[^a-z]", "", str(peran or "").lower()) or "akun"
    id_bersih = re.sub(r"[^A-Za-z0-9._-]", "_", str(id_user or "")) or "user"
    folder = path_utama().parent / "data_pengguna"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / f"{peran_bersih}_{id_bersih}.db"


def atur_db_aktif(db_path: str | os.PathLike | None = None) -> None:
    """Mengganti database aktif sesi ini. Tanpa argumen => database utama."""
    _DB_AKTIF.set(Path(db_path) if db_path else None)


# ---------------------------------------------------------------------------
# KONEKSI & INISIALISASI TABEL
# ---------------------------------------------------------------------------
def koneksi(db_path: str | os.PathLike | None = None) -> sqlite3.Connection:
    """Membuka koneksi SQLite (foreign key aktif, baris bisa diakses by name)."""
    path = Path(db_path) if db_path else db_aktif()
    path.parent.mkdir(parents=True, exist_ok=True)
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
                target_ipk REAL    NOT NULL DEFAULT 3.50,
                fakultas   TEXT    NOT NULL DEFAULT ''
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
            CREATE TABLE IF NOT EXISTS nilai_akhir_mk (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                nama_mk       TEXT NOT NULL DEFAULT '',
                sks           REAL NOT NULL DEFAULT 0,
                komponen_json TEXT NOT NULL,
                dibuat        TEXT NOT NULL DEFAULT ''
            );
            """
        )
        # Database lama: tambahkan kolom fakultas bila belum ada.
        kolom_profil = {r[1] for r in conn.execute("PRAGMA table_info(profil)")}
        if "fakultas" not in kolom_profil:
            conn.execute(
                "ALTER TABLE profil ADD COLUMN fakultas TEXT NOT NULL DEFAULT ''"
            )
        # Migrasi tabel semester lama: kolom jenis (biasa / antara).
        kolom_sem = {r[1] for r in conn.execute("PRAGMA table_info(semester)")}
        if "jenis" not in kolom_sem:
            conn.execute(
                "ALTER TABLE semester ADD COLUMN jenis TEXT NOT NULL DEFAULT 'biasa'"
            )
        # Migrasi nilai_akhir baris lama ke tabel multi-MK.
        try:
            lama = conn.execute(
                "SELECT nama_mk, sks, komponen_json FROM nilai_akhir WHERE id = 1"
            ).fetchone()
            if lama and (lama["nama_mk"] or lama["komponen_json"]):
                sudah = conn.execute(
                    "SELECT COUNT(*) FROM nilai_akhir_mk"
                ).fetchone()[0]
                if sudah == 0:
                    conn.execute(
                        "INSERT INTO nilai_akhir_mk (nama_mk, sks, "
                        "komponen_json) VALUES (?, ?, ?)",
                        (lama["nama_mk"], lama["sks"], lama["komponen_json"]),
                    )
        except Exception:
            pass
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
    """Mengembalikan profil pengguna: nama, prodi, fakultas, target_ipk."""
    with koneksi(db_path) as conn:
        kolom = {r[1] for r in conn.execute("PRAGMA table_info(profil)")}
        if "fakultas" not in kolom:
            conn.execute(
                "ALTER TABLE profil ADD COLUMN fakultas TEXT NOT NULL DEFAULT ''"
            )
            kolom.add("fakultas")
        row = conn.execute(
            "SELECT nama, prodi, fakultas, target_ipk FROM profil WHERE id = 1"
        ).fetchone()
    if not row:
        return {"nama": "", "prodi": "", "fakultas": "", "target_ipk": 3.50}
    return {"nama": row["nama"], "prodi": row["prodi"],
            "fakultas": row["fakultas"] or "",
            "target_ipk": float(row["target_ipk"])}


def simpan_profil(nama: str, prodi: str, target_ipk: float,
                  fakultas: str | None = None, db_path=None) -> None:
    """Menyimpan profil pengguna (satu baris).

    Bila ``fakultas`` diberikan (bukan None), ikut disimpan; bila None,
    nilai fakultas yang sudah ada tidak diubah (kompatibel dengan
    pemanggilan lama simpan_profil(nama, prodi, target_ipk)).
    """
    with koneksi(db_path) as conn:
        kolom = {r[1] for r in conn.execute("PRAGMA table_info(profil)")}
        if "fakultas" not in kolom:
            conn.execute(
                "ALTER TABLE profil ADD COLUMN fakultas TEXT NOT NULL DEFAULT ''"
            )
            kolom.add("fakultas")
        conn.execute(
            "INSERT INTO profil (id, nama, prodi, target_ipk) VALUES (1, ?, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET nama = excluded.nama, "
            "prodi = excluded.prodi, target_ipk = excluded.target_ipk",
            (str(nama or "").strip(), str(prodi or "").strip(),
             float(target_ipk or 0)),
        )
        if fakultas is not None:
            conn.execute(
                "UPDATE profil SET fakultas = ? WHERE id = 1",
                (str(fakultas or "").strip(),),
            )
        if float(target_ipk or 0) > 0:
            try:
                conn.execute(
                    "UPDATE pengaturan SET target_ipk = ? WHERE id = 1",
                    (float(target_ipk),),
                )
            except sqlite3.OperationalError:
                pass


# ---------------------------------------------------------------------------
# PENGATURAN (SKALA NILAI & AMBANG HURUF)
# ---------------------------------------------------------------------------
def ambil_pengaturan(db_path=None) -> dict:
    """Mengembalikan skala, ambang, dan jumlah desimal pembulatan."""
    with koneksi(db_path) as conn:
        kolom = {r[1] for r in conn.execute("PRAGMA table_info(pengaturan)")}
        desimal = 2
        if "pembulatan" in kolom:
            row = conn.execute(
                "SELECT skala_json, ambang_json, pembulatan FROM pengaturan "
                "WHERE id = 1").fetchone()
            if row and row["pembulatan"] is not None:
                desimal = int(row["pembulatan"])
        else:
            row = conn.execute(
                "SELECT skala_json, ambang_json FROM pengaturan WHERE id = 1"
            ).fetchone()
    if not row:
        return {"skala": dict(calc.SKALA_DEFAULT),
                "ambang": dict(calc.AMBANG_DEFAULT),
                "pembulatan": 2}
    skala = _parse_json(row["skala_json"], dict(calc.SKALA_DEFAULT))
    ambang = _parse_json(row["ambang_json"], dict(calc.AMBANG_DEFAULT))
    return {"skala": {str(k): float(v) for k, v in skala.items()},
            "ambang": {str(k): float(v) for k, v in ambang.items()},
            "pembulatan": desimal}


def simpan_pengaturan(skala: dict, ambang: dict, db_path=None,
                      desimal: int | None = None) -> None:
    """Menyimpan skala nilai, ambang huruf, dan pembulatan ke database."""
    with koneksi(db_path) as conn:
        conn.execute(
            "INSERT INTO pengaturan (id, skala_json, ambang_json) VALUES (1, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET skala_json = excluded.skala_json, "
            "ambang_json = excluded.ambang_json",
            (json.dumps({str(k): float(v) for k, v in skala.items()}),
             json.dumps({str(k): float(v) for k, v in ambang.items()})),
        )
        if desimal is not None:
            kolom = {r[1] for r in conn.execute("PRAGMA table_info(pengaturan)")}
            if "pembulatan" not in kolom:
                conn.execute(
                    "ALTER TABLE pengaturan ADD COLUMN pembulatan INTEGER "
                    "NOT NULL DEFAULT 2")
            conn.execute(
                "UPDATE pengaturan SET pembulatan = ? WHERE id = 1",
                (int(desimal),))


# ---------------------------------------------------------------------------
# SEMESTER
# ---------------------------------------------------------------------------
def ambil_semester(db_path=None) -> list[dict]:
    """Semua semester, terurut dari urutan lalu id."""
    with koneksi(db_path) as conn:
        baris = conn.execute(
            "SELECT id, nama, urutan, jenis FROM semester ORDER BY urutan, id"
        ).fetchall()
    return [dict(r) for r in baris]


def tambah_semester(nama: str, db_path=None, jenis: str = "biasa") -> int:
    """Menambah semester baru; mengembalikan id-nya."""
    nama = str(nama or "").strip()
    jenis = (str(jenis or "biasa").strip().lower() if jenis else "biasa")
    if jenis not in ("biasa", "antara"):
        jenis = "biasa"
    with koneksi(db_path) as conn:
        urutan = conn.execute(
            "SELECT COALESCE(MAX(urutan), 0) + 1 FROM semester"
        ).fetchone()[0]
        cur = conn.execute(
            "INSERT INTO semester (nama, urutan, jenis) VALUES (?, ?, ?)",
            (nama, urutan, jenis),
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
            "jenis": sem.get("jenis", "biasa"),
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


def ambil_cadangan(db_path=None) -> dict:
    """Alias ekspresi data untuk cadangan (dipakai menu Data)."""
    return ekspor_semua(db_path)


def impor_semua_data(data: dict, db_path=None) -> None:
    """Alias impor data cadangan."""
    impor_semua(data, db_path)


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


def daftar_nilai_akhir_mk(db_path=None) -> list[dict]:
    """Semua mata kuliah pada kalkulator nilai akhir (multi-MK)."""
    with koneksi(db_path) as conn:
        rows = conn.execute(
            "SELECT id, nama_mk, sks, komponen_json, dibuat FROM "
            "nilai_akhir_mk ORDER BY id"
        ).fetchall()
    hasil = []
    for r in rows:
        hasil.append({
            "id": r["id"],
            "nama_mk": r["nama_mk"],
            "sks": float(r["sks"] or 0),
            "komponen": _parse_json(r["komponen_json"], []),
            "dibuat": r["dibuat"],
        })
    return hasil


def tambah_nilai_akhir_mk(nama_mk: str, sks: float, komponen: list[dict],
                          db_path=None) -> int:
    """Menambah satu mata kuliah pada kalkulator nilai akhir."""
    from datetime import datetime, timezone
    with koneksi(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO nilai_akhir_mk (nama_mk, sks, komponen_json, dibuat)"
            " VALUES (?, ?, ?, ?)",
            (str(nama_mk or "").strip(), float(sks or 0),
             json.dumps(komponen or []),
             datetime.now(timezone.utc).isoformat()),
        )
        return int(cur.lastrowid)


def perbarui_nilai_akhir_mk(mk_id: int, nama_mk: str | None = None,
                            sks: float | None = None,
                            komponen: list[dict] | None = None,
                            db_path=None) -> None:
    """Mengubah sebagian kolom mata kuliah nilai akhir."""
    with koneksi(db_path) as conn:
        row = conn.execute(
            "SELECT nama_mk, sks, komponen_json FROM nilai_akhir_mk "
            "WHERE id = ?", (int(mk_id),)
        ).fetchone()
        if not row:
            return
        nama_baru = row["nama_mk"] if nama_mk is None else str(nama_mk).strip()
        sks_baru = float(row["sks"] or 0) if sks is None else float(sks or 0)
        komp_baru = (row["komponen_json"] if komponen is None
                     else json.dumps(komponen))
        conn.execute(
            "UPDATE nilai_akhir_mk SET nama_mk = ?, sks = ?, "
            "komponen_json = ? WHERE id = ?",
            (nama_baru, sks_baru, komp_baru, int(mk_id)),
        )


def hapus_nilai_akhir_mk(mk_id: int, db_path=None) -> None:
    with koneksi(db_path) as conn:
        conn.execute("DELETE FROM nilai_akhir_mk WHERE id = ?", (int(mk_id),))


# ---------------------------------------------------------------------------
# EKSPOR / IMPOR SEMUA DATA (maskot JSON untuk menu Data)
# ---------------------------------------------------------------------------
def ekspor_semua(db_path=None) -> dict:
    """Mengambil seluruh data untuk diunduh sebagai JSON."""
    with koneksi(db_path) as conn:
        tabel = {r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
    def _aman(nama, fn, default):
        if nama in tabel:
            try:
                return fn(db_path)
            except Exception:
                return default
        return default
    return {
        "aplikasi": "MyGPA",
        "versi": 2,
        "profil": ambil_profil(db_path),
        "pengaturan": ambil_pengaturan(db_path),
        "target": _aman("pengaturan", lambda p: ambil_target(p),
                        {"target_ip": None, "target_ipk": None,
                         "target_predikat": "", "target_semester": None}),
        "syarat_lulus": _aman("pengaturan", lambda p: ambil_syarat_lulus(p),
                              dict(SYARAT_LULUS_DEFAULT)),
        "semester": ambil_semua_data(db_path),
        "nilai_akhir": ambil_nilai_akhir(db_path),
        "nilai_akhir_mk": _aman("nilai_akhir_mk", lambda p: daftar_nilai_akhir_mk(p), []),
        "rencana": _aman("rencana_semester", lambda p: ambil_rencana(p), []),
        "checklist": _aman("checklist_kualitatif", lambda p: ambil_checklist(p), []),
        "tugas_akhir": _aman("tugas_akhir", lambda p: ambil_tugas_akhir(p),
                             {"jalur": "Skripsi", "jenis_luaran": "",
                              "similarity": None, "nilai_ta": "",
                              "status_validasi": "Belum"}),
        "batas_sks": _aman("batas_sks", lambda p: ambil_batas_beban(p),
                           {"batas_maks": 24, "batas_normal": 20}),
        "studi": _aman("pengaturan_studi", lambda p: ambil_setelan_studi(p),
                       {"target_sks": None, "mode_tampilan": "Ringkas",
                        "tampil_metrik": True, "tampil_catatan": True,
                        "tampil_progres": True, "tampil_tren": True}),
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

    def _ada_tabel(conn, nama):
        return conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
            (nama,)).fetchone() is not None

    with koneksi(db_path) as conn:
        # Ganti isi tabel satu per satu dalam satu transaksi.
        conn.execute("DELETE FROM mata_kuliah")
        conn.execute("DELETE FROM semester")
        for urutan, sem in enumerate(semester_list, start=1):
            if not isinstance(sem, dict):
                raise ValueError("Data semester tidak valid.")
            nama_sem = str(sem.get("nama", f"Semester {urutan}") or f"Semester {urutan}")
            kolom_sem = {r[1] for r in conn.execute("PRAGMA table_info(semester)")}
            jenis_sem = str(sem.get("jenis", "biasa") or "biasa")
            if "jenis" in kolom_sem:
                cur = conn.execute(
                    "INSERT INTO semester (nama, urutan, jenis) VALUES (?, ?, ?)",
                    (nama_sem, urutan, jenis_sem))
            else:
                cur = conn.execute(
                    "INSERT INTO semester (nama, urutan) VALUES (?, ?)",
                    (nama_sem, urutan))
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

        kolom_p = {r[1] for r in conn.execute("PRAGMA table_info(profil)")}
        fakultas_impor = str(profil.get("fakultas", "") or "").strip()
        if "fakultas" in kolom_p:
            conn.execute(
                "INSERT INTO profil (id, nama, prodi, target_ipk, fakultas) "
                "VALUES (1, ?, ?, ?, ?) "
                "ON CONFLICT(id) DO UPDATE SET nama = excluded.nama, "
                "prodi = excluded.prodi, target_ipk = excluded.target_ipk, "
                "fakultas = excluded.fakultas",
                (str(profil.get("nama", "") or "").strip(),
                 str(profil.get("prodi", "") or "").strip(),
                 float(profil.get("target_ipk", 3.50) or 0),
                 fakultas_impor),
            )
        else:
            conn.execute(
                "INSERT INTO profil (id, nama, prodi, target_ipk) "
                "VALUES (1, ?, ?, ?) "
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
        # Bagian-bagian tambahan (opsional; aman untuk berkas versi lama).
        nammk = data.get("nilai_akhir_mk")
        if isinstance(nammk, list) and _ada_tabel(conn, "nilai_akhir_mk"):
            conn.execute("DELETE FROM nilai_akhir_mk")
            for item in nammk:
                if not isinstance(item, dict):
                    continue
                conn.execute(
                    "INSERT INTO nilai_akhir_mk (nama_mk, sks, komponen_json,"
                    " dibuat) VALUES (?, ?, ?, ?)",
                    (str(item.get("nama_mk", "") or "").strip(),
                     float(item.get("sks", 0) or 0),
                     json.dumps(item.get("komponen") or []),
                     str(item.get("dibuat", "") or "")),
                )
        target = data.get("target")
        kolom_peng = {r[1] for r in conn.execute("PRAGMA table_info(pengaturan)")}
        if isinstance(target, dict) and "target_ip" in kolom_peng:
            conn.execute(
                "UPDATE pengaturan SET target_ip = ?, target_ipk = ?, "
                "target_predikat = ?, target_semester = ? WHERE id = 1",
                (target.get("target_ip"), target.get("target_ipk"),
                 str(target.get("target_predikat", "") or ""),
                 target.get("target_semester")),
            )
        syarat = data.get("syarat_lulus")
        if isinstance(syarat, dict):
            bagian, nilai = [], []
            for k in SYARAT_LULUS_DEFAULT:
                if k in syarat and syarat[k] is not None and k in kolom_peng:
                    bagian.append(f"{k} = ?")
                    nilai.append(int(syarat[k]) if k == "cumlaude_semester_maks"
                                 else float(syarat[k]))
            if bagian:
                conn.execute(
                    f"UPDATE pengaturan SET {', '.join(bagian)} WHERE id = 1",
                    nilai)
        rencana = data.get("rencana")
        if isinstance(rencana, list) and _ada_tabel(conn, "rencana_semester"):
            conn.execute("DELETE FROM rencana_semester")
            for item in rencana:
                if not isinstance(item, dict):
                    continue
                conn.execute(
                    "INSERT INTO rencana_semester (nama_mk, sks, target_nilai)"
                    " VALUES (?, ?, ?)",
                    (str(item.get("nama") or item.get("nama_mk") or "").strip(),
                     float(item.get("sks", 0) or 0),
                     str(item.get("target_nilai", "-") or "-").strip().upper()),
                )
        checklist = data.get("checklist")
        if isinstance(checklist, list) and _ada_tabel(conn, "checklist_kualitatif"):
            conn.execute("DELETE FROM checklist_kualitatif")
            for item in checklist:
                if not isinstance(item, dict):
                    continue
                conn.execute(
                    "INSERT OR REPLACE INTO checklist_kualitatif "
                    "(kode, status, keterangan) VALUES (?, ?, ?)",
                    (str(item.get("kode", "") or ""),
                     str(item.get("status", "Belum") or "Belum"),
                     str(item.get("keterangan", "") or "")),
                )
        tugas = data.get("tugas_akhir")
        if isinstance(tugas, dict) and _ada_tabel(conn, "tugas_akhir"):
            conn.execute(
                "UPDATE tugas_akhir SET jalur = ?, jenis_luaran = ?, "
                "similarity = ?, nilai_ta = ?, status_validasi = ? WHERE id = 1",
                (str(tugas.get("jalur", "Skripsi") or "Skripsi"),
                 str(tugas.get("jenis_luaran", "") or ""),
                 tugas.get("similarity"),
                 str(tugas.get("nilai_ta", "") or ""),
                 str(tugas.get("status_validasi", "Belum") or "Belum")),
            )
        batas = data.get("batas_sks")
        if isinstance(batas, dict) and _ada_tabel(conn, "batas_sks"):
            conn.execute(
                "INSERT INTO batas_sks (id, batas_maks, batas_normal) "
                "VALUES (1, ?, ?) ON CONFLICT(id) DO UPDATE SET "
                "batas_maks = excluded.batas_maks, "
                "batas_normal = excluded.batas_normal",
                (float(batas.get("batas_maks", 40) or 40),
                 float(batas.get("batas_normal", 24) or 24)),
            )
        studi = data.get("studi")
        if isinstance(studi, dict) and _ada_tabel(conn, "pengaturan_studi"):
            conn.execute(
                "UPDATE pengaturan_studi SET target_sks = ?, mode_tampilan = ?,"
                " tampil_metrik = ?, tampil_catatan = ?, tampil_progres = ?,"
                " tampil_tren = ? WHERE id = 1",
                (studi.get("target_sks") or None,
                 str(studi.get("mode_tampilan", "Ringkas") or "Ringkas"),
                 int(bool(studi.get("tampil_metrik", True))),
                 int(bool(studi.get("tampil_penuh", True))),
                 int(bool(studi.get("tampil_progres", True))),
                 int(bool(studi.get("tampil_tren", True)))),
            )


def reset_semua(db_path=None) -> None:
    """Mengembalikan database ke kondisi awal (kosong dengan Semester 1)."""
    with koneksi(db_path) as conn:
        for tabel in (
            "mata_kuliah", "semester", "nilai_akhir", "nilai_akhir_mk",
            "profil", "pengaturan", "pengaturan_studi", "rencana_semester",
            "batas_sks", "checklist_kualitatif", "tugas_akhir",
        ):
            try:
                conn.execute(f"DELETE FROM {tabel}")
            except sqlite3.OperationalError:
                pass  # tabel belum ada pada database lama
    siapkan_database(db_path)
    for fn in (siapkan_tabel_studi, siapkan_tabel_rencana, siapkan_tabel_batas_sks,
               siapkan_kolom_target, siapkan_kolom_syarat_lulus,
               siapkan_tabel_checklist, siapkan_tabel_tugas_akhir):
        try:
            fn(db_path)
        except Exception:
            pass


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


# ---------------------------------------------------------------------------
# TAMBAHAN: TABEL RENCANA SEMESTER (terpisah dari mata_kuliah/semester)
# ---------------------------------------------------------------------------
def siapkan_tabel_rencana(db_path=None) -> None:
    """Membuat tabel rencana_semester bila belum ada (dipanggil dari app.py)."""
    with koneksi(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS rencana_semester (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                nama_mk       TEXT    NOT NULL DEFAULT '',
                sks           REAL    NOT NULL DEFAULT 0,
                target_nilai  TEXT    NOT NULL DEFAULT '-'
            )
            """
        )


def ambil_rencana(db_path=None) -> list[dict]:
    """Daftar mata kuliah rencana semester depan (urut id)."""
    with koneksi(db_path) as conn:
        rows = conn.execute(
            "SELECT id, nama_mk, sks, target_nilai FROM rencana_semester "
            "ORDER BY id"
        ).fetchall()
    return [{"id": r["id"], "nama": r["nama_mk"], "sks": float(r["sks"]),
             "target_nilai": r["target_nilai"]} for r in rows]


def ganti_rencana(daftar: list[dict], db_path=None) -> None:
    """Mengganti seluruh isi tabel rencana_semester dengan daftar terbaru.

    Tiap item: {"nama": ..., "sks": ..., "nilai"/"target_nilai": ...}.
    Tidak menyentuh tabel mata_kuliah maupun semester.
    """
    with koneksi(db_path) as conn:
        conn.execute("DELETE FROM rencana_semester")
        for item in daftar or []:
            nama = str(item.get("nama", item.get("nama_mk", "")) or "").strip()
            try:
                sks = float(item.get("sks", 0) or 0)
            except (TypeError, ValueError):
                sks = 0.0
            nilai = str(item.get("target_nilai", item.get("nilai", "-")) or "-")
            nilai = nilai.strip().upper() or "-"
            conn.execute(
                "INSERT INTO rencana_semester (nama_mk, sks, target_nilai) "
                "VALUES (?, ?, ?)",
                (nama, max(0.0, sks), nilai),
            )


def kosongkan_rencana(db_path=None) -> None:
    """Menghapus seluruh baris rencana semester."""
    with koneksi(db_path) as conn:
        conn.execute("DELETE FROM rencana_semester")


# ---------------------------------------------------------------------------
# TAMBAHAN: BATAS BEBAN SKS (default diambil dari calc, bisa diubah)
# ---------------------------------------------------------------------------
def siapkan_tabel_batas_sks(db_path=None) -> None:
    """Membuat tabel batas_sks (satu baris) dengan default 24 & 20 SKS."""
    import calc  # import lokal agar tidak circular saat modul dimuat
    with koneksi(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS batas_sks (
                id            INTEGER PRIMARY KEY CHECK (id = 1),
                batas_maks    REAL NOT NULL,
                batas_normal  REAL NOT NULL
            )
            """
        )
        conn.execute(
            "INSERT OR IGNORE INTO batas_sks (id, batas_maks, batas_normal) "
            "VALUES (1, ?, ?)",
            (float(calc.BATAS_SKS_SEMESTER_DEFAULT),
             float(calc.BATAS_SKS_SEMESTER_DEFAULT) * (20.0 / 24.0)),
        )


def ambil_batas_beban(db_path=None) -> dict:
    """Mengembalikan {'batas_maks': ..., 'batas_normal': ...} dari SQLite."""
    import calc
    with koneksi(db_path) as conn:
        row = conn.execute(
            "SELECT batas_maks, batas_normal FROM batas_sks WHERE id = 1"
        ).fetchone()
    if not row:
        maks = float(calc.BATAS_SKS_SEMESTER_DEFAULT)
        return {"batas_maks": maks, "batas_normal": maks * (20.0 / 24.0)}
    return {"batas_maks": float(row["batas_maks"]),
            "batas_normal": float(row["batas_normal"])}


def simpan_batas_beban(batas_maks: float, batas_normal: float,
                       db_path=None) -> None:
    """Menyimpan batas beban SKS (sesuaikan dengan aturan kampus)."""
    with koneksi(db_path) as conn:
        conn.execute(
            "INSERT INTO batas_sks (id, batas_maks, batas_normal) "
            "VALUES (1, ?, ?) ON CONFLICT(id) DO UPDATE SET "
            "batas_maks = excluded.batas_maks, "
            "batas_normal = excluded.batas_normal",
            (float(batas_maks or 0), float(batas_normal or 0)),
        )


# ---------------------------------------------------------------------------
# TAMBAHAN: TARGET SAYA (disimpan di tabel pengaturan yang sudah ada)
# ---------------------------------------------------------------------------
# Nilai default syarat predikat. Angka ini hanya contoh awal — pengguna harus
# memastikan aturannya sesuai peraturan UMS.
SYARAT_PREDIKAT_DEFAULT = [
    {"predikat": "Summa Cum Laude", "ipk_min": 3.85, "semester_maks": 9,
     "tanpa_mengulang": True},
    {"predikat": "Magna Cum Laude", "ipk_min": 3.75, "semester_maks": 9,
     "tanpa_mengulang": False},
    {"predikat": "Cum Laude", "ipk_min": 3.50, "semester_maks": 9,
     "tanpa_mengulang": False},
    {"predikat": "Sangat Memuaskan", "ipk_min": 2.75, "semester_maks": 11,
     "tanpa_mengulang": False},
]


def siapkan_kolom_target(db_path=None) -> None:
    """Menambah kolom target di tabel pengaturan yang sudah ada (bukan tabel
    baru). Dipanggil dari app.py saat aplikasi mulai."""
    import json
    with koneksi(db_path) as conn:
        kolom = {r[1] for r in conn.execute("PRAGMA table_info(pengaturan)")}
        tambah = [
            ("target_ip", "REAL"),
            ("target_ipk", "REAL"),
            ("target_predikat", "TEXT NOT NULL DEFAULT ''"),
            ("target_semester", "INTEGER"),
            ("syarat_predikat_json", "TEXT"),
        ]
        for nama, tipe in tambah:
            if nama not in kolom:
                conn.execute(f"ALTER TABLE pengaturan ADD COLUMN {nama} {tipe}")
        # Isi default syarat predikat bila belum ada (hanya sekali).
        row = conn.execute(
            "SELECT syarat_predikat_json FROM pengaturan WHERE id = 1"
        ).fetchone()
        if row is not None and not row["syarat_predikat_json"]:
            conn.execute(
                "UPDATE pengaturan SET syarat_predikat_json = ? WHERE id = 1",
                (json.dumps(SYARAT_PREDIKAT_DEFAULT),),
            )


def ambil_target(db_path=None) -> dict:
    """Target IP, target IPK, target predikat, target semester lulus, dan
    syarat predikat dari tabel pengaturan yang sudah ada."""
    import json
    with koneksi(db_path) as conn:
        row = conn.execute(
            "SELECT target_ip, target_ipk, target_predikat, target_semester, "
            "syarat_predikat_json FROM pengaturan WHERE id = 1"
        ).fetchone()
    if not row:
        return {"target_ip": None, "target_ipk": None, "target_predikat": "",
                "target_semester": None,
                "syarat_predikat": [dict(x) for x in SYARAT_PREDIKAT_DEFAULT]}
    syarat = _parse_json(row["syarat_predikat_json"] or "",
                         [dict(x) for x in SYARAT_PREDIKAT_DEFAULT])
    return {
        "target_ip": float(row["target_ip"]) if row["target_ip"] is not None else None,
        "target_ipk": float(row["target_ipk"]) if row["target_ipk"] is not None else None,
        "target_predikat": row["target_predikat"] or "",
        "target_semester": (int(row["target_semester"])
                            if row["target_semester"] is not None else None),
        "syarat_predikat": syarat,
    }


def simpan_target(target_ip: float | None, target_ipk: float | None,
                  target_predikat: str, target_semester: int | None,
                  db_path=None) -> None:
    """Menyimpan target pengguna ke tabel pengaturan yang sudah ada.

    Bila target_ipk diisi, nilai itu juga disimpan ke profil.target_ipk agar
    seluruh halaman (Dashboard, IPK Kumulatif, Profil, kelas) membaca angka
    yang sama. Satu sumber target IPK.
    """
    with koneksi(db_path) as conn:
        conn.execute(
            "UPDATE pengaturan SET target_ip = ?, target_ipk = ?, "
            "target_predikat = ?, target_semester = ? WHERE id = 1",
            (target_ip, target_ipk, str(target_predikat or ""),
             target_semester),
        )
        if target_ipk is not None:
            conn.execute(
                "UPDATE profil SET target_ipk = ? WHERE id = 1",
                (float(target_ipk),),
            )


def simpan_syarat_predikat(syarat: list[dict], db_path=None) -> None:
    """Menyimpan tabel syarat predikat (dapat disesuaikan dengan aturan UMS)."""
    import json
    with koneksi(db_path) as conn:
        conn.execute(
            "UPDATE pengaturan SET syarat_predikat_json = ? WHERE id = 1",
            (json.dumps(syarat or []),),
        )


# ---------------------------------------------------------------------------
# TAMBAHAN: SYARAT LULUS UMS (kolom baru di tabel pengaturan yang sudah ada)
# ---------------------------------------------------------------------------
# Nilai default ambang syarat kelulusan. Sesuaikan dengan aturan resmi UMS.
SYARAT_LULUS_DEFAULT = {
    "sks_lulus_target": 144.0,
    "ipk_lulus_min": 2.00,
    "batas_sks_d": 14.0,
    "similarity_maks": 25.0,
    "cumlaude_ipk_min": 3.51,
    "cumlaude_semester_maks": 8,
    "skor_bahasa_min": 500.0,
    "skpi_poin_min": 100.0,
}


def siapkan_kolom_syarat_lulus(db_path=None) -> None:
    """Menambah kolom ambang syarat kelulusan ke tabel pengaturan yang sudah
    ada (bukan tabel baru) dan mengisi default bila masih kosong."""
    with koneksi(db_path) as conn:
        kolom = {r[1] for r in conn.execute("PRAGMA table_info(pengaturan)")}
        for nama, tipe in (
            ("sks_lulus_target", "REAL"),
            ("ipk_lulus_min", "REAL"),
            ("batas_sks_d", "REAL"),
            ("similarity_maks", "REAL"),
            ("cumlaude_ipk_min", "REAL"),
            ("cumlaude_semester_maks", "INTEGER"),
            ("skor_bahasa_min", "REAL"),
            ("skpi_poin_min", "REAL"),
        ):
            if nama not in kolom:
                conn.execute(f"ALTER TABLE pengaturan ADD COLUMN {nama} {tipe}")
        conn.execute(
            "UPDATE pengaturan SET "
            "sks_lulus_target = COALESCE(sks_lulus_target, ?), "
            "ipk_lulus_min = COALESCE(ipk_lulus_min, ?), "
            "batas_sks_d = COALESCE(batas_sks_d, ?), "
            "similarity_maks = COALESCE(similarity_maks, ?), "
            "cumlaude_ipk_min = COALESCE(cumlaude_ipk_min, ?), "
            "cumlaude_semester_maks = COALESCE(cumlaude_semester_maks, ?), "
            "skor_bahasa_min = COALESCE(skor_bahasa_min, ?), "
            "skpi_poin_min = COALESCE(skpi_poin_min, ?) "
            "WHERE id = 1",
            (SYARAT_LULUS_DEFAULT["sks_lulus_target"],
             SYARAT_LULUS_DEFAULT["ipk_lulus_min"],
             SYARAT_LULUS_DEFAULT["batas_sks_d"],
             SYARAT_LULUS_DEFAULT["similarity_maks"],
             SYARAT_LULUS_DEFAULT["cumlaude_ipk_min"],
             SYARAT_LULUS_DEFAULT["cumlaude_semester_maks"],
             SYARAT_LULUS_DEFAULT["skor_bahasa_min"],
             SYARAT_LULUS_DEFAULT["skpi_poin_min"]),
        )


def ambil_syarat_lulus(db_path=None) -> dict:
    """Mengembalikan ambang syarat kelulusan dari tabel pengaturan."""
    with koneksi(db_path) as conn:
        row = conn.execute(
            "SELECT sks_lulus_target, ipk_lulus_min, batas_sks_d, "
            "similarity_maks, cumlaude_ipk_min, cumlaude_semester_maks, "
            "skor_bahasa_min, skpi_poin_min FROM pengaturan WHERE id = 1"
        ).fetchone()
    hasil = dict(SYARAT_LULUS_DEFAULT)
    if row:
        for k, col in (
            ("sks_lulus_target", "sks_lulus_target"),
            ("ipk_lulus_min", "ipk_lulus_min"),
            ("batas_sks_d", "batas_sks_d"),
            ("similarity_maks", "similarity_maks"),
            ("cumlaude_ipk_min", "cumlaude_ipk_min"),
            ("cumlaude_semester_maks", "cumlaude_semester_maks"),
            ("skor_bahasa_min", "skor_bahasa_min"),
            ("skpi_poin_min", "skpi_poin_min"),
        ):
            if row[col] is not None:
                hasil[k] = float(row[col]) if k != "cumlaude_semester_maks" else int(row[col])
    return hasil


def simpan_syarat_lulus(perubahan: dict, db_path=None) -> None:
    """Menyimpan sebagian ambang syarat kelulusan (hanya kunci yang dikirim)."""
    kolom_valid = set(SYARAT_LULUS_DEFAULT)
    bagian = []
    nilai = []
    for k, v in (perubahan or {}).items():
        if k not in kolom_valid:
            continue
        bagian.append(f"{k} = ?")
        if k == "cumlaude_semester_maks":
            nilai.append(int(v or 0))
        else:
            nilai.append(float(v or 0))
    if not bagian:
        return
    with koneksi(db_path) as conn:
        conn.execute(
            f"UPDATE pengaturan SET {', '.join(bagian)} WHERE id = 1", nilai
        )


# ---------------------------------------------------------------------------
# TAMBAHAN: CHECKLIST KUALITATIF (tabel baru) & TUGAS AKHIR (satu baris)
# ---------------------------------------------------------------------------
def siapkan_tabel_checklist(db_path=None) -> None:
    """Membuat tabel checklist_kualitatif (kode syarat, status, keterangan)."""
    with koneksi(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS checklist_kualitatif (
                kode       TEXT PRIMARY KEY,
                status     TEXT NOT NULL DEFAULT 'Belum',
                keterangan TEXT NOT NULL DEFAULT ''
            )
            """
        )


def ambil_checklist(db_path=None) -> list[dict]:
    """Semua baris checklist_kualitatif (urut kode)."""
    with koneksi(db_path) as conn:
        rows = conn.execute(
            "SELECT kode, status, keterangan FROM checklist_kualitatif ORDER BY kode"
        ).fetchall()
    return [dict(r) for r in rows]


def ambil_checklist_nilai(db_path=None) -> dict:
    """Peta kode -> nilai (angka) yang tersimpan di checklist."""
    hasil = {}
    for c in ambil_checklist(db_path):
        hasil[c["kode"]] = _nilai_checklist(c.get("keterangan"))
    return hasil


def _nilai_checklist(keterangan: str) -> dict:
    """Membaca nilai angka yang disimpan dalam keterangan (bila ada)."""
    teks = str(keterangan or "").strip()
    if teks.startswith("{"):
        return _parse_json(teks, {})
    # Format lama: "poin=10; ambang=100" / "skor=500; min=500"
    hasil = {}
    for bagian in teks.split(";"):
        if "=" in bagian:
            k, v = bagian.split("=", 1)
            try:
                hasil[k.strip()] = float(v.strip())
            except ValueError:
                pass
    return hasil


def simpan_checklist(kode: str, status: str, keterangan: str = "",
                     db_path=None) -> None:
    """Menyimpan satu item checklist (kode unik)."""
    with koneksi(db_path) as conn:
        conn.execute(
            "INSERT INTO checklist_kualitatif (kode, status, keterangan) "
            "VALUES (?, ?, ?) ON CONFLICT(kode) DO UPDATE SET "
            "status = excluded.status, keterangan = excluded.keterangan",
            (str(kode), str(status or "Belum"), str(keterangan or "")),
        )


def simpan_checklist_nilai(kode: str, status: str, nilai: dict,
                           db_path=None) -> None:
    """Menyimpan checklist beserta angka (tanpa user harus mengetik ulang)."""
    import json as _json
    simpan_checklist(kode, status,
                     _json.dumps(nilai or {}, ensure_ascii=False), db_path)


def siapkan_tabel_tugas_akhir(db_path=None) -> None:
    """Membuat tabel tugas_akhir (satu baris, id=1)."""
    with koneksi(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tugas_akhir (
                id               INTEGER PRIMARY KEY CHECK (id = 1),
                jalur            TEXT NOT NULL DEFAULT 'Skripsi',
                jenis_luaran     TEXT NOT NULL DEFAULT '',
                similarity       REAL,
                nilai_ta         TEXT NOT NULL DEFAULT '',
                status_validasi  TEXT NOT NULL DEFAULT 'Belum'
            )
            """
        )
        conn.execute(
            "INSERT OR IGNORE INTO tugas_akhir (id) VALUES (1)"
        )


def ambil_tugas_akhir(db_path=None) -> dict:
    """Mengembalikan data tugas akhir (jalur, luaran, similarity, nilai, validasi)."""
    with koneksi(db_path) as conn:
        row = conn.execute(
            "SELECT jalur, jenis_luaran, similarity, nilai_ta, status_validasi "
            "FROM tugas_akhir WHERE id = 1"
        ).fetchone()
    if not row:
        return {"jalur": "Skripsi", "jenis_luaran": "", "similarity": None,
                "nilai_ta": "", "status_validasi": "Belum"}
    return {
        "jalur": row["jalur"] or "Skripsi",
        "jenis_luaran": row["jenis_luaran"] or "",
        "similarity": (float(row["similarity"]) if row["similarity"] is not None else None),
        "nilai_ta": row["nilai_ta"] or "",
        "status_validasi": row["status_validasi"] or "Belum",
    }


def simpan_tugas_akhir(jalur: str, jenis_luaran: str, similarity: float | None,
                       nilai_ta: str, status_validasi: str,
                       db_path=None) -> None:
    """Menyimpan data tugas akhir (satu baris)."""
    with koneksi(db_path) as conn:
        conn.execute(
            "INSERT INTO tugas_akhir (id, jalur, jenis_luaran, similarity, "
            "nilai_ta, status_validasi) VALUES (1, ?, ?, ?, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET jalur = excluded.jalur, "
            "jenis_luaran = excluded.jenis_luaran, "
            "similarity = excluded.similarity, "
            "nilai_ta = excluded.nilai_ta, "
            "status_validasi = excluded.status_validasi",
            (str(jalur or "Skripsi"), str(jenis_luaran or ""),
             (float(similarity) if similarity is not None else None),
             str(nilai_ta or ""), str(status_validasi or "Belum")),
        )


# ---------------------------------------------------------------------------
# DATA PER AKUN & PEMINDAHAN DATA TAMU
# ---------------------------------------------------------------------------
# Tabel data akademik (tanpa tabel akun/sesi) yang ikut disalin saat data
# tamu dipindahkan ke akun mahasiswa.
TABEL_DATA_AKADEMIK = (
    "profil", "pengaturan", "semester", "mata_kuliah", "nilai_akhir",
    "nilai_akhir_mk", "pengaturan_studi", "rencana_semester", "batas_sks",
    "checklist_kualitatif", "tugas_akhir",
)


def ada_data_akademik(db_path=None) -> bool:
    """True bila database punya data yang layak dipindahkan ke akun."""
    path = Path(db_path) if db_path else db_aktif()
    if not path.exists():
        return False
    try:
        with koneksi(path) as conn:
            tabel = {r[0] for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'")}
            if "profil" in tabel:
                row = conn.execute(
                    "SELECT nama, prodi FROM profil WHERE id = 1").fetchone()
                if row and (str(row["nama"] or "").strip()
                            or str(row["prodi"] or "").strip()):
                    return True
            if "semester" in tabel:
                jumlah = conn.execute(
                    "SELECT COUNT(*) FROM semester").fetchone()[0]
                row = conn.execute(
                    "SELECT COUNT(*) FROM mata_kuliah").fetchone()
                if jumlah > 1 or row[0] > 0:
                    return True
            if "nilai_akhir" in tabel:
                row = conn.execute(
                    "SELECT nama_mk, komponen_json FROM nilai_akhir "
                    "WHERE id = 1").fetchone()
                if row and str(row["nama_mk"] or "").strip():
                    return True
    except sqlite3.Error:
        return False
    return False


def salin_data_akademik(sumber, tujuan) -> None:
    """Menyalin seluruh data akademik dari database tamu ke database akun.

    Tabel akun/sesi tidak ikut disalin dan tabel lama tidak diubah
    strukturnya; hanya isi tabel data yang diganti dengan data sumber.
    """
    sumber_path = Path(sumber)
    tujuan_path = Path(tujuan)
    if not sumber_path.exists() or sumber_path.resolve() == tujuan_path.resolve():
        return
    siapkan_database(tujuan_path)
    siapkan_tabel_studi(tujuan_path)
    siapkan_tabel_rencana(tujuan_path)
    siapkan_tabel_batas_sks(tujuan_path)
    siapkan_kolom_target(tujuan_path)
    siapkan_kolom_syarat_lulus(tujuan_path)
    siapkan_tabel_checklist(tujuan_path)
    siapkan_tabel_tugas_akhir(tujuan_path)

    with koneksi(sumber_path) as asal:
        tabel_asal = {r[0] for r in asal.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'")}
    with koneksi(tujuan_path) as conn:
        for nama in reversed(TABEL_DATA_AKADEMIK):
            if nama in ("semester",):
                conn.execute("DELETE FROM mata_kuliah")
            if nama in tabel_asal:
                try:
                    conn.execute(f"DELETE FROM {nama}")
                except sqlite3.Error:
                    pass
        for nama in TABEL_DATA_AKADEMIK:
            if nama not in tabel_asal:
                continue
            with koneksi(sumber_path) as asal:
                kolom_asal = [r[1] for r in asal.execute(
                    f"PRAGMA table_info({nama})")]
                baris = asal.execute(f"SELECT * FROM {nama}").fetchall()
            if not baris:
                continue
            kolom_tujuan = {r[1] for r in conn.execute(
                f"PRAGMA table_info({nama})")}
            kolom = [k for k in kolom_asal if k in kolom_tujuan]
            if not kolom:
                continue
            tempat = ", ".join("?" for _ in kolom)
            daftar_kolom = ", ".join(kolom)
            for row in baris:
                conn.execute(
                    f"INSERT OR REPLACE INTO {nama} ({daftar_kolom}) "
                    f"VALUES ({tempat})",
                    [row[k] for k in kolom],
                )
        # Pastikan baris default tetap ada.
        conn.execute(
            "INSERT OR IGNORE INTO pengaturan (id, skala_json, ambang_json) "
            "VALUES (1, ?, ?)",
            (json.dumps(calc.SKALA_DEFAULT), json.dumps(calc.AMBANG_DEFAULT)),
        )
        conn.execute(
            "INSERT OR IGNORE INTO profil (id, nama, prodi, target_ipk) "
            "VALUES (1, '', '', 3.50)"
        )
        conn.execute(
            "INSERT OR IGNORE INTO batas_sks (id, batas_maks, batas_normal) "
            "VALUES (1, 24, 20)"
        )


# ---------------------------------------------------------------------------
# KELAS BIMBINGAN DOSEN WALI (tabel baru, terpisah dari data akademik)
# ---------------------------------------------------------------------------
# Tabel: kelas, keanggotaan, jejak_akses, ambang_peringatan. Semua disimpan
# di database utama (db.path_utama()) karena dipakai lintas akun mahasiswa
# dan dosen. Tabel lama tidak diubah.
def _siapkan_kolom_kelas_jika_perlu(db_path=None) -> None:
    """Pastikan kolom baru tabel kelas ada (untuk database lama)."""
    try:
        with koneksi(db_path) as conn:
            tabel = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='kelas'"
            ).fetchone()
            kolom = {r[1] for r in conn.execute("PRAGMA table_info(kelas)")}
            if not tabel:
                return
            if "selesai" not in kolom:
                conn.execute(
                    "ALTER TABLE kelas ADD COLUMN selesai INTEGER NOT NULL "
                    "DEFAULT 0")
            if "batas_daftar" not in kolom:
                conn.execute(
                    "ALTER TABLE kelas ADD COLUMN batas_daftar TEXT NOT NULL "
                    "DEFAULT ''")
    except sqlite3.OperationalError:
        pass


def siapkan_kolom_kelas_baru(db_path=None) -> None:
    """Menambah kolom selesai/batas pada tabel kelas yang sudah ada."""
    with koneksi(db_path) as conn:
        kolom = {r[1] for r in conn.execute("PRAGMA table_info(kelas)")}
        if kolom and "selesai" not in kolom:
            conn.execute(
                "ALTER TABLE kelas ADD COLUMN selesai INTEGER NOT NULL DEFAULT 0"
            )
        if kolom and "batas_daftar" not in kolom:
            conn.execute(
                "ALTER TABLE kelas ADD COLUMN batas_daftar TEXT NOT NULL DEFAULT ''"
            )


def siapkan_tabel_profil_dosen(db_path=None) -> None:
    """Membuat tabel profil dosen wali bila belum ada."""
    with koneksi(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS profil_dosen (
                username       TEXT PRIMARY KEY,
                nama           TEXT NOT NULL DEFAULT '',
                nidn           TEXT NOT NULL DEFAULT '',
                fakultas       TEXT NOT NULL DEFAULT '',
                prodi          TEXT NOT NULL DEFAULT '',
                kontak         TEXT NOT NULL DEFAULT '',
                jam_konsultasi TEXT NOT NULL DEFAULT '',
                diperbarui     TEXT NOT NULL DEFAULT ''
            )
            """
        )


def ambil_profil_dosen(username: str, db_path=None) -> dict:
    """Mengembalikan profil dosen wali (kosong bila belum diisi)."""
    siapkan_tabel_profil_dosen(db_path)
    kosong = {"username": str(username or "").strip().lower(), "nama": "",
              "nidn": "", "fakultas": "", "prodi": "", "kontak": "",
              "jam_konsultasi": "", "diperbarui": ""}
    with koneksi(db_path) as conn:
        row = conn.execute(
            "SELECT username, nama, nidn, fakultas, prodi, kontak, "
            "jam_konsultasi, diperbarui FROM profil_dosen WHERE username = ?",
            (kosong["username"],),
        ).fetchone()
    return dict(row) if row else kosong


def simpan_profil_dosen(username: str, nama: str = "", nidn: str = "",
                        fakultas: str = "", prodi: str = "",
                        kontak: str = "", jam_konsultasi: str = "",
                        db_path=None) -> None:
    """Menyimpan identitas profil dosen wali."""
    siapkan_tabel_profil_dosen(db_path)
    user = str(username or "").strip().lower()
    if not user:
        return
    waktu = datetime.now().isoformat(timespec="seconds")
    with koneksi(db_path) as conn:
        conn.execute(
            "INSERT INTO profil_dosen (username, nama, nidn, fakultas, prodi, "
            "kontak, jam_konsultasi, diperbarui) VALUES (?, ?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(username) DO UPDATE SET nama = excluded.nama, "
            "nidn = excluded.nidn, fakultas = excluded.fakultas, "
            "prodi = excluded.prodi, kontak = excluded.kontak, "
            "jam_konsultasi = excluded.jam_konsultasi, "
            "diperbarui = excluded.diperbarui",
            (user, str(nama or "").strip(), str(nidn or "").strip(),
             str(fakultas or "").strip(), str(prodi or "").strip(),
             str(kontak or "").strip(), str(jam_konsultasi or "").strip(),
             waktu),
        )


def siapkan_tabel_kelas(db_path=None) -> None:
    """Membuat tabel kelas, keanggotaan, jejak_akses, ambang_peringatan."""
    with koneksi(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS kelas (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                dosen        TEXT NOT NULL,
                nama         TEXT NOT NULL,
                tahun_ajaran TEXT NOT NULL DEFAULT '',
                kode         TEXT NOT NULL UNIQUE,
                terbuka      INTEGER NOT NULL DEFAULT 1,
                dibuat       TEXT NOT NULL DEFAULT '',
                selesai      INTEGER NOT NULL DEFAULT 0,
                batas_daftar TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS keanggotaan (
                kelas_id    INTEGER NOT NULL
                            REFERENCES kelas(id) ON DELETE CASCADE,
                nim         TEXT NOT NULL,
                status      TEXT NOT NULL DEFAULT 'menunggu',
                persetujuan INTEGER NOT NULL DEFAULT 0,
                waktu       TEXT NOT NULL DEFAULT '',
                PRIMARY KEY (kelas_id, nim)
            );
            CREATE TABLE IF NOT EXISTS jejak_akses (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                dosen     TEXT NOT NULL,
                mahasiswa TEXT NOT NULL,
                halaman   TEXT NOT NULL,
                waktu     TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS ambang_peringatan (
                kelas_id           INTEGER PRIMARY KEY
                                   REFERENCES kelas(id) ON DELETE CASCADE,
                ipk_merah          REAL NOT NULL DEFAULT 2.00,
                ipk_kuning         REAL NOT NULL DEFAULT 2.75,
                turun_merah        INTEGER NOT NULL DEFAULT 3,
                turun_kuning       INTEGER NOT NULL DEFAULT 2,
                sks_per_semester   REAL NOT NULL DEFAULT 20.0,
                sks_tertinggal_merah REAL NOT NULL DEFAULT 12.0,
                selisih_target_kuning REAL NOT NULL DEFAULT 0.5
            );
            CREATE TABLE IF NOT EXISTS kiriman_rencana (
                id                 INTEGER PRIMARY KEY AUTOINCREMENT,
                kelas_id           INTEGER NOT NULL
                                   REFERENCES kelas(id) ON DELETE CASCADE,
                dosen              TEXT NOT NULL,
                nim                TEXT NOT NULL,
                waktu              TEXT NOT NULL,
                rencana_json       TEXT NOT NULL,
                catatan_mahasiswa  TEXT NOT NULL DEFAULT '',
                status             TEXT NOT NULL DEFAULT 'menunggu',
                komentar_dosen     TEXT NOT NULL DEFAULT '',
                waktu_balasan      TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS catatan_bimbingan (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                dosen        TEXT NOT NULL,
                kelas_id     INTEGER NOT NULL,
                nim          TEXT NOT NULL,
                tanggal      TEXT NOT NULL,
                jenis        TEXT NOT NULL DEFAULT 'Pertemuan',
                isi          TEXT NOT NULL DEFAULT '',
                dibuat       TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS tindak_lanjut (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                dosen      TEXT NOT NULL,
                kelas_id   INTEGER NOT NULL,
                nim        TEXT NOT NULL,
                isi        TEXT NOT NULL DEFAULT '',
                status     TEXT NOT NULL DEFAULT 'Belum',
                tenggat    TEXT NOT NULL DEFAULT '',
                dibuat     TEXT NOT NULL DEFAULT '',
                diperbarui TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS pengumuman (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                kelas_id  INTEGER NOT NULL
                          REFERENCES kelas(id) ON DELETE CASCADE,
                dosen     TEXT NOT NULL,
                judul     TEXT NOT NULL,
                isi       TEXT NOT NULL,
                berlaku    TEXT NOT NULL DEFAULT '',
                dibuat    TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS pengumuman_tutup (
                pengumuman_id INTEGER NOT NULL
                              REFERENCES pengumuman(id) ON DELETE CASCADE,
                nim           TEXT NOT NULL,
                waktu         TEXT NOT NULL DEFAULT '',
                PRIMARY KEY (pengumuman_id, nim)
            );
            """
        )




# ---------------------------------------------------------------------------
# TAMBAHAN REVISI: PENGELOLAAN KELAS & RENCANA & CATATAN NILAI
# ---------------------------------------------------------------------------
def arsipkan_kelas(kelas_id: int, dosen: str, db_path=None) -> bool:
    """Menandai kelas selesai (hapus dari daftar aktif) hanya milik dosen."""
    lama = ambil_kelas(kelas_id, db_path)
    if not lama or lama["dosen"] != str(dosen or "").strip().lower():
        return False
    with koneksi(db_path) as conn:
        conn.execute(
            "UPDATE kelas SET selesai = 1 WHERE id = ? AND dosen = ?",
            (int(kelas_id), str(dosen or "").strip().lower()),
        )
    return True


def ubah_kelas(kelas_id: int, dosen: str, nama: str | None = None,
               tahun_ajaran: str | None = None, db_path=None) -> bool:
    """Mengubah nama/tahun kelas (pembungkus eksplisit dari perbarui_kelas)."""
    return perbarui_kelas(kelas_id, dosen, nama=nama, tahun_ajaran=tahun_ajaran,
                          db_path=db_path)


def buat_kelas(dosen: str, nama: str, tahun_ajaran: str, kode: str,
               db_path=None) -> int:
    """Membuat kelas baru; mengembalikan id kelas."""
    from datetime import datetime, timezone
    waktu = datetime.now(timezone.utc).isoformat()
    with koneksi(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO kelas (dosen, nama, tahun_ajaran, kode, terbuka, "
            "dibuat) VALUES (?, ?, ?, ?, 1, ?)",
            (str(dosen or "").strip().lower(), str(nama or "").strip(),
             str(tahun_ajaran or "").strip(), str(kode or "").strip().upper(),
             waktu),
        )
        return int(cur.lastrowid)


def ambil_kelas(kelas_id: int, db_path=None) -> dict | None:
    _siapkan_kolom_kelas_jika_perlu(db_path)
    with koneksi(db_path) as conn:
        row = conn.execute(
            "SELECT id, dosen, nama, tahun_ajaran, kode, terbuka, dibuat, "
            "selesai, batas_daftar FROM kelas WHERE id = ?", (int(kelas_id),),
        ).fetchone()
    return dict(row) if row else None


def ambil_kelas_kode(kode: str, db_path=None) -> dict | None:
    _siapkan_kolom_kelas_jika_perlu(db_path)
    with koneksi(db_path) as conn:
        row = conn.execute(
            "SELECT id, dosen, nama, tahun_ajaran, kode, terbuka, dibuat, "
            "selesai, batas_daftar FROM kelas WHERE UPPER(kode) = UPPER(?)",
            (str(kode or "").strip(),),
        ).fetchone()
    return dict(row) if row else None


def daftar_kelas_dosen(dosen: str, db_path=None,
                       sertakan_arsip: bool = True) -> list[dict]:
    _siapkan_kolom_kelas_jika_perlu(db_path)
    with koneksi(db_path) as conn:
        rows = conn.execute(
            "SELECT id, dosen, nama, tahun_ajaran, kode, terbuka, dibuat, "
            "selesai, batas_daftar FROM kelas WHERE dosen = ? ORDER BY id",
            (str(dosen or "").strip().lower(),),
        ).fetchall()
    daftar = [dict(r) for r in rows]
    if not sertakan_arsip:
        daftar = [r for r in daftar if not r.get("selesai")]
    return daftar


def perbarui_kelas(kelas_id: int, dosen: str, nama: str | None = None,
                   tahun_ajaran: str | None = None,
                   kode: str | None = None,
                   terbuka: bool | None = None, db_path=None) -> bool:
    """Mengubah kelas hanya bila milik dosen tersebut. True bila berubah."""
    lama = ambil_kelas(kelas_id, db_path)
    if not lama or lama["dosen"] != str(dosen or "").strip().lower():
        return False
    nama_baru = lama["nama"] if nama is None else str(nama).strip()
    tahun_baru = (lama["tahun_ajaran"] if tahun_ajaran is None
                  else str(tahun_ajaran).strip())
    kode_baru = (lama["kode"] if kode is None
                 else str(kode).strip().upper())
    terbuka_baru = lama["terbuka"] if terbuka is None else int(bool(terbuka))
    try:
        with koneksi(db_path) as conn:
            conn.execute(
                "UPDATE kelas SET nama = ?, tahun_ajaran = ?, kode = ?, "
                "terbuka = ? WHERE id = ? AND dosen = ?",
                (nama_baru, tahun_baru, kode_baru, terbuka_baru,
                 int(kelas_id), str(dosen or "").strip().lower()),
            )
        return True
    except sqlite3.IntegrityError:
        return False


def ajukan_keanggotaan(kelas_id: int, nim: str, persetujuan: bool,
                       db_path=None) -> dict:
    """Mengajukan diri ke kelas (status 'menunggu') dengan persetujuan eksplisit.

    Mahasiswa yang sudah 'aktif' atau 'menunggu' tidak bisa mengajukan ulang;
    mahasiswa yang 'keluar'/'ditolak' boleh mengajukan lagi.
    """
    from datetime import datetime, timezone
    nim_bersih = str(nim or "").strip().upper()
    waktu = datetime.now(timezone.utc).isoformat()
    if not nim_bersih:
        return {"ok": False, "pesan": "NIM tidak valid."}
    if not persetujuan:
        return {"ok": False, "pesan": "Kamu harus menyetujui data yang "
                                      "dibagikan terlebih dahulu."}
    with koneksi(db_path) as conn:
        lama = conn.execute(
            "SELECT status FROM keanggotaan WHERE kelas_id = ? AND nim = ?",
            (int(kelas_id), nim_bersih),
        ).fetchone()
        if lama and lama["status"] in ("aktif", "menunggu"):
            return {"ok": False, "pesan": "Kamu sudah terdaftar di kelas ini "
                                          f"(status: {lama['status']})."}
        conn.execute(
            "INSERT INTO keanggotaan (kelas_id, nim, status, persetujuan, "
            "waktu) VALUES (?, ?, 'menunggu', 1, ?) "
            "ON CONFLICT(kelas_id, nim) DO UPDATE SET status = 'menunggu', "
            "persetujuan = 1, waktu = excluded.waktu",
            (int(kelas_id), nim_bersih, waktu),
        )
    return {"ok": True, "status": "menunggu"}


def ambil_keanggotaan(kelas_id: int, nim: str, db_path=None) -> dict | None:
    with koneksi(db_path) as conn:
        row = conn.execute(
            "SELECT kelas_id, nim, status, persetujuan, waktu "
            "FROM keanggotaan WHERE kelas_id = ? AND nim = ?",
            (int(kelas_id), str(nim or "").strip().upper()),
        ).fetchone()
    return dict(row) if row else None


def daftar_anggota_kelas(kelas_id: int, status: str = "aktif",
                         db_path=None) -> list[dict]:
    with koneksi(db_path) as conn:
        rows = conn.execute(
            "SELECT kelas_id, nim, status, persetujuan, waktu "
            "FROM keanggotaan WHERE kelas_id = ? AND status = ? "
            "ORDER BY waktu, nim",
            (int(kelas_id), str(status or "aktif").strip().lower()),
        ).fetchall()
    return [dict(r) for r in rows]


def ubah_status_keanggotaan(kelas_id: int, nim: str, status_baru: str,
                            db_path=None) -> bool:
    """Mengubah status keanggotaan (menunggu/aktif/keluar/ditolak)."""
    status_baku = str(status_baru or "").strip().lower()
    if status_baku not in ("menunggu", "aktif", "keluar", "ditolak"):
        return False
    with koneksi(db_path) as conn:
        cur = conn.execute(
            "UPDATE keanggotaan SET status = ? WHERE kelas_id = ? AND nim = ?",
            (status_baku, int(kelas_id), str(nim or "").strip().upper()),
        )
        return cur.rowcount > 0


def dosen_dari_kelas(kelas_id: int, db_path=None) -> str:
    kelas = ambil_kelas(kelas_id, db_path)
    return kelas["dosen"] if kelas else ""


def kelas_mahasiswa(nim: str, db_path=None) -> list[dict]:
    """Daftar kelas yang diikuti/diajukan mahasiswa beserta nama dosen."""
    with koneksi(db_path) as conn:
        rows = conn.execute(
            "SELECT k.id, k.dosen, k.nama, k.tahun_ajaran, k.kode, k.terbuka, "
            "k.dibuat, a.status, a.persetujuan, a.waktu "
            "FROM keanggotaan a JOIN kelas k ON k.id = a.kelas_id "
            "WHERE a.nim = ? AND a.status IN ('menunggu', 'aktif', 'ditolak') "
            "ORDER BY a.waktu DESC, k.id DESC",
            (str(nim or "").strip().upper(),),
        ).fetchall()
    return [dict(r) for r in rows]


def catat_jejak_akses(dosen: str, mahasiswa: str, halaman: str,
                      db_path=None) -> None:
    """Mencatat setiap pembukaan data mahasiswa oleh dosen (waktu lokal)."""
    from datetime import datetime
    waktu = datetime.now().astimezone().isoformat()
    with koneksi(db_path) as conn:
        conn.execute(
            "INSERT INTO jejak_akses (dosen, mahasiswa, halaman, waktu) "
            "VALUES (?, ?, ?, ?)",
            (str(dosen or "").strip().lower(),
             str(mahasiswa or "").strip().upper(),
             str(halaman or "").strip(), waktu),
        )


def jejak_akses_untuk_mahasiswa(nim: str, db_path=None) -> list[dict]:
    """Riwayat siapa yang membuka data mahasiswa ini, terbaru dulu."""
    with koneksi(db_path) as conn:
        rows = conn.execute(
            "SELECT dosen, mahasiswa, halaman, waktu FROM jejak_akses "
            "WHERE mahasiswa = ? ORDER BY waktu DESC, id DESC",
            (str(nim or "").strip().upper(),),
        ).fetchall()
    return [dict(r) for r in rows]


def jejak_akses_dosen(dosen: str, batas: int = 20,
                      db_path=None) -> list[dict]:
    with koneksi(db_path) as conn:
        rows = conn.execute(
            "SELECT dosen, mahasiswa, halaman, waktu FROM jejak_akses "
            "WHERE dosen = ? ORDER BY waktu DESC, id DESC LIMIT ?",
            (str(dosen or "").strip().lower(), int(batas)),
        ).fetchall()
    return [dict(r) for r in rows]


# --- Ambang peringatan per kelas -------------------------------------------
def ambil_ambang_peringatan(kelas_id: int, db_path=None) -> dict:
    """Ambang peringatan kelas (default bawaan bila belum disimpan)."""
    with koneksi(db_path) as conn:
        row = conn.execute(
            "SELECT ipk_merah, ipk_kuning, turun_merah, turun_kuning, "
            "sks_per_semester, sks_tertinggal_merah, selisih_target_kuning "
            "FROM ambang_peringatan WHERE kelas_id = ?", (int(kelas_id),),
        ).fetchone()
    if not row:
        return {}
    return {k: (int(row[k]) if k in ("turun_merah", "turun_kuning")
                else float(row[k]))
            for k in row.keys()}


def simpan_ambang_peringatan(kelas_id: int, ambang: dict, db_path=None) -> None:
    """Menyimpan ambang peringatan untuk satu kelas."""
    import lampu
    a = lampu.ambang_lengkap(ambang)
    with koneksi(db_path) as conn:
        conn.execute(
            "INSERT INTO ambang_peringatan (kelas_id, ipk_merah, ipk_kuning, "
            "turun_merah, turun_kuning, sks_per_semester, "
            "sks_tertinggal_merah, selisih_target_kuning) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(kelas_id) DO UPDATE SET "
            "ipk_merah = excluded.ipk_merah, "
            "ipk_kuning = excluded.ipk_kuning, "
            "turun_merah = excluded.turun_merah, "
            "turun_kuning = excluded.turun_kuning, "
            "sks_per_semester = excluded.sks_per_semester, "
            "sks_tertinggal_merah = excluded.sks_tertinggal_merah, "
            "selisih_target_kuning = excluded.selisih_target_kuning",
            (int(kelas_id), float(a["ipk_merah"]),
             float(a["ipk_kuning"]), int(a["turun_merah"]),
             int(a["turun_kuning"]), float(a["sks_per_semester"]),
             float(a["sks_tertinggal_merah"]),
             float(a["selisih_target_kuning"])),
        )


def reset_ambang_peringatan(kelas_id: int, db_path=None) -> None:
    with koneksi(db_path) as conn:
        conn.execute(
            "DELETE FROM ambang_peringatan WHERE kelas_id = ?",
            (int(kelas_id),),
        )


# ---------------------------------------------------------------------------
# MEJA PERWALIAN: KIRIMAN RENCANA MAHASISWA (tabel kiriman_rencana)
# ---------------------------------------------------------------------------
def buat_kiriman_rencana(kelas_id: int, dosen: str, nim: str,
                         rencana: dict, catatan: str = "",
                         db_path=None) -> int:
    """Menyimpan satu kiriman rencana (status awal 'menunggu')."""
    from datetime import datetime, timezone
    waktu = datetime.now(timezone.utc).isoformat()
    with koneksi(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO kiriman_rencana (kelas_id, dosen, nim, waktu, "
            "rencana_json, catatan_mahasiswa, status, komentar_dosen, "
            "waktu_balasan) VALUES (?, ?, ?, ?, ?, ?, 'menunggu', '', '')",
            (int(kelas_id), str(dosen or "").strip().lower(),
             str(nim or "").strip().upper(), waktu,
             json.dumps(rencana or {}, ensure_ascii=False),
             str(catatan or "").strip()),
        )
        return int(cur.lastrowid)


def ambil_kiriman_rencana(kiriman_id: int, db_path=None) -> dict | None:
    with koneksi(db_path) as conn:
        row = conn.execute(
            "SELECT id, kelas_id, dosen, nim, waktu, rencana_json, "
            "catatan_mahasiswa, status, komentar_dosen, waktu_balasan "
            "FROM kiriman_rencana WHERE id = ?", (int(kiriman_id),),
        ).fetchone()
    if not row:
        return None
    hasil = dict(row)
    hasil["rencana"] = _parse_json(hasil.get("rencana_json"), {})
    return hasil


def daftar_kiriman_rencana_mahasiswa(nim: str, db_path=None) -> list[dict]:
    with koneksi(db_path) as conn:
        rows = conn.execute(
            "SELECT id, kelas_id, dosen, nim, waktu, rencana_json, "
            "catatan_mahasiswa, status, komentar_dosen, waktu_balasan "
            "FROM kiriman_rencana WHERE nim = ? "
            "ORDER BY waktu DESC, id DESC",
            (str(nim or "").strip().upper(),),
        ).fetchall()
    hasil = []
    for row in rows:
        item = dict(row)
        item["rencana"] = _parse_json(item.get("rencana_json"), {})
        hasil.append(item)
    return hasil


def daftar_kiriman_rencana_dosen(dosen: str, db_path=None) -> list[dict]:
    with koneksi(db_path) as conn:
        rows = conn.execute(
            "SELECT id, kelas_id, dosen, nim, waktu, rencana_json, "
            "catatan_mahasiswa, status, komentar_dosen, waktu_balasan "
            "FROM kiriman_rencana WHERE dosen = ? "
            "ORDER BY waktu DESC, id DESC",
            (str(dosen or "").strip().lower(),),
        ).fetchall()
    hasil = []
    for row in rows:
        item = dict(row)
        item["rencana"] = _parse_json(item.get("rencana_json"), {})
        hasil.append(item)
    return hasil


def perbarui_kiriman_status(kiriman_id: int, dosen: str, status: str,
                            komentar: str, db_path=None) -> bool:
    """Memperbarui HANYA status & komentar dosen (isi rencana tidak diubah)."""
    from datetime import datetime, timezone
    status_baku = str(status or "").strip().lower()
    if status_baku not in ("menunggu", "disetujui", "perlu_revisi"):
        return False
    waktu = datetime.now(timezone.utc).isoformat()
    with koneksi(db_path) as conn:
        cur = conn.execute(
            "UPDATE kiriman_rencana SET status = ?, komentar_dosen = ?, "
            "waktu_balasan = ? WHERE id = ? AND dosen = ?",
            (status_baku, str(komentar or "").strip(), waktu,
             int(kiriman_id), str(dosen or "").strip().lower()),
        )
        return cur.rowcount > 0


# ---------------------------------------------------------------------------
# TAHAP 3: CATATAN BIMBINGAN, TINDAK LANJUT, PENGUMUMAN
# ---------------------------------------------------------------------------
def buat_catatan_bimbingan(dosen: str, kelas_id: int, nim: str,
                           tanggal: str, jenis: str, isi: str,
                           db_path=None) -> int:
    from datetime import datetime, timezone
    dibuat = datetime.now(timezone.utc).isoformat()
    with koneksi(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO catatan_bimbingan (dosen, kelas_id, nim, tanggal, "
            "jenis, isi, dibuat) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (str(dosen or "").strip().lower(), int(kelas_id),
             str(nim or "").strip().upper(), str(tanggal or "").strip(),
             str(jenis or "Pertemuan").strip(), str(isi or "").strip(),
             dibuat),
        )
        return int(cur.lastrowid)


def daftar_catatan_bimbingan(dosen: str, nim: str | None = None,
                             db_path=None) -> list[dict]:
    """Catatan milik dosen penulis saja (tidak pernah lintas dosen)."""
    with koneksi(db_path) as conn:
        if nim:
            rows = conn.execute(
                "SELECT id, dosen, kelas_id, nim, tanggal, jenis, isi, dibuat "
                "FROM catatan_bimbingan WHERE dosen = ? AND nim = ? "
                "ORDER BY tanggal DESC, id DESC",
                (str(dosen or "").strip().lower(),
                 str(nim).strip().upper()),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT id, dosen, kelas_id, nim, tanggal, jenis, isi, dibuat "
                "FROM catatan_bimbingan WHERE dosen = ? "
                "ORDER BY tanggal DESC, id DESC",
                (str(dosen or "").strip().lower(),),
            ).fetchall()
    return [dict(r) for r in rows]


def ambil_catatan_bimbingan(catatan_id: int, db_path=None) -> dict | None:
    with koneksi(db_path) as conn:
        row = conn.execute(
            "SELECT id, dosen, kelas_id, nim, tanggal, jenis, isi, dibuat "
            "FROM catatan_bimbingan WHERE id = ?", (int(catatan_id),),
        ).fetchone()
    return dict(row) if row else None


def hapus_catatan_bimbingan(catatan_id: int, dosen: str,
                            db_path=None) -> bool:
    with koneksi(db_path) as conn:
        cur = conn.execute(
            "DELETE FROM catatan_bimbingan WHERE id = ? AND dosen = ?",
            (int(catatan_id), str(dosen or "").strip().lower()),
        )
        return cur.rowcount > 0


def buat_tindak_lanjut(dosen: str, kelas_id: int, nim: str, isi: str,
                       tenggat: str = "", db_path=None) -> int:
    from datetime import datetime, timezone
    waktu = datetime.now(timezone.utc).isoformat()
    with koneksi(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO tindak_lanjut (dosen, kelas_id, nim, isi, status, "
            "tenggat, dibuat, diperbarui) VALUES (?, ?, ?, ?, 'Belum', ?, ?, ?)",
            (str(dosen or "").strip().lower(), int(kelas_id),
             str(nim or "").strip().upper(), str(isi or "").strip(),
             str(tenggat or "").strip(), waktu, waktu),
        )
        return int(cur.lastrowid)


def daftar_tindak_lanjut(dosen: str, nim: str | None = None,
                         db_path=None) -> list[dict]:
    with koneksi(db_path) as conn:
        if nim:
            rows = conn.execute(
                "SELECT id, dosen, kelas_id, nim, isi, status, tenggat, "
                "dibuat, diperbarui FROM tindak_lanjut "
                "WHERE dosen = ? AND nim = ? "
                "ORDER BY CASE status WHEN 'Belum' THEN 0 WHEN 'Proses' "
                "THEN 1 ELSE 2 END, tenggat, id",
                (str(dosen or "").strip().lower(),
                 str(nim).strip().upper()),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT id, dosen, kelas_id, nim, isi, status, tenggat, "
                "dibuat, diperbarui FROM tindak_lanjut WHERE dosen = ? "
                "ORDER BY CASE status WHEN 'Belum' THEN 0 WHEN 'Proses' "
                "THEN 1 ELSE 2 END, tenggat, id",
                (str(dosen or "").strip().lower(),),
            ).fetchall()
    return [dict(r) for r in rows]


def ambil_tindak_lanjut(tindak_id: int, db_path=None) -> dict | None:
    with koneksi(db_path) as conn:
        row = conn.execute(
            "SELECT id, dosen, kelas_id, nim, isi, status, tenggat, dibuat, "
            "diperbarui FROM tindak_lanjut WHERE id = ?", (int(tindak_id),),
        ).fetchone()
    return dict(row) if row else None


def perbarui_tindak_lanjut(tindak_id: int, dosen: str, isi: str | None,
                           status: str | None, tenggat: str | None,
                           db_path=None) -> bool:
    from datetime import datetime, timezone
    lama = ambil_tindak_lanjut(tindak_id, db_path)
    if not lama or lama["dosen"] != str(dosen or "").strip().lower():
        return False
    status_baru = lama["status"] if status is None else str(status).strip()
    if status_baru not in ("Belum", "Proses", "Selesai"):
        return False
    isi_baru = lama["isi"] if isi is None else str(isi).strip()
    tenggat_baru = lama["tenggat"] if tenggat is None else str(tenggat).strip()
    with koneksi(db_path) as conn:
        conn.execute(
            "UPDATE tindak_lanjut SET isi = ?, status = ?, tenggat = ?, "
            "diperbarui = ? WHERE id = ? AND dosen = ?",
            (isi_baru, status_baru, tenggat_baru,
             datetime.now(timezone.utc).isoformat(),
             int(tindak_id), str(dosen or "").strip().lower()),
        )
    return True


def hapus_tindak_lanjut(tindak_id: int, dosen: str, db_path=None) -> bool:
    with koneksi(db_path) as conn:
        cur = conn.execute(
            "DELETE FROM tindak_lanjut WHERE id = ? AND dosen = ?",
            (int(tindak_id), str(dosen or "").strip().lower()),
        )
        return cur.rowcount > 0


def buat_pengumuman(kelas_id: int, dosen: str, judul: str, isi: str,
                    berlaku: str = "", db_path=None) -> int:
    from datetime import datetime, timezone
    waktu = datetime.now(timezone.utc).isoformat()
    with koneksi(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO pengumuman (kelas_id, dosen, judul, isi, berlaku, "
            "dibuat) VALUES (?, ?, ?, ?, ?, ?)",
            (int(kelas_id), str(dosen or "").strip().lower(),
             str(judul or "").strip(), str(isi or "").strip(),
             str(berlaku or "").strip(), waktu),
        )
        return int(cur.lastrowid)


def daftar_pengumuman_dosen(dosen: str, db_path=None) -> list[dict]:
    with koneksi(db_path) as conn:
        rows = conn.execute(
            "SELECT id, kelas_id, dosen, judul, isi, berlaku, dibuat "
            "FROM pengumuman WHERE dosen = ? ORDER BY id DESC",
            (str(dosen or "").strip().lower(),),
        ).fetchall()
    return [dict(r) for r in rows]


def ambil_pengumuman(pengumuman_id: int, db_path=None) -> dict | None:
    with koneksi(db_path) as conn:
        row = conn.execute(
            "SELECT id, kelas_id, dosen, judul, isi, berlaku, dibuat "
            "FROM pengumuman WHERE id = ?", (int(pengumuman_id),),
        ).fetchone()
    return dict(row) if row else None


def hapus_pengumuman(pengumuman_id: int, dosen: str, db_path=None) -> bool:
    with koneksi(db_path) as conn:
        cur = conn.execute(
            "DELETE FROM pengumuman WHERE id = ? AND dosen = ?",
            (int(pengumuman_id), str(dosen or "").strip().lower()),
        )
        return cur.rowcount > 0


def pengumuman_untuk_mahasiswa(nim: str, db_path=None) -> list[dict]:
    """Pengumuman dari kelas yang berstatus aktif untuk mahasiswa ini.

    Pengumuman yang sudah ditutup oleh mahasiswa tersebut tidak ikut.
    """
    nim_bersih = str(nim or "").strip().upper()
    with koneksi(db_path) as conn:
        rows = conn.execute(
            "SELECT p.id, p.kelas_id, p.dosen, p.judul, p.isi, p.berlaku, "
            "p.dibuat FROM pengumuman p "
            "JOIN keanggotaan a ON a.kelas_id = p.kelas_id "
            "WHERE a.nim = ? AND a.status = 'aktif' "
            "AND NOT EXISTS (SELECT 1 FROM pengumuman_tutup t "
            "WHERE t.pengumuman_id = p.id AND t.nim = ?) "
            "ORDER BY p.id DESC",
            (nim_bersih, nim_bersih),
        ).fetchall()
    return [dict(r) for r in rows]


def tutup_pengumuman(pengumuman_id: int, nim: str, db_path=None) -> bool:
    """Mahasiswa menutup kartu pengumuman (hanya untuk dirinya sendiri)."""
    from datetime import datetime, timezone
    nim_bersih = str(nim or "").strip().upper()
    if not nim_bersih:
        return False
    with koneksi(db_path) as conn:
        # Hanya anggota aktif kelas pengumuman yang boleh menutup.
        cek = conn.execute(
            "SELECT 1 FROM pengumuman p JOIN keanggotaan a "
            "ON a.kelas_id = p.kelas_id WHERE p.id = ? AND a.nim = ? "
            "AND a.status = 'aktif'",
            (int(pengumuman_id), nim_bersih),
        ).fetchone()
        if not cek:
            return False
        conn.execute(
            "INSERT OR REPLACE INTO pengumuman_tutup (pengumuman_id, nim, "
            "waktu) VALUES (?, ?, ?)",
            (int(pengumuman_id), nim_bersih,
             datetime.now(timezone.utc).isoformat()),
        )
    return True


def jejak_akses_dosen_rentang(dosen: str, mulai: str | None = None,
                              selesai: str | None = None,
                              db_path=None) -> list[dict]:
    """Jejak akses dosen dengan filter tanggal (YYYY-MM-DD) opsional."""
    sql = ("SELECT dosen, mahasiswa, halaman, waktu FROM jejak_akses "
           "WHERE dosen = ?")
    param = [str(dosen or "").strip().lower()]
    if mulai:
        sql += " AND substr(waktu, 1, 10) >= ?"
        param.append(str(mulai))
    if selesai:
        sql += " AND substr(waktu, 1, 10) <= ?"
        param.append(str(selesai))
    sql += " ORDER BY waktu DESC, id DESC"
    with koneksi(db_path) as conn:
        rows = conn.execute(sql, param).fetchall()
    return [dict(r) for r in rows]
