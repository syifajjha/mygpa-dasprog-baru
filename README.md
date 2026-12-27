# MyGPA Dasprog — Versi Baru (Tampilan PKM)

Aplikasi **Sistem Informasi Nilai & IPK Mahasiswa** versi Streamlit dengan
tampilan baru (tema ungu–indigo PKM). Fitur, teks, alur, dan rumus perhitungan
sama dengan aplikasi asli `mygpa-dasprog.streamlit.app`.

Repo ini **terpisah** dari aplikasi lama supaya link lama tidak berubah.

## Menjalankan lokal

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Isi

- `app.py` — aplikasi Streamlit (tampilan versi baru, tema PKM)
- `banner.jpeg` — banner header
- `.streamlit/config.toml` — tema warna Streamlit
- `requirements.txt` — dependensi
- `test_ganti_password.py` — uji otomatis (46 pengujian)

## Database

Database dibuat otomatis: `data_ipk_baru.db` (tidak ikut di-commit).

## Deploy Streamlit (link baru)

Repo ini sengaja terpisah dari repo aplikasi lama. Cara menerbitkan link:

1. Buka https://share.streamlit.io/new (login dengan GitHub `syifajjha`).
2. Pilih repository **syifajjha/mygpa-dasprog-baru**, branch `main`,
   Main file `app.py`.
3. Klik **Deploy**. Subdomain yang disarankan:
   `mygpa-dasprog-baru` → link menjadi
   https://mygpa-dasprog-baru.streamlit.app/ (belum dipakai, jadi link lama
   `mygpa-dasprog.streamlit.app` tetap aman).
