"""Post-selection fixed-configuration grouped resplit sensitivity evaluation.

This is not a pristine independent test: the D2 dataset and a prior split were
already used during model development. It freezes the existing primary HGBR
configuration and evaluates one new deterministic group split without using its
test results for model selection. Existing historical artifacts are untouched.
"""

from __future__ import annotations

import json
import time
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

from src.data.clean_and_normalize import clean_and_normalize
from src.data.schema import resolve_d2_cleaned_path
from src.data.splits import assert_no_group_overlap, grouped_train_cal_test_split
from src.evaluation.conformal import SplitConformalRegressor
from src.features.build_features import CarWiseFeatureBuilder
from src.models.baselines import build_hgbr_pipeline, identify_verified_feed_errors


SEED = 20261207
OUTPUT_JSON = ROOT / "reports" / "results" / "metrics" / "module1_resplit_sensitivity_seed_20261207.json"
OUTPUT_SEGMENTS = ROOT / "reports" / "results" / "tables" / "module1_resplit_sensitivity_segments_seed_20261207.csv"


def _segment_metrics(
    label: str,
    mask: np.ndarray,
    y_true_log: np.ndarray,
    y_pred_log: np.ndarray,
    lower_log: np.ndarray,
    upper_log: np.ndarray,
) -> dict[str, float | int | str | None]:
    n = int(mask.sum())
    if not n:
        return {"segment": label, "n": 0, "MAE_eur": None, "RMSE_eur": None, "R2_eur": None,
                "coverage_90": None, "median_interval_width_eur": None}
    actual = np.exp(y_true_log[mask])
    predicted = np.exp(y_pred_log[mask])
    lower, upper = np.exp(lower_log[mask]), np.exp(upper_log[mask])
    return {
        "segment": label,
        "n": n,
        "MAE_eur": float(mean_absolute_error(actual, predicted)),
        "RMSE_eur": float(np.sqrt(mean_squared_error(actual, predicted))),
        "R2_eur": float(r2_score(actual, predicted)) if n > 1 else None,
        "coverage_90": float(np.mean((y_true_log[mask] >= lower_log[mask]) & (y_true_log[mask] <= upper_log[mask]))),
        "median_interval_width_eur": float(np.median(upper - lower)),
    }


def run() -> dict[str, object]:
    started = time.perf_counter()
    data_path = resolve_d2_cleaned_path(ROOT)
    cleaned = pd.read_parquet(data_path)
    cleaned = clean_and_normalize(cleaned, compute_normalized_groups=True, add_flags=True)
    cleaned["is_verified_feed_error"] = identify_verified_feed_errors(cleaned)
    train_all, cal_all, test_all = grouped_train_cal_test_split(
        cleaned,
        group_col="normalized_listing_group_id",
        train_size=0.70,
        cal_size=0.15,
        test_size=0.15,
        random_state=SEED,
    )
    assert_no_group_overlap(train_all, cal_all, test_all, group_col="normalized_listing_group_id")
    train = train_all.loc[~train_all.is_verified_feed_error].copy()
    calibration = cal_all.loc[~cal_all.is_verified_feed_error].copy()
    test = test_all.loc[~test_all.is_verified_feed_error].copy()
    assert_no_group_overlap(train, calibration, test, group_col="normalized_listing_group_id")

    builder = CarWiseFeatureBuilder(
        include_source_site=False,
        include_drive_type=False,
        imputation="native",
        min_model_freq=50,
    )
    X_train = builder.fit_transform(train)
    X_calibration = builder.transform(calibration)
    X_test = builder.transform(test)
    y_train = builder.transform_target(train).to_numpy(dtype=float)
    y_calibration = builder.transform_target(calibration).to_numpy(dtype=float)
    y_test = builder.transform_target(test).to_numpy(dtype=float)

    # Frozen primary configuration from build_hgbr_pipeline; no candidate suite
    # is run and no test results are used to adjust this estimator.
    model = build_hgbr_pipeline(builder.numeric_features_, builder.categorical_features_, random_state=42)
    model_started = time.perf_counter()
    model.fit(X_train, y_train)
    fit_seconds = time.perf_counter() - model_started
    pred_cal = np.asarray(model.predict(X_calibration), dtype=float)
    pred_test = np.asarray(model.predict(X_test), dtype=float)
    conformal = SplitConformalRegressor(alpha=0.10).fit(y_calibration, pred_cal)
    lo_log, hi_log, lo_eur, hi_eur = conformal.predict_intervals(pred_test)
    actual_eur, predicted_eur = np.exp(y_test), np.exp(pred_test)
    covered = (y_test >= lo_log) & (y_test <= hi_log)
    errors_eur = actual_eur - predicted_eur

    segments = [
        _segment_metrics("all_test", np.ones(len(test), dtype=bool), y_test, pred_test, lo_log, hi_log),
        _segment_metrics("mileage_gt_300k", pd.to_numeric(test.mileage_km, errors="coerce").to_numpy() > 300_000,
                         y_test, pred_test, lo_log, hi_log),
        _segment_metrics("advertised_price_ge_100k", pd.to_numeric(test.price_eur, errors="coerce").to_numpy() >= 100_000,
                         y_test, pred_test, lo_log, hi_log),
    ]
    segment_frame = pd.DataFrame(segments)
    segment_frame.to_csv(OUTPUT_SEGMENTS, index=False)
    report: dict[str, object] = {
        "evaluation_type": "post-selection fixed-configuration grouped resplit sensitivity; not a pristine independent test",
        "selection_status": "HistGBR configuration frozen before this resplit; no candidate selection or tuning on this test partition",
        "dataset_path": str(data_path.relative_to(ROOT)),
        "dataset_rows": int(len(cleaned)),
        "verified_feed_error_rows": int(cleaned.is_verified_feed_error.sum()),
        "seed": SEED,
        "group_split": {"train_rows": int(len(train)), "calibration_rows": int(len(calibration)),
                        "test_rows": int(len(test)), "group_overlap": 0},
        "model": {"name": "HistGBR_Primary", "random_state": 42, "max_iter": 300,
                  "max_leaf_nodes": 127, "min_samples_leaf": 30, "learning_rate": 0.08,
                  "smearing_factor": 1.0, "fit_seconds": round(fit_seconds, 2)},
        "overall": {
            "MAE_eur": float(mean_absolute_error(actual_eur, predicted_eur)),
            "RMSE_eur": float(np.sqrt(mean_squared_error(actual_eur, predicted_eur))),
            "R2_log": float(r2_score(y_test, pred_test)),
            "R2_eur": float(r2_score(actual_eur, predicted_eur)),
            "median_absolute_error_eur": float(np.median(np.abs(errors_eur))),
            "target_coverage": 0.90,
            "empirical_coverage": float(covered.mean()),
            "median_interval_width_eur": float(np.median(hi_eur - lo_eur)),
            "mean_interval_width_eur": float(np.mean(hi_eur - lo_eur)),
        },
        "segments_path": str(OUTPUT_SEGMENTS.relative_to(ROOT)),
        "segments": segments,
        "limitations": [
            "The historical test split was used for candidate and ablation comparisons and is not an independent final test.",
            "This resplit is group-isolated for this run, but the dataset has been used previously during project development; it is not an external or pristine holdout.",
            "Marginal conformal coverage does not guarantee subgroup coverage.",
            "All targets are advertised listing prices, not completed transactions.",
        ],
        "elapsed_seconds": round(time.perf_counter() - started, 2),
    }
    OUTPUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_SEGMENTS.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_JSON.write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    run()
