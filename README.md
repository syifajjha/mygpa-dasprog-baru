# MyGPA — Kalkulator IP & IPK (Streamlit)

Aplikasi web kalkulator **Indeks Prestasi (IP)** dan **Indeks Prestasi
Kumulatif (IPK)** dengan Python + Streamlit. Semua fitur wajib memakai akun:
pengguna **masuk/daftar** sebagai mahasiswa (NIM) atau dosen wali (username +
kode undangan). Mode tamu ("Coba tanpa akun") sudah dihapus; parameter URL
`?tamu=...` diabaikan dan tidak memberi akses.

## Struktur folder

```
.
├── app.py                    # tampilan, navigasi, sesi login & pengalihan
├── auth.py                   # akun, hash scrypt, kode pemulihan, token sesi
├── auth_page.py              # halaman masuk/daftar/lupa password + gaya
├── calc.py                   # fungsi perhitungan murni (tanpa Streamlit)
├── db.py                     # koneksi & operasi SQLite (data akademik)
├── kelas.py                  # kelas bimbingan dosen wali + hak akses server
├── lampu.py                  # logika murni status Lampu Lalu Lintas
├── bantuan.py                # murni: simulasi bantuan & data peta panas IP
├── perwalian.py              # Meja Perwalian, simulasi, lembar, peta panas
├── jalur.py                  # murni: Jalur Lulus & Mata Kuliah Penghambat
├── tindak.py                 # catatan, tindak lanjut, pengumuman, ekspor
├── dosen_page.py             # halaman sisi dosen + halaman mahasiswa terkait
├── excel_export.py           # ekspor rekap Excel
├── pdf_export.py             # ekspor rekap PDF
├── tools/
│   └── seed_demo.py          # pengisi DATA PALSU untuk uji lokal saja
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
- **Mode tamu sudah dihapus.** Tidak ada tombol "Coba tanpa akun" dan
  parameter URL `?tamu=...` tidak membuat sesi atau menampilkan data.
  Semua halaman mahasiswa dan dosen wali hanya bisa dibuka setelah login
  (diperiksa di sisi server); tanpa login pengguna selalu diarahkan ke
  halaman masuk.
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
- Data mahasiswa yang login terikat ke akunnya
  (`data_pengguna/mahasiswa_<NIM>.db`). Pemulihan cadangan tetap tersedia
  lewat menu **Data** (impor JSON/`.mygpa`). Data lama di database utama tidak
  dihapus otomatis, tetapi tidak lagi ditawarkan untuk dipindahkan ke akun.
- Sidebar menampilkan nama, peran, dan tombol **Keluar**.
- Sisi **dosen** saat ini berisi Tahap 1 dasbor dosen wali (lihat bagian
  di bawah).

### Panduan singkat: akun dosen & kelas bimbingan

1. **Isi kode undangan** di `.streamlit/secrets.toml` (lokal) atau
   **Settings → Secrets** (Streamlit Cloud):
   `KODE_UNDANGAN_DOSEN = "kode-rahasiamu"`. Tanpa ini pendaftaran dosen
   nonaktif.
2. **Dosen mendaftar** di halaman masuk/daftar: pilih peran **Dosen**, isi
   nama, username, password, dan **kode undangan dosen**. Simpan kode
   pemulihan yang tampil sekali.
3. **Dosen membuat kelas** di menu **Kelas Bimbingan** (nama + tahun ajaran).
   Aplikasi memberi kode kelas 6 karakter kapital/angka tanpa huruf ambigu.
   Kode bisa dibuat ulang; pendaftaran bisa dibuka/tutup.
4. **Mahasiswa bergabung** lewat menu **Kelas Bimbingan**: masukkan kode
   kelas, baca penjelasan data yang dibagikan, centang persetujuan, kirim.
5. **Dosen menyetujui** permintaan bergabung. Hanya setelah berstatus
   **aktif** data mahasiswa bisa dilihat dosen. Mahasiswa bisa **keluar**
   kapan saja dan dosen langsung tidak bisa melihat datanya.
6. Semua pembukaan data mahasiswa oleh dosen dicatat di **Jejak Akses** dan
   bisa dilihat mahasiswa di menu **Kelas Bimbingan**.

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

## Sisi dosen wali (Tahap 1 dari 3)

Dosen yang masuk memakai **username + password** melihat menu dengan aksen
hijau teal dan badge **DOSEN WALI · PANEL PERWALIAN** di sidebar:

| Grup | Menu | Isi |
| --- | --- | --- |
| **UTAMA** | 🏠 Beranda Dosen Wali | Hero sapaan waktu, identitas dosen, 6 kartu perhatian, aksi cepat, ringkas kelas, aktivitas, kiriman, tindak lanjut |
| | 👤 Profil Dosen | Identitas dosen wali (nama, NIDN/NIP, fakultas, prodi, kontak, jam konsultasi) + tombol **Edit Profile** |
| | 📊 Ringkasan Kelas | Agregat kelas (minimal 5 anggota berdata) |
| **KELAS** | 🏫 Kelas Bimbingan | Buat kelas, kode 6 karakter, buka/tutup pendaftaran, setujui/tolak, keluarkan anggota |
| | 👥 Daftar Mahasiswa | Tabel mahasiswa, cari & filter, buka Detail (halaman tersembunyi) |
| **PANTAU** | 🚦 Lampu Lalu Lintas | Status Hijau/Kuning/Merah + alasan |
| | 🗺️ Peta Panas IP | Kisi IP mahasiswa × semester (non-peringkat) |
| | 🎓 Jalur Lulus | Estimasi kelulusan per kategori |
| | 📉 Mata Kuliah Penghambat | Agregat MK D/E (min 5 mahasiswa, min 3 pengambil) |
| **BIMBING** | 📨 Meja Perwalian | Kiriman rencana mahasiswa, setujui/perlu revisi |
| | 📝 Catatan & Tindak Lanjut | Catatan pertemuan + tindak lanjut |
| | 📄 Lembar Bimbingan | PDF 1 halaman A4 per mahasiswa |
| | 🧪 Ruang Simulasi Bantuan | Simulasi ubah nilai tanpa mengubah data |
| **LAINNYA** | 📢 Pengumuman | Pesan satu arah ke anggota aktif |
| | 📦 Ekspor | Rekap Excel/PDF kelas tanpa peringkat |
| | 🕵️ Jejak Akses | Riwayat halaman data yang dibuka dosen |
| | ⚙️ Pengaturan | Ambang peringatan Lampu Lalu Lintas per kelas |
| | 🔐 Keamanan Akun | Ganti sandi, nama, sesi, hapus akun |

**Pembeda mahasiswa vs dosen:** beranda mahasiswa memakai hero biru
"Beranda Mahasiswa", sidebar cerah berbadge **MAHASISWA · RUANG BELAJAR**,
banner gambar MyGPA, dan menu berisi fitur belajar (IP, IPK, nilai akhir,
simulasi, rencana, KHS, dst.). Sisi dosen wali memakai identitas visual
tersendiri yang dibedakan total:
- **Banner teal dosen** (`MyGPA · Perwalian Akademik`) menggantikan banner
  gambar mahasiswa;
- **Sidebar gelap teal** dengan logo UMS di kartu putih dan badge
  **DOSEN WALI · PANEL PERWALIAN**;
- **Latar halaman teal**, judul beraksen garis teal, kartu metrik/form/tabel/
  tab/tombol/progress bar bernuansa teal — bukan biru mahasiswa;
- **Beranda dosen** berupa pusat kendali perwalian (sapaan waktu, hero teal
  "Pusat Kendali Perwalian", 6 kartu perhatian, aksi cepat, ringkas kelas,
  aktivitas, kiriman, tindak lanjut).

Semua halaman dosen menampilkan catatan:
*"Data diisi sendiri oleh mahasiswa, bukan data resmi BAAK. Jangan
dijadikan dasar keputusan resmi."*

### Prinsip privasi (berlaku semua tahap)

- **Opt-in:** dosen hanya bisa melihat data mahasiswa yang berstatus
  **aktif** di kelas miliknya. Mahasiswa bergabung dengan memasukkan kode
  kelas dan mencentang persetujuan eksplisit (data yang dibagikan: profil,
  nilai, target, skenario).
- Mahasiswa bisa **keluar dari kelas** kapan saja; setelah itu dosen
  langsung tidak bisa melihat datanya.
- Dosen **hanya melihat**; tidak ada fitur dosen yang mengubah/menghapus
  data mahasiswa.
- Setiap pembukaan halaman **Detail** dicatat ke tabel `jejak_akses`
  (dosen, mahasiswa, halaman, waktu), dan mahasiswa bisa melihat daftarnya
  di menu **Kelas Bimbingan**.
- Tidak ada **peringkat** antarmahasiswa; hanya status dan sebaran.
- Ringkasan agregat (rata-rata, sebaran predikat, tren IP kelas) hanya
  tampil bila anggota aktif **minimal 5 orang**; jika kurang tampil
  *"Data belum cukup untuk ringkasan kelas"*.
- Pemeriksaan hak akses ada di **sisi server** (`kelas.py`), bukan hanya
  menyembunyikan menu.

### Menu mahasiswa "Kelas Bimbingan"

Ada di grup **Lainnya** pada menu mahasiswa: isian kode kelas, layar
persetujuan, status (menunggu / aktif / ditolak), nama dosen wali dan
kelasnya, tombol **Keluar dari kelas**, serta tabel *"Siapa yang membuka
datamu dan kapan"*.

### Fitur dosen Tahap 1

1. **Beranda Dosen** — kartu *"Perlu perhatian hari ini"*: jumlah status
   merah, kuning, permintaan bergabung yang menunggu, dan mahasiswa yang
   belum mengisi data; tiap kartu punya tombol menuju halaman terkait.
   Bila belum ada kelas tampil ajakan membuat kelas pertama.
2. **Kelas Bimbingan** — buat kelas (nama, tahun ajaran), kode kelas acak
   6 karakter kapital/angka tanpa karakter ambigu (0/O, 1/I), buat ulang
   kode, buka/tutup pendaftaran, daftar permintaan bergabung (Setujui /
   Tolak), dan daftar anggota aktif dengan tombol Keluarkan.
3. **Daftar Mahasiswa** — tabel nama, NIM, IPK, IP terakhir, SKS lulus,
   status lampu, waktu pembaruan terakhir; pencarian & filter status.
   Memilih mahasiswa membuka **Detail** (hanya baca): grafik tren IP per
   semester, nilai per semester, target vs capaian, syarat lulus yang belum
   terpenuhi (memakai fungsi `calc.py`). Pembukaan Detail dicatat ke
   `jejak_akses`.
4. **Lampu Lalu Lintas** — status Hijau/Kuning/Merah + alasan tertulis dan
   legenda. Aturan bawaan (bisa diubah di Pengaturan per kelas):
   - **Merah:** IPK < 2,00 atau IP turun 3 semester berturut-turut atau
     SKS lulus tertinggal >= 12 SKS dari rencana.
   - **Kuning:** IPK < 2,75 atau IP turun 2 semester berturut-turut atau
     IPK tertinggal >= 0,50 dari target.
   - **Hijau:** selain itu. **Belum ada data:** belum punya nilai.
5. **Ringkasan Kelas** — jumlah anggota, rata-rata IPK, sebaran predikat
   (grafik), tren rata-rata IP kelas per semester (minimal 5 anggota).
6. **Pengaturan** — ambang peringatan per kelas dengan tombol
   *"Kembalikan ke bawaan"*.

### Fitur dosen Tahap 2 (grup menu BIMBING)

1. **Meja Perwalian** (dosen) & **Meja Perwalian** (mahasiswa)
   - Mahasiswa: di halaman **Skenario Semester Depan** ada tombol
     **"Kirim ke dosen wali"** yang mengirim rencana (daftar mata kuliah/SKS
     dan target IP) sebagai satu kiriman bertanggal dengan catatan opsional.
     Status kiriman dan balasan dosen terlihat di halaman itu, di menu
     **Meja Perwalian** mahasiswa, dan di Beranda.
     **Prasyarat:** mahasiswa harus berstatus aktif di kelas bimbingan.
   - Dosen: daftar kiriman dengan filter **Menunggu / Disetujui / Perlu
     revisi**; membuka kiriman menampilkan rencana dan ringkasan kondisi
     akademik mahasiswa, lalu dosen memilih **Setujui** atau **Perlu revisi**
     dengan komentar. Dosen **tidak dapat mengubah isi rencana** (hanya status
     & komentar). Tabel baru: `kiriman_rencana`.
   - Jejak akses: setiap pembukaan kiriman dicatat (`Meja Perwalian`).
2. **Ruang Simulasi Bantuan**
   - Dosen memilih mahasiswa lalu mencoba skenario "kalau mata kuliah X
     menjadi nilai Y, bagaimana IP, IPK, dan predikatnya" memakai
     `calc.py`. Simulasi hanya di memori tampilan: **tidak menulis apa pun**
     ke data mahasiswa. Ada tombol **"Salin hasil sebagai saran"** untuk
     menyisipkan hasil ke komentar perwalian atau catatan Lembar Bimbingan.
   - Selalu tampil label **"Simulasi, tidak mengubah data mahasiswa"**.
   - Jejak akses: `Ruang Simulasi Bantuan`.
3. **Lembar Bimbingan**
   - Ringkasan **satu halaman A4 (PDF)** per mahasiswa untuk dibawa ke
     pertemuan: profil singkat, tren IP (tabel + grafik batang sederhana),
     IPK, SKS lulus, status lampu beserta alasan, target vs capaian, syarat
     lulus yang belum terpenuhi, dan kolom kosong catatan pertemuan. Memakai
     `reportlab` (sama dengan menu Data); teks Indonesia tampil benar.
   - Pembuatan lembar dicatat di jejak akses (`Lembar Bimbingan`).
4. **Peta Panas IP**
   - Kisi warna baris = mahasiswa aktif, kolom = semester, isi sel = IP
     (angka tertulis di dalam sel + legenda). Baris diurutkan berdasarkan
     **nama atau NIM, bukan IP**, supaya bukan peringkat. Sel kosong netral;
     layar sempit memakai gulir horizontal. Hanya anggota aktif di kelas
     dosen yang tampil; pembukaan peta dicatat di jejak akses (`Peta Panas IP`).

### Fitur dosen Tahap 3

1. **Jalur Lulus** (grup **PANTAU**) — perkiraan kelulusan tepat waktu dari
   kecepatan SKS per semester dan syarat lulus UMS yang tersimpan, memakai
   fungsi `calc.py` (`total_sks_lulus`, `cek_syarat_akademik`,
   `jumlah_semester_ditempuh`). Menampilkan estimasi semester lulus, SKS
   yang masih kurang, syarat yang belum terpenuhi, kategori **Di jalur /
   Perlu dipercepat / Berisiko / Belum ada data**, beserta alasan tertulis.
   Ada catatan bahwa ini **perkiraan, bukan keputusan**.
2. **Mata Kuliah Penghambat** (grup **PANTAU**) — agregat mata kuliah yang
   paling banyak bernilai D/E atau diulang di kelas. **Angka agregat tanpa
   nama mahasiswa.** Hanya tampil jika mahasiswa yang punya data nilai
   minimal **5** per kelas, dan satu mata kuliah hanya tampil jika diambil
   minimal **3** mahasiswa berbeda.
3. **Catatan dan Tindak Lanjut** (grup **BIMBING**) — catatan pertemuan per
   mahasiswa (tanggal, isi, jenis) yang hanya terlihat oleh dosen yang
   menulisnya; tindak lanjut berstatus **Belum / Proses / Selesai** dengan
   tenggat opsional. Ada bagian "Tindak lanjut yang belum selesai" di
   Beranda Dosen.
4. **Pengumuman** (grup **LAINNYA**) — pesan satu arah dari dosen ke seluruh
   anggota aktif kelas (judul, isi, tanggal berlaku). Muncul di Beranda
   mahasiswa sebagai kartu yang dapat ditutup; tidak ada balasan/obrolan.
5. **Jejak Akses** (grup **LAINNYA**) — tabel milik dosen tentang halaman
   data mahasiswa yang ia buka (waktu, mahasiswa, halaman) dengan filter
   tanggal. Memakai tabel `jejak_akses` yang sama dengan tampilan mahasiswa
   *"Siapa yang membuka datamu"*.
6. **Ekspor** (grup **LAINNYA**) — rekap kelas Excel (`.xlsx`) dengan sheet
   **Daftar** (nama, NIM, IPK, IP terakhir, SKS lulus, status lampu),
   **Per Semester** (IP tiap semester), dan **Tindak Lanjut**, serta rekap
   PDF satu dokumen. **Tanpa peringkat.** Ekspor mencatat jejak akses dan
   menampilkan peringatan: *"File ini berisi data pribadi mahasiswa, simpan
   dan bagikan dengan hati-hati."*

### Pemeriksaan akses & tampilan HP

- Semua pengambil data memeriksa keanggotaan **aktif** di kelas milik dosen
  di sisi server (`kelas.py`, `perwalian.py`, `tindak.py`), bukan sekadar
  menyembunyikan menu. Mahasiswa yang membuka URL halaman dosen
  dikembalikan ke Beranda mahasiswa. Pengguna tanpa login selalu diarahkan
  ke halaman masuk.
- Menu dosen memakai CSS responsif: di layar HP kartu, tombol, dan tabel
  dapat membungkus/digulir tanpa terpotong.

### Tabel database baru (terpisah dari tabel lama)

Seluruh tabel kelas berada di database utama (`mygpa.db`, atau path
`MYGPA_DB`): `kelas`, `keanggotaan`, `jejak_akses`, `ambang_peringatan`,
`kiriman_rencana` (Tahap 2), serta (Tahap 3) `catatan_bimbingan`,
`tindak_lanjut`, `pengumuman`, `pengumuman_tutup`. Tabel lama tidak diubah.

### Data demo PALSU (hanya untuk uji lokal)

`tools/seed_demo.py` mengisi 9 mahasiswa **palsu** ("Mahasiswa Contoh 1..9",
NIM palsu `T000000001..T000000009`) dengan nilai bervariasi supaya semua
status lampu terlihat (8 aktif + 1 permintaan menunggu), satu dosen palsu
(`dosen.demo` / `dosen12345`), dan satu kelas demo.

> **PERINGATAN:** skrip ini **tidak berjalan otomatis**, semua datanya
> PALSU, dan hanya untuk uji lokal. Jangan menjalankan di database produksi
> dan jangan memakai data mahasiswa asli.

```bash
python tools/seed_demo.py
# atau dengan database terpisah:
python tools/seed_demo.py --db /path/uji.db --dosen dosen.demo
```

## Waktu & sapaan (WIB)

- Seluruh tampilan waktu dan sapaan memakai **WIB (UTC+7)** melalui helper
  `sekarang_wib()` di `waktu.py` (`zoneinfo.ZoneInfo("Asia/Jakarta")` dengan
  cadangan `timezone(timedelta(hours=7))`). `tzdata` ada di `requirements.txt`
  agar berjalan di Windows maupun server.
- Sapaan: **pagi** 04.00–10.59, **siang** 11.00–14.59, **sore** 15.00–17.59,
  **malam** 18.00–03.59. Dipakai di halaman masuk/daftar, Beranda mahasiswa,
  dan Beranda dosen wali.
- Waktu disimpan dalam format **ISO dengan zona waktu eksplisit**. Data lama
  berupa teks waktu tanpa zona dianggap **UTC** saat dibaca dan tidak diubah.
  Tampilan waktu selalu menyertakan keterangan **WIB**.
- Logika penguncian login (5 kali salah, 5 menit) tetap memakai perbandingan
  waktu berzona sehingga tetap benar setelah perubahan ini.

## Toolbar Streamlit

`.streamlit/config.toml` bagian `[client]` memuat `toolbarMode = "minimal"`
untuk menyederhanakan toolbar aplikasi. Tombol **Fork** dan **GitHub** serta
lencana **"Hosted with Streamlit"** berasal dari **Streamlit Community
Cloud** dan tidak dapat disembunyikan dengan kode selama repositori publik.
Aplikasi sengaja tidak menambahkan CSS untuk menyembunyikan elemen milik
platform tersebut.

## Penyimpanan & batasan

- Akun, sesi, dan tabel lama berada di SQLite `mygpa.db` (atau path dari
  environment variable `MYGPA_DB`). Tabel akun (`akun`, `sesi`,
  `rahasia_auth`) terpisah dari tabel data nilai yang lama; tabel dan data
  lama tidak diubah atau dihapus.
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

Uji mencakup `tests/test_auth.py` (fungsi auth), `tests/test_auth_page.py`
(AppTest halaman masuk/daftar, login, kunci 5×, penghapusan mode tamu,
pemisahan peran),
`tests/test_dosen.py` (lampu, kode kelas, persetujuan, hak akses sisi server,
jejak akses, minimal 5 anggota), `tests/test_dosen_page.py` (AppTest
halaman dosen + menu mahasiswa Kelas Bimbingan), `tests/test_dosen_tahap2.py`
(Meja Perwalian, hak akses kiriman, simulasi tidak mengubah data, PDF lembar
bimbingan 1 halaman, peta panas urut nama/NIM, jejak akses), dan
`tests/test_dosen_tahap2_page.py` (AppTest halaman Tahap 2 + panel mahasiswa),
`tests/test_dosen_tahap3.py` (Jalur Lulus, ambang agregat 5 & 3, catatan
hanya dosen penulis, tindak lanjut, pengumuman hanya anggota aktif, jejak
akses filter tanggal, ekspor Excel/PDF valid tanpa peringkat), dan
`tests/test_dosen_tahap3_page.py` (AppTest Tahap 3 + kartu pengumuman
mahasiswa + gerbang URL).

## Menu di sidebar (setelah login)

| Menu | Isi |
| --- | --- |
| **Beranda** | Ringkasan IPK/IP terakhir, target, dan panduan |
| **Dashboard** | Ringkasan studi dan pengaturan tampilan |
| **Profil** | Menampilkan identitas tersimpan; tombol **Edit Profile** membuka formulir berisi data lama |
| **IP Semester** | Tambah/hapus semester, mata kuliah, dan nilai huruf |
| **IPK Kumulatif** | IPK keseluruhan dan rekap per semester |
| **Nilai Akhir** | Nilai akhir dari komponen berbobot |
| **Simulasi What-if** | Simulasi perubahan nilai |
| **Skenario Semester Depan** | Proyeksi IPK semester depan |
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

## Pembaruan 30 Desember 2026 (revisi menu)

- **README ini** kini mencakup menu baru mahasiswa: 🗓️ Rencana Studi,
  📜 KHS & Transkrip, 💰 Kesiapan Beasiswa,
  dan 🔐 Keamanan Akun.
- **Keamanan akun**: ganti password (verifikasi password lama + kode
  pemulihan baru), ganti nama tampilan, kelola sesi, hapus akun. Tersedia
  untuk mahasiswa maupun dosen wali.
- **Nilai Akhir** sekarang menyimpan banyak mata kuliah (`nilai_akhir_mk`),
  punya simulasi geser komponen, daftar tersimpan, dan tombol
  "📨 Kirim ke IP Semester".
- **IP Semester**: tombol ☀️ Tambah Semester Antara, peringatan beban SKS
  (batas 24/20 dapat diubah di Pengaturan), dan penanda semester antara.
- **Data**: bagian "Cadangkan & pulihkan" (file `.mygpa`) dan peringatan
  penyimpanan sementara Streamlit Cloud. `reset_semua` kini membersihkan
  seluruh tabel akademik.
- **Pengaturan**: bagian "Aturan akademik" (batas SKS, target SKS lulus,
  IPK min, batas SKS D, similarity, Cumlaude, skor bahasa, SKPI) dan
  pembulatan angka.
- **Dosen wali**: empty-state bermakna di semua halaman (5 bagian: apa ini,
  langkah, contoh, tombol aksi), kartu aktivitas terbaru di Beranda,
  ringkasan angka di Daftar Mahasiswa & Lampu, status baca pengumuman,
  unggah/unduh CSV daftar & jejak akses, salin kode & tautan undangan
  `?kelas=KODE`, ubah/arsip kelas, template pengumuman, dan tombol aksi
  cepat di Detail Mahasiswa.
- **Sinkronisasi target**: mengubah Target IPK di Target Saya/Profil
  langsung terbaca di Dashboard, IPK Kumulatif, dan lampu dosen.
- **Checklist Syarat Lulus**: nilai SKPI, skor bahasa, checkbox kegiatan/
  tanggungan kini dimuat ulang dari SQLite (`simpan_checklist_nilai`).
- **Uji baru**: `tests/test_revisi_2026.py` (akun, multi-MK, cadangan,
  aturan, target sync, kelas baru).
