"""
pdf_export.py — Pembuat laporan PDF MyGPA (memakai reportlab).

Fungsi utama:
    build_laporan_pdf(profil, pengaturan, semester, nilai_akhir) -> bytes

Fungsi ini murni: TIDAK memanggil Streamlit maupun SQLite. Semua data
dikirim pemanggil (lewat db.py di app.py), dan semua hitungan IP/IPK/SKS
lulus memakai fungsi di calc.py.

Logo MyGPA: assets/logo_mygpa.png (path dihitung relatif terhadap file ini).
Jika file logo tidak ada, PDF tetap dibuat tanpa logo dan tidak error.
"""

from __future__ import annotations

import io
import os
from datetime import datetime
from xml.sax.saxutils import escape as _esc

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    Image as RLImage,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

import calc

# ---------------------------------------------------------------------------
# KONSTANTA
# ---------------------------------------------------------------------------
# Path logo dihitung relatif terhadap lokasi file pdf_export.py ini
# (bukan path kerja saat ini), supaya berjalan dari folder mana pun.
LOGO_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                         "assets", "logo_mygpa.png")

LOGO_LEBAR_CM = 2.5          # lebar logo di halaman pertama
TEKS_FOOTER = "Dibuat oleh MyGPA, bukan dokumen resmi UMS"
JUDUL_LAPORAN = "Rekap Akademik My GPA"
MARGIN_CM = 2                # margin A4 2 cm

# Warna aksen tabel (biru cerah)
_WARNA_HEADER = colors.HexColor("#e3f2fd")
_WARNA_GARIS = colors.HexColor("#bfe0ff")
_WARNA_TEKS_ABU = colors.HexColor("#486581")


# ---------------------------------------------------------------------------
# LOGO & FOOTER
# ---------------------------------------------------------------------------
def _file_logo_ada() -> bool:
    """True bila file logo ada dan bisa dibaca."""
    try:
        return bool(LOGO_PATH) and os.path.isfile(LOGO_PATH)
    except (OSError, TypeError):
        return False


def _logo_obj(lebar_cm: float = LOGO_LEBAR_CM):
    """Objek gambar reportlab dengan lebar tertentu, rasio asli dipertahankan.

    Mengembalikan None bila file logo tidak ada / gagal dibaca (PDF tetap
    dibuat tanpa logo).
    """
    if not _file_logo_ada():
        return None
    try:
        from PIL import Image as PILImage
        with PILImage.open(LOGO_PATH) as im:
            lebar_px, tinggi_px = im.size
        if lebar_px <= 0 or tinggi_px <= 0:
            return None
        lebar = lebar_cm * cm
        tinggi = lebar * (tinggi_px / lebar_px)
        return RLImage(LOGO_PATH, width=lebar, height=tinggi,
                       mask="auto")
    except Exception:
        return None


def _footer_halaman(canvas, doc) -> None:
    """Footer tiap halaman: teks + nomor halaman."""
    canvas.saveState()
    lebar_hal, _ = A4
    margin = MARGIN_CM * cm
    y_footer = 1.0 * cm
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(_WARNA_TEKS_ABU)
    canvas.drawString(margin, y_footer, TEKS_FOOTER)
    nomor = f"Halaman {doc.page}"
    lebar_nomor = canvas.stringWidth(nomor, "Helvetica", 7.5)
    canvas.drawString(lebar_hal - margin - lebar_nomor, y_footer, nomor)
    canvas.restoreState()


# ---------------------------------------------------------------------------
# HELPER TABEL & TEKS
# ---------------------------------------------------------------------------
def _tabel(baris: list[list], lebar_kolom: list[float],
           styles) -> Table:
    """Membuat tabel rapi dengan header biru cerah (tanpa simbol khusus)."""
    tabel = Table(baris, colWidths=lebar_kolom, repeatRows=1)
    tabel.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), _WARNA_HEADER),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.4, _WARNA_GARIS),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1),
         [colors.white, colors.HexColor("#f7fbff")]),
    ]))
    return tabel


def _judul_bagian(teks: str, styles) -> Paragraph:
    """Judul bagian dengan escape karakter agar aman untuk Paragraph."""
    return Paragraph(_esc(teks), styles["Heading2"])


