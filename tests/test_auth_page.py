"""Uji AppTest alur masuk/daftar, sesi, mode tamu, dan halaman dosen."""

from __future__ import annotations

import os
import re
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import auth  # noqa: E402

APP_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app.py")


def _app(db_path):
    """Membuka aplikasi dengan database terisolasi."""
    from pathlib import Path
    os.environ["MYGPA_DB"] = str(db_path)
    if "db" in sys.modules:
        sys.modules["db"].DB_PATH = Path(db_path)
        sys.modules["db"].atur_db_aktif(None)
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(APP_PATH, default_timeout=30)
    return at


def _gabung_markdown(at) -> str:
    return "\n".join(str(m.value) for m in at.markdown)


def _kode_pemulihan_dari_layar(at) -> str:
    for m in at.markdown:
        cocok = re.search(r'auth-recovery-code">([^<]+)', str(m.value))
        if cocok:
            return cocok.group(1)
    return ""


def _daftar_mahasiswa_ui(at, nim="L300260046", nama="Budi",
                         sandi="rahasia123"):
    """Daftar mahasiswa lewat UI sampai layar kode pemulihan."""
    at.text_input(key="auth_daftar_Mahasiswa_nama").input(nama)
    at.text_input(key="auth_daftar_nim").input(nim)
    at.text_input(key="auth_daftar_Mahasiswa_sandi").input(sandi)
    at.text_input(key="auth_daftar_Mahasiswa_ulangi").input(sandi)
    at.button(key="auth_tombol_daftar").click().run()
    return _kode_pemulihan_dari_layar(at)


def _lanjut_setelah_kode(at):
    at.checkbox(key="auth_kode_pemulihan_layar_setuju").check().run()
    at.button(key="auth_kode_lanjut").click().run()
    return at


# ---------------------------------------------------------------------------
# HALAMAN MASUK / DAFTAR
# ---------------------------------------------------------------------------
def test_halaman_masuk_identitas_dan_ukuran(tmp_path):
    at = _app(tmp_path / "uji.db")
    at.run()
    assert not at.exception

    gabung = _gabung_markdown(at)
    assert "Akun My GPA terpisah dari UniID. Jangan pakai password UniID-mu." \
        in gabung
    assert "Sign in to your account" not in gabung
    assert "Selamat " in gabung
    # Latar memakai background_2.jpg sebagai data URI di CSS.
    assert "data:image/jpeg;base64," in gabung
    assert '.auth-bg {' in gabung

    # Kartu putih: maks 560 px, padding 40 px, sudut membulat 12-16 px.
    assert "max-width: 560px" in gabung
    assert "padding: 40px" in gabung
    assert "border-radius: 14px" in gabung
    assert "background: #ffffff" in gabung
    # Kolom isian & tombol setinggi ~46 px.
    assert "min-height: 46px" in gabung
    # Sidebar disembunyikan di halaman masuk/daftar.
    assert 'body:has(.st-key-auth_page) [data-testid="stSidebar"]' in gabung
    # Layar sempit (<768 px) menyembunyikan sisi kiri.
    assert "@media (max-width: 768px)" in gabung
    assert ".st-key-auth_left" in gabung

    # Pemilih peran + tab Masuk/Daftar.
    assert [t.label for t in at.tabs] == ["Masuk", "Daftar Akun"]
    assert at.segmented_control(key="auth_peran").value == "Mahasiswa"

    # Label NIM untuk mahasiswa, aksen biru + ikon topi toga.
    assert any(t.label == "NIM" for t in at.text_input)
    assert "🎓" in gabung and "#1e88e5" in gabung

    # Tombol masuk, lupa password, dan mode tamu.
    label_tombol = [b.label for b in at.button]
    assert "Masuk" in label_tombol
    assert "Lupa password?" in label_tombol
    assert "Coba tanpa akun" in label_tombol

    # Ganti peran ke Dosen: label Username, aksen hijau teal, ikon sendiri.
    at.segmented_control(key="auth_peran").set_value("Dosen").run()
    assert not at.exception
    gabung_dosen = _gabung_markdown(at)
    assert any(t.label == "Username" for t in at.text_input)
    assert "#0d9488" in gabung_dosen
    assert "🧑‍🏫" in gabung_dosen
    # Catatan privasi hanya di tab daftar mahasiswa.
    assert "Data nilai di akunmu adalah milikmu" in gabung
    assert "Data nilai di akunmu adalah milikmu" not in gabung_dosen


