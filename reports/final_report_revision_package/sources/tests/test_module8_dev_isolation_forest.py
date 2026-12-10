"""Focused synthetic tests for the development-only M8 Isolation Forest runner."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
from sklearn.ensemble import IsolationForest as SklearnIsolationForest

import src.evaluation.module8_dev_isolation_forest as m8
from src.evaluation.module1_stage2b_runner import FrozenDevelopment


def _make_frame() -> tuple[pd.DataFrame, np.ndarray]:
    rows = []
    assignments = []
    fold_sizes = {0: 4, 1: 12, 2: 12, 3: 4, 4: 4}
    row_id = 0
    for fold, count in fold_sizes.items():
        for j in range(count):
            make = "Lamborghini" if fold == 0 else ("Ford" if j % 2 == 0 else "Toyota")
            rows.append(
                {
                    "id": f"listing_{row_id}",
                    "normalized_listing_group_id": row_id,
                    "make": make,
                    "model": "Test Model" if fold else "Unseen Model",
                    "make_clean": make.casefold(),
                    "model_clean": "test model" if fold else "unseen model",
                    "version": "base",
                    "reg_year": 2016 + (j % 4),
                    "vehicle_age": 10 - (j % 4),
                    "mileage_km": 1_000 + row_id * 100,
                    "power_hp": 100 + (j % 4) * 20,
                    "price_eur": 10_000 + row_id * 100,
                    "fuel": "Petrol",
                    "fuel_std": "petrol",
                    "transmission": "Manual",
                    "transmission_std": "manual",
                    "body_type": "Hatchback",
                    "body_type_std": "hatchback",
                    "seller_country": "DE",
                    "source_site": "synthetic",
                }
            )
            assignments.append(fold)
            row_id += 1
    return pd.DataFrame(rows), np.asarray(assignments, dtype=np.int64)


def _frozen(frame: pd.DataFrame, assignments: np.ndarray) -> FrozenDevelopment:
    folds = []
    for fold in range(5):
        part = frame.loc[assignments == fold]
        folds.append(
            {
                "fold": fold,
                "validation_rows": len(part),
                "validation_groups": int(part.normalized_listing_group_id.nunique()),
            }
        )
    return FrozenDevelopment(
        frame=frame,
        assignments=assignments,
        manifest={},
        split_manifest={"folds": folds, "fold_assignment_sha256": "a" * 64},
        manifest_sha256="b" * 64,
        split_manifest_sha256="c" * 64,
        dataset_sha256="d" * 64,
    )


def _install_run_mocks(monkeypatch, frozen: m8.FrozenDevelopment) -> None:
    monkeypatch.setattr(m8, "load_frozen_development", lambda _root: frozen)
    monkeypatch.setattr(m8, "_sha", lambda _path: "e" * 64)
    monkeypatch.setattr(
        m8,
        "_calibrate_m3",
        lambda reference, _calibration, _seed: {
            "finder": SimpleNamespace(pool=pd.DataFrame()),
            "policy": {"status": "insufficient_calibration_evidence"},
            "reference_groups": int(reference.normalized_listing_group_id.nunique()),
            "reference_rows": len(reference),
        },
    )

    def no_comparables(row, _finder, _country_finders, _policy):
        result = {column: None for column in m8.INVESTIGATION_COLUMNS}
        result.update(
            candidate_id=row["id"],
            normalized_listing_group_id=row["normalized_listing_group_id"],
            valid_comparable_count=0,
            outcome="insufficient_evidence",
            group_overlap=False,
            duplicate_group_count=0,
            country_restricted=False,
        )
        return result

    monkeypatch.setattr(m8, "_investigate", no_comparables)


@pytest.mark.parametrize("candidate_rows", [4, 0])
def test_runner_fits_both_configs_with_training_only_preprocessing_and_thresholds(
    tmp_path, monkeypatch, candidate_rows
) -> None:
    frame, assignments = _make_frame()
    if candidate_rows == 0:
        keep = assignments != 0
        frame, assignments = frame.loc[keep].reset_index(drop=True), assignments[keep]
    frozen = _frozen(frame, assignments)
    _install_run_mocks(monkeypatch, frozen)

    original_encoder = m8._FeatureEncoder
    encoders = []

    class SpyEncoder(original_encoder):
        def fit_transform(self, train, price_aware):
            matrix = super().fit_transform(train, price_aware)
            self.seen_training_ids = set(train.id)
            self.fitted_categories = [set(map(str, values)) for values in self.encoder.categories_]
            self.fitted_numeric_statistics = self.numeric_imputer.statistics_.copy()
            encoders.append(self)
            return matrix

    monkeypatch.setattr(m8, "_FeatureEncoder", SpyEncoder)
    forests = []

    class SpyForest:
        def __init__(self, **kwargs):
            self.model = SklearnIsolationForest(**kwargs)
            self.train_scores = None
            self.candidate_scores = None
            forests.append(self)

        def fit(self, matrix):
            self.train_rows = matrix.shape[0]
            self.model.fit(matrix)
            return self

        def score_samples(self, matrix):
            scores = self.model.score_samples(matrix)
            anomaly_scores = -scores
            if matrix.shape[0] == self.train_rows and self.train_scores is None:
                self.train_scores = anomaly_scores.copy()
            else:
                self.candidate_scores = anomaly_scores.copy()
            return scores

    monkeypatch.setattr(m8, "IsolationForest", SpyForest)
    output = m8.run_experiment(tmp_path, run_id=f"synthetic-{candidate_rows}")

    assert len(encoders) == 2
    assert len(forests) == 2
    training = frame.loc[np.isin(assignments, [1, 2])]
    for encoder in encoders:
        assert encoder.seen_training_ids == set(training.id)
        assert "lamborghini" not in encoder.fitted_categories[0]
        assert encoder.fitted_numeric_statistics[1] == pytest.approx(training.mileage_km.median())
    assert all(forest.train_scores is not None for forest in forests)
    assert all(
        forest.candidate_scores is None if candidate_rows == 0 else len(forest.candidate_scores) == candidate_rows
        for forest in forests
    )

    sensitivity = pd.read_csv(output / "sensitivity_analysis.csv")
    assert set(sensitivity.configuration) == {"specification_only", "price_aware"}
    assert set(sensitivity.training_rows) == {24}
    assert set(sensitivity.candidate_rows) == {candidate_rows}
    for forest, configuration in zip(forests, ("specification_only", "price_aware")):
        rows = sensitivity.loc[sensitivity.configuration == configuration]
        for row in rows.itertuples():
            expected = np.quantile(forest.train_scores, 1-row.contamination, method="higher")
            assert row.training_score_threshold == pytest.approx(expected)
            expected_flags = (
                int(np.sum(forest.candidate_scores >= expected)) if candidate_rows else 0
            )
            assert row.candidate_flagged_count == expected_flags
            assert row.candidate_flagged_rate == pytest.approx(
                expected_flags / candidate_rows if candidate_rows else 0.0
            )

    metadata = json.loads((output / "run_metadata.json").read_text(encoding="utf-8"))
    assert metadata["status"] == "completed"
    assert metadata["group_separation_checks"]["passed"] is True
    assert all(
        check["intersecting_groups"] == 0
        for check in metadata["group_separation_checks"]["pairwise_role_overlap"].values()
    )
    assert set(metadata["flag_overlap_by_contamination"]) == {"0.005", "0.010", "0.020"}
    anomaly = pd.read_csv(output / "anomaly_results.csv")
    assert len(anomaly) == candidate_rows


def test_runner_rejects_training_candidate_group_overlap(tmp_path, monkeypatch) -> None:
    frame, assignments = _make_frame()
    frame.loc[assignments == 0, "normalized_listing_group_id"] = 4
    frozen = _frozen(frame, assignments)
    _install_run_mocks(monkeypatch, frozen)

    class MustNotFit:
        def __init__(self):
            pytest.fail("feature preprocessing started before the group check")

    monkeypatch.setattr(m8, "_FeatureEncoder", MustNotFit)
    with pytest.raises(AssertionError, match="split groups overlap"):
        m8.run_experiment(tmp_path, run_id="overlap")


def test_thresholds_and_overlap_metrics_use_the_expected_counts() -> None:
    training_scores = np.array([0.1, 0.2, 0.3, 0.4])
    thresholds = m8._training_score_thresholds(training_scores)
    assert thresholds == {
        "0.005": 0.4,
        "0.01": 0.4,
        "0.02": 0.4,
    }
    comparison = m8._compare_flag_sets(
        [True, True, False, False, False],
        [True, False, True, False, False],
    )
    assert comparison == {
        "both": 1,
        "specification_only": 1,
        "price_aware_only": 1,
        "neither": 2,
        "jaccard": pytest.approx(1/3),
        "overlap_of_specification_flags": pytest.approx(0.5),
        "overlap_of_price_aware_flags": pytest.approx(0.5),
    }
    assert m8._compare_flag_sets([], []) == {
        "both": 0,
        "specification_only": 0,
        "price_aware_only": 0,
        "neither": 0,
        "jaccard": None,
        "overlap_of_specification_flags": None,
        "overlap_of_price_aware_flags": None,
    }
    with pytest.raises(ValueError, match="same length"):
        m8._compare_flag_sets([True], [True, False])


def _candidate_row() -> pd.Series:
    return pd.Series(
        {
            "id": "candidate",
            "normalized_listing_group_id": 999,
            "make_clean": "ford",
            "model_clean": "focus",
            "make": "Ford",
            "model": "Focus",
            "reg_year": 2020,
            "vehicle_age": 6,
            "mileage_km": 40_000,
            "power_hp": 120,
            "price_eur": 350,
            "fuel": "Petrol",
            "fuel_std": "petrol",
            "transmission": "Manual",
            "transmission_std": "manual",
            "body_type": "Hatchback",
            "body_type_std": "hatchback",
            "seller_country": "DE",
        }
    )


def _neighbors(*, count=6, distance=0.05, coverage=1.0) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "normalized_listing_group_id": np.arange(10, 10+count),
            "seller_country": ["DE"] * count,
            "price_eur": np.arange(100, 100+count*100, 100, dtype=float),
            "distance": [distance] * count,
            "feature_coverage": [coverage] * count,
        }
    )


def _install_fake_finder(monkeypatch, neighbors: pd.DataFrame, countries=("DE", "FR")):
    all_pool = pd.DataFrame(
        {
            "id": [f"ref_{i}" for i in range(len(countries))],
            "normalized_listing_group_id": [10+i for i in range(len(countries))],
            "seller_country": list(countries),
        }
    )
    instances = []

    class FakeFinder:
        def __init__(self, pool, **_kwargs):
            self.pool = pool.reset_index(drop=True)
            self.calls = []
            instances.append(self)

        def query(self, _vehicle, **kwargs):
            self.calls.append(kwargs)
            returned = neighbors.loc[
                neighbors.normalized_listing_group_id != kwargs.get("exclude_group_id")
            ].copy()
            return SimpleNamespace(verified_neighbors=returned, status_code="moderate")

    monkeypatch.setattr(m8, "SimilarListingFinder", FakeFinder)
    return FakeFinder(all_pool), instances


def test_m3_excludes_candidate_group_and_uses_same_country(monkeypatch) -> None:
    neighbors = _neighbors()
    neighbors.loc[0, "normalized_listing_group_id"] = 999
    base, instances = _install_fake_finder(monkeypatch, neighbors)
    policy = {
        "status": "calibrated",
        "minimum_similarity_distance": 0.1,
        "minimum_feature_coverage": 1.0,
    }
    result = m8._investigate(_candidate_row(), base, {}, policy)
    query_finder = instances[-1]

    assert query_finder.pool.seller_country.tolist() == ["DE"]
    assert query_finder.calls[0]["exclude_group_id"] == 999
    assert result["country_restricted"] is True
    assert result["group_overlap"] is False
    assert result["duplicate_group_count"] == 0
    assert result["valid_comparable_count"] == 5
    assert result["median"] == pytest.approx(400)
    assert result["outcome"] == "evidence_sufficient_currency_provenance_unresolved"


@pytest.mark.parametrize(
    ("neighbors", "expected"),
    [
        (_neighbors(count=4), "insufficient_evidence"),
        (_neighbors(distance=0.2), "insufficient_evidence_similarity_or_coverage"),
        (_neighbors(coverage=0.5), "insufficient_evidence_similarity_or_coverage"),
    ],
)
def test_m3_requires_comparables_and_both_calibrated_gates(monkeypatch, neighbors, expected) -> None:
    base, _ = _install_fake_finder(monkeypatch, neighbors)
    policy = {
        "status": "calibrated",
        "minimum_similarity_distance": 0.1,
        "minimum_feature_coverage": 1.0,
    }
    result = m8._investigate(_candidate_row(), base, {}, policy)
    assert result["outcome"] == expected
    if expected != "evidence_sufficient_currency_provenance_unresolved":
        assert result["median"] is None


def test_m3_missing_country_or_reference_returns_insufficient_evidence(monkeypatch) -> None:
    base, instances = _install_fake_finder(monkeypatch, _neighbors(), countries=())
    no_reference = m8._investigate(_candidate_row(), base, {}, {"status": "calibrated"})
    assert no_reference["outcome"] == "insufficient_evidence_no_same_country_reference"
    assert len(instances) == 1  # only the supplied empty-pool finder was created

    unknown_country = _candidate_row()
    unknown_country["seller_country"] = pd.NA
    missing_country = m8._investigate(unknown_country, base, {}, {"status": "calibrated"})
    assert missing_country["outcome"] == "insufficient_evidence_seller_country_missing"


def test_empty_reference_cannot_calibrate_m3() -> None:
    frame, assignments = _make_frame()
    calibration = frame.loc[assignments == 3]
    empty_reference = pd.DataFrame(columns=m8.POOL_COLUMNS)
    result = m8._calibrate_m3(empty_reference, calibration, seed=7)
    assert result["reference_groups"] == 0
    assert result["policy"]["status"] == "insufficient_calibration_evidence"
    assert result["policy"]["minimum_similarity_distance"] is None
