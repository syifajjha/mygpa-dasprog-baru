"""
pdf_export.py — Pembuat laporan PDF MyGPA (memakai reportlab).

Dipakai untuk mengunduh laporan nilai mahasiswa dalam bentuk PDF. Semua
pembacaan data dilakukan oleh pemanggil (lewat db.py) dan dikumpulkan ke
dalam dict ``data``; modul ini hanya bertugas menyusun dokumen.

Logo MyGPA diambil dari ``assets/logo_mygpa.png`` (path dihitung relatif
terhadap file ini, sehingga tetap benar saat dijalankan dari folder mana pun).
Bila file logo tidak ada, PDF tetap dibuat tanpa logo dan tidak error.
"""

from __future__ import annotations

import io
import os

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import (
    Image as RLImage,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.lib import colors

# ---------------------------------------------------------------------------
# KONSTANTA
# ---------------------------------------------------------------------------
# Path logo dihitung relatif terhadap lokasi file pdf_export.py ini.
LOGO_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                         "assets", "logo_mygpa.png")

# Ukuran logo (cm)
LOGO_KOP_LEBAR_CM = 2.5      # logo di kop halaman pertama
LOGO_FOOTER_LEBAR_CM = 0.8   # logo kecil di footer tiap halaman

TEKS_FOOTER = "Dibuat oleh MyGPA, bukan dokumen resmi UMS"
JUDUL_LAPORAN = "Laporan Nilai MyGPA"


def _file_logo_ada() -> bool:
    """True bila file logo ada dan bisa dibaca."""
    try:
        return bool(LOGO_PATH) and os.path.isfile(LOGO_PATH)
    except (OSError, TypeError):
        return False