def test_sapaan_sesuai_waktu():
    import auth_page

    assert auth_page.sapaan_sesuai_waktu(7) == "Selamat pagi,"
    assert auth_page.sapaan_sesuai_waktu(12) == "Selamat siang,"
    assert auth_page.sapaan_sesuai_waktu(16) == "Selamat sore,"
    assert auth_page.sapaan_sesuai_waktu(20) == "Selamat malam,"
    assert auth_page.sapaan_sesuai_waktu(1) == "Selamat malam,"


# ---------------------------------------------------------------------------
# DAFTAR MAHASISWA: NIM BENAR / SALAH, NIM GANDA
# ---------------------------------------------------------------------------
def test_daftar_mahasiswa_nim_salah_dan_benar_di_ui(tmp_path):
    at = _app(tmp_path / "uji.db")
    at.run()

    # NIM salah -> pesan merah singkat.
    at.text_input(key="auth_daftar_Mahasiswa_nama").input("Budi")
    at.text_input(key="auth_daftar_nim").input("L30026004")
    at.text_input(key="auth_daftar_Mahasiswa_sandi").input("rahasia123")
    at.text_input(key="auth_daftar_Mahasiswa_ulangi").input("rahasia123")
    at.button(key="auth_tombol_daftar").click().run()
    assert not at.exception
    pesan = " ".join(e.value for e in at.error)
    assert "NIM" in pesan and "huruf" in pesan.lower()

    # NIM benar -> tampil tanda centang (✓), kode pemulihan sekali tampil.
    at.text_input(key="auth_daftar_nim").input("l300260046").run()
    gabung = _gabung_markdown(at)
    assert "✓ NIM valid" in gabung
    assert at.text_input(key="auth_daftar_nim").value == "L300260046"

    at.text_input(key="auth_daftar_Mahasiswa_sandi").input("rahasia123")
    at.text_input(key="auth_daftar_Mahasiswa_ulangi").input("rahasia123")
    at.button(key="auth_tombol_daftar").click().run()
    assert not at.exception
    kode = _kode_pemulihan_dari_layar(at)
    assert len(kode.split("-")) == 4
    gabung = _gabung_markdown(at)
    assert "Simpan kode ini. Hanya tampil sekali." in gabung
    assert "Saya sudah menyimpan kode ini" in " ".join(
        c.label for c in at.checkbox)

    # Tombol lanjut terkunci sampai centang disetujui.
    assert at.button(key="auth_kode_lanjut").disabled is True
    at.checkbox(key="auth_kode_pemulihan_layar_setuju").check().run()
    assert at.button(key="auth_kode_lanjut").disabled is False


def test_nim_ganda_ditolak_di_ui(tmp_path):
    db_path = tmp_path / "uji.db"
    auth.buat_akun("Mahasiswa", "L300260046", "Budi", "rahasia123",
                   store=auth.SQLiteAuthStore(db_path))
    at = _app(db_path)
    at.run()
    at.text_input(key="auth_daftar_Mahasiswa_nama").input("Budi Lain")
    at.text_input(key="auth_daftar_nim").input("L300260046")
    at.text_input(key="auth_daftar_Mahasiswa_sandi").input("rahasia123")
    at.text_input(key="auth_daftar_Mahasiswa_ulangi").input("rahasia123")
    at.button(key="auth_tombol_daftar").click().run()
    assert not at.exception
    pesan = " ".join(e.value for e in at.error)
    assert "NIM sudah terdaftar" in pesan


