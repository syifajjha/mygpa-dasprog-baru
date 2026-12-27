# MyGPA — Kalkulator IP & IPK (Streamlit)

Aplikasi web kalkulator **Indeks Prestasi (IP)** dan **Indeks Prestasi
Kumulatif (IPK)** sederhana dengan Python + Streamlit. Semua data tersimpan
di database SQLite lokal (`mygpa.db`) yang dibuat otomatis.

## Struktur folder

```
MyGPA/
├── app.py                    # tampilan & navigasi Streamlit (7 menu di sidebar)
├── calc.py                   # fungsi perhitungan murni (tanpa Streamlit)
├── db.py                     # koneksi & operasi SQLite
├── requirements.txt          # dependensi utama
├── requirements-dev.txt      # dependensi untuk pengujian (pytest)
├── tests/
│   └── test_calc.py          # unit test calc.py dengan pytest
├── data/
│   └── kurikulum_contoh.json # contoh kurikulum (boleh kosong)
└── mygpa.db                  # dibuat otomatis saat aplikasi pertama jalan
```

### Fungsi tiap file

- **`app.py`** — antarmuka Streamlit: konfigurasi halaman, sidebar menu
  (Beranda, Profil, IP Semester, IPK Kumulatif, Nilai Akhir, Pengaturan,
  Data), form isian, dan tabel hasil. Semua penyimpanan lewat `db.py` dan
  semua perhitungan lewat `calc.py`.
- **`calc.py`** — fungsi murni tanpa Streamlit/SQLite: `ip_semester`,
  `ipk_kumulatif`, `rekap_semester`, `hitung_nilai_akhir`,
  `nilai_minimum_dibutuhkan`, `ipk_maksimum`, `konversi_huruf`, dll.
  Karena murni, fungsi-fungsi ini mudah diuji.
- **`db.py`** — lapisan SQLite: `siapkan_database()` (membuat tabel otomatis),
  operasi profil, pengaturan (skala & ambang nilai), semester, mata kuliah,
  nilai akhir, serta ekspor/impor JSON (`ekspor_semua`, `impor_semua`,
  `reset_semua`).
- **`tests/test_calc.py`** — unit test pytest untuk rumus IP, IPK (percobaan
  terakhir), nilai akhir, nilai minimum, IPK maksimum, dan penanganan
  pembagian nol.
- **`data/kurikulum_contoh.json`** — contoh kurikulum kosong (tidak dipakai
  otomatis oleh aplikasi; hanya contoh format data).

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

   Browser akan terbuka ke `http://localhost:8501`. Database `mygpa.db`
   otomatis dibuat saat aplikasi pertama dijalankan.

## Menjalankan pengujian

```bash
pip install -r requirements-dev.txt
pytest -q
```

## Menu di sidebar

| Menu | Isi |
| --- | --- |
| **Beranda** | Penjelasan singkat dan cara pakai |
| **Profil** | Nama, program studi (opsional), target IPK |
| **IP Semester** | Tambah/hapus semester, tambah mata kuliah (nama, SKS, nilai huruf), IP langsung terhitung tanpa tombol hitung |
| **IPK Kumulatif** | IPK keseluruhan, rekap per semester, dan IPK maksimum semester depan |
| **Nilai Akhir** | Nilai akhir dari komponen berbobot, status lulus/tidak, nilai minimum komponen sisa |
| **Pengaturan** | Ubah skala bobot nilai & ambang nilai huruf |
| **Data** | Unduh / impor data JSON, reset data |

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

## Penyimpanan

Semua data disimpan di SQLite `mygpa.db` (tabel `profil`, `pengaturan`,
`semester`, `mata_kuliah`, `nilai_akhir`) — bukan hanya di session_state.
Tabel dibuat otomatis lewat `db.siapkan_database()` saat aplikasi dijalankan.
