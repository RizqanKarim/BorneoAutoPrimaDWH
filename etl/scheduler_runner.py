"""Scheduled ETL runner with owner-safe stale lock handling, network-only retry, and sanitized logging."""

from __future__ import annotations

import argparse
import ctypes
import io
import json
import os
import re
import sys
import time
from contextlib import redirect_stdout
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

import pymysql
from sqlalchemy.exc import OperationalError as SAOperationalError

from etl.config import PROJECT_ROOT, Settings, get_settings
from etl.run_etl import run_pipeline

LOGS_DIR: Path = PROJECT_ROOT / "logs"
LOCK_FILE: Path = LOGS_DIR / "etl_railway.lock"
SCHEDULE_LOG_FILE: Path = LOGS_DIR / "etl_schedule.log"

# Approved transient network/connection MySQL error codes ONLY (1205 & 1213 removed)
TRANSIENT_MYSQL_ERRNOS = {
    1040,  # Too many connections
    2002,  # Can't connect to local MySQL server through socket
    2003,  # Can't connect to MySQL server on host
    2006,  # MySQL server has gone away
    2013,  # Lost connection to MySQL server during query
}

# Non-transient MySQL error codes that MUST NOT be retried
NON_TRANSIENT_MYSQL_ERRNOS = {
    1044,  # Access denied for user to database
    1045,  # Access denied for user (bad password/SSL)
    1054,  # Unknown column
    1064,  # SQL syntax error
    1142,  # Command denied to user
    1146,  # Table doesn't exist
    1205,  # Lock wait timeout (do not auto-retry)
    1213,  # Deadlock (do not auto-retry)
}

BATCH_ID_RE = re.compile(r"\b(?:batch_id|last_batch)=([A-Za-z0-9_]+)")


def is_transient_error(exc: BaseException) -> bool:
    """Return True ONLY for approved transient network/connection errors safe to retry."""
    if isinstance(exc, (ValueError, FileNotFoundError, PermissionError)):
        return False

    cur: BaseException | None = exc
    while cur is not None:
        if isinstance(cur, (SAOperationalError, pymysql.err.OperationalError)):
            args = getattr(cur, "args", ())
            orig = getattr(cur, "orig", None)
            if orig is not None and getattr(orig, "args", None):
                args = orig.args
            if args and isinstance(args[0], int):
                errno = args[0]
                if errno in NON_TRANSIENT_MYSQL_ERRNOS:
                    return False
                if errno in TRANSIENT_MYSQL_ERRNOS:
                    return True
            msg = str(cur).lower()
            if any(
                kw in msg
                for kw in ("timed out", "lost connection", "gone away", "can't connect", "connection reset")
            ):
                return True
            return False
        if isinstance(cur, (TimeoutError, ConnectionError)):
            return True
        cur = cur.__cause__ or cur.__context__
    return False


def sanitize_error_message(exc: BaseException) -> str:
    """Extract sanitized MySQL/Python error summary without credentials or connection URLs."""
    raw = str(exc)
    # Strip any mysql+pymysql://user:pass@host URI if present
    cleaned = re.sub(r"mysql\+pymysql://[^\s'\"]+", "mysql+pymysql://***", raw)
    cleaned = re.sub(r"password\s*=\s*[^\s,;]+", "password=***", cleaned, flags=re.I)
    return cleaned[:300]


def is_pid_running(pid: int) -> bool:
    """Check whether a process ID is currently alive on Windows or POSIX."""
    if pid <= 0:
        return False
    if os.name == "nt":
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        STILL_ACTIVE = 259
        handle = ctypes.windll.kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not handle:
            return False
        try:
            exit_code = ctypes.c_ulong()
            if ctypes.windll.kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
                return exit_code.value == STILL_ACTIVE
            return False
        finally:
            ctypes.windll.kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _read_lock_pid(lock_path: Path) -> int | None:
    try:
        content = lock_path.read_text(encoding="utf-8")
    except OSError:
        return None
    m = re.search(r"\bpid=(\d+)", content)
    return int(m.group(1)) if m else None


def acquire_lock(
    lock_path: Path = LOCK_FILE,
    *,
    pid_checker: Callable[[int], bool] = is_pid_running,
) -> int:
    """Atomically acquire lock; reclaim ONLY if existing lock belongs to a dead PID."""
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY
    my_pid = os.getpid()

    try:
        fd = os.open(str(lock_path), flags)
    except FileExistsError as exc:
        existing_pid = _read_lock_pid(lock_path)
        if existing_pid is not None and pid_checker(existing_pid):
            raise RuntimeError(
                f"Proses ETL terjadwal lain masih aktif (pid={existing_pid}, lock={lock_path})."
            ) from exc
        # Stale lock from dead process: remove safely and re-acquire atomically
        try:
            lock_path.unlink()
            fd = os.open(str(lock_path), flags)
        except OSError as retry_exc:
            raise RuntimeError(
                f"Gagal mengambil alih stale lock ({lock_path}): {retry_exc}"
            ) from retry_exc

    try:
        payload = f"pid={my_pid} started_utc={datetime.now(timezone.utc).isoformat()}\n"
        os.write(fd, payload.encode("utf-8"))
    finally:
        os.close(fd)
    return my_pid


