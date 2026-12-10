"""Frozen, development-only Module 1 Stage 2B grouped-CV benchmark.

This runner is intentionally separate from production training and inference.
It does not write to the frozen manifests or production model artifact.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import time
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesRegressor, HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.preprocessing import OrdinalEncoder

from src.data.clean_and_normalize import clean_and_normalize
from src.data.schema import CORE_CATEGORICAL_FEATURES, CORE_NUMERIC_FEATURES, TARGET_COL
from src.evaluation.experiment_manifest import (
    capture_run_metadata,
    create_experiment_manifest,
    sha256_file,
    validate_experiment_manifest,
)
from src.evaluation.metrics import (
    build_standard_segment_frame,
    compute_standardized_metrics,
    evaluate_standardized_segments,
)
from src.evaluation.splits import (
    _assignment_digest,
    grouped_fold_assignments,
)
from src.features.build_features import CarWiseFeatureBuilder
from src.models.baselines import build_hgbr_pipeline, identify_verified_feed_errors
from src.models.group_aware_target_encoder import GroupAwareTargetEncoder


PROJECT_ROOT = Path(__file__).resolve().parents[2]
FROZEN_ID = "module1-dev-groupcv-seed42-v2"
FROZEN_DIR = Path("reports/experiments") / FROZEN_ID
FROZEN_MANIFEST_PATH = FROZEN_DIR / "manifest.json"
FROZEN_SPLIT_PATH = FROZEN_DIR / "split_manifest.json"
DATASET_RELATIVE_PATH = Path("data/processed/d2_cleaned.parquet")
GROUP_COLUMN = "normalized_listing_group_id"
ROW_WISE = "production_rowwise_target_encoder"
GROUP_AWARE = "group_aware_target_encoder"
RANDOM_FOREST = "random_forest_production_preprocessing"
EXTRA_TREES = "extra_trees_production_preprocessing"
SUPPORTED_CANDIDATES = (ROW_WISE, GROUP_AWARE, RANDOM_FOREST, EXTRA_TREES)
DEFAULT_CANDIDATES = (ROW_WISE, GROUP_AWARE)
FEATURE_SCHEMA = [
    *CORE_NUMERIC_FEATURES,
    *CORE_CATEGORICAL_FEATURES,
]
HIGH_CARDINALITY = ("make_clean", "model_clean")
LOW_CARDINALITY = tuple(column for column in CORE_CATEGORICAL_FEATURES if column not in HIGH_CARDINALITY)
EXPECTED_HISTORICAL_FILTERED = {"train": 1_402_648, "calibration": 300_241, "test": 300_663}
EXPECTED_DEVELOPMENT_ROWS = 1_191_679
EXPECTED_DEVELOPMENT_GROUPS = 975_463
EXPECTED_SENSITIVITY_ROWS = 300_718
EXPECTED_SENSITIVITY_GROUPS = 245_936
EXPECTED_SENSITIVITY_OVERLAP_GROUPS = 172_205
EXPECTED_REMOVED_ROWS = 210_969
EXPECTED_EXCLUSIONS = {
    "historical_calibration_seed42",
    "historical_test_seed42",
    "sensitivity_test_seed20261207",
}


@dataclass(frozen=True)
class FrozenDevelopment:
    frame: pd.DataFrame
    assignments: np.ndarray
    manifest: dict[str, Any]
    split_manifest: dict[str, Any]
    manifest_sha256: str
    split_manifest_sha256: str
    dataset_sha256: str


def validate_manifest_pair(manifest: Mapping[str, Any], split: Mapping[str, Any]) -> None:
    """Validate that inputs are the reviewed v2 development-only manifests."""
    validate_experiment_manifest(manifest)
    if manifest.get("experiment_id") != FROZEN_ID:
        raise ValueError(f"only frozen manifest {FROZEN_ID!r} is permitted")
    if split.get("split_id") != FROZEN_ID:
        raise ValueError(f"only frozen split {FROZEN_ID!r} is permitted")
    if split.get("partition_role") != "development_train" or split.get("development_only") is not True:
        raise ValueError("split must be explicitly development-only")
    if split.get("creates_final_test") is not False:
        raise ValueError("Stage 2B split must not create a final test partition")
    if split.get("n_splits") != 5 or split.get("random_state") != 42:
        raise ValueError("frozen v2 split must use five folds and seed 42")
    if manifest.get("experiment_config", {}).get("split_configuration", {}).get("split_manifest") != FROZEN_SPLIT_PATH.as_posix():
        raise ValueError("experiment manifest must reference the v2 split manifest")
    config = manifest["experiment_config"].get("split_configuration", {})
    if config.get("development_cv_folds") != 5 or config.get("development_cv_seed") != 42:
        raise ValueError("experiment manifest fold configuration does not match v2")
    if config.get("selection_role") != "development_only" or config.get("final_test_created") is not False:
        raise ValueError("experiment manifest has an invalid selection/test role")

    refs = manifest["experiment_config"].get("dataset_references", [])
    split_data = split.get("dataset", {})
    if len(refs) != 1 or refs[0].get("path") != DATASET_RELATIVE_PATH.as_posix():
        raise ValueError("v2 must reference only the frozen cleaned D2 dataset")
    if split_data.get("path") != DATASET_RELATIVE_PATH.as_posix():
        raise ValueError("split manifest references an unexpected dataset path")
    if refs[0].get("sha256") != split_data.get("sha256"):
        raise ValueError("experiment and split manifests disagree on dataset checksum")
    if refs[0].get("size_bytes", 0) <= 0:
        raise ValueError("dataset reference is missing a valid size")
    if split.get("row_count") != EXPECTED_DEVELOPMENT_ROWS or split.get("group_count") != EXPECTED_DEVELOPMENT_GROUPS:
        raise ValueError("v2 development row/group counts do not match the reviewed population")
    reconstruction = split.get("partition_reconstruction", {})
    if set(reconstruction.get("excluded_partitions", [])) != EXPECTED_EXCLUSIONS:
        raise ValueError("v2 does not declare all required excluded partitions")
    if reconstruction.get("historical_filtered_row_counts") != EXPECTED_HISTORICAL_FILTERED:
        raise ValueError("v2 historical partition counts do not match the reviewed counts")
    if reconstruction.get("sensitivity_filtered_test_rows") != EXPECTED_SENSITIVITY_ROWS:
        raise ValueError("v2 sensitivity test row count does not match the reviewed count")
    if reconstruction.get("sensitivity_test_group_count") != EXPECTED_SENSITIVITY_GROUPS:
        raise ValueError("v2 sensitivity group count does not match the reviewed count")
    if reconstruction.get("sensitivity_test_groups_removed_from_historical_train") != EXPECTED_SENSITIVITY_OVERLAP_GROUPS:
        raise ValueError("v2 sensitivity exclusion group count does not match the reviewed count")
    if reconstruction.get("development_rows_removed_for_sensitivity_test_exclusion") != EXPECTED_REMOVED_ROWS:
        raise ValueError("v2 sensitivity exclusion row count does not match the reviewed count")
    if split.get("fold_assignment_sha256") is None or len(split["fold_assignment_sha256"]) != 64:
        raise ValueError("split manifest must contain the assignment checksum")
    if not split.get("folds") or len(split["folds"]) != 5:
        raise ValueError("split manifest must declare five fold summaries")


def load_frozen_development(root: str | Path = PROJECT_ROOT) -> FrozenDevelopment:
    """Load v2, verify the pinned data, reconstruct exclusions and folds, and fail closed."""
    root = Path(root).resolve()
    manifest_path = root / FROZEN_MANIFEST_PATH
    split_path = root / FROZEN_SPLIT_PATH
    data_path = root / DATASET_RELATIVE_PATH
    if not manifest_path.is_file() or not split_path.is_file():
        raise FileNotFoundError("the frozen Stage 2A v2 manifest pair is incomplete")
    if not data_path.is_file():
        raise FileNotFoundError(f"frozen dataset is missing: {data_path}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    split = json.loads(split_path.read_text(encoding="utf-8"))
    validate_manifest_pair(manifest, split)
    dataset_ref = manifest["experiment_config"]["dataset_references"][0]
    if data_path.stat().st_size != dataset_ref["size_bytes"]:
        raise ValueError("frozen dataset size does not match v2 manifest")
    dataset_hash = sha256_file(data_path)
    if dataset_hash != dataset_ref["sha256"]:
        raise ValueError("frozen dataset checksum does not match v2 manifest")

    source = pd.read_parquet(data_path)
    frame = clean_and_normalize(source, compute_normalized_groups=True, add_flags=True)
    del source
    frame["is_verified_feed_error"] = identify_verified_feed_errors(frame)
    train_positions, calibration_positions, test_positions = _historical_partition_indices(frame, seed=42)
    error_rows = frame["is_verified_feed_error"].to_numpy(dtype=bool)
    filtered_train_positions = train_positions[~error_rows[train_positions]]
    filtered_calibration_count = int((~error_rows[calibration_positions]).sum())
    filtered_test_count = int((~error_rows[test_positions]).sum())
    if {
        "train": len(filtered_train_positions),
        "calibration": filtered_calibration_count,
        "test": filtered_test_count,
    } != EXPECTED_HISTORICAL_FILTERED:
        raise ValueError("historical filtered partition counts differ from the frozen v2 contract")

    _, _, sensitivity_positions = _historical_partition_indices(frame, seed=20261207)
    filtered_sensitivity_positions = sensitivity_positions[~error_rows[sensitivity_positions]]
    all_groups = frame[GROUP_COLUMN].to_numpy()
    sensitivity_group_values = pd.unique(all_groups[filtered_sensitivity_positions])
    historical_development_group_values = pd.unique(all_groups[filtered_train_positions])
    removed_group_count = int(np.intersect1d(sensitivity_group_values, historical_development_group_values).size)
    development_positions = filtered_train_positions[
        ~np.isin(all_groups[filtered_train_positions], sensitivity_group_values)
    ]
    removed_rows = len(filtered_train_positions) - len(development_positions)

    if len(filtered_sensitivity_positions) != EXPECTED_SENSITIVITY_ROWS:
        raise ValueError("reconstructed sensitivity test row count differs from v2")
    if len(sensitivity_group_values) != EXPECTED_SENSITIVITY_GROUPS:
        raise ValueError("reconstructed sensitivity test group count differs from v2")
    if removed_group_count != EXPECTED_SENSITIVITY_OVERLAP_GROUPS or removed_rows != EXPECTED_REMOVED_ROWS:
        raise ValueError("sensitivity-test exclusion does not match frozen v2 counts")
    development = frame.iloc[development_positions]
    del frame
    if len(development) != EXPECTED_DEVELOPMENT_ROWS or development[GROUP_COLUMN].nunique() != EXPECTED_DEVELOPMENT_GROUPS:
        raise ValueError("reconstructed development population differs from frozen v2")
    if np.intersect1d(development_positions, calibration_positions).size:
        raise AssertionError("historical calibration rows leaked into development")
    if np.intersect1d(development_positions, test_positions).size:
        raise AssertionError("historical test rows leaked into development")
    if np.intersect1d(
        pd.unique(development[GROUP_COLUMN].to_numpy()), sensitivity_group_values
    ).size:
        raise AssertionError("sensitivity-test groups leaked into development")
    del all_groups, error_rows, train_positions, calibration_positions, test_positions
    del filtered_train_positions, filtered_sensitivity_positions, development_positions
    del sensitivity_group_values, historical_development_group_values

    assignments = grouped_fold_assignments(
        development[GROUP_COLUMN].to_numpy(), n_splits=5, random_state=42
    )
    if _assignment_digest(assignments) != split["fold_assignment_sha256"]:
        raise ValueError("reconstructed fold assignment digest differs from frozen v2")
    actual_summaries = _fold_summaries(assignments, development[GROUP_COLUMN].to_numpy())
    if actual_summaries != split["folds"]:
        raise ValueError("reconstructed fold row/group counts differ from frozen v2")
    _assert_group_isolation(assignments, development[GROUP_COLUMN].to_numpy())

    return FrozenDevelopment(
        frame=development,
        assignments=assignments,
        manifest=manifest,
        split_manifest=split,
        manifest_sha256=sha256_file(manifest_path),
        split_manifest_sha256=sha256_file(split_path),
        dataset_sha256=dataset_hash,
    )


def _historical_partition_indices(frame: pd.DataFrame, *, seed: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Reconstruct the production split using positions, avoiding three frame copies."""
    from sklearn.model_selection import GroupShuffleSplit
    from src.data.splits import _resolve_group_ids_with_singletons

    groups = _resolve_group_ids_with_singletons(frame[GROUP_COLUMN])
    outer = GroupShuffleSplit(n_splits=1, train_size=0.70, random_state=seed)
    train_positions, holdout_positions = next(outer.split(frame, groups=groups))
    holdout_groups = groups[holdout_positions]
    cal_share = 0.15 / (0.15 + 0.15)
    inner = GroupShuffleSplit(n_splits=1, train_size=cal_share, random_state=seed)
    cal_relative, test_relative = next(inner.split(np.empty(len(holdout_positions)), groups=holdout_groups))
    calibration_positions = holdout_positions[cal_relative]
    test_positions = holdout_positions[test_relative]
    partition_groups = [pd.unique(groups[positions]) for positions in (train_positions, calibration_positions, test_positions)]
    for left in range(len(partition_groups)):
        for right in range(left + 1, len(partition_groups)):
            if np.intersect1d(partition_groups[left], partition_groups[right]).size:
                raise AssertionError("historical split reconstruction produced overlapping groups")
    return train_positions, calibration_positions, test_positions


