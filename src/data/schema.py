"""Schema contracts, column roles, and path resolution for the CarWise D2 dataset."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable, Literal

import pandas as pd

SNAPSHOT_YEAR: int = 2026

TARGET_COL: str = "price_eur"
LOG_TARGET_COL: str = "log_price"

IDENTIFIER_COLS: tuple[str, ...] = (
    "id",
    "listing_group_id",
    "normalized_listing_group_id",
)

METADATA_COLS: tuple[str, ...] = (
    "listing_group_size",
    "normalized_listing_group_size",
)

TIMESTAMP_COLS: tuple[str, ...] = (
    "first_registration",
    "first_registration_date",
    "first_seen_at",
    "last_verified_at",
)

# Direct target-leakage fields: strictly forbidden from all predictive inputs.
LEAKAGE_COLS: tuple[str, ...] = (
    "price_evaluation",
    "previous_price_eur",
)

# Fields evaluated separately from the primary production model:
# - source_site is excluded from the primary model (ablation-only) to avoid platform leakage.
# - drive_type is 100% missing in D2 but retained as an optional candidate feature.
SEPARATE_EVAL_COLS: tuple[str, ...] = (
    "source_site",
    "drive_type",
)

CORE_NUMERIC_FEATURES: tuple[str, ...] = (
    "vehicle_age",
    "mileage_km",
    "power_hp",
)

CORE_CATEGORICAL_FEATURES: tuple[str, ...] = (
    "make_clean",
    "model_clean",
    "fuel_std",
    "transmission_std",
    "body_type_std",
    "seller_country",
)

RAW_D2_COLUMNS: tuple[str, ...] = (
    "id",
    "source_site",
    "seller_country",
    "make",
    "model",
    "model_group",
    "version",
    "price_eur",
    "previous_price_eur",
    "price_evaluation",
    "mileage_km",
    "first_registration",
    "reg_year",
    "power_hp",
    "fuel",
    "transmission",
    "body_type",
    "color",
    "drive_type",
    "doors",
    "seats",
    "seller_city",
    "images_count",
    "accident_free",
    "first_seen_at",
    "last_verified_at",
)

CLEANED_D2_COLUMNS: tuple[str, ...] = RAW_D2_COLUMNS + (
    "first_registration_date",
    "fuel_std",
    "transmission_std",
    "body_type_std",
    "color_std",
    "listing_group_id",
    "listing_group_size",
)


def _find_existing_path(candidates: Iterable[Path]) -> Path:
    for candidate in candidates:
        if candidate.exists():
            return candidate
    tried = ", ".join(str(p) for p in candidates)
    raise FileNotFoundError(f"Could not locate dataset file. Tried: {tried}")


def resolve_d2_raw_path(base_dir: str | Path | None = None) -> Path:
    """Resolve the raw D2 Parquet path from the repository root or notebooks directory."""
    filename = "train-00000-of-00001 (1).parquet"
    roots = [Path(base_dir)] if base_dir is not None else [Path("."), Path("..")]
    candidates = [root / "data" / "raw" / filename for root in roots]
    return _find_existing_path(candidates)


def resolve_d2_cleaned_path(base_dir: str | Path | None = None) -> Path:
    """Resolve the cleaned D2 Parquet path produced by Notebook 02."""
    filename = "d2_cleaned.parquet"
    roots = [Path(base_dir)] if base_dir is not None else [Path("."), Path("..")]
    candidates = [root / "data" / "processed" / filename for root in roots]
    return _find_existing_path(candidates)


def validate_d2_schema(
    df: pd.DataFrame,
    stage: Literal["raw", "cleaned"] = "cleaned",
) -> None:
    """Verify that a DataFrame matches the expected D2 raw or cleaned column contract."""
    expected = set(RAW_D2_COLUMNS if stage == "raw" else CLEANED_D2_COLUMNS)
    actual = set(df.columns)
    missing = sorted(expected - actual)
    if missing:
        raise ValueError(
            f"DataFrame does not match D2 '{stage}' schema; missing columns: {missing}"
        )