def _angka(nilai, desimal: int = 2) -> str:
    """Format angka untuk laporan; None menjadi '-'."""
    if nilai is None:
        return "-"
    try:
        return f"{float(nilai):.{desimal}f}"
    except (TypeError, ValueError):
        return "-"


def _sks(nilai) -> str:
    """Format SKS tanpa desimal berlebih (mis. 3 atau 2.5)."""
    try:
        return f"{float(nilai):g}"
    except (TypeError, ValueError):
        return "-"


def _ada_data_nilai(semester: list[dict]) -> bool:
    """True bila minimal satu semester punya mata kuliah."""
    for sem in semester or []:
        if sem.get("mk"):
            return True
    return False


def _teks_kosong(styles) -> Paragraph:
    return Paragraph("Belum ada data", styles["Normal"])


# ---------------------------------------------------------------------------
# BAGIAN-BAGIAN LAPORAN
# ---------------------------------------------------------------------------
def _kop(profil: dict, styles) -> list:
    """Halaman pertama: logo (bila ada), judul, dan tanggal cetak."""
    flow = []
    logo = _logo_obj(LOGO_LEBAR_CM)
    judul = Paragraph(f"<b>{JUDUL_LAPORAN}</b>", styles["Title"])
    tanggal = Paragraph(
        f"Tanggal cetak: {datetime.now().strftime('%d-%m-%Y %H:%M')}",
        styles["Normal"])
    teks = [judul, Spacer(1, 2), tanggal]

    if logo is not None:
        tersedia = A4[0] - 2 * MARGIN_CM * cm
        kiri = LOGO_LEBAR_CM * cm + 0.4 * cm
        tabel = Table([[logo, teks]], colWidths=[kiri, tersedia - kiri])
        tabel.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ]))
        flow.append(tabel)
    else:
        # Logo tidak ada → judul tetap tampil tanpa error
        flow.extend(teks)
    flow.append(Spacer(1, 0.45 * cm))
    return flow


def _bagian_profil(profil: dict, styles) -> list:
    """Bagian Profil: nama, prodi, target IPK."""
    profil = profil or {}
    flow = [_judul_bagian("Profil", styles)]
    baris = [
        ["Nama", str(profil.get("nama", "") or "-")],
        ["Program studi", str(profil.get("prodi", "") or "-")],
        ["Target IPK", _angka(profil.get("target_ipk"), 2)],
    ]
    flow.append(_tabel([["Komponen", "Keterangan"]] + baris,
                       [5 * cm, 12 * cm], styles))
    flow.append(Spacer(1, 0.35 * cm))
    return flow


def _bagian_ringkasan(semester: list[dict], pengaturan: dict,
                      styles) -> list:
    """Bagian Ringkasan: IPK, total SKS dinilai, SKS lulus, IP semester aktif."""
    skala = (pengaturan or {}).get("skala") or calc.SKALA_DEFAULT
    flow = [_judul_bagian("Ringkasan", styles)]

    if not _ada_data_nilai(semester):
        flow.append(_teks_kosong(styles))
        flow.append(Spacer(1, 0.35 * cm))
        return flow

    cum = calc.ipk_kumulatif(semester, skala)
    sks_lulus = calc.total_sks_lulus(semester, skala)
    aktif = calc.semester_aktif_dari(semester)
    ip_aktif = calc.ip_semester(aktif.get("mk", []), skala)["ip"]

    baris = [
        ["IPK akhir", _angka(cum["ipk"], 2)],
        ["Total SKS yang sudah dinilai", _sks(cum["total_sks"])],
        ["SKS lulus", _sks(sks_lulus)],
        ["IP semester aktif", _angka(ip_aktif, 2)],
    ]
    flow.append(_tabel([["Komponen", "Nilai"]] + baris,
                       [9 * cm, 8 * cm], styles))
    flow.append(Spacer(1, 0.35 * cm))
    return flow


