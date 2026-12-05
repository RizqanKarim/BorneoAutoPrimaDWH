"""Main ETL orchestrator for Borneo Auto Prima Data Warehouse."""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone

from etl.config import get_settings
from etl.db import dispose_engine, get_dwh_engine, get_staging_engine
from etl.extract import extract_all
from etl.load import (
    build_dry_run_plan,
    check_source_hash_status,
    load_dwh_from_staging,
    load_staging,
    record_audit_log,
    run_post_load_checks,
)
from etl.transform import transform_all
from etl.validation import run_all_validations


def run_pipeline(apply: bool = False, target: str | None = None) -> int:
    """Execute the full ETL pipeline in --dry-run (default) or --apply mode."""
    started_at = datetime.now(timezone.utc)
    cfg = get_settings(target=target)

    extracted = extract_all()
    unit_ext = extracted["used_cars_csv"]
    oil_ext = extracted["oil_prices_csv"]

    bundle = transform_all(extracted=extracted, settings=cfg)
    report = run_all_validations(extracted=extracted, bundle=bundle, settings=cfg)

    if not report.passed:
        print(f"[ABORT] Validation gagal ({len(report.errors)} error). Proses Load tidak dijalankan.")
        for err in report.errors:
            print(f"  - [{err.code}] {err.message} (count={err.count})")
        return 1

    stg_engine = get_staging_engine(cfg)
    dwh_engine = get_dwh_engine(cfg)
    try:
        if not apply:
            plan = build_dry_run_plan(extracted, bundle, dwh_engine, cfg)
            hs = plan.hash_status
            effective_batch = (
                hs.resume_batch_id
                if (hs.action == "RESUME_DWH_FROM_STAGING" and hs.resume_batch_id)
                else plan.batch_id
            )
            print(f"=== DRY-RUN REPORT (NO DATABASE CHANGES) | batch_id={effective_batch} ===")
            print(f"  Validation:       PASS (errors={len(report.errors)}, warnings={len(report.warnings)})")
            print(f"  Hash Status:      {hs.action} -> {hs.message}")
            print(f"  Unit File SHA256: {unit_ext.source_file_hash} (prev={hs.unit_last_hash})")
            print(f"  Oil  File SHA256: {oil_ext.source_file_hash} (prev={hs.oil_last_hash})")
            print(f"  Staging Raw:      used_cars={plan.unit_raw_rows}, oil_prices={plan.oil_raw_rows}")
            print(
                f"  Staging Clean/Rej: unit_clean={plan.unit_clean_rows} "
                f"(rep={plan.unit_representative_rows}, dup={plan.unit_clean_rows - plan.unit_representative_rows}), "
                f"unit_rejected={plan.unit_rejected_rows}, oil_clean={plan.oil_clean_rows}"
            )
            print(f"  Dimensions:       {plan.dimension_counts}")
            print(
                f"  Gold Facts (est): Fact_Unit_Mobil={plan.fact_unit_rows}, "
                f"Fact_Harga_BBM={plan.fact_harga_rows}, "
                f"Fact_Biaya_BBM_Unit={plan.fact_biaya_rows} "
                f"(CNG NULL rows={plan.fact_biaya_cng_null_rows})"
            )
            return 0 if hs.action != "HALTED_HASH_CHANGE" else 2

        # --apply mode
        hs = check_source_hash_status(dwh_engine, unit_ext, oil_ext)

        if hs.action in ("HALTED_HASH_CHANGE", "HALTED_INCOMPLETE_STAGING"):
            record_audit_log(
                dwh_engine,
                batch_id=bundle.batch_id,
                stage_name="HASH_CHECK" if hs.action == "HALTED_HASH_CHANGE" else "STAGING_CHECK",
                status=hs.action,
                source_filename=unit_ext.source_filename,
                source_file_hash=unit_ext.source_file_hash,
                rows_input=unit_ext.row_count + oil_ext.row_count,
                error_message=hs.message,
                started_at=started_at,
            )
            print(f"[HALTED] {hs.message}")
            return 2

        if hs.action == "IDENTICAL_COMPLETED":
            print(f"[SKIP] {hs.message} (last_batch={hs.resume_batch_id})")
            return 0

        # Reuse original batch_id when resuming DWH from a completed staging batch
        batch_id = hs.resume_batch_id if (hs.action == "RESUME_DWH_FROM_STAGING" and hs.resume_batch_id) else bundle.batch_id

        if not hs.staging_already_loaded:
            try:
                load_staging(stg_engine, extracted, bundle)
                record_audit_log(
                    dwh_engine,
                    batch_id=batch_id,
                    stage_name="LOAD_STAGING",
                    status="SUCCESS",
                    source_filename=unit_ext.source_filename,
                    source_file_hash=unit_ext.source_file_hash,
                    rows_input=unit_ext.row_count,
                    rows_valid=len(bundle.unit_result.clean_df),
                    rows_rejected=len(bundle.unit_result.rejected_df),
                    started_at=started_at,
                )
                record_audit_log(
                    dwh_engine,
                    batch_id=batch_id,
                    stage_name="LOAD_STAGING",
                    status="SUCCESS",
                    source_filename=oil_ext.source_filename,
                    source_file_hash=oil_ext.source_file_hash,
                    rows_input=oil_ext.row_count,
                    rows_valid=len(bundle.oil_result.clean_df),
                    rows_rejected=0,
                    started_at=started_at,
                )
            except Exception as exc:
                record_audit_log(
                    dwh_engine,
                    batch_id=batch_id,
                    stage_name="LOAD_STAGING",
                    status="ROLLED_BACK",
                    source_filename=unit_ext.source_filename,
                    source_file_hash=unit_ext.source_file_hash,
                    rows_input=unit_ext.row_count + oil_ext.row_count,
                    error_message=str(exc),
                    started_at=started_at,
                )
                raise

        try:
            dwh_counts = load_dwh_from_staging(
                stg_engine,
                dwh_engine,
                batch_id,
                reference_year=cfg.reference_year,
                country_ref=cfg.country_ref,
            )
            post_checks = run_post_load_checks(dwh_engine)
            if post_checks["missing_period_units"] > 0 or post_checks["invalid_cng_cost_rows"] > 0:
                raise RuntimeError(f"Post-load check gagal: {post_checks}")
            record_audit_log(
                dwh_engine,
                batch_id=batch_id,
                stage_name="LOAD_DWH",
                status="SUCCESS",
                rows_input=bundle.unit_result.representative_count + len(bundle.oil_result.clean_df),
                rows_valid=sum(dwh_counts.values()),
                started_at=started_at,
            )
            print(f"[APPLY OK] batch_id={batch_id} | counts={dwh_counts} | post_checks={post_checks}")
            return 0
        except Exception as exc:
            record_audit_log(
                dwh_engine,
                batch_id=batch_id,
                stage_name="LOAD_DWH",
                status="ROLLED_BACK",
                error_message=str(exc),
                started_at=started_at,
            )
            raise
    finally:
        dispose_engine(stg_engine)
        dispose_engine(dwh_engine)


def main() -> int:
    parser = argparse.ArgumentParser(description="Borneo Auto Prima DWH ETL Orchestrator")
    parser.add_argument(
        "--target",
        choices=["local", "railway"],
        default=None,
        help="Target database ETL (default mengikuti ETL_TARGET di .env atau 'local').",
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--dry-run",
        action="store_true",
        help="Simulasi dan verifikasi rencana load tanpa mengubah database (default).",
    )
    group.add_argument(
        "--apply",
        action="store_true",
        help="Jalankan pemuatan data sesungguhnya ke staging_db dan dwh_db.",
    )
    args = parser.parse_args()
    return run_pipeline(apply=bool(args.apply), target=args.target)


if __name__ == "__main__":
    sys.exit(main())
