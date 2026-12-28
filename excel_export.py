"""
excel_export.py — Pembuat rekap akademik Excel (.xlsx) MyGPA.

Fungsi utama:
    build_excel_rekap(profil, pengaturan, semester) -> bytes

Fungsi ini murni: tidak memanggil Streamlit maupun SQLite. Semua perhitungan
IP/IPK/SKS memakai fungsi di calc.py. Bila data masih kosong, berkas tetap
dibuat valid dan berisi keterangan "Belum ada data".
"""

from __future__ import annotations

import io

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

import calc

TEKS_KOSONG = "Belum ada data"
DESIMAL_DEFAULT = 2

_WARNA_HEADER = "1E88E5"
_WARNA_GARIS = "BFE0FF"

_FONT_HEADER = Font(bold=True, color="FFFFFF")
_FILL_HEADER = PatternFill(fill_type="solid", fgColor=_WARNA_HEADER)
_SISI = Side(style="thin", color=_WARNA_GARIS)
_BORDER = Border(left=_SISI, right=_SISI, top=_SISI, bottom=_SISI)
_RATA_TENGAH = Alignment(horizontal="center", vertical="center",
                         wrap_text=True)
_RATA_KIRI = Alignment(horizontal="left", vertical="center", wrap_text=True)


def desimal_pembulatan(pengaturan: dict | None) -> int:
    """Jumlah desimal pembulatan dari pengaturan (default 2)."""
    data = pengaturan or {}
    for kunci in ("pembulatan", "desimal", "desimal_pembulatan",
                  "angka_desimal", "pref_desimal", "jumlah_desimal"):
        nilai = data.get(kunci)
        if nilai is not None:
            try:
                return max(0, min(6, int(nilai)))
            except (TypeError, ValueError):
                pass
    return DESIMAL_DEFAULT


def _angka(nilai, desimal: int):
    """Bulatkan angka sesuai pengaturan; None -> '-'."""
    if nilai is None:
        return "-"
    try:
        return round(float(nilai), int(desimal))
    except (TypeError, ValueError):
        return "-"


def _format_angka(desimal: int) -> str:
    return "0" if int(desimal) <= 0 else "0." + "0" * int(desimal)


def _gaya_header(ws, jumlah_kolom: int) -> None:
    for kolom in range(1, jumlah_kolom + 1):
        sel = ws.cell(row=1, column=kolom)
        sel.font = _FONT_HEADER
        sel.fill = _FILL_HEADER
        sel.border = _BORDER
        sel.alignment = _RATA_TENGAH
    ws.freeze_panes = "A2"


def _gaya_data(ws) -> None:
    for baris in ws.iter_rows(min_row=2, max_row=ws.max_row,
                              max_col=ws.max_column):
        for sel in baris:
            sel.border = _BORDER
            sel.alignment = _RATA_KIRI


def _rapikan_kolom(ws, lebar_min: int = 12, lebar_maks: int = 45) -> None:
    """Atur lebar tiap kolom agar rapi dan tidak terpotong."""
    for kolom in range(1, ws.max_column + 1):
        panjang_maks = 0
        for baris in range(1, ws.max_row + 1):
            sel = ws.cell(row=baris, column=kolom)
            teks = "" if sel.value is None else str(sel.value)
            panjang_maks = max(panjang_maks, len(teks))
        lebar = max(lebar_min, min(lebar_maks, panjang_maks + 2))
        ws.column_dimensions[get_column_letter(kolom)].width = lebar


def _buat_sheet_profil(ws, profil: dict, desimal: int) -> None:
    ws.title = "Profil"
    ws.append(["Nama", "Program Studi", "Target IPK"])
    _gaya_header(ws, 3)

    profil = profil or {}
    nama = str(profil.get("nama", "") or "").strip()
    prodi = str(profil.get("prodi", "") or "").strip()
    target = profil.get("target_ipk")

    if not nama and not prodi:
        ws.append([TEKS_KOSONG, "", ""])
    else:
        ws.append([
            nama or "-",
            prodi or "-",
            _angka(target, 2),
        ])
        ws.cell(row=2, column=3).number_format = "0.00"

    _gaya_data(ws)
    _rapikan_kolom(ws)


