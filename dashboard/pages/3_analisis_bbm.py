"""Halaman 3 — Analisis BBM (Harga Historis Global & Estimasi Biaya Unit Indonesia)."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from dashboard.components.charts import (
    chart_biaya_trend_indonesia,
    chart_country_comparison,
    chart_multi_country_fuel_trend,
    chart_oil_shock_index,
)
from dashboard.components.kpi_cards import (
    render_disclaimer,
    render_insight_box,
    render_kpi_card,
    render_page_header,
)
from dashboard.db_reader import safe_load_all_marts

render_page_header(
    "Analisis Harga BBM & Estimasi Biaya Unit",
    "Analisis harga BBM historis lintas negara (1924–2024) serta estimasi biaya BBM unit kendaraan dengan referensi Indonesia.",
)

marts = safe_load_all_marts()
if marts is None:
    st.stop()

_, df_harga, df_biaya = marts

# --- Sidebar Filters: Strictly separated between Historical Prices vs Indonesia Vehicle Costs ---
st.sidebar.markdown("### Filter Harga BBM Historis")
all_countries = sorted(df_harga["country"].unique().tolist())
primary_country = st.sidebar.selectbox(
    "Negara Utama (Default: Indonesia)",
    options=all_countries,
    index=all_countries.index("Indonesia") if "Indonesia" in all_countries else 0,
    key="bbm_primary_country",
)
comp_countries = st.sidebar.multiselect(
    "Negara Pembanding",
    options=[c for c in all_countries if c != primary_country],
    default=[c for c in ("Malaysia", "Singapore", "India", "United States") if c in all_countries and c != primary_country][:2],
    key="bbm_comp_countries",
)
min_h_yr = int(df_harga["tahun_harga"].min())
max_h_yr = int(df_harga["tahun_harga"].max())
harga_yr_range = st.sidebar.slider(
    "Rentang Tahun Harga",
    min_value=min_h_yr,
    max_value=max_h_yr,
    value=(2000, max_h_yr),
    key="bbm_harga_yr_range",
)
show_real_price = st.sidebar.checkbox("Tampilkan Harga Riil (USD 2024)", value=False, key="bbm_show_real")

st.sidebar.markdown("---")
st.sidebar.markdown("### Filter Estimasi Biaya Unit (Acuan: Indonesia)")
use_years = sorted(df_biaya["tahun_pemakaian"].unique().tolist())
sel_use_year = st.sidebar.selectbox(
    "Tahun Pemakaian (KPI & Tabel Model)",
    options=use_years,
    index=len(use_years) - 1,
    key="bbm_use_year",
)
biaya_brands = sorted(df_biaya["brand"].unique().tolist())
sel_biaya_brands = st.sidebar.multiselect("Merek Kendaraan", options=biaya_brands, default=[], key="bbm_biaya_brands")
biaya_fuels = sorted(df_biaya["fuel_type"].unique().tolist())
sel_biaya_fuels = st.sidebar.multiselect("Jenis Bahan Bakar", options=biaya_fuels, default=biaya_fuels, key="bbm_biaya_fuels")

# --- Section 1: Historical Fuel Price Analysis ---
selected_countries = [primary_country] + comp_countries
df_harga_f = df_harga[
    df_harga["country"].isin(selected_countries)
    & df_harga["tahun_harga"].between(harga_yr_range[0], harga_yr_range[1])
].copy()

df_primary_latest = df_harga[
    (df_harga["country"] == primary_country)
    & (df_harga["tahun_harga"] == harga_yr_range[1])
]

st.subheader(f"1. Analisis Harga BBM Historis — Fokus: {primary_country} (Tahun {harga_yr_range[1]})")
if df_primary_latest.empty:
    st.warning("Data harga BBM tidak tersedia untuk kombinasi negara dan tahun terpilih.")
else:
    row_p = df_primary_latest.iloc[0]
    k1, k2, k3, k4, k5 = st.columns(5)
    with k1:
        render_kpi_card("Gasoline Nominal", f"${row_p['gasoline_usd_per_liter']:.4f}/L", f"Riil 2024: ${row_p['gasoline_real_2024usd']:.4f}/L")
    with k2:
        render_kpi_card("Diesel Nominal", f"${row_p['diesel_usd_per_liter']:.4f}/L", f"Riil 2024: ${row_p['diesel_real_2024usd']:.4f}/L")
    with k3:
        diff_val = float(row_p["selisih_harga_bbm_usd"])
        diff_note = "Solar > Bensin" if diff_val > 0 else "Solar < Bensin"
        render_kpi_card("Selisih (Diesel - Bensin)", f"${diff_val:+.4f}/L", diff_note, accent="copper")
    with k4:
        render_kpi_card("Oil Shock Index", f"{row_p['oil_price_shock_idx']:.2f}", f"Tier: {row_p['price_tier']}", accent="copper")
    with k5:
        render_kpi_card("Deflator Inflasi 2024", f"{row_p['inflation_deflator_2024']:.4f}", f"Tahun {harga_yr_range[1]}")

c1, c2 = st.columns(2)
with c1:
    st.plotly_chart(chart_multi_country_fuel_trend(df_harga_f, show_real=show_real_price), width="stretch")
with c2:
    df_primary_series = df_harga_f[df_harga_f["country"] == primary_country]
    st.plotly_chart(chart_oil_shock_index(df_primary_series), width="stretch")

with st.expander(f"Perbandingan Harga BBM Seluruh 25 Negara (Tahun {harga_yr_range[1]})"):
    df_all_yr = df_harga[df_harga["tahun_harga"] == harga_yr_range[1]]
    st.plotly_chart(chart_country_comparison(df_all_yr, year=harga_yr_range[1]), width="stretch")

# --- Section 2: Indonesia Vehicle Fuel Cost Estimation (Independent of Historical Country Filter) ---
st.markdown("---")
st.subheader(f"2. Estimasi Biaya BBM Kendaraan — Acuan Tetap: Indonesia (Tahun Pemakaian {sel_use_year})")

mask_b = df_biaya["fuel_type"].isin(sel_biaya_fuels)
if sel_biaya_brands:
    mask_b = mask_b & df_biaya["brand"].isin(sel_biaya_brands)
df_biaya_trend_f = df_biaya[mask_b].copy()
df_biaya_yr_f = df_biaya_trend_f[df_biaya_trend_f["tahun_pemakaian"] == sel_use_year].copy()

if df_biaya_yr_f.empty:
    st.warning("Tidak ada data estimasi biaya BBM untuk filter kendaraan dan tahun pemakaian terpilih.")
else:
    valid_cost = df_biaya_yr_f[df_biaya_yr_f["biaya_bbm_per_km_usd"].notna()]
    cng_rows_yr = int((df_biaya_yr_f["fuel_type"] == "CNG").sum())
    avg_km = f"${valid_cost['biaya_bbm_per_km_usd'].mean():.4f}/km" if not valid_cost.empty else "N/A"
    avg_yr = f"${valid_cost['estimasi_total_biaya_bbm_usd'].mean():,.2f}/thn" if not valid_cost.empty else "N/A"

    b1, b2, b3, b4 = st.columns(4)
    with b1:
        render_kpi_card("Est. Biaya/km (Non-NULL)", avg_km, f"n={len(valid_cost):,} unit valid")
    with b2:
        render_kpi_card("Est. Biaya Tahunan", avg_yr, f"Annualisasi odometer (n={len(valid_cost):,})")
    with b3:
        render_kpi_card("Total Baris Tahun Ini", f"{len(df_biaya_yr_f):,}", f"Acuan: Indonesia ({sel_use_year})", accent="copper")
    with b4:
        render_kpi_card("Unit CNG (Biaya NULL)", f"{cng_rows_yr:,}", "Tidak ada harga CNG di sumber", accent="copper")

    render_disclaimer(
        "Filter negara pada bagian Harga Historis tidak memengaruhi estimasi biaya kendaraan di bawah ini (tetap mengacu ke Indonesia). "
        "Seluruh nilai biaya merupakan estimasi analitis berbasis annualisasi odometer (kms_per_tahun), bukan pengeluaran aktual. "
        "Unit CNG dan unit dengan mileage_kmpl NULL tetap tercatat dengan nilai biaya NULL (tidak diubah menjadi 0)."
    )

    st.plotly_chart(chart_biaya_trend_indonesia(df_biaya_trend_f), width="stretch")

    if not valid_cost.empty:
        model_tbl = (
            valid_cost.groupby(["brand", "model", "fuel_type"], as_index=False)
            .agg(
                jumlah_unit=("fact_unit_key", "nunique"),
                avg_mileage_kmpl=("mileage_kmpl", "mean"),
                avg_biaya_per_km_usd=("biaya_bbm_per_km_usd", "mean"),
                avg_biaya_tahunan_usd=("estimasi_total_biaya_bbm_usd", "mean"),
            )
            .sort_values("avg_biaya_per_km_usd", ascending=True)
        )
        st.markdown(f"**Perbandingan Model Berdasarkan Estimasi Biaya BBM/km (Indonesia, {sel_use_year})**")
        st.dataframe(model_tbl.head(25), width="stretch", hide_index=True)

render_insight_box(
    "Insight Analisis BBM (Apa → Mengapa → Dampak → Rekomendasi)",
    (
        "<strong>Apa yang terjadi:</strong> Di Indonesia, harga solar konsisten lebih rendah daripada bensin (selisih negatif pada 2020–2024), sehingga estimasi biaya BBM per kilometer unit Diesel lebih rendah daripada Petrol.<br>"
        "<strong>Mengapa terjadi:</strong> Perbedaan harga per liter Indonesia ditambah tingkat konsumsi bahan bakar (<i>mileage_kmpl</i>) kendaraan menentukan efisiensi biaya per km.<br>"
        "<strong>Dampak:</strong> Bagi pembeli dengan jarak tempuh tahunan tinggi, unit Diesel berpotensi lebih hemat per kilometer, meski total biaya tahunan tetap bergantung pada intensitas pemakaian.<br>"
        "<strong>Rekomendasi:</strong> Kelompokkan rekomendasi stok berdasarkan profil jarak tempuh calon pembeli dan pantau <i>oil_price_shock_idx</i> untuk mengantisipasi lonjakan harga BBM."
    ),
)