def _bagian_rekap(semester: list[dict], pengaturan: dict, styles) -> list:
    """Bagian Rekap per semester: Semester, SKS, IP Semester, IPK Kumulatif."""
    skala = (pengaturan or {}).get("skala") or calc.SKALA_DEFAULT
    flow = [_judul_bagian("Rekap per semester", styles)]

    if not _ada_data_nilai(semester):
        flow.append(_teks_kosong(styles))
        flow.append(Spacer(1, 0.35 * cm))
        return flow

    rekap = calc.rekap_semester(semester, skala)
    baris = [["Semester", "SKS", "IP Semester", "IPK Kumulatif"]]
    for r in rekap:
        baris.append([
            str(r.get("nama", "-")),
            _sks(r.get("sks")),
            _angka(r.get("ip"), 2),
            _angka(r.get("ipk"), 2),
        ])
    flow.append(_tabel(baris, [7 * cm, 2 * cm, 4 * cm, 4 * cm], styles))
    flow.append(Spacer(1, 0.35 * cm))
    return flow


def _bagian_rincian(semester: list[dict], styles) -> list:
    """Bagian Rincian nilai per semester: Kode, Mata kuliah, SKS, Nilai."""
    flow = [_judul_bagian("Rincian nilai", styles)]

    if not _ada_data_nilai(semester):
        flow.append(_teks_kosong(styles))
        flow.append(Spacer(1, 0.35 * cm))
        return flow

    for i_sem, sem in enumerate(semester or [], start=1):
        nama_sem = str(sem.get("nama", f"Semester {i_sem}") or f"Semester {i_sem}")
        flow.append(Paragraph(f"<b>{_esc(nama_sem)}</b>", styles["Heading3"]))
        mk_list = sem.get("mk", []) or []
        if not mk_list:
            flow.append(Paragraph("Belum ada mata kuliah.", styles["Normal"]))
            continue
        baris = [["Kode", "Mata kuliah", "SKS", "Nilai"]]
        for i_mk, mk in enumerate(mk_list, start=1):
            kode = mk.get("kode", mk.get("id", ""))
            if kode is None or str(kode).strip() == "":
                kode = str(i_mk)
            nilai = str(mk.get("nilai", "-") or "-").strip().upper()
            # Nilai "-" tetap ditampilkan tetapi tidak ikut dihitung di calc.
            baris.append([
                str(kode),
                str(mk.get("nama", "") or "-"),
                _sks(mk.get("sks")),
                nilai if nilai else "-",
            ])
        flow.append(_tabel(baris, [2.5 * cm, 9.5 * cm, 2 * cm, 3 * cm], styles))
        flow.append(Spacer(1, 0.25 * cm))
    flow.append(Spacer(1, 0.15 * cm))
    return flow


def _bagian_nilai_akhir(nilai_akhir: dict | None, pengaturan: dict,
                        styles) -> list:
    """Bagian Nilai akhir mata kuliah (jika ada data di tabel nilai_akhir)."""
    flow = [_judul_bagian("Nilai akhir mata kuliah", styles)]
    nilai_akhir = nilai_akhir or {}
    ambang = (pengaturan or {}).get("ambang") or calc.AMBANG_DEFAULT
    komponen = nilai_akhir.get("komponen") or []
    nama_mk = str(nilai_akhir.get("nama_mk", "") or "").strip()
    ada_data = bool(nama_mk) or any(
        k.get("nilai") not in (None, "") for k in komponen)

    if not ada_data:
        flow.append(Paragraph("Belum ada data", styles["Normal"]))
        flow.append(Spacer(1, 0.35 * cm))
        return flow

    hasil = calc.hitung_nilai_akhir(komponen)
    nilai_akhir_angka = hasil["nilai_akhir"]
    indeks = calc.konversi_huruf(nilai_akhir_angka, ambang) \
        if hasil["bobot_ada"] > 0 or nilai_akhir_angka > 0 else "-"
    baris = [
        ["Mata kuliah", "Nilai akhir", "Indeks huruf"],
        [nama_mk or "(tanpa nama)",
         _angka(nilai_akhir_angka, 2),
         str(indeks)],
    ]
    flow.append(_tabel(baris, [8.5 * cm, 4.5 * cm, 4 * cm], styles))
    flow.append(Spacer(1, 0.35 * cm))
    return flow


