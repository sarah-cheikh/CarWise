from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import src.evaluation.module1_stage2b_runner as runner
from src.evaluation.experiment_manifest import capture_run_metadata, sha256_file
from src.evaluation.metrics import build_standard_segment_frame
from src.evaluation.module1_stage2b_runner import (
    FROZEN_ID,
    FEATURE_SCHEMA,
    EXTRA_TREES,
    GROUP_AWARE,
    RANDOM_FOREST,
    ROW_WISE,
    FrozenDevelopment,
    _assert_group_isolation,
    _json_safe,
    evaluate_development_population,
    save_benchmark_outputs,
    validate_manifest_pair,
)
from src.evaluation.splits import grouped_fold_assignments


ROOT = Path(__file__).resolve().parents[1]


def _small_frame(n_groups: int = 60, rows_per_group: int = 2) -> pd.DataFrame:
    n = n_groups * rows_per_group
    row = np.arange(n)
    year = 2010 + (row % 15)
    price = 4_000 + year * 100 + (row % 9) * 1_300 + (row % 7) * 85
    return pd.DataFrame(
        {
            "make": np.where(row % 3, "Volkswagen", "BMW"),
            "model": np.where(row % 4, "Golf", "320d"),
            "reg_year": year,
            "mileage_km": 8_000 + (row * 1_731) % 250_000,
            "power_hp": 75 + (row % 8) * 20,
            "fuel": np.where(row % 2, "Diesel", "Petrol"),
            "transmission": np.where(row % 3, "Manual", "Automatic"),
            "body_type": np.where(row % 2, "Hatchback", "Estate"),
            "seller_country": np.where(row % 2, "DE", "FR"),
            "price_eur": price.astype(float),
            "normalized_listing_group_id": np.repeat(np.arange(n_groups), rows_per_group),
        }
    )


def _small_estimator() -> dict[str, int | float]:
    return {"max_iter": 5, "max_leaf_nodes": 7, "min_samples_leaf": 2}


def test_v2_manifest_pair_is_required_and_v1_is_rejected() -> None:
    v2_dir = ROOT / "reports/experiments" / FROZEN_ID
    manifest = json.loads((v2_dir / "manifest.json").read_text(encoding="utf-8"))
    split = json.loads((v2_dir / "split_manifest.json").read_text(encoding="utf-8"))
    validate_manifest_pair(manifest, split)

    v1_dir = ROOT / "reports/experiments/module1-dev-groupcv-seed42"
    v1_manifest = json.loads((v1_dir / "manifest.json").read_text(encoding="utf-8"))
    v1_split = json.loads((v1_dir / "split_manifest.json").read_text(encoding="utf-8"))
    with pytest.raises(ValueError, match="only frozen manifest"):
        validate_manifest_pair(v1_manifest, v1_split)


def test_synthetic_fold_assignments_are_group_isolated_and_reproducible() -> None:
    groups = np.repeat(np.arange(60), 2)
    folds = grouped_fold_assignments(groups, n_splits=5, random_state=42)
    _assert_group_isolation(folds, groups)
    assert set(np.unique(folds)) == set(range(5))
    assert np.array_equal(folds, grouped_fold_assignments(groups, n_splits=5, random_state=42))

    invalid = folds.copy()
    member_rows = np.flatnonzero(groups == groups[0])
    invalid[member_rows[0]] = (invalid[member_rows[0]] + 1) % 5
    with pytest.raises(AssertionError, match="group"):
        _assert_group_isolation(invalid, groups)


