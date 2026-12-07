"""Halaman 1 — Ringkasan Eksekutif."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd
import streamlit as st

from dashboard.components.charts import (
    chart_cost_per_km_summary,
    chart_fuel_donut,
    chart_top_brands,
    chart_units_by_year,
)
from dashboard.components.filters import filter_inventaris_executive
from dashboard.components.kpi_cards import (
    USD_TO_IDR_NOTE,
    format_idr,
    render_hero_banner,
    render_insight_grid,
    render_kpi_card,
    render_page_guides,
    render_short_note,
    usd_to_idr,
)
from dashboard.db_reader import safe_load_all_marts

render_hero_banner(
    "Modul Eksekutif",
    "Ringkasan Eksekutif — Borneo Auto Prima",
    "Gambaran menyeluruh komposisi kendaraan dataset, konsentrasi merek, harga BBM Indonesia 2024, dan estimasi biaya operasional BBM.",
)

marts = safe_load_all_marts()
if marts is None:
    st.stop()

df_inv, df_harga, df_biaya = marts
df_f = filter_inventaris_executive(df_inv)

if df_f.empty:
    st.warning("Tidak ada data kendaraan yang cocok dengan filter saat ini. Gunakan tombol 'Atur Ulang Filter' di sidebar.")
    st.stop()

df_harga_idn_2024 = df_harga[(df_harga["country"] == "Indonesia") & (df_harga["tahun_harga"] == 2024)]
gas_2024 = float(df_harga_idn_2024["gasoline_usd_per_liter"].iloc[0]) if not df_harga_idn_2024.empty else None
dsl_2024 = float(df_harga_idn_2024["diesel_usd_per_liter"].iloc[0]) if not df_harga_idn_2024.empty else None

unit_keys = set(df_f["fact_unit_key"].tolist())
df_biaya_2024 = df_biaya[
    (df_biaya["tahun_pemakaian"] == 2024) & (df_biaya["fact_unit_key"].isin(unit_keys))
]

total_units = int(df_f["fact_unit_key"].nunique())
unique_brands = int(df_f["brand"].nunique())
avg_age = float(df_f["usia_kendaraan"].mean())

fuel_counts = df_f["fuel_type"].value_counts()
cnt_petrol = int(fuel_counts.get("Petrol", 0))
cnt_diesel = int(fuel_counts.get("Diesel", 0))
cnt_cng = int(fuel_counts.get("CNG", 0))
pct_petrol = cnt_petrol / total_units * 100
pct_diesel = cnt_diesel / total_units * 100
pct_cng = cnt_cng / total_units * 100

valid_biaya_24 = df_biaya_2024[df_biaya_2024["biaya_bbm_per_km_usd"].notna()]
petrol_km = valid_biaya_24[valid_biaya_24["fuel_type"] == "Petrol"]["biaya_bbm_per_km_usd"].mean()
diesel_km = valid_biaya_24[valid_biaya_24["fuel_type"] == "Diesel"]["biaya_bbm_per_km_usd"].mean()
petrol_yr = valid_biaya_24[valid_biaya_24["fuel_type"] == "Petrol"]["estimasi_total_biaya_bbm_usd"].mean()
diesel_yr = valid_biaya_24[valid_biaya_24["fuel_type"] == "Diesel"]["estimasi_total_biaya_bbm_usd"].mean()

# Row 1: 4 Primary KPI Cards
c1, c2, c3, c4 = st.columns(4)
with c1:
    render_kpi_card(
        "Total Record Kendaraan",
        f"{total_units:,}",
        "Unit representatif dalam cakupan analisis",
        icon="car",
    )
with c2:
    render_kpi_card(
        "Rata-rata Usia Kendaraan",
        f"{avg_age:.2f} Tahun",
        "Dihitung terhadap tahun referensi 2024",
        icon="calendar",
    )
with c3:
    render_kpi_card(
        "Jumlah Merek Kendaraan",
        f"{unique_brands}",
        "Variasi merek pada segmen terpilih",
        icon="tag",
    )
with c4:
    render_kpi_card(
        "Komposisi Bahan Bakar",
        f"{pct_petrol:.1f}% / {pct_diesel:.1f}%",
        f"Petrol / Diesel (CNG {pct_cng:.1f}%)",
        icon="fuel",
        accent="blue",
    )

# Row 2: 3 Supporting KPI Cards
s1, s2, s3 = st.columns(3)
with s1:
    render_kpi_card(
        "Harga Gasoline Indonesia 2024",
        f"${gas_2024:.4f} / L" if gas_2024 is not None else "N/A",
        "Menggunakan harga BBM Indonesia tahun 2024",
        icon="dollar",
        accent="copper",
    )
with s2:
    render_kpi_card(
        "Harga Diesel Indonesia 2024",
        f"${dsl_2024:.4f} / L" if dsl_2024 is not None else "N/A",
        "Lebih rendah dibanding gasoline pada 2024",
        icon="dollar",
        accent="copper",
    )
with s3:
    p_idr_str = format_idr(usd_to_idr(float(petrol_km)), 0) if pd.notna(petrol_km) else "N/A"
    d_idr_str = format_idr(usd_to_idr(float(diesel_km)), 0) if pd.notna(diesel_km) else "N/A"
    p_usd_str = f"${petrol_km:.4f}" if pd.notna(petrol_km) else "N/A"
    d_usd_str = f"${diesel_km:.4f}" if pd.notna(diesel_km) else "N/A"
    render_kpi_card(
        "Est. Biaya BBM/km (2024)",
        f"{p_idr_str} | {d_idr_str}",
        f"Petrol | Diesel ({p_usd_str} | {d_usd_str} USD)",
        icon="gauge",
        accent="copper",
    )

render_short_note(USD_TO_IDR_NOTE)

# 4 Visuals in proportional layout
r1c1, r1c2 = st.columns([1.0, 1.35])
with r1c1:
    st.plotly_chart(chart_fuel_donut(df_f), width="stretch")
with r1c2:
    st.plotly_chart(chart_units_by_year(df_f, stacked_by_fuel=False), width="stretch")

r2c1, r2c2 = st.columns([1.25, 1.0])
with r2c1:
    st.plotly_chart(chart_top_brands(df_f, top_n=10, height=395), width="stretch")
with r2c2:
    if valid_biaya_24.empty:
        st.info("Tidak ada data efisiensi tersedia untuk menghitung estimasi biaya BBM/km pada filter ini.")
    else:
        st.plotly_chart(chart_cost_per_km_summary(df_biaya_2024, show_idr=True, height=395), width="stretch")

# 3 Data-driven Insights
st.markdown("### Insight & Rekomendasi Manajerial")
top3 = df_f["brand"].value_counts().head(3)
top3_sum = int(top3.sum())
top3_pct = top3_sum / total_units * 100
top3_desc = ", ".join(f"{b} ({int(c):,})" for b, c in top3.items())

p_km_txt = f"{format_idr(usd_to_idr(float(petrol_km)), 0)}/km (${petrol_km:.4f})" if pd.notna(petrol_km) else "N/A"
d_km_txt = f"{format_idr(usd_to_idr(float(diesel_km)), 0)}/km (${diesel_km:.4f})" if pd.notna(diesel_km) else "N/A"
p_yr_txt = f"{format_idr(usd_to_idr(float(petrol_yr)), 0)}/thn" if pd.notna(petrol_yr) else "N/A"
d_yr_txt = f"{format_idr(usd_to_idr(float(diesel_yr)), 0)}/thn" if pd.notna(diesel_yr) else "N/A"

render_insight_grid(
    [
        (
            "1. Komposisi Bahan Bakar",
            (
                f"<b>Apa yang terjadi:</b> Stok didominasi unit Petrol ({pct_petrol:.1f}%) dibanding Diesel ({pct_diesel:.1f}%) dan CNG ({pct_cng:.1f}%).<br>"
                f"<b>Bukti data:</b> Petrol {cnt_petrol:,} unit, Diesel {cnt_diesel:,} unit, dan CNG {cnt_cng:,} unit.<br>"
                f"<b>Mengapa terjadi:</b> Populasi kendaraan penumpang pada dataset sumber didominasi varian mesin bensin.<br>"
                f"<b>Dampak:</b> Inventaris sangat sensitif terhadap fluktuasi harga bensin, sementara pilihan CNG sangat terbatas.<br>"
                f"<b>Rekomendasi:</b> Jaga keseimbangan pengadaan antara unit Petrol cepat berputar dan unit Diesel jarak tempuh tinggi."
            ),
        ),
        (
            "2. Konsentrasi Tiga Merek Teratas",
            (
                f"<b>Apa yang terjadi:</b> Tiga merek teratas menguasai {top3_pct:.1f}% dari seluruh unit terfilter.<br>"
                f"<b>Bukti data:</b> {top3_desc} menyumbang {top3_sum:,} dari {total_units:,} unit.<br>"
                f"<b>Mengapa terjadi:</b> Model populer mendominasi pencatatan pasar sekunder pada dataset sumber.<br>"
                f"<b>Dampak:</b> Risiko konsentrasi stok meningkat bila permintaan salah satu merek utama melambat.<br>"
                f"<b>Rekomendasi:</b> Tetapkan batas porsi maksimal per merek saat pengadaan agar portofolio tetap terdiversifikasi."
            ),
        ),
        (
            "3. Biaya BBM Petrol vs Diesel (2024)",
            (
                f"<b>Apa yang terjadi:</b> Biaya/km Diesel lebih rendah dari Petrol, namun biaya tahunannya berbeda arah.<br>"
                f"<b>Bukti data:</b> Petrol {p_km_txt} ({p_yr_txt}) vs Diesel {d_km_txt} ({d_yr_txt}).<br>"
                f"<b>Mengapa terjadi:</b> Solar Indonesia 2024 (${dsl_2024:.4f}/L) lebih murah dari bensin (${gas_2024:.4f}/L), tetapi jarak tempuh tahunan Diesel lebih panjang.<br>"
                f"<b>Dampak:</b> Unit Diesel lebih hemat per km bagi pembeli dengan mobilitas harian tinggi.<br>"
                f"<b>Rekomendasi:</b> Tonjolkan keunggulan efisiensi biaya/km unit Diesel sebagai nilai jual utama segmen jarak jauh."
            ),
        ),
    ]
)

render_page_guides(
    kpi_rows=[
        {
            "nama": "Total Record Kendaraan",
            "satuan": "Unit",
            "definisi": "Jumlah unit kendaraan unik (representatif non-duplikat) dalam inventaris.",
            "rumus": "COUNT(DISTINCT fact_unit_key)",
            "sumber": "mart_db.vw_mart_inventaris",
            "interpretasi": "Menunjukkan skala ketersediaan unit pada segmen filter yang dipilih.",
        },
        {
            "nama": "Rata-rata Usia Kendaraan",
            "satuan": "Tahun",
            "definisi": "Selisih rata-rata antara tahun referensi 2024 dan tahun produksi kendaraan.",
            "rumus": "AVG(2024 - manufacturing_year)",
            "sumber": "mart_db.vw_mart_inventaris",
            "interpretasi": "Nilai lebih kecil menandakan profil stok lebih muda.",
        },
        {
            "nama": "Estimasi Biaya BBM/km (2024)",
            "satuan": "Rp / km (konversi dari USD / km)",
            "definisi": "Rata-rata estimasi biaya bahan bakar per kilometer dari unit yang memiliki data efisiensi valid, ditampilkan dalam Rupiah menggunakan kurs referensi BI 7 Desember 2026.",
            "rumus": "AVG(harga_bbm_usd_per_liter / mileage_kmpl) * 18.509,08",
            "sumber": "mart_db.vw_mart_biaya_bbm_unit",
            "interpretasi": "Nilai lebih rendah berarti konsumsi bahan bakar lebih hemat per km (CNG bernilai NULL; nilai USD asli pada Data Mart tidak berubah).",
        },
    ],
    chart_guides=[
        {
            "judul": "Komposisi Jenis Bahan Bakar (Donut)",
            "tampilan": "Proporsi unit berdasarkan Petrol, Diesel, dan CNG.",
            "sumbu_warna": "Biru (#3976A8) untuk Petrol, Hijau (#25856D) untuk Diesel, Abu-abu (#8A929B) untuk CNG.",
            "catatan": "Arahkan kursor ke segmen untuk melihat jumlah unit dan persentase tepat.",
        },
        {
            "judul": "Distribusi Tahun Produksi & Top 10 Merek",
            "tampilan": "Sebaran umur stok menurut tahun pembuatan dan peringkat 10 merek terbanyak.",
            "sumbu_warna": "Sumbu X menunjukkan tahun/jumlah unit; sumbu Y menunjukkan jumlah unit/nama merek.",
            "catatan": "Membantu mendeteksi tahun atau merek yang terlalu menumpuk.",
        },
        {
            "judul": "Perbandingan Estimasi Biaya BBM/km (2024)",
            "tampilan": "Rata-rata estimasi biaya per km antara Petrol dan Diesel di Indonesia dalam Rupiah (nilai USD asli tersedia pada hover).",
            "sumbu_warna": "Sumbu Y dalam Rp/km berdasarkan kurs referensi 7 Desember 2026; hanya menghitung unit dengan data efisiensi tersedia (tidak mengubah NULL menjadi 0).",
            "catatan": "Unit CNG tidak ditampilkan pada batang karena harga sumber CNG tidak tersedia.",
        },
    ],
)
