"""Halaman 4 — Kualitas Data & Cakupan Data Mart (SELECT-only via streamlit_reader)."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd
import plotly.express as px
import streamlit as st

from dashboard.components.charts import _apply_layout
from dashboard.components.kpi_cards import (
    PALETTE,
    render_hero_banner,
    render_insight_card,
    render_kpi_card,
    render_page_guides,
)
from dashboard.db_reader import safe_load_all_marts

render_hero_banner(
    "Modul Kualitas Data",
    "Kualitas Data & Cakupan Data Mart",
    "Transparansi kelengkapan atribut, penanganan nilai NULL, distribusi flag kualitas data, dan cakupan periode ketiga view Data Mart.",
)

marts = safe_load_all_marts()
if marts is None:
    st.stop()

df_inv, df_harga, df_biaya = marts

total_inv = int(len(df_inv))
total_harga = int(len(df_harga))
total_biaya = int(len(df_biaya))
total_countries = int(df_harga["country"].nunique())
yr_min = int(df_harga["tahun_harga"].min())
yr_max = int(df_harga["tahun_harga"].max())

null_eng = int(df_inv["engine_cc"].isna().sum())
null_mil = int(df_inv["mileage_kmpl"].isna().sum())
null_trq = int(df_inv["torque_nm"].isna().sum())

cng_biaya_null = int((df_biaya["fuel_type"] == "CNG").sum())
total_biaya_null = int(df_biaya["biaya_bbm_per_km_usd"].isna().sum())
mileage_biaya_null = total_biaya_null - cng_biaya_null

# Row 1: 4 Primary KPIs
c1, c2, c3, c4 = st.columns(4)
with c1:
    render_kpi_card("Record Inventaris", f"{total_inv:,}", "Baris pada vw_mart_inventaris", icon="car")
with c2:
    render_kpi_card("Record Harga BBM", f"{total_harga:,}", "Baris pada vw_mart_harga_bbm", icon="fuel", accent="blue")
with c3:
    render_kpi_card("Record Estimasi Biaya", f"{total_biaya:,}", "Baris tahunan pada vw_mart_biaya_bbm_unit", icon="dollar", accent="copper")
with c4:
    render_kpi_card("Cakupan Negara & Tahun", f"{total_countries} Negara", f"Periode harga BBM {yr_min}–{yr_max}", icon="globe")

# Row 2: 4 Data Quality NULL KPIs
q1, q2, q3, q4 = st.columns(4)
with q1:
    render_kpi_card("Engine Capacity NULL", f"{null_eng:,} Unit", "Anomali/pergeseran disaring ke NULL", icon="activity", accent="copper")
with q2:
    render_kpi_card("Efisiensi (km/L) NULL", f"{null_mil:,} Unit", "Anomali/kosong sumber disaring ke NULL", icon="gauge", accent="copper")
with q3:
    render_kpi_card("Torque (Nm) NULL", f"{null_trq:,} Unit", "Artefak skala/RPM disaring ke NULL", icon="activity", accent="copper")
with q4:
    render_kpi_card("Biaya BBM NULL", f"{total_biaya_null:,} Baris", f"CNG: {cng_biaya_null} | Mileage NULL: {mileage_biaya_null}", icon="shield", accent="blue")

# Visual 1 & 2: Kelengkapan Atribut Kendaraan + Distribusi dq_flag
v1, v2 = st.columns(2)
with v1:
    attr_cols = [
        ("car_name_clean", "Nama Kendaraan"),
        ("brand", "Merek"),
        ("fuel_type", "Jenis Bahan Bakar"),
        ("transmission", "Transmisi"),
        ("kms_driven", "Jarak Tempuh"),
        ("engine_cc", "Kapasitas Mesin"),
        ("mileage_kmpl", "Efisiensi (km/L)"),
        ("torque_nm", "Torsi (Nm)"),
    ]
    comp_rows = []
    for col, label in attr_cols:
        non_null_cnt = int(df_inv[col].notna().sum())
        null_cnt = int(df_inv[col].isna().sum())
        comp_rows.append({"Atribut": label, "Status": "Tersedia", "Jumlah": non_null_cnt})
        comp_rows.append({"Atribut": label, "Status": "NULL", "Jumlah": null_cnt})
    df_comp = pd.DataFrame(comp_rows)
    fig_comp = px.bar(
        df_comp,
        x="Jumlah",
        y="Atribut",
        color="Status",
        orientation="h",
        barmode="stack",
        color_discrete_map={"Tersedia": PALETTE["forest_green"], "NULL": PALETTE["copper"]},
    )
    st.plotly_chart(
        _apply_layout(fig_comp, "Kelengkapan Atribut Inventaris (Tersedia vs NULL)", height=390, margin={"l": 140, "r": 30, "t": 55, "b": 50}),
        width="stretch",
    )

with v2:
    dq_df = df_inv["dq_flag"].value_counts().reset_index()
    dq_df.columns = ["Flag Kualitas", "Jumlah Unit"]
    fig_dq = px.bar(
        dq_df.sort_values("Jumlah Unit", ascending=True),
        x="Jumlah Unit",
        y="Flag Kualitas",
        orientation="h",
        text="Jumlah Unit",
        color_discrete_sequence=[PALETTE["graphite"]],
    )
    fig_dq.update_traces(textposition="outside", cliponaxis=False)
    fig_dq.update_xaxes(range=[0, int(dq_df["Jumlah Unit"].max()) * 1.18])
    st.plotly_chart(
        _apply_layout(fig_dq, "Distribusi Flag Kualitas Data (dq_flag)", height=390, margin={"l": 195, "r": 45, "t": 55, "b": 50}),
        width="stretch",
    )

# Visual 3 & 4: Ketersediaan Estimasi Biaya BBM + Cakupan Harga BBM
v3, v4 = st.columns(2)
with v3:
    valid_biaya_cnt = total_biaya - total_biaya_null
    avail_df = pd.DataFrame(
        [
            {"Kategori": "Tersedia (Petrol & Diesel)", "Jumlah Baris": valid_biaya_cnt},
            {"Kategori": "NULL (Mileage NULL)", "Jumlah Baris": mileage_biaya_null},
            {"Kategori": "NULL (CNG Tanpa Harga)", "Jumlah Baris": cng_biaya_null},
        ]
    )
    fig_av = px.bar(
        avail_df,
        x="Kategori",
        y="Jumlah Baris",
        text="Jumlah Baris",
        color="Kategori",
        color_discrete_sequence=[PALETTE["forest_green"], PALETTE["copper"], "#8A929B"],
    )
    fig_av.update_traces(width=0.48, textposition="outside", cliponaxis=False)
    fig_av.update_layout(showlegend=False)
    fig_av.update_yaxes(range=[0, int(avail_df["Jumlah Baris"].max()) * 1.18])
    st.plotly_chart(
        _apply_layout(
            fig_av,
            "Ketersediaan Estimasi Biaya BBM (7.381 Baris)",
            height=380,
            margin={"l": 55, "r": 25, "t": 55, "b": 60},
        ),
        width="stretch",
    )

with v4:
    cov_df = (
        df_harga.groupby("country", as_index=False)
        .agg(
            tahun_awal=("tahun_harga", "min"),
            tahun_akhir=("tahun_harga", "max"),
            jumlah_tahun=("tahun_harga", "nunique"),
        )
        .rename(
            columns={
                "country": "Negara",
                "tahun_awal": "Tahun Awal",
                "tahun_akhir": "Tahun Akhir",
                "jumlah_tahun": "Jumlah Tahun",
            }
        )
    )
    st.markdown("**Cakupan Negara & Periode Harga BBM (25 Negara)**")
    st.dataframe(cov_df, height=340, width="stretch", hide_index=True)

with st.expander("Tentang Dataset, Asumsi, dan Batasan Analisis"):
    st.markdown(
        """
