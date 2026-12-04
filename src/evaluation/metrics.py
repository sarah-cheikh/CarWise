"""Evaluation metrics, out-of-fold Duan smearing, and segment diagnostics.

Methodological notes:
1. Exponentiated log predictions `exp(pred_log)` estimate the conditional median
   EUR price under a symmetric/zero-median log-error interpretation.
2. Out-of-fold Duan smearing `exp(pred_log) * mean(exp(residuals))` estimates the
   conditional mean EUR price on the original EUR scale.
3. Segment evaluation by actual-price band (`price_band` built from `exp(y_log_true)`)
   is a retrospective diagnostic only; realized price is unknown at inference time.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Callable

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
from sklearn.model_selection import GroupKFold


def compute_regression_metrics(
    y_log_true: np.ndarray,
    y_log_pred: np.ndarray,
    smearing_factor: float = 1.0,
) -> dict[str, float]:
    """Compute log-space and EUR-space metrics.

    Distinguishes two EUR-scale point estimates:
    - Median EUR estimate (`exp(y_log_pred)` under log-error symmetry):
      evaluated by `MdAE_eur`, `MAE_eur`, `RMSE_eur`, `MAPE_pct`, `MdAPE_pct`.
    - Smearing-corrected mean EUR estimate (`exp(y_log_pred) * smearing_factor`):
      evaluated by `MAE_eur_smear`, `RMSE_eur_smear`, `MdAE_eur_smear`.
    """
    yt = np.asarray(y_log_true, dtype=np.float64)
    yp = np.asarray(y_log_pred, dtype=np.float64)

    eur_true = np.exp(yt)
    # Conditional median EUR estimate under log-error interpretation
    eur_med = np.exp(yp)
    # Duan smearing-corrected conditional mean EUR estimate
    eur_smear = eur_med * float(smearing_factor)

    abs_err_med = np.abs(eur_true - eur_med)
    ape_med = (abs_err_med / np.maximum(eur_true, 1e-12)) * 100.0
    abs_err_smear = np.abs(eur_true - eur_smear)

    return {
        "MAE_log": float(mean_absolute_error(yt, yp)),
        "RMSE_log": float(root_mean_squared_error(yt, yp)),
        "R2_log": float(r2_score(yt, yp)),
        "MdAE_eur": float(np.median(abs_err_med)),
        "MAE_eur": float(np.mean(abs_err_med)),
        "RMSE_eur": float(np.sqrt(np.mean((eur_true - eur_med) ** 2))),
        "MAPE_pct": float(np.mean(ape_med)),
        "MdAPE_pct": float(np.median(ape_med)),
        "smearing_factor": float(smearing_factor),
        "MAE_eur_smear": float(np.mean(abs_err_smear)),
        "RMSE_eur_smear": float(np.sqrt(np.mean((eur_true - eur_smear) ** 2))),
        "MdAE_eur_smear": float(np.median(abs_err_smear)),
    }


def estimate_oof_smearing_factor(
    estimator_or_factory: object | Callable[[], object],
    X_train: pd.DataFrame,
    y_train: np.ndarray | pd.Series,
    groups_train: np.ndarray | pd.Series,
    n_splits: int = 3,
) -> float:
    """Estimate Duan's smearing factor using out-of-fold grouped training predictions."""
    y_arr = np.asarray(y_train, dtype=np.float64)
    g_arr = np.asarray(groups_train)
    gkf = GroupKFold(n_splits=n_splits)
    oof_preds = np.empty(len(y_arr), dtype=np.float64)

    for tr_idx, va_idx in gkf.split(X_train, y_arr, groups=g_arr):
        est = (
            estimator_or_factory()
            if callable(estimator_or_factory)
            else clone(estimator_or_factory)
        )
        est.fit(X_train.iloc[tr_idx], y_arr[tr_idx])
        oof_preds[va_idx] = est.predict(X_train.iloc[va_idx])

    residuals = y_arr - oof_preds
    return float(np.mean(np.exp(residuals)))


def get_top_makes(
    df_train: pd.DataFrame,
    top_n: int = 15,
    make_col: str = "make_clean",
) -> list[str]:
    """Return the top-N most frequent makes from training data."""
    return df_train[make_col].dropna().value_counts().head(top_n).index.tolist()


