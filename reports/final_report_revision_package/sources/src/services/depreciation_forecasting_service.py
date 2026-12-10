"""Cross-sectional conditional projections of future advertised prices.

This service reuses the saved Module 1 model with explicitly projected age and
mileage inputs. It does not estimate observed vehicle-level depreciation or
guaranteed resale value, and it does not produce a future prediction interval.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np
import pandas as pd


DEFAULT_HORIZONS = (1, 2, 3, 4, 5)
DEFAULT_ANNUAL_MILEAGE_KM = 15_000.0
MAX_FORECAST_HORIZON_YEARS = 5


def _finite_number(value: Any, label: str, *, minimum: float | None = None) -> float:
    if isinstance(value, (bool, np.bool_)):
        raise ValueError(f"{label} must be a finite number")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{label} must be a finite number") from exc
    if not math.isfinite(number) or (minimum is not None and number < minimum):
        suffix = f" greater than or equal to {minimum:g}" if minimum is not None else ""
        raise ValueError(f"{label} must be finite and{suffix}")
    return number


class DepreciationForecastingService:
    """Project advertised prices under future age and mileage assumptions.

    ``reference_frame`` supplies descriptive support limits from the project's
    processed listing pool. Age uses its observed min/max; mileage uses the
    central 1st–99th percentile range to avoid treating rare tails as routine
    forecast support. These are operational support checks, not uncertainty
    estimates or guarantees that every feature combination was observed.
    """

    def __init__(self, model_bundle: Mapping[str, Any], reference_frame: pd.DataFrame):
        required = {"feature_builder", "model"}
        missing = required - set(model_bundle)
        if missing:
            raise ValueError(f"Module 1 model bundle is missing keys: {sorted(missing)}")
        if not isinstance(reference_frame, pd.DataFrame):
            raise TypeError("reference_frame must be a pandas DataFrame")
        required_reference = {"vehicle_age", "mileage_km"}
        missing_reference = required_reference - set(reference_frame.columns)
        if missing_reference:
            raise ValueError(f"reference_frame is missing support columns: {sorted(missing_reference)}")
        self.feature_builder = model_bundle["feature_builder"]
        self.model = model_bundle["model"]

        age = pd.to_numeric(reference_frame.get("vehicle_age"), errors="coerce").dropna()
        mileage = pd.to_numeric(reference_frame.get("mileage_km"), errors="coerce").dropna()
        if age.empty or mileage.empty:
            raise ValueError("reference_frame must contain observed vehicle_age and mileage_km")
        self.support = {
            "vehicle_age_years": {
                "lower": float(age.min()),
                "upper": float(age.max()),
                "source": "processed similarity pool observed range",
            },
            "mileage_km": {
                "lower": float(mileage.quantile(0.01)),
                "upper": float(mileage.quantile(0.99)),
                "source": "processed similarity pool 1st–99th percentile",
            },
        }

    @staticmethod
    def _validated_horizons(horizons: Sequence[int]) -> tuple[int, ...]:
        if isinstance(horizons, (str, bytes)) or not isinstance(horizons, Sequence) or not horizons:
            raise ValueError("horizons must be a non-empty sequence of integer years")
        validated: list[int] = []
        for horizon in horizons:
            if isinstance(horizon, (bool, np.bool_)) or not isinstance(horizon, (int, np.integer)):
                raise ValueError("each forecast horizon must be an integer number of years")
            if not 1 <= int(horizon) <= MAX_FORECAST_HORIZON_YEARS:
                raise ValueError(f"forecast horizons must be between 1 and {MAX_FORECAST_HORIZON_YEARS} years")
            if int(horizon) in validated:
                raise ValueError("forecast horizons must not contain duplicates")
            validated.append(int(horizon))
        return tuple(sorted(validated))

    def forecast(
        self,
        vehicle_features: Mapping[str, Any],
        *,
        current_estimated_price_eur: Any | None = None,
        annual_mileage_km: Any | None = None,
        horizons: Sequence[int] = DEFAULT_HORIZONS,
    ) -> dict[str, Any]:
        """Return supported conditional projections and explicit assumptions."""
        if not isinstance(vehicle_features, Mapping):
            raise TypeError("vehicle_features must be a mapping")
        mileage_was_supplied = annual_mileage_km is not None
        annual_km = _finite_number(
            DEFAULT_ANNUAL_MILEAGE_KM if annual_mileage_km is None else annual_mileage_km,
            "annual_mileage_km",
            minimum=0.0,
        )
        years = self._validated_horizons(horizons)

        feature_only = {
            key: value for key, value in vehicle_features.items()
            if key not in {"price_eur", "asking_price_eur", "seller_asking_price_eur"}
        }
        current_x = self.feature_builder.transform_user_input(feature_only)
        age = _finite_number(current_x.iloc[0]["vehicle_age"], "vehicle_age", minimum=0.0)
        mileage = _finite_number(current_x.iloc[0]["mileage_km"], "mileage_km", minimum=0.0)

        if current_estimated_price_eur is None:
            current_log = float(np.asarray(self.model.predict(current_x), dtype=float).reshape(-1)[0])
            current_price = float(np.exp(current_log))
        else:
            current_price = _finite_number(
                current_estimated_price_eur, "current_estimated_price_eur", minimum=np.nextafter(0.0, 1.0)
            )

        age_range = self.support["vehicle_age_years"]
        km_range = self.support["mileage_km"]
        base_supported = age_range["lower"] <= age <= age_range["upper"] and km_range["lower"] <= mileage <= km_range["upper"]
        rows: list[dict[str, Any]] = []
        for horizon in years:
            projected_age = age + horizon
            projected_mileage = mileage + annual_km * horizon
            reasons = []
            if not age_range["lower"] <= projected_age <= age_range["upper"]:
                reasons.append("projected_age_outside_reference_support")
            if not km_range["lower"] <= projected_mileage <= km_range["upper"]:
                reasons.append("projected_mileage_outside_reference_support")

            row: dict[str, Any] = {
                "forecast_horizon_years": horizon,
                "projected_vehicle_age_years": projected_age,
                "projected_mileage_km": projected_mileage,
                "status": "unsupported_extrapolation" if reasons or not base_supported else "estimated",
                "unsupported_reasons": reasons or (["current_features_outside_reference_support"] if not base_supported else []),
                "estimated_future_advertised_price_eur": None,
                "estimated_value_change_eur": None,
                "estimated_depreciation_eur": None,
                "value_retained_pct": None,
                "annualized_value_change_pct": None,
            }
            if row["status"] == "estimated":
                projected_x = current_x.copy()
                projected_x.loc[:, "vehicle_age"] = projected_age
                projected_x.loc[:, "mileage_km"] = projected_mileage
                future_log = float(np.asarray(self.model.predict(projected_x), dtype=float).reshape(-1)[0])
                future_price = float(np.exp(future_log))
                if not math.isfinite(future_price) or future_price <= 0:
                    row["status"] = "unavailable"
                    row["unsupported_reasons"] = ["model_returned_invalid_projection"]
                else:
                    change = future_price - current_price
                    row.update({
                        "estimated_future_advertised_price_eur": future_price,
                        "estimated_value_change_eur": change,
                        "estimated_depreciation_eur": current_price - future_price,
                        "value_retained_pct": future_price / current_price * 100.0,
                        "annualized_value_change_pct": ((future_price / current_price) ** (1.0 / horizon) - 1.0) * 100.0,
                    })
            rows.append(row)

        supported_count = sum(row["status"] == "estimated" for row in rows)
        status = "available" if supported_count == len(rows) else ("partially_supported" if supported_count else "unsupported_extrapolation")
        return {
            "status": status,
            "methodology": "cross_sectional_conditional_projection",
            "current_estimated_advertised_price_eur": current_price,
            "assumptions": {
                "annual_mileage_km": annual_km,
                "forecast_horizons_years": list(years),
                "annual_mileage_is_user_supplied": mileage_was_supplied,
                "age_and_mileage_support": self.support,
            },
            "forecasts": rows,
            "uncertainty": None,
            "limitations": [
                "This is a cross-sectional conditional projection, not observed depreciation for the same vehicle over time.",
                "Future advertised prices are not guaranteed resale values or transaction prices.",
                "No future prediction interval is provided because coverage has not been validated for projected characteristics.",
                "The projection assumes the learned cross-sectional relationship remains relevant and does not model inflation or market shocks.",
                "The reference-support check is marginal; it does not guarantee joint support for every vehicle-feature combination.",
            ],
        }
