"""Development-only diagnostic comparison for Module 3 retrieval choices.

Uses fold 0 of the frozen Stage 2A v2 population as held-out queries and the
remaining folds as the reference pool. No relevance labels are inferred.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import sklearn

from src.association_rules.prepare_transactions import select_group_representatives
from src.evaluation.module1_stage2b_runner import load_frozen_development
from src.similarity.finder import POOL_COLUMNS, SimilarListingFinder


QUERY_FEATURES = (
    "vehicle_age", "mileage_km", "power_hp", "fuel_std", "transmission_std",
    "body_type_std", "seller_country",
)
METHODS = (
    ("current_domain", {"strategy": "domain", "min_feature_coverage": None}),
    ("uniform_weight", {"strategy": "uniform", "min_feature_coverage": None}),
    ("domain_min_6_features", {"strategy": "domain", "min_feature_coverage": 6}),
)


def _hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _runtime_metadata() -> dict[str, Any]:
    data: dict[str, Any] = {
        "python": sys.version, "platform": platform.platform(),
        "numpy": np.__version__, "pandas": pd.__version__, "scikit_learn": sklearn.__version__,
    }
    try:
        import psutil
        vm = psutil.virtual_memory()
        data["memory"] = {"available_gb": round(vm.available / 1024**3, 3),
                          "rss_gb": round(psutil.Process().memory_info().rss / 1024**3, 3)}
    except (ImportError, OSError):
        data["memory"] = None
    return data


def _select_queries(validation: pd.DataFrame, seed: int, per_major_make: int = 30, tail_n: int = 200) -> pd.DataFrame:
    make_counts = validation["make_clean"].dropna().value_counts()
    major_makes = make_counts.head(10).index.tolist()
    parts = []
    for make in major_makes:
        subset = validation.loc[validation.make_clean == make]
        parts.append(subset.sample(n=min(per_major_make, len(subset)), random_state=seed))
    tail = validation.loc[~validation.make_clean.isin(major_makes)]
    if len(tail):
        parts.append(tail.sample(n=min(tail_n, len(tail)), random_state=seed))
    queries = pd.concat(parts).drop_duplicates("normalized_listing_group_id")
    return queries.sort_values("normalized_listing_group_id", kind="mergesort").reset_index(drop=True)


def _feature_diagnostics(neighbors: pd.DataFrame, query: pd.Series) -> dict[str, Any]:
    if neighbors.empty:
        return {"median_abs_age_diff_years": None, "median_abs_mileage_diff_km": None,
                "median_relative_power_diff": None, "categorical_match_rates": {}}
    result: dict[str, Any] = {}
    for col, name in (("vehicle_age", "median_abs_age_diff_years"),
                      ("mileage_km", "median_abs_mileage_diff_km")):
        qv = pd.to_numeric(query.get(col), errors="coerce")
        vals = pd.to_numeric(neighbors[col], errors="coerce")
        diffs = (vals - qv).abs().dropna() if pd.notna(qv) else pd.Series(dtype=float)
        result[name] = float(diffs.median()) if len(diffs) else None
    qhp = pd.to_numeric(query.get("power_hp"), errors="coerce")
    hp = pd.to_numeric(neighbors["power_hp"], errors="coerce")
    valid_hp = hp.notna() & (hp > 0) & pd.notna(qhp) & (float(qhp) > 0)
    result["median_relative_power_diff"] = (
        float(((hp[valid_hp] - float(qhp)).abs() / float(qhp)).median()) if valid_hp.any() else None
    )
    rates = {}
    for col in ("fuel_std", "transmission_std", "body_type_std", "seller_country"):
        qv = query.get(col)
        known = neighbors[col].notna()
        rates[col] = float(neighbors.loc[known, col].astype(str).eq(str(qv)).mean()) if pd.notna(qv) and known.any() else None
    result["categorical_match_rates"] = rates
    return result


def _query_vehicle(row: pd.Series) -> dict[str, Any]:
    # Deliberately omit asking price and identity fields from the finder input.
    cols = ("make", "model", "reg_year", "vehicle_age", "mileage_km", "power_hp",
            "fuel", "fuel_std", "transmission", "transmission_std", "body_type",
            "body_type_std", "seller_country")
    return {col: row[col] for col in cols if col in row.index}


def _summarize(frame: pd.DataFrame, method: str) -> dict[str, Any]:
    sub = frame.loc[frame.method == method]
    neighbors = sub["verified_returned"].to_numpy(dtype=int)
    return {
        "queries": int(len(sub)),
        "status_counts": {str(k): int(v) for k, v in sub.status.value_counts().items()},
        "median_model_family_candidates": float(sub.model_family_candidates.median()),
        "median_verified_candidates": float(sub.verified_candidates.median()),
        "median_verified_returned": float(np.median(neighbors)),
        "queries_with_5_verified": int(np.sum(neighbors >= 5)),
        "price_estimate_eligible_queries": int(sub.price_estimate_eligible.sum()),
        "median_relative_price_iqr_when_available": float(sub.relative_price_iqr.dropna().median()) if sub.relative_price_iqr.notna().any() else None,
        "median_distance": float(sub.median_distance.dropna().median()) if sub.median_distance.notna().any() else None,
        "median_feature_coverage": float(sub.median_feature_coverage.dropna().median()) if sub.median_feature_coverage.notna().any() else None,
        "neighbors_with_feature_coverage_below_0_70": int(sub.neighbors_below_0_70.sum()),
        "group_leak_violations": int(sub.group_leak_violations.sum()),
        "duplicate_group_violations": int(sub.duplicate_group_violations.sum()),
        "median_query_price_abs_error_eur_if_eligible": float(sub.query_price_abs_error_if_eligible.dropna().median()) if sub.query_price_abs_error_if_eligible.notna().any() else None,
        "median_abs_age_difference_years": float(sub.median_abs_age_diff_years.dropna().median()) if sub.median_abs_age_diff_years.notna().any() else None,
        "median_abs_mileage_difference_km": float(sub.median_abs_mileage_diff_km.dropna().median()) if sub.median_abs_mileage_diff_km.notna().any() else None,
        "median_relative_power_difference": float(sub.median_relative_power_diff.dropna().median()) if sub.median_relative_power_diff.notna().any() else None,
    }


def run_diagnostics(run_id: str | None = None, root: str | Path = ".", seed: int = 20261208) -> Path:
    root = Path(root).resolve()
    run_id = run_id or datetime.now(timezone.utc).strftime("module3-dev-retrieval-%Y%m%dT%H%M%SZ")
    out = root / "reports" / "experiments" / run_id
    out.mkdir(parents=True, exist_ok=False)
    metadata_path = out / "run_metadata.json"
    started = time.perf_counter()
    metadata: dict[str, Any] = {
        "run_id": run_id, "status": "running", "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "frozen Stage 2A v2 development only; no historical calibration/test or sensitivity-test groups",
        "relevance_labels": "none; all returned-feature metrics are diagnostic, not supervised quality measures",
        "config": {"outer_fold": 0, "k": 20, "query_seed": seed, "query_selection": "30 per each of top 10 makes plus up to 200 from remaining makes",
                   "methods": {name: cfg for name, cfg in METHODS}},
        "environment": _runtime_metadata(),
    }
    metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    try:
        frozen = load_frozen_development(root)
        frame, assignments = frozen.frame, frozen.assignments
        validation = frame.loc[assignments == 0]
        reference_rows = frame.loc[assignments != 0]
        # Match the repository's pool construction: one completeness-selected
        # representative per normalized listing group.
        reference = select_group_representatives(reference_rows)
        del reference_rows
        pool = reference[POOL_COLUMNS].reset_index(drop=True)
        finder = SimilarListingFinder(pool)
        queries = _select_queries(validation, seed)
        overlap_groups = set(queries.normalized_listing_group_id) & set(pool.normalized_listing_group_id)
        if overlap_groups:
            raise AssertionError(f"query/reference group overlap: {len(overlap_groups)}")

        rows: list[dict[str, Any]] = []
        for query_number, (_, source_row) in enumerate(queries.iterrows()):
            vehicle = _query_vehicle(source_row)
            normalized_query = finder.standardize_query(vehicle)
            available = sum(pd.notna(normalized_query.get(col)) for col in QUERY_FEATURES)
            query_group = source_row["normalized_listing_group_id"]
            query_price = pd.to_numeric(source_row.get("price_eur"), errors="coerce")
            for method, options in METHODS:
                result = finder.query(vehicle, k=20, exclude_group_id=query_group, **options)
                neighbors = result.verified_neighbors
                group_values = neighbors.get("normalized_listing_group_id", pd.Series(dtype=object))
                group_leak = int(group_values.eq(query_group).any())
                duplicate_groups = int(group_values.duplicated().sum())
                cov = pd.to_numeric(neighbors.get("feature_coverage", pd.Series(dtype=float)), errors="coerce")
                price_error = None
                if result.price_estimate_eligible and result.price_stats and pd.notna(query_price):
                    price_error = abs(float(result.price_stats["median"]) - float(query_price))
                feature = _feature_diagnostics(neighbors, normalized_query)
                rows.append({
                    "query_number": query_number, "method": method,
                    "make": str(source_row.get("make_clean")), "model": str(source_row.get("model_clean")),
                    "query_available_features": available,
                    "query_missing_technical": len(result.evidence.get("query_missing_technical", [])),
                    "status": result.status_code,
                    "model_family_candidates": result.evidence.get("model_family_candidates", 0),
                    "verified_candidates": result.evidence.get("verified_candidates", 0),
                    "verified_returned": len(neighbors),
                    "exploratory_returned": len(result.exploratory_neighbors),
                    "price_estimate_eligible": bool(result.price_estimate_eligible),
                    "relative_price_iqr": (result.evidence.get("relative_price_iqr")
                                            if result.evidence.get("relative_price_iqr") is not None else None),
                    "median_distance": float(neighbors.distance.median()) if len(neighbors) else None,
                    "median_feature_coverage": float(cov.median()) if len(cov.dropna()) else None,
                    "neighbors_below_0_70": int((cov < 0.70).sum()),
                    "group_leak_violations": group_leak,
                    "duplicate_group_violations": duplicate_groups,
                    "query_price_abs_error_if_eligible": price_error,
                    **feature,
                })

        diagnostics = pd.DataFrame(rows)
        diagnostics.to_csv(out / "query_diagnostics.csv", index=False)
        summary = {
            "query_population_fold0_rows": int(len(validation)),
            "sampled_queries": int(len(queries)),
            "reference_population_rows_before_dedup": int(len(frame.loc[assignments != 0])),
            "reference_groups_after_dedup": int(len(pool)),
            "query_reference_group_overlap": 0,
            "query_missing_technical_share": float((diagnostics.loc[diagnostics.method == METHODS[0][0], "query_missing_technical"] > 0).mean()),
            "methods": {name: _summarize(diagnostics, name) for name, _ in METHODS},
            "by_query_feature_count": {
                str(int(n)): {name: _summarize(sub, name) for name, _ in METHODS}
                for n, sub in diagnostics.groupby("query_available_features")
            },
            "note": "The post-retrieval price-median error is a descriptive diagnostic on development listing prices, not a relevance label or independent performance estimate.",
        }
        (out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        metadata.update({
            "status": "completed", "finished_at_utc": datetime.now(timezone.utc).isoformat(),
            "runtime_seconds": round(time.perf_counter() - started, 3),
            "dataset_sha256": frozen.dataset_sha256,
            "manifest_sha256": frozen.manifest_sha256,
            "split_manifest_sha256": frozen.split_manifest_sha256,
            "fold_assignment_sha256": frozen.split_manifest["fold_assignment_sha256"],
            "fold_assignment_source": "frozen v2 runner reconstruction",
            "reference_folds": [1, 2, 3, 4],
            "pool_power_log_step": float(finder._power_log_step),
            "unique_reference_groups": int(pool.normalized_listing_group_id.nunique()),
            "available_memory_end": _runtime_metadata().get("memory"),
            "source_sha256": {"src/similarity/finder.py": _hash(root / "src/similarity/finder.py"),
                              "src/evaluation/module3_dev_retrieval_diagnostics.py": _hash(Path(__file__).resolve())},
        })
        metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        return out
    except Exception as exc:
        metadata.update({"status": "failed", "finished_at_utc": datetime.now(timezone.utc).isoformat(),
                         "runtime_seconds": round(time.perf_counter() - started, 3),
                         "error": f"{type(exc).__name__}: {exc}"})
        metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id")
    parser.add_argument("--root", default=".")
    args = parser.parse_args()
    print(run_diagnostics(args.run_id, args.root))
