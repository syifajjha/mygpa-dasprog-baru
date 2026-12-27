"""
data_kampus.py — Data fakultas dan program studi Universitas Muhammadiyah
Surakarta untuk profil mahasiswa My GPA.

Data ini HANYA untuk keperluan profil (menampilkan fakultas/prodi di
Dashboard dan Pengaturan). Tidak ada daftar mata kuliah yang dibuat otomatis
dari data ini — mata kuliah tetap diisi manual oleh mahasiswa.
"""

from __future__ import annotations

# Pilihan awal ketika mahasiswa belum memilih (keduanya opsional).
BELUM_DIPILIH = "Belum dipilih"

FAKULTAS_PRODI = {
    "Fakultas Agama Islam": [
        "S1 - Hukum Ekonomi Syari'ah",
        "S1 - Ilmu Al-Quran dan Tafsir",
        "S1 - Pendidikan Agama Islam",
        "S2 - Hukum Ekonomi Syari'ah",
        "S2 - Pendidikan Agama Islam",
        "S3 - Pendidikan Agama Islam",
    ],
    "Fakultas Ekonomi dan Bisnis": [
        "S1 - Akuntansi",
        "S1 - Bisnis Digital",
        "S1 - Ekonomi Pembangunan",
        "S1 - Manajemen",
        "S2 - Akuntansi",
        "S2 - Manajemen",
        "S3 - Ilmu Manajemen",
    ],
    "Fakultas Farmasi": [
        "S1 - Farmasi",
        "Profesi - Apoteker",
        "S2 - Farmasi",
        "S3 - Farmasi",
    ],
    "Fakultas Geografi": [
        "S1 - Geografi",
        "S1 - Sains Informasi Geografi",
    ],
    "Fakultas Hukum dan Ilmu Politik": [
        "S1 - Administrasi Publik",
        "S1 - Hubungan Internasional",
        "S1 - Ilmu Hukum",
        "S2 - Ilmu Hukum",
        "S3 - Ilmu Hukum",
    ],
    "Fakultas Ilmu Kesehatan": [
        "S1 - Fisioterapi",
        "S1 - Ilmu Gizi",
        "S1 - Keperawatan",
        "S1 - Kesehatan Masyarakat",
        "Profesi - Dietisien",
        "Profesi - Fisioterapi",
        "Profesi - Ners",
        "S2 - Keperawatan",
        "S2 - Fisioterapi",
    ],
    "Fakultas Kedokteran": [
        "S1 - Kedokteran",
        "Profesi - Dokter",
        "S2 - Administrasi Rumah Sakit",
    ],
    "Fakultas Kedokteran Gigi": [
        "S1 - Pendidikan Dokter Gigi",
        "Profesi - Dokter Gigi",
    ],
    "Fakultas Keguruan dan Ilmu Pendidikan": [
        "S1 - Pendidikan Akuntansi",
        "S1 - Pendidikan Bahasa Inggris",
        "S1 - Pendidikan Bahasa dan Sastra Indonesia",
        "S1 - Pendidikan Biologi",
        "S1 - Pendidikan Geografi",
        "S1 - Pendidikan Guru Sekolah Dasar",
        "S1 - Pendidikan Guru Pendidikan Anak Usia Dini",
        "S1 - Pendidikan Matematika",
        "S1 - Pendidikan Teknik Informatika",
        "S1 - Pendidikan Jasmani",
        "S1 - Pendidikan Pancasila dan Kewarganegaraan",
        "Profesi - Pendidikan Profesi Guru",
        "S2 - Administrasi Pendidikan",
        "S2 - Pendidikan Bahasa Indonesia",
        "S2 - Pendidikan Bahasa Inggris",
        "S2 - Pendidikan Dasar",
        "S2 - Pendidikan Matematika",
        "S3 - Ilmu Pendidikan",
    ],
    "Fakultas Komunikasi dan Informatika": [
        "S1 - Ilmu Komunikasi",
        "S1 - Sistem Informasi",
        "S1 - Teknik Informatika",
        "S2 - Informatika",
    ],
    "Fakultas Psikologi": [
        "S1 - Psikologi",
        "Pendidikan Profesi Psikologi",
        "S2 - Psikologi",
        "S3 - Psikologi",
    ],
    "Fakultas Teknik": [
        "S1 - Arsitektur",
        "S1 - Teknik Elektro",
        "S1 - Teknik Industri",
        "S1 - Teknik Kimia",
        "S1 - Teknik Mesin",
        "S1 - Teknik Sipil",
        "Profesi - Profesi Insinyur",
        "S2 - Teknik Kimia",
        "S2 - Teknik Mesin",
        "S2 - Teknik Sipil",
        "S3 - Teknik Mesin",
    ],
}


def daftar_fakultas() -> list[str]:
    """Pilihan fakultas untuk selectbox (diawali 'Belum dipilih')."""
    return [BELUM_DIPILIH] + list(FAKULTAS_PRODI.keys())


def daftar_prodi(fakultas: str) -> list[str]:
    """Pilihan prodi sesuai fakultas (diawali 'Belum dipilih').

    Bila fakultas masih 'Belum dipilih' atau tidak dikenal, hanya tersedia
    'Belum dipilih'.
    """
    if not fakultas or fakultas == BELUM_DIPILIH:
        return [BELUM_DIPILIH]
    prodi = FAKULTAS_PRODI.get(fakultas, [])
    return [BELUM_DIPILIH] + list(prodi)


def rapikan_profil(fakultas: str, prodi: str) -> tuple[str, str]:
    """Menormalkan pilihan profil: 'Belum dipilih' menjadi string kosong.

    Prodi yang tidak termasuk fakultas terpilih juga dikosongkan.
    """
    fak = "" if not fakultas or fakultas == BELUM_DIPILIH else str(fakultas)
    prd = "" if not prodi or prodi == BELUM_DIPILIH else str(prodi)
    if not fak:
        return "", ""
    if prd not in FAKULTAS_PRODI.get(fak, []):
        return fak, ""
    return fak, prd


def label_profil(profil: dict | None) -> str:
    """Teks ringkas profil untuk ditampilkan di Dashboard/Pengaturan."""
    profil = profil or {}
    fak = str(profil.get("fakultas", "") or "").strip()
    prd = str(profil.get("prodi", "") or "").strip()
    if not fak and not prd:
        return "Belum dipilih"
    if fak and prd:
        return f"{fak} — {prd}"
    return fak or prd
