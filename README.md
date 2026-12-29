# MyGPA — Kalkulator IP & IPK (Streamlit)

Aplikasi web kalkulator **Indeks Prestasi (IP)** dan **Indeks Prestasi
Kumulatif (IPK)** dengan Python + Streamlit. Pengguna bisa **masuk/daftar
akun** (mahasiswa dengan NIM, dosen dengan username + kode undangan) atau
tetap memakai **mode tamu "Coba tanpa akun"** yang menyimpan kode data di URL
(`?tamu=...`).

## Struktur folder

```
.
├── app.py                    # tampilan, navigasi, sesi login & pengalihan
├── auth.py                   # akun, hash scrypt, kode pemulihan, token sesi
├── auth_page.py              # halaman masuk/daftar/lupa password + gaya
├── calc.py                   # fungsi perhitungan murni (tanpa Streamlit)
├── db.py                     # koneksi & operasi SQLite (data akademik)
├── excel_export.py           # ekspor rekap Excel
├── pdf_export.py             # ekspor rekap PDF
├── requirements.txt          # dependensi utama
├── requirements-dev.txt      # dependensi pengujian (pytest)
├── .streamlit/
│   ├── config.toml
│   └── secrets.toml.example  # contoh isi KODE_UNDANGAN_DOSEN
├── assets/                   # banner, logo, latar halaman masuk
├── tests/                    # uji unit + AppTest
└── mygpa.db                  # dibuat otomatis (diabaikan git)
```

## Cara menjalankan

1. (Opsional) buat virtual environment:

   ```bash
   python -m venv .venv
   # Windows:
   .venv\Scripts\activate
   # Linux/macOS:
   source .venv/bin/activate
   ```

2. Pasang dependensi:

   ```bash
   pip install -r requirements.txt
   ```

3. Jalankan aplikasi:

   ```bash
   streamlit run app.py
   ```

   Browser akan terbuka ke `http://localhost:8501`.

## Akun, masuk/daftar, dan sesi

- **Mahasiswa** masuk dengan **NIM + password** yang dibuat sendiri saat
  mendaftar. Format NIM: satu huruf diikuti 9 angka (contoh `L300260046`,
  konstanta `POLA_NIM` di `auth.py`).
- **Dosen** masuk dengan **username + password** yang dibuat sendiri saat
  mendaftar (huruf kecil, angka, titik, garis bawah; 4–30 karakter).
- **Mode tamu** lewat tombol **"Coba tanpa akun"** tetap sama seperti
  sebelumnya: data tersimpan di database utama dan kode tamu ada di URL
  (`?tamu=...`).
- Password hanya disimpan sebagai **hash `scrypt` dengan salt acak per akun**
  (tidak pernah teks asli, tidak memakai SHA-256 polos). Kode pemulihan juga
  disimpan dalam bentuk hash.
- Salah password **5 kali berturut-turut** mengunci akun **5 menit**.
  Hitungan disimpan di database (`akun.gagal_login`, `akun.terkunci_sampai`),
  jadi tidak bisa dilewati dengan refresh halaman.
- Satu NIM/username hanya bisa punya satu akun.
- Setelah daftar/reset password, aplikasi menampilkan **satu kode pemulihan**
  (4 kelompok 4 karakter) yang hanya tampil sekali dan harus disimpan.
- **"Lupa password?"** meminta NIM/username + kode pemulihan, lalu pengguna
  membuat password baru dan mendapat kode pemulihan pengganti.
- Sesi login disimpan di `st.session_state`. Bila memungkinkan, login juga
  dipertahankan saat halaman di-refresh lewat **token sesi acak bertanda
  tangan HMAC** yang disimpan di cookie `mygpa_sesi` dan berlaku **7 hari**.
- Data mahasiswa yang login terikat ke akunnya (database
  `data_pengguna/mahasiswa_<NIM>.db`), bukan ke kode tamu. Bila pengguna
  membawa kode tamu di URL (`?tamu=...`) dan database tamu berisi data,
  aplikasi menawarkan sekali **"Pindahkan data tamu ke akunku?"** lalu
  menyalin datanya ke akun.
- Dosen yang berhasil masuk melihat halaman sementara **"Dasbor dosen (segera
  hadir)"** berisi sapaan dan tombol **Keluar**. Dasbor dosen lengkap
  dikerjakan terpisah.
- Sidebar menampilkan nama, peran, dan tombol **Keluar**.

### Kode undangan dosen

