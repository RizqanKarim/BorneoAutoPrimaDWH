"""Halaman 2 — Analisis Inventaris."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from dashboard.components.charts import (
    _apply_layout,
    chart_engine_vs_mileage,
    chart_kms_per_year_hist,
    chart_top_brands,
    chart_units_by_year,
)
from dashboard.components.filters import filter_inventaris_detail
from dashboard.components.kpi_cards import (
    PALETTE,
    render_disclaimer,
    render_insight_box,
    render_kpi_card,
    render_page_header,
)
from dashboard.db_reader import safe_load_all_marts

render_page_header(
    "Analisis Inventaris Kendaraan",
    "Komposisi merek, tahun produksi, transmisi, kepemilikan, asuransi, jarak tempuh, dan kapasitas mesin.",
)

marts = safe_load_all_marts()
if marts is None:
    st.stop()

df_inv, _, _ = marts
df_f = filter_inventaris_detail(df_inv)

if df_f.empty:
    st.warning("Tidak ada unit kendaraan yang cocok dengan kombinasi filter sidebar. Silakan ubah filter.")
    st.stop()

total_units = int(df_f["fact_unit_key"].nunique())
unique_brands = int(df_f["brand"].nunique())
avg_kms_yr = float(df_f["kms_per_tahun"].mean())

valid_mil = df_f["mileage_kmpl"].dropna()
avg_mil = f"{valid_mil.mean():.2f} km/L" if not valid_mil.empty else "N/A"

valid_eng = df_f["engine_cc"].dropna()
avg_eng = f"{valid_eng.mean():,.0f} cc" if not valid_eng.empty else "N/A"

c1, c2, c3, c4, c5 = st.columns(5)
with c1:
    render_kpi_card("Total Record Unit", f"{total_units:,}", "Filter aktif")
with c2:
    render_kpi_card("Jumlah Merek Unik", f"{unique_brands}", "Brand tersedia")
with c3:
    render_kpi_card("Rata-rata Jarak/Thn", f"{avg_kms_yr:,.0f} km", "Annualisasi odometer")
with c4:
    render_kpi_card("Rata-rata Efisiensi", avg_mil, f"n={len(valid_mil):,} valid (non-NULL)", accent="copper")
with c5:
    render_kpi_card("Rata-rata Mesin", avg_eng, f"n={len(valid_eng):,} valid (non-NULL)", accent="copper")

render_disclaimer(
    "Nilai NULL pada engine_cc (102 unit pada total 1.106), mileage_kmpl (136 unit), dan torque_nm (629 unit) "
    "diabaikan dari perhitungan rata-rata dan tidak pernah diubah menjadi nol."
)

# 4 Visuals Utama (2x2 Grid)
r1c1, r1c2 = st.columns(2)
with r1c1:
    st.plotly_chart(chart_top_brands(df_f, top_n=10), width="stretch")
with r1c2:
    st.plotly_chart(chart_units_by_year(df_f, stacked_by_fuel=True), width="stretch")

r2c1, r2c2 = st.columns(2)
with r2c1:
    st.plotly_chart(chart_engine_vs_mileage(df_f), width="stretch")
with r2c2:
    st.plotly_chart(chart_kms_per_year_hist(df_f), width="stretch")

# Visual tambahan pada expander
with st.expander("Detail Distribusi Transmisi, Kepemilikan, Asuransi, & Tabel Merek"):
    d1, d2, d3 = st.columns(3)
    with d1:
        t_df = df_f["transmission"].value_counts().reset_index()
        t_df.columns = ["transmission", "jumlah"]
        fig_t = px.bar(t_df, x="transmission", y="jumlah", color_discrete_sequence=[PALETTE["graphite"]], text="jumlah")
        fig_t.update_traces(textposition="outside")
        st.plotly_chart(_apply_layout(fig_t, "Distribusi Transmisi", height=300), width="stretch")
    with d2:
        o_df = df_f["ownership"].value_counts().reset_index()
        o_df.columns = ["ownership", "jumlah"]
        fig_o = px.bar(o_df, x="ownership", y="jumlah", color_discrete_sequence=[PALETTE["forest_green"]], text="jumlah")
        fig_o.update_traces(textposition="outside")
        st.plotly_chart(_apply_layout(fig_o, "Status Kepemilikan", height=300), width="stretch")
    with d3:
        i_df = df_f["insurance_validity"].value_counts().reset_index()
        i_df.columns = ["insurance_validity", "jumlah"]
        fig_i = px.bar(i_df, x="insurance_validity", y="jumlah", color_discrete_sequence=[PALETTE["copper"]], text="jumlah")
        fig_i.update_traces(textposition="outside")
        st.plotly_chart(_apply_layout(fig_i, "Status Asuransi", height=300), width="stretch")

    brand_summary = (
        df_f.groupby("brand", as_index=False)
        .agg(
            total_unit=("fact_unit_key", "nunique"),
            avg_usia=("usia_kendaraan", "mean"),
            avg_kms_tahun=("kms_per_tahun", "mean"),
            avg_mileage=("mileage_kmpl", "mean"),
        )
        .sort_values("total_unit", ascending=False)
    )
    st.dataframe(brand_summary, width="stretch", hide_index=True)

top_brand = df_f["brand"].value_counts().index[0]
top_brand_cnt = int(df_f["brand"].value_counts().iloc[0])
render_insight_box(
    "Insight Inventaris (Apa → Mengapa → Dampak → Rekomendasi)",
    (
        f"<strong>Apa yang terjadi:</strong> Merek terbanyak pada filter aktif adalah <b>{top_brand}</b> ({top_brand_cnt:,} dari {total_units:,} unit), dengan rata-rata jarak tempuh tahunan {avg_kms_yr:,.0f} km/tahun.<br>"
        f"<strong>Mengapa terjadi:</strong> Konsentrasi tinggi pada merek populer dan variasi efisiensi antar kapasitas mesin (korelasi negatif antara <i>engine_cc</i> dan <i>mileage_kmpl</i>).<br>"
        f"<strong>Dampak:</strong> Ketergantungan berlebih pada satu segmen/merek dapat meningkatkan risiko penumpukan stok bila preferensi konsumen bergeser.<br>"
        f"<strong>Rekomendasi:</strong> Prioritaskan pengadaan unit tangan pertama (First Owner) dengan asuransi aktif serta jaga keseimbangan portofolio merek dan kapasitas mesin."
    ),
)