def _fold_summaries(assignments: np.ndarray, groups: Sequence[Any]) -> list[dict[str, int]]:
    group_series = pd.Series(list(groups), dtype="object")
    summaries = []
    for fold in range(5):
        validation = assignments == fold
        fit = ~validation
        summaries.append(
            {
                "fold": fold,
                "fit_rows": int(fit.sum()),
                "validation_rows": int(validation.sum()),
                "fit_groups": int(group_series.iloc[np.flatnonzero(fit)].nunique(dropna=False)),
                "validation_groups": int(group_series.iloc[np.flatnonzero(validation)].nunique(dropna=False)),
            }
        )
    return summaries


def _assert_group_isolation(assignments: np.ndarray, groups: Sequence[Any]) -> None:
    if len(assignments) != len(groups) or set(np.unique(assignments)) != set(range(5)):
        raise ValueError("fold assignments must cover every row with fold IDs 0 through 4")
    pairs = pd.DataFrame({"group": list(groups), "fold": assignments})
    if (pairs.groupby("group", dropna=False)["fold"].nunique() > 1).any():
        raise AssertionError("a group appears in more than one validation fold")
    for fold in range(5):
        fit_groups = set(pairs.loc[assignments != fold, "group"].tolist())
        validation_groups = set(pairs.loc[assignments == fold, "group"].tolist())
        if fit_groups & validation_groups:
            raise AssertionError(f"group overlap in outer fold {fold}")


