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
from dashboard.components.filters import render_reset_button
from dashboard.components.kpi_cards import (
    render_hero_banner,
    render_insight_card,
    render_kpi_card,
    render_page_guides,
    render_section_banner,
    render_short_note,
)
from dashboard.db_reader import safe_load_all_marts

render_hero_banner(
    "Modul Analisis BBM",
    "Analisis Harga BBM & Estimasi Biaya Unit",
    "Perbandingan tren harga BBM lintas 25 negara (1924–2024) yang dipisahkan secara tegas dari estimasi biaya operasional BBM unit beracuan Indonesia.",
)

marts = safe_load_all_marts()
if marts is None:
    st.stop()

_, df_harga, df_biaya = marts

# --- Sidebar Filters with stable defaults & Reset callback ---
all_countries = sorted(df_harga["country"].unique().tolist())
default_primary = "Indonesia" if "Indonesia" in all_countries else all_countries[0]
default_comp = [c for c in ("Malaysia", "Singapore", "India") if c in all_countries and c != default_primary][:2]
min_h_yr = int(df_harga["tahun_harga"].min())
max_h_yr = int(df_harga["tahun_harga"].max())

use_years = sorted(df_biaya["tahun_pemakaian"].unique().tolist())
default_use_yr = 2024 if 2024 in use_years else use_years[-1]
biaya_brands = sorted(df_biaya["brand"].unique().tolist())
biaya_fuels = sorted(df_biaya["fuel_type"].unique().tolist())

bbm_defaults = {
    "bbm_primary_country": default_primary,
    "bbm_comp_countries": default_comp,
    "bbm_harga_yr_range": (2000, max_h_yr),
    "bbm_show_real": False,
    "bbm_use_year": default_use_yr,
    "bbm_biaya_brands": [],
    "bbm_biaya_fuels": biaya_fuels,
}
for k, v in bbm_defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v

st.sidebar.markdown("### A. Filter Harga BBM Historis")
primary_country = st.sidebar.selectbox("Negara Utama", options=all_countries, key="bbm_primary_country")
comp_options = [c for c in all_countries if c != primary_country]
st.session_state["bbm_comp_countries"] = [c for c in st.session_state["bbm_comp_countries"] if c in comp_options]
comp_countries = st.sidebar.multiselect("Negara Pembanding", options=comp_options, key="bbm_comp_countries")
harga_yr_range = st.sidebar.slider("Rentang Tahun Harga", min_value=min_h_yr, max_value=max_h_yr, key="bbm_harga_yr_range")
show_real_price = st.sidebar.checkbox("Gunakan Harga Riil (USD 2024)", key="bbm_show_real")

st.sidebar.markdown("---")
st.sidebar.markdown("### B. Filter Estimasi Biaya (Indonesia)")
sel_use_year = st.sidebar.selectbox("Tahun Pemakaian", options=use_years, key="bbm_use_year")
sel_biaya_brands = st.sidebar.multiselect("Merek Kendaraan", options=biaya_brands, key="bbm_biaya_brands")
sel_biaya_fuels = st.sidebar.multiselect("Jenis Bahan Bakar", options=biaya_fuels, key="bbm_biaya_fuels")

render_reset_button(bbm_defaults, key="reset_bbm_btn")

# =============================================================================
# BAGIAN A — ANALISIS HARGA BBM HISTORIS
# =============================================================================
render_section_banner(
    f"Bagian A — Analisis Harga BBM Historis ({primary_country}, {harga_yr_range[0]}–{harga_yr_range[1]})",
    "Menampilkan harga nominal, harga riil disesuaikan inflasi 2024, selisih solar vs bensin, indeks guncangan minyak, serta perbandingan seluruh 25 negara.",
)

selected_countries = [primary_country] + comp_countries
df_harga_f = df_harga[
    df_harga["country"].isin(selected_countries)
    & df_harga["tahun_harga"].between(harga_yr_range[0], harga_yr_range[1])
].copy()

df_primary_latest = df_harga[
    (df_harga["country"] == primary_country)
    & (df_harga["tahun_harga"] == harga_yr_range[1])
]

if df_primary_latest.empty:
    st.warning("Data harga BBM tidak tersedia untuk kombinasi negara dan tahun akhir terpilih.")