def _buat_logo(lebar_cm: float):
    """Membuat objek gambar reportlab dengan lebar tertentu (rasio asli).

    Mengembalikan None bila file logo tidak ada / gagal dimuat, supaya PDF
    tetap dibuat tanpa logo.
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
                       preserveAspectRatio=True, mask="auto")
    except Exception:
        # Logo rusak/tidak bisa dibaca → lewati logo, PDF tetap jadi.
        return None


def _gambar_logo_canvas(canvas, lebar_cm: float, x: float, y: float):
    """Menggambar logo di canvas pada posisi (x, y) kiri-bawah (dalam point).

    Mengembalikan lebar logo yang digambar (0 bila logo tidak ada).
    """
    if not _file_logo_ada():
        return 0.0
    try:
        from PIL import Image as PILImage
        with PILImage.open(LOGO_PATH) as im:
            lebar_px, tinggi_px = im.size
        if lebar_px <= 0 or tinggi_px <= 0:
            return 0.0
        lebar = lebar_cm * cm
        tinggi = lebar * (tinggi_px / lebar_px)
        canvas.drawImage(LOGO_PATH, x, y, width=lebar, height=tinggi,
                         mask="auto", preserveAspectRatio=True)
        return lebar
    except Exception:
        return 0.0


def _footer_halaman(canvas, doc) -> None:
    """Footer setiap halaman: logo kecil + teks + nomor halaman."""
    canvas.saveState()
    lebar_hal, _ = A4
    margin_kiri = 2 * cm
    margin_bawah = 1.5 * cm
    y_footer = 1.0 * cm
    lebar_logo = _gambar_logo_canvas(canvas, LOGO_FOOTER_LEBAR_CM,
                                     margin_kiri, y_footer)
    x_teks = margin_kiri + lebar_logo + (0.25 * cm if lebar_logo else 0)
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(colors.HexColor("#486581"))
    canvas.drawString(x_teks, y_footer + 0.12 * cm, TEKS_FOOTER)
    # Nomor halaman di kanan
    nomor = f"Halaman {doc.page}"
    lebar_nomor = canvas.stringWidth(nomor, "Helvetica", 7.5)
    canvas.drawString(lebar_hal - margin_kiri - lebar_nomor, y_footer + 0.12 * cm,
                      nomor)
    canvas.restoreState()


def _kop_halaman_pertama(data: dict, styles) -> list:
    """Kop halaman pertama: logo (bila ada) di samping judul laporan."""
    flow = []
    logo = _buat_logo(LOGO_KOP_LEBAR_CM)
    judul = Paragraph(f"<b>{JUDUL_LAPORAN}</b>", styles["Title"])
    data_profil = data.get("profil", {}) or {}
    baris_profil = []
    if data_profil.get("nama"):
        baris_profil.append(f"Nama: {data_profil['nama']}")
    if data_profil.get("prodi"):
        baris_profil.append(f"Program studi: {data_profil['prodi']}")
    if data_profil.get("nim"):
        baris_profil.append(f"NIM: {data_profil['nim']}")

    teks_kop = [judul]
    if baris_profil:
        teks_kop.append(Paragraph(" · ".join(baris_profil), styles["Normal"]))

    if logo is not None:
        tabel_kop = Table(
            [[logo, teks_kop]],
            colWidths=[LOGO_KOP_LEBAR_CM * cm + 0.4 * cm,
                       A4[0] - 4 * cm - LOGO_KOP_LEBAR_CM * cm - 0.4 * cm],
        )
        tabel_kop.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ]))
        flow.append(tabel_kop)
    else:
        # Tanpa logo: judul tetap tampil
        flow.extend(teks_kop)
    flow.append(Spacer(1, 0.5 * cm))
    return flow


def _tabel_rekap(data: dict, styles) -> list:
    """Tabel rekap per semester (bila data tersedia)."""
    flow = []
    semester_list = data.get("semester") or []
    if not semester_list:
        flow.append(Paragraph("Belum ada data semester.", styles["Normal"]))
        return flow

    for sem in semester_list:
        flow.append(Paragraph(
            f"<b>{sem.get('nama', 'Semester')}</b>", styles["Heading3"]))
        baris = [["Mata kuliah", "SKS", "Nilai"]]
        for mk in sem.get("mk", []) or []:
            baris.append([str(mk.get("nama", "") or "-"),
                          f"{float(mk.get('sks', 0) or 0):g}",
                          str(mk.get("nilai", "-") or "-")])
        if len(baris) == 1:
            flow.append(Paragraph("Belum ada mata kuliah.", styles["Normal"]))
        else:
            tabel = Table(baris, colWidths=[9 * cm, 2 * cm, 2.5 * cm])
            tabel.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e3f2fd")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#bfe0ff")),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]))
            flow.append(tabel)
        flow.append(Spacer(1, 0.35 * cm))
    return flow


def buat_pdf(data: dict | None = None) -> bytes:
    """Menyusun laporan PDF MyGPA dan mengembalikan isinya sebagai bytes.

    Parameter ``data`` berisi kunci opsional: "profil", "semester",
    "ringkasan". Tidak ada akses database di sini.
    """
    data = data or {}
    buffer = io.BytesIO()
    dokumen = SimpleDocTemplate(
        buffer, pagesize=A4,
        leftMargin=2 * cm, rightMargin=2 * cm,
        topMargin=2 * cm, bottomMargin=2.2 * cm,
        title=JUDUL_LAPORAN, author="MyGPA",
    )
    styles = getSampleStyleSheet()

    isi = []
    isi.extend(_kop_halaman_pertama(data, styles))

    ringkasan = data.get("ringkasan") or {}
    if ringkasan:
        baris = [["Ringkasan", "Nilai"]]
        for k, v in ringkasan.items():
            baris.append([str(k), str(v)])
        tabel = Table(baris, colWidths=[9 * cm, 4.5 * cm])
        tabel.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e3f2fd")),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#bfe0ff")),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
        ]))
        isi.append(tabel)
        isi.append(Spacer(1, 0.5 * cm))

    isi.extend(_tabel_rekap(data, styles))

    dokumen.build(isi, onFirstPage=_footer_halaman,
                  onLaterPages=_footer_halaman)
    return buffer.getvalue()
