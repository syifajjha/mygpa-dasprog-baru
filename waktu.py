"""Helper waktu untuk MyGPA.

Semua tampilan waktu memakai WIB (UTC+7). Indonesia tidak memakai waktu
musim panas (DST), sehingga offset UTC+7 aman dipakai sepanjang tahun.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo

    WIB = ZoneInfo("Asia/Jakarta")
except Exception:  # pragma: no cover - cadangan bila zoneinfo/tzdata gagal
    WIB = timezone(timedelta(hours=7))

LABEL_WIB = "WIB"
_POLA_TANGGAL = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def sekarang_wib() -> datetime:
    """Mengembalikan waktu sekarang zona WIB (Asia/Jakarta, UTC+7)."""
    return datetime.now(WIB)


def sapaan_sesuai_waktu(jam: int | None = None) -> str:
    """Sapaan sesuai jam WIB: pagi/siang/sore/malam."""
    if jam is None:
        jam = sekarang_wib().hour
    jam = int(jam) % 24
    if 4 <= jam < 11:
        sapaan = "pagi"
    elif 11 <= jam < 15:
        sapaan = "siang"
    elif 15 <= jam < 18:
        sapaan = "sore"
    else:
        sapaan = "malam"
    return f"Selamat {sapaan},"


def parse_waktu(teks) -> datetime | None:
    """Membaca teks ISO menjadi datetime berzona WIB.

    Teks tanpa zona waktu dianggap UTC (kompatibel dengan data lama).
    Teks tanggal saja (YYYY-MM-DD) dianggap tanggal lokal WIB.
    """
    if teks is None:
        return None
    s = str(teks).strip()
    if not s:
        return None
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    if dt.tzinfo is None:
        if _POLA_TANGGAL.match(s):
            dt = dt.replace(tzinfo=WIB)
        else:
            dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(WIB)


def format_waktu_wib(teks, fmt: str = "%d/%m/%Y %H:%M") -> str:
    """Format teks waktu ke WIB dengan keterangan 'WIB'."""
    if not teks:
        return "-"
    dt = parse_waktu(teks)
    if dt is None:
        return str(teks)
    return f"{dt.strftime(fmt)} {LABEL_WIB}"


def tanggal_wib(teks) -> str:
    """Tanggal WIB (YYYY-MM-DD) dari teks waktu; '' bila tidak valid."""
    dt = parse_waktu(teks)
    if dt is None:
        return ""
    return dt.strftime("%Y-%m-%d")


def tanggal_cetak_wib() -> str:
    """Teks tanggal cetak untuk laporan PDF/Excel dalam WIB."""
    return f"{sekarang_wib().strftime('%d-%m-%Y %H:%M')} {LABEL_WIB}"


def stempel_berkas() -> str:
    """Stempel tanggal-jam WIB untuk nama berkas ekspor (aman untuk berkas)."""
    return sekarang_wib().strftime("%Y%m%d_%H%M")
