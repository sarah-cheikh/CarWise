"""Grouped train / conformal-calibration / test splitting for CarWise.

Limitations of `listing_group_id` / `normalized_listing_group_id`:
1. Exact-key grouping on `(make, model, reg_year, mileage_km, price_eur)` can group
   distinct physical vehicles that share identical specifications (e.g. dealer fleet
   or new/demo stock). Keeping them in the same split is conservative and prevents leakage,
   but group membership must NOT be interpreted as proof of identical physical cars.
2. Listings of the same vehicle across sites with small mileage rounding, price edits,
   or missing key fields are not merged into the same group, so residual cross-site
   similarity can remain.
3. Near-duplicates are never deleted; grouping is used solely for split isolation.
"""

from __future__ import annotations

import pandas as pd
from sklearn.model_selection import GroupShuffleSplit


def assert_no_group_overlap(
    train_df: pd.DataFrame,
    cal_df: pd.DataFrame,
    test_df: pd.DataFrame,
    group_col: str = "listing_group_id",
) -> None:
    """Assert zero shared group IDs across train, calibration, and test splits."""
    g_train = set(train_df[group_col].dropna().tolist())
    g_cal = set(cal_df[group_col].dropna().tolist())
    g_test = set(test_df[group_col].dropna().tolist())

    if g_train & g_cal:
        raise AssertionError(f"Group overlap between train and calibration: {len(g_train & g_cal)}")
    if g_train & g_test:
        raise AssertionError(f"Group overlap between train and test: {len(g_train & g_test)}")
    if g_cal & g_test:
        raise AssertionError(f"Group overlap between calibration and test: {len(g_cal & g_test)}")


def grouped_train_cal_test_split(
    df: pd.DataFrame,
    group_col: str = "listing_group_id",
    train_size: float = 0.70,
    cal_size: float = 0.15,
    test_size: float = 0.15,
    random_state: int = 42,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Split a dataset into non-overlapping grouped train, calibration, and test sets."""
    total = train_size + cal_size + test_size
    if abs(total - 1.0) > 1e-6:
        raise ValueError(f"Split proportions must sum to 1.0, got {total:.4f}")
    if min(train_size, cal_size, test_size) <= 0:
        raise ValueError("All split proportions must be positive.")
    if group_col not in df.columns:
        raise KeyError(f"Grouping column '{group_col}' not found in DataFrame.")
    if df[group_col].isna().any():
        raise ValueError(f"Grouping column '{group_col}' contains missing values.")

    groups = df[group_col].to_numpy()
    gss_outer = GroupShuffleSplit(
        n_splits=1, train_size=train_size, random_state=random_state
    )
    train_idx, holdout_idx = next(gss_outer.split(df, groups=groups))

    holdout_df = df.iloc[holdout_idx]
    cal_share_of_holdout = cal_size / (cal_size + test_size)
    gss_inner = GroupShuffleSplit(
        n_splits=1, train_size=cal_share_of_holdout, random_state=random_state
    )
    cal_rel_idx, test_rel_idx = next(
        gss_inner.split(holdout_df, groups=holdout_df[group_col].to_numpy())
    )

    train_df = df.iloc[train_idx].copy()
    cal_df = holdout_df.iloc[cal_rel_idx].copy()
    test_df = holdout_df.iloc[test_rel_idx].copy()

    assert_no_group_overlap(train_df, cal_df, test_df, group_col=group_col)
    return train_df, cal_df, test_df
