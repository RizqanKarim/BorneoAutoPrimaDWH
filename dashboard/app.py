"""Entry point for Borneo Auto Prima Business Intelligence Dashboard."""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dashboard.components.kpi_cards import inject_theme_css, render_sidebar_source_panel
from dashboard.db_reader import safe_load_all_marts

LOGO_DARK_PATH = Path(__file__).resolve().parent / "assets" / "bap_logo.svg"
LOGO_LIGHT_PATH = Path(__file__).resolve().parent / "assets" / "bap_logo_light.svg"

st.set_page_config(
    page_title="Borneo Auto Prima — BI Dashboard",
    page_icon="🚘",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_theme_css()

if LOGO_DARK_PATH.is_file():
    st.logo(
        str(LOGO_DARK_PATH),
        size="large",
        icon_image=str(LOGO_LIGHT_PATH) if LOGO_LIGHT_PATH.is_file() else None,
        icon_size="large",
    )

pg = st.navigation(
    [
        st.Page(
            "pages/1_ringkasan_eksekutif.py",
            title="Ringkasan Eksekutif",
            icon=":material/dashboard:",
            default=True,
        ),
        st.Page(
            "pages/2_analisis_inventaris.py",
            title="Analisis Inventaris",
            icon=":material/directions_car:",
        ),
        st.Page(
            "pages/3_analisis_bbm.py",
            title="Analisis BBM",
            icon=":material/local_gas_station:",
        ),
        st.Page(
            "pages/4_kualitas_data.py",
            title="Kualitas Data",
            icon=":material/verified:",
        ),
    ]
)

# Panel Sumber Data Aktif: tampil di sidebar setelah navigasi dan sebelum filter halaman
marts_preview = safe_load_all_marts()
if marts_preview is not None:
    df_inv_p, df_harga_p, df_biaya_p = marts_preview
    render_sidebar_source_panel(
        connected=True,
        unit_count=len(df_inv_p),
        harga_count=len(df_harga_p),
        biaya_count=len(df_biaya_p),
    )
else:
    render_sidebar_source_panel(connected=False)

pg.run()
