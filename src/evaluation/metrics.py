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


FORBIDDEN_FEATURE_COLS = frozenset(
    {
        "price_eur",
        "log_price",
        "seller_asking_price_eur",
        "asking_price_eur",
        "price_band",
        "price_range",
        "price_evaluation",
    }
)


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


def _validate_evaluation_eur(
    y_true_eur: np.ndarray | pd.Series,
    y_pred_eur: np.ndarray | pd.Series,
) -> tuple[np.ndarray, np.ndarray]:
    """Validate aligned, finite, strictly positive EUR targets and predictions."""
    y = np.asarray(y_true_eur, dtype=np.float64)
    pred = np.asarray(y_pred_eur, dtype=np.float64)
    if y.ndim != 1 or pred.ndim != 1 or len(y) == 0 or len(y) != len(pred):
        raise ValueError("EUR targets and predictions must be non-empty 1D arrays of equal length")
    bad_y = ~np.isfinite(y) | (y <= 0)
    bad_pred = ~np.isfinite(pred) | (pred <= 0)
    if bad_y.any():
        raise ValueError(f"EUR targets contain {int(bad_y.sum())} non-finite or non-positive values")
    if bad_pred.any():
        raise ValueError(f"EUR predictions contain {int(bad_pred.sum())} non-finite or non-positive values")
    return y, pred


def _validate_intervals_eur(
    lower_eur: np.ndarray | pd.Series | None,
    upper_eur: np.ndarray | pd.Series | None,
    expected_length: int,
) -> tuple[np.ndarray, np.ndarray] | None:
    if lower_eur is None and upper_eur is None:
        return None
    if lower_eur is None or upper_eur is None:
        raise ValueError("both lower_eur and upper_eur must be supplied together")
    lower = np.asarray(lower_eur, dtype=np.float64)
    upper = np.asarray(upper_eur, dtype=np.float64)
    if lower.ndim != 1 or upper.ndim != 1 or len(lower) != expected_length or len(upper) != expected_length:
        raise ValueError("interval endpoints must be 1D arrays aligned to the targets")
    invalid = ~np.isfinite(lower) | ~np.isfinite(upper) | (lower <= 0) | (upper < lower)
    if invalid.any():
        raise ValueError(f"prediction intervals contain {int(invalid.sum())} invalid rows")
    return lower, upper


def compute_standardized_metrics(
    y_true_eur: np.ndarray | pd.Series,
    y_pred_eur: np.ndarray | pd.Series,
    *,
    lower_eur: np.ndarray | pd.Series | None = None,
    upper_eur: np.ndarray | pd.Series | None = None,
) -> dict[str, float | int | None]:
    """Compute a strict, additive-to-legacy evaluation metric bundle.

    Relative errors are never clipped or rows dropped. MdAPE retains its
    low-price sensitivity; sMAPE is bounded at 200% for positive inputs, and
    WAPE is reported as a price-weighted aggregate. R-squared is unavailable
    (``None``) for a single observation.
    """
    y, pred = _validate_evaluation_eur(y_true_eur, y_pred_eur)
    intervals = _validate_intervals_eur(lower_eur, upper_eur, len(y))
    absolute_error = np.abs(y - pred)
    log_y = np.log(y)
    log_pred = np.log(pred)
    log_error = log_y - log_pred
    percentage_error = absolute_error / y
    smape = 2.0 * absolute_error / (np.abs(y) + np.abs(pred))
    centered_log_y = log_y - log_y.mean()
    r2_log = None
    if len(y) >= 2 and float(np.dot(centered_log_y, centered_log_y)) > 0:
        r2_log = float(1.0 - np.dot(log_error, log_error) / np.dot(centered_log_y, centered_log_y))

    report: dict[str, float | int | None] = {
        "n_rows": int(len(y)),
        "mae_eur": float(np.mean(absolute_error)),
        "rmse_eur": float(np.sqrt(np.mean(np.square(absolute_error)))),
        "median_absolute_error_eur": float(np.median(absolute_error)),
        "mae_log_price": float(np.mean(np.abs(log_error))),
        "rmse_log_price": float(np.sqrt(np.mean(np.square(log_error)))),
        "r2_log_price": r2_log,
        "median_absolute_percentage_error_pct": float(np.median(percentage_error) * 100.0),
        "symmetric_mean_absolute_percentage_error_pct": float(np.mean(smape) * 100.0),
        "weighted_absolute_percentage_error_pct": float(np.sum(absolute_error) / np.sum(y) * 100.0),
        "interval_coverage_pct": None,
        "mean_interval_width_eur": None,
        "median_interval_width_eur": None,
        "mean_relative_interval_width_pct": None,
        "median_relative_interval_width_pct": None,
    }
    if intervals is not None:
        lower, upper = intervals
        width = upper - lower
        relative_width = width / pred * 100.0
        report.update(
            {
                "interval_coverage_pct": float(np.mean((y >= lower) & (y <= upper)) * 100.0),
                "mean_interval_width_eur": float(np.mean(width)),
                "median_interval_width_eur": float(np.median(width)),
                "mean_relative_interval_width_pct": float(np.mean(relative_width)),
                "median_relative_interval_width_pct": float(np.median(relative_width)),
            }
        )
    return report