def _bagian_dasar(pengaturan: dict, styles) -> list:
    """Bagian Dasar perhitungan: skala bobot dan ambang nilai huruf."""
    pengaturan = pengaturan or {}
    skala = pengaturan.get("skala") or calc.SKALA_DEFAULT
    ambang = pengaturan.get("ambang") or calc.AMBANG_DEFAULT
    flow = [_judul_bagian("Dasar perhitungan", styles)]

    urut = calc.huruf_terurut(skala)[::-1]  # A, AB, B, ..., E
    baris_skala = [["Huruf", "Skala bobot"]]
    for h in urut:
        baris_skala.append([str(h), _angka(skala[h], 1)])
    flow.append(Paragraph("Skala bobot nilai", styles["Heading3"]))
    flow.append(_tabel(baris_skala, [4 * cm, 4 * cm], styles))
    flow.append(Spacer(1, 0.25 * cm))

    urut_a = calc.huruf_terurut(ambang)[::-1]
    baris_ambang = [["Huruf", "Ambang nilai minimal"]]
    for h in urut_a:
        baris_ambang.append([str(h), _sks(ambang[h])])
    flow.append(Paragraph("Ambang nilai huruf", styles["Heading3"]))
    flow.append(_tabel(baris_ambang, [4 * cm, 5 * cm], styles))
    flow.append(Spacer(1, 0.25 * cm))
    flow.append(Paragraph(
        "IP semester = jumlah(SKS x bobot) / jumlah SKS. "
        "IPK kumulatif = jumlah(SKS x bobot) seluruh semester / total SKS; "
        "mata kuliah dengan nama sama dihitung sekali memakai percobaan "
        "terakhir. Nilai '-' tidak dihitung.", styles["Normal"]))
    return flow


# ---------------------------------------------------------------------------
# FUNGSI UTAMA
# ---------------------------------------------------------------------------
def build_laporan_pdf(profil: dict | None, pengaturan: dict | None,
                      semester: list[dict] | None,
                      nilai_akhir: dict | None) -> bytes:
    """Membuat laporan PDF MyGPA dan mengembalikan isinya sebagai bytes.

    Parameter:
        profil      : dict {"nama", "prodi", "target_ipk"}
        pengaturan  : dict {"skala": {...}, "ambang": {...}}
        semester    : list dict {"nama", "mk": [{"nama","sks","nilai",...}]}
        nilai_akhir : dict {"nama_mk", "sks", "komponen": [...]}

    Fungsi ini murni: tidak menyentuh Streamlit, SQLite, maupun disk (PDF
    dibuat di memori lewat BytesIO).
    """
    profil = profil or {}
    pengaturan = pengaturan or {}
    semester = list(semester or [])
    nilai_akhir = nilai_akhir or {}

    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="JudulKecil", parent=styles["Normal"],
                              fontSize=9, textColor=_WARNA_TEKS_ABU))

    buffer = io.BytesIO()
    dokumen = SimpleDocTemplate(
        buffer, pagesize=A4,
        leftMargin=MARGIN_CM * cm, rightMargin=MARGIN_CM * cm,
        topMargin=MARGIN_CM * cm, bottomMargin=2.2 * cm,
        title=JUDUL_LAPORAN, author="MyGPA",
    )

    isi = []
    isi.extend(_kop(profil, styles))
    isi.extend(_bagian_profil(profil, styles))
    isi.extend(_bagian_ringkasan(semester, pengaturan, styles))
    isi.extend(_bagian_rekap(semester, pengaturan, styles))
    isi.extend(_bagian_rincian(semester, styles))
    isi.extend(_bagian_nilai_akhir(nilai_akhir, pengaturan, styles))
    isi.extend(_bagian_dasar(pengaturan, styles))

    dokumen.build(isi, onFirstPage=_footer_halaman,
                  onLaterPages=_footer_halaman)
    return buffer.getvalue()


# Alias lama agar pemanggil sebelumnya tetap jalan.
def buat_pdf(data: dict | None = None) -> bytes:
    """Alias kompatibilitas: data = {"profil","pengaturan","semester","nilai_akhir"}."""
    data = data or {}
    return build_laporan_pdf(
        data.get("profil"), data.get("pengaturan"),
        data.get("semester"), data.get("nilai_akhir"))


# ---------------------------------------------------------------------------
# LEMBAR BIMBINGAN (satu halaman A4 untuk pertemuan dosen wali)
# ---------------------------------------------------------------------------
JUDUL_LEMBAR = "Lembar Bimbingan Dosen Wali"
CATATAN_LEMBAR = ("Data diisi sendiri oleh mahasiswa, bukan data resmi BAAK. "
                  "Jangan dijadikan dasar keputusan resmi.")


