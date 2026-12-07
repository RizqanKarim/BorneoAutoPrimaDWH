"""Plotly chart builders with consistent Borneo Auto Prima V2 design system."""

from __future__ import annotations

from typing import Any

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from dashboard.components.kpi_cards import FUEL_COLORS, PALETTE, format_idr, usd_to_idr


def _apply_layout(
    fig: go.Figure,
    title: str,
    height: int = 380,
    margin: dict[str, int] | None = None,
    legend: dict[str, Any] | None = None,
) -> go.Figure:
    fig.update_layout(
        title={"text": title, "font": {"size": 14, "color": PALETTE["graphite"]}, "x": 0.01},
        paper_bgcolor=PALETTE["white"],
        plot_bgcolor=PALETTE["white"],
        font={"color": PALETTE["graphite"], "size": 12},
        height=height,
        margin=margin or {"l": 55, "r": 35, "t": 60, "b": 60},
        legend=legend or {"orientation": "h", "yanchor": "top", "y": -0.20, "xanchor": "center", "x": 0.5},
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
        textposition="auto",
        textinfo="percent",
        insidetextorientation="horizontal",
        hovertemplate="<b>%{label}</b><br>Jumlah: %{value:,} unit<br>Porsi: %{percent}<extra></extra>",
    )
    return _apply_layout(
        fig,
        "Komposisi Jenis Bahan Bakar (Unit)",
        height=370,
        margin={"l": 25, "r": 25, "t": 58, "b": 70},
        legend={"orientation": "h", "yanchor": "top", "y": -0.06, "xanchor": "center", "x": 0.5},
    )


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
        height = 395
        margin = {"l": 55, "r": 30, "t": 60, "b": 92}
        legend = {"orientation": "h", "yanchor": "top", "y": -0.26, "xanchor": "center", "x": 0.5}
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
        height = 370
        margin = {"l": 55, "r": 30, "t": 60, "b": 68}
        legend = None

    fig.update_xaxes(nticks=10, tickangle=-30)
    return _apply_layout(fig, title, height=height, margin=margin, legend=legend)


def chart_cost_per_km_summary(
    df_biaya_2024: pd.DataFrame,
    show_idr: bool = True,
    height: int = 395,
) -> go.Figure:
    valid = df_biaya_2024[df_biaya_2024["biaya_bbm_per_km_usd"].notna()]
    grouped = (
        valid.groupby("fuel_type", as_index=False)
        .agg(
            avg_cost_km_usd=("biaya_bbm_per_km_usd", "mean"),
            valid_units=("fact_unit_key", "nunique"),
        )
    )
    if show_idr:
        grouped["display_val"] = grouped["avg_cost_km_usd"].map(usd_to_idr)
        grouped["label_txt"] = grouped["display_val"].map(lambda v: f"{format_idr(v, 0)}/km")
        y_col = "display_val"
        y_label = "Rata-rata Biaya BBM (Rp/km)"
        hover_tpl = (
            "<b>%{x}</b><br>Rata-rata: Rp%{y:,.0f}/km<br>"
            "Nilai asli: $%{customdata[1]:.4f}/km<br>Basis unit tersedia: %{customdata[0]}<extra></extra>"
        )
    else:
        grouped["label_txt"] = grouped["avg_cost_km_usd"].map(lambda v: f"${v:.4f}/km")
        y_col = "avg_cost_km_usd"
        y_label = "Rata-rata Biaya BBM (USD/km)"
        hover_tpl = (
            "<b>%{x}</b><br>Rata-rata: $%{y:.4f}/km<br>"
            "Basis unit tersedia: %{customdata[0]}<extra></extra>"
        )

    fig = px.bar(
        grouped,
        x="fuel_type",
        y=y_col,
        color="fuel_type",
        color_discrete_map=FUEL_COLORS,
        text="label_txt",
        custom_data=["valid_units", "avg_cost_km_usd"],
        labels={"fuel_type": "Jenis Bahan Bakar", y_col: y_label},
    )
    max_y = float(grouped[y_col].max()) if not grouped.empty else (1000.0 if show_idr else 0.05)
    fig.update_traces(
        width=0.45,
        textposition="outside",
        cliponaxis=False,
        hovertemplate=hover_tpl,
    )
    fig.update_layout(showlegend=False)
    fig.update_yaxes(range=[0, max_y * 1.24])
    return _apply_layout(
        fig,
        "Perbandingan Estimasi Biaya BBM/km Indonesia (2024)",
        height=height,
        margin={"l": 60, "r": 30, "t": 60, "b": 60},
    )