# ---------------------------------------------------------------------------
# LOGIN BERHASIL / GAGAL & PENGUNCIAN
# ---------------------------------------------------------------------------
def test_login_berhasil_dan_gagal_netral_di_ui(tmp_path):
    db_path = tmp_path / "uji.db"
    auth.buat_akun("Mahasiswa", "L300260046", "Budi", "rahasia123",
                   store=auth.SQLiteAuthStore(db_path))
    at = _app(db_path)
    at.run()

    # Password salah -> pesan netral tanpa menyebut mana yang salah.
    at.text_input(key="auth_masuk_nim").input("L300260046")
    at.text_input(key="auth_masuk_sandi").input("salah12345")
    at.button(key="auth_tombol_masuk").click().run()
    assert not at.exception
    pesan = [e.value for e in at.error]
    assert pesan == ["NIM atau password salah"]
    assert "password salah" in pesan[0].lower()
    assert "Username" not in pesan[0]

    # Password benar -> masuk ke Beranda dengan data milik akun (NIM).
    at.text_input(key="auth_masuk_sandi").input("rahasia123")
    at.button(key="auth_tombol_masuk").click().run()
    assert not at.exception
    assert at.session_state["auth_pengguna"] == {
        "id": "L300260046", "nama": "Budi", "peran": "Mahasiswa"}
    assert [t.value for t in at.title] == ["MyGPA"]
    # Sidebar menampilkan nama, peran, dan tombol Keluar.
    sidebar = "\n".join(str(m.value) for m in at.sidebar.markdown)
    assert "Budi" in sidebar and "Mahasiswa" in sidebar
    assert any(b.label == "🚪 Keluar" for b in at.sidebar.button)


def test_penguncian_setelah_5_kali_salah_tersimpan_di_db(tmp_path):
    db_path = tmp_path / "uji.db"
    auth.buat_akun("Mahasiswa", "L300260046", "Budi", "rahasia123",
                   store=auth.SQLiteAuthStore(db_path))
    at = _app(db_path)
    at.run()
    for i in range(5):
        at.text_input(key="auth_masuk_nim").input("L300260046")
        at.text_input(key="auth_masuk_sandi").input("salah12345")
        at.button(key="auth_tombol_masuk").click().run()
        assert not at.exception
    pesan = [e.value for e in at.error]
    assert "dikunci sementara" in pesan[0]
    assert "5 menit" in pesan[0]

    # Sesi baru (seperti refresh halaman) tetap terkunci karena di database.
    at2 = _app(db_path)
    at2.run()
    at2.text_input(key="auth_masuk_nim").input("L300260046")
    at2.text_input(key="auth_masuk_sandi").input("rahasia123")
    at2.button(key="auth_tombol_masuk").click().run()
    assert "dikunci sementara" in " ".join(e.value for e in at2.error)
    assert "auth_pengguna" not in at2.session_state