else:
    row_p = df_primary_latest.iloc[0]
    diff_val = float(row_p["selisih_harga_bbm_usd"])
    diff_note = "Solar lebih mahal dari bensin" if diff_val > 0 else "Solar lebih murah dari bensin"

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card("Harga Gasoline Nominal", f"${row_p['gasoline_usd_per_liter']:.4f} / L", f"Negara {primary_country} ({harga_yr_range[1]})", icon="fuel", accent="blue")
    with k2:
        render_kpi_card("Harga Diesel Nominal", f"${row_p['diesel_usd_per_liter']:.4f} / L", f"Negara {primary_country} ({harga_yr_range[1]})", icon="fuel")
    with k3:
        render_kpi_card("Selisih (Diesel - Bensin)", f"${diff_val:+.4f} / L", diff_note, icon="dollar", accent="copper")
    with k4:
        render_kpi_card("Oil Price Shock Index", f"{row_p['oil_price_shock_idx']:.2f}", f"Kategori bensin: {row_p['price_tier']}", icon="activity", accent="copper")

    r1, r2 = st.columns(2)
    with r1:
        render_kpi_card("Harga Riil Gasoline (USD 2024)", f"${row_p['gasoline_real_2024usd']:.4f} / L", f"Deflator inflasi 2024: {row_p['inflation_deflator_2024']:.4f}", icon="dollar", accent="blue")
    with r2:
        render_kpi_card("Harga Riil Diesel (USD 2024)", f"${row_p['diesel_real_2024usd']:.4f} / L", "Disesuaikan terhadap nilai mata uang 2024", icon="dollar")

c1, c2 = st.columns(2)
with c1:
    st.plotly_chart(chart_multi_country_fuel_trend(df_harga_f, show_real=show_real_price), width="stretch")
with c2:
    df_primary_series = df_harga_f[df_harga_f["country"] == primary_country]
    st.plotly_chart(chart_oil_shock_index(df_primary_series, country_name=primary_country), width="stretch")

# Direct 25-country comparison chart (NOT hidden in expander)
df_all_yr = df_harga[df_harga["tahun_harga"] == harga_yr_range[1]]
st.plotly_chart(chart_country_comparison(df_all_yr, year=harga_yr_range[1]), width="stretch")

# =============================================================================
# BAGIAN B — ESTIMASI BIAYA BBM KENDARAAN (ACUAN INDONESIA)
# =============================================================================
st.markdown("---")
render_section_banner(
    f"Bagian B — Estimasi Biaya BBM Kendaraan (Acuan Tetap: Indonesia, Tahun Pemakaian {sel_use_year})",
    "Filter negara pada Bagian A tidak mengubah estimasi di bawah ini; seluruh perhitungan menggunakan harga BBM Indonesia.",
    accent="copper",
)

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
    avg_km = f"${valid_cost['biaya_bbm_per_km_usd'].mean():.4f} / km" if not valid_cost.empty else "N/A"
    avg_yr = f"${valid_cost['estimasi_total_biaya_bbm_usd'].mean():,.2f} / thn" if not valid_cost.empty else "N/A"

    b1, b2, b3 = st.columns(3)
    with b1:
        render_kpi_card("Estimasi Biaya BBM/km", avg_km, "Rata-rata unit dengan data efisiensi tersedia", icon="gauge")
    with b2:
        render_kpi_card("Estimasi Biaya BBM Tahunan", avg_yr, "Menggunakan annualisasi odometer kendaraan", icon="dollar", accent="copper")
    with b3:
        render_kpi_card("Unit CNG (Tanpa Harga Sumber)", f"{cng_rows_yr:,} Unit", "Tercatat dengan biaya NULL pada tahun ini", icon="fuel", accent="blue")

    st.plotly_chart(chart_biaya_trend_indonesia(df_biaya_trend_f), width="stretch")

    if not valid_cost.empty:
        model_tbl = (
            valid_cost.groupby(["brand", "model", "fuel_type"], as_index=False)
            .agg(
                jumlah_kendaraan=("fact_unit_key", "nunique"),
                efisiensi_rata_rata=("mileage_kmpl", "mean"),
                biaya_per_km=("biaya_bbm_per_km_usd", "mean"),
                biaya_tahunan=("estimasi_total_biaya_bbm_usd", "mean"),
            )
            .sort_values("biaya_per_km", ascending=True)
            .rename(
                columns={
                    "brand": "Merek",
                    "model": "Model",
                    "fuel_type": "Jenis Bahan Bakar",
                    "jumlah_kendaraan": "Jumlah Kendaraan",
                    "efisiensi_rata_rata": "Efisiensi Rata-rata (km/L)",
                    "biaya_per_km": "Estimasi Biaya per km (USD)",
                    "biaya_tahunan": "Estimasi Biaya Tahunan (USD)",
                }
            )
        )
        st.markdown(f"**Perbandingan Model Berdasarkan Estimasi Biaya BBM/km (Indonesia, {sel_use_year})**")
        st.dataframe(
            model_tbl.head(25).style.format(
                {
                    "Jumlah Kendaraan": "{:,.0f}",
                    "Efisiensi Rata-rata (km/L)": "{:.2f}",
                    "Estimasi Biaya per km (USD)": "${:.4f}",
                    "Estimasi Biaya Tahunan (USD)": "${:,.2f}",
                }
            ),
            width="stretch",
            hide_index=True,
        )

render_short_note("Estimasi biaya menggunakan harga BBM Indonesia dan bukan biaya aktual operasional perusahaan.")

