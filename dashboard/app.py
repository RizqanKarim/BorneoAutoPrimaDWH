"""Entry point for Borneo Auto Prima Business Intelligence Dashboard."""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dashboard.components.kpi_cards import inject_theme_css

st.set_page_config(
    page_title="Borneo Auto Prima — BI Dashboard",
    page_icon="🚘",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_theme_css()

st.sidebar.markdown(
    """
    <div style="padding: 0.4rem 0 0.8rem 0; border-bottom: 1px solid #33414E; margin-bottom: 0.8rem;">
        <div style="font-size: 1.05rem; font-weight: 700; color: #FFFFFF;">BORNEO AUTO PRIMA</div>
        <div style="font-size: 0.78rem; color: #C47A44; font-weight: 600;">DWH & BI Analytics (mart_db)</div>
    </div>
    """,
    unsafe_allow_html=True,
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
    ]
)

pg.run()
