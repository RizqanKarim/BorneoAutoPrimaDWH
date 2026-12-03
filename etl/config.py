"""Configuration loader and validator for Borneo Auto Prima DWH ETL."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent
ENV_PATH: Path = PROJECT_ROOT / ".env"
RAW_DATA_DIR: Path = PROJECT_ROOT / "data" / "raw"

VALID_LOG_LEVELS = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
FORBIDDEN_ETL_USERS = {"root", "streamlit_reader", "bi_reader"}


@dataclass(frozen=True)
class Settings:
    """Validated runtime settings loaded from the project .env file."""

    db_host: str
    db_port: int
    db_etl_user: str
    db_etl_password: str
    db_staging: str
    db_dwh: str
    db_mart: str
    reference_year: int
    country_ref: str
    retry_max: int
    retry_delay_seconds: int
    etl_log_level: str

    def __repr__(self) -> str:
        return (
            f"Settings(db_host={self.db_host!r}, db_port={self.db_port}, "
            f"db_etl_user={self.db_etl_user!r}, db_etl_password='***', "
            f"db_staging={self.db_staging!r}, db_dwh={self.db_dwh!r}, "
            f"db_mart={self.db_mart!r}, reference_year={self.reference_year}, "
            f"country_ref={self.country_ref!r}, retry_max={self.retry_max}, "
            f"retry_delay_seconds={self.retry_delay_seconds}, "
            f"etl_log_level={self.etl_log_level!r})"
        )


def _require_non_empty(env_name: str) -> str:
    value = os.getenv(env_name)
    if value is None or not value.strip():
        raise ValueError(f"Konfigurasi wajib '{env_name}' kosong atau belum diatur di .env.")
    return value.strip()


def _require_int(env_name: str, min_value: int | None = None, max_value: int | None = None) -> int:
    raw = _require_non_empty(env_name)
    try:
        parsed = int(raw)
    except ValueError as exc:
        raise ValueError(f"Konfigurasi '{env_name}' harus berupa bilangan bulat, bukan {raw!r}.") from exc
    if min_value is not None and parsed < min_value:
        raise ValueError(f"Konfigurasi '{env_name}' harus >= {min_value}, nilai saat ini: {parsed}.")
    if max_value is not None and parsed > max_value:
        raise ValueError(f"Konfigurasi '{env_name}' harus <= {max_value}, nilai saat ini: {parsed}.")
    return parsed


def get_settings(env_path: Path | None = None) -> Settings:
    """Load and validate ETL settings from an explicit .env file path."""
    target_env = env_path or ENV_PATH
    if not target_env.is_file():
        raise FileNotFoundError(
            f"File konfigurasi .env tidak ditemukan di: {target_env}"
        )

    load_dotenv(dotenv_path=target_env, override=False)

    db_host = _require_non_empty("DB_HOST")
    db_port = _require_int("DB_PORT", min_value=1, max_value=65535)
    db_etl_user = _require_non_empty("DB_ETL_USER")
    if db_etl_user.lower() in FORBIDDEN_ETL_USERS:
        raise ValueError(
            f"DB_ETL_USER tidak boleh menggunakan akun '{db_etl_user}'. Gunakan akun ETL khusus (etl_user)."
        )

    # Password ETL boleh dicek keberadaannya; tidak boleh None
    db_etl_password_raw = os.getenv("DB_ETL_PASSWORD")
    if db_etl_password_raw is None:
        raise ValueError("Konfigurasi wajib 'DB_ETL_PASSWORD' belum diatur di .env.")

    db_staging = _require_non_empty("DB_STAGING")
    db_dwh = _require_non_empty("DB_DWH")
    db_mart = _require_non_empty("DB_MART")

    reference_year = _require_int("REFERENCE_YEAR", min_value=1924, max_value=2100)
    country_ref = _require_non_empty("COUNTRY_REF")
    retry_max = _require_int("RETRY_MAX", min_value=0, max_value=20)
    retry_delay_seconds = _require_int("RETRY_DELAY_SECONDS", min_value=0, max_value=3600)

    etl_log_level = _require_non_empty("ETL_LOG_LEVEL").upper()
    if etl_log_level not in VALID_LOG_LEVELS:
        raise ValueError(
            f"ETL_LOG_LEVEL tidak valid: {etl_log_level!r}. Pilih salah satu dari {sorted(VALID_LOG_LEVELS)}."
        )

    return Settings(
        db_host=db_host,
        db_port=db_port,
        db_etl_user=db_etl_user,
        db_etl_password=db_etl_password_raw,
        db_staging=db_staging,
        db_dwh=db_dwh,
        db_mart=db_mart,
        reference_year=reference_year,
        country_ref=country_ref,
        retry_max=retry_max,
        retry_delay_seconds=retry_delay_seconds,
        etl_log_level=etl_log_level,
    )


if __name__ == "__main__":
    cfg = get_settings()
    print("[CONFIG OK]", cfg)
    print("PROJECT_ROOT:", PROJECT_ROOT)
    print("RAW_DATA_DIR:", RAW_DATA_DIR)
