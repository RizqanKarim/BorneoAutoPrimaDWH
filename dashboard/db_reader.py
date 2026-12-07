"""Read-only MySQL connection and cached Data Mart loaders for Streamlit (Local .env & Cloud Secrets)."""

from __future__ import annotations

import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from sqlalchemy import Engine, URL, create_engine, text
from sqlalchemy.exc import SQLAlchemyError

PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent
ENV_PATH: Path = PROJECT_ROOT / ".env"
FORBIDDEN_BI_USERS = {"root", "etl_user"}


def _parse_bool(value: Any, default: bool) -> bool:
    """Safely parse boolean flags from TOML/string values."""
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    norm = str(value).strip().lower()
    if norm in {"true", "1", "yes", "on"}:
        return True
    if norm in {"false", "0", "no", "off"}:
        return False
    raise ValueError("Konfigurasi boolean SSL tidak valid.")


def _resolve_ca_path(raw_path: str) -> str:
    """Resolve CA certificate path relative to project root and verify existence."""
    candidate = Path(raw_path.strip())
    if not candidate.is_absolute():
        candidate = (PROJECT_ROOT / candidate).resolve()
    if not candidate.is_file():
        raise FileNotFoundError(f"Sertifikat CA SSL tidak ditemukan di: {candidate}")
    return str(candidate)


def _read_streamlit_secrets() -> dict[str, Any] | None:
    """Read cloud database configuration from st.secrets if available; return None locally."""
    try:
        if not hasattr(st, "secrets"):
            return None
        keys = set(st.secrets.keys())
        required_keys = ("DB_HOST", "DB_PORT", "DB_NAME", "DB_USER", "DB_PASSWORD")
        if not all(k in keys for k in required_keys):
            return None
        return {k: st.secrets[k] for k in keys}
    except Exception:
        return None


def _load_from_secrets(secrets_data: dict[str, Any]) -> dict[str, Any]:
    """Validate and normalize Streamlit Secrets configuration for Railway MySQL + TLS."""
    host = str(secrets_data.get("DB_HOST") or "").strip()
    port_raw = str(secrets_data.get("DB_PORT") or "").strip()
    db_name = str(secrets_data.get("DB_NAME") or "").strip()
    user = str(secrets_data.get("DB_USER") or "").strip()
    password = secrets_data.get("DB_PASSWORD")

    if not host or not port_raw or not db_name or not user or password is None or str(password) == "":
        raise ValueError("Konfigurasi DB_HOST, DB_PORT, DB_NAME, DB_USER, atau DB_PASSWORD pada Secrets belum lengkap.")

    try:
        port = int(port_raw)
    except ValueError as exc:
        raise ValueError("Konfigurasi DB_PORT pada Secrets harus berupa bilangan bulat.") from exc

    if user.lower() in FORBIDDEN_BI_USERS:
        raise ValueError(f"Akun '{user}' tidak diizinkan untuk dashboard. Gunakan akun read-only.")

    ssl_ca_raw = str(secrets_data.get("DB_SSL_CA_PATH") or "").strip()
    ssl_verify_cert = _parse_bool(secrets_data.get("DB_SSL_VERIFY_CERT"), default=True)
    # Catatan TLS: sertifikat server Railway tidak memiliki SAN sehingga verifikasi identitas hostname dimatikan
    ssl_verify_identity = _parse_bool(secrets_data.get("DB_SSL_VERIFY_IDENTITY"), default=False)

    ssl_ca_path = _resolve_ca_path(ssl_ca_raw) if ssl_ca_raw else None
    if ssl_verify_cert and not ssl_ca_path:
        raise ValueError("DB_SSL_CA_PATH wajib diisi ketika DB_SSL_VERIFY_CERT=true.")

    return {
        "mode": "cloud_secrets",
        "host": host,
        "port": port,
        "user": user,
        "password": str(password),
        "mart_db": db_name,
        "ssl_ca_path": ssl_ca_path,
        "ssl_verify_cert": ssl_verify_cert,
        "ssl_verify_identity": ssl_verify_identity,
    }


