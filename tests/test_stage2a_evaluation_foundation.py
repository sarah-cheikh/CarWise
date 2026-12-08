from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from sklearn.model_selection import KFold

from scripts.audit_data_provenance import (
    reconcile_counts,
    inventory_file,
    scan_timestamp_columns,
    serialize_provenance_record,
    sha256_file,
)
from src.evaluation.experiment_manifest import (
    capture_run_metadata,
    create_experiment_manifest,
    dataset_reference,
    serialize_experiment_manifest,
    write_experiment_manifest,
)
from src.evaluation.metrics import (
    build_standard_segment_frame,
    compute_standardized_metrics,
    evaluate_standardized_segments,
)
from src.evaluation.splits import (
    create_development_cv_manifest,
    grouped_cv_indices,
    grouped_fold_assignments,
    serialize_split_manifest,
)
from src.models.group_aware_target_encoder import GroupAwareTargetEncoder


def _example_experiment_config() -> dict[str, object]:
    return {
        "dataset_references": [],
        "feature_schema": [],
        "target_definition": None,
        "split_configuration": None,
        "group_definition": None,
        "random_seeds": {},
        "estimator": None,
        "training_data_references": [],
        "calibration_data_references": [],
        "evaluation_report_references": [],
        "artifact_paths": [],
        "known_limitations": [],
    }