def _buat_sheet_nilai(ws, semester: list[dict], skala: dict,
                      desimal: int) -> None:
    ws.title = "Nilai"
    ws.append(["Semester", "Mata Kuliah", "SKS", "Nilai Huruf", "Bobot",
               "Mutu"])
    _gaya_header(ws, 6)

    ada_baris = False
    for i_sem, sem in enumerate(semester or [], start=1):
        if not isinstance(sem, dict):
            continue
        nama_sem = str(sem.get("nama") or f"Semester {i_sem}")
        for mk in sem.get("mk", []) or []:
            if not isinstance(mk, dict):
                continue
            ada_baris = True
            nama_mk = str(mk.get("nama", "") or "-")
            sks = calc.sks_valid(mk.get("sks"))
            nilai = str(mk.get("nilai", "-") or "-").strip().upper() or "-"
            bobot = calc.bobot_dari(nilai, skala)
            mutu = (round(sks * bobot, 2)
                    if bobot is not None and sks > 0 else "-")
            ws.append([
                nama_sem,
                nama_mk,
                sks,
                nilai,
                (round(bobot, 2) if bobot is not None else "-"),
                mutu,
            ])
            baris = ws.max_row
            ws.cell(row=baris, column=3).number_format = "0.##"
            for kolom in (5, 6):
                if isinstance(ws.cell(row=baris, column=kolom).value, float):
                    ws.cell(row=baris, column=kolom).number_format = "0.00"

    if not ada_baris:
        ws.append([TEKS_KOSONG, "", "", "", "", ""])

    _gaya_data(ws)
    _rapikan_kolom(ws)


def _buat_sheet_rekap(ws, semester: list[dict], skala: dict,
                      desimal: int) -> None:
    ws.title = "Rekap"
    ws.append(["Semester", "SKS", "IP Semester", "IPK Kumulatif"])
    _gaya_header(ws, 4)

    daftar = [sem for sem in (semester or []) if isinstance(sem, dict)]
    ada_mk = any(sem.get("mk") for sem in daftar)

    if not ada_mk:
        ws.append([TEKS_KOSONG, "", "", ""])
    else:
        rekap = calc.rekap_semester(daftar, skala)
        for r in rekap:
            ws.append([
                str(r.get("nama", "-")),
                r.get("sks", 0),
                _angka(r.get("ip"), desimal),
                _angka(r.get("ipk"), desimal),
            ])
            baris = ws.max_row
            for kolom in (3, 4):
                if isinstance(ws.cell(row=baris, column=kolom).value,
                              (int, float)):
                    ws.cell(row=baris, column=kolom).number_format = (
                        _format_angka(desimal))
        cum = calc.ipk_kumulatif(daftar, skala)
        ipk_akhir = _angka(cum.get("ipk"), desimal)
        ws.append(["IPK Akhir", "", "",
                   ipk_akhir if ipk_akhir != "-" else TEKS_KOSONG])
        if isinstance(ipk_akhir, (int, float)):
            ws.cell(row=ws.max_row, column=4).number_format = (
                _format_angka(desimal))

    _gaya_data(ws)
    for baris in ws.iter_rows(min_row=2, max_row=ws.max_row,
                              min_col=2, max_col=4):
        for sel in baris:
            sel.alignment = _RATA_TENGAH
    _rapikan_kolom(ws)


def build_excel_rekap(profil: dict | None, pengaturan: dict | None,
                      semester: list[dict] | None) -> bytes:
    """Membuat rekap akademik Excel (.xlsx) dan mengembalikan bytes.

    Sheet yang dihasilkan:
      - Profil : nama, program studi, target IPK
      - Nilai  : semester, mata kuliah, SKS, nilai huruf, bobot, mutu
      - Rekap  : IP per semester, SKS, IPK kumulatif, dan IPK akhir
    """
    profil = profil or {}
    pengaturan = pengaturan or {}
    daftar_semester = list(semester or [])
    skala = pengaturan.get("skala") or calc.SKALA_DEFAULT
    desimal = desimal_pembulatan(pengaturan)

    wb = Workbook()
    _buat_sheet_profil(wb.active, profil, desimal)
    _buat_sheet_nilai(wb.create_sheet("Nilai"), daftar_semester, skala,
                      desimal)
    _buat_sheet_rekap(wb.create_sheet("Rekap"), daftar_semester, skala,
                      desimal)

    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


# Alias nama lain agar mudah dipanggil dari modul lain / pengujian.
def build_rekap_excel(profil: dict | None, pengaturan: dict | None,
                      semester: list[dict] | None) -> bytes:
    """Alias dari build_excel_rekap."""
    return build_excel_rekap(profil, pengaturan, semester)