def _validate_candidate_names(candidates: Sequence[str]) -> tuple[str, ...]:
    names = tuple(candidates)
    if not names or len(set(names)) != len(names) or set(names) - set(SUPPORTED_CANDIDATES):
        raise ValueError(f"candidates must be a non-empty subset of {SUPPORTED_CANDIDATES}")
    return names


def _production_params(estimator_params: Mapping[str, Any] | None = None) -> dict[str, Any]:
    params = {
        "random_state": 42,
        "max_iter": 300,
        "max_leaf_nodes": 127,
        "min_samples_leaf": 30,
        "learning_rate": 0.08,
    }
    overrides = dict(estimator_params or {})
    invalid = set(overrides) - set(params)
    if invalid:
        raise ValueError(f"unsupported estimator parameter overrides: {sorted(invalid)}")
    params.update(overrides)
    if params["random_state"] != 42:
        raise ValueError("Stage 2B estimator random_state is frozen at 42")
    return params


def _candidate_configurations(estimator_params: Mapping[str, Any] | None = None) -> dict[str, Any]:
    params = _production_params(estimator_params)
    return {
        ROW_WISE: {
            "feature_builder": {
                "include_source_site": False,
                "include_drive_type": False,
                "imputation": "native",
                "min_model_freq": 50,
            },
            "high_cardinality_encoder": {
                "class": "sklearn.preprocessing.TargetEncoder",
                "features": list(HIGH_CARDINALITY),
                "target_type": "continuous",
                "smooth": "auto",
                "cv": 5,
                "random_state": 42,
                "shuffle": "scikit-learn default for recorded package version",
            },
            "low_cardinality_encoder": {
                "class": "sklearn.preprocessing.OrdinalEncoder",
                "handle_unknown": "use_encoded_value",
                "unknown_value": -1,
                "encoded_missing_value": -2,
            },
            "estimator": {
                "class": "sklearn.ensemble.HistGradientBoostingRegressor",
                **params,
                "categorical_features": [False] * (len(CORE_NUMERIC_FEATURES) + len(HIGH_CARDINALITY))
                + [True] * len(LOW_CARDINALITY),
            },
        },
        GROUP_AWARE: {
            "feature_builder": {
                "include_source_site": False,
                "include_drive_type": False,
                "imputation": "native",
                "min_model_freq": 50,
            },
            "high_cardinality_encoder": {
                "class": "src.models.group_aware_target_encoder.GroupAwareTargetEncoder",
                "features": list(HIGH_CARDINALITY),
                "target_type": "continuous",
                "smooth": "auto",
                "inner_group_folds": 5,
                "random_state": 42,
                "inner_grouping_column": GROUP_COLUMN,
                "mapping_fit": "outer-training rows only",
            },
            "low_cardinality_encoder": {
                "class": "sklearn.preprocessing.OrdinalEncoder",
                "handle_unknown": "use_encoded_value",
                "unknown_value": -1,
                "encoded_missing_value": -2,
            },
            "estimator": {
                "class": "sklearn.ensemble.HistGradientBoostingRegressor",
                **params,
                "categorical_features": [False] * (len(CORE_NUMERIC_FEATURES) + len(HIGH_CARDINALITY))
                + [True] * len(LOW_CARDINALITY),
            },
        },
        RANDOM_FOREST: {
            "feature_builder": {
                "include_source_site": False,
                "include_drive_type": False,
                "imputation": "native",
                "min_model_freq": 50,
            },
            "preprocessing": "existing build_hgbr_pipeline ColumnTransformer; row-wise TargetEncoder and OrdinalEncoder",
            "categorical_semantics": "ordinal codes are treated as numeric ordered values by the forest",
            "estimator": {
                "class": "sklearn.ensemble.RandomForestRegressor",
                "n_estimators": 100,
                "max_leaf_nodes": 127,
                "min_samples_leaf": 30,
                "max_features": 1.0,
                "bootstrap": True,
                "n_jobs": 1,
                "random_state": 42,
                "criterion": "squared_error",
            },
        },
        EXTRA_TREES: {
            "feature_builder": {
                "include_source_site": False,
                "include_drive_type": False,
                "imputation": "native",
                "min_model_freq": 50,
            },
            "preprocessing": "existing build_hgbr_pipeline ColumnTransformer; row-wise TargetEncoder and OrdinalEncoder",
            "categorical_semantics": "ordinal codes are treated as numeric ordered values by the forest",
            "estimator": {
                "class": "sklearn.ensemble.ExtraTreesRegressor",
                "n_estimators": 100,
                "max_leaf_nodes": 127,
                "min_samples_leaf": 30,
                "max_features": 1.0,
                "bootstrap": False,
                "n_jobs": 1,
                "random_state": 42,
                "criterion": "squared_error",
            },
        },
    }


