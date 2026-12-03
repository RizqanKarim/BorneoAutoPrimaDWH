"""Sidebar filter helpers for Borneo Auto Prima BI Dashboard."""

from __future__ import annotations

import pandas as pd
import streamlit as st


def filter_inventaris_executive(df_inv: pd.DataFrame) -> pd.DataFrame:
    """Sidebar filters for Page 1 (Executive Summary)."""
    st.sidebar.markdown("### Filter Ringkasan")
    min_yr = int(df_inv["manufacturing_year"].min())
    max_yr = int(df_inv["manufacturing_year"].max())
    yr_range = st.sidebar.slider(
        "Rentang Tahun Produksi",
        min_value=min_yr,
        max_value=max_yr,
        value=(min_yr, max_yr),
        key="exec_yr_range",
    )
    fuels = sorted(df_inv["fuel_type"].unique().tolist())
    sel_fuels = st.sidebar.multiselect(
        "Jenis Bahan Bakar",
        options=fuels,
        default=fuels,
        key="exec_fuels",
    )
    return df_inv[
        df_inv["manufacturing_year"].between(yr_range[0], yr_range[1])
        & df_inv["fuel_type"].isin(sel_fuels)
    ].copy()


def filter_inventaris_detail(df_inv: pd.DataFrame) -> pd.DataFrame:
    """Comprehensive sidebar filters for Page 2 (Inventory Analysis)."""
    st.sidebar.markdown("### Filter Inventaris")
    min_yr = int(df_inv["manufacturing_year"].min())
    max_yr = int(df_inv["manufacturing_year"].max())
    yr_range = st.sidebar.slider(
        "Rentang Tahun Produksi",
        min_value=min_yr,
        max_value=max_yr,
        value=(min_yr, max_yr),
        key="inv_yr_range",
    )
    brands = sorted(df_inv["brand"].unique().tolist())
    sel_brands = st.sidebar.multiselect("Merek (Brand)", options=brands, default=[], key="inv_brands")

    fuels = sorted(df_inv["fuel_type"].unique().tolist())
    sel_fuels = st.sidebar.multiselect("Jenis Bahan Bakar", options=fuels, default=fuels, key="inv_fuels")

    trans = sorted(df_inv["transmission"].unique().tolist())
    sel_trans = st.sidebar.multiselect("Transmisi", options=trans, default=trans, key="inv_trans")

    owners = sorted(df_inv["ownership"].unique().tolist())
    sel_owners = st.sidebar.multiselect("Kepemilikan", options=owners, default=owners, key="inv_owners")

    ins = sorted(df_inv["insurance_validity"].unique().tolist())
    sel_ins = st.sidebar.multiselect("Asuransi", options=ins, default=ins, key="inv_ins")

    seats = sorted(df_inv["seats"].unique().tolist())
    sel_seats = st.sidebar.multiselect("Jumlah Kursi", options=seats, default=seats, key="inv_seats")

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
