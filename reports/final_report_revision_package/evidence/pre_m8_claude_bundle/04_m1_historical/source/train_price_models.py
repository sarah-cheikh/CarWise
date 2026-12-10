"""End-to-end Module 1 training, conformal calibration, and ablation runner."""

from __future__ import annotations

import json
import time
from pathlib import Path

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.data.clean_and_normalize import clean_and_normalize
from src.data.schema import resolve_d2_cleaned_path, validate_d2_schema
from src.data.splits import assert_no_group_overlap, grouped_train_cal_test_split
from src.evaluation.conformal import SplitConformalRegressor
from src.evaluation.metrics import (
    compute_regression_metrics,
    estimate_oof_smearing_factor,
    evaluate_segments,
    get_top_makes,
)
from src.features.build_features import CarWiseFeatureBuilder
from src.models.baselines import (
    GroupMedianPriceRegressor,
    build_decision_tree_pipeline,
    build_hgbr_pipeline,
    build_random_forest_pipeline,
    build_ridge_pipeline,
    identify_verified_feed_errors,
)


def _evaluate_model_suite_entry(
    name: str,
    model_obj: object,
    X_train: pd.DataFrame,
    y_train: np.ndarray,
    groups_train: np.ndarray,
    X_cal: pd.DataFrame,
    y_cal: np.ndarray,
    X_test: pd.DataFrame,
    y_test: np.ndarray,
    compute_oof_smear: bool = True,
) -> tuple[dict[str, float], np.ndarray, SplitConformalRegressor]:
    t0 = time.perf_counter()
    smearing_factor = (
        estimate_oof_smearing_factor(model_obj, X_train, y_train, groups_train, n_splits=3)
        if compute_oof_smear
        else 1.0
    )
    model_obj.fit(X_train, y_train)
    train_sec = time.perf_counter() - t0

    pred_cal = model_obj.predict(X_cal)
    pred_test = model_obj.predict(X_test)

    conformal = SplitConformalRegressor(alpha=0.10).fit(y_cal, pred_cal)
    conf_metrics = conformal.evaluate(y_test, pred_test)
    reg_metrics = compute_regression_metrics(y_test, pred_test, smearing_factor=smearing_factor)

    summary = {"model": name, "train_and_oof_sec": round(train_sec, 2), **reg_metrics, **conf_metrics}
    return summary, pred_test, conformal