def _baris_tabel(baris: list) -> Table:
    """Tabel sederhana tanpa header (label: nilai) untuk lembar bimbingan."""
    tabel = Table(baris, colWidths=[4.8 * cm, 12.2 * cm])
    tabel.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (0, -1), "Helvetica"),
        ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("GRID", (0, 0), (-1, -1), 0.35, _WARNA_GARIS),
        ("BACKGROUND", (0, 0), (0, -1), _WARNA_HEADER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 1.8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.8),
    ]))
    return tabel


def _grafik_ip_sederhana(tren: list[dict]):
    """Grafik batang IP sederhana (reportlab graphics) untuk lembar bimbingan.

    Batang vertikal dengan tinggi proporsional IP (skala 0-4). Angka IP
    ditulis di atas batang dan nama semester di bawahnya.
    Mengembalikan Drawing, atau None bila tidak ada titik IP.
    """
    titik = [(str(t.get("semester") or f"S{i}"), t.get("ip"))
             for i, t in enumerate(tren or [], start=1)
             if t.get("ip") is not None]
    if not titik:
        return None
    from reportlab.graphics.shapes import Drawing, Rect, String

    lebar_total = 17.0 * cm
    tinggi_grafik = 2.5 * cm
    ruang_bawah = 0.5 * cm
    ruang_atas = 0.45 * cm
    tinggi_area = tinggi_grafik - ruang_bawah - ruang_atas
    jumlah = len(titik)
    lebar_slot = lebar_total / max(1, jumlah)
    lebar_batang = min(lebar_slot * 0.55, 1.5 * cm)

    gambar = Drawing(lebar_total, tinggi_grafik)
    # Garis dasar (0) dan garis atas (4.0)
    gambar.add(Rect(0, ruang_bawah, lebar_total, tinggi_area,
                    fillColor=colors.HexColor("#f4f9ff"),
                    strokeColor=_WARNA_GARIS, strokeWidth=0.4))
    for i, (nama_sem, ip) in enumerate(titik):
        try:
            nilai = max(0.0, min(4.0, float(ip)))
        except (TypeError, ValueError):
            nilai = 0.0
        tinggi = max(0.12 * cm, tinggi_area * nilai / 4.0)
        x = i * lebar_slot + (lebar_slot - lebar_batang) / 2
        gambar.add(Rect(
            x, ruang_bawah, lebar_batang, tinggi,
            fillColor=colors.HexColor("#0d9488"),
            strokeColor=colors.HexColor("#115e59"), strokeWidth=0.3))
        gambar.add(String(
            x + lebar_batang / 2, ruang_bawah + tinggi + 0.08 * cm,
            calc.format_angka(ip, 2), fontName="Helvetica-Bold",
            fontSize=8, textAnchor="middle",
            fillColor=colors.HexColor("#115e59")))
        label = nama_sem
        if len(label) > 18:
            label = label[:17] + "\u2026"
        gambar.add(String(
            i * lebar_slot + lebar_slot / 2, 0.15 * cm, label,
            fontName="Helvetica", fontSize=7,
            textAnchor="middle", fillColor=_WARNA_TEKS_ABU))
    return gambar


def styles_lembar():
    """Styles ringkas untuk lembar bimbingan."""
    styles = getSampleStyleSheet()
    if "Batang" not in styles:
        styles.add(ParagraphStyle(
            name="Batang", parent=styles["Normal"], fontSize=8,
            textColor=colors.HexColor("#0d9488"), alignment=1))
    styles.add(ParagraphStyle(
        name="KecilLembar", parent=styles["Normal"], fontSize=7.5,
        textColor=_WARNA_TEKS_ABU))
    styles.add(ParagraphStyle(
        name="CatatanLembar", parent=styles["Normal"], fontSize=8,
        textColor=colors.HexColor("#6b4500"),
        backColor=colors.HexColor("#fff8e6"), borderPadding=4))
    return styles


