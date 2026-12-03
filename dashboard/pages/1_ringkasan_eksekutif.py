"""Halaman 1 — Ringkasan Eksekutif."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from dashboard.components.charts import (
    chart_cost_per_km_summary,
    chart_fuel_donut,
    chart_indonesia_fuel_trend,
    chart_units_by_year,
)
from dashboard.components.filters import filter_inventaris_executive
from dashboard.components.kpi_cards import (
    render_disclaimer,
    render_insight_box,
    render_kpi_card,
    render_page_header,
)
from dashboard.db_reader import safe_load_all_marts

render_page_header(
    "Ringkasan Eksekutif — Borneo Auto Prima",
    "Gambaran menyeluruh profil kendaraan dataset, tren harga BBM Indonesia, dan estimasi biaya BBM/km.",
)

marts = safe_load_all_marts()
if marts is None:
    st.stop()

df_inv, df_harga, df_biaya = marts
df_f = filter_inventaris_executive(df_inv)

if df_f.empty:
    st.warning("Tidak ada data kendaraan yang cocok dengan filter saat ini. Silakan perluas filter di sidebar.")
    st.stop()

# Filter Indonesia fuel prices & 2024 vehicle cost matching filtered units
df_harga_idn = df_harga[(df_harga["country"] == "Indonesia") & (df_harga["tahun_harga"] >= 2008)]
idn_2024 = df_harga_idn[df_harga_idn["tahun_harga"] == 2024]
gas_2024 = float(idn_2024["gasoline_usd_per_liter"].iloc[0]) if not idn_2024.empty else None
dsl_2024 = float(idn_2024["diesel_usd_per_liter"].iloc[0]) if not idn_2024.empty else None

unit_keys = set(df_f["fact_unit_key"].tolist())
df_biaya_2024 = df_biaya[
    (df_biaya["tahun_pemakaian"] == 2024) & (df_biaya["fact_unit_key"].isin(unit_keys))
]

total_units = int(df_f["fact_unit_key"].nunique())
fuel_counts = df_f["fuel_type"].value_counts()
pct_petrol = fuel_counts.get("Petrol", 0) / total_units * 100
pct_diesel = fuel_counts.get("Diesel", 0) / total_units * 100
pct_cng = fuel_counts.get("CNG", 0) / total_units * 100
avg_age = float(df_f["usia_kendaraan"].mean())

valid_biaya_24 = df_biaya_2024[df_biaya_2024["biaya_bbm_per_km_usd"].notna()]
petrol_km = valid_biaya_24[valid_biaya_24["fuel_type"] == "Petrol"]["biaya_bbm_per_km_usd"].mean()
diesel_km = valid_biaya_24[valid_biaya_24["fuel_type"] == "Diesel"]["biaya_bbm_per_km_usd"].mean()

# 5 KPI Cards
c1, c2, c3, c4, c5 = st.columns(5)
with c1:
    render_kpi_card("Total Record Unit", f"{total_units:,}", "Representatif non-duplikat")
with c2:
    render_kpi_card(
        "Komposisi BBM",
        f"{pct_petrol:.1f}% / {pct_diesel:.1f}%",
        f"Petrol / Diesel (CNG: {pct_cng:.1f}%)",
    )
with c3:
    render_kpi_card("Rata-rata Usia", f"{avg_age:.2f} thn", "Acuan tahun 2024")
with c4:
    price_str = f"${gas_2024:.3f} / ${dsl_2024:.3f}" if (gas_2024 and dsl_2024) else "N/A"
    render_kpi_card("BBM Indonesia 2024", price_str, "Gasoline / Diesel (USD/L)", accent="copper")
with c5:
    p_str = f"${petrol_km:.4f}" if pd.notna(petrol_km) else "N/A"
    d_str = f"${diesel_km:.4f}" if pd.notna(diesel_km) else "N/A"
    render_kpi_card(
        "Est. Biaya/km (2024)",
        f"{p_str} | {d_str}",
        f"Petrol | Diesel (n={len(valid_biaya_24)} valid)",
        accent="copper",
    )

render_disclaimer(
    "Dataset kendaraan berasal dari sumber terbuka eksternal (karakteristik pasar India), bukan catatan stok aktual Borneo Auto Prima. "
    "Estimasi biaya BBM dihitung menggunakan harga BBM Indonesia dan annualisasi odometer. Unit CNG tidak memiliki harga BBM di sumber (bernilai NULL/N/A, bukan 0)."
)

# 4 Visuals (2x2 Grid)
r1c1, r1c2 = st.columns(2)
with r1c1:
    st.plotly_chart(chart_fuel_donut(df_f), width="stretch")
with r1c2:
    st.plotly_chart(chart_units_by_year(df_f, stacked_by_fuel=False), width="stretch")

r2c1, r2c2 = st.columns(2)
with r2c1:
    st.plotly_chart(chart_indonesia_fuel_trend(df_harga_idn), width="stretch")
with r2c2:
    if valid_biaya_24.empty:
        st.info("Tidak ada unit dengan nilai efisiensi konsumsi valid (non-NULL) untuk menghitung estimasi biaya BBM/km pada filter ini.")
    else:
        st.plotly_chart(chart_cost_per_km_summary(df_biaya_2024), width="stretch")

render_insight_box(
    "Ringkasan Analitis (Apa → Mengapa → Dampak → Rekomendasi)",
    (
        f"<strong>Apa yang terjadi:</strong> Dari {total_units:,} unit terfilter, komposisi didominasi Petrol ({pct_petrol:.1f}%) dan Diesel ({pct_diesel:.1f}%), dengan rata-rata usia {avg_age:.2f} tahun. "
        f"Pada tahun 2024 di Indonesia, harga diesel ($0.6249/L) lebih rendah daripada bensin ($0.7660/L).<br>"
        f"<strong>Mengapa terjadi:</strong> Struktur pasar dataset sumber didominasi kendaraan bensin kompak, sedangkan di Indonesia harga solar berada di bawah bensin.<br>"
        f"<strong>Dampak:</strong> Estimasi biaya BBM/km rata-rata unit Diesel lebih rendah daripada Petrol pada harga BBM Indonesia 2024.<br>"
        f"<strong>Rekomendasi:</strong> Gunakan metrik biaya/km sebagai bahan edukasi efisiensi kepada calon pembeli, sambil tetap mempertimbangkan tahun produksi dan jarak tempuh tahunan unit sebelum pengadaan."
    ),
)
