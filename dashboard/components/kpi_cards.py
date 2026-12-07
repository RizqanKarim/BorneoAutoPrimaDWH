"""Consistent styling, SVG logo, hero banner, KPI cards, and guide components."""

from __future__ import annotations

import html
import streamlit as st

def usd_to_idr(usd_value: float) -> float:
    """Convert a USD display value to IDR using the centralized reference rate."""
    return float(usd_value) * USD_TO_IDR_RATE


def format_idr(idr_value: float, decimals: int = 0) -> str:
    """Format an IDR numeric value consistently using Indonesian dot/comma separators."""
    formatted = f"{idr_value:,.{decimals}f}"
    # Swap US (, / .) separators to Indonesian (. / ,)
    formatted = formatted.replace(",", "_").replace(".", ",").replace("_", ".")
    return f"Rp{formatted}"


# Konfigurasi terpusat kurs referensi tampilan USD -> IDR (tidak mengubah data sumber USD)
USD_TO_IDR_RATE: float = 18509.08
USD_TO_IDR_SOURCE: str = "Kurs Transaksi Bank Indonesia"
USD_TO_IDR_DATE: str = "7 Desember 2026"
USD_TO_IDR_RATE_TEXT: str = format_idr(USD_TO_IDR_RATE, 2)
USD_TO_IDR_NOTE: str = (
    f"Nilai biaya dalam Rupiah merupakan konversi tampilan menggunakan kurs referensi Bank Indonesia "
    f"sebesar {USD_TO_IDR_RATE_TEXT} per USD pada {USD_TO_IDR_DATE}. "
    f"Kurs ini bukan kurs historis sesuai tahun data. Nilai asli pada Data Mart tetap disimpan dalam USD."
)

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