def run_module1(output_root: str | Path = ".") -> dict[str, object]:
    """Execute Module 1 primary, unfiltered-sensitivity, and ablation experiments."""
    root = Path(output_root)
    tables_dir = root / "results" / "tables"
    metrics_dir = root / "results" / "metrics"
    figures_dir = root / "results" / "figures"
    models_dir = root / "models"
    for d in (tables_dir, metrics_dir, figures_dir, models_dir):
        d.mkdir(parents=True, exist_ok=True)

    # 1. Load & prepare cleaned D2 once in memory
    df_raw_cleaned = pd.read_parquet(resolve_d2_cleaned_path(root))
    validate_d2_schema(df_raw_cleaned, stage="cleaned")
    df = clean_and_normalize(df_raw_cleaned, compute_normalized_groups=True, add_flags=True)
    df["is_verified_feed_error"] = identify_verified_feed_errors(df)

    # 2. Single grouped split on the full population for exact test comparability
    group_col = "normalized_listing_group_id"
    train_all, cal_all, test_all = grouped_train_cal_test_split(
        df, group_col=group_col, train_size=0.70, cal_size=0.15, test_size=0.15, random_state=42
    )
    assert_no_group_overlap(train_all, cal_all, test_all, group_col=group_col)

    train_filt = train_all.loc[~train_all["is_verified_feed_error"]].copy()
    cal_filt = cal_all.loc[~cal_all["is_verified_feed_error"]].copy()
    test_filt = test_all.loc[~test_all["is_verified_feed_error"]].copy()
    assert_no_group_overlap(train_filt, cal_filt, test_filt, group_col=group_col)

    total_rows = len(df)
    total_groups = int(df[group_col].nunique())
    split_report = {
        "total_rows": total_rows,
        "total_groups": total_groups,
        "verified_feed_errors_total": int(df["is_verified_feed_error"].sum()),
        "verified_feed_errors_train": int(train_all["is_verified_feed_error"].sum()),
        "verified_feed_errors_cal": int(cal_all["is_verified_feed_error"].sum()),
        "verified_feed_errors_test": int(test_all["is_verified_feed_error"].sum()),
        "all_splits": {
            "train_rows": len(train_all),
            "train_row_pct": round(len(train_all) / total_rows * 100, 3),
            "train_groups": int(train_all[group_col].nunique()),
            "train_group_pct": round(train_all[group_col].nunique() / total_groups * 100, 3),
            "cal_rows": len(cal_all),
            "cal_row_pct": round(len(cal_all) / total_rows * 100, 3),
            "cal_groups": int(cal_all[group_col].nunique()),
            "cal_group_pct": round(cal_all[group_col].nunique() / total_groups * 100, 3),
            "test_rows": len(test_all),
            "test_row_pct": round(len(test_all) / total_rows * 100, 3),
            "test_groups": int(test_all[group_col].nunique()),
            "test_group_pct": round(test_all[group_col].nunique() / total_groups * 100, 3),
        },
        "filtered_splits": {
            "train_rows": len(train_filt),
            "cal_rows": len(cal_filt),
            "test_rows": len(test_filt),
        },
    }

    # 3. Feature builders (strictly fitted on training fold; source_site excluded in primary)
    fb_imputed = CarWiseFeatureBuilder(
        include_source_site=False, include_drive_type=False, imputation="group_median", min_model_freq=50
    )
    X_tr_imp = fb_imputed.fit_transform(train_filt)
    X_ca_imp = fb_imputed.transform(cal_filt)
    X_te_imp = fb_imputed.transform(test_filt)

    fb_native = CarWiseFeatureBuilder(
        include_source_site=False, include_drive_type=False, imputation="native", min_model_freq=50
    )
    X_tr_nat = fb_native.fit_transform(train_filt)
    X_ca_nat = fb_native.transform(cal_filt)
    X_te_nat = fb_native.transform(test_filt)

    y_tr = fb_native.transform_target(train_filt).to_numpy()
    y_ca = fb_native.transform_target(cal_filt).to_numpy()
    y_te = fb_native.transform_target(test_filt).to_numpy()
    g_tr = train_filt[group_col].to_numpy()

    num_cols = fb_native.numeric_features_
    cat_cols = fb_native.categorical_features_

    # 4. Primary model comparison
    results_rows: list[dict[str, object]] = []
    model_specs = [
        ("GroupMedianBaseline", GroupMedianPriceRegressor(), X_tr_imp, X_ca_imp, X_te_imp, False),
        ("Ridge", build_ridge_pipeline(num_cols, cat_cols, alpha=10.0), X_tr_imp, X_ca_imp, X_te_imp, True),
        ("DecisionTree", build_decision_tree_pipeline(num_cols, cat_cols), X_tr_imp, X_ca_imp, X_te_imp, True),
        ("RandomForest", build_random_forest_pipeline(num_cols, cat_cols), X_tr_imp, X_ca_imp, X_te_imp, False),
        ("HistGBR_Primary", build_hgbr_pipeline(num_cols, cat_cols), X_tr_nat, X_ca_nat, X_te_nat, True),
    ]

    primary_hgbr_preds_test = None
    primary_hgbr_conf = None
    primary_hgbr_model = None

    for name, est, Xtr, Xca, Xte, do_oof in model_specs:
        row, pred_te, conf = _evaluate_model_suite_entry(
            name, est, Xtr, y_tr, g_tr, Xca, y_ca, Xte, y_te, compute_oof_smear=do_oof
        )
        results_rows.append(row)
        print(
            f"[{name}] RMSE_log={row['RMSE_log']:.4f} R2_log={row['R2_log']:.4f} "
            f"MdAE_eur={row['MdAE_eur']:,.0f} MAE_eur={row['MAE_eur']:,.0f} "
            f"cov90={row['empirical_coverage']*100:.2f}% med_w=€{row['median_width_eur']:,.0f} "
            f"smear={row['smearing_factor']:.4f} ({row['train_and_oof_sec']}s)"
        )
        if name == "HistGBR_Primary":
            primary_hgbr_preds_test = pred_te
            primary_hgbr_conf = conf
            primary_hgbr_model = est

    # 5. Controlled ablations & unfiltered sensitivity (compared on test_filt + test_all)
    ablation_rows: list[dict[str, object]] = []

    # 5a. source_site ablation
    fb_site = CarWiseFeatureBuilder(
        include_source_site=True, include_drive_type=False, imputation="native", min_model_freq=50
    )
    X_tr_site = fb_site.fit_transform(train_filt)
    X_ca_site = fb_site.transform(cal_filt)
    X_te_site = fb_site.transform(test_filt)
    hgbr_site = build_hgbr_pipeline(fb_site.numeric_features_, fb_site.categorical_features_)
    row_site, _, _ = _evaluate_model_suite_entry(
        "HistGBR_WithSourceSite", hgbr_site, X_tr_site, y_tr, g_tr, X_ca_site, y_ca, X_te_site, y_te, True
    )
    ablation_rows.append(row_site)

    # 5b. power_hp imputation ablation (avoiding native-NaN site proxy)
    hgbr_imp = build_hgbr_pipeline(num_cols, cat_cols)
    row_imp, _, _ = _evaluate_model_suite_entry(
        "HistGBR_ImputedNumeric", hgbr_imp, X_tr_imp, y_tr, g_tr, X_ca_imp, y_ca, X_te_imp, y_te, True
    )
    ablation_rows.append(row_imp)

    # 5c. Unfiltered sensitivity: trained on train_all, calibrated on cal_all, evaluated on test_filt AND test_all
    fb_all = CarWiseFeatureBuilder(
        include_source_site=False, include_drive_type=False, imputation="native", min_model_freq=50
    )
    X_tr_all = fb_all.fit_transform(train_all)
    X_ca_all = fb_all.transform(cal_all)
    X_te_all_on_filt = fb_all.transform(test_filt)
    X_te_all_full = fb_all.transform(test_all)
    y_tr_all = fb_all.transform_target(train_all).to_numpy()
    y_ca_all = fb_all.transform_target(cal_all).to_numpy()
    y_te_all_full = fb_all.transform_target(test_all).to_numpy()
    g_tr_all = train_all[group_col].to_numpy()

    hgbr_all = build_hgbr_pipeline(fb_all.numeric_features_, fb_all.categorical_features_)
    row_unfilt_comparable, _, conf_all = _evaluate_model_suite_entry(
        "HistGBR_Unfiltered_EvalOnFilteredTest",
        hgbr_all,
        X_tr_all,
        y_tr_all,
        g_tr_all,
        X_ca_all,
        y_ca_all,
        X_te_all_on_filt,
        y_te,
        True,
    )
    ablation_rows.append(row_unfilt_comparable)

    pred_te_all_full = hgbr_all.predict(X_te_all_full)
    row_unfilt_full = {
        "model": "HistGBR_Unfiltered_EvalOnAllTest",
        "train_and_oof_sec": row_unfilt_comparable["train_and_oof_sec"],
        **compute_regression_metrics(
            y_te_all_full, pred_te_all_full, smearing_factor=row_unfilt_comparable["smearing_factor"]
        ),
        **conf_all.evaluate(y_te_all_full, pred_te_all_full),
    }
    ablation_rows.append(row_unfilt_full)

    # 6. Segment evaluation for primary model on test_filt
    assert primary_hgbr_preds_test is not None and primary_hgbr_conf is not None
    lo_log, hi_log, _, _ = primary_hgbr_conf.predict_intervals(primary_hgbr_preds_test)
    top_makes_train = get_top_makes(train_filt, top_n=15)
    seg_df = evaluate_segments(
        test_filt,
        y_te,
        primary_hgbr_preds_test,
        lo_log=lo_log,
        hi_log=hi_log,
        min_n=500,
        top_makes=top_makes_train,
    )

    # Save artifacts
    results_df = pd.DataFrame(results_rows)
    ablations_df = pd.DataFrame(ablation_rows)
    results_df.to_csv(tables_dir / "module1_model_comparison.csv", index=False)
    ablations_df.to_csv(tables_dir / "module1_ablations_and_sensitivity.csv", index=False)
    seg_df.to_csv(tables_dir / "module1_segment_evaluation.csv", index=False)

    payload = {
        "split_report": split_report,
        "primary_models": results_rows,
        "ablations_and_sensitivity": ablation_rows,
    }
    with open(metrics_dir / "module1_summary.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)

    joblib.dump(
        {
            "feature_builder": fb_native,
            "model": primary_hgbr_model,
            "conformal": primary_hgbr_conf,
            "smearing_factor": next(
                r["smearing_factor"] for r in results_rows if r["model"] == "HistGBR_Primary"
            ),
        },
        models_dir / "hgbr_primary.joblib",
        compress=3,
    )

    # Diagnostic summary figure
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.8))
    axes[0].barh(results_df["model"], results_df["MdAE_eur"], color="#386cb0")
    axes[0].set_title("Module 1: Test Median Absolute Error (EUR)")
    axes[0].set_xlabel("MdAE (EUR)")

    pb_seg = seg_df[seg_df["dimension"] == "price_band"].copy()
    axes[1].bar(pb_seg["segment"], pb_seg["coverage_90"] * 100.0, color="#1b9e77")
    axes[1].axhline(90.0, color="#d95f02", linestyle="--", linewidth=1.5, label="90% Target")
    axes[1].set_ylim(75, 100)
    axes[1].set_title("HistGBR_Primary: 90% Conformal Coverage by Actual Price Band (Retrospective)")
    axes[1].set_ylabel("Empirical Coverage (%)")
    axes[1].legend()

    plt.tight_layout()
    plt.savefig(figures_dir / "module1_conformal_and_models.png", dpi=120)
    plt.close(fig)

    return payload


if __name__ == "__main__":
    run_module1(".")