def build_standard_segment_frame(
    metadata: pd.DataFrame,
    y_true_eur: np.ndarray | pd.Series,
    *,
    missingness_metadata: pd.DataFrame | None = None,
    primary_feature_columns: Sequence[str] = (
        "vehicle_age",
        "mileage_km",
        "power_hp",
        "make_clean",
        "model_clean",
        "fuel_std",
        "transmission_std",
        "body_type_std",
        "seller_country",
    ),
    time_column: str | None = None,
    time_column_semantics: str | None = None,
) -> pd.DataFrame:
    """Build ex-ante and retrospective segment labels from held-out metadata.

    Actual asking price is used only for the explicitly retrospective
    ``actual_price_range`` diagnostic; it is not an allowed feature column.
    A time slice is added only when the caller supplies documented semantics.
    """
    if not isinstance(metadata, pd.DataFrame):
        raise TypeError("metadata must be a DataFrame")
    y = np.asarray(y_true_eur, dtype=np.float64)
    if y.ndim != 1 or len(y) != len(metadata) or not np.isfinite(y).all() or (y <= 0).any():
        raise ValueError("y_true_eur must be a finite, positive 1D array aligned to metadata")
    forbidden = FORBIDDEN_FEATURE_COLS & set(primary_feature_columns)
    if forbidden:
        raise ValueError(f"forbidden target/metadata columns listed as features: {sorted(forbidden)}")

    segments = pd.DataFrame(index=metadata.index)
    if "seller_country" in metadata:
        segments["country"] = metadata["seller_country"].astype("string").fillna("__MISSING__")
    if "vehicle_age" in metadata:
        age = pd.to_numeric(metadata["vehicle_age"], errors="coerce")
        segments["vehicle_age"] = pd.cut(
            age, bins=[-np.inf, 1, 3, 5, 7, np.inf], labels=["0-1", "2-3", "4-5", "6-7", "8+"],
        ).astype("string").fillna("__MISSING__")
    if "mileage_km" in metadata:
        mileage = pd.to_numeric(metadata["mileage_km"], errors="coerce")
        segments["mileage"] = pd.cut(
            mileage,
            bins=[-np.inf, 100, 10_000, 30_000, 60_000, 100_000, 150_000, 200_000, 300_000, np.inf],
            labels=["<=100", "101-10k", "10k-30k", "30k-60k", "60k-100k", "100k-150k", "150k-200k", "200k-300k", ">300k"],
        ).astype("string").fillna("__MISSING__")
    if "make_clean" in metadata and "model_clean" in metadata:
        make = metadata["make_clean"].astype("string").fillna("__MISSING__")
        model = metadata["model_clean"].astype("string").fillna("__MISSING__")
        segments["make_model"] = make + " / " + model
    missing_source = metadata if missingness_metadata is None else missingness_metadata
    if not isinstance(missing_source, pd.DataFrame) or len(missing_source) != len(metadata):
        raise ValueError("missingness_metadata must be a DataFrame aligned to metadata")
    if not missing_source.index.equals(metadata.index):
        raise ValueError("missingness_metadata index must match metadata index")
    available_features = [column for column in primary_feature_columns if column in missing_source]
    if available_features:
        missing_any = missing_source[available_features].isna().any(axis=1)
        segments["missing_primary_feature"] = np.where(missing_any, "one_or_more_missing", "all_present")

    price_labels = pd.cut(
        y,
        bins=[0, 10_000, 20_000, 35_000, 60_000, 100_000, np.inf],
        labels=["<10k", "10k-20k", "20k-35k", "35k-60k", "60k-100k", ">=100k"],
        right=False,
    )
    segments["actual_price_range"] = pd.Series(price_labels.astype("string"), index=metadata.index).fillna("__OUT_OF_RANGE__")

    if time_column is not None:
        if time_column not in metadata.columns:
            raise KeyError(f"time_column {time_column!r} is missing from metadata")
        if not time_column_semantics or not time_column_semantics.strip():
            raise ValueError("time_column_semantics must document the event represented by the timestamp")
        timestamps = pd.to_datetime(metadata[time_column], errors="coerce", utc=True)
        segments["time_period"] = timestamps.dt.strftime("%Y-%m").astype("string").fillna("__UNPARSEABLE__")
    return segments