def evaluate_segments(
    df_test: pd.DataFrame,
    y_log_true: np.ndarray,
    y_log_pred: np.ndarray,
    lo_log: np.ndarray | None = None,
    hi_log: np.ndarray | None = None,
    min_n: int = 500,
    top_makes: Iterable[str] | None = None,
) -> pd.DataFrame:
    """Compute segment-level accuracy and conformal coverage for segments with n >= min_n.

    `top_makes` should be determined from training data (e.g. via `get_top_makes(train_df)`)
    so test-set evaluation does not leak test make frequencies.
    `price_band` is binned on realized `exp(y_log_true)` and is explicitly marked as a
    retrospective diagnostic (`diagnostic_scope="retrospective_actual_price"`).
    EUR point errors (`MdAE_eur`, `MAE_eur`, `MdAPE_pct`) use median `exp(y_log_pred)`.
    """
    yt = np.asarray(y_log_true, dtype=np.float64)
    yp = np.asarray(y_log_pred, dtype=np.float64)
    eur_true = np.exp(yt)
    eur_pred = np.exp(yp)

    has_intervals = lo_log is not None and hi_log is not None
    if has_intervals:
        lo_arr = np.asarray(lo_log, dtype=np.float64)
        hi_arr = np.asarray(hi_log, dtype=np.float64)
        covered = (yt >= lo_arr) & (yt <= hi_arr)
        width_eur = np.exp(hi_arr) - np.exp(lo_arr)

    work = pd.DataFrame(index=df_test.index)
    work["is_new_demo"] = np.where(
        (df_test["mileage_km"].fillna(np.inf) <= 100) & (df_test["reg_year"] >= 2025),
        "New/Demo (km<=100 & yr>=2025)",
        "Remaining",
    )
    work["price_band"] = pd.cut(
        eur_true,
        bins=[0, 10_000, 20_000, 35_000, 60_000, 100_000, np.inf],
        labels=["<10k", "10k-20k", "20k-35k", "35k-60k", "60k-100k", ">=100k"],
        right=False,
    ).astype(str)
    work["reg_year"] = df_test["reg_year"].astype(str)
    work["mileage_band"] = pd.cut(
        df_test["mileage_km"],
        bins=[-1, 100, 10_000, 30_000, 60_000, 100_000, 150_000, 200_000, 300_000, np.inf],
        labels=["0-100", "101-10k", "10k-30k", "30k-60k", "60k-100k", "100k-150k", "150k-200k", "200k-300k", ">300k"],
    ).astype(object).fillna("Missing").astype(str)
    work["fuel_std"] = df_test["fuel_std"].astype(object).fillna("Missing").astype(str)
    top15_makes = (
        set(top_makes)
        if top_makes is not None
        else set(df_test["make_clean"].value_counts().head(15).index.tolist())
    )
    work["top_make"] = np.where(df_test["make_clean"].isin(top15_makes), df_test["make_clean"], "__OTHER__")
    work["seller_country"] = df_test["seller_country"].astype(object).fillna("Missing").astype(str)
    work["source_site"] = df_test["source_site"].astype(object).fillna("Missing").astype(str)

    rows = []
    for dim in (
        "is_new_demo",
        "price_band",
        "reg_year",
        "mileage_band",
        "fuel_std",
        "top_make",
        "seller_country",
        "source_site",
    ):
        for seg_val, idx in work.groupby(dim, observed=False).groups.items():
            if seg_val == "__OTHER__" or (dim == "fuel_std" and seg_val == "hydrogen"):
                continue
            pos = df_test.index.get_indexer(idx)
            n_seg = len(pos)
            if n_seg < min_n:
                continue
            yt_s = yt[pos]
            yp_s = yp[pos]
            et_s = eur_true[pos]
            ep_s = eur_pred[pos]
            abs_err = np.abs(et_s - ep_s)
            ape = (abs_err / np.maximum(et_s, 1e-12)) * 100.0
            row = {
                "dimension": dim,
                "diagnostic_scope": (
                    "retrospective_actual_price" if dim == "price_band" else "ex_ante_feature"
                ),
                "segment": str(seg_val),
                "n_test": int(n_seg),
                "MAE_log": float(mean_absolute_error(yt_s, yp_s)),
                "RMSE_log": float(root_mean_squared_error(yt_s, yp_s)),
                "MdAE_eur": float(np.median(abs_err)),
                "MAE_eur": float(np.mean(abs_err)),
                "MdAPE_pct": float(np.median(ape)),
            }
            if has_intervals:
                row["coverage_90"] = float(np.mean(covered[pos]))
                row["median_width_eur"] = float(np.median(width_eur[pos]))
                row["median_rel_width_pct"] = float(
                    np.median((width_eur[pos] / np.maximum(ep_s, 1e-12)) * 100.0)
                )
            rows.append(row)

    return pd.DataFrame(rows)
