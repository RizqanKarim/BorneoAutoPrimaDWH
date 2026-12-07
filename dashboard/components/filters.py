"""Sidebar filter helpers and reset callbacks for Borneo Auto Prima BI Dashboard."""

from __future__ import annotations

from typing import Any
import pandas as pd
import streamlit as st


def _reset_session_keys(defaults: dict[str, Any]) -> None:
    """Reset specified widget session_state keys safely inside an on_click callback."""
    for key, val in defaults.items():
        st.session_state[key] = val


def render_reset_button(defaults: dict[str, Any], key: str) -> None:
    """Render Forest Green reset button at the bottom of the sidebar."""
    st.sidebar.markdown("---")
    st.sidebar.button(
        "↺ Atur Ulang Filter",
        key=key,
        on_click=_reset_session_keys,
        args=(defaults,),
    )


def filter_inventaris_executive(df_inv: pd.DataFrame) -> pd.DataFrame:
    """Sidebar filters for Page 1 (Executive Summary) with working reset."""
    st.sidebar.markdown("### Filter Ringkasan")
    st.sidebar.caption("Saring ringkasan eksekutif berdasarkan tahun produksi dan bahan bakar.")
    min_yr = int(df_inv["manufacturing_year"].min())
    max_yr = int(df_inv["manufacturing_year"].max())
    fuels = sorted(df_inv["fuel_type"].unique().tolist())

    defaults = {
        "exec_yr_range": (min_yr, max_yr),
        "exec_fuels": fuels,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

    yr_range = st.sidebar.slider(
        "Rentang Tahun Produksi",
        min_value=min_yr,
        max_value=max_yr,
        key="exec_yr_range",
    )
    sel_fuels = st.sidebar.multiselect(
        "Jenis Bahan Bakar",
        options=fuels,
        key="exec_fuels",
    )

    render_reset_button(defaults, key="reset_exec_btn")

    return df_inv[
        df_inv["manufacturing_year"].between(yr_range[0], yr_range[1])
        & df_inv["fuel_type"].isin(sel_fuels)
    ].copy()


def filter_inventaris_detail(df_inv: pd.DataFrame) -> pd.DataFrame:
    """Sidebar filters for Page 2 (Inventory Analysis) grouped cleanly with working reset."""
    st.sidebar.markdown("### Filter Inventaris")
    st.sidebar.caption("Gunakan filter utama atau buka spesifikasi lanjutan.")
    min_yr = int(df_inv["manufacturing_year"].min())
    max_yr = int(df_inv["manufacturing_year"].max())
    brands = sorted(df_inv["brand"].unique().tolist())
    fuels = sorted(df_inv["fuel_type"].unique().tolist())
    trans = sorted(df_inv["transmission"].unique().tolist())
    owners = sorted(df_inv["ownership"].unique().tolist())
    ins = sorted(df_inv["insurance_validity"].unique().tolist())
    seats = sorted(df_inv["seats"].unique().tolist())

    defaults = {
        "inv_yr_range": (min_yr, max_yr),
        "inv_brands": [],
        "inv_fuels": fuels,
        "inv_trans": trans,
        "inv_owners": owners,
        "inv_ins": ins,
        "inv_seats": seats,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

    st.sidebar.markdown("**Filter Utama**")
    yr_range = st.sidebar.slider("Rentang Tahun Produksi", min_value=min_yr, max_value=max_yr, key="inv_yr_range")
    sel_brands = st.sidebar.multiselect("Merek (Brand)", options=brands, key="inv_brands")
    sel_fuels = st.sidebar.multiselect("Jenis Bahan Bakar", options=fuels, key="inv_fuels")

    with st.sidebar.expander("Filter Spesifikasi & Status", expanded=False):
        sel_trans = st.multiselect("Transmisi", options=trans, key="inv_trans")
        sel_owners = st.multiselect("Kepemilikan", options=owners, key="inv_owners")
        sel_ins = st.multiselect("Asuransi", options=ins, key="inv_ins")
        sel_seats = st.multiselect("Jumlah Kursi", options=seats, key="inv_seats")

    render_reset_button(defaults, key="reset_inv_btn")

    mask = (
        df_inv["manufacturing_year"].between(yr_range[0], yr_range[1])
        & df_inv["fuel_type"].isin(sel_fuels)
        & df_inv["transmission"].isin(sel_trans)
        & df_inv["ownership"].isin(sel_owners)
        & df_inv["insurance_validity"].isin(sel_ins)
        & df_inv["seats"].isin(sel_seats)
    )
    if sel_brands:
        mask = mask & df_inv["brand"].isin(sel_brands)
    return df_inv[mask].copy()