def evaluate_standardized_segments(
    y_true_eur: np.ndarray | pd.Series,
    y_pred_eur: np.ndarray | pd.Series,
    segments: pd.DataFrame,
    *,
    groups: Sequence[object] | None = None,
    lower_eur: np.ndarray | pd.Series | None = None,
    upper_eur: np.ndarray | pd.Series | None = None,
    min_rows: int = 500,
    min_groups: int | None = 500,
) -> pd.DataFrame:
    """Return every segment, marking low-support rows as insufficient evidence."""
    y, pred = _validate_evaluation_eur(y_true_eur, y_pred_eur)
    if not isinstance(segments, pd.DataFrame) or len(segments) != len(y) or segments.shape[1] == 0:
        raise ValueError("segments must be a non-empty DataFrame aligned to the evaluation rows")
    if isinstance(min_rows, bool) or min_rows < 1:
        raise ValueError("min_rows must be a positive integer")
    if min_groups is not None and (isinstance(min_groups, bool) or min_groups < 1):
        raise ValueError("min_groups must be None or a positive integer")
    intervals = _validate_intervals_eur(lower_eur, upper_eur, len(y))
    if groups is None:
        group_codes = None
    else:
        if len(groups) != len(y):
            raise ValueError("groups must be aligned to evaluation rows")
        group_codes = _factorize_groups_for_metrics(groups)

    rows: list[dict[str, Any]] = []
    for dimension in segments.columns:
        labels = segments[dimension].astype("string").fillna("__MISSING__").astype(str)
        for label in sorted(labels.unique()):
            mask = labels.to_numpy() == label
            positions = np.flatnonzero(mask)
            row_count = int(len(positions))
            group_count = int(np.unique(group_codes[positions]).size) if group_codes is not None else None
            enough = row_count >= min_rows and (min_groups is None or group_count is None or group_count >= min_groups)
            record: dict[str, Any] = {
                "dimension": str(dimension),
                "segment": label,
                "n_rows": row_count,
                "n_groups": group_count,
                "aggregation": "row_weighted",
                "diagnostic_scope": "retrospective_actual_price" if dimension == "actual_price_range" else "ex_ante_or_descriptive",
                "status": "reportable" if enough else "insufficient_evidence",
            }
            if enough:
                lower_subset = intervals[0][positions] if intervals is not None else None
                upper_subset = intervals[1][positions] if intervals is not None else None
                record.update(
                    compute_standardized_metrics(
                        y[positions], pred[positions], lower_eur=lower_subset, upper_eur=upper_subset
                    )
                )
            else:
                record.update(
                    {
                        key: None
                        for key in (
                            "mae_eur",
                            "rmse_eur",
                            "median_absolute_error_eur",
                            "mae_log_price",
                            "rmse_log_price",
                            "r2_log_price",
                            "median_absolute_percentage_error_pct",
                            "symmetric_mean_absolute_percentage_error_pct",
                            "weighted_absolute_percentage_error_pct",
                            "interval_coverage_pct",
                            "mean_interval_width_eur",
                            "median_interval_width_eur",
                            "mean_relative_interval_width_pct",
                            "median_relative_interval_width_pct",
                        )
                    }
                )
            rows.append(record)
    return pd.DataFrame(rows)


def _factorize_groups_for_metrics(groups: Sequence[object]) -> np.ndarray:
    """Treat missing identity values as independent singleton evaluation groups."""
    values = pd.Series(list(groups), dtype="object")
    codes, uniques = pd.factorize(values, sort=False)
    missing = values.isna().to_numpy()
    if missing.any():
        codes[missing] = np.arange(len(uniques), len(uniques) + int(missing.sum()))
    return codes.astype(np.int64, copy=False)
