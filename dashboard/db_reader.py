"""Read-only MySQL connection and cached Data Mart loaders for Streamlit."""

from __future__ import annotations

import os
import re
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from sqlalchemy import Engine, URL, create_engine, text
from sqlalchemy.exc import SQLAlchemyError

PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent
ENV_PATH: Path = PROJECT_ROOT / ".env"
FORBIDDEN_BI_USERS = {"root", "etl_user"}


def _load_bi_env() -> dict[str, str]:
    """Explicitly load .env from project root and validate BI reader settings."""
    if not ENV_PATH.is_file():
        raise FileNotFoundError(f"File konfigurasi .env tidak ditemukan di {ENV_PATH}.")

    load_dotenv(dotenv_path=ENV_PATH, override=False)

    host = (os.getenv("DB_HOST") or "").strip()
    port = (os.getenv("DB_PORT") or "").strip()
    user = (os.getenv("DB_BI_USER") or "").strip()
    password = os.getenv("DB_BI_PASSWORD")
    mart_db = (os.getenv("DB_MART") or "").strip()

    if not host or not port or not user or password is None or not mart_db:
        raise ValueError("Konfigurasi DB_HOST, DB_PORT, DB_BI_USER, DB_BI_PASSWORD, atau DB_MART belum lengkap di .env.")
    if user.lower() in FORBIDDEN_BI_USERS:
        raise ValueError(f"Akun '{user}' tidak diizinkan untuk dashboard. Gunakan akun read-only (streamlit_reader).")

    return {
        "host": host,
        "port": port,
        "user": user,
        "password": password,
        "mart_db": mart_db,
    }


@st.cache_resource(show_spinner=False)
def get_mart_engine() -> Engine:
    """Create a cached read-only SQLAlchemy PyMySQL engine for mart_db."""
    cfg = _load_bi_env()
    url = URL.create(
        drivername="mysql+pymysql",
        username=cfg["user"],
        password=cfg["password"],
        host=cfg["host"],
        port=int(cfg["port"]),
        database=cfg["mart_db"],
        query={"charset": "utf8mb4"},
    )
    return create_engine(url, pool_pre_ping=True, future=True)


@st.cache_data(ttl=600, show_spinner=False)
def load_mart_inventaris() -> pd.DataFrame:
    """Load Inventaris Mart (vw_mart_inventaris) via SELECT-only query."""
    engine = get_mart_engine()
    with engine.connect() as conn:
        return pd.read_sql(text("SELECT * FROM mart_db.vw_mart_inventaris"), conn)


@st.cache_data(ttl=600, show_spinner=False)
def load_mart_harga_bbm() -> pd.DataFrame:
    """Load Analisis BBM Mart - Harga BBM (vw_mart_harga_bbm) via SELECT-only query."""
    engine = get_mart_engine()
    with engine.connect() as conn:
        return pd.read_sql(text("SELECT * FROM mart_db.vw_mart_harga_bbm"), conn)


@st.cache_data(ttl=600, show_spinner=False)
def load_mart_biaya_bbm_unit() -> pd.DataFrame:
    """Load Analisis BBM Mart - Biaya BBM Unit (vw_mart_biaya_bbm_unit) via SELECT-only query."""
    engine = get_mart_engine()
    with engine.connect() as conn:
        return pd.read_sql(text("SELECT * FROM mart_db.vw_mart_biaya_bbm_unit"), conn)


@st.cache_data(ttl=600, show_spinner=False)
def get_last_etl_update() -> dict[str, str]:
    """Return dynamic ETL completion timestamp in Asia/Pontianak (WIB) without exposing credentials."""
    wib_tz = ZoneInfo("Asia/Pontianak")
    engine = get_mart_engine()

    # 1. Prefer dwh_db.etl_audit_log if accessible
    try:
        with engine.connect() as conn:
            row = conn.execute(
                text(
                    """
                    SELECT finished_at
                    FROM dwh_db.etl_audit_log
                    WHERE stage_name = 'LOAD_DWH' AND status = 'SUCCESS'
                    ORDER BY log_id DESC
                    LIMIT 1
                    """
                )
            ).fetchone()
            if row and row[0] is not None:
                dt_utc = row[0]
                if dt_utc.tzinfo is None:
                    dt_utc = dt_utc.replace(tzinfo=timezone.utc)
                dt_wib = dt_utc.astimezone(wib_tz)
                return {
                    "label": "Data diperbarui",
                    "timestamp": dt_wib.strftime("%d/%m/%Y %H:%M WIB"),
                }
    except SQLAlchemyError:
        pass

    # 2. Fallback for strict bi_reader RBAC: parse UTC timestamp from mart_db batch_id
    try:
        with engine.connect() as conn:
            batch_id = conn.execute(
                text("SELECT DISTINCT batch_id FROM mart_db.vw_mart_inventaris LIMIT 1")
            ).scalar_one_or_none()
        if batch_id:
            m = re.search(r"(\d{8})_(\d{6})_UTC", str(batch_id))
            if m:
                dt_utc = datetime.strptime(f"{m.group(1)}_{m.group(2)}", "%Y%m%d_%H%M%S").replace(
                    tzinfo=timezone.utc
                )
                dt_wib = dt_utc.astimezone(wib_tz)
                return {
                    "label": "Batch ETL terakhir",
                    "timestamp": dt_wib.strftime("%d/%m/%Y %H:%M WIB"),
                }
    except SQLAlchemyError:
        pass

    return {"label": "Batch ETL terakhir", "timestamp": "Tidak tersedia"}


def safe_load_all_marts() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame] | None:
    """Load all three mart views with user-friendly error handling."""
    try:
        df_inv = load_mart_inventaris()
        df_harga = load_mart_harga_bbm()
        df_biaya = load_mart_biaya_bbm_unit()
        return df_inv, df_harga, df_biaya
    except (FileNotFoundError, ValueError) as exc:
        st.error(f"Konfigurasi koneksi dashboard bermasalah: {exc}")
        return None
    except SQLAlchemyError:
        st.error(
            "Gagal terhubung ke database `mart_db` menggunakan akun `streamlit_reader`. "
            "Pastikan layanan MySQL Laragon aktif dan hak akses `bi_reader` tersedia."
        )
        return None