st.markdown("### Insight & Rekomendasi Manajerial")
if not df_primary_latest.empty and not df_biaya_yr_f.empty:
    valid_p = valid_cost[valid_cost["fuel_type"] == "Petrol"]["biaya_bbm_per_km_usd"].mean()
    valid_d = valid_cost[valid_cost["fuel_type"] == "Diesel"]["biaya_bbm_per_km_usd"].mean()
    p_txt = f"${valid_p:.4f}/km" if pd.notna(valid_p) else "N/A"
    d_txt = f"${valid_d:.4f}/km" if pd.notna(valid_d) else "N/A"
    render_insight_card(
        "Dinamika Harga BBM & Efisiensi Biaya per Kilometer",
        (
            f"<b>Apa yang terjadi:</b> Pada tahun {harga_yr_range[1]}, selisih harga Diesel - Gasoline di {primary_country} adalah ${diff_val:+.4f}/L, dan pada tahun pemakaian {sel_use_year} di Indonesia estimasi biaya/km rata-rata Petrol {p_txt} vs Diesel {d_txt}.<br>"
            f"<b>Bukti data:</b> Harga Gasoline Indonesia 2024 ($0.7660/L) berada di atas Diesel ($0.6249/L), sedangkan indeks guncangan minyak mencapai puncak 1.30 pada 2022 sebelum kembali ke 1.00.<br>"
            f"<b>Mengapa terjadi:</b> Perbedaan struktur harga bensin-solar Indonesia berinteraksi langsung dengan konsumsi km/L masing-masing unit.<br>"
            f"<b>Dampak:</b> Lonjakan indeks guncangan minyak langsung menaikkan biaya operasional tahunan unit berbahan bakar bensin yang kurang efisien.<br>"
            f"<b>Rekomendasi:</b> Gunakan tabel peringkat model hemat BBM/km untuk menonjolkan unit efisien dalam materi penawaran, dan pantau indeks guncangan minyak sebelum menambah stok bermesin besar."
        ),
    )

render_page_guides(
    kpi_rows=[
        {
            "nama": "Selisih Harga (Diesel - Bensin)",
            "satuan": "USD / Liter",
            "definisi": "Perbedaan harga nominal solar dikurangi bensin pada negara dan tahun terpilih.",
            "rumus": "diesel_usd_per_liter - gasoline_usd_per_liter",
            "sumber": "mart_db.vw_mart_harga_bbm",
            "interpretasi": "Nilai negatif berarti solar lebih murah daripada bensin; nilai positif berarti solar lebih mahal.",
        },
        {
            "nama": "Harga Riil (USD 2024)",
            "satuan": "USD 2024 / Liter",
            "definisi": "Harga BBM yang disesuaikan dengan faktor deflator inflasi ke nilai daya beli tahun 2024.",
            "rumus": "harga_nominal * inflation_deflator_2024",
            "sumber": "mart_db.vw_mart_harga_bbm",
            "interpretasi": "Memungkinkan perbandingan daya beli harga BBM secara adil lintas dekade.",
        },
        {
            "nama": "Estimasi Biaya BBM/km & Tahunan",
            "satuan": "USD/km & USD/thn",
            "definisi": "Estimasi biaya BBM berdasarkan harga Indonesia dan annualisasi odometer (mengabaikan NULL/CNG).",
            "rumus": "harga_bbm / mileage_kmpl  |  (kms_per_tahun / mileage_kmpl) * harga_bbm",
            "sumber": "mart_db.vw_mart_biaya_bbm_unit",
            "interpretasi": "Bukan biaya operasional aktual; nilai NULL tidak pernah diubah menjadi 0.",
        },
    ],
    chart_guides=[
        {
            "judul": "Tren Harga Bensin & Solar & Oil Shock Index",
            "tampilan": "Garis utuh menunjukkan Gasoline, garis putus-putus menunjukkan Diesel; garis Copper menunjukkan indeks guncangan minyak (baseline 1.0).",
            "sumbu_warna": "Sumbu X adalah tahun; sumbu Y adalah USD/L (atau indeks).",
            "catatan": "Centang 'Gunakan Harga Riil (USD 2024)' di sidebar untuk membandingkan harga bebas distorsi inflasi.",
        },
        {
            "judul": "Perbandingan Harga BBM Seluruh 25 Negara",
            "tampilan": "Batang horizontal terurut yang membandingkan harga Gasoline dan Diesel seluruh 25 negara pada tahun akhir terpilih.",
            "sumbu_warna": "Biru untuk Gasoline, Hijau untuk Diesel.",
            "catatan": "Membantu memposisikan tingkat harga BBM Indonesia dibanding negara lain di Asia maupun global.",
        },
        {
            "judul": "Tren Estimasi Biaya BBM/km Indonesia",
            "tampilan": "Pergerakan rata-rata biaya per km Petrol vs Diesel di Indonesia dari tahun ke tahun.",
            "sumbu_warna": "Hanya terpengaruh oleh filter Bagian B (Merek & Jenis Bahan Bakar), tidak terpengaruh filter negara Bagian A.",
            "catatan": "Unit CNG tidak memiliki garis biaya karena harga sumber tidak tersedia.",
        },
    ],
)