class TestStage2ADataProvenance(unittest.TestCase):
    def test_missing_file_and_columns_are_reported_without_failure(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            with patch("scripts.audit_data_provenance.ROOT", root):
                missing = inventory_file(Path("absent.parquet"))
                self.assertEqual(missing["status"], "missing")
                path = root / "minimal.parquet"
                pq.write_table(pa.table({"id": ["one", "two"]}), path)
                inventory = inventory_file(Path("minimal.parquet"))
                self.assertEqual(inventory["row_count"], 2)
                self.assertEqual(inventory["column_count"], 1)
                self.assertEqual(scan_timestamp_columns(path), {})

    def test_checksum_and_deterministic_serialization(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "data.bin"
            path.write_bytes(b"carwise")
            self.assertEqual(sha256_file(path), "98cc32d845f835792bb6e853edb945fda1c3e093c9e57246f636c6125ae678e0")
        sample = {"z": 1, "a": ["x"]}
        self.assertEqual(serialize_provenance_record(sample), serialize_provenance_record(sample))

    def test_row_and_feed_error_reconciliation_is_explicit(self) -> None:
        result = reconcile_counts(100, 90, 8, 7)
        self.assertEqual(result["processed_minus_raw_rows"], -10)
        self.assertEqual(result["processed_minus_raw_feed_errors"], -1)
        self.assertIn("unresolved", result["row_delta_explanation"])

    def test_timestamp_scan_reports_parse_failures_and_future_registration(self) -> None:
        table = pa.table(
            {
                "first_seen_at": ["2026-10-01 00:00:00", "2026-11-01 00:00:00", None],
                "last_verified_at": ["2026-10-02 00:00:00", "bad", None],
                "first_registration": ["01/2020", "12/2026", "bad"],
                "source_site": ["autoscout", "mobilede", "marktplaats"],
            }
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "timestamps.parquet"
            pq.write_table(table, path)
            result = scan_timestamp_columns(path, batch_size=2)
        self.assertNotIn("source_site", result)
        self.assertEqual(result["first_seen_at"]["parse_count"], 2)
        self.assertEqual(result["last_verified_at"]["parse_failures_nonblank"], 1)
        self.assertEqual(result["first_registration"]["parse_count"], 2)
        self.assertEqual(result["first_registration"]["future_registration_date_count"], 1)


class TestGroupAwareTargetEncoding(unittest.TestCase):
    def setUp(self) -> None:
        self.groups = np.repeat(np.arange(10), 3).astype(object)
        self.groups[-2:] = None
        self.X = pd.DataFrame(
            {
                "make_clean": np.repeat(["make_a", "make_b", "make_c", "make_d", "make_e"], 6),
                "model_clean": np.tile(["model_1", "model_2", "model_3"], 10),
            }
        )
        self.y = np.linspace(8.0, 12.0, len(self.X))

    def test_new_folds_keep_repeated_groups_together_and_are_reproducible(self) -> None:
        assignments = grouped_fold_assignments(self.groups, n_splits=5, random_state=37)
        self.assertTrue(np.array_equal(assignments, grouped_fold_assignments(self.groups, n_splits=5, random_state=37)))
        for group in range(10):
            self.assertEqual(len(set(assignments[self.groups == group])), 1)
        self.assertEqual(set(assignments), set(range(5)))
        folds = grouped_cv_indices(self.groups, n_splits=5, random_state=37)
        for fit_idx, validation_idx in folds:
            fit_groups = set(self.groups[fit_idx].tolist()) - {None}
            validation_groups = set(self.groups[validation_idx].tolist()) - {None}
            self.assertFalse(fit_groups & validation_groups)
        # Demonstrate that the old random row-KFold strategy can leak repeated groups.
        old_row_fold_overlap = False
        for fit_idx, validation_idx in KFold(n_splits=5, shuffle=True, random_state=42).split(self.X):
            fit_groups = set(self.groups[fit_idx].tolist()) - {None}
            validation_groups = set(self.groups[validation_idx].tolist()) - {None}
            old_row_fold_overlap |= bool(fit_groups & validation_groups)
        self.assertTrue(old_row_fold_overlap, "fixture must expose the previous row-wise leakage risk")

    def test_encoder_output_schema_unseen_category_and_missing_groups(self) -> None:
        encoder = GroupAwareTargetEncoder(n_splits=5, random_state=13)
        encoded = encoder.fit_transform(self.X, self.y, groups=self.groups)
        self.assertEqual(list(encoded.columns), list(self.X.columns))
        inference = pd.DataFrame({"make_clean": ["never_seen"], "model_clean": ["also_new"]})
        transformed = encoder.transform(inference)
        self.assertEqual(list(transformed.columns), list(self.X.columns))
        self.assertTrue(np.isfinite(transformed.to_numpy()).all())
        self.assertAlmostEqual(float(transformed.iloc[0, 0]), float(np.mean(self.y)), places=8)
        self.assertTrue(np.isfinite(encoded.to_numpy()).all())
        self.assertTrue(np.array_equal(
            grouped_fold_assignments(self.groups, n_splits=5, random_state=13),
            grouped_fold_assignments(self.groups, n_splits=5, random_state=13),
        ))

    def test_validation_targets_do_not_change_their_own_oof_encodings(self) -> None:
        fold_ids = grouped_fold_assignments(self.groups, n_splits=5, random_state=19)
        baseline = GroupAwareTargetEncoder(n_splits=5, random_state=19).fit_transform(
            self.X, self.y, groups=self.groups
        )
        for fold in range(5):
            changed_y = self.y.copy()
            validation_mask = fold_ids == fold
            changed_y[validation_mask] += 50_000.0
            changed = GroupAwareTargetEncoder(n_splits=5, random_state=19).fit_transform(
                self.X, changed_y, groups=self.groups
            )
            np.testing.assert_allclose(
                baseline.to_numpy()[validation_mask],
                changed.to_numpy()[validation_mask],
            )

    def test_group_input_is_mandatory_and_leakage_columns_are_rejected(self) -> None:
        encoder = GroupAwareTargetEncoder(n_splits=5)
        with self.assertRaises(TypeError):
            encoder.fit_transform(self.X, self.y)  # type: ignore[call-arg]
        bad = self.X.assign(seller_asking_price_eur=10_000)
        with self.assertRaisesRegex(ValueError, "forbidden"):
            encoder.fit_transform(bad, self.y, groups=self.groups)


class TestStage2AManifests(unittest.TestCase):
    def test_experiment_manifest_validation_and_no_overwrite(self) -> None:
        run = {
            "captured_at_utc": "2026-12-08T00:00:00+00:00",
            "git_commit": None,
            "git_dirty": None,
            "python_version": "3.11.9",
            "operating_system": "Windows",
            "package_versions": {"pytest": None},
        }
        manifest = create_experiment_manifest(
            experiment_id="stage2a-unit-test",
            module="Module 1",
            experiment_date=None,
            run_metadata=run,
            experiment_config=_example_experiment_config(),
        )
        self.assertEqual(serialize_experiment_manifest(manifest), serialize_experiment_manifest(manifest))
        with tempfile.TemporaryDirectory() as temp_dir:
            destination = Path(temp_dir) / "manifest.json"
            write_experiment_manifest(manifest, destination)
            with self.assertRaises(FileExistsError):
                write_experiment_manifest(manifest, destination)
            self.assertEqual(json.loads(destination.read_text(encoding="utf-8"))["experiment_id"], "stage2a-unit-test")

    def test_dataset_reference_portable_path_and_missing_package(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "data.bin").write_bytes(b"data")
            reference = dataset_reference(root / "data.bin", repository_root=root)
            self.assertEqual(reference["path"], "data.bin")
            self.assertNotIn(str(root), json.dumps(reference))
        metadata = capture_run_metadata(Path.cwd(), package_names=["package-that-does-not-exist-carwise"])
        self.assertIsNone(metadata["package_versions"]["package-that-does-not-exist-carwise"])
        self.assertNotIn("hostname", metadata)
        self.assertIn(metadata["git_dirty"], (True, False, None))

    def test_invalid_manifest_schema_and_nonportable_dataset_reference_rejected(self) -> None:
        run = {
            "captured_at_utc": "2026-12-08T00:00:00+00:00",
            "git_commit": None,
            "git_dirty": True,
            "python_version": "3.11.9",
            "operating_system": "Windows",
            "package_versions": {},
        }
        bad_config = _example_experiment_config()
        bad_config["dataset_references"] = [{"path": "C:/private/data.parquet", "size_bytes": 1, "sha256": "a" * 64}]
        with self.assertRaisesRegex(ValueError, "relative"):
            create_experiment_manifest(
                experiment_id="invalid-path",
                module="Module 1",
                experiment_date=None,
                run_metadata=run,
                experiment_config=bad_config,
            )
        with self.assertRaisesRegex(ValueError, "schema_version"):
            serialize_experiment_manifest({
                "schema_version": "99",
                "experiment_id": "invalid-schema",
                "module": "Module 1",
                "experiment_date": None,
                "run_metadata": run,
                "experiment_config": _example_experiment_config(),
            })

    def test_group_manifest_rejects_test_role_and_is_stable(self) -> None:
        groups = ["a", "a", "b", "b", "c", "c", "d", "d", "e", None]
        with self.assertRaises(ValueError):
            create_development_cv_manifest(
                groups,
                split_id="forbidden",
                dataset_path="data.parquet",
                dataset_sha256="a" * 64,
                partition_role="historical_test",
                n_splits=3,
            )
        manifest = create_development_cv_manifest(
            groups,
            split_id="dev-only",
            dataset_path="data.parquet",
            dataset_sha256="a" * 64,
            partition_role="development_train",
            n_splits=3,
            random_state=9,
            creation_timestamp_utc="2026-12-08T00:00:00+00:00",
        )
        self.assertTrue(manifest["development_only"])
        self.assertFalse(manifest["creates_final_test"])
        self.assertEqual(serialize_split_manifest(manifest), serialize_split_manifest(manifest))
        with self.assertRaisesRegex(ValueError, "exceeds unique groups"):
            grouped_fold_assignments(["only", "only"], n_splits=2)


class TestStage2AMetrics(unittest.TestCase):
    def test_overall_metrics_and_interval_outputs(self) -> None:
        report = compute_standardized_metrics(
            [100.0, 300.0],
            [110.0, 270.0],
            lower_eur=[100.0, 200.0],
            upper_eur=[120.0, 280.0],
        )
        self.assertEqual(report["mae_eur"], 20.0)
        self.assertAlmostEqual(report["rmse_eur"], np.sqrt(500.0))
        self.assertEqual(report["median_absolute_error_eur"], 20.0)
        self.assertEqual(report["interval_coverage_pct"], 50.0)
        self.assertEqual(report["mean_interval_width_eur"], 50.0)
        self.assertEqual(report["median_interval_width_eur"], 50.0)
        self.assertTrue(0 <= report["symmetric_mean_absolute_percentage_error_pct"] <= 200)

    def test_invalid_targets_predictions_and_intervals_raise(self) -> None:
        with self.assertRaisesRegex(ValueError, "targets"):
            compute_standardized_metrics([0.0], [1.0])
        with self.assertRaisesRegex(ValueError, "predictions"):
            compute_standardized_metrics([1.0, 2.0], [1.0, np.nan])
        with self.assertRaisesRegex(ValueError, "invalid"):
            compute_standardized_metrics([100.0], [100.0], lower_eur=[120.0], upper_eur=[110.0])
        single = compute_standardized_metrics([100.0], [110.0])
        self.assertIsNone(single["r2_log_price"])

    def test_segments_include_low_support_status_and_retrospective_label(self) -> None:
        metadata = pd.DataFrame(
            {
                "seller_country": ["DE", "DE", "FR", "FR"],
                "vehicle_age": [1, 4, None, 8],
                "mileage_km": [10_000, 220_000, None, 350_000],
                "make_clean": ["a", "a", "b", "b"],
                "model_clean": ["x", "y", "x", "z"],
                "power_hp": [100, None, 120, 140],
            }
        )
        y = np.asarray([9_000.0, 30_000.0, 70_000.0, 110_000.0])
        segments = build_standard_segment_frame(metadata, y)
        result = evaluate_standardized_segments(
            y,
            [9_500.0, 31_000.0, 68_000.0, 100_000.0],
            segments,
            groups=[1, 2, 3, 4],
            lower_eur=[8_000.0] * 4,
            upper_eur=[120_000.0] * 4,
            min_rows=1,
            min_groups=2,
        )
        low_support = result.loc[(result.dimension == "country") & (result.segment == "DE")].iloc[0]
        self.assertEqual(low_support.status, "reportable")
        singleton = result.loc[(result.dimension == "make_model") & (result.n_rows == 1)].iloc[0]
        self.assertEqual(singleton.status, "insufficient_evidence")
        self.assertTrue(pd.isna(singleton.mae_eur))
        price_segment = result.loc[result.dimension == "actual_price_range"].iloc[0]
        self.assertEqual(price_segment.diagnostic_scope, "retrospective_actual_price")

    def test_time_segmentation_requires_documented_semantics(self) -> None:
        metadata = pd.DataFrame({"first_seen_at": ["2026-10-01 00:00:00"]})
        with self.assertRaisesRegex(ValueError, "semantics"):
            build_standard_segment_frame(metadata, [100.0], time_column="first_seen_at")
        segments = build_standard_segment_frame(
            metadata,
            [100.0],
            time_column="first_seen_at",
            time_column_semantics="crawler first-observed timestamp, not original publication time",
        )
        self.assertEqual(segments.loc[0, "time_period"], "2026-10")


if __name__ == "__main__":
    unittest.main()
