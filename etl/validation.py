"""Validation stage for Borneo Auto Prima DWH ETL (ERROR vs WARNING checks)."""

from __future__ import annotations

from dataclasses import dataclass

from etl.config import Settings, get_settings
from etl.extract import OIL_PRICES_SPEC, USED_CARS_SPEC, ExtractedDataset, extract_all
from etl.transform import (
    VALID_FUEL_TYPES,
    VALID_INSURANCE,
    VALID_OWNERSHIPS,
    VALID_SEATS,
    VALID_TRANSMISSIONS,
    TransformBundle,
    transform_all,
)


@dataclass(frozen=True)
class ValidationIssue:
    """Single validation finding classified as ERROR or WARNING."""

    severity: str  # "ERROR" or "WARNING"
    code: str
    message: str
    count: int = 0


@dataclass(frozen=True)
class ValidationReport:
    """Aggregated validation report across Extract and Transform outputs."""

    batch_id: str
    passed: bool
    errors: tuple[ValidationIssue, ...]
    warnings: tuple[ValidationIssue, ...]
    summary: dict[str, object]


def run_all_validations(
    extracted: dict[str, ExtractedDataset],
    bundle: TransformBundle,
    settings: Settings | None = None,
) -> ValidationReport:
    """Validate headers, lineage, reconciliation, ranges, nulls, and business rules."""
    cfg = settings or get_settings()
    errors: list[ValidationIssue] = []
    warnings: list[ValidationIssue] = []

    unit_ext = extracted["used_cars_csv"]
    oil_ext = extracted["oil_prices_csv"]
    ur = bundle.unit_result
    or_ = bundle.oil_result

    # 1. Header & lineage checks
    if tuple(unit_ext.dataframe.columns[-13:]) != USED_CARS_SPEC.expected_headers:
        errors.append(ValidationIssue("ERROR", "HEADER_USED_CARS", "Header Used Car tidak sesuai spesifikasi."))
    if tuple(oil_ext.dataframe.columns[-13:]) != OIL_PRICES_SPEC.expected_headers:
        errors.append(ValidationIssue("ERROR", "HEADER_OIL", "Header Oil Dataset tidak sesuai spesifikasi."))

    for name, df in [("unit_raw", unit_ext.dataframe), ("oil_raw", oil_ext.dataframe)]:
        for col in ("source_dataset_id", "source_row_number", "row_hash", "source_file_hash", "batch_id", "source_filename", "load_timestamp"):
            if col not in df.columns or df[col].isna().any():
                errors.append(ValidationIssue("ERROR", "LINEAGE_MISSING", f"Lineage '{col}' tidak lengkap pada {name}."))
        if df["row_hash"].str.len().ne(64).any() or df["source_file_hash"].str.len().ne(64).any():
            errors.append(ValidationIssue("ERROR", "HASH_INVALID", f"Format SHA-256 tidak valid pada {name}."))

    # 2. Exact reconciliation checks:
    #    raw = clean_staging + rejected
    #    clean_staging = clean_representative + clean_duplicate
    #    total_exact_duplicates = clean_duplicate + rejected_duplicate
    reconciled_raw = len(ur.clean_df) + len(ur.rejected_df)
    if reconciled_raw != ur.source_row_count:
        errors.append(
            ValidationIssue(
                "ERROR",
                "RECONCILIATION_RAW_MISMATCH",
                f"Rekonsiliasi raw != clean_staging + rejected: {ur.source_row_count} != {reconciled_raw}.",
                count=abs(ur.source_row_count - reconciled_raw),
            )
        )

    reconciled_clean = ur.representative_count + ur.clean_duplicate_count
    if reconciled_clean != len(ur.clean_df):
        errors.append(
            ValidationIssue(
                "ERROR",
                "RECONCILIATION_CLEAN_MISMATCH",
                f"Rekonsiliasi clean_staging != rep + dup: {len(ur.clean_df)} != {reconciled_clean}.",
                count=abs(len(ur.clean_df) - reconciled_clean),
            )
        )

    if ur.clean_duplicate_count + ur.rejected_duplicate_count != ur.total_exact_duplicates:
        errors.append(
            ValidationIssue(
                "ERROR",
                "RECONCILIATION_DUP_MISMATCH",
                "Total duplikat tidak konsisten antara clean_duplicate + rejected_duplicate.",
            )
        )

    # Verify disjoint source_row_number mapping for raw_row_id / source_raw_row_id
    clean_rows_set = set(ur.clean_df["source_row_number"].tolist())
    rej_rows_set = set(ur.rejected_df["source_row_number"].tolist())
    raw_rows_set = set(unit_ext.dataframe["source_row_number"].astype(int).tolist())
    if (clean_rows_set & rej_rows_set) or ((clean_rows_set | rej_rows_set) != raw_rows_set):
        errors.append(
            ValidationIssue(
                "ERROR",
                "SOURCE_ROW_MAPPING_ERROR",
                "Pemetaan source_row_number antara raw, clean, dan rejected tidak tepat 1:1.",
            )
        )

    if len(or_.clean_df) != or_.source_row_count:
        errors.append(
            ValidationIssue(
                "ERROR",
                "OIL_ROW_MISMATCH",
                f"Jumlah baris BBM clean ({len(or_.clean_df)}) != raw ({or_.source_row_count}).",
            )
        )

    # 3. Clean unit rules
    cdf = ur.clean_df
    if "max_power_bhp" in cdf.columns or "max_power(bhp)" in cdf.columns:
        errors.append(ValidationIssue("ERROR", "FORBIDDEN_MAX_POWER", "Kolom max_power_bhp tidak boleh ada di output Gold/clean."))

    rep_df = ur.representative_df
    if rep_df["row_hash"].duplicated().any():
        cnt = int(rep_df["row_hash"].duplicated().sum())
        errors.append(ValidationIssue("ERROR", "DUPLICATE_IN_REPRESENTATIVE", "Terdapat duplikat pada himpunan representatif (is_exact_duplicate=0).", count=cnt))

    for col in ("car_name_clean", "brand", "model", "manufacturing_year", "insurance_validity", "fuel_type", "seats", "kms_driven", "ownership", "transmission"):
        if cdf[col].isna().any():
            errors.append(ValidationIssue("ERROR", "NULL_REQUIRED_UNIT", f"Kolom wajib '{col}' mengandung NULL.", count=int(cdf[col].isna().sum())))

    if not cdf["seats"].isin(VALID_SEATS).all():
        errors.append(ValidationIssue("ERROR", "INVALID_SEATS", "Terdapat nilai seats di luar {4,5,6,7,8}."))
    if not cdf["fuel_type"].isin(VALID_FUEL_TYPES).all():
        errors.append(ValidationIssue("ERROR", "INVALID_FUEL", "Terdapat fuel_type tidak valid."))
    if not cdf["transmission"].isin(VALID_TRANSMISSIONS).all():
        errors.append(ValidationIssue("ERROR", "INVALID_TRANSMISSION", "Terdapat transmission tidak valid."))
    if not cdf["ownership"].isin(VALID_OWNERSHIPS).all():
        errors.append(ValidationIssue("ERROR", "INVALID_OWNERSHIP", "Terdapat ownership tidak valid."))
    if not cdf["insurance_validity"].isin(VALID_INSURANCE).all():
        errors.append(ValidationIssue("ERROR", "INVALID_INSURANCE", "Terdapat insurance_validity tidak valid."))
    if (cdf["kms_driven"] <= 0).any():
        errors.append(ValidationIssue("ERROR", "INVALID_KMS_DRIVEN", "Terdapat kms_driven <= 0."))

    non_null_mil = cdf["mileage_kmpl"].dropna()
    if ((non_null_mil <= 0) | (non_null_mil > 50)).any():
        errors.append(ValidationIssue("ERROR", "INVALID_MILEAGE_RANGE", "Terdapat mileage_kmpl di luar (0, 50]."))

    non_null_eng = cdf["engine_cc"].dropna()
    if ((non_null_eng < 500) | (non_null_eng > 6500)).any():
        errors.append(ValidationIssue("ERROR", "INVALID_ENGINE_RANGE", "Terdapat engine_cc di luar [500, 6500]."))

    non_null_trq = cdf["torque_nm"].dropna()
    if ((non_null_trq <= 0) | (non_null_trq > 1000)).any():
        errors.append(ValidationIssue("ERROR", "INVALID_TORQUE_RANGE", "Terdapat torque_nm di luar (0, 1000]."))

    # 4. Oil clean rules (7 scoped cols + 3 derived cols)
    odf = or_.clean_df
    for forbidden in ("iso3", "currency_code", "region", "decade", "gasoline_usd_per_gallon"):
        if forbidden in odf.columns:
            errors.append(ValidationIssue("ERROR", "OUT_OF_SCOPE_OIL_COL", f"Kolom '{forbidden}' tidak boleh masuk ke staging_bbm_clean."))

    if odf.isna().any().any():
        errors.append(ValidationIssue("ERROR", "NULL_IN_OIL", "Terdapat nilai NULL pada staging_bbm_clean."))

    if odf.duplicated(subset=["year", "country"]).any():
        errors.append(ValidationIssue("ERROR", "DUPLICATE_OIL_KEY", "Terdapat duplikat (year, country) pada staging_bbm_clean."))

    has_ref = ((odf["country"] == cfg.country_ref) & (odf["year"] == cfg.reference_year)).any()
    if not has_ref:
        errors.append(ValidationIssue("ERROR", "MISSING_REF_COUNTRY_YEAR", f"Referensi {cfg.country_ref} tahun {cfg.reference_year} tidak ditemukan."))

    # 5. WARNINGS (audit anomalies & business limitations)
    if len(ur.rejected_df) > 0:
        warnings.append(ValidationIssue("WARNING", "REJECTED_SHIFTED_ROWS", "Baris bergeser/fatal dipisahkan ke staging_unit_rejected.", count=len(ur.rejected_df)))
    if ur.total_exact_duplicates > 0:
        warnings.append(ValidationIssue("WARNING", "EXACT_DUPLICATES", "Baris duplikat persis terdeteksi (tanpa VIN, 1 representatif diteruskan).", count=ur.total_exact_duplicates))
    for code, cnt in ur.anomaly_counts.items():
        if cnt > 0:
            warnings.append(ValidationIssue("WARNING", code, f"Nilai anomali di-set NULL pada clean ({code}).", count=cnt))
    for code, cnt in ur.warning_counts.items():
        if cnt > 0:
            warnings.append(ValidationIssue("WARNING", code, f"Peringatan kualitas data ({code}).", count=cnt))
    if ur.cng_clean_count > 0:
        warnings.append(ValidationIssue("WARNING", "CNG_NO_FUEL_PRICE", f"Unit CNG tidak memiliki padanan harga BBM di sumber (clean={ur.cng_clean_count}, rep={ur.cng_representative_count}).", count=ur.cng_representative_count))

    summary = {
        "unit_raw": ur.source_row_count,
        "unit_clean_staging": len(ur.clean_df),
        "unit_clean_representative": ur.representative_count,
        "unit_clean_duplicate": ur.clean_duplicate_count,
        "unit_rejected": len(ur.rejected_df),
        "unit_rejected_duplicate": ur.rejected_duplicate_count,
        "unit_exact_duplicates_total": ur.total_exact_duplicates,
        "unit_cng_clean": ur.cng_clean_count,
        "unit_cng_representative": ur.cng_representative_count,
        "oil_source": or_.source_row_count,
        "oil_clean": len(or_.clean_df),
        "oil_countries": or_.country_count,
        "oil_years": f"{or_.year_min}-{or_.year_max}",
    }

    return ValidationReport(
        batch_id=bundle.batch_id,
        passed=(len(errors) == 0),
        errors=tuple(errors),
        warnings=tuple(warnings),
        summary=summary,
    )


if __name__ == "__main__":
    ext = extract_all()
    bnd = transform_all(extracted=ext)
    rpt = run_all_validations(extracted=ext, bundle=bnd)

    print(f"[VALIDATION {'PASS' if rpt.passed else 'FAIL'}] batch_id={rpt.batch_id}")
    print("  Summary:", rpt.summary)
    print(f"  Errors ({len(rpt.errors)}):")
    for err in rpt.errors:
        print(f"    - [{err.code}] {err.message} (count={err.count})")
    print(f"  Warnings ({len(rpt.warnings)}):")
    for wrn in rpt.warnings:
        print(f"    - [{wrn.code}] {wrn.message} (count={wrn.count})")
