"""Transform stage for Borneo Auto Prima DWH ETL (Silver layer cleansing & enrichment)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

import pandas as pd

from etl.config import Settings, get_settings
from etl.extract import ExtractedDataset, extract_all

VALID_FUEL_TYPES = {"Petrol", "Diesel", "CNG"}
VALID_SEATS = {4, 5, 6, 7, 8}
VALID_TRANSMISSIONS = {"Manual", "Automatic"}
VALID_OWNERSHIPS = {"First Owner", "Second Owner", "Third Owner", "Fifth Owner"}
VALID_INSURANCE = {"Comprehensive", "Third Party", "Zero Dep", "Not Available"}

MULTI_WORD_BRANDS = ("Land Rover",)
YEAR_PREFIX_RE = re.compile(r"^(19|20)\d{2}\s+")
REG_MMM_YY_RE = re.compile(r"^[A-Za-z]{3}-(\d{2})$")
REG_YYYY_RE = re.compile(r"^((?:19|20)\d{2})$")


@dataclass(frozen=True)
class UnitTransformResult:
    """Result of transforming Used Car Dataset into Silver clean and rejected DataFrames."""

    source_row_count: int
    clean_df: pd.DataFrame
    rejected_df: pd.DataFrame
    representative_count: int
    clean_duplicate_count: int
    total_exact_duplicates: int
    rejected_duplicate_count: int
    anomaly_counts: dict[str, int]
    warning_counts: dict[str, int]
    cng_clean_count: int
    cng_representative_count: int

    @property
    def representative_df(self) -> pd.DataFrame:
        """Return only the non-duplicate representative rows (is_exact_duplicate == 0)."""
        if self.clean_df.empty:
            return self.clean_df
        return self.clean_df[self.clean_df["is_exact_duplicate"] == 0].copy()


@dataclass(frozen=True)
class OilTransformResult:
    """Result of transforming Oil Dataset into Silver clean DataFrame."""

    source_row_count: int
    clean_df: pd.DataFrame
    country_count: int
    year_min: int
    year_max: int


@dataclass(frozen=True)
class TransformBundle:
    """Combined Silver transformation outputs for both source datasets."""

    batch_id: str
    reference_year: int
    country_ref: str
    unit_result: UnitTransformResult
    oil_result: OilTransformResult


def _normalize_insurance(val: str) -> str:
    cleaned = val.strip()
    if cleaned == "Third Party insurance":
        return "Third Party"
    return cleaned


def _parse_registration_year(val: str) -> int | None:
    cleaned = val.strip()
    m_yy = REG_MMM_YY_RE.fullmatch(cleaned)
    if m_yy:
        yy = int(m_yy.group(1))
        return 2000 + yy if yy <= 30 else 1900 + yy
    m_yyyy = REG_YYYY_RE.fullmatch(cleaned)
    if m_yyyy:
        return int(m_yyyy.group(1))
    return None


def _extract_brand_and_model(car_name_clean: str) -> tuple[str, str]:
    without_year = YEAR_PREFIX_RE.sub("", car_name_clean).strip()
    for multi in MULTI_WORD_BRANDS:
        if without_year.startswith(multi + " ") or without_year == multi:
            model = without_year[len(multi):].strip() or multi
            return multi, model
    parts = without_year.split(maxsplit=1)
    brand = parts[0] if parts else "Unknown"
    model = parts[1].strip() if len(parts) > 1 else brand
    return brand, model


def _try_parse_int(val: str) -> int | None:
    cleaned = val.strip()
    if not cleaned:
        return None
    try:
        fval = float(cleaned)
        if fval.is_integer():
            return int(fval)
        return None
    except ValueError:
        return None


def _try_parse_float(val: str) -> float | None:
    cleaned = val.strip()
    if not cleaned:
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def transform_used_cars(
    extracted: ExtractedDataset,
    reference_year: int = 2024,
) -> UnitTransformResult:
    """Clean, validate, deduplicate, and enrich Used Car raw rows into Silver tables."""
    df = extracted.dataframe.copy()
    source_count = len(df)

    # Deterministic duplicate group ID & exact duplicate flag based on raw row_hash
    group_codes, _ = pd.factorize(df["row_hash"], sort=False)
    df["duplicate_group_id"] = group_codes + 1
    df["is_exact_duplicate"] = df["row_hash"].duplicated(keep="first").astype(int)
    total_exact_duplicates = int(df["is_exact_duplicate"].sum())

    clean_rows: list[dict[str, Any]] = []
    rejected_rows: list[dict[str, Any]] = []
    rejected_dup_count = 0
    clean_dup_count = 0

    anomaly_counts = {
        "ANOMALY_MILEAGE": 0,
        "ANOMALY_ENGINE": 0,
        "ANOMALY_TORQUE": 0,
    }
    warning_counts = {
        "OUTLIER_KMS_WARNING": 0,
        "REG_YEAR_MISSING": 0,
    }

    for row in df.itertuples(index=False):
        reasons: list[str] = []

        fuel = row.fuel_type.strip()
        if fuel not in VALID_FUEL_TYPES:
            reasons.append(f"invalid_fuel_type={fuel!r}")

        seats_val = _try_parse_int(row.seats)
        if seats_val is None or seats_val not in VALID_SEATS:
            reasons.append(f"invalid_seats={row.seats!r}")

        trans = row.transmission.strip()
        if trans not in VALID_TRANSMISSIONS:
            reasons.append(f"invalid_transmission={trans!r}")

        ownership = row.ownsership.strip()
        if ownership not in VALID_OWNERSHIPS:
            reasons.append(f"invalid_ownership={ownership!r}")

        mfg_year = _try_parse_int(row.manufacturing_year)
        if mfg_year is None or not (1924 <= mfg_year <= reference_year):
            reasons.append(f"invalid_manufacturing_year={row.manufacturing_year!r}")

        ins_norm = _normalize_insurance(row.insurance_validity)
        if ins_norm not in VALID_INSURANCE:
            reasons.append(f"invalid_insurance={row.insurance_validity!r}")

        kms_val = _try_parse_int(row.kms_driven)
        if kms_val is None or kms_val <= 0:
            reasons.append(f"invalid_kms_driven={row.kms_driven!r}")

        if reasons:
            if row.is_exact_duplicate == 1:
                rejected_dup_count += 1
            rejected_rows.append(
                {
                    "source_dataset_id": row.source_dataset_id,
                    "source_row_number": int(row.source_row_number),
                    "row_hash": row.row_hash,
                    "source_file_hash": row.source_file_hash,
                    "batch_id": row.batch_id,
                    "source_filename": row.source_filename,
                    "load_timestamp": row.load_timestamp,
                    "car_name": row.car_name,
                    "registration_year": row.registration_year,
                    "insurance_validity": row.insurance_validity,
                    "fuel_type": row.fuel_type,
                    "seats": row.seats,
                    "kms_driven": row.kms_driven,
                    "ownsership": row.ownsership,
                    "transmission": row.transmission,
                    "manufacturing_year": row.manufacturing_year,
                    "mileage_kmpl_raw": getattr(row, "_16", ""),
                    "engine_cc_raw": getattr(row, "_17", ""),
                    "max_power_bhp_raw": getattr(row, "_18", ""),
                    "torque_nm_raw": getattr(row, "_19", ""),
                    "reject_reason": "; ".join(reasons)[:255],
                }
            )
            continue

        # Valid non-rejected record: keep all 1,503 rows in staging_unit_clean
        # (is_exact_duplicate=0 for representatives, 1 for exact duplicates)
        if row.is_exact_duplicate == 1:
            clean_dup_count += 1

        assert mfg_year is not None and seats_val is not None and kms_val is not None

        car_name_clean = " ".join(row.car_name.strip().split())
        brand, model = _extract_brand_and_model(car_name_clean)
        reg_year = _parse_registration_year(row.registration_year)

        flags: list[str] = []
        notes: list[str] = []

        if reg_year is None:
            warning_counts["REG_YEAR_MISSING"] += 1
            flags.append("REG_YEAR_MISSING")

        # Numeric validations (set NULL + flag without dropping row)
        raw_mileage = row._16 if hasattr(row, "_16") else ""
        mileage_f = _try_parse_float(raw_mileage)
        if mileage_f is None or not (0.0 < mileage_f <= 50.0):
            if raw_mileage.strip() != "":
                anomaly_counts["ANOMALY_MILEAGE"] += 1
                flags.append("ANOMALY_MILEAGE")
                notes.append(f"mileage_raw={raw_mileage!r}")
            mileage_clean: float | None = None
        else:
            mileage_clean = round(mileage_f, 2)

        raw_engine = row._17 if hasattr(row, "_17") else ""
        engine_f = _try_parse_float(raw_engine)
        if engine_f is None or not (500.0 <= engine_f <= 6500.0):
            if raw_engine.strip() != "":
                anomaly_counts["ANOMALY_ENGINE"] += 1
                flags.append("ANOMALY_ENGINE")
                notes.append(f"engine_raw={raw_engine!r}")
            engine_clean: int | None = None
        else:
            engine_clean = int(round(engine_f))

        raw_torque = row._19 if hasattr(row, "_19") else ""
        torque_f = _try_parse_float(raw_torque)
        if torque_f is None or not (0.0 < torque_f <= 1000.0):
            if raw_torque.strip() != "":
                anomaly_counts["ANOMALY_TORQUE"] += 1
                flags.append("ANOMALY_TORQUE")
                notes.append(f"torque_raw={raw_torque!r}")
            torque_clean: float | None = None
        else:
            torque_clean = round(torque_f, 2)

        usia_kendaraan = reference_year - mfg_year
        kms_per_tahun = round(kms_val / max(usia_kendaraan, 1), 2)

        if kms_val > 200_000 or kms_per_tahun > 50_000:
            warning_counts["OUTLIER_KMS_WARNING"] += 1
            flags.append("OUTLIER_KMS_WARNING")
            notes.append(f"kms={kms_val},kms_per_yr={kms_per_tahun}")

        dq_flag = "|".join(flags)[:80] if flags else "VALID"
        dq_notes = "; ".join(notes)[:255] if notes else None

        clean_rows.append(
            {
                "source_dataset_id": row.source_dataset_id,
                "source_row_number": int(row.source_row_number),
                "row_hash": row.row_hash,
                "source_file_hash": row.source_file_hash,
                "car_name_clean": car_name_clean,
                "brand": brand,
                "model": model,
                "registration_year": reg_year,
                "manufacturing_year": mfg_year,
                "insurance_validity": ins_norm,
                "fuel_type": fuel,
                "seats": seats_val,
                "kms_driven": kms_val,
                "ownership": ownership,
                "transmission": trans,
                "mileage_kmpl": mileage_clean,
                "engine_cc": engine_clean,
                "torque_nm": torque_clean,
                "usia_kendaraan": usia_kendaraan,
                "kms_per_tahun": kms_per_tahun,
                "is_exact_duplicate": int(row.is_exact_duplicate),
                "duplicate_group_id": int(row.duplicate_group_id),
                "dq_flag": dq_flag,
                "dq_notes": dq_notes,
                "batch_id": row.batch_id,
                "source_filename": row.source_filename,
                "load_timestamp": row.load_timestamp,
            }
        )

    clean_df = pd.DataFrame(clean_rows)
    rejected_df = pd.DataFrame(rejected_rows)
    rep_df = clean_df[clean_df["is_exact_duplicate"] == 0] if not clean_df.empty else clean_df
    rep_count = len(rep_df)
    cng_clean_count = int((clean_df["fuel_type"] == "CNG").sum()) if not clean_df.empty else 0
    cng_rep_count = int((rep_df["fuel_type"] == "CNG").sum()) if not rep_df.empty else 0

    return UnitTransformResult(
        source_row_count=source_count,
        clean_df=clean_df,
        rejected_df=rejected_df,
        representative_count=rep_count,
        clean_duplicate_count=clean_dup_count,
        total_exact_duplicates=total_exact_duplicates,
        rejected_duplicate_count=rejected_dup_count,
        anomaly_counts=anomaly_counts,
        warning_counts=warning_counts,
        cng_clean_count=cng_clean_count,
        cng_representative_count=cng_rep_count,
    )


def transform_oil_prices(extracted: ExtractedDataset) -> OilTransformResult:
    """Transform Oil Dataset into Silver clean DataFrame using the 7 scoped columns."""
    df = extracted.dataframe.copy()

    # Keep only the 7 scoped analytical columns + lineage
    out = pd.DataFrame(
        {
            "source_dataset_id": df["source_dataset_id"],
            "source_row_number": df["source_row_number"].astype(int),
            "row_hash": df["row_hash"],
            "source_file_hash": df["source_file_hash"],
            "year": df["year"].str.strip().astype(int),
            "country": df["country"].str.strip(),
            "gasoline_usd_per_liter": df["gasoline_usd_per_liter"].str.strip().astype(float).round(4),
            "diesel_usd_per_liter": df["diesel_usd_per_liter"].str.strip().astype(float).round(4),
            "inflation_deflator_2024": df["inflation_deflator_2024"].str.strip().astype(float).round(4),
            "oil_price_shock_idx": df["oil_price_shock_idx"].str.strip().astype(float).round(2),
            "price_tier": df["price_tier"].str.strip(),
            "batch_id": df["batch_id"],
            "source_filename": df["source_filename"],
            "load_timestamp": df["load_timestamp"],
        }
    )

    out["selisih_harga_bbm_usd"] = (
        out["diesel_usd_per_liter"] - out["gasoline_usd_per_liter"]
    ).round(4)
    out["gasoline_real_2024usd"] = (
        out["gasoline_usd_per_liter"] * out["inflation_deflator_2024"]
    ).round(4)
    out["diesel_real_2024usd"] = (
        out["diesel_usd_per_liter"] * out["inflation_deflator_2024"]
    ).round(4)

    return OilTransformResult(
        source_row_count=len(df),
        clean_df=out,
        country_count=int(out["country"].nunique()),
        year_min=int(out["year"].min()),
        year_max=int(out["year"].max()),
    )


def transform_all(
    extracted: dict[str, ExtractedDataset] | None = None,
    settings: Settings | None = None,
) -> TransformBundle:
    """Run Silver transformation for both datasets using validated settings."""
    cfg = settings or get_settings()
    ext = extracted or extract_all()
    unit_ext = ext["used_cars_csv"]
    oil_ext = ext["oil_prices_csv"]

    unit_res = transform_used_cars(unit_ext, reference_year=cfg.reference_year)
    oil_res = transform_oil_prices(oil_ext)

    return TransformBundle(
        batch_id=unit_ext.batch_id,
        reference_year=cfg.reference_year,
        country_ref=cfg.country_ref,
        unit_result=unit_res,
        oil_result=oil_res,
    )


if __name__ == "__main__":
    bundle = transform_all()
    ur = bundle.unit_result
    or_ = bundle.oil_result
    reconciled_total = len(ur.clean_df) + len(ur.rejected_df)
    reconciled_clean = ur.representative_count + ur.clean_duplicate_count
    print(f"[TRANSFORM OK] batch_id={bundle.batch_id}")
    print(
        f"  Used Cars -> raw={ur.source_row_count} | clean_staging={len(ur.clean_df)} "
        f"(rep={ur.representative_count} + dup={ur.clean_duplicate_count} = {reconciled_clean}) | "
        f"rejected={len(ur.rejected_df)} (rejected_dup={ur.rejected_duplicate_count}) | "
        f"raw_reconciled={reconciled_total}"
    )
    print(
        f"  Exact duplicates total={ur.total_exact_duplicates} "
        f"(clean_dup={ur.clean_duplicate_count} + rejected_dup={ur.rejected_duplicate_count}) | "
        f"CNG clean={ur.cng_clean_count} (rep={ur.cng_representative_count})"
    )
    print(f"  Anomalies on staging_unit_clean (set NULL): {ur.anomaly_counts}")
    print(f"  Warnings on staging_unit_clean (kept):      {ur.warning_counts}")
    print(
        f"  Oil Prices -> source={or_.source_row_count} | clean={len(or_.clean_df)} | "
        f"countries={or_.country_count} | years={or_.year_min}-{or_.year_max}"
    )
