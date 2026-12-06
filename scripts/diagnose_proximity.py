"""Report price error across data-derived proximity quartiles.

This is a development diagnostic, not a parameter-tuning or final evaluation
script. Query prices are used only after retrieval to score eligible estimates.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupShuffleSplit
from pathlib import Path

from src.similarity.finder import SimilarListingFinder

ROOT = Path(__file__).resolve().parents[1]
POOL_PATH = ROOT / "data" / "processed" / "similarity_pool.parquet"
SEED = 4217
QUERIES_PER_FAMILY = 40
FAMILIES = [
    ("volkswagen", "golf"), ("bmw", "m3"), ("bmw", "x3"),
    ("ford", "mustang"), ("volvo", "xc60"), ("tesla", "model s"),
]


def main():
    pool = pd.read_parquet(POOL_PATH, dtype_backend="pyarrow")
    train_i, held_i = next(GroupShuffleSplit(
        n_splits=1, test_size=0.20, random_state=SEED
    ).split(pool, groups=pool.normalized_listing_group_id))
    reference = pool.iloc[train_i].reset_index(drop=True)
    heldout = pool.iloc[held_i]
    finder = SimilarListingFinder(reference)
    selected = []
    for make, model in FAMILIES:
        family = heldout[(heldout.make_clean == make) & (heldout.model_clean == model)]
        if len(family):
            selected.append(family.sample(min(QUERIES_PER_FAMILY, len(family)), random_state=SEED))

    rows = []
    eligible_count = 0
    for _, row in pd.concat(selected).iterrows():
        listing = row.drop(labels=["price_eur"]).to_dict()
        result = finder.query(listing, k=20, exclude_group_id=row.normalized_listing_group_id)
        if not result.price_estimate_eligible or result.price_stats is None:
            continue
        eligible_count += 1
        true_price = float(row.price_eur)  # scoring after retrieval only
        error = abs(float(result.price_stats["median"]) - true_price)
        for metric in ("median_verified_distance", "median_abs_age_diff", "median_mileage_ratio"):
            value = result.evidence.get(metric)
            if value is not None and np.isfinite(float(value)):
                rows.append({"metric": metric, "value": float(value), "absolute_error_eur": error})

    print(f"Development queries with price-eligible estimates: {eligible_count}")
    for metric in ("median_verified_distance", "median_abs_age_diff", "median_mileage_ratio"):
        frame = pd.DataFrame([r for r in rows if r["metric"] == metric])
        print(f"\n{metric} (data-derived quartiles)")
        if frame.empty:
            print("No eligible observations")
            continue
        frame["quartile"] = pd.qcut(frame.value, q=4, duplicates="drop")
        summary = frame.groupby("quartile", observed=True).absolute_error_eur.agg(
            count="count", median_absolute_error_eur="median"
        )
        print(summary.to_string())


if __name__ == "__main__":
    main()
