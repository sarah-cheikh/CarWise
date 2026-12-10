"""Load and score the versioned, price-excluding M8 Configuration A artifact.

This module deliberately returns a continuous anomaly score only. It does not
select a serving threshold or produce user-facing anomaly flags.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

ARTIFACT_VERSION = 1
CONFIGURATION_ID = "A_vehicle_and_listing_context_without_price"
RAW_FEATURES = (
    "make", "model", "reg_year", "vehicle_age", "mileage_km", "power_hp",
    "fuel", "fuel_std", "transmission", "transmission_std", "body_type",
    "body_type_std", "seller_country",
)


def _vehicle_frame(vehicle: Mapping[str, Any] | pd.DataFrame) -> pd.DataFrame:
    if isinstance(vehicle, pd.DataFrame):
        frame = vehicle.copy()
    elif isinstance(vehicle, Mapping):
        frame = pd.DataFrame([dict(vehicle)])
    else:
        raise TypeError("vehicle input must be a mapping or DataFrame")
    if len(frame) != 1:
        raise ValueError("exactly one vehicle input is required")
    if not {"make", "model"}.issubset(frame.columns):
        raise ValueError("make and model are required")
    for key in ("make", "model"):
        if pd.isna(frame.iloc[0][key]) or not str(frame.iloc[0][key]).strip():
            raise ValueError(f"{key} is required")

    # Explicitly whitelist Configuration A's raw input fields. In particular,
    # listing prices and arbitrary extra columns never reach preprocessing.
    frame = frame.reindex(columns=[column for column in RAW_FEATURES if column in frame.columns])
    for column in ("reg_year", "vehicle_age", "mileage_km", "power_hp"):
        if column not in frame:
            continue
        value = frame.iloc[0][column]
        if pd.isna(value) or (isinstance(value, str) and not value.strip()):
            frame[column] = np.nan
            continue
        try:
            number = float(value)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError(f"{column} must be numeric or missing") from exc
        if not math.isfinite(number):
            raise ValueError(f"{column} must be finite or missing")
        if column in {"reg_year", "vehicle_age", "mileage_km"} and number < 0:
            raise ValueError(f"{column} cannot be negative")
        frame[column] = number
    return frame


def validate_artifact(artifact: Mapping[str, Any]) -> None:
    if artifact.get("artifact_version") != ARTIFACT_VERSION:
        raise ValueError("unsupported M8 artifact version")
    if artifact.get("configuration_id") != CONFIGURATION_ID:
        raise ValueError("artifact is not Configuration A")
    if artifact.get("uses_advertised_price") is not False:
        raise ValueError("Configuration A artifact must exclude advertised price")
    encoder = artifact.get("feature_encoder")
    forest = artifact.get("isolation_forest")
    schema = artifact.get("ordered_feature_schema")
    if encoder is None or forest is None or not schema:
        raise ValueError("artifact is missing fitted preprocessing, model, or schema")
    if list(schema) != list(encoder.feature_names):
        raise ValueError("artifact feature schema does not match fitted preprocessing")
    if len(schema) != forest.n_features_in_:
        raise ValueError("artifact feature schema does not match fitted Isolation Forest")


def load_artifact(path: str | Path) -> dict[str, Any]:
    artifact = joblib.load(Path(path))
    if not isinstance(artifact, dict):
        raise ValueError("invalid M8 artifact payload")
    validate_artifact(artifact)
    return artifact


def score_configuration_a(artifact: Mapping[str, Any], vehicle: Mapping[str, Any] | pd.DataFrame) -> float:
    """Return -score_samples for one vehicle; larger scores mean more unusual."""
    validate_artifact(artifact)
    frame = _vehicle_frame(vehicle)
    matrix = artifact["feature_encoder"].transform(frame, price_aware=False)
    if matrix.shape[1] != len(artifact["ordered_feature_schema"]):
        raise ValueError("transformed feature schema width differs from artifact")
    score = float(-artifact["isolation_forest"].score_samples(matrix)[0])
    if not math.isfinite(score):
        raise ValueError("M8 produced a non-finite anomaly score")
    return score
