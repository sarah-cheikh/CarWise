"""Grouped train / conformal-calibration / test splitting for CarWise.

Methodological notes on `listing_group_id` / `normalized_listing_group_id`:
1. Grouped splitting prevents known listing groups from crossing train/cal/test splits,
   but group membership does NOT establish physical vehicle identity (exact-key grouping
   can merge distinct fleet/demo vehicles with identical specs).
2. Listings of the same physical vehicle with small mileage rounding, price edits, or
   missing key fields may remain in separate groups, so residual cross-site similarity
   can remain.
3. Missing group IDs are never grouped together: each missing entry receives a unique
   temporary singleton identifier during splitting and overlap verification.
4. Near-duplicates are never deleted; grouping is used solely for split isolation.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupShuffleSplit


def _resolve_group_ids_with_singletons(series: pd.Series) -> np.ndarray:
    """Return group IDs where each missing value gets a unique temporary singleton ID."""
    if not series.isna().any():
        return series.to_numpy()
    codes, _ = pd.factorize(series, sort=True, use_na_sentinel=True)
    na_mask = codes == -1
    max_code = int(codes.max())
    n_na = int(na_mask.sum())
    codes[na_mask] = np.arange(max_code + 1, max_code + 1 + n_na, dtype=codes.dtype)
    return codes


def _effective_group_set(series: pd.Series, split_name: str) -> set[object]:
    """Build a set of group tokens treating each missing value as a unique singleton."""
    non_null = {("group", val) for val in series.dropna().tolist()}
    n_missing = int(series.isna().sum())
    missing = {("missing_singleton", split_name, i) for i in range(n_missing)}
    return non_null | missing


def assert_no_group_overlap(
    train_df: pd.DataFrame,
    cal_df: pd.DataFrame,
    test_df: pd.DataFrame,
    group_col: str = "listing_group_id",
) -> None:
    """Assert zero shared group IDs across train, calibration, and test splits."""
    g_train = _effective_group_set(train_df[group_col], "train")
    g_cal = _effective_group_set(cal_df[group_col], "cal")
    g_test = _effective_group_set(test_df[group_col], "test")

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

    groups = _resolve_group_ids_with_singletons(df[group_col])
    gss_outer = GroupShuffleSplit(
        n_splits=1, train_size=train_size, random_state=random_state
    )
    train_idx, holdout_idx = next(gss_outer.split(df, groups=groups))

    holdout_df = df.iloc[holdout_idx]
    holdout_groups = groups[holdout_idx]
    cal_share_of_holdout = cal_size / (cal_size + test_size)
    gss_inner = GroupShuffleSplit(
        n_splits=1, train_size=cal_share_of_holdout, random_state=random_state
    )
    cal_rel_idx, test_rel_idx = next(
        gss_inner.split(holdout_df, groups=holdout_groups)
    )

    train_df = df.iloc[train_idx].copy()
    cal_df = holdout_df.iloc[cal_rel_idx].copy()
    test_df = holdout_df.iloc[test_rel_idx].copy()

    assert_no_group_overlap(train_df, cal_df, test_df, group_col=group_col)
    return train_df, cal_df, test_df
