"""Exploratory Stage 2C evaluation of the saved Module 1 conformal artifact.

This runner replays the original grouped split, validates the saved calibrator
against its calibration partition, and evaluates on the historical test set.
That test set has prior model-selection use and is therefore exploratory only.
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

import joblib
import numpy as np
import pandas as pd
import sklearn

from src.data.clean_and_normalize import clean_and_normalize
from src.data.splits import assert_no_group_overlap, grouped_train_cal_test_split
from src.evaluation.conformal import SplitConformalRegressor
from src.evaluation.metrics import compute_regression_metrics, evaluate_segments, get_top_makes
from src.models.baselines import identify_verified_feed_errors
from src.models.train_price_models import resolve_d2_cleaned_path

PRIMARY_FEATURE_COLUMNS = (
    "make_clean", "model_clean", "vehicle_age", "mileage_km", "power_hp",
    "fuel_std", "transmission_std", "body_type_std", "seller_country",
)


def _rss_bytes() -> int | None:
    try:
        import psutil
        return int(psutil.Process().memory_info().rss)
    except (ImportError, OSError):
        return None


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def _git_commit() -> str | None:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True, stderr=subprocess.DEVNULL
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def run(run_id: str | None = None, root: Path | str = ".") -> Path:
    root = Path(root).resolve()
    run_id = run_id or datetime.now(timezone.utc).strftime("module1-stage2c-conformal-%Y%m%dT%H%M%SZ")
    output = root / "reports" / "experiments" / run_id
    output.mkdir(parents=True, exist_ok=False)
    metadata_path = output / "run_metadata.json"
    metadata: dict[str, object] = {
        "run_id": run_id,
        "status": "running",
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "evaluation_scope": "exploratory_historical_test; prior model-selection use",
        "split": {"train_size": 0.70, "cal_size": 0.15, "test_size": 0.15, "random_state": 42,
                  "group_column": "normalized_listing_group_id", "feed_error_rows_removed": True},
        "method": "split conformal, absolute log-price residuals, alpha=0.10, finite-sample higher quantile",
        "git_commit": _git_commit(),
        "python": sys.version,
        "platform": platform.platform(),
        "numpy": np.__version__, "pandas": pd.__version__, "scikit_learn": sklearn.__version__,
        "joblib": joblib.__version__, "rss_snapshots_bytes": {"start": _rss_bytes()},
    }
    metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    started = time.perf_counter()
    try:
        artifact_path = root / "models" / "hgbr_primary.joblib"
        data_path = resolve_d2_cleaned_path(root)
        metadata["artifact_path"] = str(artifact_path.relative_to(root))
        metadata["artifact_sha256"] = _sha256(artifact_path)
        metadata["dataset_path"] = str(data_path.relative_to(root))
        metadata["dataset_sha256"] = _sha256(data_path)
        source_paths = [
            root / "src" / "evaluation" / "module1_stage2c_conformal.py",
            root / "src" / "evaluation" / "conformal.py",
            root / "src" / "evaluation" / "metrics.py",
            root / "src" / "models" / "train_price_models.py",
            root / "src" / "features" / "build_features.py",
            root / "src" / "data" / "clean_and_normalize.py",
            root / "src" / "data" / "splits.py",
        ]
        metadata["implementation_sha256"] = {
            str(path.relative_to(root)): _sha256(path) for path in source_paths
        }
        try:
            metadata["git_dirty"] = bool(subprocess.check_output(
                ["git", "status", "--porcelain"], text=True, stderr=subprocess.DEVNULL
            ).strip())
        except (OSError, subprocess.CalledProcessError):
            metadata["git_dirty"] = None

        bundle = joblib.load(artifact_path)
        required = {"feature_builder", "model", "conformal", "smearing_factor"}
        if set(bundle) != required:
            raise ValueError(f"Unexpected model bundle keys: {sorted(bundle)}")
        feature_builder, model, conformal = (
            bundle["feature_builder"], bundle["model"], bundle["conformal"]
        )

        raw = pd.read_parquet(data_path)
        df = clean_and_normalize(raw, compute_normalized_groups=True, add_flags=True)
        df["is_verified_feed_error"] = identify_verified_feed_errors(df)
        group_col = "normalized_listing_group_id"
        train_all, cal_all, test_all = grouped_train_cal_test_split(
            df, group_col=group_col, train_size=0.70, cal_size=0.15, test_size=0.15,
            random_state=42,
        )
        del raw, df
        train = train_all.loc[~train_all["is_verified_feed_error"]]
        cal = cal_all.loc[~cal_all["is_verified_feed_error"]]
        test = test_all.loc[~test_all["is_verified_feed_error"]]
        assert_no_group_overlap(train, cal, test, group_col=group_col)
        metadata["rss_snapshots_bytes"]["after_split"] = _rss_bytes()
        metadata["partition_rows"] = {"train": len(train), "calibration": len(cal), "test": len(test)}
        metadata["partition_groups"] = {
            "train": int(train[group_col].nunique()), "calibration": int(cal[group_col].nunique()),
            "test": int(test[group_col].nunique()), "group_overlap": False,
        }

        # The existing fitted builder/model are reused. Targets are read only for
        # calibration verification and final evaluation, never estimator fitting.
        x_cal = feature_builder.transform(cal)
        y_cal = feature_builder.transform_target(cal).to_numpy(dtype=np.float64)
        pred_cal = np.asarray(model.predict(x_cal), dtype=np.float64)
        cal_scores = np.abs(y_cal - pred_cal)
        n_cal = len(cal_scores)
        k = int(np.ceil((n_cal + 1) * 0.90))
        recomputed_q = float(np.partition(cal_scores, k - 1)[k - 1])
        stored_q = float(conformal.q_hat_)
        # The previously saved calibrator used np.quantile(method="higher") at
        # k/n, which can select score k+1. Refit only the conformal threshold
        # with the corrected exact order statistic; the fitted estimator is reused.
        conformal = SplitConformalRegressor(alpha=0.10).fit(y_cal, pred_cal)
        if n_cal != conformal.n_cal_ or not np.isclose(recomputed_q, conformal.q_hat_, rtol=0, atol=1e-12):
            raise ValueError("Corrected conformal threshold does not match calibration order statistic")
        metadata["calibration"] = {
            "n": n_cal, "order_statistic_k": k, "q_hat_log": float(conformal.q_hat_),
            "saved_artifact_q_hat_log": stored_q,
            "saved_artifact_q_hat_matches_exact_order_statistic": bool(np.isclose(stored_q, recomputed_q, rtol=0, atol=1e-12)),
            "score_quantiles_log": {str(q): float(np.quantile(cal_scores, q)) for q in (0.5, 0.9, 0.95, 0.99)},
            "calibration_independent_of_estimator_fit": True,
            "historical_partition_used_for_original_candidate_comparison": True,
        }
        del x_cal, y_cal, pred_cal, cal_scores, cal_all, train_all

        x_test = feature_builder.transform(test)
        y_test = feature_builder.transform_target(test).to_numpy(dtype=np.float64)
        pred_log = np.asarray(model.predict(x_test), dtype=np.float64)
        lo_log, hi_log, lo_eur, hi_eur = conformal.predict_intervals(pred_log)
        pred_eur = np.exp(pred_log)
        reg = compute_regression_metrics(y_test, pred_log, smearing_factor=1.0)
        covered = (y_test >= lo_log) & (y_test <= hi_log)
        widths = hi_eur - lo_eur
        metrics = {
            "n": len(test), "target_coverage": 0.90, "empirical_coverage": float(covered.mean()),
            "mean_width_eur": float(widths.mean()), "median_width_eur": float(np.median(widths)),
            "mean_lower_bound_eur": float(lo_eur.mean()), "mean_upper_bound_eur": float(hi_eur.mean()),
            "mean_prediction_eur": float(pred_eur.mean()), "q_hat_log": float(conformal.q_hat_),
            "point_metrics_conditional_median_eur": reg,
        }
        top_makes = get_top_makes(train, top_n=15)
        segments = evaluate_segments(
            test, y_test, pred_log, lo_log=lo_log, hi_log=hi_log, min_n=500, top_makes=top_makes
        )
        # Missingness is measured on the normalized validation metadata before
        # feature-builder categorical sentinels are applied.
        present_cols = [col for col in PRIMARY_FEATURE_COLUMNS if col in test.columns]
        missing_mask = test[present_cols].isna().any(axis=1).to_numpy()
        for label, mask in (("Missing one or more primary features", missing_mask),
                            ("All primary features present", ~missing_mask)):
            if int(mask.sum()) < 500:
                continue
            seg_metrics = compute_regression_metrics(y_test[mask], pred_log[mask], smearing_factor=1.0)
            seg_lo, seg_hi = lo_log[mask], hi_log[mask]
            seg_width = hi_eur[mask] - lo_eur[mask]
            segments.loc[len(segments)] = {
                "dimension": "primary_feature_completeness", "diagnostic_scope": "ex_ante_feature",
                "segment": label, "n_test": int(mask.sum()), "MAE_log": seg_metrics["MAE_log"],
                "RMSE_log": seg_metrics["RMSE_log"], "MdAE_eur": seg_metrics["MdAE_eur"],
                "MAE_eur": seg_metrics["MAE_eur"], "MdAPE_pct": seg_metrics["MdAPE_pct"],
                "coverage_90": float(((y_test[mask] >= seg_lo) & (y_test[mask] <= seg_hi)).mean()),
                "median_width_eur": float(np.median(seg_width)),
                "median_rel_width_pct": float(np.median(seg_width / np.maximum(pred_eur[mask], 1e-12) * 100.0)),
            }
        segments.to_csv(output / "subgroup_metrics.csv", index=False)
        prediction_frame = pd.DataFrame({
            "source_row_index": test.index.to_numpy(),
            "normalized_listing_group_id": test[group_col].to_numpy(),
            "seller_country": test.get("seller_country", pd.Series(index=test.index)).to_numpy(),
            "vehicle_age": test.get("vehicle_age", pd.Series(index=test.index)).to_numpy(),
            "mileage_km": test.get("mileage_km", pd.Series(index=test.index)).to_numpy(),
            "actual_price_eur": np.exp(y_test), "prediction_log": pred_log,
            "prediction_eur": pred_eur, "lower_90_eur": lo_eur, "upper_90_eur": hi_eur,
            "covered_90": covered,
        })
        prediction_frame.to_csv(output / "prediction_intervals.csv", index=False)
        (output / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
        metadata.update({
            "status": "completed", "finished_at_utc": datetime.now(timezone.utc).isoformat(),
            "runtime_seconds": round(time.perf_counter() - started, 3), "metrics_file": "metrics.json",
            "predictions_file": "prediction_intervals.csv", "subgroup_file": "subgroup_metrics.csv",
            "rss_snapshots_bytes": {**metadata["rss_snapshots_bytes"], "completed": _rss_bytes()},
        })
        metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        return output
    except Exception as exc:
        metadata.update({"status": "failed", "error": f"{type(exc).__name__}: {exc}",
                         "runtime_seconds": round(time.perf_counter() - started, 3)})
        metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id")
    parser.add_argument("--root", default=".")
    args = parser.parse_args()
    print(run(run_id=args.run_id, root=args.root))