def test_synthetic_benchmark_smoke_runs_both_candidates_without_target_leakage() -> None:
    frame = _small_frame()
    folds = grouped_fold_assignments(frame["normalized_listing_group_id"].to_numpy(), n_splits=5, random_state=42)
    predictions, result = evaluate_development_population(
        frame,
        folds,
        estimator_params=_small_estimator(),
        min_segment_rows=1,
        min_segment_groups=1,
    )

    assert set(predictions["candidate"]) == {ROW_WISE, GROUP_AWARE}
    assert len(predictions) == len(frame) * 2
    assert predictions.groupby(["candidate", "source_row_index"]).size().eq(1).all()
    assert result["candidate_metrics"][ROW_WISE]["pooled_out_of_fold"]["n_rows"] == len(frame)
    assert result["candidate_metrics"][GROUP_AWARE]["pooled_out_of_fold"]["n_rows"] == len(frame)
    assert result["candidate_metrics"][GROUP_AWARE]["model_complexity"]["n_iter_by_fold"]
    assert all(np.isfinite(predictions["y_pred_eur"]))
    assert not {"price_eur", "asking_price_eur", "seller_asking_price_eur", "normalized_listing_group_id"} & set(FEATURE_SCHEMA)

    changed_validation_target = frame.copy()
    changed_validation_target.loc[folds == 0, "price_eur"] *= 3.0
    changed_predictions, _ = evaluate_development_population(
        changed_validation_target,
        folds,
        candidates=(ROW_WISE, GROUP_AWARE),
        estimator_params=_small_estimator(),
        min_segment_rows=1,
        min_segment_groups=1,
    )
    left = predictions.loc[predictions["fold"] == 0].sort_values(["candidate", "source_row_index"])
    right = changed_predictions.loc[changed_predictions["fold"] == 0].sort_values(
        ["candidate", "source_row_index"]
    )
    np.testing.assert_allclose(left["y_pred_log"], right["y_pred_log"], rtol=0, atol=1e-12)


def test_classical_forest_candidates_reuse_preprocessing_and_complete_all_folds() -> None:
    frame = _small_frame()
    frame.loc[::17, "power_hp"] = np.nan
    folds = grouped_fold_assignments(
        frame["normalized_listing_group_id"].to_numpy(), n_splits=5, random_state=42
    )

    predictions, result = evaluate_development_population(
        frame,
        folds,
        candidates=(RANDOM_FOREST, EXTRA_TREES),
        min_segment_rows=1,
        min_segment_groups=1,
    )

    assert set(predictions["candidate"]) == {RANDOM_FOREST, EXTRA_TREES}
    assert len(predictions) == len(frame) * 2
    assert predictions.groupby(["candidate", "source_row_index"]).size().eq(1).all()
    for candidate in (RANDOM_FOREST, EXTRA_TREES):
        candidate_metrics = result["candidate_metrics"][candidate]
        assert len(candidate_metrics["folds"]) == 5
        assert candidate_metrics["pooled_out_of_fold"]["n_rows"] == len(frame)
        assert candidate_metrics["model_complexity"]["n_estimators_by_fold"] == [100] * 5
        assert candidate_metrics["model_complexity"]["estimator_parameters"]["max_leaf_nodes"] == 127


def test_output_writer_creates_new_directory_and_refuses_overwrite(tmp_path: Path) -> None:
    frozen = FrozenDevelopment(
        frame=pd.DataFrame(),
        assignments=np.array([], dtype=np.int64),
        manifest={
            "experiment_config": {
                "dataset_references": [
                    {
                        "path": "data/processed/d2_cleaned.parquet",
                        "size_bytes": 1,
                        "sha256": "a" * 64,
                    }
                ]
            }
        },
        split_manifest={"group_definition": "normalized listing group proxy", "fold_assignment_sha256": "b" * 64},
        manifest_sha256="c" * 64,
        split_manifest_sha256="d" * 64,
        dataset_sha256="a" * 64,
    )
    predictions = pd.DataFrame(
        {"candidate": [ROW_WISE], "fold": [0], "source_row_index": [0], "y_true_eur": [10_000.0], "y_pred_eur": [9_500.0]}
    )
    metrics = {"candidate_metrics": {ROW_WISE: {"pooled_out_of_fold": {"mae_eur": 500.0}}}}
    run_id = "module1-stage2b-dev-groupcv-seed42-test"
    output = save_benchmark_outputs(
        predictions, metrics, frozen, output_root=tmp_path, run_id=run_id
    )
    assert {path.name for path in output.iterdir()} == {
        "manifest.json", "metrics.json", "predictions.parquet", "run_status.json"
    }
    output_manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    assert output_manifest["experiment_id"] == run_id
    assert output_manifest["experiment_config"]["split_configuration"]["frozen_experiment_id"] == FROZEN_ID
    assert output_manifest["run_metadata"]["source_file_sha256"]["src/evaluation/module1_stage2b_runner.py"]
    assert output_manifest["run_metadata"]["experiment_provenance"]["dataset_sha256"] == "a" * 64
    assert output_manifest["experiment_config"]["estimator"]["candidate_configurations"][ROW_WISE][
        "high_cardinality_encoder"
    ]["cv"] == 5
    assert json.loads((output / "run_status.json").read_text(encoding="utf-8"))["status"] == "completed"
    assert pd.read_parquet(output / "predictions.parquet").equals(predictions)
    assert json.loads((output / "metrics.json").read_text(encoding="utf-8")) == metrics
    with pytest.raises(FileExistsError):
        save_benchmark_outputs(predictions, metrics, frozen, output_root=tmp_path, run_id=run_id)