# ---------------------------------------------------------------------------
# DAFTAR DOSEN: KODE BENAR / SALAH / TANPA SECRET
# ---------------------------------------------------------------------------
def test_daftar_dosen_kode_benar_salah_dan_tanpa_secret(tmp_path, monkeypatch):
    db_path = tmp_path / "uji.db"

    # Tanpa secret -> pendaftaran dosen wali dinonaktifkan.
    monkeypatch.delenv("KODE_UNDANGAN_DOSEN", raising=False)
    at = _app(db_path)
    at.run()
    at.segmented_control(key="auth_peran").set_value("Dosen").run()
    info = " ".join(w.value for w in at.info)
    assert "Pendaftaran akun dosen wali belum diaktifkan oleh pengelola" \
        in info
    assert "Hubungi pengelola untuk mendapatkan kode undangan." in info
    assert "dosen belum dibuka" not in info.lower()
    assert not any(t.key == "auth_daftar_undangan" for t in at.text_input)
    tombol_daftar = [b for b in at.button if b.key == "auth_tombol_daftar"]
    assert tombol_daftar and tombol_daftar[0].disabled is True

    # Dengan secret -> kode salah ditolak, kode benar berhasil.
    monkeypatch.setenv("KODE_UNDANGAN_DOSEN", "kode-uji-2026")
    at2 = _app(db_path)
    at2.run()
    at2.segmented_control(key="auth_peran").set_value("Dosen").run()
    at2.text_input(key="auth_daftar_Dosen_nama").input("Dosen FKI")
    at2.text_input(key="auth_daftar_username").input("DOSEN.FKI").run()
    assert at2.text_input(key="auth_daftar_username").value == "dosen.fki"
    at2.text_input(key="auth_daftar_Dosen_sandi").input("dosen12345")
    at2.text_input(key="auth_daftar_Dosen_ulangi").input("dosen12345")
    at2.text_input(key="auth_daftar_undangan").input("kode-salah")
    at2.button(key="auth_tombol_daftar").click().run()
    assert "Kode undangan salah." in " ".join(
        e.value for e in at2.error)

    at2.text_input(key="auth_daftar_undangan").input("kode-uji-2026")
    at2.button(key="auth_tombol_daftar").click().run()
    assert not at2.exception
    assert _kode_pemulihan_dari_layar(at2)
    _lanjut_setelah_kode(at2)

    # Dosen masuk ke Beranda Dosen dengan navigasi sisi dosen.
    assert at2.session_state["auth_pengguna"]["peran"] == "Dosen"
    assert [t.value for t in at2.title] == ["🏠 Beranda Dosen Wali"]
    gabung = _gabung_markdown(at2)
    assert "Dosen FKI" in gabung
    assert any(b.label == "🚪 Keluar" for b in at2.sidebar.button)
    assert any(b.key == "nav_dosen_daftar_mahasiswa"
               for b in at2.sidebar.button)


# ---------------------------------------------------------------------------
# PEMULIHAN PASSWORD LEWAT UI
# ---------------------------------------------------------------------------
def test_lupa_password_dengan_kode_pemulihan_di_ui(tmp_path):
    db_path = tmp_path / "uji.db"
    kode_lama = auth.buat_akun(
        "Mahasiswa", "L300260046", "Budi", "rahasia123",
        store=auth.SQLiteAuthStore(db_path))["kode_pemulihan"]
    at = _app(db_path)
    at.run()

    at.button(key="auth_buka_lupa").click().run()
    assert not at.exception
    at.text_input(key="auth_lupa_id").input("L300260046")
    at.text_input(key="auth_lupa_kode").input("AAAA-BBBB-CCCC-DDDD")
    at.text_input(key="auth_lupa_sandi").input("baru12345")
    at.text_input(key="auth_lupa_ulangi").input("baru12345")
    at.button(key="auth_lupa_kirim").click().run()
    assert "salah" in " ".join(e.value for e in at.error).lower()

    at.text_input(key="auth_lupa_kode").input(kode_lama)
    at.button(key="auth_lupa_kirim").click().run()
    assert not at.exception
    kode_baru = _kode_pemulihan_dari_layar(at)
    assert kode_baru and kode_baru != kode_lama
    assert "Simpan kode ini. Hanya tampil sekali." in _gabung_markdown(at)
    _lanjut_setelah_kode(at)
    assert "Password berhasil diganti" in " ".join(s.value for s in at.success)

    # Login dengan password baru berhasil, password lama gagal.
    at.text_input(key="auth_masuk_nim").input("L300260046")
    at.text_input(key="auth_masuk_sandi").input("rahasia123")
    at.button(key="auth_tombol_masuk").click().run()
    assert [e.value for e in at.error] == ["NIM atau password salah"]
    at.text_input(key="auth_masuk_sandi").input("baru12345")
    at.button(key="auth_tombol_masuk").click().run()
    assert at.session_state["auth_pengguna"]["id"] == "L300260046"


