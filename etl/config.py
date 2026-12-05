"""Configuration loader and validator for Borneo Auto Prima DWH ETL (Local & Railway)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent
ENV_PATH: Path = PROJECT_ROOT / ".env"
RAW_DATA_DIR: Path = PROJECT_ROOT / "data" / "raw"

VALID_LOG_LEVELS = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
VALID_TARGETS = {"local", "railway"}
FORBIDDEN_ETL_USERS = {"root", "streamlit_reader", "bi_reader"}


@dataclass(frozen=True)
class Settings:
    """Validated runtime settings loaded from the project .env file."""

    etl_target: str
    db_host: str
    db_port: int
    db_etl_user: str
    db_etl_password: str
    db_staging: str
    db_dwh: str
    db_mart: str
    ssl_ca_path: str | None
    ssl_verify_cert: bool
    ssl_verify_identity: bool
    reference_year: int
    country_ref: str
    retry_max: int
    retry_delay_seconds: int
    etl_log_level: str

    def __repr__(self) -> str:
        return (
            f"Settings(etl_target={self.etl_target!r}, db_host={self.db_host!r}, "
            f"db_port={self.db_port}, db_etl_user={self.db_etl_user!r}, "
            f"db_etl_password='***', db_staging={self.db_staging!r}, "
            f"db_dwh={self.db_dwh!r}, db_mart={self.db_mart!r}, "
            f"ssl_verify_cert={self.ssl_verify_cert}, "
            f"ssl_verify_identity={self.ssl_verify_identity}, "
            f"reference_year={self.reference_year}, country_ref={self.country_ref!r}, "
            f"retry_max={self.retry_max}, retry_delay_seconds={self.retry_delay_seconds}, "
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


def _parse_bool(env_name: str, default: bool) -> bool:
    raw = os.getenv(env_name)
    if raw is None or not raw.strip():
        return default
    norm = raw.strip().lower()
    if norm in {"true", "1", "yes", "on"}:
        return True
    if norm in {"false", "0", "no", "off"}:
        return False
    raise ValueError(f"Konfigurasi boolean '{env_name}' tidak valid: {raw!r}.")


def _resolve_ca_path(raw_path: str) -> str:
    candidate = Path(raw_path.strip())
    if not candidate.is_absolute():
        candidate = (PROJECT_ROOT / candidate).resolve()
    if not candidate.is_file():
        raise FileNotFoundError(f"Sertifikat CA SSL tidak ditemukan di: {candidate}")
    return str(candidate)


def get_settings(
    env_path: Path | None = None,
    target: str | None = None,
) -> Settings:
    """Load and validate ETL settings for target 'local' (default) or 'railway'."""
    target_env = env_path or ENV_PATH
    if target_env.is_file():
        load_dotenv(dotenv_path=target_env, override=False)
    elif env_path is not None:
        raise FileNotFoundError(f"File konfigurasi .env tidak ditemukan di: {target_env}")

    etl_target = (target or os.getenv("ETL_TARGET") or "local").strip().lower()
    if etl_target not in VALID_TARGETS:
        raise ValueError(
            f"ETL_TARGET tidak valid: {etl_target!r}. Pilih salah satu dari {sorted(VALID_TARGETS)}."
        )

    if etl_target == "railway":
        db_host = _require_non_empty("RAILWAY_DB_HOST")
        db_port = _require_int("RAILWAY_DB_PORT", min_value=1, max_value=65535)
        db_etl_user = _require_non_empty("RAILWAY_DB_ETL_USER")
        db_etl_password_raw = os.getenv("RAILWAY_DB_ETL_PASSWORD")
        if db_etl_password_raw is None or not db_etl_password_raw:
            raise ValueError("Konfigurasi wajib 'RAILWAY_DB_ETL_PASSWORD' kosong atau belum diatur.")
        db_staging = (os.getenv("RAILWAY_DB_STAGING") or "staging_db").strip()
        db_dwh = (os.getenv("RAILWAY_DB_DWH") or "dwh_db").strip()
        db_mart = (os.getenv("RAILWAY_DB_MART") or "mart_db").strip()

        ssl_ca_raw = (os.getenv("RAILWAY_SSL_CA_PATH") or "dashboard/certs/railway-ca.pem").strip()
        ssl_verify_cert = _parse_bool("RAILWAY_SSL_VERIFY_CERT", default=True)
        # Sertifikat server Railway tidak memiliki SAN sehingga verifikasi identitas hostname dimatikan
        ssl_verify_identity = _parse_bool("RAILWAY_SSL_VERIFY_IDENTITY", default=False)
        ssl_ca_path = _resolve_ca_path(ssl_ca_raw) if ssl_ca_raw else None
        if ssl_verify_cert and not ssl_ca_path:
            raise ValueError("RAILWAY_SSL_CA_PATH wajib diisi ketika RAILWAY_SSL_VERIFY_CERT=true.")
    else:
        db_host = _require_non_empty("DB_HOST")
        db_port = _require_int("DB_PORT", min_value=1, max_value=65535)
        db_etl_user = _require_non_empty("DB_ETL_USER")
        db_etl_password_raw = os.getenv("DB_ETL_PASSWORD")
        if db_etl_password_raw is None:
            raise ValueError("Konfigurasi wajib 'DB_ETL_PASSWORD' belum diatur di .env.")
        db_staging = _require_non_empty("DB_STAGING")
        db_dwh = _require_non_empty("DB_DWH")
        db_mart = _require_non_empty("DB_MART")
        ssl_ca_path = None
        ssl_verify_cert = False
        ssl_verify_identity = False

    if db_etl_user.lower() in FORBIDDEN_ETL_USERS:
        raise ValueError(
            f"Akun ETL tidak boleh menggunakan '{db_etl_user}'. Gunakan akun ETL khusus (etl_user)."
        )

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
        etl_target=etl_target,
        db_host=db_host,
        db_port=db_port,
        db_etl_user=db_etl_user,
        db_etl_password=db_etl_password_raw,
        db_staging=db_staging,
        db_dwh=db_dwh,
        db_mart=db_mart,
        ssl_ca_path=ssl_ca_path,
        ssl_verify_cert=ssl_verify_cert,
        ssl_verify_identity=ssl_verify_identity,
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