PROVENANCE_SOURCE_FILES = (
    "src/evaluation/module1_stage2b_runner.py",
    "src/evaluation/experiment_manifest.py",
    "src/evaluation/metrics.py",
    "src/evaluation/splits.py",
    "src/features/build_features.py",
    "src/models/baselines.py",
    "src/models/group_aware_target_encoder.py",
    "src/data/clean_and_normalize.py",
    "src/data/schema.py",
)


def _fit_predict_group_aware(
    X_train: pd.DataFrame,
    y_train: np.ndarray,
    train_groups: Sequence[Any],
    X_validation: pd.DataFrame,
    estimator_params: Mapping[str, Any],
) -> tuple[np.ndarray, HistGradientBoostingRegressor, dict[str, float]]:
    """Group-OOF encode high-cardinality fields and fit the same HGBR recipe."""
    encoder_started = time.perf_counter()
    high_encoder = GroupAwareTargetEncoder(n_splits=5, random_state=42)
    high_train = high_encoder.fit_transform(
        X_train.loc[:, HIGH_CARDINALITY], y_train, groups=train_groups
    )
    high_validation = high_encoder.transform(X_validation.loc[:, HIGH_CARDINALITY])
    low_encoder = OrdinalEncoder(
        handle_unknown="use_encoded_value", unknown_value=-1, encoded_missing_value=-2
    )
    low_train = low_encoder.fit_transform(X_train.loc[:, LOW_CARDINALITY])
    low_validation = low_encoder.transform(X_validation.loc[:, LOW_CARDINALITY])
    train_matrix = pd.concat(
        [X_train.loc[:, CORE_NUMERIC_FEATURES].astype("float64"), high_train,
         pd.DataFrame(low_train, index=X_train.index, columns=LOW_CARDINALITY)],
        axis=1,
    )
    validation_matrix = pd.concat(
        [X_validation.loc[:, CORE_NUMERIC_FEATURES].astype("float64"), high_validation,
         pd.DataFrame(low_validation, index=X_validation.index, columns=LOW_CARDINALITY)],
        axis=1,
    )
    cat_mask = [False] * (len(CORE_NUMERIC_FEATURES) + len(HIGH_CARDINALITY)) + [True] * len(LOW_CARDINALITY)
    encoding_seconds = time.perf_counter() - encoder_started

    estimator = HistGradientBoostingRegressor(
        **dict(estimator_params), categorical_features=cat_mask
    )
    fit_started = time.perf_counter()
    estimator.fit(train_matrix, y_train)
    fit_seconds = time.perf_counter() - fit_started
    prediction = np.asarray(estimator.predict(validation_matrix), dtype=float)
    return prediction, estimator, {
        "encoding_seconds": encoding_seconds,
        "estimator_fit_seconds": fit_seconds,
    }


