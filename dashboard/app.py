"""Entry point for Borneo Auto Prima Business Intelligence Dashboard."""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dashboard.components.kpi_cards import inject_theme_css, render_sidebar_brand

st.set_page_config(
    page_title="Borneo Auto Prima — BI Dashboard",
    page_icon="🚘",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_theme_css()
render_sidebar_brand()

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

pg.run()