- **Sumber Dataset Kendaraan:** Dataset mobil merupakan data eksternal (karakteristik pasar India) yang diposisikan sebagai studi kasus dan **bukan** catatan stok aktual Borneo Auto Prima.
- **Asumsi Estimasi Biaya BBM:** Seluruh estimasi biaya BBM dihitung menggunakan harga acuan **Indonesia** dan annualisasi jarak tempuh odometer (`kms_per_tahun`), sehingga **bukan** catatan biaya operasional aktual perusahaan.
- **Penanganan Nilai NULL:** Atribut yang tidak memiliki nilai valid (akibat kekosongan sumber atau penyaringan anomali seperti `engine_cc`, `mileage_kmpl`, `torque_nm`, serta `17` unit/`98` baris tahunan `CNG` yang tidak memiliki harga sumber) dipertahankan sebagai **`NULL` (`N/A`)** dan tidak diimputasi menjadi nol.
        """
    )

st.markdown("### Insight & Rekomendasi Kualitas Data")
render_insight_card(
    "Transparansi Keterbatasan Sumber & Dampak Analitis",
    (
        f"<b>Apa yang terjadi:</b> Dari {total_inv:,} unit inventaris, terdapat NULL pada kapasitas mesin ({null_eng:,}), efisiensi ({null_mil:,}), dan torsi ({null_trq:,}), serta {total_biaya_null:,} baris biaya NULL pada {total_biaya:,} baris biaya tahunan.<br>"
        f"<b>Bukti data:</b> Sebanyak {cng_biaya_null:,} baris NULL berasal dari 17 unit CNG tanpa harga sumber, dan {mileage_biaya_null:,} baris berasal dari unit Petrol/Diesel dengan efisiensi NULL.<br>"
        f"<b>Mengapa terjadi:</b> Penyaringan aturan ETL mengubah nilai anomali/pergeseran menjadi NULL agar tidak mendistorsi rata-rata.<br>"
        f"<b>Dampak:</b> Seluruh KPI rata-rata tetap akurat pada populasi data valid tanpa tercemar angka ekstrem atau angka nol palsu.<br>"
        f"<b>Rekomendasi:</b> Lakukan verifikasi spesifikasi fisik (kapasitas mesin, konsumsi BBM, dan daya mesin) secara langsung saat inspeksi unit sebelum pembelian stok nyata."
    ),
)

render_page_guides(
    kpi_rows=[
        {
            "nama": "Biaya BBM NULL (CNG vs Mileage NULL)",
            "satuan": "Baris",
            "definisi": "Pemisahan baris estimasi biaya yang bernilai NULL karena ketiadaan harga CNG atau karena efisiensi kendaraan NULL.",
            "rumus": "COUNT(CASE WHEN biaya_bbm_per_km_usd IS NULL ...)",
            "sumber": "mart_db.vw_mart_biaya_bbm_unit",
            "interpretasi": "Menjamin transparansi bahwa NULL tidak diubah menjadi nol.",
        },
        {
            "nama": "Distribusi dq_flag",
            "satuan": "Unit",
            "definisi": "Kategori penandaan kualitas data hasil proses Transform & Validation di lapisan Silver.",
            "rumus": "COUNT(*) GROUP BY dq_flag",
            "sumber": "mart_db.vw_mart_inventaris",
            "interpretasi": "VALID berarti seluruh atribut lolos pemeriksaan; flag ANOMALY_* menandakan atribut tertentu di-set NULL.",
        },
    ],
    chart_guides=[
        {
            "judul": "Kelengkapan Atribut & Ketersediaan Biaya BBM",
            "tampilan": "Perbandingan jumlah data tersedia (Hijau) terhadap data NULL (Copper/Abu-abu).",
            "sumbu_warna": "Memudahkan identifikasi kolom mana yang memiliki kelengkapan 100% dan mana yang memiliki NULL.",
            "catatan": "Seluruh metrik dihitung langsung secara read-only dari 3 view Data Mart MySQL.",
        },
    ],
)
