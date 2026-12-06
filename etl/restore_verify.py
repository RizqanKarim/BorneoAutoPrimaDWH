"""Isolated restore target guard & post-restore database verification via Login Path."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from typing import Any

from etl.backup_railway import find_mysql_client, is_login_path_configured

BLOCKED_PROD_HOST_PATTERNS = ("rlwy.net", "railway", "maglev.proxy")
PROTECTED_ACTIVE_SCHEMAS = {"staging_db", "dwh_db", "mart_db"}

EXPECTED_TABLES: dict[str, set[str]] = {
    "staging_db": {
        "staging_unit_raw",
        "staging_bbm_raw",
        "staging_unit_rejected",
        "staging_unit_clean",
        "staging_bbm_clean",
    },
    "dwh_db": {
        "etl_audit_log",
        "dim_waktu",
        "dim_mobil",
        "dim_negara",
        "dim_tingkat_harga",
        "dim_transmisi",
        "dim_kepemilikan",
        "dim_asuransi",
        "fact_unit_mobil",
        "fact_harga_bbm",
        "fact_biaya_bbm_unit",
    },
    "mart_db": set(),
}

EXPECTED_VIEWS: dict[str, set[str]] = {
    "mart_db": {
        "vw_mart_inventaris",
        "vw_mart_harga_bbm",
        "vw_mart_biaya_bbm_unit",
    }
}

KEY_ROW_COUNT_OBJECTS: tuple[tuple[str, str], ...] = (
    ("dwh_db", "fact_unit_mobil"),
    ("dwh_db", "fact_harga_bbm"),
    ("dwh_db", "fact_biaya_bbm_unit"),
    ("mart_db", "vw_mart_inventaris"),
    ("mart_db", "vw_mart_harga_bbm"),
    ("mart_db", "vw_mart_biaya_bbm_unit"),
)


def validate_restore_target(
    target_host: str,
    target_schemas: list[str] | tuple[str, ...],
    *,
    confirm_isolated_target: bool,
) -> None:
    """Reject any production Railway host or active local database target."""
    if not confirm_isolated_target:
        raise PermissionError(
            "Restore ditolak: wajib menyertakan --confirm-isolated-target untuk lingkungan uji terisolasi."
        )

    host_norm = (target_host or "").strip().lower()
    if not host_norm:
        raise ValueError("Target host restore tidak boleh kosong.")

    if any(pat in host_norm for pat in BLOCKED_PROD_HOST_PATTERNS):
        raise PermissionError(
            f"Restore DITOLAK KERAS: host '{target_host}' teridentifikasi sebagai target produksi Railway."
        )

    overlap = {s.strip().lower() for s in target_schemas} & PROTECTED_ACTIVE_SCHEMAS
    if overlap and host_norm in {"127.0.0.1", "localhost"}:
        raise PermissionError(
            f"Restore ditolak: skema {sorted(overlap)} pada '{target_host}' adalah database aktif. "
            "Gunakan instance MySQL terisolasi (port/container terpisah) atau nama skema uji terpisah."
        )


def _run_mysql_query_via_login_path(
    mysql_bin: str,
    login_path: str,
    sql_query: str,
) -> list[list[str]]:
    """Execute a read-only SELECT query via mysql.exe --login-path without password on CLI."""
    cmd = [
        mysql_bin,
        f"--login-path={login_path}",
        "--batch",
        "--raw",
        "-N",
        "-e",
        sql_query,
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"Query verifikasi restore gagal (code={proc.returncode}).")
    rows: list[list[str]] = []
    for line in (proc.stdout or "").splitlines():
        if line.strip():
            rows.append(line.split("\t"))
    return rows


def verify_restored_databases(
    login_path: str,
    schema_prefix: str = "",
    *,
    query_runner: Any = None,
) -> dict[str, Any]:
    """Verify 3 databases, 16 physical tables, 3 views, object names, and main row counts."""
    runner = query_runner
    if runner is None:
        if not is_login_path_configured(login_path):
            raise RuntimeError(
                f"Login Path '{login_path}' belum dikonfigurasi. Buat terlebih dahulu dengan mysql_config_editor."
            )
        mysql_bin = find_mysql_client("mysql")
        runner = lambda sql: _run_mysql_query_via_login_path(mysql_bin, login_path, sql)

    schema_map = {base: f"{schema_prefix}{base}" for base in ("staging_db", "dwh_db", "mart_db")}
    schemas_in = ", ".join(f"'{s}'" for s in schema_map.values())

    # 1. Check 3 databases exist
    found_dbs = {
        r[0].lower()
        for r in runner(f"SELECT SCHEMA_NAME FROM information_schema.SCHEMATA WHERE SCHEMA_NAME IN ({schemas_in})")
    }
    missing_dbs = [s for s in schema_map.values() if s.lower() not in found_dbs]
    if missing_dbs:
        raise RuntimeError(f"Database hasil restore tidak lengkap; hilang: {missing_dbs}")

    # 2. Check physical tables and views
    tbl_rows = runner(
        f"SELECT TABLE_SCHEMA, TABLE_NAME, TABLE_TYPE FROM information_schema.TABLES "
        f"WHERE TABLE_SCHEMA IN ({schemas_in})"
    )
    actual_tables: dict[str, set[str]] = {s: set() for s in schema_map.values()}
    actual_views: dict[str, set[str]] = {s: set() for s in schema_map.values()}
    for sch, name, ttype in tbl_rows:
        if ttype == "BASE TABLE":
            actual_tables.setdefault(sch, set()).add(name.lower())
        elif ttype == "VIEW":
            actual_views.setdefault(sch, set()).add(name.lower())

    missing_objects: list[str] = []
    for base, expected in EXPECTED_TABLES.items():
        sch = schema_map[base]
        diff = expected - actual_tables.get(sch, set())
        missing_objects.extend(f"{sch}.{obj}" for obj in sorted(diff))

    for base, expected_v in EXPECTED_VIEWS.items():
        sch = schema_map[base]
        diff_v = expected_v - actual_views.get(sch, set())
        missing_objects.extend(f"{sch}.{obj}" for obj in sorted(diff_v))

    if missing_objects:
        raise RuntimeError(f"Objek penting hasil restore hilang: {missing_objects}")

    # 3. Verify row counts of main tables and 3 Data Mart views
    row_counts: dict[str, int] = {}
    for base_db, obj_name in KEY_ROW_COUNT_OBJECTS:
        sch = schema_map[base_db]
        cnt_rows = runner(f"SELECT COUNT(*) FROM `{sch}`.`{obj_name}`")
        row_counts[f"{sch}.{obj_name}"] = int(cnt_rows[0][0]) if cnt_rows else 0

    return {
        "databases_verified": list(schema_map.values()),
        "table_counts": {sch: len(tbls) for sch, tbls in actual_tables.items()},
        "view_counts": {sch: len(vws) for sch, vws in actual_views.items()},
        "row_counts": row_counts,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Isolated Restore Target Guard & Verification")
    parser.add_argument("--target-host", required=True, help="Host instance MySQL uji terisolasi.")
    parser.add_argument("--schemas", nargs="+", default=["test_staging_db", "test_dwh_db", "test_mart_db"])
    parser.add_argument("--login-path", default="railway-restore-test", help="MySQL Login Path khusus uji restore.")
    parser.add_argument("--schema-prefix", default="test_", help="Prefix skema pada instance uji.")
    parser.add_argument("--confirm-isolated-target", action="store_true")
    parser.add_argument("--verify-db", action="store_true", help="Jalankan verifikasi tabel, view, dan baris via Login Path.")
    args = parser.parse_args()

    validate_restore_target(
        args.target_host,
        args.schemas,
        confirm_isolated_target=bool(args.confirm_isolated_target),
    )
    print(f"[RESTORE GUARD PASS] Target '{args.target_host}' ({args.schemas}) valid sebagai lingkungan uji terisolasi.")

    if args.verify_db:
        summary = verify_restored_databases(login_path=args.login_path, schema_prefix=args.schema_prefix)
        print("[RESTORE VERIFY OK]", json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