def build_lembar_bimbingan_pdf(
        profil: dict | None,
        mahasiswa: dict | None,
        pengaturan: dict | None,
        semester: list[dict] | None,
        status_lampu: dict | None,
        target_ipk: float | None,
        syarat_belum: list[str] | None,
        nama_dosen: str = "",
        catatan_pertemuan: str = "") -> bytes:
    """Membuat Lembar Bimbingan A4 satu halaman (PDF bytes, reportlab).

    Teks Indonesia memakai font standar Helvetica (latin-1, tanpa karakter
    di luar itu). Kolom catatan pertemuan dibiarkan kosong (garis-garis).
    """
    styles = styles_lembar()
    profil = profil or {}
    mahasiswa = mahasiswa or {}
    pengaturan = pengaturan or {}
    semester = list(semester or [])
    status_lampu = status_lampu or {}
    syarat_belum = list(syarat_belum or [])
    skala = pengaturan.get("skala") or calc.SKALA_DEFAULT

    from reportlab.lib.pagesizes import A4 as _A4
    from reportlab.platypus import SimpleDocTemplate as _SDT

    buffer = io.BytesIO()
    dokumen = _SDT(
        buffer, pagesize=_A4,
        leftMargin=1.6 * cm, rightMargin=1.6 * cm,
        topMargin=1.4 * cm, bottomMargin=1.6 * cm,
        title=JUDUL_LEMBAR, author="MyGPA",
    )

    def _footer(canvas, doc):
        canvas.saveState()
        lebar_hal, _ = _A4
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(_WARNA_TEKS_ABU)
        canvas.drawString(1.6 * cm, 0.9 * cm, TEKS_FOOTER)
        nomor = f"Halaman 1"
        canvas.drawRightString(lebar_hal - 1.6 * cm, 0.9 * cm, nomor)
        canvas.restoreState()

    isi = []
    # Kop
    logo = _logo_obj(1.6)
    kiri = [Paragraph(f"<b>{JUDUL_LEMBAR}</b>", styles["Title"]),
            Paragraph(f"Tanggal cetak: "
                      f"{datetime.now().strftime('%d-%m-%Y %H:%M')}",
                      styles["Normal"])]
    if logo is not None:
        tabel_kop = Table([[logo, kiri]], colWidths=[2.2 * cm, 14.8 * cm])
        tabel_kop.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ]))
        isi.append(tabel_kop)
    else:
        isi.extend(kiri)
    isi.append(Spacer(1, 0.16 * cm))
    isi.append(Paragraph(CATATAN_LEMBAR, styles["CatatanLembar"]))
    isi.append(Spacer(1, 0.16 * cm))

    # Profil singkat
    isi.append(_judul_bagian("Profil Mahasiswa", styles))
    isi.append(_baris_tabel([
        ["Nama", str(mahasiswa.get("nama")
                     or profil.get("nama") or "-")],
        ["NIM", str(mahasiswa.get("nim") or "-")],
        ["Program studi", str(profil.get("prodi") or "-")],
        ["Fakultas", str(profil.get("fakultas") or "-")],
        ["Kelas bimbingan", str(mahasiswa.get("kelas") or "-")],
        ["Dosen wali", str(nama_dosen or "-")],
    ]))
    isi.append(Spacer(1, 0.16 * cm))

    # Ringkasan IPK, SKS lulus, status lampu
    cum = calc.ipk_kumulatif(semester, skala)
    sks_lulus = calc.total_sks_lulus(semester, skala)
    isi.append(_judul_bagian("Ringkasan Akademik", styles))
    baris_ringkas = [
        ["IPK", _angka(cum.get("ipk"), 2)],
        ["SKS lulus", _sks(sks_lulus)],
        ["Total SKS dinilai", _sks(cum.get("total_sks"))],
        ["Status lampu", str(status_lampu.get("status") or "-")],
        ["Alasan status",
         "; ".join(str(a) for a in (status_lampu.get("alasan") or []))
         or "-"],
        ["Target IPK", _angka(target_ipk, 2) if target_ipk else "Belum diisi"],
        ["Selisih ke target",
         _angka(calc.selisih_ipk(cum.get("ipk"), target_ipk), 2)],
    ]
    isi.append(_baris_tabel(baris_ringkas))
    isi.append(Spacer(1, 0.16 * cm))

    # Tren IP: tabel + grafik sederhana
    isi.append(_judul_bagian("Tren IP per Semester", styles))
    rekap = calc.rekap_semester(semester, skala)
    if rekap:
        baris_rekap = [["Semester", "SKS", "IP", "IPK"]]
        for r in rekap:
            baris_rekap.append([
                str(r.get("nama") or "-"), _sks(r.get("sks")),
                _angka(r.get("ip"), 2), _angka(r.get("ipk"), 2)])
        isi.append(_tabel(baris_rekap, [7.5 * cm, 2.5 * cm, 3.5 * cm,
                                        3.5 * cm], styles))
        grafik = _grafik_ip_sederhana(
            [{"semester": r.get("nama"), "ip": r.get("ip")} for r in rekap])
        if grafik is not None:
            isi.append(Spacer(1, 0.10 * cm))
            isi.append(grafik)
    else:
        isi.append(_teks_kosong(styles))
    isi.append(Spacer(1, 0.16 * cm))

    # Syarat lulus yang belum terpenuhi
    isi.append(_judul_bagian("Syarat Lulus yang Belum Terpenuhi", styles))
    if syarat_belum:
        for teks in syarat_belum:
            isi.append(Paragraph(f"- {_esc(str(teks))}",
                                 styles["Normal"]))
    else:
        isi.append(Paragraph("Semua syarat kelulusan akademik yang bisa dicek "
                             "otomatis sudah terpenuhi.",
                             styles["Normal"]))
    isi.append(Spacer(1, 0.16 * cm))

    # Kolom catatan pertemuan (kosong)
    isi.append(_judul_bagian("Catatan Pertemuan", styles))
    baris_catatan = [[""] for _ in range(4)]
    tabel_catatan = Table(baris_catatan, colWidths=[17.0 * cm],
                          rowHeights=[0.55 * cm] * 4)
    tabel_catatan.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.4, _WARNA_GARIS),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    isi.append(tabel_catatan)
    if catatan_pertemuan:
        isi.append(Spacer(1, 0.10 * cm))
        isi.append(Paragraph(_esc(str(catatan_pertemuan)), styles["Normal"]))

    dokumen.build(isi, onFirstPage=_footer, onLaterPages=_footer)
    return buffer.getvalue()


