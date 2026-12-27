# My GPA — Kalkulator Nilai, IP, IPK & Target Akademik (Versi PKM)

Aplikasi Streamlit **My GPA** untuk mahasiswa Universitas Muhammadiyah
Surakarta: hitung IP semester dan IPK, simulasi nilai, target akademik,
perencana semester, analisis nilai, dan pengaturan aturan akademik.

**Tanpa login/sign in** — pengguna langsung membuka kalkulator. Data tiap
pengunjung disimpan di SQLite (tabel `kalkulator_state`) dengan ID tamu acak
di URL (`?tamu=...`), jadi bisa dibuka lagi lewat alamat yang sama.

## Menjalankan lokal

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Isi repo

- `app.py` — entry point Streamlit (router, database, ID tamu, banner, tema)
- `kalkulator_ui.py` — 10 halaman fitur (Beranda, Dashboard, IP Semester,
  IPK Kumulatif, Nilai Akhir, Simulator, Target Akademik, Perencana, Analisis,
  Pengaturan) + popup onboarding Fakultas/Prodi
- `hitung.py` — logika perhitungan murni (IP, IPK, nilai akhir, minimum,
  simulasi, target, proyeksi, analisis, Ringkasan Cerdas)
- `data_kampus.py` — konstanta `FAKULTAS_PRODI` Universitas Muhammadiyah
  Surakarta (hanya untuk profil; bukan daftar mata kuliah)
- `banner.jpeg` — banner header
- `.streamlit/config.toml` — tema Streamlit
- `requirements.txt` — dependensi (`streamlit`, `pandas`)
- `test_*.py` — uji otomatis:
  - `test_hitung.py` (uji unit logika, 52 pengujian)
  - `test_aplikasi.py` (AppTest halaman & kalkulasi, 25 pengujian)
  - `test_fitur_lanjutan.py` (AppTest simulator/target/pengaturan, 17 pengujian)
  - `test_profil_onboarding.py` (AppTest onboarding fakultas/prodi, 25 pengujian)

## Database

`data_ipk_baru.db` dibuat otomatis dan tidak ikut di-commit. Skala bobot,
ambang nilai, batas SKS, dan syarat predikat adalah default yang bisa diubah
di halaman Pengaturan — **sesuaikan dengan aturan kampus**.
