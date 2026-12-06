"""Isolated Docker restore target guard & post-restore database verification via Login Path."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from typing import Any

from etl.backup_railway import find_mysql_client, is_login_path_configured

ALLOWED_RESTORE_HOST = "127.0.0.1"
ALLOWED_RESTORE_PORT = 3307
DEFAULT_RESTORE_LOGIN_PATH = "bap-restore-test"
DEFAULT_RESTORE_SCHEMAS: tuple[str, ...] = ("staging_db", "dwh_db", "mart_db")
BLOCKED_PROD_HOST_PATTERNS = ("rlwy.net", "railway", "maglev.proxy", "rds.", "amazonaws.com")
EXPECTED_VIEW_DEFINER = "root@localhost"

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
    target_port: int = ALLOWED_RESTORE_PORT,
    confirm_isolated_target: bool,
) -> None:
    """Enforce isolated Docker MySQL target (127.0.0.1:3307) and block Railway/Laragon."""
    if not confirm_isolated_target:
        raise PermissionError(
            "Restore ditolak: wajib menyertakan --confirm-isolated-target untuk lingkungan uji terisolasi."
        )

    host_norm = (target_host or "").strip().lower()
    if not host_norm:
        raise ValueError("Target host restore tidak boleh kosong.")

    if any(pat in host_norm for pat in BLOCKED_PROD_HOST_PATTERNS):
        raise PermissionError(
            f"Restore DITOLAK KERAS: host '{target_host}' teridentifikasi sebagai target produksi Railway/cloud."
        )

    if host_norm != ALLOWED_RESTORE_HOST:
        raise PermissionError(
            f"Restore ditolak: host '{target_host}' tidak diizinkan; "
            f"skenario Docker uji mewajibkan host '{ALLOWED_RESTORE_HOST}'."
        )

    if int(target_port) == 3306:
        raise PermissionError(
            "Restore DITOLAK KERAS: port 3306 dilarang agar tidak menyentuh MySQL Laragon aktif."
        )

    if int(target_port) != ALLOWED_RESTORE_PORT:
        raise PermissionError(
            f"Restore ditolak: port {target_port} tidak diizinkan; "
            f"skenario Docker uji mewajibkan port {ALLOWED_RESTORE_PORT}."
        )

    if not target_schemas or not any(s.strip() for s in target_schemas):
        raise ValueError("Daftar target schema restore tidak boleh kosong.")


def build_mysql_verify_command(
    mysql_bin: str,
    login_path: str,
    sql_query: str,
    *,
    target_host: str = ALLOWED_RESTORE_HOST,
    target_port: int = ALLOWED_RESTORE_PORT,
) -> list[str]:
    """Build mysql.exe command with explicit --host, --port, and --protocol=tcp."""
    if (target_host or "").strip().lower() != ALLOWED_RESTORE_HOST or int(target_port) != ALLOWED_RESTORE_PORT:
        raise PermissionError(
            f"Target verifikasi ditolak: wajib {ALLOWED_RESTORE_HOST}:{ALLOWED_RESTORE_PORT}."
        )

    if not sql_query.strip().upper().startswith("SELECT "):
        raise ValueError("Hanya query SELECT read-only yang diizinkan untuk verifikasi restore.")

    return [
        mysql_bin,
        f"--login-path={login_path}",
        f"--host={ALLOWED_RESTORE_HOST}",
        f"--port={ALLOWED_RESTORE_PORT}",
        "--protocol=tcp",
        "--batch",
        "--raw",
        "-N",
        "-e",
        sql_query,
    ]


def _run_mysql_query_via_login_path(
    mysql_bin: str,
    login_path: str,
    sql_query: str,
    *,
    target_host: str = ALLOWED_RESTORE_HOST,
    target_port: int = ALLOWED_RESTORE_PORT,
) -> list[list[str]]:
    """Execute a read-only SELECT query via mysql.exe --login-path with explicit host/port/protocol."""
    cmd = build_mysql_verify_command(
        mysql_bin,
        login_path,
        sql_query,
        target_host=target_host,
        target_port=target_port,
    )
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"Query verifikasi restore gagal (code={proc.returncode}).")
    rows: list[list[str]] = []
    for line in (proc.stdout or "").splitlines():
        if line.strip():
            rows.append(line.split("\t"))
    return rows


def verify_restored_databases(
    login_path: str = DEFAULT_RESTORE_LOGIN_PATH,
    schema_prefix: str = "",
    *,
    target_host: str = ALLOWED_RESTORE_HOST,
    target_port: int = ALLOWED_RESTORE_PORT,
    query_runner: Any = None,
) -> dict[str, Any]:
    """Verify server identity, 3 DBs, 16 physical tables, 3 views (DEFINER), and 6 row counts."""
    lp_clean = (login_path or "").strip()
    if not lp_clean:
        raise ValueError("Login Path untuk verifikasi restore tidak boleh kosong.")
    if lp_clean == "railway-backup":
        raise PermissionError(
            "Login Path 'railway-backup' dilarang untuk verifikasi restore; gunakan 'bap-restore-test'."
        )
    if (target_host or "").strip().lower() != ALLOWED_RESTORE_HOST or int(target_port) != ALLOWED_RESTORE_PORT:
        raise PermissionError(
            f"Target verifikasi ditolak: wajib {ALLOWED_RESTORE_HOST}:{ALLOWED_RESTORE_PORT}."
        )

    runner = query_runner
    if runner is None:
        if not is_login_path_configured(lp_clean):
            raise RuntimeError(
                f"Login Path '{lp_clean}' belum dikonfigurasi. Buat terlebih dahulu dengan mysql_config_editor."
            )
        mysql_bin = find_mysql_client("mysql")
        runner = lambda sql: _run_mysql_query_via_login_path(
            mysql_bin,
            lp_clean,
            sql,
            target_host=target_host,
            target_port=target_port,
        )

    # 1. Verify server version and identity (read-only SELECT)
    server_rows = runner("SELECT VERSION(), @@hostname, @@port, CURRENT_USER()")
    if not server_rows or len(server_rows[0]) < 4:
        raise RuntimeError("Gagal membaca versi dan identitas server MySQL target restore.")
    server_info = {
        "version": server_rows[0][0],
        "hostname": server_rows[0][1],
        "internal_port": server_rows[0][2],
        "current_user": server_rows[0][3],
    }

    schema_map = {base: f"{schema_prefix}{base}" for base in DEFAULT_RESTORE_SCHEMAS}
    schemas_in = ", ".join(f"'{s}'" for s in schema_map.values())

    # 2. Check 3 databases exist
    found_dbs = {
        r[0].lower()
        for r in runner(f"SELECT SCHEMA_NAME FROM information_schema.SCHEMATA WHERE SCHEMA_NAME IN ({schemas_in})")
    }
    missing_dbs = [s for s in schema_map.values() if s.lower() not in found_dbs]
    if missing_dbs:
        raise RuntimeError(f"Database hasil restore tidak lengkap; hilang: {missing_dbs}")

    # 3. Check 16 physical tables and 3 views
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

    # 4. Verify DEFINER root@localhost on all 3 Data Mart views (read-only)
    mart_schema = schema_map["mart_db"]
    definer_rows = runner(
        f"SELECT TABLE_NAME, DEFINER, SECURITY_TYPE FROM information_schema.VIEWS "
        f"WHERE TABLE_SCHEMA = '{mart_schema}'"
    )
    view_definers: dict[str, dict[str, str]] = {}
    for vname, definer, sec_type in definer_rows:
        view_definers[vname.lower()] = {"definer": definer, "security_type": sec_type}

    bad_definers: list[str] = []
    for expected_view in sorted(EXPECTED_VIEWS["mart_db"]):
        info = view_definers.get(expected_view)
        if not info or info["definer"].lower() != EXPECTED_VIEW_DEFINER:
            actual_def = info["definer"] if info else "MISSING"
            bad_definers.append(f"{mart_schema}.{expected_view} (definer={actual_def})")
    if bad_definers:
        raise RuntimeError(
            f"DEFINER view tidak sesuai (wajib {EXPECTED_VIEW_DEFINER}): {bad_definers}"
        )

    # 5. Verify row counts of 6 main tables and Data Mart views
    row_counts: dict[str, int] = {}
    for base_db, obj_name in KEY_ROW_COUNT_OBJECTS:
        sch = schema_map[base_db]
        cnt_rows = runner(f"SELECT COUNT(*) FROM `{sch}`.`{obj_name}`")
        row_counts[f"{sch}.{obj_name}"] = int(cnt_rows[0][0]) if cnt_rows else 0

    return {
        "target": f"{ALLOWED_RESTORE_HOST}:{ALLOWED_RESTORE_PORT}",
        "login_path": lp_clean,
        "server_info": server_info,
        "databases_verified": list(schema_map.values()),
        "table_counts": {sch: len(tbls) for sch, tbls in actual_tables.items()},
        "view_counts": {sch: len(vws) for sch, vws in actual_views.items()},
        "view_definers": view_definers,
        "row_counts": row_counts,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Isolated Docker Restore Target Guard & Verification")
    parser.add_argument("--target-host", default=ALLOWED_RESTORE_HOST, help="Host instance MySQL uji (wajib 127.0.0.1).")
    parser.add_argument("--target-port", type=int, default=ALLOWED_RESTORE_PORT, help="Port host instance MySQL uji (wajib 3307).")
    parser.add_argument("--schemas", nargs="+", default=list(DEFAULT_RESTORE_SCHEMAS))
    parser.add_argument("--login-path", default=DEFAULT_RESTORE_LOGIN_PATH, help="MySQL Login Path khusus uji restore.")
    parser.add_argument("--schema-prefix", default="", help="Prefix skema pada instance uji (default kosong).")
    parser.add_argument("--confirm-isolated-target", action="store_true")
    parser.add_argument("--verify-db", action="store_true", help="Jalankan verifikasi tabel, view, DEFINER, dan baris via Login Path.")
    args = parser.parse_args()

    validate_restore_target(
        args.target_host,
        args.schemas,
        target_port=args.target_port,
        confirm_isolated_target=bool(args.confirm_isolated_target),
    )
    print(
        f"[RESTORE GUARD PASS] Target '{args.target_host}:{args.target_port}' "
        f"({args.schemas}) valid sebagai lingkungan uji Docker terisolasi."
    )

    if args.verify_db:
        summary = verify_restored_databases(
            login_path=args.login_path,
            schema_prefix=args.schema_prefix,
            target_host=args.target_host,
            target_port=args.target_port,
        )
        print("[RESTORE VERIFY OK]", json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
