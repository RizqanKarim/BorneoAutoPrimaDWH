"""Consistent styling, KPI cards, and disclaimer components."""

from __future__ import annotations

import html
import streamlit as st

PALETTE = {
    "graphite": "#202A33",
    "forest_green": "#176B5B",
    "copper": "#C47A44",
    "warm_ivory": "#F5F3EE",
    "white": "#FFFFFF",
    "slate_gray": "#64727D",
    "border": "#E2DFD7",
}

FUEL_COLORS = {
    "Petrol": "#3976A8",
    "Diesel": "#25856D",
    "CNG": "#8A929B",
}


def inject_theme_css() -> None:
    """Inject Premium Automotive (Graphite, Forest Green & Copper) theme CSS."""
    st.markdown(
        f"""
        <style>
        .stApp {{
            background-color: {PALETTE["warm_ivory"]};
            color: {PALETTE["graphite"]};
        }}
        section[data-testid="stSidebar"] {{
            background-color: {PALETTE["graphite"]};
        }}
        section[data-testid="stSidebar"] * {{
            color: #F5F3EE;
        }}
        section[data-testid="stSidebar"] .stSelectbox label,
        section[data-testid="stSidebar"] .stMultiSelect label,
        section[data-testid="stSidebar"] .stSlider label {{
            color: #E2DFD7 !important;
            font-weight: 500;
        }}
        section[data-testid="stSidebar"] [data-baseweb="select"] * {{
            color: {PALETTE["graphite"]};
        }}
        .bap-header {{
            background-color: {PALETTE["graphite"]};
            color: {PALETTE["white"]};
            padding: 1.1rem 1.4rem;
            border-radius: 10px;
            border-left: 6px solid {PALETTE["copper"]};
            margin-bottom: 1rem;
        }}
        .bap-header h1 {{
            margin: 0;
            font-size: 1.55rem;
            font-weight: 700;
            color: {PALETTE["white"]};
        }}
        .bap-header p {{
            margin: 0.25rem 0 0 0;
            font-size: 0.9rem;
            color: #D5DBE0;
        }}
        .bap-kpi-card {{
            background-color: {PALETTE["white"]};
            border: 1px solid {PALETTE["border"]};
            border-top: 3px solid {PALETTE["forest_green"]};
            border-radius: 10px;
            padding: 0.9rem 1.05rem;
            box-shadow: 0 1px 3px rgba(32, 42, 51, 0.06);
            height: 100%;
        }}
        .bap-kpi-card.accent-copper {{
            border-top-color: {PALETTE["copper"]};
        }}
        .bap-kpi-label {{
            font-size: 0.78rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.03em;
            color: {PALETTE["slate_gray"]};
            margin-bottom: 0.35rem;
        }}
        .bap-kpi-value {{
            font-size: 1.55rem;
            font-weight: 700;
            color: {PALETTE["graphite"]};
            line-height: 1.2;
        }}
        .bap-kpi-sub {{
            font-size: 0.78rem;
            color: {PALETTE["slate_gray"]};
            margin-top: 0.3rem;
        }}
        .bap-disclaimer {{
            background-color: {PALETTE["white"]};
            border: 1px solid {PALETTE["border"]};
            border-left: 4px solid {PALETTE["copper"]};
            border-radius: 8px;
            padding: 0.75rem 1rem;
            font-size: 0.85rem;
            color: {PALETTE["graphite"]};
            margin: 0.6rem 0 1rem 0;
        }}
        .bap-insight-box {{
            background-color: {PALETTE["white"]};
            border: 1px solid {PALETTE["border"]};
            border-left: 4px solid {PALETTE["forest_green"]};
            border-radius: 8px;
            padding: 0.9rem 1.1rem;
            font-size: 0.88rem;
            color: {PALETTE["graphite"]};
            margin-top: 0.6rem;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_page_header(title: str, subtitle: str) -> None:
    """Render consistent Graphite page header."""
    st.markdown(
        f"""
        <div class="bap-header">
            <h1>{html.escape(title)}</h1>
            <p>{html.escape(subtitle)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(label: str, value: str, subtitle: str = "", accent: str = "green") -> None:
    """Render a consistent white KPI card with subtle border and top accent."""
    accent_cls = " accent-copper" if accent == "copper" else ""
    st.markdown(
        f"""
        <div class="bap-kpi-card{accent_cls}">
            <div class="bap-kpi-label">{html.escape(label)}</div>
            <div class="bap-kpi-value">{html.escape(value)}</div>
            <div class="bap-kpi-sub">{html.escape(subtitle)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_disclaimer(text: str) -> None:
    """Render a clear data-limitation disclaimer banner."""
    st.markdown(
        f'<div class="bap-disclaimer"><strong>Catatan Data & Batasan:</strong> {html.escape(text)}</div>',
        unsafe_allow_html=True,
    )


def render_insight_box(title: str, body_html: str) -> None:
    """Render structured insight & recommendation panel."""
    st.markdown(
        f'<div class="bap-insight-box"><strong>{html.escape(title)}</strong><br>{body_html}</div>',
        unsafe_allow_html=True,
    )