# ---------------------------------------------------------------------------
# MODE TAMU MASIH BERJALAN & TOMBOL KELUAR
# ---------------------------------------------------------------------------
def test_mode_tamu_masih_berjalan(tmp_path):
    at = _app(tmp_path / "uji.db")
    at.run()
    at.button(key="auth_tamu").click().run()
    assert not at.exception
    assert at.session_state["auth_pengguna"] == {
        "id": "tamu", "nama": "Tamu", "peran": "Tamu"}
    # Kode tamu ada di URL (?tamu=...) dan sidebar menampilkan menu.
    assert auth.kode_tamu_valid(at.query_params.get("tamu"))
    assert [t.value for t in at.title] == ["MyGPA"]
    sidebar = "\n".join(str(m.value) for m in at.sidebar.markdown)
    assert "Tamu" in sidebar
    assert any(b.key == "nav_ip-semester" for b in at.sidebar.button)
    # Halaman menunya tetap jalan.
    at.sidebar.button(key="nav_ip-semester").click().run()
    assert not at.exception

    # Kode tamu di URL dipertahankan saat membuka ulang aplikasi.
    kode = at.query_params.get("tamu")
    at2 = _app(tmp_path / "uji.db")
    at2.query_params["tamu"] = kode
    at2.session_state["auth_pengguna"] = {
        "id": "tamu", "nama": "Tamu", "peran": "Tamu"}
    at2.run()
    assert not at2.exception
    assert at2.query_params.get("tamu") == kode

    # Keluar dari mode tamu kembali ke halaman masuk.
    at.sidebar.button(key="tombol_keluar").click().run()
    assert "auth_pengguna" not in at.session_state
    assert "auth_tombol_masuk" in [b.key for b in at.button]


# ---------------------------------------------------------------------------
# PEMISAHAN PERAN: MAHASISWA TIDAK BISA MEMBUKA HALAMAN DOSEN
# ---------------------------------------------------------------------------
def test_mahasiswa_tidak_bisa_membuka_halaman_dosen(tmp_path):
    at = _app(tmp_path / "uji.db")
    at.run()
    _daftar_mahasiswa_ui(at)
    _lanjut_setelah_kode(at)
    assert at.session_state["auth_pengguna"]["peran"] == "Mahasiswa"

    # Daftar menu mahasiswa tidak memuat menu/halaman dosen.
    halaman = [t.key for t in at.sidebar.button]
    assert not any("nav_dosen" in str(k).lower() for k in halaman)
    assert all("dosen" not in str(k).lower() for k in halaman)
    judul = [t.value for t in at.title]
    assert "🏠 Beranda Dosen Wali" not in judul
    assert "👥 Daftar Mahasiswa" not in judul

    # Menu mahasiswa terdaftar di GRUP_MENU tidak memuat halaman dosen;
    # halaman dosen hanya bisa dibuka dengan peran Dosen.
    with open(APP_PATH, encoding="utf-8") as f:
        isi_app = f.read()
    bagian_halaman = isi_app[isi_app.index("GRUP_MENU = {"):
                              isi_app.index("# Buat objek st.Page")]
    assert "dosen" not in bagian_halaman.lower()
    assert "GRUP_MENU_DOSEN" in isi_app

    # Upaya membuka halaman dosen lewat URL langsung oleh mahasiswa hanya
    # menampilkan halaman mahasiswa (gerbang peran di app.py).
    assert "Beranda Dosen Wali" not in _gabung_markdown(at)


def test_mahasiswa_punya_data_terpisah_dari_tamu(tmp_path):
    from pathlib import Path

    import db as db_mod

    db_path = tmp_path / "uji.db"
    at = _app(db_path)
    at.run()
    _daftar_mahasiswa_ui(at)
    _lanjut_setelah_kode(at)

    # Simpan profil di akun mahasiswa -> tersimpan di database milik NIM.
    db_mod.atur_db_aktif(db_mod.path_data_akun("Mahasiswa", "L300260046"))
    db_mod.siapkan_database()
    db_mod.simpan_profil("Budi Akun", "S1 - Teknik Informatika", 3.5)
    db_mod.atur_db_aktif(None)

    akun_db = db_mod.path_data_akun("Mahasiswa", "L300260046")
    assert Path(akun_db).exists()
    assert db_mod.ambil_profil(akun_db)["nama"] == "Budi Akun"
    # Database tamu/utama tetap kosong namanya.
    assert db_mod.ambil_profil(db_path)["nama"] == ""


