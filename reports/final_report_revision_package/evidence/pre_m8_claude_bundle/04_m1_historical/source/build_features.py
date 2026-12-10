"""Shared, leakage-safe feature builder for CarWise training and user-input inference."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Mapping, Sequence

import numpy as np
import pandas as pd

from src.data.clean_and_normalize import clean_and_normalize
from src.data.schema import (
    CORE_CATEGORICAL_FEATURES,
    CORE_NUMERIC_FEATURES,
    IDENTIFIER_COLS,
    LEAKAGE_COLS,
    METADATA_COLS,
    TARGET_COL,
    TIMESTAMP_COLS,
)

MISSING_CATEGORY: str = "Missing"
RARE_MODEL_BUCKET: str = "rare_model"

FORBIDDEN_FEATURE_COLS: frozenset[str] = frozenset(
    set(LEAKAGE_COLS) | set(IDENTIFIER_COLS) | set(METADATA_COLS) | set(TIMESTAMP_COLS) | {TARGET_COL, "log_price"}
)


@dataclass
class CarWiseFeatureBuilder:
    """Fit-on-train-only feature transformer shared across modelling and serving.

    - Excludes `price_evaluation` and `previous_price_eur` unconditionally.
    - Excludes `source_site` from the primary production model (`include_source_site=False`),
      supporting a separate ablation when `include_source_site=True`.
    - Keeps `drive_type` available as an optional candidate feature (`include_drive_type=True`)
      while defaulting to `False` for D2 where it is 100% missing.
    - Applies identical normalization and feature derivation to new user inputs via
      `transform_user_input()`.
    """

    include_source_site: bool = False
    include_drive_type: bool = False
    imputation: Literal["native", "group_median"] = "native"
    min_model_freq: int = 50
    extra_categorical_features: tuple[str, ...] = ()

    numeric_features_: list[str] = field(init=False, default_factory=list)
    categorical_features_: list[str] = field(init=False, default_factory=list)
    frequent_make_models_: set[tuple[str, str]] = field(init=False, default_factory=set)
    hp_medians_mmf_: dict[tuple[str, str, str], float] = field(init=False, default_factory=dict)
    hp_medians_mf_: dict[tuple[str, str], float] = field(init=False, default_factory=dict)
    hp_medians_m_: dict[str, float] = field(init=False, default_factory=dict)
    hp_global_median_: float = field(init=False, default=np.nan)
    km_medians_year_: dict[float, float] = field(init=False, default_factory=dict)
    km_global_median_: float = field(init=False, default=np.nan)
    age_global_median_: float = field(init=False, default=np.nan)
    is_fitted_: bool = field(init=False, default=False)

    def _validate_feature_config(self) -> tuple[list[str], list[str]]:
        forbidden_requested = FORBIDDEN_FEATURE_COLS & set(self.extra_categorical_features)
        if forbidden_requested:
            raise ValueError(
                f"Forbidden leakage/identifier columns requested: {sorted(forbidden_requested)}"
            )

        num_cols = list(CORE_NUMERIC_FEATURES)
        cat_cols = list(CORE_CATEGORICAL_FEATURES)
        if self.include_drive_type:
            cat_cols.append("drive_type")
        if self.include_source_site:
            cat_cols.append("source_site")
        for col in self.extra_categorical_features:
            if col not in cat_cols:
                cat_cols.append(col)
        return num_cols, cat_cols

    def _prepare_clean_frame(self, df: pd.DataFrame) -> pd.DataFrame:
        # Skip group assignment during feature construction so single-row user inputs
        # without price_eur work seamlessly and group metadata never leaks into X.
        return clean_and_normalize(df, compute_normalized_groups=False, add_flags=False)

    def _encode_missing_categories(self, df: pd.DataFrame, cat_cols: Sequence[str]) -> pd.DataFrame:
        out = pd.DataFrame(index=df.index)
        for col in cat_cols:
            if col in df.columns:
                s = df[col].astype("string").str.strip()
                out[col] = s.mask(s.isna() | s.eq(""), MISSING_CATEGORY).astype("string")
            else:
                out[col] = pd.Series(MISSING_CATEGORY, index=df.index, dtype="string")
        return out

    def fit(self, df_train: pd.DataFrame) -> "CarWiseFeatureBuilder":
        """Learn rare-model vocabulary and training-fold imputation statistics."""
        num_cols, cat_cols = self._validate_feature_config()
        cleaned = self._prepare_clean_frame(df_train)
        cats = self._encode_missing_categories(cleaned, cat_cols)

        # Learn frequent (make_clean, model_clean) pairs strictly from training rows.
        pair_counts = (
            cats.assign(_one=1)
            .groupby(["make_clean", "model_clean"], observed=True)["_one"]
            .sum()
        )
        valid_pairs = pair_counts[pair_counts >= self.min_model_freq].index
        self.frequent_make_models_ = {
            (str(mk), str(md))
            for mk, md in valid_pairs
            if mk != MISSING_CATEGORY and md != MISSING_CATEGORY
        }

        # Learn hierarchical group medians for power_hp and mileage_km on training fold.
        hp = pd.to_numeric(cleaned.get("power_hp", np.nan), errors="coerce")
        km = pd.to_numeric(cleaned.get("mileage_km", np.nan), errors="coerce")
        age = pd.to_numeric(cleaned.get("vehicle_age", np.nan), errors="coerce")
        reg_yr = pd.to_numeric(cleaned.get("reg_year", np.nan), errors="coerce")

        self.hp_global_median_ = float(hp.median()) if hp.notna().any() else 0.0
        self.km_global_median_ = float(km.median()) if km.notna().any() else 0.0
        self.age_global_median_ = float(age.median()) if age.notna().any() else 0.0

        tmp_hp = pd.DataFrame(
            {
                "make_clean": cats["make_clean"],
                "model_clean": cats["model_clean"],
                "fuel_std": cats["fuel_std"],
                "hp": hp,
            }
        ).dropna(subset=["hp"])

        if not tmp_hp.empty:
            self.hp_medians_mmf_ = {
                (str(k[0]), str(k[1]), str(k[2])): float(v)
                for k, v in tmp_hp.groupby(["make_clean", "model_clean", "fuel_std"])["hp"].median().items()
            }
            self.hp_medians_mf_ = {
                (str(k[0]), str(k[1])): float(v)
                for k, v in tmp_hp.groupby(["make_clean", "fuel_std"])["hp"].median().items()
            }
            self.hp_medians_m_ = {
                str(k): float(v)
                for k, v in tmp_hp.groupby("make_clean")["hp"].median().items()
            }
        else:
            self.hp_medians_mmf_ = {}
            self.hp_medians_mf_ = {}
            self.hp_medians_m_ = {}

        tmp_km = pd.DataFrame({"reg_year": reg_yr, "km": km}).dropna(subset=["reg_year", "km"])
        self.km_medians_year_ = (
            {float(k): float(v) for k, v in tmp_km.groupby("reg_year")["km"].median().items()}
            if not tmp_km.empty
            else {}
        )

        self.numeric_features_ = num_cols
        self.categorical_features_ = cat_cols
        self.is_fitted_ = True
        return self

    def _apply_rare_model_bucket(self, cats: pd.DataFrame) -> pd.Series:
        mk = cats["make_clean"].astype(str)
        md = cats["model_clean"].astype(str)
        keep_mask = [
            (a == MISSING_CATEGORY and b == MISSING_CATEGORY)
            or b == MISSING_CATEGORY
            or (a, b) in self.frequent_make_models_
            for a, b in zip(mk, md)
        ]
        return cats["model_clean"].where(keep_mask, RARE_MODEL_BUCKET).astype("string")

    def _impute_power_hp(self, hp: pd.Series, cats: pd.DataFrame) -> pd.Series:
        missing = hp.isna()
        if not missing.any():
            return hp
        out = hp.copy()
        idx_missing = out.index[missing]
        fills = []
        for mk, md, fl in zip(
            cats.loc[idx_missing, "make_clean"].astype(str),
            cats.loc[idx_missing, "model_clean"].astype(str),
            cats.loc[idx_missing, "fuel_std"].astype(str),
        ):
            val = self.hp_medians_mmf_.get((mk, md, fl))
            if val is None:
                val = self.hp_medians_mf_.get((mk, fl))
            if val is None:
                val = self.hp_medians_m_.get(mk)
            if val is None:
                val = self.hp_global_median_
            fills.append(val)
        out.loc[idx_missing] = fills
        return out

    def _impute_mileage_km(self, km: pd.Series, reg_year: pd.Series) -> pd.Series:
        missing = km.isna()
        if not missing.any():
            return km
        out = km.copy()
        idx_missing = out.index[missing]
        fills = [
            self.km_medians_year_.get(float(yr), self.km_global_median_)
            if pd.notna(yr)
            else self.km_global_median_
            for yr in reg_year.loc[idx_missing]
        ]
        out.loc[idx_missing] = fills
        return out

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        """Transform a DataFrame into the model-ready feature matrix without leakage."""
        if not self.is_fitted_:
            raise RuntimeError("CarWiseFeatureBuilder must be fitted before calling transform().")

        cleaned = self._prepare_clean_frame(df)
        cats = self._encode_missing_categories(cleaned, self.categorical_features_)
        # Apply rare-model bucketing after using raw clean model for hp lookup.
        cats_with_rare = cats.copy()
        cats_with_rare["model_clean"] = self._apply_rare_model_bucket(cats)

        num_df = pd.DataFrame(index=cleaned.index)
        for col in self.numeric_features_:
            if col in cleaned.columns:
                num_df[col] = pd.to_numeric(cleaned[col], errors="coerce").astype("float64")
            else:
                num_df[col] = np.nan

        if self.imputation == "group_median":
            reg_yr = (
                pd.to_numeric(cleaned["reg_year"], errors="coerce")
                if "reg_year" in cleaned.columns
                else pd.Series(np.nan, index=cleaned.index)
            )
            num_df["power_hp"] = self._impute_power_hp(num_df["power_hp"], cats)
            num_df["mileage_km"] = self._impute_mileage_km(num_df["mileage_km"], reg_yr)
            num_df["vehicle_age"] = num_df["vehicle_age"].fillna(self.age_global_median_)

        features = pd.concat([num_df[self.numeric_features_], cats_with_rare[self.categorical_features_]], axis=1)

        # Final safety guard: ensure no forbidden column ever enters X.
        leaked = FORBIDDEN_FEATURE_COLS & set(features.columns)
        if leaked:
            raise AssertionError(f"Leakage guard triggered; forbidden columns in X: {sorted(leaked)}")

        return features

    def fit_transform(self, df_train: pd.DataFrame) -> pd.DataFrame:
        """Fit on training data and return the transformed training feature matrix."""
        return self.fit(df_train).transform(df_train)

    def transform_target(self, df: pd.DataFrame) -> pd.Series:
        """Compute the log-transformed asking-price target `ln(price_eur)`."""
        if TARGET_COL not in df.columns:
            raise KeyError(f"Target column '{TARGET_COL}' not found in DataFrame.")
        price = pd.to_numeric(df[TARGET_COL], errors="coerce")
        if (price <= 0).any() or price.isna().any():
            raise ValueError("Target 'price_eur' must be strictly positive and non-missing.")
        return np.log(price).rename("log_price")

    def transform_user_input(
        self,
        user_input: Mapping[str, Any] | Sequence[Mapping[str, Any]] | pd.DataFrame,
    ) -> pd.DataFrame:
        """Transform one or more new user vehicle descriptions using the fitted pipeline."""
        if isinstance(user_input, pd.DataFrame):
            df_user = user_input.copy()
        elif isinstance(user_input, Mapping):
            df_user = pd.DataFrame([dict(user_input)])
        else:
            df_user = pd.DataFrame([dict(row) for row in user_input])

        return self.transform(df_user)