SVG_ICONS: dict[str, str] = {
    "car": '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 16H9m10 0h3v-3.15a1 1 0 0 0-.84-.99L16 11l-2.7-3.6a1 1 0 0 0-.8-.4H5.24a2 2 0 0 0-1.8 1.1l-.8 1.63A6 6 0 0 0 2 12.42V16h2"/><circle cx="6.5" cy="16.5" r="2.5"/><circle cx="16.5" cy="16.5" r="2.5"/></svg>',
    "calendar": '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="18" rx="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/></svg>',
    "tag": '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20.59 13.41l-7.17 7.17a2 2 0 0 1-2.83 0L2 12V2h10l8.59 8.59a2 2 0 0 1 0 2.82z"/><line x1="7" y1="7" x2="7.01" y2="7"/></svg>',
    "fuel": '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="3" y1="22" x2="15" y2="22"/><line x1="4" y1="9" x2="14" y2="9"/><path d="M14 22V4a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v18"/><path d="M14 13h2a2 2 0 0 1 2 2v2a2 2 0 0 0 2 2h0a2 2 0 0 0 2-2V9.83a2 2 0 0 0-.59-1.42L18 5"/></svg>',
    "gauge": '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 14l4-4"/><path d="M3.34 19a10 10 0 1 1 17.32 0"/></svg>',
    "dollar": '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="12" y1="1" x2="12" y2="23"/><path d="M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6"/></svg>',
    "shield": '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>',
    "globe": '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="2" y1="12" x2="22" y2="12"/><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/></svg>',
    "activity": '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>',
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
        section[data-testid="stSidebar"] h1,
        section[data-testid="stSidebar"] h2,
        section[data-testid="stSidebar"] h3,
        section[data-testid="stSidebar"] p,
        section[data-testid="stSidebar"] label,
        section[data-testid="stSidebar"] .stMarkdown,
        section[data-testid="stSidebar"] [data-testid="stCaptionContainer"],
        section[data-testid="stSidebar"] [data-testid="stTickBarMin"],
        section[data-testid="stSidebar"] [data-testid="stTickBarMax"],
        section[data-testid="stSidebar"] [data-testid="stThumbValue"],
        section[data-testid="stSidebar"] [data-testid="stCheckbox"] label span,
        section[data-testid="stSidebar"] [data-testid="stExpander"] summary,
        section[data-testid="stSidebar"] [data-testid="stExpander"] summary span,
        section[data-testid="stSidebar"] [data-testid="stExpander"] summary svg {{
            color: #F5F3EE !important;
        }}
        section[data-testid="stSidebar"] [data-testid="stExpander"] {{
            background-color: rgba(255, 255, 255, 0.04);
            border: 1px solid #33414E;
            border-radius: 8px;
            margin-top: 0.45rem;
            margin-bottom: 0.45rem;
        }}
        section[data-testid="stSidebar"] .stSlider,
        section[data-testid="stSidebar"] .stMultiSelect,
        section[data-testid="stSidebar"] .stSelectbox,
        section[data-testid="stSidebar"] .stCheckbox {{
            margin-bottom: 0.4rem;
        }}
        /* Collapse & Expand Sidebar Toggle Buttons */
        [data-testid="stSidebarCollapseButton"] {{
            opacity: 1 !important;
            visibility: visible !important;
            flex-shrink: 0;
        }}
        [data-testid="stSidebarCollapseButton"] button,
        button[data-testid="stExpandSidebarButton"],
        [data-testid="collapsedControl"] button {{
            background-color: {PALETTE["forest_green"]} !important;
            color: #FFFFFF !important;
            border: 1.5px solid {PALETTE["copper"]} !important;
            border-radius: 8px !important;
            width: 38px !important;
            height: 38px !important;
            min-width: 38px !important;
            min-height: 38px !important;
            padding: 0 !important;
            display: inline-flex !important;
            align-items: center !important;
            justify-content: center !important;
            opacity: 1 !important;
            box-shadow: 0 2px 6px rgba(0, 0, 0, 0.22) !important;
            transition: background-color 0.15s ease, border-color 0.15s ease, box-shadow 0.15s ease !important;
        }}
        [data-testid="stSidebarCollapseButton"] button span,
        [data-testid="stSidebarCollapseButton"] button svg,
        button[data-testid="stExpandSidebarButton"] span,
        button[data-testid="stExpandSidebarButton"] svg,
        [data-testid="collapsedControl"] button span,
        [data-testid="collapsedControl"] button svg {{
            color: #FFFFFF !important;
            fill: #FFFFFF !important;
            stroke: #FFFFFF !important;
            opacity: 1 !important;
        }}
        [data-testid="stSidebarCollapseButton"] button:hover,
        button[data-testid="stExpandSidebarButton"]:hover,
        [data-testid="collapsedControl"] button:hover {{
            background-color: #125649 !important;
            border-color: #F6C39A !important;
            color: #FFFFFF !important;
        }}
        [data-testid="stSidebarCollapseButton"] button:focus-visible,
        button[data-testid="stExpandSidebarButton"]:focus-visible,
        [data-testid="collapsedControl"] button:focus-visible {{
            outline: 2px solid #F6C39A !important;
            outline-offset: 2px !important;
        }}
        [data-testid="stSidebarCollapseButton"] button:active,
        button[data-testid="stExpandSidebarButton"]:active,
        [data-testid="collapsedControl"] button:active {{
            background-color: #0F473C !important;
            color: #FFFFFF !important;
        }}
        /* Scrollbar visibility: Dark Sidebar */
        section[data-testid="stSidebar"] [data-testid="stSidebarContent"],
        section[data-testid="stSidebar"] > div:first-child {{
            scrollbar-width: auto;
            scrollbar-color: #7D8B97 #202A33;
        }}
        section[data-testid="stSidebar"] [data-testid="stSidebarContent"]::-webkit-scrollbar,
        section[data-testid="stSidebar"] > div:first-child::-webkit-scrollbar {{
            width: 10px;
        }}
        section[data-testid="stSidebar"] [data-testid="stSidebarContent"]::-webkit-scrollbar-track,
        section[data-testid="stSidebar"] > div:first-child::-webkit-scrollbar-track {{
            background: #202A33;
        }}
        section[data-testid="stSidebar"] [data-testid="stSidebarContent"]::-webkit-scrollbar-thumb,
        section[data-testid="stSidebar"] > div:first-child::-webkit-scrollbar-thumb {{
            background-color: #64727D;
            border-radius: 6px;
            border: 2px solid #202A33;
        }}
        section[data-testid="stSidebar"] [data-testid="stSidebarContent"]::-webkit-scrollbar-thumb:hover,
        section[data-testid="stSidebar"] > div:first-child::-webkit-scrollbar-thumb:hover {{
            background-color: #94A3B8;
        }}
        /* Scrollbar visibility: Main Page & DataFrames */
        section.main,
        [data-testid="stDataFrame"] * {{
            scrollbar-width: auto;
            scrollbar-color: #64727D #EFECE6;
        }}
        section.main::-webkit-scrollbar,
        [data-testid="stDataFrame"] *::-webkit-scrollbar {{
            width: 10px;
            height: 10px;
        }}
        section.main::-webkit-scrollbar-track,
        [data-testid="stDataFrame"] *::-webkit-scrollbar-track {{
            background: #EFECE6;
            border-radius: 6px;
        }}
        section.main::-webkit-scrollbar-thumb,
        [data-testid="stDataFrame"] *::-webkit-scrollbar-thumb {{
            background-color: #64727D;
            border-radius: 6px;
            border: 2px solid #EFECE6;
        }}
        section.main::-webkit-scrollbar-thumb:hover,
        [data-testid="stDataFrame"] *::-webkit-scrollbar-thumb:hover {{
            background-color: {PALETTE["forest_green"]};
        }}
        section[data-testid="stSidebar"] [data-testid="stSidebarNav"] a {{
            color: #E2DFD7 !important;
            border-radius: 8px;
            margin-bottom: 2px;
        }}
        section[data-testid="stSidebar"] [data-testid="stSidebarNav"] a span,
        section[data-testid="stSidebar"] [data-testid="stSidebarNav"] a svg {{
            color: #E2DFD7 !important;
            opacity: 1 !important;
            visibility: visible !important;
        }}
        section[data-testid="stSidebar"] [data-testid="stSidebarNav"] a:hover {{
            background-color: rgba(23, 107, 91, 0.35) !important;
            color: #FFFFFF !important;
        }}
        section[data-testid="stSidebar"] [data-testid="stSidebarNav"] a:hover span,
        section[data-testid="stSidebar"] [data-testid="stSidebarNav"] a:hover svg {{
            color: #FFFFFF !important;
        }}
        section[data-testid="stSidebar"] [data-testid="stSidebarNav"] a[aria-current="page"] {{
            background-color: {PALETTE["forest_green"]} !important;
            color: #FFFFFF !important;
            font-weight: 600;
        }}
        section[data-testid="stSidebar"] [data-testid="stSidebarNav"] a[aria-current="page"] span,
        section[data-testid="stSidebar"] [data-testid="stSidebarNav"] a[aria-current="page"] svg {{
            color: #FFFFFF !important;
        }}
        section[data-testid="stSidebar"] [data-testid="stLogo"] {{
            height: 60px !important;
            max-height: 64px !important;
            width: auto !important;
            max-width: calc(100% - 48px) !important;
            object-fit: contain;
        }}
        header[data-testid="stHeader"] [data-testid="stLogo"] {{
            height: 44px !important;
            max-height: 48px !important;
            width: auto !important;
            max-width: 100% !important;
            object-fit: contain;
        }}
        section[data-testid="stSidebar"] [data-testid="stSidebarHeader"] {{
            height: auto !important;
            min-height: 76px !important;
            padding: 0.85rem 0.85rem 0.9rem 1rem !important;
            gap: 0.5rem !important;
            align-items: center !important;
            border-bottom: 1px solid #33414E;
            margin-bottom: 0.65rem !important;
        }}
        /* Fix selectbox / multiselect text contrast inside dark sidebar */
        section[data-testid="stSidebar"] [data-baseweb="select"] > div {{
            background-color: #FFFFFF !important;
            color: {PALETTE["graphite"]} !important;
            border-color: #CBD5E1 !important;
        }}
        section[data-testid="stSidebar"] [data-baseweb="select"] span,
        section[data-testid="stSidebar"] [data-baseweb="select"] div,
        section[data-testid="stSidebar"] [data-baseweb="select"] input {{
            color: {PALETTE["graphite"]} !important;
        }}
        section[data-testid="stSidebar"] [data-baseweb="tag"] {{
            background-color: {PALETTE["forest_green"]} !important;
            color: #FFFFFF !important;
        }}
        section[data-testid="stSidebar"] [data-baseweb="tag"] span {{
            color: #FFFFFF !important;
        }}
        /* Forest Green buttons in sidebar (Reset button) */
        section[data-testid="stSidebar"] .stButton > button {{
            background-color: {PALETTE["forest_green"]} !important;
            color: #FFFFFF !important;
            border: 1px solid #1E8571 !important;
            border-radius: 8px !important;
            font-weight: 600 !important;
            width: 100%;
        }}
        section[data-testid="stSidebar"] .stButton > button:hover {{
            background-color: #125649 !important;
            border-color: {PALETTE["copper"]} !important;
        }}
        /* Hero Banner */
        .bap-hero {{
            position: relative;
            overflow: hidden;
            background: linear-gradient(120deg, {PALETTE["graphite"]} 0%, #1C4544 65%, {PALETTE["forest_green"]} 100%);
            color: {PALETTE["white"]};
            padding: 1.35rem 1.6rem;
            border-radius: 12px;
            border-left: 6px solid {PALETTE["copper"]};
            box-shadow: 0 4px 14px rgba(32, 42, 51, 0.12);
            margin-bottom: 1.1rem;
        }}
        .bap-hero-pill {{
            display: inline-block;
            background-color: rgba(196, 122, 68, 0.22);
            color: #F6C39A;
            border: 1px solid rgba(196, 122, 68, 0.55);
            font-size: 0.72rem;
            font-weight: 700;
            letter-spacing: 0.06em;
            text-transform: uppercase;
            padding: 0.2rem 0.6rem;
            border-radius: 999px;
            margin-bottom: 0.45rem;
        }}
        .bap-hero h1 {{
            margin: 0;
            font-size: 1.6rem;
            font-weight: 700;
            color: #FFFFFF !important;
            text-shadow: 0 1px 2px rgba(0, 0, 0, 0.25);
        }}
        .bap-hero p {{
            margin: 0.3rem 0 0 0;
            font-size: 0.92rem;
            color: #E2EAEF !important;
            max-width: 78%;
        }}
        .bap-hero-top {{
            display: flex;
            align-items: flex-start;
            justify-content: space-between;
            gap: 1rem;
        }}
        .bap-hero-update {{
            text-align: right;
            background-color: rgba(32, 42, 51, 0.65);
            border: 1px solid rgba(255, 255, 255, 0.22);
            border-radius: 8px;
            padding: 0.4rem 0.75rem;
            flex-shrink: 0;
            position: relative;
            z-index: 2;
        }}
        .bap-hero-update-lbl {{
            font-size: 0.68rem;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            color: #F6C39A !important;
            font-weight: 700;
        }}
        .bap-hero-update-val {{
            font-size: 0.82rem;
            color: #FFFFFF !important;
            font-weight: 600;
        }}
        .bap-source-panel {{
            background-color: rgba(255, 255, 255, 0.06);
            border: 1px solid #33414E;
            border-left: 3px solid {PALETTE["forest_green"]};
            border-radius: 8px;
            padding: 0.65rem 0.8rem;
            margin: 0.4rem 0 0.75rem 0;
            font-size: 0.79rem;
        }}
        .bap-hero-svg {{
            position: absolute;
            right: 1.2rem;
            bottom: -0.2rem;
            opacity: 0.16;
            pointer-events: none;
        }}
        /* KPI Cards */
        .bap-kpi-card {{
            background-color: {PALETTE["white"]};
            border: 1px solid {PALETTE["border"]};
            border-top: 3px solid {PALETTE["forest_green"]};
            border-radius: 10px;
            padding: 0.95rem 1.05rem;
            box-shadow: 0 1px 4px rgba(32, 42, 51, 0.05);
            min-height: 146px;
            height: 100%;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            margin-bottom: 0.7rem;
        }}
        .bap-kpi-card.accent-copper {{
            border-top-color: {PALETTE["copper"]};
        }}
        .bap-kpi-card.accent-blue {{
            border-top-color: {FUEL_COLORS["Petrol"]};
        }}
        .bap-kpi-top {{
            display: flex;
            align-items: flex-start;
            justify-content: space-between;
            gap: 0.5rem;
        }}
        .bap-kpi-label {{
            font-size: 0.75rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.03em;
            color: {PALETTE["slate_gray"]};
            min-height: 2.1em;
            line-height: 1.25;
        }}
        .bap-kpi-icon {{
            width: 34px;
            height: 34px;
            border-radius: 8px;
            display: flex;
            align-items: center;
            justify-content: center;
            flex-shrink: 0;
            background-color: #EBF4F1;
            color: {PALETTE["forest_green"]};
        }}
        .bap-kpi-icon.copper {{
            background-color: #FAF0E7;
            color: {PALETTE["copper"]};
        }}
        .bap-kpi-icon.blue {{
            background-color: #ECF3F9;
            color: {FUEL_COLORS["Petrol"]};
        }}
        .bap-kpi-value {{
            font-size: clamp(1.18rem, 1.45vw, 1.44rem);
            font-weight: 700;
            color: {PALETTE["graphite"]};
            line-height: 1.2;
            margin-top: 0.35rem;
            white-space: normal;
            word-break: break-word;
        }}
        .bap-kpi-sub {{
            font-size: 0.78rem;
            color: {PALETTE["slate_gray"]};
            margin-top: 0.35rem;
            min-height: 2.3em;
            line-height: 1.3;
        }}
        /* Section Containers & Insight Boxes */
        .bap-section-banner {{
            background-color: {PALETTE["white"]};
            border: 1px solid {PALETTE["border"]};
            border-left: 5px solid {PALETTE["forest_green"]};
            border-radius: 8px;
            padding: 0.65rem 1rem;
            margin: 0.8rem 0 0.8rem 0;
        }}
        .bap-section-banner.copper {{
            border-left-color: {PALETTE["copper"]};
        }}
        .bap-insight-grid {{
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 1rem;
            align-items: stretch;
            margin-bottom: 0.75rem;
        }}
        @media (max-width: 992px) {{
            .bap-insight-grid {{
                grid-template-columns: 1fr;
            }}
        }}
        .bap-insight-card {{
            background-color: {PALETTE["white"]};
            border: 1px solid {PALETTE["border"]};
            border-left: 4px solid {PALETTE["forest_green"]};
            border-radius: 8px;
            padding: 1rem 1.15rem;
            font-size: 0.87rem;
            color: {PALETTE["graphite"]};
            margin-bottom: 0;
            line-height: 1.55;
            height: 100%;
            display: flex;
            flex-direction: column;
            justify-content: flex-start;
            gap: 0.45rem;
            box-sizing: border-box;
        }}
        .bap-insight-title {{
            font-size: 0.94rem;
            font-weight: 700;
            color: {PALETTE["graphite"]};
            border-bottom: 1px solid {PALETTE["border"]};
            padding-bottom: 0.35rem;
            margin-bottom: 0.2rem;
        }}
        .bap-short-note {{
            font-size: 0.82rem;
            color: {PALETTE["slate_gray"]};
            padding: 0.55rem 0.85rem;
            background-color: {PALETTE["white"]};
            border-left: 3px solid {PALETTE["copper"]};
            border-radius: 6px;
            margin: 0.5rem 0 0.85rem 0;
            line-height: 1.5;
            white-space: normal;
            word-wrap: break-word;
            overflow: visible;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar_brand() -> None:
    """Render original BAP automotive SVG logo and subtitle in sidebar top-left."""
    st.sidebar.markdown(
        """
        <div style="display:flex; align-items:center; gap:0.7rem; padding:0.35rem 0 0.85rem 0; border-bottom:1px solid #33414E; margin-bottom:0.75rem;">
            <svg width="40" height="40" viewBox="0 0 44 44" fill="none" xmlns="http://www.w3.org/2000/svg" style="flex-shrink:0;">
                <rect x="2" y="2" width="40" height="40" rx="10" fill="#176B5B" stroke="#C47A44" stroke-width="2"/>
                <path d="M10 26L14 17H30L34 26" stroke="#F5F3EE" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>
                <path d="M8 26H36V30C36 31.1 35.1 32 34 32H10C8.9 32 8 31.1 8 30V26Z" fill="#202A33" stroke="#C47A44" stroke-width="1.6"/>
                <circle cx="14" cy="31" r="2.6" fill="#C47A44"/>
                <circle cx="30" cy="31" r="2.6" fill="#C47A44"/>
                <text x="22" y="14" text-anchor="middle" fill="#F5F3EE" font-size="7.5" font-weight="700" font-family="sans-serif">BAP</text>
            </svg>
            <div>
                <div style="font-size:1.0rem; font-weight:700; color:#FFFFFF; line-height:1.15;">BORNEO AUTO PRIMA</div>
                <div style="font-size:0.74rem; color:#C47A44; font-weight:600; margin-top:2px;">Business Intelligence &amp; Data Analytics</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar_source_panel(
    connected: bool,
    unit_count: int = 0,
    harga_count: int = 0,
    biaya_count: int = 0,
) -> None:
    """Render compact Sumber Data Aktif panel in the sidebar without exposing credentials."""
    if connected:
        badge = '<span style="color:#4ADE80; font-weight:700;">● Terhubung</span>'
        body = (
            f'<div style="color:#DCE5E9; margin-top:4px; line-height:1.45;">'
            f'<strong>Data Mart MySQL</strong><br>'
            f'• {unit_count:,} unit mobil<br>'
            f'• {harga_count:,} observasi harga BBM<br>'
            f'• {biaya_count:,} estimasi biaya penggunaan'
            f'</div>'
        )
    else:
        badge = '<span style="color:#FBBF24; font-weight:700;">▲ Gangguan Koneksi</span>'
        body = '<div style="color:#FDE68A; margin-top:4px;">Data Mart tidak dapat diakses saat ini.</div>'

    st.sidebar.markdown(
        f"""
        <div class="bap-source-panel">
            <div style="display:flex; justify-content:space-between; align-items:center;">
                <span style="font-weight:700; color:#FFFFFF;">Sumber Data Aktif</span>
                {badge}
            </div>
            {body}
            <div style="margin-top:6px; padding-top:5px; border-top:1px solid #33414E; color:#94A3B8; font-size:0.72rem; font-weight:600;">
                Dashboard BI v2.0
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.sidebar.caption("↕ Gulir sidebar ke bawah untuk melihat seluruh filter & tombol reset.")


def render_hero_banner(module_label: str, title: str, description: str) -> None:
    """Render consistent Graphite-to-Forest-Green hero banner with dynamic ETL update timestamp."""
    from dashboard.db_reader import get_last_etl_update

    upd = get_last_etl_update()
    st.markdown(
        f"""
        <div class="bap-hero">
            <div class="bap-hero-top">
                <div>
                    <div class="bap-hero-pill">{html.escape(module_label)}</div>
                    <h1>{html.escape(title)}</h1>
                    <p>{html.escape(description)}</p>
                </div>
                <div class="bap-hero-update">
                    <div class="bap-hero-update-lbl">{html.escape(upd["label"])}</div>
                    <div class="bap-hero-update-val">{html.escape(upd["timestamp"])}</div>
                </div>
            </div>
            <svg class="bap-hero-svg" width="210" height="90" viewBox="0 0 210 90" fill="none" xmlns="http://www.w3.org/2000/svg">
                <path d="M18 64L38 30C42 23 50 18 59 18H126C136 18 145 23 151 31L168 48L192 54C198 56 202 61 202 67V74H18V64Z" stroke="#FFFFFF" stroke-width="3" fill="rgba(255,255,255,0.08)"/>
                <circle cx="56" cy="74" r="13" fill="#202A33" stroke="#C47A44" stroke-width="3.5"/>
                <circle cx="158" cy="74" r="13" fill="#202A33" stroke="#C47A44" stroke-width="3.5"/>
                <line x1="6" y1="87" x2="204" y2="87" stroke="#C47A44" stroke-width="2" stroke-dasharray="8 6"/>
            </svg>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(
    label: str,
    value: str,
    subtitle: str,
    icon: str = "car",
    accent: str = "green",
) -> None:
    """Render a consistent KPI card with SVG icon, soft icon container, and business subtitle."""
    card_cls = " accent-copper" if accent == "copper" else (" accent-blue" if accent == "blue" else "")
    icon_cls = " copper" if accent == "copper" else (" blue" if accent == "blue" else "")
    svg = SVG_ICONS.get(icon, SVG_ICONS["car"])
    st.markdown(
        f"""
        <div class="bap-kpi-card{card_cls}">
            <div class="bap-kpi-top">
                <div class="bap-kpi-label">{html.escape(label)}</div>
                <div class="bap-kpi-icon{icon_cls}">{svg}</div>
            </div>
            <div class="bap-kpi-value">{html.escape(value)}</div>
            <div class="bap-kpi-sub">{html.escape(subtitle)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_section_banner(title: str, subtitle: str, accent: str = "green") -> None:
    """Render a clean section divider banner."""
    cls = " copper" if accent == "copper" else ""
    st.markdown(
        f"""
        <div class="bap-section-banner{cls}">
            <div style="font-size:1.05rem; font-weight:700; color:{PALETTE['graphite']};">{html.escape(title)}</div>
            <div style="font-size:0.83rem; color:{PALETTE['slate_gray']};">{html.escape(subtitle)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_insight_card(title: str, body_html: str) -> None:
    """Render structured insight & recommendation card with consistent styling."""
    st.markdown(
        f'<div class="bap-insight-card"><div class="bap-insight-title">{html.escape(title)}</div><div>{body_html}</div></div>',
        unsafe_allow_html=True,
    )


def render_insight_grid(cards: list[tuple[str, str]]) -> None:
    """Render multiple insight cards inside a CSS Grid with align-items: stretch for equal height."""
    items_html = "".join(
        f'<div class="bap-insight-card"><div class="bap-insight-title">{html.escape(title)}</div><div>{body_html}</div></div>'
        for title, body_html in cards
    )
    st.markdown(f'<div class="bap-insight-grid">{items_html}</div>', unsafe_allow_html=True)


def render_short_note(text: str) -> None:
    """Render concise analytical disclaimer note."""
    st.markdown(f'<div class="bap-short-note">{html.escape(text)}</div>', unsafe_allow_html=True)


def render_page_guides(kpi_rows: list[dict[str, str]], chart_guides: list[dict[str, str]]) -> None:
    """Render page-specific KPI definitions and chart reading guides at the bottom of a page."""
    st.markdown("---")
    c1, c2 = st.columns(2)
    with c1:
        with st.expander("Panduan & Definisi Indikator Kinerja (KPI)"):
            for item in kpi_rows:
                st.markdown(
                    f"**{item['nama']}** (`{item['satuan']}`)  \n"
                    f"- *Definisi:* {item['definisi']}  \n"
                    f"- *Rumus:* `{item['rumus']}`  \n"
                    f"- *Sumber:* `{item['sumber']}`  \n"
                    f"- *Interpretasi:* {item['interpretasi']}"
                )
    with c2:
        with st.expander("Cara Membaca Visualisasi"):
            for ch in chart_guides:
                st.markdown(
                    f"**{ch['judul']}**  \n"
                    f"- *Tampilan:* {ch['tampilan']}  \n"
                    f"- *Sumbu & Warna:* {ch['sumbu_warna']}  \n"
                    f"- *Hal yang Perlu Diperhatikan:* {ch['catatan']}"
                )
