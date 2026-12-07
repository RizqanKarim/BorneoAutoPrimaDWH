"""Safe local unit tests for Scheduling ETL, Backup/LoginPath, Retention, and Restore Guard."""

from __future__ import annotations

import gzip
import os
import tempfile
import time
import unittest
from pathlib import Path

import pymysql
from sqlalchemy.exc import OperationalError as SAOperationalError

from etl.backup_railway import (
    BackupConfig,
    apply_retention,
    build_mysql_ping_command,
    build_mysqldump_command,
    verify_backup_file,
    verify_gzip_integrity,
)
from etl.config import Settings, get_settings
from etl.restore_verify import (
    DEFAULT_RESTORE_LOGIN_PATH,
    build_mysql_verify_command,
    validate_restore_target,
    verify_restored_databases,
)
from etl.scheduler_runner import is_transient_error, release_lock, run_scheduled_etl, sanitize_error_message


def _dummy_settings(target: str = "railway", retry_max: int = 3) -> Settings:
    return Settings(
        etl_target=target,
        db_host="mock.host",
        db_port=38880,
        db_etl_user="etl_user",
        db_etl_password="mock_password_123",
        db_staging="staging_db",
        db_dwh="dwh_db",
        db_mart="mart_db",
        ssl_ca_path=None,
        ssl_verify_cert=True,
        ssl_verify_identity=False,
        reference_year=2024,
        country_ref="Indonesia",
        retry_max=retry_max,
        retry_delay_seconds=0,
        etl_log_level="INFO",
    )


