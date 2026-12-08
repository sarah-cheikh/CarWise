"""Create development-only grouped CV manifests without model fitting."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.data.clean_and_normalize import clean_and_normalize
from src.data.splits import assert_no_group_overlap, grouped_train_cal_test_split
from src.evaluation.experiment_manifest import (
    capture_run_metadata,
    create_experiment_manifest,
    write_experiment_manifest,
)
from src.evaluation.splits import create_development_cv_manifest, write_split_manifest
from src.models.baselines import identify_verified_feed_errors


EXPECTED_FILTERED_PARTITIONS = {"train": 1_402_648, "calibration": 300_241, "test": 300_663}
DEFAULT_PROVENANCE = ROOT / "reports/data/carewise_dataset_provenance_v1.json"
DEFAULT_OUTPUT = ROOT / "reports/experiments/module1-dev-groupcv-seed42-v2"


def create_current_development_manifests(
    *,
    provenance_path: Path = DEFAULT_PROVENANCE,
    output_dir: Path = DEFAULT_OUTPUT,
    n_splits: int = 5,
    random_state: int = 42,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Reconstruct historical partitions and fold only eligible development rows.

    Calibration and historical test partitions are recreated solely to exclude
    them. The seed-20261207 sensitivity test groups are also removed from the
    seed-42 training population because the two independently generated splits
    overlap. No model fit, predictions, metrics, or candidate selection use
    these excluded partitions. Exact row counts must match before writing.
    """
    split_path = output_dir / "split_manifest.json"
    experiment_path = output_dir / "manifest.json"
    if split_path.exists() or experiment_path.exists():
        raise FileExistsError(f"refusing to overwrite existing manifest(s) in {output_dir}")
    if not provenance_path.is_file():
        raise FileNotFoundError(f"run the data provenance audit first: {provenance_path}")

    provenance = json.loads(provenance_path.read_text(encoding="utf-8"))
    data_ref = next(
        (entry for entry in provenance["files"] if entry.get("path") == "data/processed/d2_cleaned.parquet"),
        None,
    )
    if not data_ref or not data_ref.get("sha256"):
        raise ValueError("processed D2 provenance is missing a SHA-256 checksum")
    processed_path = ROOT / data_ref["path"]
    if not processed_path.is_file():
        raise FileNotFoundError(processed_path)

    source = pd.read_parquet(processed_path)
    frame = clean_and_normalize(source, compute_normalized_groups=True, add_flags=True)
    frame["is_verified_feed_error"] = identify_verified_feed_errors(frame)
    group_column = "normalized_listing_group_id"
    train_all, calibration_all, historical_test_all = grouped_train_cal_test_split(
        frame,
        group_col=group_column,
        train_size=0.70,
        cal_size=0.15,
        test_size=0.15,
        random_state=42,
    )
    assert_no_group_overlap(train_all, calibration_all, historical_test_all, group_col=group_column)
    partitions = {
        "train": train_all.loc[~train_all["is_verified_feed_error"]].copy(),
        "calibration": calibration_all.loc[~calibration_all["is_verified_feed_error"]].copy(),
        "test": historical_test_all.loc[~historical_test_all["is_verified_feed_error"]].copy(),
    }
    if {name: len(part) for name, part in partitions.items()} != EXPECTED_FILTERED_PARTITIONS:
        raise RuntimeError(
            "historical seed-42 partition replay did not match recorded filtered row counts; "
            "refusing to create a development manifest"
        )
    assert_no_group_overlap(*partitions.values(), group_col=group_column)

    sensitivity_train, sensitivity_calibration, sensitivity_test = grouped_train_cal_test_split(
        frame,
        group_col=group_column,
        train_size=0.70,
        cal_size=0.15,
        test_size=0.15,
        random_state=20261207,
    )
    assert_no_group_overlap(
        sensitivity_train,
        sensitivity_calibration,
        sensitivity_test,
        group_col=group_column,
    )
    sensitivity_test = sensitivity_test.loc[~sensitivity_test["is_verified_feed_error"]].copy()
    sensitivity_test_group_ids = set(sensitivity_test[group_column].tolist())

    historical_development = partitions["train"]
    development = historical_development.loc[
        ~historical_development[group_column].isin(sensitivity_test_group_ids)
    ].copy()
    removed_rows = len(historical_development) - len(development)
    if len(development) != 1_191_679 or removed_rows != 210_969:
        raise RuntimeError(
            "development rows after excluding seed-20261207 sensitivity-test groups do not match "
            "the verified counts; refusing to create a manifest"
        )
    if set(development[group_column].tolist()) & sensitivity_test_group_ids:
        raise AssertionError("sensitivity-test groups remain in the development population")
    if set(development.index) & set(partitions["calibration"].index):
        raise AssertionError("historical calibration rows remain in the development population")
    if set(development.index) & set(partitions["test"].index):
        raise AssertionError("historical test rows remain in the development population")
    groups = development[group_column].to_numpy()
    split_manifest = create_development_cv_manifest(
        groups,
        split_id="module1-dev-groupcv-seed42-v2",
        dataset_path="data/processed/d2_cleaned.parquet",
        dataset_sha256=data_ref["sha256"],
        partition_role="development_train",
        n_splits=n_splits,
        random_state=random_state,
        limitations=(
            "Development-only CV: no final test partition is created.",
            "Historical seed-42 calibration and test rows are excluded.",
            "All filtered groups in the seed-20261207 sensitivity test partition are excluded from development rows.",
            "The underlying normalized group is an exact make/model/year/mileage/asking-price duplicate proxy, not physical-vehicle identity.",
            "This is the prior seed-42 training population and does not establish independent or future-market validation.",
        ),
    )
    split_manifest["partition_reconstruction"] = {
        "historical_split_seed": 42,
        "historical_filtered_row_counts": {name: len(part) for name, part in partitions.items()},
        "sensitivity_split_seed": 20261207,
        "sensitivity_filtered_test_rows": len(sensitivity_test),
        "sensitivity_test_group_count": len(sensitivity_test_group_ids),
        "sensitivity_test_groups_removed_from_historical_train": len(sensitivity_test_group_ids & set(historical_development[group_column].tolist())),
        "development_rows_removed_for_sensitivity_test_exclusion": removed_rows,
        "historical_group_overlap_asserted_zero": True,
        "development_fold_rows": len(development),
        "development_fold_groups": int(development[group_column].nunique()),
        "excluded_partitions": ["historical_calibration_seed42", "historical_test_seed42", "sensitivity_test_seed20261207"],
        "sensitivity_test_use": "recreated only to exclude its groups; no labels/predictions/metrics enter development selection",
    }

    feature_schema = [
        "vehicle_age",
        "mileage_km",
        "power_hp",
        "make_clean",
        "model_clean",
        "fuel_std",
        "transmission_std",
        "body_type_std",
        "seller_country",
    ]
    experiment_manifest = create_experiment_manifest(
        experiment_id="module1-dev-groupcv-seed42-v2",
        module="Module 1 development evaluation infrastructure",
        experiment_date=datetime.now(timezone.utc).date().isoformat(),
        run_metadata=capture_run_metadata(ROOT),
        experiment_config={
            "dataset_references": [
                {"path": data_ref["path"], "sha256": data_ref["sha256"], "size_bytes": data_ref["size_bytes"]}
            ],
            "feature_schema": feature_schema,
            "target_definition": "log(price_eur); advertised asking price, EUR assumption not independently verified",
            "split_configuration": {
                "split_manifest": "reports/experiments/module1-dev-groupcv-seed42-v2/split_manifest.json",
                "historical_partition_replay_seed": 42,
                "development_cv_folds": n_splits,
                "development_cv_seed": random_state,
                "selection_role": "development_only",
                "final_test_created": False,
            },
            "group_definition": "normalized_listing_group_id exact tuple proxy; price is used only to construct this group and never as an estimator feature",
            "random_seeds": {"historical_group_split": 42, "development_fold_assignment": random_state},
            "estimator": {"status": "not_run", "note": "No candidate or baseline training was performed."},
            "training_data_references": ["historical_seed42_filtered_train; folds provide fit/validation row references"],
            "calibration_data_references": [],
            "evaluation_report_references": [],
            "artifact_paths": [],
            "known_limitations": list(split_manifest["limitations"]),
        },
    )

    output_dir.mkdir(parents=True, exist_ok=True)
    # Exclusive creation prevents replacement of historical or user-created files.
    write_split_manifest(split_manifest, split_path)
    write_experiment_manifest(experiment_manifest, experiment_path)
    return split_manifest, experiment_manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provenance", type=Path, default=DEFAULT_PROVENANCE)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    split_manifest, _ = create_current_development_manifests(
        provenance_path=args.provenance,
        output_dir=args.output_dir,
        n_splits=args.folds,
        random_state=args.seed,
    )
    print(f"created development-only split manifest: {args.output_dir / 'split_manifest.json'}")
    print(f"rows={split_manifest['row_count']} groups={split_manifest['group_count']} folds={split_manifest['n_splits']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
