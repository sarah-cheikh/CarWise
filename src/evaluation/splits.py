"""Deterministic development-only grouped cross-validation and split manifests.

The group IDs used here are duplicate proxies. They do not identify physical cars.
These helpers intentionally do not generate a final test partition.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

import numpy as np
import pandas as pd


PROHIBITED_PARTITION_NAMES = frozenset(
    {"historical_test", "final_test", "test", "seed_20261207_test", "sensitivity_test"}
)


def _factorize_groups(groups: Sequence[Any]) -> np.ndarray:
    values = pd.Series(list(groups), dtype="object")
    if len(values) == 0:
        raise ValueError("groups must contain at least one row")
    codes, uniques = pd.factorize(values, sort=False)
    missing = values.isna().to_numpy()
    if missing.any():
        first_missing_code = len(uniques)
        codes[missing] = np.arange(first_missing_code, first_missing_code + int(missing.sum()))
    return codes.astype(np.int64, copy=False)


def grouped_fold_assignments(
    groups: Sequence[Any], *, n_splits: int = 5, random_state: int = 42
) -> np.ndarray:
    """Return one validation-fold number per row, keeping each group together.

    Groups are greedily load-balanced by row count. A seeded random rank breaks
    ties reproducibly. Each missing group value is treated as a row-specific
    singleton because missing identity cannot establish a relationship.
    """
    if isinstance(n_splits, bool) or not isinstance(n_splits, int) or n_splits < 2:
        raise ValueError("n_splits must be an integer of at least 2")
    if isinstance(random_state, bool) or not isinstance(random_state, int):
        raise ValueError("random_state must be an integer")
    codes = _factorize_groups(groups)
    group_count = int(codes.max()) + 1
    if group_count < n_splits:
        raise ValueError(f"n_splits={n_splits} exceeds unique groups={group_count}")

    group_sizes = np.bincount(codes, minlength=group_count)
    rng = np.random.default_rng(random_state)
    random_rank = np.empty(group_count, dtype=np.int64)
    random_rank[rng.permutation(group_count)] = np.arange(group_count)
    ordered_groups = sorted(range(group_count), key=lambda group_id: (-group_sizes[group_id], random_rank[group_id]))

    row_loads = np.zeros(n_splits, dtype=np.int64)
    group_loads = np.zeros(n_splits, dtype=np.int64)
    group_folds = np.full(group_count, -1, dtype=np.int64)
    for group_id in ordered_groups:
        candidates = np.flatnonzero(row_loads == row_loads.min())
        fewest_groups = group_loads[candidates].min()
        candidates = candidates[group_loads[candidates] == fewest_groups]
        fold = int(rng.choice(candidates))
        group_folds[group_id] = fold
        row_loads[fold] += group_sizes[group_id]
        group_loads[fold] += 1

    return group_folds[codes]


def grouped_cv_indices(
    groups: Sequence[Any], *, n_splits: int = 5, random_state: int = 42
) -> list[tuple[np.ndarray, np.ndarray]]:
    """Return `(fit_indices, validation_indices)` folds with disjoint groups."""
    assignments = grouped_fold_assignments(groups, n_splits=n_splits, random_state=random_state)
    all_indices = np.arange(len(assignments), dtype=np.int64)
    return [
        (all_indices[assignments != fold], all_indices[assignments == fold])
        for fold in range(n_splits)
    ]


def _assignment_digest(assignments: np.ndarray) -> str:
    return hashlib.sha256(np.asarray(assignments, dtype="<i4").tobytes()).hexdigest()


def create_development_cv_manifest(
    groups: Sequence[Any],
    *,
    split_id: str,
    dataset_path: str,
    dataset_sha256: str,
    partition_role: str,
    n_splits: int = 5,
    random_state: int = 42,
    creation_timestamp_utc: str | None = None,
    limitations: Sequence[str] = (),
) -> dict[str, Any]:
    """Describe a reproducible development-only grouped CV assignment.

    The caller must provide only development rows and explicitly identify them as
    `development_train`. Test-like roles are rejected to make misuse fail closed.
    """
    if partition_role.lower() in PROHIBITED_PARTITION_NAMES or partition_role != "development_train":
        raise ValueError("only the explicit development_train partition may create selection folds")
    if not split_id or not dataset_path:
        raise ValueError("split_id and dataset_path are required")
    if len(dataset_sha256) != 64 or any(char not in "0123456789abcdef" for char in dataset_sha256.lower()):
        raise ValueError("dataset_sha256 must be a 64-character hexadecimal SHA-256")

    codes = _factorize_groups(groups)
    assignments = grouped_fold_assignments(groups, n_splits=n_splits, random_state=random_state)
    timestamp = creation_timestamp_utc or datetime.now(timezone.utc).isoformat(timespec="seconds")
    folds = []
    for fold in range(n_splits):
        validation = assignments == fold
        fit = ~validation
        folds.append(
            {
                "fold": fold,
                "fit_rows": int(fit.sum()),
                "validation_rows": int(validation.sum()),
                "fit_groups": int(np.unique(codes[fit]).size),
                "validation_groups": int(np.unique(codes[validation]).size),
            }
        )

    return {
        "schema_version": "1.0",
        "split_id": split_id,
        "created_at_utc": timestamp,
        "dataset": {"path": dataset_path.replace("\\", "/"), "sha256": dataset_sha256.lower()},
        "strategy": "seeded_greedy_group_k_fold_by_row_count",
        "partition_role": "development_train",
        "development_only": True,
        "creates_final_test": False,
        "group_definition": "normalized_listing_group_id exact tuple proxy; not physical-vehicle identity",
        "missing_group_policy": "each missing value is assigned a unique singleton group",
        "n_splits": n_splits,
        "random_state": random_state,
        "row_count": int(len(assignments)),
        "group_count": int(np.unique(codes).size),
        "fold_assignment_sha256": _assignment_digest(assignments),
        "assignment_reproduction": "regenerate from the dataset in original row order using src/evaluation/splits.py with this config; no final-test rows are included",
        "folds": folds,
        "limitations": list(limitations),
    }


def serialize_split_manifest(manifest: dict[str, Any]) -> str:
    """Serialize a split manifest deterministically for a fixed manifest value."""
    return json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def write_split_manifest(manifest: dict[str, Any], path: str | Path) -> Path:
    """Write a new split manifest and refuse to replace an existing one."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("x", encoding="utf-8", newline="\n") as handle:
        handle.write(serialize_split_manifest(manifest))
    return target