def release_lock(lock_path: Path = LOCK_FILE, owner_pid: int | None = None) -> bool:
    """Delete lock file ONLY if owned by owner_pid (prevents deleting another process's lock)."""
    expected_pid = owner_pid if owner_pid is not None else os.getpid()
    if not lock_path.exists():
        return False
    lock_pid = _read_lock_pid(lock_path)
    if lock_pid is not None and lock_pid != expected_pid:
        return False
    try:
        lock_path.unlink()
        return True
    except OSError:
        return False


def write_schedule_log(entry: dict[str, object], log_path: Path = SCHEDULE_LOG_FILE) -> None:
    """Append a structured JSON log line without secrets or credentials."""
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False) + "\n")


def run_scheduled_etl(
    *,
    target: str = "railway",
    mode: str | None = None,
    pipeline_fn: Callable[..., int] = run_pipeline,
    sleep_fn: Callable[[float], None] = time.sleep,
    pid_checker: Callable[[int], bool] = is_pid_running,
    lock_path: Path = LOCK_FILE,
    log_path: Path = SCHEDULE_LOG_FILE,
    settings: Settings | None = None,
) -> int:
    """Execute scheduled ETL with owner-safe lock, network-only retry, and structured logging."""
    cfg = settings or get_settings(target=target)
    eff_mode = (mode or os.getenv("ETL_SCHEDULE_MODE") or "dry-run").strip().lower()
    if eff_mode not in {"dry-run", "apply"}:
        raise ValueError(f"ETL_SCHEDULE_MODE tidak valid: {eff_mode!r}. Gunakan 'dry-run' atau 'apply'.")

    apply_flag = eff_mode == "apply"
    started_at = datetime.now(timezone.utc)
    t0 = time.monotonic()

    owner_pid = acquire_lock(lock_path, pid_checker=pid_checker)
    attempts = 0
    max_attempts = 1 + cfg.retry_max
    final_status = "FAILED"
    error_type: str | None = None
    error_detail: str | None = None
    batch_id: str | None = None
    exit_code = 1

    try:
        while attempts < max_attempts:
            attempts += 1
            buf = io.StringIO()
            try:
                with redirect_stdout(buf):
                    exit_code = pipeline_fn(apply=apply_flag, target=target)
                out_text = buf.getvalue()
                if out_text:
                    sys.stdout.write(out_text)
                m_batch = BATCH_ID_RE.search(out_text)
                if m_batch:
                    batch_id = m_batch.group(1)

                if exit_code == 0:
                    final_status = "SUCCESS"
                    error_type = None
                    error_detail = None
                    break
                if exit_code == 1:
                    final_status = "FAILED_VALIDATION"
                    error_type = "ValidationError"
                    break
                if exit_code == 2:
                    final_status = "HALTED"
                    error_type = "HashOrStagingHalt"
                    break
                final_status = "FAILED"
                error_type = f"ExitCode_{exit_code}"
                break
            except Exception as exc:
                out_text = buf.getvalue()
                if out_text:
                    sys.stdout.write(out_text)
                m_batch = BATCH_ID_RE.search(out_text)
                if m_batch:
                    batch_id = m_batch.group(1)

                error_type = type(exc).__name__
                error_detail = sanitize_error_message(exc)
                if is_transient_error(exc) and attempts < max_attempts:
                    sleep_fn(cfg.retry_delay_seconds)
                    continue
                final_status = "FAILED_TRANSIENT_EXHAUSTED" if is_transient_error(exc) else "FAILED_NON_TRANSIENT"
                exit_code = 1
                break
    finally:
        release_lock(lock_path, owner_pid=owner_pid)
        finished_at = datetime.now(timezone.utc)
        duration = round(time.monotonic() - t0, 3)
        write_schedule_log(
            {
                "started_at_utc": started_at.strftime("%Y-%m-%d %H:%M:%S"),
                "finished_at_utc": finished_at.strftime("%Y-%m-%d %H:%M:%S"),
                "duration_seconds": duration,
                "batch_id": batch_id,
                "target": target,
                "mode": eff_mode,
                "status": final_status,
                "attempts": attempts,
                "error_type": error_type,
                "error_detail": error_detail,
                "exit_code": exit_code,
            },
            log_path=log_path,
        )

    return exit_code


def main() -> int:
    parser = argparse.ArgumentParser(description="Borneo Auto Prima Scheduled ETL Runner")
    parser.add_argument("--target", choices=["local", "railway"], default="railway")
    parser.add_argument("--mode", choices=["dry-run", "apply"], default=None)
    args = parser.parse_args()
    return run_scheduled_etl(target=args.target, mode=args.mode)


if __name__ == "__main__":
    sys.exit(main())
