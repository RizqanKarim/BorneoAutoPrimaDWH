"""Railway MySQL backup via MySQL Login Path, gzip integrity check, and retention."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

from etl.config import ENV_PATH, PROJECT_ROOT

BACKUP_BASE_DIR: Path = PROJECT_ROOT / "backup" / "railway"
BACKUP_LOG_FILE: Path = PROJECT_ROOT / "logs" / "backup_railway.log"
TARGET_DATABASES: tuple[str, ...] = ("staging_db", "dwh_db", "mart_db")


@dataclass(frozen=True)
class BackupConfig:
    """Validated Railway backup settings (no password stored in Python objects)."""

    host: str
    port: int
    login_path: str
    ca_path: Path
    verify_cert: bool
    verify_identity: bool
    retention_daily: int
    retention_weekly: int
    external_dir: Path | None


def load_backup_config(env_path: Path | None = None) -> BackupConfig:
    """Load Railway backup configuration from .env explicitly without storing passwords."""
    target_env = env_path or ENV_PATH
    if target_env.is_file():
        load_dotenv(dotenv_path=target_env, override=False)

    host = (os.getenv("RAILWAY_DB_HOST") or "maglev.proxy.rlwy.net").strip()
    port_raw = (os.getenv("RAILWAY_DB_PORT") or "38880").strip()
    login_path = (os.getenv("RAILWAY_BACKUP_LOGIN_PATH") or "railway-backup").strip()
    ca_raw = (os.getenv("RAILWAY_SSL_CA_PATH") or "dashboard/certs/railway-ca.pem").strip()
    ext_raw = (os.getenv("BACKUP_EXTERNAL_DIR") or "").strip()

    if not host or not port_raw or not login_path:
        raise ValueError(
            "Konfigurasi RAILWAY_DB_HOST, RAILWAY_DB_PORT, atau RAILWAY_BACKUP_LOGIN_PATH belum lengkap."
        )

    ca_path = Path(ca_raw)
    if not ca_path.is_absolute():
        ca_path = (PROJECT_ROOT / ca_path).resolve()

    ret_daily = int(os.getenv("BACKUP_RETENTION_DAILY") or "7")
    ret_weekly = int(os.getenv("BACKUP_RETENTION_WEEKLY") or "4")
    if ret_daily < 1 or ret_weekly < 1:
        raise ValueError("Retensi backup harian dan mingguan minimal 1.")

    return BackupConfig(
        host=host,
        port=int(port_raw),
        login_path=login_path,
        ca_path=ca_path,
        verify_cert=True,
        verify_identity=False,  # Sertifikat server Railway tidak memiliki SAN
        retention_daily=ret_daily,
        retention_weekly=ret_weekly,
        external_dir=Path(ext_raw) if ext_raw else None,
    )


def find_mysql_client(binary_name: str) -> str:
    """Locate a MySQL client binary (mysql, mysqldump, mysql_config_editor) on PATH or Laragon."""
    exe = shutil.which(binary_name)
    if exe:
        return exe
    laragon_root = Path(r"C:\laragon\bin\mysql")
    if laragon_root.is_dir():
        matches = list(laragon_root.rglob(f"{binary_name}.exe"))
        if matches:
            return str(matches[0])
    raise FileNotFoundError(f"{binary_name} tidak ditemukan di PATH maupun C:\\laragon\\bin\\mysql.")


def is_login_path_configured(login_path: str, editor_bin: str | None = None) -> bool:
    """Check via mysql_config_editor print whether login_path exists in .mylogin.cnf."""
    try:
        bin_path = editor_bin or find_mysql_client("mysql_config_editor")
    except FileNotFoundError:
        return False

    proc = subprocess.run(
        [bin_path, "print", f"--login-path={login_path}"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        return False
    return f"[{login_path}]" in (proc.stdout or "")


def compute_sha256(file_path: Path, chunk_size: int = 65536) -> str:
    """Compute SHA-256 checksum of a backup file."""
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        while chunk := handle.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()


def verify_gzip_integrity(gz_path: Path, min_decompressed_bytes: int = 100) -> int:
    """Decompress full .sql.gz stream in chunks to verify gzip CRC/integrity and non-empty SQL."""
    total_decompressed = 0
    try:
        with gzip.open(gz_path, "rb") as gz_handle:
            while chunk := gz_handle.read(65536):
                total_decompressed += len(chunk)
    except (OSError, EOFError, gzip.BadGzipFile) as exc:
        raise ValueError(f"Pemeriksaan integritas gzip gagal pada {gz_path}: {exc}") from exc

    if total_decompressed < min_decompressed_bytes:
        raise ValueError(
            f"Isi dekompresi backup terlalu kecil/kosong ({total_decompressed} bytes): {gz_path}"
        )
    return total_decompressed


def verify_backup_file(gz_path: Path, min_bytes: int = 20, min_decompressed_bytes: int = 100) -> str:
    """Verify compressed backup exists, passes gzip integrity check, and write SHA-256 checksum."""
    if not gz_path.is_file():
        raise FileNotFoundError(f"File backup tidak ditemukan: {gz_path}")
    size = gz_path.stat().st_size
    if size < min_bytes:
        raise ValueError(f"Ukuran file backup terlalu kecil/kosong ({size} bytes): {gz_path}")

    verify_gzip_integrity(gz_path, min_decompressed_bytes=min_decompressed_bytes)

    checksum = compute_sha256(gz_path)
    sha_file = gz_path.with_suffix(gz_path.suffix + ".sha256")
    sha_file.write_text(f"{checksum}  {gz_path.name}\n", encoding="utf-8")
    return checksum


def write_backup_log(entry: dict[str, object], log_path: Path = BACKUP_LOG_FILE) -> None:
    """Append structured JSON backup log entry without credentials."""
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False) + "\n")


def apply_retention(
    backup_dir: Path,
    keep_count: int,
    *,
    protected_file: Path | None = None,
    log_path: Path = BACKUP_LOG_FILE,
) -> list[str]:
    """Delete oldest .sql.gz backups beyond keep_count; never delete latest valid backup."""
    if keep_count < 1 or not backup_dir.is_dir():
        return []

    files = sorted(
        backup_dir.glob("*.sql.gz"),
        key=lambda p: (p.stat().st_mtime, p.name),
        reverse=True,
    )
    if len(files) <= keep_count:
        return []

    deleted: list[str] = []
    # Never delete index 0 (newest valid backup) or explicitly protected_file
    newest_file = files[0].resolve()
    for old_file in files[keep_count:]:
        resolved = old_file.resolve()
        if resolved == newest_file or (protected_file is not None and resolved == protected_file.resolve()):
            continue
        sha_companion = old_file.with_suffix(old_file.suffix + ".sha256")
        old_file.unlink()
        if sha_companion.is_file():
            sha_companion.unlink()
        deleted.append(old_file.name)
        write_backup_log(
            {
                "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
                "action": "RETENTION_DELETE",
                "deleted_file": old_file.name,
                "reason": f"Melebihi batas retensi ({keep_count} backup terbaru dipertahankan)",
            },
            log_path=log_path,
        )
    return deleted


def build_mysql_ping_command(mysql_bin: str, cfg: BackupConfig) -> list[str]:
    """Build safe mysql.exe connectivity test command using Login Path and CA TLS."""
    return [
        mysql_bin,
        f"--login-path={cfg.login_path}",
        "--ssl-mode=VERIFY_CA",
        f"--ssl-ca={cfg.ca_path}",
        "-e",
        "SELECT 1",
    ]


def build_mysqldump_command(mysqldump_bin: str, cfg: BackupConfig, raw_sql_path: Path) -> list[str]:
    """Build mysqldump command tailored to actual Railway schema (InnoDB + 3 views, no routines/triggers/events)."""
    return [
        mysqldump_bin,
        f"--login-path={cfg.login_path}",
        "--single-transaction",
        "--quick",
        "--no-tablespaces",
        "--set-gtid-purged=OFF",
        "--skip-triggers",
        "--ssl-mode=VERIFY_CA",
        f"--ssl-ca={cfg.ca_path}",
        "--databases",
        *TARGET_DATABASES,
        f"--result-file={raw_sql_path}",
    ]


def test_backup_connectivity(mysql_bin: str, cfg: BackupConfig) -> None:
    """Verify TLS connectivity via mysql.exe --login-path without passing any password."""
    cmd = build_mysql_ping_command(mysql_bin, cfg)
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(
            f"Uji koneksi mysql.exe gagal (code={proc.returncode}). "
            "Periksa Login Path, sertifikat CA, dan status server Railway."
        )


def run_backup(tier: str = "daily", apply: bool = False) -> int:
    """Execute Railway mysqldump backup in --dry-run (default) or --apply mode."""
    if tier not in {"daily", "weekly"}:
        raise ValueError("Tier backup harus 'daily' atau 'weekly'.")

    mysqldump_bin = find_mysql_client("mysqldump")
    mysql_bin = find_mysql_client("mysql")
    cfg = load_backup_config()
    login_ready = is_login_path_configured(cfg.login_path)
    ca_exists = cfg.ca_path.is_file()

    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_UTC")
    target_dir = BACKUP_BASE_DIR / tier
    gz_path = target_dir / f"borneo_railway_{tier}_{ts}.sql.gz"
    keep_limit = cfg.retention_daily if tier == "daily" else cfg.retention_weekly

    if not apply:
        auth_status = "SIAP" if login_ready else "BELUM DIKONFIGURASI (jalankan mysql_config_editor manual)"
        print(
            f"[BACKUP DRY-RUN] mysqldump={mysqldump_bin} | mysql={mysql_bin} | "
            f"host={cfg.host}:{cfg.port} | login_path={cfg.login_path} ({auth_status}) | "
            f"ca={cfg.ca_path} (exists={ca_exists}) | dbs={TARGET_DATABASES} | "
            f"tier={tier} (keep={keep_limit}) | output_dir={target_dir}"
        )
        return 0

    if not login_ready:
        raise RuntimeError(
            f"Login Path '{cfg.login_path}' belum dikonfigurasi pada .mylogin.cnf. "
            "Buat secara manual menggunakan mysql_config_editor sebelum menjalankan --apply."
        )
    if not ca_exists:
        raise FileNotFoundError(f"Sertifikat CA SSL tidak ditemukan di: {cfg.ca_path}")

    test_backup_connectivity(mysql_bin, cfg)
    target_dir.mkdir(parents=True, exist_ok=True)
    raw_sql_path = target_dir / f"borneo_railway_{tier}_{ts}.sql"
    cmd = build_mysqldump_command(mysqldump_bin, cfg, raw_sql_path)

    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if proc.returncode != 0:
            raise RuntimeError(f"mysqldump gagal dijalankan (exit code={proc.returncode}).")

        with raw_sql_path.open("rb") as f_in, gzip.open(gz_path, "wb") as f_out:
            shutil.copyfileobj(f_in, f_out)
    finally:
        if raw_sql_path.is_file():
            raw_sql_path.unlink()

    checksum = verify_backup_file(gz_path)
    if cfg.external_dir is not None:
        ext_tier_dir = cfg.external_dir / tier
        ext_tier_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(gz_path, ext_tier_dir / gz_path.name)
        shutil.copy2(
            gz_path.with_suffix(gz_path.suffix + ".sha256"),
            ext_tier_dir / f"{gz_path.name}.sha256",
        )

    deleted = apply_retention(target_dir, keep_limit, protected_file=gz_path)
    write_backup_log(
        {
            "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
            "action": "BACKUP_SUCCESS",
            "tier": tier,
            "file": gz_path.name,
            "size_bytes": gz_path.stat().st_size,
            "sha256": checksum,
            "retention_deleted": deleted,
        }
    )
    print(f"[BACKUP OK] file={gz_path} | sha256={checksum} | deleted={deleted}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Borneo Auto Prima Railway Backup Runner")
    parser.add_argument("--tier", choices=["daily", "weekly"], default="daily")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--dry-run", action="store_true", help="Simulasi tanpa menjalankan mysqldump (default).")
    group.add_argument("--apply", action="store_true", help="Jalankan backup aktual ke backup/railway/.")
    args = parser.parse_args()
    return run_backup(tier=args.tier, apply=bool(args.apply))


if __name__ == "__main__":
    sys.exit(main())