def _fit_predict_row_wise(
    X_train: pd.DataFrame,
    y_train: np.ndarray,
    X_validation: pd.DataFrame,
    estimator_params: Mapping[str, Any],
) -> tuple[np.ndarray, Any, dict[str, float]]:
    """Fit the existing production pipeline on one outer training fold."""
    pipeline = build_hgbr_pipeline(
        list(CORE_NUMERIC_FEATURES), list(CORE_CATEGORICAL_FEATURES), **dict(estimator_params)
    )
    preprocessor = pipeline.named_steps["pre"]
    encoding_started = time.perf_counter()
    X_train_transformed = preprocessor.fit_transform(X_train, y_train)
    X_validation_transformed = preprocessor.transform(X_validation)
    encoding_seconds = time.perf_counter() - encoding_started
    fit_started = time.perf_counter()
    pipeline.named_steps["model"].fit(X_train_transformed, y_train)
    fit_seconds = time.perf_counter() - fit_started
    prediction = np.asarray(pipeline.named_steps["model"].predict(X_validation_transformed), dtype=float)
    return prediction, pipeline.named_steps["model"], {
        "encoding_seconds": encoding_seconds,
        "estimator_fit_seconds": fit_seconds,
    }


CLASSICAL_FOREST_PARAMS: dict[str, Any] = {
    "n_estimators": 100,
    "max_leaf_nodes": 127,
    "min_samples_leaf": 30,
    "max_features": 1.0,
    "n_jobs": 1,
    "random_state": 42,
    "criterion": "squared_error",
}


def _fit_predict_classical_forest(
    candidate: str,
    X_train: pd.DataFrame,
    y_train: np.ndarray,
    X_validation: pd.DataFrame,
) -> tuple[np.ndarray, Any, dict[str, float]]:
    """Reuse production preprocessing, replacing only its HistGBR estimator."""
    if candidate not in {RANDOM_FOREST, EXTRA_TREES}:
        raise ValueError(f"unsupported classical forest candidate: {candidate}")
    preprocessing_pipeline = build_hgbr_pipeline(
        list(CORE_NUMERIC_FEATURES), list(CORE_CATEGORICAL_FEATURES)
    )
    preprocessor = preprocessing_pipeline.named_steps["pre"]
    encoding_started = time.perf_counter()
    X_train_transformed = preprocessor.fit_transform(X_train, y_train)
    X_validation_transformed = preprocessor.transform(X_validation)
    encoding_seconds = time.perf_counter() - encoding_started

    forest_type = RandomForestRegressor if candidate == RANDOM_FOREST else ExtraTreesRegressor
    forest_params = dict(CLASSICAL_FOREST_PARAMS)
    if candidate == RANDOM_FOREST:
        forest_params["bootstrap"] = True
    else:
        forest_params["bootstrap"] = False
    estimator = forest_type(**forest_params)
    fit_started = time.perf_counter()
    estimator.fit(X_train_transformed, y_train)
    fit_seconds = time.perf_counter() - fit_started
    prediction = np.asarray(estimator.predict(X_validation_transformed), dtype=float)
    return prediction, estimator, {
        "encoding_seconds": encoding_seconds,
        "estimator_fit_seconds": fit_seconds,
    }


def _estimator_complexity(estimator: Any, n_features: int) -> dict[str, Any]:
    result: dict[str, Any] = {"n_features": int(n_features)}
    if hasattr(estimator, "n_iter_"):
        result["n_iter"] = int(estimator.n_iter_)
        return result
    trees = getattr(estimator, "estimators_", ())
    result.update(
        {
            "n_estimators": int(len(trees)),
            "total_tree_nodes": int(sum(tree.tree_.node_count for tree in trees)),
            "total_tree_leaves": int(sum(tree.tree_.n_leaves for tree in trees)),
            "max_tree_depth": int(max((tree.tree_.max_depth for tree in trees), default=0)),
        }
    )
    return result


