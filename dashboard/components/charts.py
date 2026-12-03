"""Plotly chart builders with consistent Borneo Auto Prima design system."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from dashboard.components.kpi_cards import FUEL_COLORS, PALETTE


def _apply_layout(
    fig: go.Figure,
    title: str,
    height: int = 380,
    margin: dict[str, int] | None = None,
) -> go.Figure:
    fig.update_layout(
        title={"text": title, "font": {"size": 14, "color": PALETTE["graphite"]}, "x": 0.01},
        paper_bgcolor=PALETTE["white"],
        plot_bgcolor=PALETTE["white"],
        font={"color": PALETTE["graphite"], "size": 12},
        height=height,
        margin=margin or {"l": 55, "r": 35, "t": 62, "b": 50},
        legend={"orientation": "h", "yanchor": "top", "y": -0.18, "xanchor": "center", "x": 0.5},
    )
    fig.update_xaxes(showgrid=False, linecolor=PALETTE["border"], automargin=True)
    fig.update_yaxes(gridcolor="#EFECE6", linecolor=PALETTE["border"], automargin=True)
    return fig


def chart_fuel_donut(df_inv: pd.DataFrame) -> go.Figure:
    counts = df_inv["fuel_type"].value_counts().reset_index()
    counts.columns = ["fuel_type", "jumlah"]
    fig = px.pie(
        counts,
        names="fuel_type",
        values="jumlah",
        hole=0.55,
        color="fuel_type",
        color_discrete_map=FUEL_COLORS,
    )
    fig.update_traces(
        textposition="inside",
        textinfo="percent+label",
        hovertemplate="<b>%{label}</b><br>Jumlah: %{value:,} unit<br>Porsi: %{percent}<extra></extra>",
    )
    return _apply_layout(fig, "Komposisi Jenis Bahan Bakar (Unit)", height=360)


def chart_units_by_year(df_inv: pd.DataFrame, stacked_by_fuel: bool = False) -> go.Figure:
    if stacked_by_fuel:
        grouped = (
            df_inv.groupby(["manufacturing_year", "fuel_type"], as_index=False)["fact_unit_key"]
            .nunique()
            .rename(columns={"fact_unit_key": "jumlah_unit"})
        )
        fig = px.bar(
            grouped,
            x="manufacturing_year",
            y="jumlah_unit",
            color="fuel_type",
            color_discrete_map=FUEL_COLORS,
            barmode="stack",
            labels={"manufacturing_year": "Tahun Produksi", "jumlah_unit": "Jumlah Unit", "fuel_type": "Bahan Bakar"},
        )
        title = "Distribusi Tahun Produksi per Jenis Bahan Bakar"
    else:
        grouped = (
            df_inv.groupby("manufacturing_year", as_index=False)["fact_unit_key"]
            .nunique()
            .rename(columns={"fact_unit_key": "jumlah_unit"})
        )
        fig = px.bar(
            grouped,
            x="manufacturing_year",
            y="jumlah_unit",
            color_discrete_sequence=[PALETTE["forest_green"]],
            labels={"manufacturing_year": "Tahun Produksi", "jumlah_unit": "Jumlah Unit"},
        )
        title = "Distribusi Unit Menurut Tahun Produksi"
    fig.update_xaxes(dtick=1, tickangle=-35)
    return _apply_layout(fig, title, height=370)


def chart_cost_per_km_summary(df_biaya_2024: pd.DataFrame) -> go.Figure:
    valid = df_biaya_2024[df_biaya_2024["biaya_bbm_per_km_usd"].notna()]
    grouped = (
        valid.groupby("fuel_type", as_index=False)
        .agg(
            avg_cost_km=("biaya_bbm_per_km_usd", "mean"),
            valid_units=("fact_unit_key", "nunique"),
        )
    )
    fig = px.bar(
        grouped,
        x="fuel_type",
        y="avg_cost_km",
        color="fuel_type",
        color_discrete_map=FUEL_COLORS,
        text=grouped["avg_cost_km"].map(lambda v: f"${v:.4f}/km"),
        custom_data=["valid_units"],
        labels={"fuel_type": "Jenis Bahan Bakar", "avg_cost_km": "Rata-rata Biaya BBM (USD/km)"},
    )
    max_y = float(grouped["avg_cost_km"].max()) if not grouped.empty else 0.05
    fig.update_traces(
        textposition="outside",
        cliponaxis=False,
        hovertemplate="<b>%{x}</b><br>Rata-rata: $%{y:.4f}/km<br>Basis unit tersedia: %{customdata[0]}<extra></extra>",
    )
    fig.update_yaxes(range=[0, max_y * 1.22])
    return _apply_layout(fig, "Perbandingan Estimasi Biaya BBM/km Indonesia (2024)", height=370)


def chart_top_brands(df_inv: pd.DataFrame, top_n: int = 10) -> go.Figure:
    top_df = (
        df_inv.groupby("brand", as_index=False)["fact_unit_key"]
        .nunique()
        .rename(columns={"fact_unit_key": "jumlah_unit"})
        .sort_values("jumlah_unit", ascending=True)
        .tail(top_n)
    )
    max_x = int(top_df["jumlah_unit"].max()) if not top_df.empty else 10
    fig = px.bar(
        top_df,
        x="jumlah_unit",
        y="brand",
        orientation="h",
        color_discrete_sequence=[PALETTE["graphite"]],
        text="jumlah_unit",
        labels={"jumlah_unit": "Jumlah Unit", "brand": "Merek Kendaraan"},
    )
    fig.update_traces(
        textposition="outside",
        cliponaxis=False,
        hovertemplate="<b>%{y}</b><br>Jumlah Unit: %{x:,}<extra></extra>",
    )
    fig.update_xaxes(range=[0, max_x * 1.18])
    return _apply_layout(
        fig,
        f"Top {top_n} Merek Kendaraan (Unit)",
        height=390,
        margin={"l": 120, "r": 55, "t": 55, "b": 45},
    )


def chart_engine_vs_mileage(df_inv: pd.DataFrame) -> go.Figure:
    valid = df_inv[df_inv["engine_cc"].notna() & df_inv["mileage_kmpl"].notna()]
    fig = px.scatter(
        valid,
        x="engine_cc",
        y="mileage_kmpl",
        color="fuel_type",
        color_discrete_map=FUEL_COLORS,
        hover_data=["brand", "model", "manufacturing_year"],
        labels={
            "engine_cc": "Kapasitas Mesin (cc)",
            "mileage_kmpl": "Efisiensi Konsumsi (km/L)",
            "fuel_type": "Bahan Bakar",
        },
        opacity=0.75,
    )
    return _apply_layout(fig, "Hubungan Kapasitas Mesin (cc) vs Efisiensi (km/L)", height=390)


def chart_kms_per_year_hist(df_inv: pd.DataFrame) -> go.Figure:
    fig = px.histogram(
        df_inv,
        x="kms_per_tahun",
        nbins=30,
        color="fuel_type",
        color_discrete_map=FUEL_COLORS,
        labels={"kms_per_tahun": "Estimasi Jarak Tempuh / Tahun (km)", "count": "Jumlah Unit", "fuel_type": "Bahan Bakar"},
    )
    fig.update_yaxes(title_text="Jumlah Unit")
    return _apply_layout(fig, "Distribusi Estimasi Jarak Tempuh Tahunan (km/tahun)", height=390)


def chart_multi_country_fuel_trend(df_harga: pd.DataFrame, show_real: bool = False) -> go.Figure:
    df_s = df_harga.sort_values(["country", "tahun_harga"])
    y_gas = "gasoline_real_2024usd" if show_real else "gasoline_usd_per_liter"
    y_dsl = "diesel_real_2024usd" if show_real else "diesel_usd_per_liter"
    unit_label = "USD Riil 2024 / Liter" if show_real else "USD Nominal / Liter"

    fig = go.Figure()
    for country_name, grp in df_s.groupby("country"):
        fig.add_trace(
            go.Scatter(
                x=grp["tahun_harga"],
                y=grp[y_gas],
                mode="lines",
                name=f"{country_name} — Gasoline",
                hovertemplate=f"<b>{country_name}</b> (Gasoline)<br>Tahun: %{{x}}<br>Harga: $%{{y:.4f}}/L<extra></extra>",
            )
        )
        fig.add_trace(
            go.Scatter(
                x=grp["tahun_harga"],
                y=grp[y_dsl],
                mode="lines",
                line={"dash": "dot"},
                name=f"{country_name} — Diesel",
                hovertemplate=f"<b>{country_name}</b> (Diesel)<br>Tahun: %{{x}}<br>Harga: $%{{y:.4f}}/L<extra></extra>",
            )
        )
    fig.update_xaxes(title_text="Tahun")
    fig.update_yaxes(title_text=unit_label)
    return _apply_layout(fig, f"Tren Harga Bensin & Solar ({unit_label})", height=400)


def chart_country_comparison(df_harga_year: pd.DataFrame, year: int) -> go.Figure:
    df_s = df_harga_year.sort_values("gasoline_usd_per_liter", ascending=True)
    max_x = float(max(df_s["gasoline_usd_per_liter"].max(), df_s["diesel_usd_per_liter"].max())) if not df_s.empty else 2.5
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            y=df_s["country"],
            x=df_s["gasoline_usd_per_liter"],
            name="Gasoline (Bensin)",
            orientation="h",
            marker_color=FUEL_COLORS["Petrol"],
            hovertemplate="<b>%{y}</b><br>Gasoline: $%{x:.4f}/L<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            y=df_s["country"],
            x=df_s["diesel_usd_per_liter"],
            name="Diesel (Solar)",
            orientation="h",
            marker_color=FUEL_COLORS["Diesel"],
            hovertemplate="<b>%{y}</b><br>Diesel: $%{x:.4f}/L<extra></extra>",
        )
    )
    fig.update_layout(barmode="group")
    fig.update_xaxes(title_text="Harga Nominal (USD / Liter)", range=[0, max_x * 1.12])
    fig.update_yaxes(title_text="", dtick=1)
    return _apply_layout(
        fig,
        f"Perbandingan Harga BBM Seluruh 25 Negara (Tahun {year})",
        height=640,
        margin={"l": 135, "r": 35, "t": 55, "b": 55},
    )


def chart_oil_shock_index(df_harga_country: pd.DataFrame, country_name: str) -> go.Figure:
    df_s = df_harga_country.sort_values("tahun_harga")
    fig = px.line(
        df_s,
        x="tahun_harga",
        y="oil_price_shock_idx",
        markers=True,
        color_discrete_sequence=[PALETTE["copper"]],
        labels={"tahun_harga": "Tahun", "oil_price_shock_idx": "Oil Price Shock Index"},
    )
    fig.add_hline(y=1.0, line_dash="dash", line_color=PALETTE["slate_gray"], annotation_text="Normal (1.0)")
    fig.update_traces(hovertemplate=f"<b>{country_name}</b><br>Tahun: %{{x}}<br>Indeks: %{{y:.2f}}<extra></extra>")
    return _apply_layout(fig, f"Indeks Guncangan Harga Minyak — {country_name}", height=400)


def chart_biaya_trend_indonesia(df_biaya: pd.DataFrame) -> go.Figure:
    valid = df_biaya[df_biaya["biaya_bbm_per_km_usd"].notna() & df_biaya["fuel_type"].isin(["Petrol", "Diesel"])]
    grouped = (
        valid.groupby(["tahun_pemakaian", "fuel_type"], as_index=False)
        .agg(
            avg_cost_km=("biaya_bbm_per_km_usd", "mean"),
            avg_annual_cost=("estimasi_total_biaya_bbm_usd", "mean"),
        )
        .sort_values("tahun_pemakaian")
    )
    fig = px.line(
        grouped,
        x="tahun_pemakaian",
        y="avg_cost_km",
        color="fuel_type",
        color_discrete_map=FUEL_COLORS,
        markers=True,
        custom_data=["avg_annual_cost"],
        labels={
            "tahun_pemakaian": "Tahun Pemakaian",
            "avg_cost_km": "Rata-rata Biaya BBM (USD / km)",
            "fuel_type": "Bahan Bakar",
        },
    )
    fig.update_traces(
        hovertemplate="<b>%{fullData.name}</b><br>Tahun: %{x}<br>Biaya/km: $%{y:.4f}/km<br>Est. Tahunan: $%{customdata[0]:,.2f}<extra></extra>"
    )
    fig.update_xaxes(dtick=1, tickangle=-35)
    return _apply_layout(fig, "Tren Estimasi Biaya BBM/km Indonesia (Petrol vs Diesel)", height=380)