class TestOperations(unittest.TestCase):
    def test_env_parser_without_secrets(self) -> None:
        cfg = get_settings()
        self.assertEqual(cfg.etl_target, "local")
        self.assertNotIn(cfg.db_etl_password, repr(cfg))

    def test_target_selection_local_and_railway(self) -> None:
        mock_env = {
            "ETL_TARGET": "railway",
            "RAILWAY_DB_HOST": "maglev.proxy.rlwy.net",
            "RAILWAY_DB_PORT": "38880",
            "RAILWAY_DB_ETL_USER": "etl_user",
            "RAILWAY_DB_ETL_PASSWORD": "mock#Pass:123",
            "RAILWAY_SSL_CA_PATH": "dashboard/certs/railway-ca.pem",
        }
        saved = {k: os.environ.get(k) for k in mock_env}
        try:
            os.environ.update(mock_env)
            cfg_rw = get_settings()
            self.assertEqual(cfg_rw.etl_target, "railway")
            self.assertTrue(cfg_rw.ssl_verify_cert)
            self.assertFalse(cfg_rw.ssl_verify_identity)
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v

    def test_scheduler_dry_run_and_lock_and_no_password_in_log(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            lock_p = tmp_path / "etl.lock"
            log_p = tmp_path / "schedule.log"
            calls: list[tuple[bool, str | None]] = []

            def fake_pipeline(*, apply: bool = False, target: str | None = None) -> int:
                calls.append((apply, target))
                return 0

            rc = run_scheduled_etl(
                target="railway",
                mode="dry-run",
                pipeline_fn=fake_pipeline,
                sleep_fn=lambda _: None,
                lock_path=lock_p,
                log_path=log_p,
                settings=_dummy_settings(),
            )
            self.assertEqual(rc, 0)
            self.assertEqual(calls, [(False, "railway")])
            self.assertFalse(lock_p.exists())
            log_text = log_p.read_text(encoding="utf-8")
            self.assertNotIn("mock_password_123", log_text)
            self.assertIn('"status": "SUCCESS"', log_text)

    def test_scheduler_captures_last_batch_on_skip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            log_p = tmp_path / "schedule.log"
            calls: list[tuple[bool, str | None]] = []

            def skipped_pipeline(*, apply: bool = False, target: str | None = None) -> int:
                calls.append((apply, target))
                print("[SKIP] Identical completed batch (last_batch=BATCH_20261207_100018_UTC)")
                return 0

            rc = run_scheduled_etl(
                target="railway",
                mode="apply",
                pipeline_fn=skipped_pipeline,
                sleep_fn=lambda _: None,
                lock_path=tmp_path / "etl.lock",
                log_path=log_p,
                settings=_dummy_settings(),
            )

            self.assertEqual(rc, 0)
            self.assertEqual(calls, [(True, "railway")])
            log_text = log_p.read_text(encoding="utf-8")
            self.assertIn('"batch_id": "BATCH_20261207_100018_UTC"', log_text)
            self.assertIn('"status": "SUCCESS"', log_text)


    def test_retry_only_for_transient_errors(self) -> None:
        transient = SAOperationalError(
            "SELECT 1", {}, pymysql.err.OperationalError(2006, "MySQL server has gone away")
        )
        perm_denied = SAOperationalError(
            "SELECT 1", {}, pymysql.err.OperationalError(1045, "Access denied")
        )
        lock_timeout = SAOperationalError(
            "SELECT 1", {}, pymysql.err.OperationalError(1205, "Lock wait timeout exceeded")
        )
        deadlock = SAOperationalError(
            "SELECT 1", {}, pymysql.err.OperationalError(1213, "Deadlock found")
        )
        self.assertTrue(is_transient_error(transient))
        self.assertFalse(is_transient_error(perm_denied))
        self.assertFalse(is_transient_error(lock_timeout))
        self.assertFalse(is_transient_error(deadlock))
        self.assertFalse(is_transient_error(ValueError("bad config")))

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            lock_p = tmp_path / "etl.lock"
            log_p = tmp_path / "schedule.log"
            attempts = {"n": 0}

            def flaky_pipeline(*, apply: bool = False, target: str | None = None) -> int:
                attempts["n"] += 1
                if attempts["n"] < 3:
                    raise transient
                print("=== DRY-RUN REPORT | batch_id=BATCH_20261206_010000_UTC ===")
                return 0

            rc = run_scheduled_etl(
                target="railway",
                mode="dry-run",
                pipeline_fn=flaky_pipeline,
                sleep_fn=lambda _: None,
                lock_path=lock_p,
                log_path=log_p,
                settings=_dummy_settings(retry_max=3),
            )
            self.assertEqual(rc, 0)
            self.assertEqual(attempts["n"], 3)
            log_text = log_p.read_text(encoding="utf-8")
            self.assertIn("BATCH_20261206_010000_UTC", log_text)

    def test_lock_prevents_concurrent_and_only_owner_releases(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            lock_p = Path(tmp) / "etl.lock"
            lock_p.write_text("pid=999999 started_utc=2026-12-06T00:00:00+00:00\n", encoding="utf-8")

            # Active PID blocks new run
            with self.assertRaises(RuntimeError):
                run_scheduled_etl(
                    target="railway",
                    mode="dry-run",
                    pipeline_fn=lambda **_: 0,
                    pid_checker=lambda pid: pid == 999999,
                    lock_path=lock_p,
                    log_path=Path(tmp) / "sched.log",
                    settings=_dummy_settings(),
                )
            # Non-owner cannot release lock
            self.assertFalse(release_lock(lock_p, owner_pid=12345))
            self.assertTrue(lock_p.exists())
            # Owner can release lock
            self.assertTrue(release_lock(lock_p, owner_pid=999999))
            self.assertFalse(lock_p.exists())

    def test_error_sanitization_hides_credentials(self) -> None:
        exc = RuntimeError("Failed connecting to mysql+pymysql://etl_user:SuperSecret@host:3306/dwh_db password=abc")
        sanitized = sanitize_error_message(exc)
        self.assertNotIn("SuperSecret", sanitized)
        self.assertNotIn("password=abc", sanitized)

    def test_validation_and_hash_halt_not_retried(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            for code in (1, 2):
                attempts = {"n": 0}

                def fail_pipeline(*, apply: bool = False, target: str | None = None, c: int = code) -> int:
                    attempts["n"] += 1
                    return c

                rc = run_scheduled_etl(
                    target="railway",
                    mode="dry-run",
                    pipeline_fn=fail_pipeline,
                    sleep_fn=lambda _: None,
                    lock_path=tmp_path / f"lock_{code}.lock",
                    log_path=tmp_path / f"log_{code}.log",
                    settings=_dummy_settings(retry_max=3),
                )
                self.assertEqual(rc, code)
                self.assertEqual(attempts["n"], 1)

    def test_backup_login_path_commands_and_no_forbidden_flags(self) -> None:
        cfg = BackupConfig(
            host="maglev.proxy.rlwy.net",
            port=38880,
            login_path="railway-backup",
            ca_path=Path("dashboard/certs/railway-ca.pem"),
            verify_cert=True,
            verify_identity=False,
            retention_daily=7,
            retention_weekly=4,
            external_dir=None,
        )
        ping_cmd = build_mysql_ping_command("mysql.exe", cfg)
        dump_cmd = build_mysqldump_command("mysqldump.exe", cfg, Path("out.sql"))

        self.assertIn("--login-path=railway-backup", ping_cmd)
        self.assertIn("--login-path=railway-backup", dump_cmd)
        for forbidden in ("--password", "-p", "--routines", "--events", "--triggers", "--lock-tables"):
            self.assertFalse(any(arg.startswith(forbidden) for arg in dump_cmd), f"Forbidden arg: {forbidden}")
        self.assertIn("--no-tablespaces", dump_cmd)
        self.assertIn("--skip-triggers", dump_cmd)

        # Verify no MYSQL_PWD in backup_railway.py and no PROCESS/routines/events/triggers in 08_railway_backup_rbac.sql
        backup_src = Path("etl/backup_railway.py").read_text(encoding="utf-8")
        self.assertNotIn("MYSQL_PWD", backup_src)
        rbac_sql = Path("sql/08_railway_backup_rbac.sql").read_text(encoding="utf-8")
        for line in rbac_sql.splitlines():
            if line.strip().upper().startswith("GRANT "):
                for kw in ("PROCESS", "ROUTINES", "EVENT", "TRIGGER", "LOCK TABLES", "SUPER", "SET_ANY_DEFINER"):
                    self.assertNotIn(kw, line.upper())

    def test_backup_checksum_gzip_integrity_and_retention(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bdir = Path(tmp) / "daily"
            bdir.mkdir()
            log_p = Path(tmp) / "backup.log"

            created: list[Path] = []
            for i in range(9):
                f = bdir / f"borneo_railway_daily_2026120{i}_023000_UTC.sql.gz"
                with gzip.open(f, "wb") as gz:
                    gz.write(b"-- MySQL dump\nCREATE TABLE t1 (id INT);\n" + b"INSERT INTO t1 VALUES (1);\n" * 10)
                os.utime(f, (time.time() + i, time.time() + i))
                sha = verify_backup_file(f)
                self.assertEqual(len(sha), 64)
                created.append(f)

            # Corrupt gzip must fail integrity check
            corrupt = bdir / "corrupt.sql.gz"
            corrupt.write_bytes(b"not-a-valid-gzip-stream-" * 10)
            with self.assertRaises(ValueError):
                verify_gzip_integrity(corrupt)
            corrupt.unlink()

            deleted = apply_retention(bdir, keep_count=7, protected_file=created[-1], log_path=log_p)
            self.assertEqual(len(deleted), 2)
            self.assertTrue(created[-1].is_file())
            self.assertEqual(len(list(bdir.glob("*.sql.gz"))), 7)
            self.assertIn("RETENTION_DELETE", log_p.read_text(encoding="utf-8"))

    def test_restore_verify_three_databases_mocked(self) -> None:
        executed_queries: list[str] = []

        def fake_query(sql: str) -> list[list[str]]:
            executed_queries.append(sql)
            if "SELECT VERSION()" in sql:
                return [["8.4.13", "docker-mysql-restore", "3306", "root@172.17.0.1"]]
            if "information_schema.SCHEMATA" in sql:
                return [["staging_db"], ["dwh_db"], ["mart_db"]]
            if "information_schema.TABLES" in sql:
                rows = [
                    ["staging_db", t, "BASE TABLE"]
                    for t in ("staging_unit_raw", "staging_bbm_raw", "staging_unit_rejected", "staging_unit_clean", "staging_bbm_clean")
                ]
                rows += [
                    ["dwh_db", t, "BASE TABLE"]
                    for t in (
                        "etl_audit_log", "dim_waktu", "dim_mobil", "dim_negara", "dim_tingkat_harga",
                        "dim_transmisi", "dim_kepemilikan", "dim_asuransi", "fact_unit_mobil",
                        "fact_harga_bbm", "fact_biaya_bbm_unit",
                    )
                ]
                rows += [
                    ["mart_db", v, "VIEW"]
                    for v in ("vw_mart_inventaris", "vw_mart_harga_bbm", "vw_mart_biaya_bbm_unit")
                ]
                return rows
            if "information_schema.VIEWS" in sql:
                return [
                    ["vw_mart_inventaris", "root@localhost", "DEFINER"],
                    ["vw_mart_harga_bbm", "root@localhost", "DEFINER"],
                    ["vw_mart_biaya_bbm_unit", "root@localhost", "DEFINER"],
                ]
            if "SELECT COUNT(*)" in sql:
                return [["1106"]]
            return []

        res = verify_restored_databases(query_runner=fake_query)
        self.assertEqual(res["login_path"], DEFAULT_RESTORE_LOGIN_PATH)
        self.assertEqual(res["target"], "127.0.0.1:3307")
        self.assertEqual(res["databases_verified"], ["staging_db", "dwh_db", "mart_db"])
        self.assertEqual(res["server_info"]["version"], "8.4.13")
        self.assertEqual(res["table_counts"]["staging_db"], 5)
        self.assertEqual(res["table_counts"]["dwh_db"], 11)
        self.assertEqual(res["view_counts"]["mart_db"], 3)
        self.assertEqual(res["view_definers"]["vw_mart_inventaris"]["definer"], "root@localhost")
        self.assertEqual(len(res["row_counts"]), 6)
        # All verification queries must be read-only SELECT
        self.assertTrue(all(q.strip().upper().startswith("SELECT ") for q in executed_queries))

        # Reject wrong DEFINER
        def bad_definer_query(sql: str) -> list[list[str]]:
            if "information_schema.VIEWS" in sql:
                return [
                    ["vw_mart_inventaris", "other@%", "DEFINER"],
                    ["vw_mart_harga_bbm", "root@localhost", "DEFINER"],
                    ["vw_mart_biaya_bbm_unit", "root@localhost", "DEFINER"],
                ]
            return fake_query(sql)

        with self.assertRaises(RuntimeError):
            verify_restored_databases(query_runner=bad_definer_query)

        # Reject using backup login path for restore verification
        with self.assertRaises(PermissionError):
            verify_restored_databases(login_path="railway-backup", query_runner=fake_query)

    def test_restore_mysql_command_forces_explicit_docker_target(self) -> None:
        cmd = build_mysql_verify_command(
            "mysql.exe",
            "bap-restore-test",
            "SELECT VERSION(), @@hostname, @@port, CURRENT_USER()",
        )
        self.assertIn("--login-path=bap-restore-test", cmd)
        self.assertIn("--host=127.0.0.1", cmd)
        self.assertIn("--port=3307", cmd)
        self.assertIn("--protocol=tcp", cmd)
        # Explicit host/port must appear AFTER --login-path so Login Path cannot override target
        self.assertGreater(cmd.index("--host=127.0.0.1"), cmd.index("--login-path=bap-restore-test"))
        self.assertGreater(cmd.index("--port=3307"), cmd.index("--login-path=bap-restore-test"))

        # Reject non-SELECT query
        with self.assertRaises(ValueError):
            build_mysql_verify_command("mysql.exe", "bap-restore-test", "DROP TABLE staging_db.x")

        # Reject non-3307 or non-127.0.0.1 target
        with self.assertRaises(PermissionError):
            build_mysql_verify_command(
                "mysql.exe", "bap-restore-test", "SELECT 1", target_host="127.0.0.1", target_port=3306
            )

    def test_restore_guard_docker_target_and_rejections(self) -> None:
        # Reject Railway / cloud production hosts
        for prod_host in ("maglev.proxy.rlwy.net", "db.rlwy.net", "mysql.railway.internal"):
            with self.assertRaises(PermissionError):
                validate_restore_target(
                    prod_host,
                    ["staging_db", "dwh_db", "mart_db"],
                    target_port=3307,
                    confirm_isolated_target=True,
                )

        # Reject port 3306 (active Laragon)
        with self.assertRaises(PermissionError):
            validate_restore_target(
                "127.0.0.1",
                ["staging_db", "dwh_db", "mart_db"],
                target_port=3306,
                confirm_isolated_target=True,
            )

        # Reject non-127.0.0.1 host
        with self.assertRaises(PermissionError):
            validate_restore_target(
                "localhost",
                ["staging_db", "dwh_db", "mart_db"],
                target_port=3307,
                confirm_isolated_target=True,
            )

        # Reject missing explicit confirmation
        with self.assertRaises(PermissionError):
            validate_restore_target(
                "127.0.0.1",
                ["staging_db", "dwh_db", "mart_db"],
                target_port=3307,
                confirm_isolated_target=False,
            )

        # Accept 127.0.0.1:3307 with original schema names & explicit confirmation
        validate_restore_target(
            "127.0.0.1",
            ["staging_db", "dwh_db", "mart_db"],
            target_port=3307,
            confirm_isolated_target=True,
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