def evaluate_development_population(
    frame: pd.DataFrame,
    assignments: Sequence[int],
    *,
    candidates: Sequence[str] = DEFAULT_CANDIDATES,
    estimator_params: Mapping[str, Any] | None = None,
    min_segment_rows: int = 500,
    min_segment_groups: int = 500,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Evaluate candidate recipes on preassigned outer folds; does no split creation."""
    candidates = _validate_candidate_names(candidates)
    params = _production_params(estimator_params)
    if not isinstance(frame, pd.DataFrame) or TARGET_COL not in frame or GROUP_COLUMN not in frame:
        raise ValueError(f"frame must contain {TARGET_COL!r} and {GROUP_COLUMN!r}")
    if len(frame) != len(assignments) or len(frame) == 0:
        raise ValueError("fold assignments must have one entry per development row")
    assignment_array = np.asarray(assignments, dtype=np.int64)
    groups = frame[GROUP_COLUMN].to_numpy()
    _assert_group_isolation(assignment_array, groups)

    n_rows = len(frame)
    n_predictions = n_rows * len(candidates)
    prediction_arrays = {
        "candidate": np.empty(n_predictions, dtype=object),
        "fold": np.empty(n_predictions, dtype=np.int64),
        "source_row_index": np.empty(n_predictions, dtype=frame.index.dtype),
        "group_id": np.empty(n_predictions, dtype=groups.dtype),
        "y_true_log": np.empty(n_predictions, dtype=np.float64),
        "y_pred_log": np.empty(n_predictions, dtype=np.float64),
        "y_true_eur": np.empty(n_predictions, dtype=np.float64),
        "y_pred_eur": np.empty(n_predictions, dtype=np.float64),
    }
    segment_parts: list[pd.DataFrame] = []
    fold_records: dict[str, list[dict[str, Any]]] = {name: [] for name in candidates}
    candidate_complexity: dict[str, dict[str, Any]] = {
        name: {
            "n_iter_by_fold": [],
            "n_estimators_by_fold": [],
            "total_tree_nodes_by_fold": [],
            "n_features": len(FEATURE_SCHEMA),
        }
        for name in candidates
    }
    shared_preprocessing_seconds = 0.0
    prediction_cursor = 0

    for fit_indices, validation_indices in grouped_cv_indices_from_assignments(assignment_array):
        train_frame = frame.iloc[fit_indices]
        validation_frame = frame.iloc[validation_indices]
        builder = CarWiseFeatureBuilder(
            include_source_site=False,
            include_drive_type=False,
            imputation="native",
            min_model_freq=50,
        )
        preprocessing_started = time.perf_counter()
        X_train = builder.fit_transform(train_frame)
        X_validation = builder.transform(validation_frame)
        y_train = builder.transform_target(train_frame).to_numpy(dtype=float)
        y_validation_log = builder.transform_target(validation_frame).to_numpy(dtype=float)
        preprocessing_seconds = time.perf_counter() - preprocessing_started
        shared_preprocessing_seconds += preprocessing_seconds
        if list(X_train.columns) != FEATURE_SCHEMA or list(X_validation.columns) != FEATURE_SCHEMA:
            raise AssertionError("fold feature schema differs from the frozen production schema")
        if set(X_train.columns) & {TARGET_COL, "asking_price_eur", "seller_asking_price_eur", GROUP_COLUMN}:
            raise AssertionError("target, seller ask, or group ID entered the model features")
        train_groups = train_frame[GROUP_COLUMN].to_numpy()
        y_validation_eur = np.exp(y_validation_log)
        if set(FEATURE_SCHEMA).issubset(validation_frame.columns):
            normalized_validation_metadata = validation_frame.loc[:, FEATURE_SCHEMA]
        else:
            normalized_validation_metadata = builder._prepare_clean_frame(validation_frame).loc[:, FEATURE_SCHEMA]
        segment_parts.append(
            build_standard_segment_frame(
                X_validation.loc[:, FEATURE_SCHEMA],
                y_validation_eur,
                missingness_metadata=normalized_validation_metadata,
            )
        )

        for candidate in candidates:
            candidate_started = time.perf_counter()
            if candidate == ROW_WISE:
                prediction_log, estimator, timing = _fit_predict_row_wise(
                    X_train, y_train, X_validation, params
                )
            elif candidate == GROUP_AWARE:
                prediction_log, estimator, timing = _fit_predict_group_aware(
                    X_train, y_train, train_groups, X_validation, params
                )
            else:
                prediction_log, estimator, timing = _fit_predict_classical_forest(
                    candidate, X_train, y_train, X_validation
                )
            candidate_seconds = time.perf_counter() - candidate_started
            prediction_eur = np.exp(prediction_log)
            if not np.isfinite(prediction_log).all() or not np.isfinite(prediction_eur).all() or (prediction_eur <= 0).any():
                raise ValueError(f"{candidate} returned invalid predictions in a development fold")

            metrics = compute_standardized_metrics(y_validation_eur, prediction_eur)
            fold_records[candidate].append(
                {
                    "fold": int(assignment_array[validation_indices[0]]),
                    "n_fit_rows": int(len(fit_indices)),
                    "n_validation_rows": int(len(validation_indices)),
                    "metrics": metrics,
                    "runtime": {
                        **timing,
                        "candidate_total_seconds": candidate_seconds,
                        "shared_preprocessing_seconds": preprocessing_seconds,
                    },
                    "model_complexity": {
                        **_estimator_complexity(estimator, X_train.shape[1]),
                        **(
                            {
                                "max_iter": int(params["max_iter"]),
                                "max_leaf_nodes": int(params["max_leaf_nodes"]),
                                "min_samples_leaf": int(params["min_samples_leaf"]),
                            }
                            if hasattr(estimator, "n_iter_")
                            else dict(CLASSICAL_FOREST_PARAMS)
                            | {"bootstrap": candidate == RANDOM_FOREST}
                        ),
                    },
                }
            )
            if hasattr(estimator, "n_iter_"):
                candidate_complexity[candidate]["n_iter_by_fold"].append(int(estimator.n_iter_))
            else:
                candidate_complexity[candidate]["n_estimators_by_fold"].append(int(estimator.n_estimators))
                candidate_complexity[candidate]["total_tree_nodes_by_fold"].append(
                    int(sum(tree.tree_.node_count for tree in estimator.estimators_))
                )
            candidate_position = candidates.index(candidate)
            slots = prediction_cursor + candidate_position * len(validation_indices) + np.arange(len(validation_indices))
            prediction_arrays["candidate"][slots] = candidate
            prediction_arrays["fold"][slots] = assignment_array[validation_indices]
            prediction_arrays["source_row_index"][slots] = validation_frame.index.to_numpy()
            prediction_arrays["group_id"][slots] = validation_frame[GROUP_COLUMN].to_numpy()
            prediction_arrays["y_true_log"][slots] = y_validation_log
            prediction_arrays["y_pred_log"][slots] = prediction_log
            prediction_arrays["y_true_eur"][slots] = y_validation_eur
            prediction_arrays["y_pred_eur"][slots] = prediction_eur
        prediction_cursor += len(validation_indices) * len(candidates)

    predictions = pd.DataFrame(prediction_arrays)
    del prediction_arrays
    pooled_segments = pd.concat(segment_parts, axis=0)
    segment_parts.clear()
    metrics_result: dict[str, Any] = {
        "candidate_metrics": {},
        "development_rows": int(len(frame)),
        "development_groups": int(pd.Series(groups).nunique(dropna=False)),
        "folds": 5,
        "pooled_out_of_fold_predictions": True,
    }
    for candidate in candidates:
        candidate_predictions = predictions.loc[predictions["candidate"] == candidate].sort_values(
            "source_row_index", kind="stable"
        )
        pooled = compute_standardized_metrics(
            candidate_predictions["y_true_eur"].to_numpy(),
            candidate_predictions["y_pred_eur"].to_numpy(),
        )
        segments = pooled_segments.loc[candidate_predictions["source_row_index"]]
        segment_metrics = evaluate_standardized_segments(
            candidate_predictions["y_true_eur"].to_numpy(),
            candidate_predictions["y_pred_eur"].to_numpy(),
            segments,
            groups=candidate_predictions["group_id"].to_numpy(),
            min_rows=min_segment_rows,
            min_groups=min_segment_groups,
        ).to_dict(orient="records")
        per_fold = fold_records[candidate]
        metrics_result["candidate_metrics"][candidate] = {
            "pooled_out_of_fold": pooled,
            "folds": per_fold,
            "segments": segment_metrics,
            "runtime": {
                "candidate_total_seconds": float(sum(row["runtime"]["candidate_total_seconds"] for row in per_fold)),
                "encoder_seconds": (
                    float(sum(row["runtime"]["encoding_seconds"] for row in per_fold))
                ),
                "estimator_fit_seconds": float(sum(row["runtime"]["estimator_fit_seconds"] for row in per_fold)),
                "shared_preprocessing_seconds": float(shared_preprocessing_seconds),
            },
            "model_complexity": {
                **candidate_complexity[candidate],
                "estimator_parameters": (
                    dict(params)
                    if candidate in {ROW_WISE, GROUP_AWARE}
                    else dict(CLASSICAL_FOREST_PARAMS)
                    | {"bootstrap": candidate == RANDOM_FOREST}
                ),
                "categorical_feature_count": len(LOW_CARDINALITY),
                "target_encoded_feature_count": len(HIGH_CARDINALITY),
            },
        }
    return predictions, metrics_result


def grouped_cv_indices_from_assignments(assignments: np.ndarray) -> list[tuple[np.ndarray, np.ndarray]]:
    """Build outer indices from already verified frozen assignments."""
    all_indices = np.arange(len(assignments), dtype=np.int64)
    return [
        (all_indices[assignments != fold], all_indices[assignments == fold])
        for fold in range(5)
    ]


def save_benchmark_outputs(
    predictions: pd.DataFrame,
    metrics: Mapping[str, Any],
    frozen: FrozenDevelopment,
    *,
    output_root: str | Path = PROJECT_ROOT / "reports" / "experiments",
    run_id: str | None = None,
    estimator_params: Mapping[str, Any] | None = None,
    reserved_output_dir: Path | None = None,
    run_metadata: dict[str, Any] | None = None,
) -> Path:
    """Write a new immutable result directory; refuse any existing run ID."""
    run_id = _normalize_run_id(run_id)
    if run_metadata is None:
        run_metadata = capture_run_metadata(
            PROJECT_ROOT,
            source_files=PROVENANCE_SOURCE_FILES,
            provenance={"candidate_configurations": _candidate_configurations(estimator_params)},
        )
    output_dir = reserved_output_dir or _reserve_run_directory(output_root, run_id)
    if not (output_dir / "run_status.json").is_file():
        raise ValueError("reserved experiment directory has no running status marker")
    predictions_path = output_dir / "predictions.parquet"
    metrics_path = output_dir / "metrics.json"
    output_manifest_path = output_dir / "manifest.json"
    try:
        predictions.to_parquet(predictions_path, index=False)
        metrics_path.write_text(json.dumps(_json_safe(metrics), indent=2, allow_nan=False) + "\n", encoding="utf-8")
        config = {
            "dataset_references": frozen.manifest["experiment_config"]["dataset_references"],
            "feature_schema": FEATURE_SCHEMA,
            "target_definition": "log(price_eur); advertised asking price, EUR assumption unverified",
            "split_configuration": {
                "frozen_experiment_id": FROZEN_ID,
                "frozen_manifest_path": FROZEN_MANIFEST_PATH.as_posix(),
                "frozen_manifest_sha256": frozen.manifest_sha256,
                "frozen_split_path": FROZEN_SPLIT_PATH.as_posix(),
                "frozen_split_manifest_sha256": frozen.split_manifest_sha256,
                "fold_assignment_sha256": frozen.split_manifest["fold_assignment_sha256"],
                "development_cv_folds": 5,
                "development_cv_seed": 42,
                "selection_role": "development_only",
                "final_test_created": False,
            },
            "group_definition": frozen.split_manifest["group_definition"],
            "random_seeds": {"outer_fold_assignment": 42, "estimator": 42, "group_encoder": 42},
            "estimator": {
                "candidates": list(metrics["candidate_metrics"]),
                "production_parameters": _production_params(estimator_params),
                "candidate_configurations": _candidate_configurations(estimator_params),
                "outputs": ["predictions.parquet", "metrics.json"],
            },
            "training_data_references": [FROZEN_SPLIT_PATH.as_posix()],
            "calibration_data_references": [],
            "evaluation_report_references": ["metrics.json", "predictions.parquet"],
            "artifact_paths": [],
            "known_limitations": [
                "Development-only grouped cross-validation; no final test partition is created.",
                "Historical calibration/test rows and seed-20261207 sensitivity-test groups are excluded.",
                "Group IDs are exact listing tuple proxies, not physical vehicle identities.",
                "No conformal interval coverage is evaluated because no calibration split is available in v2.",
                "All targets are advertised listing prices and EUR provenance is not independently verified.",
            ],
        }
        run_metadata.setdefault("experiment_provenance", {}).update(
            {
                "dataset_sha256": frozen.dataset_sha256,
                "frozen_manifest_sha256": frozen.manifest_sha256,
                "frozen_split_manifest_sha256": frozen.split_manifest_sha256,
                "fold_assignment_sha256": frozen.split_manifest["fold_assignment_sha256"],
                "candidate_configurations": _candidate_configurations(estimator_params),
            }
        )
        experiment_manifest = create_experiment_manifest(
            experiment_id=run_id,
            module="Module 1 Stage 2B development benchmark",
            experiment_date=date.today().isoformat(),
            run_metadata=run_metadata,
            experiment_config=config,
        )
        with output_manifest_path.open("x", encoding="utf-8", newline="\n") as handle:
            json.dump(experiment_manifest, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
        _write_run_status(output_dir, "completed")
        return output_dir
    except Exception as exc:
        _write_run_status(output_dir, "failed", error=f"{type(exc).__name__}: {exc}")
        raise


def _json_safe(value: Any) -> Any:
    """Convert NumPy scalars and non-finite metric values to strict JSON values."""
    if isinstance(value, Mapping):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if isinstance(value, np.generic):
        return _json_safe(value.item())
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


RUN_ID_PREFIX = "module1-stage2b-dev-groupcv-seed42-"


def _normalize_run_id(run_id: str | None) -> str:
    value = run_id or datetime.now(timezone.utc).strftime(f"{RUN_ID_PREFIX}%Y%m%dT%H%M%SZ")
    if not value.startswith(RUN_ID_PREFIX) or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}", value) is None:
        raise ValueError("run_id must be a path-safe Stage 2B experiment identifier")
    return value


def _write_run_status(output_dir: Path, status: str, *, error: str | None = None) -> None:
    if status not in {"running", "completed", "failed"}:
        raise ValueError(f"unsupported run status: {status}")
    record: dict[str, Any] = {"status": status, "updated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    if error is not None:
        record["error"] = error
    temporary = output_dir / "run_status.json.tmp"
    temporary.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    temporary.replace(output_dir / "run_status.json")


def _reserve_run_directory(output_root: str | Path, run_id: str) -> Path:
    run_id = _normalize_run_id(run_id)
    output_dir = Path(output_root) / run_id
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=False, exist_ok=False)
    _write_run_status(output_dir, "running")
    return output_dir


def run_stage2b_benchmark(
    *,
    root: str | Path = PROJECT_ROOT,
    candidates: Sequence[str] = DEFAULT_CANDIDATES,
    estimator_params: Mapping[str, Any] | None = None,
    output_root: str | Path | None = None,
    run_id: str | None = None,
) -> Path:
    """Run the full frozen five-fold benchmark; caller must invoke explicitly."""
    run_started = time.perf_counter()
    normalized_run_id = _normalize_run_id(run_id)
    effective_output_root = output_root or (Path(root) / "reports" / "experiments")
    run_metadata = capture_run_metadata(
        PROJECT_ROOT,
        source_files=PROVENANCE_SOURCE_FILES,
        provenance={"candidate_configurations": _candidate_configurations(estimator_params)},
    )
    reserved_output_dir = _reserve_run_directory(effective_output_root, normalized_run_id)
    try:
        reconstruction_started = time.perf_counter()
        frozen = load_frozen_development(root)
        reconstruction_seconds = time.perf_counter() - reconstruction_started
        evaluation_started = time.perf_counter()
        predictions, metrics = evaluate_development_population(
            frozen.frame,
            frozen.assignments,
            candidates=candidates,
            estimator_params=estimator_params,
        )
        evaluation_seconds = time.perf_counter() - evaluation_started
        metrics["runtime_context"] = {
            "frozen_population_reconstruction_seconds": reconstruction_seconds,
            "cross_validation_evaluation_seconds": evaluation_seconds,
            "wall_seconds_through_evaluation": time.perf_counter() - run_started,
            "output_serialization_included": False,
        }
        return save_benchmark_outputs(
            predictions,
            metrics,
            frozen,
            output_root=effective_output_root,
            run_id=normalized_run_id,
            estimator_params=estimator_params,
            reserved_output_dir=reserved_output_dir,
            run_metadata=run_metadata,
        )
    except Exception as exc:
        _write_run_status(reserved_output_dir, "failed", error=f"{type(exc).__name__}: {exc}")
        raise


def validate_only(root: str | Path = PROJECT_ROOT) -> dict[str, Any]:
    """Validate and reconstruct the frozen dataset/folds without fitting models."""
    frozen = load_frozen_development(root)
    return {
        "experiment_id": frozen.manifest["experiment_id"],
        "dataset_sha256": frozen.dataset_sha256,
        "manifest_sha256": frozen.manifest_sha256,
        "split_manifest_sha256": frozen.split_manifest_sha256,
        "rows": int(len(frozen.frame)),
        "groups": int(frozen.frame[GROUP_COLUMN].nunique()),
        "fold_assignment_sha256": _assignment_digest(frozen.assignments),
        "folds": _fold_summaries(frozen.assignments, frozen.frame[GROUP_COLUMN].to_numpy()),
        "status": "validated",
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--validate-only", action="store_true", help="reconstruct and verify v2; do not train")
    action.add_argument("--run", action="store_true", help="run the full five-fold benchmark")
    parser.add_argument("--run-id", help="unique output directory suffix; existing directories are rejected")
    args = parser.parse_args(argv)
    if args.validate_only:
        print(json.dumps(validate_only(), indent=2))
        return 0
    output_dir = run_stage2b_benchmark(run_id=args.run_id)
    print(f"Stage 2B benchmark outputs: {output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