def _load_bi_env() -> dict[str, Any]:
    """Explicitly load .env from project root and validate local BI reader settings."""
    if not ENV_PATH.is_file():
        raise FileNotFoundError(f"File konfigurasi .env tidak ditemukan di {ENV_PATH}.")

    load_dotenv(dotenv_path=ENV_PATH, override=False)

    host = (os.getenv("DB_HOST") or "").strip()
    port_raw = (os.getenv("DB_PORT") or "").strip()
    user = (os.getenv("DB_BI_USER") or "").strip()
    password = os.getenv("DB_BI_PASSWORD")
    mart_db = (os.getenv("DB_MART") or "").strip()

    if not host or not port_raw or not user or password is None or not mart_db:
        raise ValueError("Konfigurasi DB_HOST, DB_PORT, DB_BI_USER, DB_BI_PASSWORD, atau DB_MART belum lengkap di .env.")
    if user.lower() in FORBIDDEN_BI_USERS:
        raise ValueError(f"Akun '{user}' tidak diizinkan untuk dashboard. Gunakan akun read-only.")

    return {
        "mode": "local_env",
        "host": host,
        "port": int(port_raw),
        "user": user,
        "password": password,
        "mart_db": mart_db,
        "ssl_ca_path": None,
        "ssl_verify_cert": False,
        "ssl_verify_identity": False,
    }


def load_db_config() -> dict[str, Any]:
    """Prioritize Streamlit Secrets (Cloud); fall back to local .env when Secrets are absent."""
    secrets_data = _read_streamlit_secrets()
    if secrets_data is not None:
        return _load_from_secrets(secrets_data)
    return _load_bi_env()


def build_engine_kwargs(cfg: dict[str, Any]) -> tuple[URL, dict[str, Any]]:
    """Build SQLAlchemy URL and PyMySQL connect_args (including TLS when configured)."""
    url = URL.create(
        drivername="mysql+pymysql",
        username=cfg["user"],
        password=cfg["password"],
        host=cfg["host"],
        port=int(cfg["port"]),
        database=cfg["mart_db"],
        query={"charset": "utf8mb4"},
    )
    connect_args: dict[str, Any] = {}
    if cfg.get("ssl_ca_path") or cfg.get("ssl_verify_cert"):
        ssl_opts: dict[str, Any] = {
            "verify_mode": bool(cfg.get("ssl_verify_cert", True)),
            "check_hostname": bool(cfg.get("ssl_verify_identity", False)),
        }
        if cfg.get("ssl_ca_path"):
            ssl_opts["ca"] = cfg["ssl_ca_path"]
        connect_args["ssl"] = ssl_opts
    return url, connect_args


@st.cache_resource(show_spinner=False)
def get_mart_engine() -> Engine:
    """Create a cached read-only SQLAlchemy PyMySQL engine for mart_db."""
    cfg = load_db_config()
    url, connect_args = build_engine_kwargs(cfg)
    return create_engine(url, connect_args=connect_args, pool_pre_ping=True, future=True)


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
    """Return dynamic ETL completion timestamp in Asia/Makassar (WITA) without exposing credentials."""
    wita_tz = ZoneInfo("Asia/Makassar")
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
                dt_wita = dt_utc.astimezone(wita_tz)
                return {
                    "label": "Data diperbarui",
                    "timestamp": dt_wita.strftime("%d/%m/%Y %H:%M WITA"),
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
                dt_wita = dt_utc.astimezone(wita_tz)
                return {
                    "label": "Batch ETL terakhir",
                    "timestamp": dt_wita.strftime("%d/%m/%Y %H:%M WITA"),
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
            "Gagal terhubung ke database Data Mart. "
            "Pastikan layanan MySQL serta konfigurasi koneksi dan sertifikat SSL tersedia."
        )
        return None