def test_tawaran_pindah_data_tamu_ke_akun(tmp_path):
    import db as db_mod

    db_path = tmp_path / "uji.db"
    auth.buat_akun("Mahasiswa", "L300260046", "Budi", "rahasia123",
                   store=auth.SQLiteAuthStore(db_path))

    # Isi data di database tamu (database utama).
    os.environ["MYGPA_DB"] = str(db_path)
    if "db" in sys.modules:
        sys.modules["db"].DB_PATH = db_path
        sys.modules["db"].atur_db_aktif(None)
    db_mod.siapkan_database(db_path)
    db_mod.siapkan_tabel_studi(db_path)
    db_mod.siapkan_tabel_rencana(db_path)
    db_mod.siapkan_tabel_batas_sks(db_path)
    db_mod.siapkan_kolom_target(db_path)
    db_mod.siapkan_kolom_syarat_lulus(db_path)
    db_mod.siapkan_tabel_checklist(db_path)
    db_mod.siapkan_tabel_tugas_akhir(db_path)
    db_mod.simpan_profil("Tamu Data", "S1 - Teknik Informatika", 3.5,
                         db_path=db_path)
    sid = db_mod.ambil_semester(db_path)[0]["id"]
    db_mod.tambah_mata_kuliah(sid, "Algoritma", 3, "A", db_path=db_path)

    at = _app(db_path)
    at.query_params["tamu"] = "abcdef1234567890"
    at.run()
    at.text_input(key="auth_masuk_nim").input("L300260046")
    at.text_input(key="auth_masuk_sandi").input("rahasia123")
    at.button(key="auth_tombol_masuk").click().run()
    assert not at.exception
    assert "Pindahkan data tamu ke akunku?" in _gabung_markdown(at)
    assert any(b.key == "tawaran_pindah_ya" for b in at.button)

    at.button(key="tawaran_pindah_ya").click().run()
    assert not at.exception
    akun_db = db_mod.path_data_akun("Mahasiswa", "L300260046")
    assert db_mod.ambil_profil(akun_db)["nama"] == "Tamu Data"
    assert db_mod.ambil_semua_data(akun_db)[0]["mk"][0]["nama"] == "Algoritma"
    # Tawaran hanya sekali: tidak muncul lagi setelah dipindahkan.
    assert not any(b.key == "tawaran_pindah_ya" for b in at.button)

    # Data tamu tetap utuh.
    assert db_mod.ambil_profil(db_path)["nama"] == "Tamu Data"


# ---------------------------------------------------------------------------
# SESI BERTANDA TANGAN DI COOKIE
# ---------------------------------------------------------------------------
def test_token_sesi_disimpan_saat_login_dan_dihapus_saat_keluar(tmp_path):
    db_path = tmp_path / "uji.db"
    auth.buat_akun("Mahasiswa", "L300260046", "Budi", "rahasia123",
                   store=auth.SQLiteAuthStore(db_path))
    at = _app(db_path)
    at.query_params["tamu"] = "abcdef1234567890"
    at.run()
    at.text_input(key="auth_masuk_nim").input("L300260046")
    at.text_input(key="auth_masuk_sandi").input("rahasia123")
    at.button(key="auth_tombol_masuk").click().run()
    assert not at.exception
    token = at.session_state.get("_auth_token")
    assert token and "." in token
    # Token bisa diverifikasi ulang (untuk refresh halaman).
    assert auth.verifikasi_token_sesi(
        token, store=auth.SQLiteAuthStore(db_path))["id"] == "L300260046"

    # Script cookie ditulis lewat st.html (berisi nama cookie sesi).
    semua_html = "\n".join(str(h.proto.body) for h in at.get("html"))
    assert auth.NAMA_COOKIE_SESI in semua_html

    # Keluar menghapus token dari database dan cookie.
    at.sidebar.button(key="tombol_keluar").click().run()
    assert auth.verifikasi_token_sesi(
        token, store=auth.SQLiteAuthStore(db_path)) is None
    semua_html = "\n".join(str(h.proto.body) for h in at.get("html"))
    assert "max-age=0" in semua_html
