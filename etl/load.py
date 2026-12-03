"""Load stage for Borneo Auto Prima DWH ETL (Staging, DWH Galaxy Schema, & Audit Log)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

import pandas as pd
from sqlalchemy import Connection, Engine, bindparam, text

from etl.config import Settings, get_settings
from etl.db import dispose_engine, get_dwh_engine, get_staging_engine
from etl.extract import ExtractedDataset
from etl.transform import TransformBundle

PRICE_TIER_ORDER: dict[str, int] = {
    "Very Low (<$0.30)": 1,
    "Low ($0.30\u2013$0.70)": 2,
    "Low ($0.30-$0.70)": 2,
    "Medium ($0.70\u2013$1.10)": 3,
    "Medium ($0.70-$1.10)": 3,
    "High ($1.10\u2013$1.60)": 4,
    "High ($1.10-$1.60)": 4,
    "Very High (>$1.60)": 5,
}

OWNERSHIP_ORDER: dict[str, int] = {
    "First Owner": 1,
    "Second Owner": 2,
    "Third Owner": 3,
    "Fifth Owner": 5,
}

STAGING_UNIT_RAW_RENAME: dict[str, str] = {
    "mileage(kmpl)": "mileage_kmpl_raw",
    "engine(cc)": "engine_cc_raw",
    "max_power(bhp)": "max_power_bhp_raw",
    "torque(Nm)": "torque_nm_raw",
}


@dataclass(frozen=True)
class SourceHashStatus:
    """Result of comparing current CSV SHA-256 hashes against dwh_db.etl_audit_log."""

    action: str  # "NEW_BATCH", "IDENTICAL_COMPLETED", "RESUME_DWH_FROM_STAGING", "HALTED_HASH_CHANGE", "HALTED_INCOMPLETE_STAGING"
    message: str
    unit_last_hash: str | None
    oil_last_hash: str | None
    staging_already_loaded: bool
    dwh_already_completed: bool
    resume_batch_id: str | None


@dataclass(frozen=True)
class DryRunPlan:
    """Exact projected load plan computed from Extract, Transform, and DB state."""

    batch_id: str
    hash_status: SourceHashStatus
    unit_raw_rows: int
    oil_raw_rows: int
    unit_clean_rows: int
    unit_rejected_rows: int
    unit_representative_rows: int
    oil_clean_rows: int
    dimension_counts: dict[str, int]
    fact_unit_rows: int
    fact_harga_rows: int
    fact_biaya_rows: int
    fact_biaya_cng_null_rows: int


def canonical_mobil_bk(car_name_clean: str, fuel_type: str, seats: int) -> tuple[str, str, int]:
    """Canonicalize Dim_Mobil business key to match MySQL utf8mb4_unicode_ci collation."""
    norm_name = " ".join(str(car_name_clean).strip().split()).casefold()
    norm_fuel = str(fuel_type).strip().casefold()
    return (norm_name, norm_fuel, int(seats))


def _none_if_na(val: Any) -> Any:
    if val is None or pd.isna(val):
        return None
    if hasattr(val, "item"):
        return val.item()
    return val


def _df_to_records(df: pd.DataFrame) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for row in df.to_dict(orient="records"):
        records.append({k: _none_if_na(v) for k, v in row.items()})
    return records


def record_audit_log(
    dwh_engine: Engine,
    *,
    batch_id: str,
    stage_name: str,
    status: str,
    source_filename: str | None = None,
    source_file_hash: str | None = None,
    rows_input: int = 0,
    rows_valid: int = 0,
    rows_rejected: int = 0,
    error_message: str | None = None,
    started_at: datetime | None = None,
    finished_at: datetime | None = None,
) -> None:
    """Write an audit entry in its own committed transaction so rollbacks never erase logs."""
    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    start_str = started_at.strftime("%Y-%m-%d %H:%M:%S") if started_at else now_utc
    finish_str = finished_at.strftime("%Y-%m-%d %H:%M:%S") if finished_at else now_utc

    stmt = text(
        """
        INSERT INTO dwh_db.etl_audit_log (
            batch_id, stage_name, source_filename, source_file_hash,
            rows_input, rows_valid, rows_rejected, status,
            error_message, started_at, finished_at
        ) VALUES (
            :batch_id, :stage_name, :source_filename, :source_file_hash,
            :rows_input, :rows_valid, :rows_rejected, :status,
            :error_message, :started_at, :finished_at
        )
        """
    )
    with dwh_engine.begin() as conn:
        conn.execute(
            stmt,
            {
                "batch_id": batch_id,
                "stage_name": stage_name,
                "source_filename": source_filename,
                "source_file_hash": source_file_hash,
                "rows_input": int(rows_input),
                "rows_valid": int(rows_valid),
                "rows_rejected": int(rows_rejected),
                "status": status,
                "error_message": error_message,
                "started_at": start_str,
                "finished_at": finish_str,
            },
        )


def check_source_hash_status(
    dwh_engine: Engine,
    unit_ext: ExtractedDataset,
    oil_ext: ExtractedDataset,
) -> SourceHashStatus:
    """Inspect dwh_db.etl_audit_log (read-only) to determine batch state and hash safety."""
    with dwh_engine.connect() as conn:
        last_unit = conn.execute(
            text(
                """
                SELECT batch_id, source_file_hash, status
                FROM dwh_db.etl_audit_log
                WHERE source_filename = :fname
                  AND source_file_hash IS NOT NULL
                  AND status IN ('SUCCESS', 'HALTED_HASH_CHANGE')
                ORDER BY log_id DESC
                LIMIT 1
                """
            ),
            {"fname": unit_ext.source_filename},
        ).mappings().first()

        last_oil = conn.execute(
            text(
                """
                SELECT batch_id, source_file_hash, status
                FROM dwh_db.etl_audit_log
                WHERE source_filename = :fname
                  AND source_file_hash IS NOT NULL
                  AND status IN ('SUCCESS', 'HALTED_HASH_CHANGE')
                ORDER BY log_id DESC
                LIMIT 1
                """
            ),
            {"fname": oil_ext.source_filename},
        ).mappings().first()

        stg_success_rows = conn.execute(
            text(
                """
                SELECT batch_id, source_filename, source_file_hash
                FROM dwh_db.etl_audit_log
                WHERE stage_name = 'LOAD_STAGING'
                  AND status = 'SUCCESS'
                ORDER BY log_id DESC
                """
            )
        ).mappings().all()

        dwh_success_batches = {
            str(r["batch_id"])
            for r in conn.execute(
                text(
                    """
                    SELECT batch_id
                    FROM dwh_db.etl_audit_log
                    WHERE stage_name = 'LOAD_DWH'
                      AND status = 'SUCCESS'
                    """
                )
            ).mappings().all()
        }

    unit_prev_hash = last_unit["source_file_hash"] if last_unit else None
    oil_prev_hash = last_oil["source_file_hash"] if last_oil else None

    if (unit_prev_hash and unit_prev_hash != unit_ext.source_file_hash) or (
        oil_prev_hash and oil_prev_hash != oil_ext.source_file_hash
    ):
        return SourceHashStatus(
            action="HALTED_HASH_CHANGE",
            message=(
                "SHA-256 file sumber berubah dari versi yang tercatat di etl_audit_log. "
                "Proses dihentikan untuk peninjauan versi dataset."
            ),
            unit_last_hash=unit_prev_hash,
            oil_last_hash=oil_prev_hash,
            staging_already_loaded=False,
            dwh_already_completed=False,
            resume_batch_id=None,
        )

    # Group successful LOAD_STAGING records by batch_id to prevent partial/mixed-batch resume
    stg_by_batch: dict[str, dict[str, str]] = {}
    for row in stg_success_rows:
        b_id = str(row["batch_id"])
        stg_by_batch.setdefault(b_id, {})[str(row["source_filename"])] = str(row["source_file_hash"])

    complete_matching_batches = [
        b_id
        for b_id, files_map in stg_by_batch.items()
        if files_map.get(unit_ext.source_filename) == unit_ext.source_file_hash
        and files_map.get(oil_ext.source_filename) == oil_ext.source_file_hash
    ]

    if complete_matching_batches:
        latest_complete_batch = complete_matching_batches[0]
        if latest_complete_batch in dwh_success_batches:
            return SourceHashStatus(
                action="IDENTICAL_COMPLETED",
                message="Kedua file sumber identik dengan batch yang sudah selesai penuh di DWH. Pemuatan dapat dilewati.",
                unit_last_hash=unit_prev_hash,
                oil_last_hash=oil_prev_hash,
                staging_already_loaded=True,
                dwh_already_completed=True,
                resume_batch_id=latest_complete_batch,
            )
        return SourceHashStatus(
            action="RESUME_DWH_FROM_STAGING",
            message=(
                f"Staging batch '{latest_complete_batch}' sudah lengkap dan identik, "
                "namun DWH belum selesai. Melanjutkan DWH menggunakan batch_id asli."
            ),
            unit_last_hash=unit_prev_hash,
            oil_last_hash=oil_prev_hash,
            staging_already_loaded=True,
            dwh_already_completed=False,
            resume_batch_id=latest_complete_batch,
        )

    # Detect incomplete staging batch (only one of the two files succeeded)
    incomplete_batches = [
        b_id
        for b_id, files_map in stg_by_batch.items()
        if len(files_map) == 1
        and b_id not in dwh_success_batches
    ]
    if incomplete_batches:
        return SourceHashStatus(
            action="HALTED_INCOMPLETE_STAGING",
            message=(
                f"Batch staging '{incomplete_batches[0]}' hanya memuat sebagian file sumber. "
                "Proses dihentikan agar tidak menggabungkan batch yang berbeda."
            ),
            unit_last_hash=unit_prev_hash,
            oil_last_hash=oil_prev_hash,
            staging_already_loaded=False,
            dwh_already_completed=False,
            resume_batch_id=None,
        )

    return SourceHashStatus(
        action="NEW_BATCH",
        message="Belum ada riwayat batch selesai pada etl_audit_log. Siap memuat batch baru.",
        unit_last_hash=unit_prev_hash,
        oil_last_hash=oil_prev_hash,
        staging_already_loaded=False,
        dwh_already_completed=False,
        resume_batch_id=None,
    )


def build_fact_biaya_rows(
    unit_rows: pd.DataFrame,
    oil_rows: pd.DataFrame,
    *,
    reference_year: int = 2024,
    country_ref: str = "Indonesia",
) -> pd.DataFrame:
    """Compute Fact_Biaya_BBM_Unit rows (manufacturing_year + 1 .. reference_year) for Indonesia."""
    oil_ref = oil_rows[oil_rows["country"] == country_ref].set_index("year")
    if oil_ref.empty:
        raise ValueError(f"Data BBM untuk negara referensi '{country_ref}' tidak ditemukan.")

    biaya_records: list[dict[str, Any]] = []
    for unit in unit_rows.itertuples(index=False):
        mfg_year = int(unit.manufacturing_year)
        if mfg_year >= reference_year:
            continue

        fuel_type = str(unit.fuel_type)
        kms_per_tahun = float(unit.kms_per_tahun)
        mileage = _none_if_na(unit.mileage_kmpl)
        mileage_f = float(mileage) if mileage is not None else None

        for use_year in range(mfg_year + 1, reference_year + 1):
            if use_year not in oil_ref.index:
                raise ValueError(
                    f"Harga BBM '{country_ref}' tahun {use_year} tidak ditemukan di staging_bbm_clean."
                )
            oil_row = oil_ref.loc[use_year]
            deflator = float(oil_row["inflation_deflator_2024"])

            if fuel_type == "Petrol":
                harga_nom = float(oil_row["gasoline_usd_per_liter"])
                harga_real = round(harga_nom * deflator, 4)
            elif fuel_type == "Diesel":
                harga_nom = float(oil_row["diesel_usd_per_liter"])
                harga_real = round(harga_nom * deflator, 4)
            elif fuel_type == "CNG":
                # CNG has no matching fuel price in source dataset
                harga_nom = None
                harga_real = None
            else:
                # Any other fuel_type without a valid price reference must remain NULL
                harga_nom = None
                harga_real = None

            if harga_nom is not None and harga_real is not None and mileage_f is not None and mileage_f > 0:
                biaya_km = round(harga_nom / mileage_f, 6)
                biaya_km_real = round(harga_real / mileage_f, 6)
                total_biaya = round((kms_per_tahun / mileage_f) * harga_nom, 2)
            else:
                biaya_km = None
                biaya_km_real = None
                total_biaya = None

            biaya_records.append(
                {
                    "source_dataset_id": unit.source_dataset_id,
                    "source_row_number": int(unit.source_row_number),
                    "tahun_pemakaian": use_year,
                    "country": country_ref,
                    "fuel_type": fuel_type,
                    "harga_bbm_usd_per_liter": harga_nom,
                    "harga_bbm_real_2024usd_per_liter": harga_real,
                    "estimasi_jarak_tempuh_km": round(kms_per_tahun, 2),
                    "biaya_bbm_per_km_usd": biaya_km,
                    "biaya_bbm_per_km_real_2024usd": biaya_km_real,
                    "estimasi_total_biaya_bbm_usd": total_biaya,
                }
            )

    return pd.DataFrame(biaya_records)


def build_dry_run_plan(
    extracted: dict[str, ExtractedDataset],
    bundle: TransformBundle,
    dwh_engine: Engine,
    settings: Settings | None = None,
) -> DryRunPlan:
    """Compute exact dry-run projection from actual Extract/Transform data and read-only DB check."""
    cfg = settings or get_settings()
    unit_ext = extracted["used_cars_csv"]
    oil_ext = extracted["oil_prices_csv"]
    ur = bundle.unit_result
    or_ = bundle.oil_result

    hash_status = check_source_hash_status(dwh_engine, unit_ext, oil_ext)
    rep_df = ur.representative_df
    biaya_df = build_fact_biaya_rows(
        rep_df,
        or_.clean_df,
        reference_year=cfg.reference_year,
        country_ref=cfg.country_ref,
    )
    cng_null_rows = int((biaya_df["fuel_type"] == "CNG").sum()) if not biaya_df.empty else 0

    all_years = set(or_.clean_df["year"].tolist()) | set(rep_df["manufacturing_year"].tolist())
    all_years |= {int(y) for y in rep_df["registration_year"].dropna().tolist()}

    unique_mobil_bks = {
        canonical_mobil_bk(r.car_name_clean, r.fuel_type, int(r.seats))
        for r in rep_df.itertuples(index=False)
    }
    dim_counts = {
        "Dim_Waktu": len(all_years),
        "Dim_Mobil": len(unique_mobil_bks),
        "Dim_Negara": int(or_.clean_df["country"].nunique()),
        "Dim_Tingkat_Harga": int(or_.clean_df["price_tier"].nunique()),
        "Dim_Transmisi": int(rep_df["transmission"].nunique()),
        "Dim_Kepemilikan": int(rep_df["ownership"].nunique()),
        "Dim_Asuransi": int(rep_df["insurance_validity"].nunique()),
    }

    return DryRunPlan(
        batch_id=bundle.batch_id,
        hash_status=hash_status,
        unit_raw_rows=unit_ext.row_count,
        oil_raw_rows=oil_ext.row_count,
        unit_clean_rows=len(ur.clean_df),
        unit_rejected_rows=len(ur.rejected_df),
        unit_representative_rows=len(rep_df),
        oil_clean_rows=len(or_.clean_df),
        dimension_counts=dim_counts,
        fact_unit_rows=len(rep_df),
        fact_harga_rows=len(or_.clean_df),
        fact_biaya_rows=len(biaya_df),
        fact_biaya_cng_null_rows=cng_null_rows,
    )


def build_delete_obsolete_biaya_stmt():
    """Return SQLAlchemy DELETE statement with expanding IN bindparam for Fact_Biaya_BBM_Unit."""
    return text(
        "DELETE FROM dwh_db.Fact_Biaya_BBM_Unit WHERE fact_biaya_key IN :keys"
    ).bindparams(bindparam("keys", expanding=True))


def _fetch_raw_id_map(
    conn: Connection,
    table_name: str,
    batch_id: str,
) -> dict[int, int]:
    rows = conn.execute(
        text(
            f"SELECT source_row_number, raw_row_id FROM staging_db.{table_name} WHERE batch_id = :batch_id"
        ),
        {"batch_id": batch_id},
    ).fetchall()
    return {int(r[0]): int(r[1]) for r in rows}


def load_staging(
    stg_engine: Engine,
    extracted: dict[str, ExtractedDataset],
    bundle: TransformBundle,
) -> None:
    """Load Bronze (raw, rejected) and Silver (clean) tables in a single staging_db transaction."""
    unit_ext = extracted["used_cars_csv"]
    oil_ext = extracted["oil_prices_csv"]
    ur = bundle.unit_result
    or_ = bundle.oil_result

    df_unit_raw = unit_ext.dataframe.rename(columns=STAGING_UNIT_RAW_RENAME)
    df_oil_raw = oil_ext.dataframe

    with stg_engine.begin() as conn:
        # 1. Insert Raw batches
        conn.execute(
            text(
                """
                INSERT INTO staging_db.staging_unit_raw (
                    source_dataset_id, source_row_number, row_hash, source_file_hash,
                    batch_id, source_filename, load_timestamp,
                    car_name, registration_year, insurance_validity, fuel_type,
                    seats, kms_driven, ownsership, transmission, manufacturing_year,
                    mileage_kmpl_raw, engine_cc_raw, max_power_bhp_raw, torque_nm_raw
                ) VALUES (
                    :source_dataset_id, :source_row_number, :row_hash, :source_file_hash,
                    :batch_id, :source_filename, :load_timestamp,
                    :car_name, :registration_year, :insurance_validity, :fuel_type,
                    :seats, :kms_driven, :ownsership, :transmission, :manufacturing_year,
                    :mileage_kmpl_raw, :engine_cc_raw, :max_power_bhp_raw, :torque_nm_raw
                )
                """
            ),
            _df_to_records(df_unit_raw),
        )

        conn.execute(
            text(
                """
                INSERT INTO staging_db.staging_bbm_raw (
                    source_dataset_id, source_row_number, row_hash, source_file_hash,
                    batch_id, source_filename, load_timestamp,
                    year, country, iso3, currency_code, region, decade,
                    gasoline_usd_per_liter, gasoline_usd_per_gallon, gasoline_real_2024usd,
                    diesel_usd_per_liter, price_tier, oil_price_shock_idx, inflation_deflator_2024
                ) VALUES (
                    :source_dataset_id, :source_row_number, :row_hash, :source_file_hash,
                    :batch_id, :source_filename, :load_timestamp,
                    :year, :country, :iso3, :currency_code, :region, :decade,
                    :gasoline_usd_per_liter, :gasoline_usd_per_gallon, :gasoline_real_2024usd,
                    :diesel_usd_per_liter, :price_tier, :oil_price_shock_idx, :inflation_deflator_2024
                )
                """
            ),
            _df_to_records(df_oil_raw),
        )

        # 2. Map MySQL-generated raw_row_id via (batch_id, source_row_number)
        unit_raw_map = _fetch_raw_id_map(conn, "staging_unit_raw", bundle.batch_id)
        oil_raw_map = _fetch_raw_id_map(conn, "staging_bbm_raw", bundle.batch_id)

        # 3. Insert rejected rows
        if not ur.rejected_df.empty:
            df_rej = ur.rejected_df.drop(columns=["source_file_hash"]).copy()
            df_rej["raw_row_id"] = df_rej["source_row_number"].map(unit_raw_map)
            if df_rej["raw_row_id"].isna().any():
                raise RuntimeError("Gagal memetakan raw_row_id untuk staging_unit_rejected.")
            conn.execute(
                text(
                    """
                    INSERT INTO staging_db.staging_unit_rejected (
                        raw_row_id, source_dataset_id, source_row_number, row_hash,
                        batch_id, source_filename, load_timestamp,
                        car_name, registration_year, insurance_validity, fuel_type,
                        seats, kms_driven, ownsership, transmission, manufacturing_year,
                        mileage_kmpl_raw, engine_cc_raw, max_power_bhp_raw, torque_nm_raw,
                        reject_reason
                    ) VALUES (
                        :raw_row_id, :source_dataset_id, :source_row_number, :row_hash,
                        :batch_id, :source_filename, :load_timestamp,
                        :car_name, :registration_year, :insurance_validity, :fuel_type,
                        :seats, :kms_driven, :ownsership, :transmission, :manufacturing_year,
                        :mileage_kmpl_raw, :engine_cc_raw, :max_power_bhp_raw, :torque_nm_raw,
                        :reject_reason
                    )
                    """
                ),
                _df_to_records(df_rej),
            )

        # 4. Upsert staging_unit_clean (all 1,503 non-rejected rows)
        df_uclean = ur.clean_df.drop(columns=["source_file_hash"]).copy()
        df_uclean["source_raw_row_id"] = df_uclean["source_row_number"].map(unit_raw_map)
        if df_uclean["source_raw_row_id"].isna().any():
            raise RuntimeError("Gagal memetakan source_raw_row_id untuk staging_unit_clean.")
        conn.execute(
            text(
                """
                INSERT INTO staging_db.staging_unit_clean (
                    source_raw_row_id, source_dataset_id, source_row_number, row_hash,
                    car_name_clean, brand, model, registration_year, manufacturing_year,
                    insurance_validity, fuel_type, seats, kms_driven, ownership, transmission,
                    mileage_kmpl, engine_cc, torque_nm, usia_kendaraan, kms_per_tahun,
                    is_exact_duplicate, duplicate_group_id, dq_flag, dq_notes,
                    batch_id, source_filename, load_timestamp
                ) VALUES (
                    :source_raw_row_id, :source_dataset_id, :source_row_number, :row_hash,
                    :car_name_clean, :brand, :model, :registration_year, :manufacturing_year,
                    :insurance_validity, :fuel_type, :seats, :kms_driven, :ownership, :transmission,
                    :mileage_kmpl, :engine_cc, :torque_nm, :usia_kendaraan, :kms_per_tahun,
                    :is_exact_duplicate, :duplicate_group_id, :dq_flag, :dq_notes,
                    :batch_id, :source_filename, :load_timestamp
                )
                ON DUPLICATE KEY UPDATE
                    source_raw_row_id = VALUES(source_raw_row_id),
                    row_hash = VALUES(row_hash),
                    car_name_clean = VALUES(car_name_clean),
                    brand = VALUES(brand),
                    model = VALUES(model),
                    registration_year = VALUES(registration_year),
                    manufacturing_year = VALUES(manufacturing_year),
                    insurance_validity = VALUES(insurance_validity),
                    fuel_type = VALUES(fuel_type),
                    seats = VALUES(seats),
                    kms_driven = VALUES(kms_driven),
                    ownership = VALUES(ownership),
                    transmission = VALUES(transmission),
                    mileage_kmpl = VALUES(mileage_kmpl),
                    engine_cc = VALUES(engine_cc),
                    torque_nm = VALUES(torque_nm),
                    usia_kendaraan = VALUES(usia_kendaraan),
                    kms_per_tahun = VALUES(kms_per_tahun),
                    is_exact_duplicate = VALUES(is_exact_duplicate),
                    duplicate_group_id = VALUES(duplicate_group_id),
                    dq_flag = VALUES(dq_flag),
                    dq_notes = VALUES(dq_notes),
                    batch_id = VALUES(batch_id),
                    source_filename = VALUES(source_filename),
                    load_timestamp = VALUES(load_timestamp)
                """
            ),
            _df_to_records(df_uclean),
        )

        # 5. Upsert staging_bbm_clean (all 2,525 rows)
        df_oclean = or_.clean_df.drop(columns=["source_file_hash"]).copy()
        df_oclean["source_raw_row_id"] = df_oclean["source_row_number"].map(oil_raw_map)
        if df_oclean["source_raw_row_id"].isna().any():
            raise RuntimeError("Gagal memetakan source_raw_row_id untuk staging_bbm_clean.")
        conn.execute(
            text(
                """
                INSERT INTO staging_db.staging_bbm_clean (
                    source_raw_row_id, source_dataset_id, source_row_number, row_hash,
                    year, country, gasoline_usd_per_liter, diesel_usd_per_liter,
                    inflation_deflator_2024, oil_price_shock_idx, price_tier,
                    selisih_harga_bbm_usd, gasoline_real_2024usd, diesel_real_2024usd,
                    batch_id, source_filename, load_timestamp
                ) VALUES (
                    :source_raw_row_id, :source_dataset_id, :source_row_number, :row_hash,
                    :year, :country, :gasoline_usd_per_liter, :diesel_usd_per_liter,
                    :inflation_deflator_2024, :oil_price_shock_idx, :price_tier,
                    :selisih_harga_bbm_usd, :gasoline_real_2024usd, :diesel_real_2024usd,
                    :batch_id, :source_filename, :load_timestamp
                )
                ON DUPLICATE KEY UPDATE
                    source_raw_row_id = VALUES(source_raw_row_id),
                    source_row_number = VALUES(source_row_number),
                    row_hash = VALUES(row_hash),
                    gasoline_usd_per_liter = VALUES(gasoline_usd_per_liter),
                    diesel_usd_per_liter = VALUES(diesel_usd_per_liter),
                    inflation_deflator_2024 = VALUES(inflation_deflator_2024),
                    oil_price_shock_idx = VALUES(oil_price_shock_idx),
                    price_tier = VALUES(price_tier),
                    selisih_harga_bbm_usd = VALUES(selisih_harga_bbm_usd),
                    gasoline_real_2024usd = VALUES(gasoline_real_2024usd),
                    diesel_real_2024usd = VALUES(diesel_real_2024usd),
                    batch_id = VALUES(batch_id),
                    source_filename = VALUES(source_filename),
                    load_timestamp = VALUES(load_timestamp)
                """
            ),
            _df_to_records(df_oclean),
        )


def load_dwh_from_staging(
    stg_engine: Engine,
    dwh_engine: Engine,
    batch_id: str,
    *,
    reference_year: int = 2024,
    country_ref: str = "Indonesia",
) -> dict[str, int]:
    """Load 7 dimensions and 3 facts atomically in a single dwh_db InnoDB transaction."""
    with stg_engine.connect() as sconn:
        df_unit_rep = pd.read_sql(
            text("SELECT * FROM staging_db.staging_unit_clean WHERE is_exact_duplicate = 0"),
            sconn,
        )
        df_oil = pd.read_sql(text("SELECT * FROM staging_db.staging_bbm_clean"), sconn)

    if df_unit_rep.empty or df_oil.empty:
        raise RuntimeError("Data staging_unit_clean atau staging_bbm_clean kosong; tidak dapat memuat DWH.")

    with dwh_engine.begin() as conn:
        # 1. Upsert 7 Dimensions (SCD Type 1)
        all_years = sorted(
            set(df_oil["year"].astype(int).tolist())
            | set(df_unit_rep["manufacturing_year"].astype(int).tolist())
            | {int(y) for y in df_unit_rep["registration_year"].dropna().tolist()}
        )
        conn.execute(
            text(
                """
                INSERT INTO dwh_db.Dim_Waktu (tahun, batch_id)
                VALUES (:tahun, :batch_id)
                ON DUPLICATE KEY UPDATE batch_id = VALUES(batch_id)
                """
            ),
            [{"tahun": y, "batch_id": batch_id} for y in all_years],
        )

        # Deduplicate Dim_Mobil using canonical (case-insensitive) business key matching MySQL collation
        seen_mobil_bks: set[tuple[str, str, int]] = set()
        mobil_records: list[dict[str, Any]] = []
        for r in df_unit_rep.itertuples(index=False):
            bk = canonical_mobil_bk(r.car_name_clean, r.fuel_type, int(r.seats))
            if bk in seen_mobil_bks:
                continue
            seen_mobil_bks.add(bk)
            mobil_records.append(
                {
                    "car_name_clean": " ".join(str(r.car_name_clean).strip().split()),
                    "brand": r.brand,
                    "model": r.model,
                    "fuel_type": str(r.fuel_type).strip(),
                    "seats": int(r.seats),
                    "batch_id": batch_id,
                }
            )

        conn.execute(
            text(
                """
                INSERT INTO dwh_db.Dim_Mobil (car_name_clean, brand, model, fuel_type, seats, batch_id)
                VALUES (:car_name_clean, :brand, :model, :fuel_type, :seats, :batch_id)
                ON DUPLICATE KEY UPDATE
                    brand = VALUES(brand),
                    model = VALUES(model),
                    batch_id = VALUES(batch_id)
                """
            ),
            mobil_records,
        )

        countries = sorted(df_oil["country"].unique().tolist())
        conn.execute(
            text(
                """
                INSERT INTO dwh_db.Dim_Negara (country, batch_id)
                VALUES (:country, :batch_id)
                ON DUPLICATE KEY UPDATE batch_id = VALUES(batch_id)
                """
            ),
            [{"country": c, "batch_id": batch_id} for c in countries],
        )

        tiers = sorted(df_oil["price_tier"].unique().tolist())
        conn.execute(
            text(
                """
                INSERT INTO dwh_db.Dim_Tingkat_Harga (price_tier, tier_order, batch_id)
                VALUES (:price_tier, :tier_order, :batch_id)
                ON DUPLICATE KEY UPDATE
                    tier_order = VALUES(tier_order),
                    batch_id = VALUES(batch_id)
                """
            ),
            [
                {
                    "price_tier": t,
                    "tier_order": PRICE_TIER_ORDER.get(t, 99),
                    "batch_id": batch_id,
                }
                for t in tiers
            ],
        )

        transmissions = sorted(df_unit_rep["transmission"].unique().tolist())
        conn.execute(
            text(
                """
                INSERT INTO dwh_db.Dim_Transmisi (transmission, batch_id)
                VALUES (:transmission, :batch_id)
                ON DUPLICATE KEY UPDATE batch_id = VALUES(batch_id)
                """
            ),
            [{"transmission": t, "batch_id": batch_id} for t in transmissions],
        )

        ownerships = sorted(df_unit_rep["ownership"].unique().tolist())
        conn.execute(
            text(
                """
                INSERT INTO dwh_db.Dim_Kepemilikan (ownership, ownership_order, batch_id)
                VALUES (:ownership, :ownership_order, :batch_id)
                ON DUPLICATE KEY UPDATE
                    ownership_order = VALUES(ownership_order),
                    batch_id = VALUES(batch_id)
                """
            ),
            [
                {
                    "ownership": o,
                    "ownership_order": OWNERSHIP_ORDER.get(o, 99),
                    "batch_id": batch_id,
                }
                for o in ownerships
            ],
        )

        insurances = sorted(df_unit_rep["insurance_validity"].unique().tolist())
        conn.execute(
            text(
                """
                INSERT INTO dwh_db.Dim_Asuransi (insurance_validity, batch_id)
                VALUES (:insurance_validity, :batch_id)
                ON DUPLICATE KEY UPDATE batch_id = VALUES(batch_id)
                """
            ),
            [{"insurance_validity": ins, "batch_id": batch_id} for ins in insurances],
        )

        # 2. Lookup surrogate keys
        waktu_map = {
            int(r[0]): int(r[1])
            for r in conn.execute(text("SELECT tahun, waktu_key FROM dwh_db.Dim_Waktu")).fetchall()
        }
        mobil_map = {
            canonical_mobil_bk(r[0], r[1], int(r[2])): int(r[3])
            for r in conn.execute(
                text("SELECT car_name_clean, fuel_type, seats, mobil_key FROM dwh_db.Dim_Mobil")
            ).fetchall()
        }
        negara_map = {
            r[0]: int(r[1])
            for r in conn.execute(text("SELECT country, negara_key FROM dwh_db.Dim_Negara")).fetchall()
        }
        tier_map = {
            r[0]: int(r[1])
            for r in conn.execute(
                text("SELECT price_tier, tingkat_harga_key FROM dwh_db.Dim_Tingkat_Harga")
            ).fetchall()
        }
        trans_map = {
            r[0]: int(r[1])
            for r in conn.execute(
                text("SELECT transmission, transmisi_key FROM dwh_db.Dim_Transmisi")
            ).fetchall()
        }
        owner_map = {
            r[0]: int(r[1])
            for r in conn.execute(
                text("SELECT ownership, kepemilikan_key FROM dwh_db.Dim_Kepemilikan")
            ).fetchall()
        }
        ins_map = {
            r[0]: int(r[1])
            for r in conn.execute(
                text("SELECT insurance_validity, asuransi_key FROM dwh_db.Dim_Asuransi")
            ).fetchall()
        }

        # 3. Upsert Fact_Unit_Mobil (1,106 representative rows) with explicit key validation
        fact_unit_records: list[dict[str, Any]] = []
        for r in df_unit_rep.itertuples(index=False):
            reg_y = _none_if_na(r.registration_year)
            m_bk = canonical_mobil_bk(r.car_name_clean, r.fuel_type, int(r.seats))
            if m_bk not in mobil_map:
                raise RuntimeError(
                    f"Missing mobil_key untuk source_row_number={r.source_row_number}, business_key={m_bk}"
                )
            mfg_y = int(r.manufacturing_year)
            if mfg_y not in waktu_map:
                raise RuntimeError(
                    f"Missing manufacturing_waktu_key untuk source_row_number={r.source_row_number}, tahun={mfg_y}"
                )
            if reg_y is not None and int(reg_y) not in waktu_map:
                raise RuntimeError(
                    f"Missing registration_waktu_key untuk source_row_number={r.source_row_number}, tahun={reg_y}"
                )

            fact_unit_records.append(
                {
                    "manufacturing_waktu_key": waktu_map[mfg_y],
                    "registration_waktu_key": waktu_map[int(reg_y)] if reg_y is not None else None,
                    "mobil_key": mobil_map[m_bk],
                    "transmisi_key": trans_map[r.transmission],
                    "kepemilikan_key": owner_map[r.ownership],
                    "asuransi_key": ins_map[r.insurance_validity],
                    "source_dataset_id": r.source_dataset_id,
                    "source_row_number": int(r.source_row_number),
                    "row_hash": r.row_hash,
                    "kms_driven": int(r.kms_driven),
                    "engine_cc": int(r.engine_cc) if _none_if_na(r.engine_cc) is not None else None,
                    "mileage_kmpl": float(r.mileage_kmpl) if _none_if_na(r.mileage_kmpl) is not None else None,
                    "torque_nm": float(r.torque_nm) if _none_if_na(r.torque_nm) is not None else None,
                    "usia_kendaraan": int(r.usia_kendaraan),
                    "kms_per_tahun": float(r.kms_per_tahun),
                    "dq_flag": r.dq_flag,
                    "unit_count": 1,
                    "batch_id": batch_id,
                }
            )

        conn.execute(
            text(
                """
                INSERT INTO dwh_db.Fact_Unit_Mobil (
                    manufacturing_waktu_key, registration_waktu_key, mobil_key,
                    transmisi_key, kepemilikan_key, asuransi_key,
                    source_dataset_id, source_row_number, row_hash,
                    kms_driven, engine_cc, mileage_kmpl, torque_nm,
                    usia_kendaraan, kms_per_tahun, dq_flag, unit_count, batch_id
                ) VALUES (
                    :manufacturing_waktu_key, :registration_waktu_key, :mobil_key,
                    :transmisi_key, :kepemilikan_key, :asuransi_key,
                    :source_dataset_id, :source_row_number, :row_hash,
                    :kms_driven, :engine_cc, :mileage_kmpl, :torque_nm,
                    :usia_kendaraan, :kms_per_tahun, :dq_flag, :unit_count, :batch_id
                )
                ON DUPLICATE KEY UPDATE
                    manufacturing_waktu_key = VALUES(manufacturing_waktu_key),
                    registration_waktu_key = VALUES(registration_waktu_key),
                    mobil_key = VALUES(mobil_key),
                    transmisi_key = VALUES(transmisi_key),
                    kepemilikan_key = VALUES(kepemilikan_key),
                    asuransi_key = VALUES(asuransi_key),
                    row_hash = VALUES(row_hash),
                    kms_driven = VALUES(kms_driven),
                    engine_cc = VALUES(engine_cc),
                    mileage_kmpl = VALUES(mileage_kmpl),
                    torque_nm = VALUES(torque_nm),
                    usia_kendaraan = VALUES(usia_kendaraan),
                    kms_per_tahun = VALUES(kms_per_tahun),
                    dq_flag = VALUES(dq_flag),
                    batch_id = VALUES(batch_id)
                """
            ),
            fact_unit_records,
        )

        # 4. Upsert Fact_Harga_BBM (2,525 rows)
        fact_harga_records = [
            {
                "waktu_key": waktu_map[int(r.year)],
                "negara_key": negara_map[r.country],
                "tingkat_harga_key": tier_map[r.price_tier],
                "gasoline_usd_per_liter": float(r.gasoline_usd_per_liter),
                "diesel_usd_per_liter": float(r.diesel_usd_per_liter),
                "selisih_harga_bbm_usd": float(r.selisih_harga_bbm_usd),
                "inflation_deflator_2024": float(r.inflation_deflator_2024),
                "gasoline_real_2024usd": float(r.gasoline_real_2024usd),
                "diesel_real_2024usd": float(r.diesel_real_2024usd),
                "oil_price_shock_idx": float(r.oil_price_shock_idx),
                "batch_id": batch_id,
            }
            for r in df_oil.itertuples(index=False)
        ]

        conn.execute(
            text(
                """
                INSERT INTO dwh_db.Fact_Harga_BBM (
                    waktu_key, negara_key, tingkat_harga_key,
                    gasoline_usd_per_liter, diesel_usd_per_liter, selisih_harga_bbm_usd,
                    inflation_deflator_2024, gasoline_real_2024usd, diesel_real_2024usd,
                    oil_price_shock_idx, batch_id
                ) VALUES (
                    :waktu_key, :negara_key, :tingkat_harga_key,
                    :gasoline_usd_per_liter, :diesel_usd_per_liter, :selisih_harga_bbm_usd,
                    :inflation_deflator_2024, :gasoline_real_2024usd, :diesel_real_2024usd,
                    :oil_price_shock_idx, :batch_id
                )
                ON DUPLICATE KEY UPDATE
                    tingkat_harga_key = VALUES(tingkat_harga_key),
                    gasoline_usd_per_liter = VALUES(gasoline_usd_per_liter),
                    diesel_usd_per_liter = VALUES(diesel_usd_per_liter),
                    selisih_harga_bbm_usd = VALUES(selisih_harga_bbm_usd),
                    inflation_deflator_2024 = VALUES(inflation_deflator_2024),
                    gasoline_real_2024usd = VALUES(gasoline_real_2024usd),
                    diesel_real_2024usd = VALUES(diesel_real_2024usd),
                    oil_price_shock_idx = VALUES(oil_price_shock_idx),
                    batch_id = VALUES(batch_id)
                """
            ),
            fact_harga_records,
        )

        # 5. Build and upsert Fact_Biaya_BBM_Unit (multi-year manufacturing_year + 1 .. 2024)
        unit_key_rows = conn.execute(
            text(
                """
                SELECT source_dataset_id, source_row_number, fact_unit_key, mobil_key
                FROM dwh_db.Fact_Unit_Mobil
                """
            )
        ).fetchall()
        unit_key_map = {(r[0], int(r[1])): (int(r[2]), int(r[3])) for r in unit_key_rows}

        biaya_df = build_fact_biaya_rows(
            df_unit_rep,
            df_oil,
            reference_year=reference_year,
            country_ref=country_ref,
        )

        negara_ref_key = negara_map[country_ref]
        fact_biaya_records: list[dict[str, Any]] = []
        valid_years_by_unit: dict[int, set[int]] = {}

        for r in biaya_df.itertuples(index=False):
            f_unit_key, f_mobil_key = unit_key_map[(r.source_dataset_id, int(r.source_row_number))]
            w_key = waktu_map[int(r.tahun_pemakaian)]
            valid_years_by_unit.setdefault(f_unit_key, set()).add(w_key)

            fact_biaya_records.append(
                {
                    "fact_unit_key": f_unit_key,
                    "mobil_key": f_mobil_key,
                    "waktu_key": w_key,
                    "negara_key": negara_ref_key,
                    "harga_bbm_usd_per_liter": _none_if_na(r.harga_bbm_usd_per_liter),
                    "harga_bbm_real_2024usd_per_liter": _none_if_na(r.harga_bbm_real_2024usd_per_liter),
                    "estimasi_jarak_tempuh_km": float(r.estimasi_jarak_tempuh_km),
                    "biaya_bbm_per_km_usd": _none_if_na(r.biaya_bbm_per_km_usd),
                    "biaya_bbm_per_km_real_2024usd": _none_if_na(r.biaya_bbm_per_km_real_2024usd),
                    "estimasi_total_biaya_bbm_usd": _none_if_na(r.estimasi_total_biaya_bbm_usd),
                    "batch_id": batch_id,
                }
            )

        # Controlled DELETE only for out-of-range years if a unit's manufacturing_year changed
        existing_biaya = conn.execute(
            text(
                """
                SELECT fact_biaya_key, fact_unit_key, waktu_key
                FROM dwh_db.Fact_Biaya_BBM_Unit
                WHERE negara_key = :negara_key
                """
            ),
            {"negara_key": negara_ref_key},
        ).fetchall()
        obsolete_keys = [
            int(row[0])
            for row in existing_biaya
            if int(row[2]) not in valid_years_by_unit.get(int(row[1]), set())
        ]
        if obsolete_keys:
            conn.execute(
                build_delete_obsolete_biaya_stmt(),
                {"keys": list(obsolete_keys)},
            )

        conn.execute(
            text(
                """
                INSERT INTO dwh_db.Fact_Biaya_BBM_Unit (
                    fact_unit_key, mobil_key, waktu_key, negara_key,
                    harga_bbm_usd_per_liter, harga_bbm_real_2024usd_per_liter,
                    estimasi_jarak_tempuh_km, biaya_bbm_per_km_usd,
                    biaya_bbm_per_km_real_2024usd, estimasi_total_biaya_bbm_usd,
                    batch_id
                ) VALUES (
                    :fact_unit_key, :mobil_key, :waktu_key, :negara_key,
                    :harga_bbm_usd_per_liter, :harga_bbm_real_2024usd_per_liter,
                    :estimasi_jarak_tempuh_km, :biaya_bbm_per_km_usd,
                    :biaya_bbm_per_km_real_2024usd, :estimasi_total_biaya_bbm_usd,
                    :batch_id
                )
                ON DUPLICATE KEY UPDATE
                    mobil_key = VALUES(mobil_key),
                    harga_bbm_usd_per_liter = VALUES(harga_bbm_usd_per_liter),
                    harga_bbm_real_2024usd_per_liter = VALUES(harga_bbm_real_2024usd_per_liter),
                    estimasi_jarak_tempuh_km = VALUES(estimasi_jarak_tempuh_km),
                    biaya_bbm_per_km_usd = VALUES(biaya_bbm_per_km_usd),
                    biaya_bbm_per_km_real_2024usd = VALUES(biaya_bbm_per_km_real_2024usd),
                    estimasi_total_biaya_bbm_usd = VALUES(estimasi_total_biaya_bbm_usd),
                    batch_id = VALUES(batch_id)
                """
            ),
            fact_biaya_records,
        )

    return {
        "fact_unit_mobil": len(fact_unit_records),
        "fact_harga_bbm": len(fact_harga_records),
        "fact_biaya_bbm_unit": len(fact_biaya_records),
    }


def run_post_load_checks(dwh_engine: Engine) -> dict[str, int]:
    """Run read-only post-load completeness and integrity checks on dwh_db."""
    with dwh_engine.connect() as conn:
        missing_periods = conn.execute(
            text(
                """
                SELECT COUNT(*) FROM (
                    SELECT fum.fact_unit_key,
                           (2024 - dw_mfg.tahun) AS expected_periods,
                           COUNT(fbb.fact_biaya_key) AS actual_periods
                    FROM dwh_db.Fact_Unit_Mobil AS fum
                    INNER JOIN dwh_db.Dim_Waktu AS dw_mfg
                        ON fum.manufacturing_waktu_key = dw_mfg.waktu_key
                    LEFT JOIN dwh_db.Fact_Biaya_BBM_Unit AS fbb
                        ON fum.fact_unit_key = fbb.fact_unit_key
                    GROUP BY fum.fact_unit_key, dw_mfg.tahun
                    HAVING expected_periods <> actual_periods
                ) AS mismatch
                """
            )
        ).scalar_one()

        invalid_cng = conn.execute(
            text(
                """
                SELECT COUNT(*)
                FROM dwh_db.Fact_Biaya_BBM_Unit AS fbb
                INNER JOIN dwh_db.Dim_Mobil AS dm ON fbb.mobil_key = dm.mobil_key
                WHERE dm.fuel_type = 'CNG'
                  AND (
                      fbb.harga_bbm_usd_per_liter IS NOT NULL
                      OR fbb.biaya_bbm_per_km_usd IS NOT NULL
                      OR fbb.estimasi_total_biaya_bbm_usd IS NOT NULL
                  )
                """
            )
        ).scalar_one()

    return {
        "missing_period_units": int(missing_periods),
        "invalid_cng_cost_rows": int(invalid_cng),
    }
