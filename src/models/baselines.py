"""Baseline and candidate regression models for CarWise Module 1."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, RegressorMixin, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, SplineTransformer, StandardScaler, TargetEncoder
from sklearn.tree import DecisionTreeRegressor

from src.data.clean_and_normalize import EXOTIC_MAKES, normalize_make, normalize_model

# Legitimate hypercars / limited-production exotics among non-exotic makes that
# must be retained in the primary modelling population.
LEGITIMATE_HYPERCAR_MAKES: frozenset[str] = EXOTIC_MAKES | {"angelelli automobili"}
LEGITIMATE_HYPERCAR_MODELS: frozenset[tuple[str, str]] = frozenset(
    {
        ("ford", "gt"),
        ("mercedes-benz", "amg one"),
        ("mercedes-benz", "amg gt"),
        ("mercedes-benz", "g 63 amg"),
        ("mercedes-benz", "andere"),
    }
)


def identify_verified_feed_errors(df: pd.DataFrame) -> pd.Series:
    """Return a boolean mask of verified non-exotic extreme-price feed errors.

    Excludes mainstream 6-digit placeholder caps (`€999,999`) and non-exotic
    multi-million-euro scaling glitches (`> €1M`), while retaining legitimate
    exotic makes and hypercars.
    """
    make_ref = (
        df["make_clean"]
        if "make_clean" in df.columns
        else (normalize_make(df["make"]) if "make" in df.columns else pd.Series("", index=df.index))
    ).astype("string").str.lower().fillna("")
    model_ref = (
        df["model_clean"]
        if "model_clean" in df.columns
        else (normalize_model(df["model"]) if "model" in df.columns else pd.Series("", index=df.index))
    ).astype("string").str.lower().fillna("")

    is_exotic_make = make_ref.isin(LEGITIMATE_HYPERCAR_MAKES)
    is_hypercar_pair = pd.Series(
        [(mk, md) in LEGITIMATE_HYPERCAR_MODELS for mk, md in zip(make_ref, model_ref)],
        index=df.index,
        dtype=bool,
    )
    is_legit_hypercar = is_exotic_make | is_hypercar_pair

    if "flag_price_999999" in df.columns and "flag_price_gt_1m_non_exotic" in df.columns:
        flagged = df["flag_price_999999"].astype(bool) | df["flag_price_gt_1m_non_exotic"].astype(bool)
    else:
        price = pd.to_numeric(df["price_eur"], errors="coerce")
        flagged = (price == 999_999).fillna(False) | ((price > 1_000_000) & ~is_exotic_make).fillna(False)

    return (flagged & ~is_legit_hypercar).astype(bool)


class _Log1pClipTransformer(BaseEstimator, TransformerMixin):
    """Apply safe log1p transform to non-negative numeric columns for linear models."""

    def fit(self, X: np.ndarray | pd.DataFrame, y: object = None) -> "_Log1pClipTransformer":
        return self

    def transform(self, X: np.ndarray | pd.DataFrame) -> np.ndarray:
        arr = np.asarray(X, dtype=np.float64)
        return np.log1p(np.clip(arr, a_min=0.0, a_max=None))


@dataclass
class GroupMedianPriceRegressor(BaseEstimator, RegressorMixin):
    """Hierarchical group-median baseline in log_price space.

    Falls back from `(make_clean, model_clean, vehicle_age)` to
    `(make_clean, vehicle_age)`, then `make_clean`, then the global training median.
    """

    med_mma_: dict[tuple[str, str, float], float] = field(init=False, default_factory=dict)
    med_ma_: dict[tuple[str, float], float] = field(init=False, default_factory=dict)
    med_m_: dict[str, float] = field(init=False, default_factory=dict)
    global_median_: float = field(init=False, default=0.0)

    def fit(self, X: pd.DataFrame, y: pd.Series | np.ndarray) -> "GroupMedianPriceRegressor":
        y_arr = np.asarray(y, dtype=np.float64)
        age = pd.to_numeric(X["vehicle_age"], errors="coerce").round(0).fillna(-1.0)
        tmp = pd.DataFrame(
            {
                "mk": X["make_clean"].astype(str),
                "md": X["model_clean"].astype(str),
                "age": age,
                "y": y_arr,
            }
        )
        self.global_median_ = float(np.median(y_arr))
        self.med_mma_ = {
            (str(k[0]), str(k[1]), float(k[2])): float(v)
            for k, v in tmp.groupby(["mk", "md", "age"])["y"].median().items()
        }
        self.med_ma_ = {
            (str(k[0]), float(k[1])): float(v)
            for k, v in tmp.groupby(["mk", "age"])["y"].median().items()
        }
        self.med_m_ = {str(k): float(v) for k, v in tmp.groupby("mk")["y"].median().items()}
        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        age = pd.to_numeric(X["vehicle_age"], errors="coerce").round(0).fillna(-1.0)
        preds = np.empty(len(X), dtype=np.float64)
        for idx, (mk, md, ag) in enumerate(
            zip(X["make_clean"].astype(str), X["model_clean"].astype(str), age.to_numpy())
        ):
            val = self.med_mma_.get((mk, md, float(ag)))
            if val is None:
                val = self.med_ma_.get((mk, float(ag)))
            if val is None:
                val = self.med_m_.get(mk, self.global_median_)
            preds[idx] = val
        return preds


def _split_feature_types(
    numeric_cols: list[str], categorical_cols: list[str]
) -> tuple[list[str], list[str], list[str]]:
    high_card = [c for c in categorical_cols if c in ("make_clean", "model_clean")]
    low_card = [c for c in categorical_cols if c not in ("make_clean", "model_clean")]
    return numeric_cols, high_card, low_card


def build_ridge_pipeline(
    numeric_cols: list[str],
    categorical_cols: list[str],
    alpha: float = 10.0,
) -> Pipeline:
    """Build a regularized linear Ridge pipeline with splines on nonlinear numerics."""
    num_pipe = Pipeline(
        steps=[
            ("log1p", _Log1pClipTransformer()),
            ("spline", SplineTransformer(n_knots=6, degree=3, include_bias=False)),
            ("scale", StandardScaler()),
        ]
    )
    pre = ColumnTransformer(
        transformers=[
            ("num", num_pipe, numeric_cols),
            (
                "cat",
                OneHotEncoder(handle_unknown="ignore", min_frequency=25, dtype=np.float64),
                categorical_cols,
            ),
        ],
        remainder="drop",
    )
    return Pipeline(steps=[("pre", pre), ("model", Ridge(alpha=alpha))])


def build_decision_tree_pipeline(
    numeric_cols: list[str],
    categorical_cols: list[str],
    random_state: int = 42,
    max_depth: int = 18,
    min_samples_leaf: int = 25,
) -> Pipeline:
    """Build a regularized DecisionTreeRegressor pipeline."""
    _, high_card, low_card = _split_feature_types(numeric_cols, categorical_cols)
    transformers = [("num", "passthrough", numeric_cols)]
    if high_card:
        transformers.append(
            (
                "high_cat",
                TargetEncoder(target_type="continuous", smooth="auto", cv=5, random_state=random_state),
                high_card,
            )
        )
    if low_card:
        transformers.append(
            (
                "low_cat",
                OrdinalEncoder(
                    handle_unknown="use_encoded_value",
                    unknown_value=-1,
                    encoded_missing_value=-2,
                ),
                low_card,
            )
        )
    pre = ColumnTransformer(transformers=transformers, remainder="drop")
    return Pipeline(
        steps=[
            ("pre", pre),
            (
                "model",
                DecisionTreeRegressor(
                    max_depth=max_depth,
                    min_samples_leaf=min_samples_leaf,
                    random_state=random_state,
                ),
            ),
        ]
    )


def build_random_forest_pipeline(
    numeric_cols: list[str],
    categorical_cols: list[str],
    random_state: int = 42,
    n_estimators: int = 40,
    max_depth: int = 18,
    min_samples_leaf: int = 20,
    max_samples: float | None = 0.25,
) -> Pipeline:
    """Build a memory-bounded RandomForestRegressor pipeline."""
    _, high_card, low_card = _split_feature_types(numeric_cols, categorical_cols)
    transformers = [("num", "passthrough", numeric_cols)]
    if high_card:
        transformers.append(
            (
                "high_cat",
                TargetEncoder(target_type="continuous", smooth="auto", cv=5, random_state=random_state),
                high_card,
            )
        )
    if low_card:
        transformers.append(
            (
                "low_cat",
                OrdinalEncoder(
                    handle_unknown="use_encoded_value",
                    unknown_value=-1,
                    encoded_missing_value=-2,
                ),
                low_card,
            )
        )
    pre = ColumnTransformer(transformers=transformers, remainder="drop")
    return Pipeline(
        steps=[
            ("pre", pre),
            (
                "model",
                RandomForestRegressor(
                    n_estimators=n_estimators,
                    max_depth=max_depth,
                    min_samples_leaf=min_samples_leaf,
                    max_samples=max_samples,
                    n_jobs=-1,
                    random_state=random_state,
                ),
            ),
        ]
    )


def build_hgbr_pipeline(
    numeric_cols: list[str],
    categorical_cols: list[str],
    random_state: int = 42,
    max_iter: int = 300,
    max_leaf_nodes: int = 127,
    min_samples_leaf: int = 30,
    learning_rate: float = 0.08,
) -> Pipeline:
    """Build the primary HistGradientBoostingRegressor pipeline.

    Uses out-of-fold TargetEncoder for high-cardinality `make_clean` / `model_clean`
    (respecting HGBR's 255-category limit) and native categorical + NaN handling
    for low-cardinality categoricals and numericals.
    """
    _, high_card, low_card = _split_feature_types(numeric_cols, categorical_cols)
    transformers = [("num", "passthrough", numeric_cols)]
    n_non_native = len(numeric_cols)
    if high_card:
        transformers.append(
            (
                "high_cat",
                TargetEncoder(target_type="continuous", smooth="auto", cv=5, random_state=random_state),
                high_card,
            )
        )
        n_non_native += len(high_card)
    if low_card:
        transformers.append(
            (
                "low_cat",
                OrdinalEncoder(
                    handle_unknown="use_encoded_value",
                    unknown_value=-1,
                    encoded_missing_value=-2,
                ),
                low_card,
            )
        )

    cat_mask = [False] * n_non_native + [True] * len(low_card)
    pre = ColumnTransformer(transformers=transformers, remainder="drop")
    model = HistGradientBoostingRegressor(
        max_iter=max_iter,
        max_leaf_nodes=max_leaf_nodes,
        min_samples_leaf=min_samples_leaf,
        learning_rate=learning_rate,
        categorical_features=cat_mask if low_card else None,
        random_state=random_state,
    )
    return Pipeline(steps=[("pre", pre), ("model", model)])
