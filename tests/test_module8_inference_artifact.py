from __future__ import annotations

import copy
import json
from pathlib import Path
import sys

import joblib
import numpy as np
import pandas as pd
import pytest
import sklearn

from src.evaluation.module1_stage2b_runner import load_frozen_development
from src.evaluation.module8_dev_isolation_forest import EXPERIMENT_COLUMNS, ROLE_FOLDS
from src.evaluation.module8_inference_artifact import (
    load_artifact,
    score_configuration_a,
    validate_artifact,
)

ROOT = Path(__file__).resolve().parents[1]
ARTIFACT_CHOICES = (
    (
        ROOT / "models" / "module8_configuration_a_v1_carwise_sklearn_1_9_1.joblib",
        ROOT / "reports" / "experiments" / "module8-inference-artifact-carwise-sklearn-1.9.1-20261210" / "artifact_metadata.json",
    ),
    (
        ROOT / "models" / "module8_configuration_a_v1.joblib",
        ROOT / "reports" / "experiments" / "module8-inference-artifact-20261210T141340Z" / "artifact_metadata.json",
    ),
)


def _runtime_artifact_path() -> Path:
    python_version = sys.version.split()[0]
    for artifact_path, metadata_path in ARTIFACT_CHOICES:
        if not artifact_path.exists() or not metadata_path.exists():
            continue
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        versions = metadata.get("dependency_versions", {})
        if versions.get("scikit_learn") == sklearn.__version__ and str(versions.get("python", "")).startswith(python_version):
            return artifact_path
    return ARTIFACT_CHOICES[0][0]


ARTIFACT_PATH = _runtime_artifact_path()
EXPERIMENT_DIR = ROOT / "reports" / "experiments" / "module8-dev-isolation-forest-20261210T114859Z"


@pytest.fixture(scope="module")
def artifact():
    if not ARTIFACT_PATH.exists():
        pytest.skip("Configuration A artifact has not been built")
    return load_artifact(ARTIFACT_PATH)


def test_artifact_loads_with_configuration_a_schema(artifact):
    validate_artifact(artifact)
    assert artifact["uses_advertised_price"] is False
    assert artifact["ordered_feature_schema"] == artifact["feature_encoder"].feature_names
    assert len(artifact["ordered_feature_schema"]) == artifact["isolation_forest"].n_features_in_
    assert artifact["threshold_status"] == "unapproved_for_serving; metadata only; no inference flag is produced"


def test_packaged_pipeline_reproduces_saved_candidate_scores(artifact):
    frozen = load_frozen_development(ROOT)
    candidates = frozen.frame.loc[
        np.isin(frozen.assignments, ROLE_FOLDS["candidate_test"]), EXPERIMENT_COLUMNS
    ].head(32)
    expected = pd.read_csv(EXPERIMENT_DIR / "anomaly_results.csv", nrows=len(candidates))
    observed = [score_configuration_a(artifact, row) for row in candidates.to_dict("records")]
    np.testing.assert_array_equal(candidates.id.astype(str), expected.id.astype(str))
    np.testing.assert_allclose(observed, expected.specification_only_anomaly_score, rtol=1e-12, atol=1e-12)


def test_advertised_price_is_not_an_inference_feature(artifact):
    vehicle = {
        "make": "land rover", "model": "range rover evoque", "reg_year": 2019,
        "mileage_km": 165194, "power_hp": 150, "fuel": "Diesel",
        "transmission": "Automatic", "body_type": "SUV", "seller_country": "DE",
        "price_eur": 13980,
    }
    changed_price = {**vehicle, "price_eur": 1e12, "advertised_price": -1, "asking_price": 0}
    assert score_configuration_a(artifact, vehicle) == score_configuration_a(artifact, changed_price)


def test_missing_and_unseen_categories_are_supported(artifact):
    vehicle = {
        "make": "previously unseen marque", "model": "unseen model variant", "reg_year": 2022,
        "mileage_km": 42000, "power_hp": 110, "fuel": "unseen fuel",
        "transmission": "unseen transmission", "body_type": "unseen body", "seller_country": "ZZ",
    }
    assert np.isfinite(score_configuration_a(artifact, vehicle))
    vehicle.update({"fuel": None, "transmission": None, "body_type": None, "seller_country": None})
    assert np.isfinite(score_configuration_a(artifact, vehicle))


def test_missing_numeric_values_are_imputed_safely(artifact):
    vehicle = {
        "make": "toyota", "model": "corolla", "reg_year": None,
        "vehicle_age": None, "mileage_km": None, "power_hp": None,
        "fuel": None, "transmission": None, "body_type": None, "seller_country": None,
    }
    assert np.isfinite(score_configuration_a(artifact, vehicle))


@pytest.mark.parametrize("vehicle", [
    {"model": "corolla"},
    {"make": "toyota", "model": "corolla", "mileage_km": "not-a-number"},
    {"make": "toyota", "model": "corolla", "mileage_km": -1},
    pd.DataFrame([{"make": "toyota", "model": "corolla"}, {"make": "toyota", "model": "yaris"}]),
    "not a vehicle",
])
def test_invalid_inputs_are_rejected(artifact, vehicle):
    with pytest.raises((TypeError, ValueError)):
        score_configuration_a(artifact, vehicle)


def test_inconsistent_feature_schema_is_rejected(artifact):
    corrupt = copy.copy(artifact)
    corrupt["ordered_feature_schema"] = list(artifact["ordered_feature_schema"][:-1])
    with pytest.raises(ValueError, match="schema"):
        validate_artifact(corrupt)


def test_artifact_serialization_round_trip(artifact, tmp_path):
    path = tmp_path / "round-trip.joblib"
    joblib.dump(artifact, path)
    restored = load_artifact(path)
    vehicle = {"make": "volkswagen", "model": "golf", "reg_year": 2020, "mileage_km": 30000, "power_hp": 130}
    assert score_configuration_a(restored, vehicle) == score_configuration_a(artifact, vehicle)
