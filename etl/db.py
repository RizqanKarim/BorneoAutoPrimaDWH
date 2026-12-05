"""Database engine factory and connection verification for Borneo Auto Prima ETL."""

from __future__ import annotations

from typing import Any

from sqlalchemy import Engine, URL, create_engine, text

from etl.config import Settings, get_settings


def build_etl_engine_kwargs(
    database_name: str,
    settings: Settings | None = None,
) -> tuple[URL, dict[str, Any]]:
    """Build SQLAlchemy URL and PyMySQL connect_args (including TLS for Railway)."""
    cfg = settings or get_settings()
    url = URL.create(
        drivername="mysql+pymysql",
        username=cfg.db_etl_user,
        password=cfg.db_etl_password,
        host=cfg.db_host,
        port=cfg.db_port,
        database=database_name,
        query={"charset": "utf8mb4"},
    )
    connect_args: dict[str, Any] = {}
    if cfg.ssl_ca_path or cfg.ssl_verify_cert:
        ssl_opts: dict[str, Any] = {
            "verify_mode": bool(cfg.ssl_verify_cert),
            "check_hostname": bool(cfg.ssl_verify_identity),
        }
        if cfg.ssl_ca_path:
            ssl_opts["ca"] = cfg.ssl_ca_path
        connect_args["ssl"] = ssl_opts
    return url, connect_args


def create_etl_engine(database_name: str, settings: Settings | None = None) -> Engine:
    """Create a SQLAlchemy PyMySQL engine for the ETL account without logging secrets."""
    cfg = settings or get_settings()
    url, connect_args = build_etl_engine_kwargs(database_name, cfg)
    return create_engine(url, connect_args=connect_args, pool_pre_ping=True, future=True)


def get_staging_engine(settings: Settings | None = None) -> Engine:
    """Return a SQLAlchemy engine connected to staging_db as the ETL user."""
    cfg = settings or get_settings()
    return create_etl_engine(cfg.db_staging, cfg)


def get_dwh_engine(settings: Settings | None = None) -> Engine:
    """Return a SQLAlchemy engine connected to dwh_db as the ETL user."""
    cfg = settings or get_settings()
    return create_etl_engine(cfg.db_dwh, cfg)


def dispose_engine(engine: Engine | None) -> None:
    """Safely dispose a SQLAlchemy engine and close pooled connections."""
    if engine is not None:
        engine.dispose()


def test_connection(engine: Engine, expected_db: str | None = None) -> dict[str, Any]:
    """Verify connectivity, active database, current user, and active role."""
    with engine.connect() as conn:
        ping = conn.execute(text("SELECT 1")).scalar_one()
        active_db = conn.execute(text("SELECT DATABASE()")).scalar_one()
        current_user = conn.execute(text("SELECT CURRENT_USER()")).scalar_one()
        current_role = conn.execute(text("SELECT CURRENT_ROLE()")).scalar_one()

    if expected_db is not None and active_db != expected_db:
        raise RuntimeError(
            f"Database aktif '{active_db}' tidak sesuai dengan target '{expected_db}'."
        )

    if str(current_user).lower().startswith("root@"):
        raise RuntimeError("Koneksi ETL dilarang menggunakan akun root.")

    if "role_etl" not in str(current_role):
        raise RuntimeError(
            f"Role aktif '{current_role}' tidak memuat 'role_etl'."
        )

    return {
        "ping": ping,
        "database": active_db,
        "current_user": current_user,
        "current_role": current_role,
    }


def test_etl_connections(settings: Settings | None = None) -> dict[str, dict[str, Any]]:
    """Test both staging_db and dwh_db connections using the ETL account."""
    cfg = settings or get_settings()
    results: dict[str, dict[str, Any]] = {}

    stg_engine = get_staging_engine(cfg)
    try:
        results["staging_db"] = test_connection(stg_engine, expected_db=cfg.db_staging)
    finally:
        dispose_engine(stg_engine)

    dwh_engine = get_dwh_engine(cfg)
    try:
        results["dwh_db"] = test_connection(dwh_engine, expected_db=cfg.db_dwh)
    finally:
        dispose_engine(dwh_engine)

    return results


if __name__ == "__main__":
    summary = test_etl_connections()
    for target, info in summary.items():
        print(
            f"[DB OK] {target}: ping={info['ping']}, "
            f"database={info['database']}, "
            f"current_user={info['current_user']}, "
            f"current_role={info['current_role']}"
        )