def _build_top_horizontal_bar(
    top_df: pd.DataFrame,
    y_col: str,
    y_label: str,
    title: str,
    height: int | None = None,
) -> go.Figure:
    """Render proportional horizontal bar chart for 1..10 categories."""
    n_cats = max(len(top_df), 1)
    max_x = int(top_df["jumlah_unit"].max()) if not top_df.empty else 10
    target_height = height if height is not None else max(210, min(400, 125 + n_cats * 28))
    bar_width = min(0.68, 0.24 + 0.045 * n_cats)

    fig = px.bar(
        top_df,
        x="jumlah_unit",
        y=y_col,
        orientation="h",
        color_discrete_sequence=[PALETTE["graphite"]],
        text="jumlah_unit",
        labels={"jumlah_unit": "Jumlah Unit", y_col: y_label},
    )
    fig.update_traces(
        width=bar_width,
        textposition="outside",
        cliponaxis=False,
        hovertemplate="<b>%{y}</b><br>Jumlah Unit: %{x:,}<extra></extra>",
    )
    fig.update_layout(bargap=0.32)
    fig.update_xaxes(range=[0, max_x * 1.18])
    fig.update_yaxes(type="category")
    return _apply_layout(
        fig,
        title,
        height=target_height,
        margin={"l": 135, "r": 55, "t": 60, "b": 60},
    )


def chart_top_brands(df_inv: pd.DataFrame, top_n: int = 10, height: int | None = None) -> go.Figure:
    top_df = (
        df_inv.groupby("brand", as_index=False)["fact_unit_key"]
        .nunique()
        .rename(columns={"fact_unit_key": "jumlah_unit"})
        .sort_values("jumlah_unit", ascending=True)
        .tail(top_n)
    )
    return _build_top_horizontal_bar(
        top_df,
        y_col="brand",
        y_label="Merek Kendaraan",
        title=f"Top {top_n} Merek Kendaraan (Unit)",
        height=height,
    )


