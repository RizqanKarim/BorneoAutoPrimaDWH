"""Extract stage for Borneo Auto Prima DWH ETL (read-only raw CSV extraction)."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence

import pandas as pd

from etl.config import RAW_DATA_DIR


@dataclass(frozen=True)
class DatasetSpec:
    """Immutable specification for a raw CSV source dataset."""

    source_dataset_id: str
    filename: str
    expected_headers: tuple[str, ...]


USED_CARS_SPEC = DatasetSpec(
    source_dataset_id="used_cars_csv",
    filename="Used Car Dataset-selected-columns.csv",
    expected_headers=(
        "car_name",
        "registration_year",
        "insurance_validity",
        "fuel_type",
        "seats",
        "kms_driven",
        "ownsership",
        "transmission",
        "manufacturing_year",
        "mileage(kmpl)",
        "engine(cc)",
        "max_power(bhp)",
        "torque(Nm)",
    ),
)

OIL_PRICES_SPEC = DatasetSpec(
    source_dataset_id="oil_prices_csv",
    filename="oil dataset.csv",
    expected_headers=(
        "year",
        "country",
        "iso3",
        "currency_code",
        "region",
        "decade",
        "gasoline_usd_per_liter",
        "gasoline_usd_per_gallon",
        "gasoline_real_2024usd",
        "diesel_usd_per_liter",
        "price_tier",
        "oil_price_shock_idx",
        "inflation_deflator_2024",
    ),
)

DATASET_SPECS: tuple[DatasetSpec, ...] = (USED_CARS_SPEC, OIL_PRICES_SPEC)


@dataclass(frozen=True)
class ExtractedDataset:
    """Container for raw extracted DataFrame and file-level lineage metadata."""

    source_dataset_id: str
    source_filename: str
    row_count: int
    col_count: int
    source_file_hash: str
    header_valid: bool
    batch_id: str
    load_timestamp: datetime
    dataframe: pd.DataFrame


def generate_batch_id(utc_now: datetime | None = None) -> str:
    """Generate a single UTC-based batch identifier for an ETL run."""
    ts = utc_now or datetime.now(timezone.utc)
    return f"BATCH_{ts.strftime('%Y%m%d_%H%M%S')}_UTC"


def compute_file_sha256(file_path: Path, chunk_size: int = 65536) -> str:
    """Compute SHA-256 hex digest of a file using chunked streaming."""
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        while chunk := handle.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()


def compute_row_hash(values: Sequence[str]) -> str:
    """Compute deterministic SHA-256 hex digest for a raw row preserving column order."""
    payload = json.dumps(list(values), ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def extract_csv(
    spec: DatasetSpec,
    batch_id: str,
    load_timestamp: datetime,
    raw_dir: Path = RAW_DATA_DIR,
) -> ExtractedDataset:
    """Read a raw CSV preserving original values and attach lineage metadata."""
    file_path = raw_dir / spec.filename
    if not file_path.is_file():
        raise FileNotFoundError(f"File CSV sumber tidak ditemukan: {file_path}")

    source_file_hash = compute_file_sha256(file_path)

    # Read strictly as strings without NA coercion so raw values stay untouched
    df = pd.read_csv(
        file_path,
        dtype=str,
        keep_default_na=False,
        na_filter=False,
        encoding="utf-8-sig",
    )

    actual_headers = tuple(df.columns.tolist())
    if actual_headers != spec.expected_headers:
        raise ValueError(
            f"Header CSV '{spec.filename}' tidak sesuai spesifikasi.\n"
            f"  Ekspektasi: {spec.expected_headers}\n"
            f"  Aktual    : {actual_headers}"
        )

    row_count, col_count = df.shape

    row_hashes = [
        compute_row_hash(row_tuple)
        for row_tuple in df.itertuples(index=False, name=None)
    ]

    df_out = df.copy()
    df_out.insert(0, "source_dataset_id", spec.source_dataset_id)
    df_out.insert(1, "source_row_number", range(1, row_count + 1))
    df_out.insert(2, "row_hash", row_hashes)
    df_out.insert(3, "source_file_hash", source_file_hash)
    df_out.insert(4, "batch_id", batch_id)
    df_out.insert(5, "source_filename", spec.filename)
    df_out.insert(6, "load_timestamp", load_timestamp.strftime("%Y-%m-%d %H:%M:%S"))

    return ExtractedDataset(
        source_dataset_id=spec.source_dataset_id,
        source_filename=spec.filename,
        row_count=row_count,
        col_count=col_count,
        source_file_hash=source_file_hash,
        header_valid=True,
        batch_id=batch_id,
        load_timestamp=load_timestamp,
        dataframe=df_out,
    )


def extract_all(raw_dir: Path = RAW_DATA_DIR) -> dict[str, ExtractedDataset]:
    """Extract all configured raw CSV datasets using a single shared batch_id and UTC timestamp."""
    utc_now = datetime.now(timezone.utc)
    batch_id = generate_batch_id(utc_now)

    return {
        spec.source_dataset_id: extract_csv(
            spec=spec,
            batch_id=batch_id,
            load_timestamp=utc_now,
            raw_dir=raw_dir,
        )
        for spec in DATASET_SPECS
    }


if __name__ == "__main__":
    extracted = extract_all()
    for dataset_id, result in extracted.items():
        print(
            f"[EXTRACT OK] dataset={dataset_id} | file={result.source_filename} | "
            f"rows={result.row_count} | cols={result.col_count} | "
            f"header_valid={result.header_valid} | sha256={result.source_file_hash} | "
            f"batch_id={result.batch_id}"
        )