Pendaftaran dosen hanya berhasil bila kode undangan benar. Kode dibaca dari
`st.secrets["KODE_UNDANGAN_DOSEN"]` atau environment variable dengan nama
sama. **Tidak ada kode bawaan di kode program.** Bila belum diisi,
pendaftaran dosen dinonaktifkan dengan pesan *"Pendaftaran dosen belum
dibuka"*.

Cara mengisi secara lokal:

```bash
cp .streamlit/secrets.toml.example .streamlit/secrets.toml
# lalu edit .streamlit/secrets.toml dan ganti nilainya:
# KODE_UNDANGAN_DOSEN = "kode-rahasiamu"
```

Cara mengisi di **Streamlit Community Cloud**:

1. Buka aplikasi di dashboard Streamlit Cloud → **Settings** → **Secrets**.
2. Tambahkan baris:

   ```toml
   KODE_UNDANGAN_DOSEN = "kode-rahasiamu"
   ```

3. Simpan; aplikasi akan memuat ulang rahasia tersebut.

Berkas `.streamlit/secrets.toml` sudah masuk `.gitignore` dan **tidak boleh
di-commit**. Jangan menaruh kode atau rahasia apa pun di repositori.

## Penyimpanan & batasan

- Akun, sesi, dan data tamu berada di SQLite `mygpa.db` (atau path dari
  environment variable `MYGPA_DB`). Tabel akun (`akun`, `sesi`,
  `rahasia_auth`) terpisah dari tabel data nilai yang lama; tabel lama tidak
  diubah.
- Data akademik mahasiswa yang login disimpan di `data_pengguna/` sesuai NIM.
- **Penting untuk Streamlit Cloud:** berkas SQLite bisa kembali kosong saat
  aplikasi di-restart/redeploy. Untuk pemakaian sungguhan perlu database
  permanen (misalnya Supabase). Modul `auth.py` memakai antarmuka
  `PenyimpananAuth` sehingga penyimpanan bisa diganti tanpa mengubah halaman.
- Berkas `.db` dan folder `data_pengguna/` diabaikan oleh git.

## Menjalankan pengujian

```bash
pip install -r requirements-dev.txt
pytest -q
```

Uji mencakup `tests/test_auth.py` (fungsi auth: daftar, login, kunci 5×,
hash password, kode undangan, pemulihan password, token sesi) dan
`tests/test_auth_page.py` (AppTest: halaman masuk/daftar, login, penguncian,
dosen, lupa password, mode tamu, pemisahan peran).

## Menu di sidebar (setelah login atau mode tamu)

| Menu | Isi |
| --- | --- |
| **Beranda** | Ringkasan IPK/IP terakhir, target, dan panduan |
| **Dashboard** | Ringkasan studi dan pengaturan tampilan |
| **Profil** | Nama, fakultas, program studi, target IPK |
| **IP Semester** | Tambah/hapus semester, mata kuliah, dan nilai huruf |
| **IPK Kumulatif** | IPK keseluruhan dan rekap per semester |
| **Nilai Akhir** | Nilai akhir dari komponen berbobot |
| **Simulasi What-if** | Simulasi perubahan nilai |
| **Skenario Semester Depan** | Proyeksi IPK semester depan |
| **Simulasi Ulang Nilai** | Perhitungan jika nilai diulang |
| **Target Saya** | Target IP/IPK dan syarat predikat |
| **Statistik Nilai** | Sebaran, kontribusi, dan dampak perbaikan |
| **Syarat Lulus UMS** | Checklist syarat kelulusan |
| **Pengaturan** | Skala bobot dan ambang nilai huruf |
| **Data** | Unduh rekap Excel/PDF, reset data |

## Aturan perhitungan

1. **IP semester** = Σ(SKS × bobot nilai) ÷ Σ SKS, hanya mata kuliah yang
   sudah bernilai; nilai `-` diabaikan.
2. **IPK kumulatif** = Σ(SKS × bobot) seluruh semester ÷ total SKS; nama mata
   kuliah yang sama (tanpa beda huruf besar/kecil & spasi) dihitung sekali
   memakai percobaan terakhir.
3. Skala default: `A=4.0, AB=3.5, B=3.0, BC=2.5, C=2.0, D=1.0, E=0.0` — bisa
   diubah di menu **Pengaturan**.
4. **Nilai minimum komponen sisa** = (ambang − kontribusi komponen yang sudah
   dinilai) ÷ (bobot sisa ÷ 100).
5. **IPK maksimum semester depan** = (total mutu + 4 × SKS semester depan) ÷
   (total SKS + SKS semester depan).