# ---------------------------------------------------------------------------
# REKAP KELAS DOSEN WALI (Tahap 3) — satu dokumen, tanpa peringkat
# ---------------------------------------------------------------------------
JUDUL_REKAP_KELAS = "Rekap Kelas Bimbingan"
CATATAN_REKAP = ("Data diisi sendiri oleh mahasiswa, bukan data resmi BAAK. "
                 "Jangan dijadikan dasar keputusan resmi.")
PERINGATAN_PRIVASI = ("File ini berisi data pribadi mahasiswa, simpan dan "
                      "bagikan dengan hati-hati.")


def build_rekap_kelas_pdf(daftar_mahasiswa: list[dict] | None,
                          per_semester: dict | None,
                          tindak_lanjut: list[dict] | None,
                          nama_kelas: str = "", nama_dosen: str = "") -> bytes:
    """Membuat rekap kelas PDF satu dokumen (A4) tanpa peringkat.

    Isi: kop + catatan resmi, Daftar Mahasiswa (nama, NIM, IPK, IP terakhir,
    SKS lulus, status lampu), IP per Semester, dan Tindak Lanjut.
    """
    daftar = sorted(list(daftar_mahasiswa or []),
                    key=lambda m: (str(m.get("nama") or "").lower(),
                                   str(m.get("nim") or "")))
    styles = styles_lembar()
    styles.add(ParagraphStyle(
        name="PeringatanPrivasi", parent=styles["Normal"], fontSize=8,
        textColor=colors.HexColor("#8a1c1c"),
        backColor=colors.HexColor("#fdecec"), borderPadding=4))

    buffer = io.BytesIO()
    from reportlab.lib.pagesizes import A4 as _A4
    from reportlab.platypus import SimpleDocTemplate as _SDT
    dokumen = _SDT(
        buffer, pagesize=_A4,
        leftMargin=1.5 * cm, rightMargin=1.5 * cm,
        topMargin=1.4 * cm, bottomMargin=1.6 * cm,
        title=JUDUL_REKAP_KELAS, author="MyGPA",
    )

    def _footer(canvas, doc):
        canvas.saveState()
        lebar_hal, _ = _A4
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(_WARNA_TEKS_ABU)
        canvas.drawString(1.5 * cm, 0.9 * cm, TEKS_FOOTER)
        canvas.drawRightString(lebar_hal - 1.5 * cm, 0.9 * cm,
                               f"Halaman {doc.page}")
        canvas.restoreState()

    isi = []
    logo = _logo_obj(1.8)
    kiri = [Paragraph(f"<b>{JUDUL_REKAP_KELAS}</b>", styles["Title"]),
            Paragraph(
                f"Kelas: {_esc(str(nama_kelas or '-'))} · Dosen wali: "
                f"{_esc(str(nama_dosen or '-'))}", styles["Normal"]),
            Paragraph(
                f"Tanggal cetak: {datetime.now().strftime('%d-%m-%Y %H:%M')}",
                styles["Normal"])]
    if logo is not None:
        kop = Table([[logo, kiri]], colWidths=[2.4 * cm, 15.4 * cm])
        kop.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ]))
        isi.append(kop)
    else:
        isi.extend(kiri)
    isi.append(Spacer(1, 0.2 * cm))
    isi.append(Paragraph(CATATAN_REKAP, styles["CatatanLembar"]))
    isi.append(Spacer(1, 0.1 * cm))
    isi.append(Paragraph(PERINGATAN_PRIVASI, styles["PeringatanPrivasi"]))
    isi.append(Spacer(1, 0.2 * cm))

    # Daftar mahasiswa (urut nama, tanpa peringkat)
    isi.append(_judul_bagian("Daftar Mahasiswa", styles))
    if daftar:
        baris = [["Nama", "NIM", "IPK", "IP terakhir", "SKS lulus",
                  "Status lampu"]]
        for m in daftar:
            baris.append([
                str(m.get("nama") or "-"),
                str(m.get("nim") or "-"),
                _angka(m.get("ipk"), 2),
                _angka(m.get("ip_terakhir"), 2),
                _sks(m.get("sks_lulus")),
                str(m.get("status") or "-"),
            ])
        isi.append(_tabel(baris, [4.3 * cm, 3.0 * cm, 1.6 * cm, 2.0 * cm,
                                  2.0 * cm, 4.9 * cm], styles))
    else:
        isi.append(_teks_kosong(styles))
    isi.append(Spacer(1, 0.2 * cm))

    # IP per semester
    isi.append(_judul_bagian("IP per Semester", styles))
    semester_urut = []
    for m in daftar:
        for r in m.get("rekap") or []:
            nama_sem = str(r.get("nama") or "").strip()
            if nama_sem and nama_sem not in semester_urut:
                semester_urut.append(nama_sem)
    if daftar and semester_urut:
        baris = [["Nama", "NIM"] + semester_urut]
        for m in daftar:
            peta_ip = {str(r.get("nama") or "").strip(): r.get("ip")
                       for r in (m.get("rekap") or [])}
            baris.append(
                [str(m.get("nama") or "-"), str(m.get("nim") or "-")]
                + [_angka(peta_ip.get(s), 2) for s in semester_urut])
        lebar_sem = max(1.4 * cm, min(2.6 * cm,
                                     10.0 * cm / max(1, len(semester_urut))))
        lebar = [4.2 * cm, 3.0 * cm] + [lebar_sem] * len(semester_urut)
        isi.append(_tabel(baris, lebar, styles))
    else:
        isi.append(_teks_kosong(styles))
    isi.append(Spacer(1, 0.2 * cm))

    # Tindak lanjut
    isi.append(_judul_bagian("Tindak Lanjut", styles))
    if tindak_lanjut:
        baris = [["Mahasiswa", "NIM", "Isi", "Status", "Tenggat"]]
        for t in tindak_lanjut:
            baris.append([
                str(t.get("nama_mahasiswa") or "-"),
                str(t.get("nim") or "-"),
                Paragraph(_esc(str(t.get("isi") or "-")), styles["KecilLembar"]),
                str(t.get("status") or "-"),
                str(t.get("tenggat") or "-") or "-",
            ])
        isi.append(_tabel(baris, [3.8 * cm, 2.8 * cm, 6.6 * cm, 2.0 * cm,
                                  2.6 * cm], styles))
    else:
        isi.append(Paragraph("Belum ada tindak lanjut.", styles["Normal"]))

    dokumen.build(isi, onFirstPage=_footer, onLaterPages=_footer)
    return buffer.getvalue()
