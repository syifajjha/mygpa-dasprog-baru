"""
tools/seed_demo.py — Mengisi data DEMO PALSU untuk uji lokal sisi dosen.

PERINGATAN:
- Skrip ini HANYA untuk uji lokal. Tidak berjalan otomatis.
- Semua nama dan NIM di sini PALSU ("Mahasiswa Contoh 1..8", NIM diawali
  "T" + angka) dan BUKAN data mahasiswa asli.
- Jangan menjalankan skrip ini di database produksi.

Cara pakai (dari folder repo):
    python tools/seed_demo.py
    python tools/seed_demo.py --db /path/uji.db --dosen dosen.demo

Skrip membuat / memakai:
- akun dosen palsu (username default: dosen.demo, password: dosen12345)
- 9 akun mahasiswa palsu (NIM palsu T000000001..T000000009): 8 aktif
  (Hijau/Kuning/Merah/Belum ada data) + 1 permintaan menunggu
- 1 kelas bimbingan "Kelas Demo 2026" + kode kelas
- 8 anggota aktif + 1 permintaan menunggu persetujuan
- data nilai bervariasi supaya status Hijau/Kuning/Merah/Belum ada data
  semuanya terlihat.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))


def _siapkan_env(db_path: str | None) -> None:
    if db_path:
        os.environ["MYGPA_DB"] = str(Path(db_path).resolve())


def buat_akun_palsu(db_path: str, dosen: str = "dosen.demo") -> None:
    import auth
    import db
    store = auth.SQLiteAuthStore(db_path)
    auth.siapkan_tabel(store)

    # Dosen palsu: daftar lewat kode undangan sementara (tidak ada di kode).
    if not store.ambil_akun(auth.PERAN_DOSEN, dosen):
        kode = auth.buat_kode_pemulihan()
        os.environ["KODE_UNDANGAN_DOSEN"] = kode
        try:
            auth.buat_akun("Dosen", dosen, "Dosen Contoh", "dosen12345",
                           kode_undangan=kode, store=store)
        finally:
            os.environ.pop("KODE_UNDANGAN_DOSEN", None)

    for i in range(1, 10):
        nim = f"T00000000{i}"  # NIM palsu (bukan format NIM asli)
        if not store.ambil_akun(auth.PERAN_MAHASISWA, nim):
            # Daftar langsung lewat store (NIM palsu sengaja tidak mengikuti
            # pola NIM asli supaya jelas data uji).
            from auth import hash_kode_pemulihan, hash_password
            kode = auth.buat_kode_pemulihan()
            store.tambah_akun(
                auth.PERAN_MAHASISWA, nim, f"Mahasiswa Contoh {i}",
                hash_password("mahasiswa123"), hash_kode_pemulihan(kode),
                auth._utcnow().isoformat())
    db.siapkan_database(db_path)


def _profil_dan_nilai(db_path: str, nim: str, nama: str,
                      semester: list[dict], target_ipk: float) -> None:
    import db
    db.siapkan_database(db_path)
    db.siapkan_tabel_studi(db_path)
    db.siapkan_tabel_rencana(db_path)
    db.siapkan_tabel_batas_sks(db_path)
    db.siapkan_kolom_target(db_path)
    db.siapkan_kolom_syarat_lulus(db_path)
    db.siapkan_tabel_checklist(db_path)
    db.siapkan_tabel_tugas_akhir(db_path)
    db.simpan_profil(nama, "S1 - Teknik Informatika", target_ipk,
                     fakultas="Fakultas Komunikasi dan Informatika",
                     db_path=db_path)
    db.simpan_target(None, target_ipk, "", None, db_path=db_path)
    for nama_sem, mk_list in semester:
        sid = db.tambah_semester(nama_sem, db_path=db_path)
        for nama_mk, sks, nilai in mk_list:
            db.tambah_mata_kuliah(sid, nama_mk, sks, nilai, db_path=db_path)


def isi_demo(db_path: str, dosen: str = "dosen.demo") -> dict:
    import db
    import kelas
    buat_akun_palsu(db_path, dosen)

    data_dir = Path(db_path).parent / "data_pengguna"
    data_dir.mkdir(parents=True, exist_ok=True)

    # Mata kuliah dibuat 7 mata kuliah x 3 SKS = 21 SKS per semester supaya
    # rencana SKS (20 SKS/semester) terpenuhi dan status bervariasi.
    mk_dasar = ["Algoritma", "Matematika", "Fisika", "Bahasa Inggris",
                "Struktur Data", "Basis Data", "Jaringan"]
    mk_lanjut = ["Pemrograman Web", "Kecerdasan Buatan", "Statistika",
                 "Rekayasa Perangkat Lunak", "Keamanan Informasi",
                 "Data Mining", "Sistem Operasi"]

    def _semester(nilai_per_semester: list[list[str]]) -> list[dict]:
        hasil_sem = []
        for nomor, daftar_nilai in enumerate(nilai_per_semester, start=1):
            nama_mk = mk_dasar if nomor == 1 else mk_lanjut
            mk = []
            for nama, nilai in zip(nama_mk, daftar_nilai):
                mk.append((f"{nama} {nomor}", 3, nilai))
            hasil_sem.append((f"Semester {nomor}", mk))
        return hasil_sem

    skenario = {
        # 1 Hijau: IPK kuat, IP stabil/naik.
        1: (3.75, _semester([["A"] * 7, ["A", "A", "A", "A", "AB", "AB", "A"]])),
        # 2 Hijau: IPK aman.
        2: (3.40, _semester([["AB", "B", "AB", "AB", "A", "B", "AB"],
                             ["AB", "AB", "B", "AB", "AB", "B", "AB"]])),
        # 3 Kuning: IPK antara 2.00 dan 2.75.
        3: (2.40, _semester([["B", "BC", "C", "B", "BC", "C", "B"],
                             ["BC", "C", "BC", "C", "B", "BC", "C"]])),
        # 4 Kuning: IP turun 2 semester berturut-turut.
        4: (3.20, _semester([["A"] * 7,
                             ["A", "A", "A", "A", "AB", "AB", "AB"],
                             ["AB", "B", "AB", "B", "B", "AB", "B"]])),
        # 5 Merah: IPK di bawah 2.00.
        5: (2.80, _semester([["C", "D", "D", "E", "C", "D", "D"],
                             ["D", "C", "D", "D", "D", "C", "D"]])),
        # 6 Merah: IP turun 3 semester berturut-turut.
        6: (3.10, _semester([["A"] * 7,
                             ["A", "A", "A", "AB", "AB", "AB", "AB"],
                             ["AB", "AB", "B", "AB", "B", "B", "AB"],
                             ["B", "BC", "B", "BC", "BC", "B", "BC"]])),
        # 7 Kuning: IPK tertinggal jauh dari target 4.00.
        7: (4.00, _semester([["A", "A", "AB", "AB", "B", "AB", "AB"],
                             ["AB", "B", "AB", "B", "B", "AB", "AB"]])),
        # 8 Belum ada data: belum ada mata kuliah bernilai.
        8: (3.50, []),
    }

    for i, (target, sem) in skenario.items():
        nim = f"T00000000{i}"
        nama = f"Mahasiswa Contoh {i}"
        path_mhs = data_dir / f"mahasiswa_{nim}.db"
        if path_mhs.exists():
            path_mhs.unlink()
        _profil_dan_nilai(str(path_mhs), nim, nama, sem, target)

    kode_kelas = None
    kelas_dosen = kelas.daftar_kelas(dosen, db.path_utama())
    if not kelas_dosen:
        hasil = kelas.buat_kelas(dosen, "Kelas Demo 2026", "2026/2027",
                                 db.path_utama())
        kode_kelas = hasil["kelas"]["kode"]
        kelas_id = hasil["kelas"]["id"]
    else:
        kode_kelas = kelas_dosen[0]["kode"]
        kelas_id = kelas_dosen[0]["id"]

    for i in range(1, 10):
        nim = f"T00000000{i}"
        anggota = db.ambil_keanggotaan(kelas_id, nim, db.path_utama())
        if not anggota:
            db.ajukan_keanggotaan(kelas_id, nim, True, db.path_utama())
        if i <= 8:
            db.ubah_status_keanggotaan(kelas_id, nim, "aktif", db.path_utama())
    # Mahasiswa ke-9 tetap 'menunggu' supaya tombol Setujui/Tolak terlihat.
    return {
        "dosen": dosen,
        "password_dosen": "dosen12345",
        "kode_kelas": kode_kelas,
        "kelas_id": kelas_id,
        "jumlah_aktif": 8,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Isi data DEMO PALSU untuk uji lokal sisi dosen.")
    parser.add_argument("--db", default=str(BASE_DIR / "mygpa.db"),
                        help="Path database utama (default: mygpa.db)")
    parser.add_argument("--dosen", default="dosen.demo",
                        help="Username dosen palsu (default: dosen.demo)")
    args = parser.parse_args()
    _siapkan_env(args.db)

    import db
    db.DB_PATH = Path(args.db).resolve()
    db.siapkan_database(args.db)
    db.siapkan_tabel_kelas(args.db)
    hasil = isi_demo(args.db, args.dosen)
    print("Data demo palsu berhasil diisi (HANYA untuk uji lokal):")
    print(f"  Dosen   : {hasil['dosen']} / {hasil['password_dosen']}")
    print(f"  Kelas   : id={hasil['kelas_id']} kode={hasil['kode_kelas']}")
    print("  Anggota : 8 aktif + 1 menunggu persetujuan")
    print("  NIM palsu: T000000001 .. T000000009 (Mahasiswa Contoh 1..9)")
    print("PERINGATAN: data ini palsu, jangan dipakai di produksi.")


if __name__ == "__main__":
    main()