def chart_top_models(df_inv: pd.DataFrame, top_n: int = 10, height: int | None = None) -> go.Figure:
    work = df_inv.copy()
    work["brand_model"] = work["brand"].astype(str) + " " + work["model"].astype(str)
    top_df = (
        work.groupby("brand_model", as_index=False)["fact_unit_key"]
        .nunique()
        .rename(columns={"fact_unit_key": "jumlah_unit"})
        .sort_values("jumlah_unit", ascending=True)
        .tail(top_n)
    )
    return _build_top_horizontal_bar(
        top_df,
        y_col="brand_model",
        y_label="Model Kendaraan",
        title=f"Top {top_n} Model Kendaraan (Unit)",
        height=height,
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
    return _apply_layout(
        fig,
        "Hubungan Kapasitas Mesin (cc) vs Efisiensi (km/L)",
        height=395,
        margin={"l": 55, "r": 30, "t": 60, "b": 82},
        legend={"orientation": "h", "yanchor": "top", "y": -0.22, "xanchor": "center", "x": 0.5},
    )


def chart_kms_per_year_hist(df_inv: pd.DataFrame) -> go.Figure:
    fig = px.histogram(
        df_inv,
        x="kms_per_tahun",
        nbins=20,
        color="fuel_type",
        color_discrete_map=FUEL_COLORS,
        labels={"kms_per_tahun": "Estimasi Jarak Tempuh / Tahun (km)", "count": "Jumlah Unit", "fuel_type": "Bahan Bakar"},
    )
    fig.update_traces(marker_line_width=0.8, marker_line_color="#FFFFFF")
    fig.update_layout(bargap=0.16)
    fig.update_yaxes(title_text="Jumlah Unit")
    return _apply_layout(
        fig,
        "Distribusi Estimasi Jarak Tempuh Tahunan (km/tahun)",
        height=395,
        margin={"l": 55, "r": 30, "t": 60, "b": 82},
        legend={"orientation": "h", "yanchor": "top", "y": -0.22, "xanchor": "center", "x": 0.5},
    )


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
    return _apply_layout(
        fig,
        f"Tren Harga Bensin & Solar ({unit_label})",
        height=420,
        margin={"l": 60, "r": 30, "t": 60, "b": 95},
        legend={"orientation": "h", "yanchor": "top", "y": -0.24, "xanchor": "center", "x": 0.5},
    )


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
        height=650,
        margin={"l": 135, "r": 35, "t": 55, "b": 80},
        legend={"orientation": "h", "yanchor": "top", "y": -0.09, "xanchor": "center", "x": 0.5},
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
    fig.add_hline(
        y=1.0,
        line_dash="dash",
        line_color=PALETTE["slate_gray"],
        annotation_text="Normal (1.0)",
        annotation_position="top left",
    )
    fig.update_traces(hovertemplate=f"<b>{country_name}</b><br>Tahun: %{{x}}<br>Indeks: %{{y:.2f}}<extra></extra>")
    return _apply_layout(
        fig,
        f"Indeks Guncangan Harga Minyak — {country_name}",
        height=420,
        margin={"l": 60, "r": 30, "t": 60, "b": 65},
    )


def chart_biaya_trend_indonesia(df_biaya: pd.DataFrame, show_idr: bool = True) -> go.Figure:
    valid = df_biaya[df_biaya["biaya_bbm_per_km_usd"].notna() & df_biaya["fuel_type"].isin(["Petrol", "Diesel"])]
    grouped = (
        valid.groupby(["tahun_pemakaian", "fuel_type"], as_index=False)
        .agg(
            avg_cost_km_usd=("biaya_bbm_per_km_usd", "mean"),
            avg_annual_cost_usd=("estimasi_total_biaya_bbm_usd", "mean"),
        )
        .sort_values("tahun_pemakaian")
    )
    if show_idr:
        grouped["display_km"] = grouped["avg_cost_km_usd"].map(usd_to_idr)
        grouped["display_annual"] = grouped["avg_annual_cost_usd"].map(usd_to_idr)
        y_col = "display_km"
        y_label = "Rata-rata Biaya BBM (Rp / km)"
        hover_tpl = (
            "<b>%{fullData.name}</b><br>Tahun: %{x}<br>"
            "Biaya/km: Rp%{y:,.0f}/km ($%{customdata[1]:.4f}/km)<br>"
            "Est. Tahunan: Rp%{customdata[0]:,.0f}/thn<extra></extra>"
        )
        custom_cols = ["display_annual", "avg_cost_km_usd"]
    else:
        y_col = "avg_cost_km_usd"
        y_label = "Rata-rata Biaya BBM (USD / km)"
        hover_tpl = (
            "<b>%{fullData.name}</b><br>Tahun: %{x}<br>"
            "Biaya/km: $%{y:.4f}/km<br>Est. Tahunan: $%{customdata[0]:,.2f}<extra></extra>"
        )
        custom_cols = ["avg_annual_cost_usd"]

    fig = px.line(
        grouped,
        x="tahun_pemakaian",
        y=y_col,
        color="fuel_type",
        color_discrete_map=FUEL_COLORS,
        markers=True,
        custom_data=custom_cols,
        labels={
            "tahun_pemakaian": "Tahun Pemakaian",
            y_col: y_label,
            "fuel_type": "Bahan Bakar",
        },
    )
    fig.update_traces(hovertemplate=hover_tpl)
    fig.update_xaxes(nticks=10, tickangle=-30)
    return _apply_layout(
        fig,
        "Tren Estimasi Biaya BBM/km Indonesia (Petrol vs Diesel)",
        height=405,
        margin={"l": 65, "r": 30, "t": 60, "b": 92},
        legend={"orientation": "h", "yanchor": "top", "y": -0.26, "xanchor": "center", "x": 0.5},
    )
