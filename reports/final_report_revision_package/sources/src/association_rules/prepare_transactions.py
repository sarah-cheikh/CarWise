"""Module 2 transaction preparation for CarWise FP-Growth market pattern mining.

Prepares deduplicated, discretized vehicle-listing transactions from cleaned D2:
- Reuses `clean_and_normalize`, `identify_verified_feed_errors`, and
  `normalized_listing_group_id` (where missing group keys remain singletons).
- Retains one representative per `normalized_listing_group_id` using completeness
  across `(power_hp, body_type_std, fuel_std, transmission_std, seller_country)`
  with deterministic tie-breaking by ascending `id`.
- Note: `normalized_listing_group_id` identifies candidate near-duplicate groups
  with identical normalized specs/price, not confirmed identical physical vehicles.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src.data.clean_and_normalize import MISSING_TOKENS, clean_and_normalize
from src.data.schema import resolve_d2_cleaned_path, validate_d2_schema
from src.models.baselines import identify_verified_feed_errors

COMPLETENESS_COLS: tuple[str, ...] = (
    "power_hp",
    "body_type_std",
    "fuel_std",
    "transmission_std",
    "seller_country",
)

GLOBAL_ITEM_COLS: tuple[str, ...] = (
    "make_item",
    "price_band",
    "age_band",
    "mileage_band",
    "power_band",
    "fuel_std",
    "transmission_std",
    "body_type_std",
    "seller_country",
)

WITHIN_BRAND_ITEM_COLS: tuple[str, ...] = (
    "model_clean",
    "price_band",
    "age_band",
    "mileage_band",
    "power_band",
    "fuel_std",
    "transmission_std",
    "body_type_std",
    "seller_country",
)

AGE_BINS: tuple[float, ...] = (-0.001, 1.0, 3.0, 5.0, 7.0, np.inf)
AGE_LABELS: tuple[str, ...] = ("0-1", "2-3", "4-5", "6-7", "8+")

MILEAGE_BINS: tuple[float, ...] = (-0.001, 100.0, 10_000.0, 30_000.0, 60_000.0, 100_000.0, 150_000.0, np.inf)
MILEAGE_LABELS: tuple[str, ...] = ("0-100", "101-10k", "10k-30k", "30k-60k", "60k-100k", "100k-150k", ">150k")

POWER_BINS: tuple[float, ...] = (0.0, 100.0, 125.0, 150.0, 200.0, 300.0, np.inf)
POWER_LABELS: tuple[str, ...] = ("<=100", "101-125", "126-150", "151-200", "201-300", ">300")

PRICE_BINS: tuple[float, ...] = (0.0, 10_000.0, 20_000.0, 35_000.0, 60_000.0, 100_000.0, np.inf)
PRICE_LABELS: tuple[str, ...] = ("<10k", "10k-20k", "20k-35k", "35k-60k", "60k-100k", ">=100k")

TOP_N_GLOBAL_MAKES: int = 15
MIN_COUNTRY_TRANSACTIONS: int = 500
MIN_BRAND_TRANSACTIONS: int = 30_000
MIN_MODEL_WITHIN_BRAND_PCT: float = 0.01
MIN_MODEL_WITHIN_BRAND_COUNT: int = 300


def _normalize_missing_series(series: pd.Series) -> pd.Series:
    """Convert empty strings and recognized missing tokens to pd.NA."""
    s = series.astype("string").str.strip()
    is_miss = s.isna() | s.str.lower().isin(MISSING_TOKENS)
    return s.mask(is_miss, pd.NA)


def compute_representative_completeness(df: pd.DataFrame) -> pd.Series:
    """Count non-missing attributes across COMPLETENESS_COLS only."""
    score = pd.Series(0, index=df.index, dtype="int16")
    for col in COMPLETENESS_COLS:
        if col not in df.columns:
            continue
        if pd.api.types.is_numeric_dtype(df[col]):
            vals = pd.to_numeric(df[col], errors="coerce")
            score = score + np.isfinite(vals).astype("int16")
        else:
            norm = _normalize_missing_series(df[col])
            score = score + norm.notna().astype("int16")
    return score


def select_group_representatives(
    df: pd.DataFrame,
    group_col: str = "normalized_listing_group_id",
) -> pd.DataFrame:
    """Retain one representative per candidate duplicate group.

    Uses completeness over COMPLETENESS_COLS (excluding price, source_site,
    doors, seats, and accident_free) with deterministic tie-breaking by ascending `id`.
    """
    if group_col not in df.columns:
        raise KeyError(f"Grouping column '{group_col}' not found.")
    if "id" not in df.columns:
        raise KeyError("Unique 'id' column is required for deterministic tie-breaking.")

    work = df.copy()
    work["_completeness"] = compute_representative_completeness(work)
    work["_id_tie"] = work["id"].astype("string")

    # Sort descending by completeness, then ascending by unique id, per group.
    sorted_df = work.sort_values(
        by=[group_col, "_completeness", "_id_tie"],
        ascending=[True, False, True],
        kind="mergesort",
    )
    dedup = sorted_df.drop_duplicates(subset=[group_col], keep="first").drop(
        columns=["_completeness", "_id_tie"]
    )
    assert dedup[group_col].is_unique, "Duplicate candidate group IDs remain after representative selection."
    return dedup.reset_index(drop=True)


def discretize_transactions(
    df_dedup: pd.DataFrame,
    top_n_makes: int = TOP_N_GLOBAL_MAKES,
    min_country_count: int = MIN_COUNTRY_TRANSACTIONS,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Discretize numerical attributes and bucket categories for FP-Growth."""
    # Validate and flag invalid numeric values rather than silently assigning bins.
    age_num = pd.to_numeric(df_dedup["vehicle_age"], errors="coerce")
    invalid_age_mask = age_num.notna() & (~np.isfinite(age_num) | (age_num < 0))
    age_valid = age_num.mask(invalid_age_mask | ~np.isfinite(age_num))

    km_num = pd.to_numeric(df_dedup["mileage_km"], errors="coerce")
    invalid_km_mask = km_num.notna() & (~np.isfinite(km_num) | (km_num < 0) | (km_num > 1_000_000))
    km_valid = km_num.mask(invalid_km_mask | ~np.isfinite(km_num))

    hp_num = pd.to_numeric(df_dedup["power_hp"], errors="coerce")
    invalid_hp_mask = hp_num.notna() & (~np.isfinite(hp_num) | (hp_num <= 0))
    hp_valid = hp_num.mask(invalid_hp_mask | ~np.isfinite(hp_num))

    price_num = pd.to_numeric(df_dedup["price_eur"], errors="coerce")
    invalid_price_mask = price_num.notna() & (~np.isfinite(price_num) | (price_num <= 0))
    price_valid = price_num.mask(invalid_price_mask | ~np.isfinite(price_num))

    age_band = pd.cut(age_valid, bins=AGE_BINS, labels=AGE_LABELS, right=True).astype("category")
    mileage_band = pd.cut(km_valid, bins=MILEAGE_BINS, labels=MILEAGE_LABELS, right=True).astype("category")
    power_band = pd.cut(hp_valid, bins=POWER_BINS, labels=POWER_LABELS, right=True).astype("category")
    price_band = pd.cut(price_valid, bins=PRICE_BINS, labels=PRICE_LABELS, right=False).astype("category")

    make_clean = _normalize_missing_series(df_dedup["make_clean"])
    top_makes = make_clean.dropna().value_counts().head(top_n_makes).index.tolist()
    make_item = make_clean.where(make_clean.isna() | make_clean.isin(top_makes), "other_make").astype("category")

    country_raw = _normalize_missing_series(df_dedup["seller_country"])
    country_counts = country_raw.dropna().value_counts()
    keep_countries = country_counts[country_counts >= min_country_count].index.tolist()
    seller_country = country_raw.where(country_raw.isna() | country_raw.isin(keep_countries), "other_country").astype("category")

    model_clean = _normalize_missing_series(df_dedup["model_clean"]).astype("category")
    fuel_std = _normalize_missing_series(df_dedup["fuel_std"]).astype("category")
    transmission_std = _normalize_missing_series(df_dedup["transmission_std"]).astype("category")
    body_type_std = _normalize_missing_series(df_dedup["body_type_std"]).astype("category")

    tx_df = pd.DataFrame(
        {
            "normalized_listing_group_id": df_dedup["normalized_listing_group_id"].astype("int64"),
            "make_clean": make_clean.astype("category"),
            "model_clean": model_clean,
            "make_item": make_item,
            "price_band": price_band,
            "age_band": age_band,
            "mileage_band": mileage_band,
            "power_band": power_band,
            "fuel_std": fuel_std,
            "transmission_std": transmission_std,
            "body_type_std": body_type_std,
            "seller_country": seller_country,
        }
    )

    numeric_validation = {
        "invalid_negative_or_nonfinite_age": int(invalid_age_mask.sum()),
        "invalid_mileage": int(invalid_km_mask.sum()),
        "invalid_power_hp": int(invalid_hp_mask.sum()),
        "invalid_price_eur": int(invalid_price_mask.sum()),
        "top_makes_global": top_makes,
        "retained_countries": keep_countries,
    }
    return tx_df, numeric_validation