def test_missing_categorical_features_use_raw_normalized_metadata() -> None:
    transformed = pd.DataFrame(
        {
            "vehicle_age": [2.0, 3.0],
            "mileage_km": [20_000.0, 30_000.0],
            "power_hp": [100.0, 110.0],
            "make_clean": ["volkswagen", "volkswagen"],
            "model_clean": ["golf", "golf"],
            "fuel_std": ["Missing", "diesel"],
            "transmission_std": ["manual", "manual"],
            "body_type_std": ["hatchback", "hatchback"],
            "seller_country": ["Missing", "DE"],
        },
        index=[10, 11],
    )
    raw_normalized = transformed.copy()
    raw_normalized.loc[10, ["fuel_std", "seller_country"]] = pd.NA

    segments = build_standard_segment_frame(
        transformed,
        np.array([10_000.0, 12_000.0]),
        missingness_metadata=raw_normalized,
    )

    assert segments.loc[10, "missing_primary_feature"] == "one_or_more_missing"
    assert segments.loc[11, "missing_primary_feature"] == "all_present"


def test_capture_run_metadata_records_source_hashes_and_provenance(tmp_path: Path) -> None:
    source = tmp_path / "source.py"
    source.write_text("value = 1\n", encoding="utf-8")
    metadata = capture_run_metadata(
        tmp_path,
        package_names=(),
        source_files=[source],
        provenance={"dataset_sha256": "d" * 64},
    )

    assert metadata["source_file_sha256"]["source.py"] == sha256_file(source)
    assert metadata["experiment_provenance"]["dataset_sha256"] == "d" * 64


def test_nonfinite_metrics_serialize_as_null() -> None:
    safe = _json_safe({"undefined": float("nan"), "numpy_inf": np.float64(np.inf), "valid": np.float64(1.25)})
    assert safe == {"undefined": None, "numpy_inf": None, "valid": 1.25}
    assert json.loads(json.dumps(safe, allow_nan=False)) == safe


def test_run_id_is_reserved_before_data_loading_and_failures_are_marked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    run_id = "module1-stage2b-dev-groupcv-seed42-failed-test"
    monkeypatch.setattr(runner, "load_frozen_development", lambda *_: (_ for _ in ()).throw(RuntimeError("load failed")))

    with pytest.raises(RuntimeError, match="load failed"):
        runner.run_stage2b_benchmark(root=tmp_path, output_root=tmp_path / "runs", run_id=run_id)

    status = json.loads((tmp_path / "runs" / run_id / "run_status.json").read_text(encoding="utf-8"))
    assert status["status"] == "failed"
    assert "load failed" in status["error"]

    with pytest.raises(FileExistsError):
        runner.run_stage2b_benchmark(root=tmp_path, output_root=tmp_path / "runs", run_id=run_id)
