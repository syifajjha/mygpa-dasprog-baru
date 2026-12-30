"""Komponen tampilan bersama: empty-state bermakna (Zero Empty Page)."""
from __future__ import annotations

from typing import Callable

import streamlit as st


def kartu_kosong(judul: str, penjelasan: str, langkah: list[str] | None = None,
                 contoh: str | None = None,
                 tombol: list[tuple[str, str, Callable | None]] | None = None,
                 catatan: str | None = None, ikon: str = "🧭") -> None:
    """Keadaan kosong yang mengajak: apa ini, langkah, contoh, tombol aksi."""
    bagian = [f"### {ikon} {judul}", penjelasan]
    if langkah:
        bagian.append("**Langkah menyiapkannya:**")
        for i, l in enumerate(langkah, 1):
            bagian.append(f"{i}. {l}")
    if contoh:
        bagian.append(f"*Contoh hasilnya nanti:* {contoh}")
    if catatan:
        bagian.append(f"_{catatan}_")
    with st.container(border=True):
        st.markdown("\n".join(bagian))
        if tombol:
            kolom = st.columns(len(tombol))
            for kol, (label, kunci, aksi) in zip(kolom, tombol):
                with kol:
                    st.button(label, key=kunci, width="stretch",
                              on_click=aksi if aksi else None)
