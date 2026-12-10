"""Development-only Isolation Forest proof of concept (Module 8).

This runner uses only the frozen Stage 2A v2 development population. Its
results are investigative artifacts, not production verdicts or labels.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import IsolationForest
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import OneHotEncoder

from src.association_rules.prepare_transactions import select_group_representatives
from src.evaluation.module1_stage2b_runner import load_frozen_development
from src.features.build_features import CarWiseFeatureBuilder
from src.similarity.finder import POOL_COLUMNS, SimilarListingFinder


PROJECT_ROOT = Path(__file__).resolve().parents[2]
SEED = 20261210
CONTAMINATIONS = (0.005, 0.01, 0.02)
ROLE_FOLDS = {"candidate_test": [0], "training": [1, 2], "m3_calibration": [3], "m3_reference": [4]}
MODEL_CONFIGS = {
    "specification_only": ["vehicle_age", "mileage_km", "power_hp", "make_clean", "model_clean",
                           "fuel_std", "transmission_std", "body_type_std", "seller_country"],
    "price_aware": ["vehicle_age", "mileage_km", "power_hp", "make_clean", "model_clean",
                    "fuel_std", "transmission_std", "body_type_std", "seller_country", "log_advertised_price"],
}
QUERY_FEATURES = ("vehicle_age", "mileage_km", "power_hp", "fuel_std", "transmission_std", "body_type_std", "seller_country")
EXPERIMENT_COLUMNS = (
    "id", "normalized_listing_group_id", "make", "model", "make_clean", "model_clean", "version",
    "reg_year", "vehicle_age", "mileage_km", "power_hp", "price_eur", "fuel", "fuel_std",
    "transmission", "transmission_std", "body_type", "body_type_std", "seller_country", "source_site",
)
INVESTIGATION_COLUMNS = (
    "candidate_id", "normalized_listing_group_id", "make", "model", "seller_country",
    "candidate_price_recorded", "market_composition", "valid_comparable_count", "outcome",
    "median", "p25", "p75", "iqr", "percentage_deviation_from_median", "median_distance",
    "minimum_feature_coverage", "group_overlap", "duplicate_group_count", "country_restricted",
)


def _sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _json_safe(value: Any) -> Any:
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value) if np.isfinite(value) else None
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, Path):
        return str(value)
    raise TypeError(type(value).__name__)


def _training_score_thresholds(training_scores: np.ndarray) -> dict[str, float]:
    """Calculate contamination cutoffs from training anomaly scores only."""
    scores = np.asarray(training_scores, dtype=float).reshape(-1)
    if not len(scores) or not np.isfinite(scores).all():
        raise ValueError("training anomaly scores must be non-empty and finite")
    return {
        str(contamination): float(np.quantile(scores, 1-contamination, method="higher"))
        for contamination in CONTAMINATIONS
    }


def _compare_flag_sets(specification_flags, price_aware_flags) -> dict[str, Any]:
    """Summarize overlap and exclusive counts for aligned listing flag arrays."""
    spec = np.asarray(specification_flags, dtype=bool).reshape(-1)
    price = np.asarray(price_aware_flags, dtype=bool).reshape(-1)
    if len(spec) != len(price):
        raise ValueError("flag arrays must have the same length")
    both = spec & price
    union = spec | price
    spec_count, price_count, intersection = int(spec.sum()), int(price.sum()), int(both.sum())
    return {
        "both": intersection,
        "specification_only": int((spec & ~price).sum()),
        "price_aware_only": int((price & ~spec).sum()),
        "neither": int((~union).sum()),
        "jaccard": float(intersection / union.sum()) if union.any() else None,
        "overlap_of_specification_flags": float(intersection / spec_count) if spec_count else None,
        "overlap_of_price_aware_flags": float(intersection / price_count) if price_count else None,
    }


class _FeatureEncoder:
    """Fit all imputers and category vocabulary on training rows only."""

    def __init__(self):
        self.builder = CarWiseFeatureBuilder(imputation="group_median", min_model_freq=50)
        self.numeric_imputer = SimpleImputer(strategy="median", keep_empty_features=True)
        self.encoder = OneHotEncoder(handle_unknown="ignore", min_frequency=50, dtype=np.float32)
        self.feature_names: list[str] = []
        self.medians: dict[str, float] = {}

    def fit_transform(self, train: pd.DataFrame, price_aware: bool):
        base = self.builder.fit_transform(train)
        return self._fit_matrix(base, train, price_aware)

    def transform(self, frame: pd.DataFrame, price_aware: bool):
        base = self.builder.transform(frame)
        numeric, categorical = self._parts(base, frame, price_aware)
        n = self.numeric_imputer.transform(numeric)
        c = self.encoder.transform(categorical)
        from scipy.sparse import hstack, csr_matrix
        return hstack([csr_matrix(n, dtype=np.float32), c], format="csr", dtype=np.float32)

    def _parts(self, base: pd.DataFrame, source: pd.DataFrame, price_aware: bool):
        nums = base[["vehicle_age", "mileage_km", "power_hp"]].apply(pd.to_numeric, errors="coerce")
        cats = base[["make_clean", "model_clean", "fuel_std", "transmission_std", "body_type_std", "seller_country"]].astype("string").fillna("Missing")
        if price_aware:
            price = pd.to_numeric(source["price_eur"], errors="coerce")
            valid = price.where(np.isfinite(price) & (price > 0))
            nums = nums.copy()
            nums["log_advertised_price"] = np.log(valid)
        return nums, cats

    def _fit_matrix(self, base: pd.DataFrame, train: pd.DataFrame, price_aware: bool):
        nums, cats = self._parts(base, train, price_aware)
        n = self.numeric_imputer.fit_transform(nums)
        c = self.encoder.fit_transform(cats)
        self.medians = {col: float(value) for col, value in zip(nums.columns, self.numeric_imputer.statistics_)}
        self.feature_names = list(nums.columns) + list(self.encoder.get_feature_names_out(cats.columns))
        from scipy.sparse import hstack, csr_matrix
        return hstack([csr_matrix(n, dtype=np.float32), c], format="csr", dtype=np.float32)


def _select_sample(frame: pd.DataFrame, n: int, seed: int, *, groups: bool = True) -> pd.DataFrame:
    if len(frame) <= n:
        return frame.copy()
    sample = frame.sample(n=n, random_state=seed)
    if groups:
        sample = sample.drop_duplicates("normalized_listing_group_id")
        if len(sample) < n:
            extra = frame.loc[~frame.index.isin(sample.index)].sample(n=min(n-len(sample), len(frame)-len(sample)), random_state=seed + 1)
            sample = pd.concat([sample, extra]).drop_duplicates("normalized_listing_group_id")
    return sample.sort_values("normalized_listing_group_id", kind="mergesort").reset_index(drop=True)


def _calibrate_m3(reference: pd.DataFrame, calibration: pd.DataFrame, seed: int) -> dict[str, Any]:
    """Derive distance/coverage gates from same-country calibration queries."""
    reps = select_group_representatives(reference)
    pool = reps[POOL_COLUMNS].reset_index(drop=True)
    finder = SimilarListingFinder(pool, max_relative_price_iqr=9.99)
    queries = _select_sample(calibration, 300, seed)
    country_finders: dict[str, SimilarListingFinder] = {}
    dists, covers = [], []
    for _, row in queries.iterrows():
        country = row.get("seller_country")
        if pd.isna(country):
            continue
        country_key = str(country)
        country_pool = pool.loc[pool.seller_country.astype("string").eq(country_key)]
        if country_pool.empty:
            continue
        if country_key not in country_finders:
            country_finders[country_key] = SimilarListingFinder(country_pool, max_relative_price_iqr=9.99)
        query_finder = country_finders[country_key]
        query = {k: row[k] for k in ("make", "model", "reg_year", "vehicle_age", "mileage_km", "power_hp", "fuel", "fuel_std", "transmission", "transmission_std", "body_type", "body_type_std", "seller_country") if k in row.index}
        result = query_finder.query(query, k=20, exclude_group_id=row["normalized_listing_group_id"], min_feature_coverage=None)
        neighbors = result.verified_neighbors
        if len(neighbors) >= 5:
            cov = pd.to_numeric(neighbors.feature_coverage, errors="coerce")
            if cov.notna().any():
                covers.append(float(cov.min()))
            distances = pd.to_numeric(neighbors.distance, errors="coerce").dropna()
            if len(distances):
                dists.append(float(distances.median()))
    if len(dists) < 20 or len(covers) < 20:
        policy = {"status": "insufficient_calibration_evidence", "calibration_queries": len(queries),
                  "same_country_reference_cases": len(dists),
                  "usable_distance_cases": len(dists), "usable_coverage_cases": len(covers),
                  "minimum_similarity_distance": None, "minimum_feature_coverage": None}
    else:
        # Upper tail allows the less-similar 10% of supported calibration cases;
        # coverage floor is the lower decile of each case's least-covered match.
        policy = {"status": "calibrated", "calibration_queries": len(queries),
                  "same_country_reference_cases": len(dists),
                  "usable_distance_cases": len(dists), "usable_coverage_cases": len(covers),
                  "minimum_similarity_distance": float(np.quantile(dists, 0.90, method="higher")),
                  "minimum_feature_coverage": float(np.quantile(covers, 0.10, method="lower")),
                  "calibration_scope": "calibration queries matched only against reference listings with the same known seller_country; no mixed-country calibration",
                  "derivation": "distance cap = 90th percentile of per-query median verified-neighbor distance; coverage floor = 10th percentile of per-query minimum verified-neighbor feature coverage; calibration fold only"}
    return {"finder": finder, "policy": policy, "reference_groups": int(pool.normalized_listing_group_id.nunique()), "reference_rows": len(reference)}


def _investigate(row: pd.Series, finder: SimilarListingFinder, country_finders: dict[str, SimilarListingFinder], policy: dict[str, Any]) -> dict[str, Any]:
    result = {"candidate_id": row.get("id"), "normalized_listing_group_id": row.get("normalized_listing_group_id"),
              "make": row.get("make_clean"), "model": row.get("model_clean"), "seller_country": row.get("seller_country"),
              "candidate_price_recorded": row.get("price_eur"), "market_composition": None, "valid_comparable_count": 0,
              "outcome": "insufficient_evidence", "median": None, "p25": None, "p75": None, "iqr": None,
              "percentage_deviation_from_median": None, "median_distance": None, "minimum_feature_coverage": None,
              "group_overlap": False, "duplicate_group_count": 0, "country_restricted": False}
    country = row.get("seller_country")
    selected_finder = finder
    if pd.isna(country):
        result["outcome"] = "insufficient_evidence_seller_country_missing"
        return result
    country_key = str(country)
    country_pool = finder.pool.loc[finder.pool.seller_country.astype("string").eq(country_key)]
    if country_pool.empty:
        result["outcome"] = "insufficient_evidence_no_same_country_reference"
        return result
    if country_key not in country_finders:
        country_finders[country_key] = SimilarListingFinder(country_pool, max_relative_price_iqr=9.99)
    selected_finder = country_finders[country_key]
    result["country_restricted"] = True
    vehicle = {k: row[k] for k in ("make", "model", "reg_year", "vehicle_age", "mileage_km", "power_hp", "fuel", "fuel_std", "transmission", "transmission_std", "body_type", "body_type_std", "seller_country") if k in row.index}
    sim = selected_finder.query(vehicle, k=20, exclude_group_id=row["normalized_listing_group_id"], min_feature_coverage=None)
    neighbors = sim.verified_neighbors.copy()
    if len(neighbors):
        groups = neighbors.normalized_listing_group_id
        result["group_overlap"] = bool(groups.eq(row["normalized_listing_group_id"]).any())
        result["duplicate_group_count"] = int(groups.duplicated().sum())
        result["market_composition"] = json.dumps({str(k): int(v) for k, v in neighbors.seller_country.fillna("Missing").value_counts().items()}, sort_keys=True)
        result["median_distance"] = float(pd.to_numeric(neighbors.distance, errors="coerce").median())
        result["minimum_feature_coverage"] = float(pd.to_numeric(neighbors.feature_coverage, errors="coerce").min())
    prices = pd.to_numeric(neighbors.get("price_eur", pd.Series(dtype=float)), errors="coerce").to_numpy(dtype=float)
    prices = prices[np.isfinite(prices) & (prices > 0)]
    result["valid_comparable_count"] = int(len(prices))
    result["outcome"] = sim.status_code
    if result["group_overlap"] or result["duplicate_group_count"]:
        result["outcome"] = "insufficient_evidence_group_integrity_failure"
        return result
    if policy.get("status") != "calibrated" or len(prices) < 5:
        result["outcome"] = "insufficient_evidence"
        return result
    if not len(neighbors) or result["median_distance"] > policy["minimum_similarity_distance"] or result["minimum_feature_coverage"] < policy["minimum_feature_coverage"]:
        result["outcome"] = "insufficient_evidence_similarity_or_coverage"
        return result
    median, p25, p75 = (float(x) for x in np.percentile(prices, [50, 25, 75]))
    result.update({"outcome": "evidence_sufficient_currency_provenance_unresolved", "median": median, "p25": p25,
                   "p75": p75, "iqr": p75-p25})
    ask = pd.to_numeric(pd.Series([row.get("price_eur")]), errors="coerce").iloc[0]
    if pd.notna(ask) and np.isfinite(ask) and ask > 0:
        result["percentage_deviation_from_median"] = float(100 * (ask-median)/median)
    return result


def run_experiment(root: str | Path = PROJECT_ROOT, run_id: str | None = None) -> Path:
    root = Path(root).resolve()
    run_id = run_id or datetime.now(timezone.utc).strftime("module8-dev-isolation-forest-%Y%m%dT%H%M%SZ")
    out = root / "reports" / "experiments" / run_id
    out.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    metadata: dict[str, Any] = {"run_id": run_id, "status": "running", "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "development-only M8 proof of concept; no production integration", "seed": SEED,
        "fold_roles": ROLE_FOLDS, "contamination_levels": list(CONTAMINATIONS),
        "model_configurations": MODEL_CONFIGS, "score_semantics": "negative Isolation Forest score_samples; larger values indicate more unusual observations; not probabilities",
        "currency_provenance": "not independently verified; no currency conversion or cross-market price claim", "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__, "pandas": pd.__version__, "scikit_learn": sklearn.__version__}}
    (out / "run_metadata.json").write_text(json.dumps(metadata, indent=2, default=_json_safe), encoding="utf-8")
    try:
        frozen = load_frozen_development(root)
        frame, assignments = frozen.frame, frozen.assignments
        missing_columns = sorted(set(EXPERIMENT_COLUMNS) - set(frame.columns))
        if missing_columns:
            raise KeyError(f"Frozen population lacks M8 input columns: {missing_columns}")
        roles = {name: frame.loc[np.isin(assignments, folds), EXPERIMENT_COLUMNS].copy() for name, folds in ROLE_FOLDS.items()}
        role_group_ids = {name: pd.Index(part.normalized_listing_group_id.drop_duplicates()) for name, part in roles.items()}
        pairwise_group_checks: dict[str, dict[str, Any]] = {}
        for left_index, left in enumerate(role_group_ids):
            for right in list(role_group_ids)[left_index + 1:]:
                intersections = role_group_ids[left].intersection(role_group_ids[right])
                pairwise_group_checks[f"{left}__{right}"] = {"intersecting_groups": int(intersections.size), "passed": intersections.empty}
                if not intersections.empty:
                    raise AssertionError(f"split groups overlap: {left}/{right}")
        role_population_rows = {k: int(len(v)) for k, v in roles.items()}
        role_population_groups = {k: int(v.normalized_listing_group_id.nunique()) for k, v in roles.items()}
        fold_population_counts = [
            {"fold": int(fold["fold"]), "validation_rows": int(fold["validation_rows"]),
             "validation_groups": int(fold["validation_groups"]),
             "role": next(name for name, folds in ROLE_FOLDS.items() if fold["fold"] in folds)}
            for fold in frozen.split_manifest["folds"]
        ]
        del role_group_ids
        del frame, assignments
        train = roles["training"]
        candidates = roles["candidate_test"].copy()
        model_records: dict[str, dict[str, Any]] = {}
        for cfg, price_aware in (("specification_only", False), ("price_aware", True)):
            encoder = _FeatureEncoder()
            X_train = encoder.fit_transform(train, price_aware)
            X_candidates = encoder.transform(candidates, price_aware) if len(candidates) else None
            forest = IsolationForest(n_estimators=200, max_samples=256, contamination="auto", random_state=SEED, n_jobs=-1)
            forest.fit(X_train)
            train_scores = -forest.score_samples(X_train)
            candidate_scores = (
                -forest.score_samples(X_candidates)
                if X_candidates is not None
                else np.empty(0, dtype=float)
            )
            model_records[cfg] = {"candidate_scores": candidate_scores,
                                  "encoded_feature_names": encoder.feature_names,
                                  "feature_count": X_train.shape[1], "train_rows": len(train), "candidate_rows": len(candidates),
                                  "score_definition": "-score_samples; greater means more unusual", "contamination_thresholds": _training_score_thresholds(train_scores)}
        del X_train, X_candidates, encoder, forest, train_scores, candidate_scores
        del roles["training"], train

        results = candidates[["id", "normalized_listing_group_id", "make_clean", "model_clean", "seller_country", "vehicle_age", "mileage_km", "power_hp", "price_eur"]].copy()
        results = results.rename(columns={"make_clean": "make", "model_clean": "model", "price_eur": "advertised_price_recorded"})
        sensitivity_rows = []
        for cfg, record in model_records.items():
            scores = record["candidate_scores"]
            results[f"{cfg}_anomaly_score"] = scores
            for contamination in CONTAMINATIONS:
                threshold = record["contamination_thresholds"][str(contamination)]
                flagged = scores >= threshold
                results[f"{cfg}_flag_{contamination:.3f}"] = flagged
                sensitivity_rows.append({"configuration": cfg, "contamination": contamination, "training_rows": record["train_rows"],
                    "candidate_rows": record["candidate_rows"], "training_score_threshold": threshold,
                    "candidate_flagged_count": int(flagged.sum()), "candidate_flagged_rate": float(flagged.mean()) if len(flagged) else 0.0,
                    "threshold_calibrated_on": "training scores only"})
        results.to_csv(out / "anomaly_results.csv", index=False)
        pd.DataFrame(sensitivity_rows).to_csv(out / "sensitivity_analysis.csv", index=False)

        m3 = _calibrate_m3(roles["m3_reference"], roles["m3_calibration"], SEED)
        policy = m3["policy"]
        (out / "configuration.json").write_text(json.dumps({"seed": SEED, "roles": ROLE_FOLDS, "contamination_levels": CONTAMINATIONS,
            "forest": {"n_estimators": 200, "max_samples": 256, "bootstrap": False, "n_jobs": -1, "random_state": SEED},
            "feature_lists": MODEL_CONFIGS, "training_score_thresholds": {k: v["contamination_thresholds"] for k, v in model_records.items()},
            "encoded_feature_names": {k: v["encoded_feature_names"] for k, v in model_records.items()},
            "m3_policy": policy}, indent=2, default=_json_safe), encoding="utf-8")

        flagged_union = np.zeros(len(results), dtype=bool)
        for col in [c for c in results if c.endswith("flag_0.020")]:
            flagged_union |= results[col].to_numpy(dtype=bool)
        flagged_rows = candidates.loc[flagged_union]
        investigations = _select_sample(flagged_rows, 100, SEED)
        country_finders: dict[str, SimilarListingFinder] = {}
        comp = [_investigate(row, m3["finder"], country_finders, policy) for _, row in investigations.iterrows()]
        comp_df = pd.DataFrame(comp, columns=INVESTIGATION_COLUMNS)
        comp_df.to_csv(out / "comparable_investigations.csv", index=False)

        # Include near-median cases when supported, then other supported cases;
        # keep explicit insufficient-evidence rows when fewer are eligible.
        if len(comp_df):
            eligible = comp_df.loc[comp_df.outcome.str.startswith("evidence_sufficient")].copy()
            near_median = eligible.loc[eligible.percentage_deviation_from_median.abs() <= 10].head(3)
            remaining = comp_df.loc[~comp_df.candidate_id.isin(near_median.candidate_id)].copy()
            remaining["_sufficient"] = remaining.outcome.str.startswith("evidence_sufficient")
            remaining = remaining.sort_values(["_sufficient", "valid_comparable_count", "candidate_id"], ascending=[False, False, True])
            chosen = pd.concat([near_median, remaining.head(max(0, 5-len(near_median))).drop(columns="_sufficient")], ignore_index=True)
        else:
            chosen = comp_df
        score_columns = ["id", "specification_only_anomaly_score", "price_aware_anomaly_score",
                         "specification_only_flag_0.020", "price_aware_flag_0.020"]
        chosen = chosen.merge(results[score_columns].rename(columns={"id": "candidate_id"}), on="candidate_id", how="left", validate="one_to_one")
        chosen.to_csv(out / "representative_cases.csv", index=False)
        flag_overlap = {
            f"{contamination:.3f}": _compare_flag_sets(
                results[f"specification_only_flag_{contamination:.3f}"],
                results[f"price_aware_flag_{contamination:.3f}"],
            )
            for contamination in CONTAMINATIONS
        }
        metadata.update({"status": "completed", "finished_at_utc": datetime.now(timezone.utc).isoformat(),
            "runtime_seconds": round(time.perf_counter()-started, 3), "dataset_sha256": frozen.dataset_sha256,
            "manifest_sha256": frozen.manifest_sha256, "split_manifest_sha256": frozen.split_manifest_sha256,
            "fold_assignment_sha256": frozen.split_manifest["fold_assignment_sha256"],
            "population_rows": role_population_rows, "population_groups": role_population_groups,
            "fold_population_counts": fold_population_counts,
            "group_separation_checks": {"pairwise_role_overlap": pairwise_group_checks, "passed": all(v["passed"] for v in pairwise_group_checks.values())},
            "flag_overlap_by_contamination": flag_overlap,
            "feature_count": {k:v["feature_count"] for k,v in model_records.items()}, "m3_reference_groups": m3["reference_groups"],
            "m3_reference_source_rows": m3["reference_rows"], "m3_calibration_policy": policy,
            "investigated_candidate_count": len(investigations), "investigated_outcomes": {str(k): int(v) for k,v in comp_df.outcome.value_counts().items()},
            "source_sha256": {"src/evaluation/module8_dev_isolation_forest.py": _sha(Path(__file__).resolve()),
                              "src/evaluation/module3_dev_retrieval_diagnostics.py": _sha(root / "src/evaluation/module3_dev_retrieval_diagnostics.py"),
                              "src/similarity/finder.py": _sha(root / "src/similarity/finder.py")}})
        (out / "run_metadata.json").write_text(json.dumps(metadata, indent=2, default=_json_safe), encoding="utf-8")
        _write_report(out, metadata, pd.DataFrame(sensitivity_rows), comp_df, chosen)
        return out
    except Exception as exc:
        metadata.update({"status": "failed", "finished_at_utc": datetime.now(timezone.utc).isoformat(), "error": f"{type(exc).__name__}: {exc}"})
        (out / "run_metadata.json").write_text(json.dumps(metadata, indent=2, default=_json_safe), encoding="utf-8")
        raise


def _write_report(out: Path, metadata: dict[str, Any], sensitivity: pd.DataFrame, comp: pd.DataFrame, cases: pd.DataFrame) -> None:
    lines = ["# M8 Isolation Forest development proof of concept", "", f"Run: `{metadata['run_id']}`", "",
        "## Method", "", "M2 FP-Growth remains the principal unsupervised market-pattern discovery method. M8 is an additional unsupervised unusual-listing detector; M3 supplies supporting investigation evidence; M1 remains complementary supervised price estimation.", "",
        "Isolation Forest was fit on development folds 1–2 only. Fold 0 was held out for candidate scoring, fold 3 calibrated M3 evidence gates, and fold 4 supplied a separate M3 reference pool. Historical calibration/test and sensitivity-test groups were excluded by the frozen loader. All roles are group-disjoint.", "",
        "The specification-only model uses vehicle age, mileage, horsepower, make, model, fuel, transmission, body type, and seller country. The price-aware model adds the log of finite positive recorded advertised price. Each configuration is fit once; the three contamination settings use training-score quantiles, matching Isolation Forest's contamination threshold behavior. Scores are not probabilities.", "",
        "## Contamination sensitivity", "", "| Configuration | Contamination | Flagged candidates | Candidate rate |", "|---|---:|---:|---:|"]
    for r in sensitivity.itertuples(): lines.append(f"| {r.configuration} | {r.contamination:.1%} | {r.candidate_flagged_count:,} | {r.candidate_flagged_rate:.2%} |")
    lines += ["", "## M3 investigation", "", f"Calibration policy: `{json.dumps(metadata.get('m3_calibration_policy', {}), default=_json_safe)}`.",
        "Candidates were selected by deterministic sampling from the union of 2% flags. Candidate groups were excluded at retrieval. Calibration queries and investigations use same-country reference listings only; the runner returns insufficient evidence when candidate country is missing or no same-country reference exists. It does not fall back to a mixed-country price pool. Valid comparables require distinct normalized groups, recorded-attribute verification, finite positive asking prices, the calibration-derived distance and feature-coverage gates, and at least five prices. Country composition is recorded per case.", "",
        "Currency provenance is unresolved. No conversion was attempted; any price distribution is limited to the recorded values and is not a cross-market or overpricing conclusion. Where evidence gates fail, the outcome is explicitly insufficient evidence.", "",
        "## Representative cases", "", "See `representative_cases.csv` for up to five deterministic examples. Values in that file may include explicit insufficient-evidence outcomes.", "",
        "## Limitations", "", "This development-only proof of concept has no ground-truth anomaly labels and therefore reports no accuracy, precision, recall, fraud detection, or validated overpricing detection. Listings are not physical-car identities; normalized groups are duplicate proxies. Anomaly scores are relative ranking signals, not probabilities. Asking-price currency provenance and cross-source comparability remain unresolved.", "",
        "## Reproducibility", "", "See `configuration.json` and `run_metadata.json` for seed, frozen dataset and manifest hashes, package versions, populations, score thresholds, feature lists, and source hashes.", ""]
    (out / "experiment_report.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(PROJECT_ROOT))
    parser.add_argument("--run-id")
    args = parser.parse_args()
    print(run_experiment(args.root, args.run_id))
