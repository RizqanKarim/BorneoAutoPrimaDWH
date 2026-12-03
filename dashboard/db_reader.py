"""Read-only MySQL connection and cached Data Mart loaders for Streamlit."""

from __future__ import annotations

import os
from pathlib import Path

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


def get_connection_status() -> dict[str, str]:
    """Return live SELECT-only connection metadata without exposing credentials."""
    engine = get_mart_engine()
    with engine.connect() as conn:
        active_db = str(conn.execute(text("SELECT DATABASE()")).scalar_one())
        current_user = str(conn.execute(text("SELECT CURRENT_USER()")).scalar_one())
        current_role = str(conn.execute(text("SELECT CURRENT_ROLE()")).scalar_one())
    return {
        "database": active_db,
        "user": current_user.split("@")[0],
        "role": current_role,
    }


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