def prepare_transactions_from_df(
    df_raw: pd.DataFrame,
    top_n_makes: int = TOP_N_GLOBAL_MAKES,
    min_country_count: int = MIN_COUNTRY_TRANSACTIONS,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Run full Module 2 preparation on a DataFrame and return `(tx_df, audit)`."""
    n_original = len(df_raw)
    cleaned = clean_and_normalize(df_raw, compute_normalized_groups=True, add_flags=True)
    feed_err_mask = identify_verified_feed_errors(cleaned)
    n_feed_errors = int(feed_err_mask.sum())

    filtered = cleaned.loc[~feed_err_mask].copy()
    n_filtered = len(filtered)

    dedup = select_group_representatives(filtered, group_col="normalized_listing_group_id")
    n_final = len(dedup)
    n_groups_collapsed = int(n_filtered - n_final)

    tx_df, num_audit = discretize_transactions(
        dedup, top_n_makes=top_n_makes, min_country_count=min_country_count
    )

    missingness = {
        col: {
            "missing_count": int(tx_df[col].isna().sum()),
            "missing_pct": round(float(tx_df[col].isna().mean() * 100.0), 4),
        }
        for col in GLOBAL_ITEM_COLS
    }

    brand_counts = tx_df["make_clean"].dropna().value_counts()
    eligible_brands = {
        str(k): int(v) for k, v in brand_counts[brand_counts >= MIN_BRAND_TRANSACTIONS].items()
    }

    audit = {
        "counts": {
            "original_rows": int(n_original),
            "verified_feed_errors_excluded": n_feed_errors,
            "filtered_rows_before_dedup": int(n_filtered),
            "final_transactions": int(n_final),
            "rows_collapsed_by_dedup": n_groups_collapsed,
            "dedup_reduction_pct": round(float(n_groups_collapsed / max(n_filtered, 1) * 100.0), 4),
        },
        "representative_selection": {
            "group_key": "normalized_listing_group_id",
            "completeness_columns": list(COMPLETENESS_COLS),
            "tie_breaker": "ascending unique id",
            "excluded_from_selection": ["price_eur", "source_site", "doors", "seats", "accident_free"],
            "methodological_note": (
                "normalized_listing_group_id identifies candidate near-duplicate groups "
                "(identical make_clean, model_clean, reg_year, mileage_km, price_eur), "
                "not confirmed identical physical vehicles; missing keys remain singletons."
            ),
        },
        "bin_definitions": {
            "vehicle_age": {"bins": list(AGE_BINS), "labels": list(AGE_LABELS), "right": True},
            "mileage_km": {"bins": list(MILEAGE_BINS), "labels": list(MILEAGE_LABELS), "right": True},
            "power_hp": {"bins": list(POWER_BINS), "labels": list(POWER_LABELS), "right": True},
            "price_eur": {"bins": list(PRICE_BINS), "labels": list(PRICE_LABELS), "right": False},
        },
        "schema": {
            "global_item_columns": list(GLOBAL_ITEM_COLS),
            "within_brand_item_columns": list(WITHIN_BRAND_ITEM_COLS),
            "metadata_columns": ["normalized_listing_group_id", "make_clean", "model_clean"],
            "missing_value_policy": "omit missing attributes; never emit Missing items",
        },
        "numeric_validation": num_audit,
        "missingness_per_global_attribute": missingness,
        "within_brand_eligible_brands": eligible_brands,
    }
    return tx_df, audit


def run_preparation(output_root: str | Path = ".") -> tuple[pd.DataFrame, dict[str, Any]]:
    """Load cleaned D2, prepare Module 2 transactions, and save Parquet + audit artifacts."""
    root = Path(output_root)
    df_raw = pd.read_parquet(resolve_d2_cleaned_path(root))
    validate_d2_schema(df_raw, stage="cleaned")

    tx_df, audit = prepare_transactions_from_df(df_raw)

    tx_path = root / "data" / "processed" / "module2_transactions.parquet"
    metrics_dir = root / "reports" / "results" / "metrics"
    tables_dir = root / "reports" / "results" / "tables"
    tx_path.parent.mkdir(parents=True, exist_ok=True)
    metrics_dir.mkdir(parents=True, exist_ok=True)
    tables_dir.mkdir(parents=True, exist_ok=True)

    tx_df.to_parquet(tx_path, index=False, compression="snappy")

    with open(metrics_dir / "module2_preparation_audit.json", "w", encoding="utf-8") as f:
        json.dump(audit, f, indent=2)

    freq_rows = []
    n_tx = len(tx_df)
    for col in GLOBAL_ITEM_COLS:
        vc = tx_df[col].dropna().value_counts()
        for val, cnt in vc.items():
            freq_rows.append(
                {
                    "attribute": col,
                    "item": f"{col}={val}",
                    "count": int(cnt),
                    "support": round(float(cnt / max(n_tx, 1)), 6),
                }
            )
    pd.DataFrame(freq_rows).to_csv(tables_dir / "module2_item_frequencies.csv", index=False)
    return tx_df, audit
