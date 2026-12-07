"""Halaman 2 — Analisis Inventaris."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd
import plotly.express as px
import streamlit as st

from dashboard.components.charts import (
    _apply_layout,
    chart_engine_vs_mileage,
    chart_kms_per_year_hist,
    chart_top_brands,
    chart_top_models,
    chart_units_by_year,
)
from dashboard.components.filters import filter_inventaris_detail
from dashboard.components.kpi_cards import (
    PALETTE,
    render_hero_banner,
    render_insight_card,
    render_kpi_card,
    render_page_guides,
)
from dashboard.db_reader import safe_load_all_marts

render_hero_banner(
    "Modul Inventaris",
    "Analisis Inventaris Kendaraan",
    "Eksplorasi komposisi merek, tahun produksi, efisiensi mesin, jarak tempuh tahunan, serta profil kepemilikan dan asuransi.",
)

marts = safe_load_all_marts()
if marts is None:
    st.stop()

df_inv, _, _ = marts
df_f = filter_inventaris_detail(df_inv)

if df_f.empty:
    st.warning("Tidak ada unit kendaraan yang cocok dengan kombinasi filter sidebar. Gunakan 'Atur Ulang Filter'.")
    st.stop()

total_units = int(df_f["fact_unit_key"].nunique())
unique_brands = int(df_f["brand"].nunique())
avg_kms_yr = float(df_f["kms_per_tahun"].mean())

valid_mil = df_f["mileage_kmpl"].dropna()
avg_mil = f"{valid_mil.mean():.2f} km/L" if not valid_mil.empty else "N/A"

valid_eng = df_f["engine_cc"].dropna()
avg_eng = f"{valid_eng.mean():,.0f} cc" if not valid_eng.empty else "N/A"

first_owner_pct = float((df_f["ownership"] == "First Owner").mean() * 100)
active_ins_pct = float(df_f["insurance_validity"].isin(["Comprehensive", "Zero Dep"]).mean() * 100)

# Row 1: 4 Primary KPI Cards
c1, c2, c3, c4 = st.columns(4)
with c1:
    render_kpi_card("Total Record Kendaraan", f"{total_units:,}", "Jumlah unit sesuai kriteria filter", icon="car")
with c2:
    render_kpi_card("Jumlah Merek Unik", f"{unique_brands}", "Ragam merek kendaraan tersedia", icon="tag")
with c3:
    render_kpi_card("Rata-rata Jarak/Tahun", f"{avg_kms_yr:,.0f} km", "Estimasi intensitas pemakaian tahunan", icon="gauge")
with c4:
    render_kpi_card("Rata-rata Efisiensi", avg_mil, "Berdasarkan data efisiensi yang tersedia", icon="fuel", accent="blue")

# Row 2: 3 Supporting KPI Cards
s1, s2, s3 = st.columns(3)
with s1:
    render_kpi_card("Rata-rata Kapasitas Mesin", avg_eng, "Menggambarkan rata-rata kapasitas mesin tersedia", icon="activity", accent="copper")
with s2:
    render_kpi_card("Porsi Tangan Pertama", f"{first_owner_pct:.1f}%", "Proporsi unit dengan status First Owner", icon="tag")
with s3:
    render_kpi_card("Asuransi Comprehensive/Zero Dep", f"{active_ins_pct:.1f}%", "Unit dengan perlindungan asuransi utama", icon="shield")

# Pilihan Peringkat Inventaris di baris tersendiri agar kedua grafik di bawah sejajar
top_mode = st.radio(
    "Peringkat Inventaris",
    options=["Top 10 Merek", "Top 10 Model"],
    horizontal=True,
    key="inv_top_mode",
)

# 4 Visuals Utama (2x2 Grid)
r1c1, r1c2 = st.columns(2)
with r1c1:
    if top_mode == "Top 10 Model":
        st.plotly_chart(chart_top_models(df_f, top_n=10, height=395), width="stretch")
    else:
        st.plotly_chart(chart_top_brands(df_f, top_n=10, height=395), width="stretch")
with r1c2:
    st.plotly_chart(chart_units_by_year(df_f, stacked_by_fuel=True), width="stretch")

r2c1, r2c2 = st.columns(2)
with r2c1:
    st.plotly_chart(chart_engine_vs_mileage(df_f), width="stretch")
with r2c2:
    st.plotly_chart(chart_kms_per_year_hist(df_f), width="stretch")

# Visual tambahan pada expander
with st.expander("Detail Distribusi Transmisi, Kepemilikan, Asuransi, & Tabel Ringkasan Merek"):
    d1, d2, d3 = st.columns(3)
    with d1:
        t_df = df_f["transmission"].value_counts().reset_index()
        t_df.columns = ["Transmisi", "Jumlah"]
        fig_t = px.bar(t_df, x="Transmisi", y="Jumlah", color_discrete_sequence=[PALETTE["graphite"]], text="Jumlah")
        fig_t.update_traces(textposition="outside", cliponaxis=False)
        fig_t.update_yaxes(range=[0, int(t_df["Jumlah"].max()) * 1.18])
        st.plotly_chart(_apply_layout(fig_t, "Distribusi Transmisi", height=320), width="stretch")
    with d2:
        o_df = df_f["ownership"].value_counts().reset_index()
        o_df.columns = ["Kepemilikan", "Jumlah"]
        fig_o = px.bar(o_df, x="Kepemilikan", y="Jumlah", color_discrete_sequence=[PALETTE["forest_green"]], text="Jumlah")
        fig_o.update_traces(textposition="outside", cliponaxis=False)
        fig_o.update_yaxes(range=[0, int(o_df["Jumlah"].max()) * 1.18])
        st.plotly_chart(_apply_layout(fig_o, "Status Kepemilikan", height=320), width="stretch")
    with d3:
        i_df = df_f["insurance_validity"].value_counts().reset_index()
        i_df.columns = ["Asuransi", "Jumlah"]
        fig_i = px.bar(i_df, x="Asuransi", y="Jumlah", color_discrete_sequence=[PALETTE["copper"]], text="Jumlah")
        fig_i.update_traces(textposition="outside", cliponaxis=False)
        fig_i.update_yaxes(range=[0, int(i_df["Jumlah"].max()) * 1.18])
        st.plotly_chart(_apply_layout(fig_i, "Status Asuransi", height=320), width="stretch")

    brand_summary = (
        df_f.groupby("brand", as_index=False)
        .agg(
            jumlah_unit=("fact_unit_key", "nunique"),
            avg_usia=("usia_kendaraan", "mean"),
            avg_kms_tahun=("kms_per_tahun", "mean"),
            avg_mileage=("mileage_kmpl", "mean"),
            avg_engine=("engine_cc", "mean"),
        )
        .sort_values("jumlah_unit", ascending=False)
        .rename(
            columns={
                "brand": "Merek Kendaraan",
                "jumlah_unit": "Jumlah Unit",
                "avg_usia": "Rata-rata Usia (Tahun)",
                "avg_kms_tahun": "Rata-rata Jarak Tempuh/Tahun (km)",
                "avg_mileage": "Rata-rata Efisiensi (km/L)",
                "avg_engine": "Rata-rata Kapasitas Mesin (cc)",
            }
        )
    )
    st.markdown("**Ringkasan Statistik per Merek Kendaraan**")
    st.caption("↕↔ Gulir tabel secara vertikal atau horizontal untuk melihat seluruh merek dan kolom.")
    st.dataframe(
        brand_summary.style.format(
            {
                "Jumlah Unit": "{:,.0f}",
                "Rata-rata Usia (Tahun)": "{:.2f}",
                "Rata-rata Jarak Tempuh/Tahun (km)": "{:,.0f}",
                "Rata-rata Efisiensi (km/L)": "{:.2f}",
                "Rata-rata Kapasitas Mesin (cc)": "{:,.0f}",
            },
            na_rep="N/A",
        ),
        height=360,
        width="stretch",
        hide_index=True,
    )

top_brand = df_f["brand"].value_counts().index[0]
top_brand_cnt = int(df_f["brand"].value_counts().iloc[0])
st.markdown("### Insight & Rekomendasi Manajerial")
render_insight_card(
    "Profil Konsentrasi & Kualitas Teknis Inventaris",
    (
        f"<b>Apa yang terjadi:</b> Merek terbanyak pada filter aktif adalah <b>{top_brand}</b> ({top_brand_cnt:,} dari {total_units:,} unit), dengan {first_owner_pct:.1f}% berstatus tangan pertama.<br>"
        f"<b>Bukti data:</b> Rata-rata jarak tempuh tahunan {avg_kms_yr:,.0f} km/tahun, efisiensi {avg_mil}, dan kapasitas mesin {avg_eng}.<br>"
        f"<b>Mengapa terjadi:</b> Grafik sebar menunjukkan kecenderungan efisiensi konsumsi (km/L) menurun seiring meningkatnya kapasitas mesin (cc).<br>"
        f"<b>Dampak:</b> Unit berkapasitas mesin besar umumnya memiliki beban konsumsi BBM lebih tinggi bagi calon pembeli harian.<br>"
        f"<b>Rekomendasi:</b> Prioritaskan pengadaan unit First Owner dengan asuransi aktif, serta seimbangkan porsi merek dan kapasitas mesin agar stok tidak menumpuk pada satu segmen."
    ),
)

render_page_guides(
    kpi_rows=[
        {
            "nama": "Rata-rata Jarak Tempuh/Tahun",
            "satuan": "km / tahun",
            "definisi": "Estimasi annualisasi odometer kendaraan sejak tahun produksi hingga 2024.",
            "rumus": "AVG(kms_driven / GREATEST(2024 - manufacturing_year, 1))",
            "sumber": "mart_db.vw_mart_inventaris",
            "interpretasi": "Menunjukkan intensitas pemakaian rata-rata unit per tahun.",
        },
        {
            "nama": "Rata-rata Efisiensi & Kapasitas Mesin",
            "satuan": "km/L & cc",
            "definisi": "Rata-rata efisiensi bahan bakar dan kapasitas silinder mesin pada unit yang memiliki data valid.",
            "rumus": "AVG(mileage_kmpl) & AVG(engine_cc)",
            "sumber": "mart_db.vw_mart_inventaris",
            "interpretasi": "Nilai NULL diabaikan dari pembagi rata-rata (tidak dihitung sebagai 0).",
        },
    ],
    chart_guides=[
        {
            "judul": "Top 10 Merek / Model & Tahun Produksi per Bahan Bakar",
            "tampilan": "Peringkat 10 merek atau model terbanyak (dapat dipilih langsung) dan tumpukan tahun pembuatan berdasarkan jenis bahan bakar.",
            "sumbu_warna": "Warna membedakan Petrol (#3976A8), Diesel (#25856D), dan CNG (#8A929B).",
            "catatan": "Membantu melihat dominasi merek/model dan tahun produksi pada masing-masing tipe bahan bakar.",
        },
        {
            "judul": "Kapasitas Mesin vs Efisiensi & Histogram Jarak Tempuh",
            "tampilan": "Sebaran hubungan cc vs km/L serta distribusi intensitas pemakaian tahunan.",
            "sumbu_warna": "Titik pada scatter plot hanya menampilkan unit yang memiliki kedua nilai non-NULL.",
            "catatan": "Outlier jarak tempuh tinggi tetap ditampilkan agar kondisi ekstrem terlihat transparan.",
        },
    ],
)
