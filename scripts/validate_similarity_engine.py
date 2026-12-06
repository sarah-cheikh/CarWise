"""Independent grouped evaluation of baseline, verified and exploratory retrieval.

The evaluation seed and family sample are frozen before the script is run.
Query prices are removed from retrieval payloads and used only after retrieval
to score price predictions. Exploratory prices are diagnostic counterfactuals,
never product estimates.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupShuffleSplit

from src.similarity.finder import (
    CATEGORICAL_FEATURES, NUMERIC_FEATURES, SimilarListingFinder,
    WEIGHT_STRATEGIES,
)

ROOT = Path(__file__).resolve().parents[1]
POOL_PATH = ROOT / "data" / "processed" / "similarity_pool.parquet"
OUT_PATH = ROOT / "reports" / "results" / "metrics" / "similarity_engine_validation.json"
FAMILY_CANDIDATES = [
    ("volkswagen", "golf"), ("bmw", "m3"), ("bmw", "x3"),
    ("ford", "mustang"), ("volvo", "xc60"), ("tesla", "model s"),
    ("skoda", "octavia"), ("peugeot", "3008"),
    ("volkswagen", "tiguan"), ("renault", "zoe"),
    ("toyota", "corolla"), ("audi", "a4"),
]
SEED = 20261206
CALIBRATION_SEED = 4217
QUERIES_PER_FAMILY = 40
K = 20


def _indexes(pool: pd.DataFrame):
    make = pool.make_clean.astype("string")
    model = pool.model_clean.astype("string")
    body = pool.body_type_std.astype("string")
    mm = pd.DataFrame({"make": make, "model": model})
    mb = pd.DataFrame({"make": make, "body": body})
    return (
        {key: np.asarray(ix, dtype=np.int32) for key, ix in mm.groupby(["make", "model"], sort=False).indices.items()},
        {key: np.asarray(ix, dtype=np.int32) for key, ix in mb.groupby(["make", "body"], sort=False).indices.items()},
        {key: np.asarray(ix, dtype=np.int32) for key, ix in make.groupby(make, sort=False).indices.items()},
        np.arange(len(pool), dtype=np.int32),
        {col: max(float(np.nanpercentile(pd.to_numeric(pool[col], errors="coerce"), 99)
                        - np.nanpercentile(pd.to_numeric(pool[col], errors="coerce"), 1)), 1e-6)
         for col in NUMERIC_FEATURES},
    )


def _baseline(pool, indexes, q, group_id, k=K):
    """Former broad-tier baseline: first tier with >=100 candidates."""
    make, model, body = q.get("make_clean"), q.get("model_clean"), q.get("body_type_std")
    model_ix, body_ix, make_ix, all_ix, ranges = indexes
    if pd.notna(make) and pd.notna(model):
        ix = model_ix.get((str(make), str(model)), np.empty(0, dtype=np.int32))
        tier = "make+model"
        if len(ix) < 100:
            ix = body_ix.get((str(make), str(body)), np.empty(0, dtype=np.int32)) if pd.notna(body) else np.empty(0, dtype=np.int32)
            tier = "make+body_type"
    else:
        ix, tier = np.empty(0, dtype=np.int32), "make+model"
    if len(ix) < 100 and pd.notna(make):
        ix, tier = make_ix.get(str(make), np.empty(0, dtype=np.int32)), "make"
    if len(ix) < 100:
        ix, tier = all_ix, "pool"
    c = pool.iloc[ix]
    if "normalized_listing_group_id" in c:
        c = c[c.normalized_listing_group_id != group_id]
    if not len(c):
        return c, tier, len(ix)

    weights = WEIGHT_STRATEGIES["domain"]
    numerator = np.zeros(len(c), dtype=np.float64)
    denominator = np.zeros(len(c), dtype=np.float64)
    for col in NUMERIC_FEATURES:
        qv = pd.to_numeric(q.get(col), errors="coerce")
        if pd.isna(qv):
            continue
        vals = pd.to_numeric(c[col], errors="coerce").to_numpy(float)
        valid = np.isfinite(vals)
        numerator += np.where(valid, weights[col] * np.minimum(np.abs(vals - float(qv)) / ranges[col], 1), 0)
        denominator += valid * weights[col]
    for col in CATEGORICAL_FEATURES:
        qv = q.get(col)
        if pd.isna(qv):
            continue
        vals = c[col].astype("string")
        valid = vals.notna().to_numpy()
        numerator += np.where(valid, weights[col] * (vals.fillna("").to_numpy(dtype=str) != str(qv)), 0)
        denominator += valid * weights[col]
    distances = np.where(denominator > 0, numerator / np.maximum(denominator, 1e-12), 1)
    top = np.argpartition(distances, min(k, len(c)) - 1)[:min(k, len(c))]
    top = top[np.argsort(distances[top], kind="stable")]
    return c.iloc[top].copy(), tier, len(c)


def _prediction_metrics(rows):
    valid = [r for r in rows if r["abs_price_error_eur"] is not None]
    errors = np.asarray([r["abs_price_error_eur"] for r in valid], dtype=float)
    pct = np.asarray([r["abs_price_error_eur"] / r["query_price_eur"]
                      for r in valid if r["query_price_eur"] > 0], dtype=float)
    return {
        "valid_predictions": int(len(errors)),
        "median_absolute_error_eur": float(np.median(errors)) if len(errors) else None,
        "median_absolute_percentage_error": float(np.median(pct)) if len(pct) else None,
    }


def _summarize(rows, method):
    rs = [r for r in rows if r["method"] == method]
    counts = [r["returned_count"] for r in rs]
    ratios = [r["relative_price_iqr"] for r in rs if r["relative_price_iqr"] is not None]
    result = {
        "queries": len(rs),
        "median_candidate_count": float(np.median([r["candidate_count"] for r in rs])) if rs else None,
        "median_verified_candidate_count": float(np.median([r["verified_candidate_count"] for r in rs])) if rs else None,
        "median_exploratory_candidate_count": float(np.median([r["exploratory_candidate_count"] for r in rs])) if rs else None,
        "median_returned_count": float(np.median(counts)) if counts else None,
        "queries_with_at_least_3_neighbors": int(sum(n >= 3 for n in counts)),
        "queries_with_at_least_5_neighbors": int(sum(n >= 5 for n in counts)),
        "queries_with_at_least_10_neighbors": int(sum(n >= 10 for n in counts)),
        "insufficient_evidence_queries": int(sum(r["status"] == "insufficient evidence" for r in rs)),
        "limited_evidence_queries": int(sum(str(r["status"]).startswith("limited evidence") for r in rs)),
        "eligible_price_estimates": int(sum(r["price_estimate_eligible"] for r in rs)),
        "median_relative_price_iqr": float(np.median(ratios)) if ratios else None,
    }
    result.update(_prediction_metrics(rs))
    return result


def _json_safe(value):
    if value is pd.NA or value is pd.NaT:
        return None
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    if isinstance(value, (np.integer, np.floating)):
        value = value.item()
    if isinstance(value, float) and not np.isfinite(value):
        return None
    return value


def main():
    pool = pd.read_parquet(POOL_PATH, dtype_backend="pyarrow")
    if "normalized_listing_group_id" not in pool:
        raise ValueError("Grouped evaluation requires normalized_listing_group_id")
    splitter = GroupShuffleSplit(n_splits=1, test_size=0.20, random_state=SEED)
    reference_i, heldout_i = next(splitter.split(pool, groups=pool.normalized_listing_group_id))
    reference = pool.iloc[reference_i].reset_index(drop=True)
    heldout = pool.iloc[heldout_i].copy()
    overlap = set(heldout.normalized_listing_group_id) & set(reference.normalized_listing_group_id)
    if overlap:
        raise AssertionError(f"group leakage: {len(overlap)} groups cross split")

    families, selected = [], []
    for make, model in FAMILY_CANDIDATES:
        family = heldout[(heldout.make_clean == make) & (heldout.model_clean == model)]
        if len(family):
            families.append((make, model))
            selected.append(family.sample(min(QUERIES_PER_FAMILY, len(family)), random_state=SEED))
    if len(families) < 7:
        raise RuntimeError(f"Expected >6 represented families, found {len(families)}: {families}")
    queries = pd.concat(selected).sort_values(["make_clean", "model_clean", "id"], kind="stable")

    finder = SimilarListingFinder(reference)
    baseline_indexes = _indexes(reference)
    output = []
    for _, row in queries.iterrows():
        # Price is deliberately absent from the object handed to either retriever.
        listing = row.drop(labels=["price_eur"]).to_dict()
        query_price = float(row.price_eur)  # scoring only, after retrieval inputs were formed
        query_group = row.normalized_listing_group_id
        new = finder.query(listing, k=K, exclude_group_id=query_group)
        b_neighbors, b_tier, b_count = _baseline(
            reference, baseline_indexes, finder.standardize_query(listing), query_group
        )
        for retrieved in (new.verified_neighbors, new.exploratory_neighbors, b_neighbors):
            if "normalized_listing_group_id" in retrieved and (retrieved.normalized_listing_group_id == query_group).any():
                raise AssertionError(f"query group retrieved for {row.id}")
        family_name = f"{row.make_clean} {row.model_clean}"

        def record(method, neighbors, candidate_count, verified_count, exploratory_count,
                   status, price_estimate_eligible, estimate, relative_iqr, tier):
            prices = pd.to_numeric(neighbors.get("price_eur", pd.Series(dtype=float)), errors="coerce").dropna().to_numpy(float)
            # For baseline and exploratory rows this is a diagnostic counterfactual.
            # It is not represented as a product estimate.
            predicted = estimate if method == "strict" else (float(np.median(prices)) if len(prices) else None)
            output.append({
                "method": method, "family": family_name, "make_clean": row.make_clean,
                "model_clean": row.model_clean, "candidate_count": int(candidate_count),
                "verified_candidate_count": int(verified_count),
                "exploratory_candidate_count": int(exploratory_count),
                "returned_count": len(neighbors), "status": status,
                "price_estimate_eligible": bool(price_estimate_eligible),
                "price_estimate_eur": estimate if method == "strict" else None,
                "diagnostic_median_price_eur": predicted,
                "abs_price_error_eur": abs(predicted - query_price) if predicted is not None and query_price > 0 else None,
                "query_price_eur": query_price,
                "relative_price_iqr": relative_iqr,
                "price_iqr_eur": float(np.percentile(prices, 75) - np.percentile(prices, 25)) if len(prices) else None,
                "tier": tier,
            })

        verified_iqr = None
        if len(new.verified_neighbors) >= 2:
            vp = pd.to_numeric(new.verified_neighbors.price_eur, errors="coerce").dropna().to_numpy(float)
            if len(vp) >= 2:
                median_price = float(np.median(vp))
                if median_price > 0:
                    verified_iqr = float((np.percentile(vp, 75) - np.percentile(vp, 25)) / median_price)
        # Strict errors only score an estimate the API actually marks eligible.
        strict_estimate = new.price_stats["median"] if new.price_estimate_eligible and new.price_stats else None
        record("strict", new.verified_neighbors, new.evidence.get("model_family_candidates", 0),
               new.evidence.get("verified_candidates", 0), new.evidence.get("exploratory_candidates", 0),
               new.status, new.price_estimate_eligible, strict_estimate, verified_iqr, new.tier)
        record("exploratory", new.exploratory_neighbors, new.evidence.get("model_family_candidates", 0),
               new.evidence.get("verified_candidates", 0), new.evidence.get("exploratory_candidates", 0),
               "exploratory only; never price eligible", False, None, None, new.tier)
        record("baseline", b_neighbors, b_count, 0, 0, "baseline", bool(len(b_neighbors)), None,
               None, b_tier)

    report = {
        "protocol": {
            "seed": SEED,
            "split": "single deterministic GroupShuffleSplit; 80% reference, 20% held-out query groups",
            "reference_rows": int(len(reference)), "heldout_rows": int(len(heldout)),
            "heldout_groups_in_reference": int(len(overlap)),
            "families_requested": [list(f) for f in FAMILY_CANDIDATES],
            "families_evaluated": [list(f) for f in families],
            "queries_per_family_cap": QUERIES_PER_FAMILY, "query_count": int(len(queries)),
            "k": K, "query_prices_passed_to_retrieval": False,
            "query_group_excluded_per_retrieval": True,
            "parameter_freeze": "finder, evidence policy and dispersion guardrail frozen before this new seed was run",
            "calibration_seed_used_only_for_product_guardrail": CALIBRATION_SEED,
            "price_semantics": "advertised asking prices, not transaction prices",
            "exploratory_error_semantics": "diagnostic median listing price only; not an engine estimate",
        },
        "power_threshold": {
            "algorithm": "median adjacent positive ln(hp) gaps within make/model/fuel/eight-year cohorts; one global threshold from reference pool",
            "value": float(finder._power_log_step),
            "ratio_step": float(np.expm1(finder._power_log_step)),
            "limitations": "global threshold varies with pool composition and is not an engine-code identity check",
        },
        "dispersion_guardrail": {
            "relative_iqr_max": finder.max_relative_price_iqr,
            "calibration_seed": CALIBRATION_SEED,
            "interpretation": "initial product guardrail derived from development split; not statistically optimal",
        },
        "overall": {m: _summarize(output, m) for m in ("baseline", "strict", "exploratory")},
        "by_family": {},
        "per_query": output,
    }
    for family in sorted({r["family"] for r in output}):
        report["by_family"][family] = {
            method: _summarize([r for r in output if r["family"] == family], method)
            for method in ("baseline", "strict", "exploratory")
        }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(_json_safe(report), indent=2, allow_nan=False), encoding="utf-8")
    print(json.dumps({"path": str(OUT_PATH), "protocol": report["protocol"], "overall": report["overall"]}, indent=2))


if __name__ == "__main__":
    main()
