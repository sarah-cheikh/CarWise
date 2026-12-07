from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.services.depreciation_forecasting_service import DepreciationForecastingService


class _Builder:
    def transform_user_input(self, vehicle):
        row = dict(vehicle)
        if "vehicle_age" not in row:
            row["vehicle_age"] = 2026 - row["reg_year"]
        return pd.DataFrame([{
            "vehicle_age": float(row["vehicle_age"]),
            "mileage_km": float(row["mileage_km"]),
        }])


class _Model:
    def predict(self, X):
        price = 40_000 - 700 * X["vehicle_age"].to_numpy() - 0.04 * X["mileage_km"].to_numpy()
        return np.log(price)


@pytest.fixture
def service():
    reference = pd.DataFrame({
        "vehicle_age": np.tile(np.arange(0, 11), 100),
        "mileage_km": np.linspace(0, 300_000, 1100),
    })
    return DepreciationForecastingService(
        {"feature_builder": _Builder(), "model": _Model()}, reference
    )


def _vehicle(**updates):
    vehicle = {"make": "Volkswagen", "model": "Golf", "reg_year": 2023, "mileage_km": 45_000}
    vehicle.update(updates)
    return vehicle


def test_forecasts_project_age_and_mileage_and_report_assumptions(service):
    result = service.forecast(_vehicle(), current_estimated_price_eur=36_100, annual_mileage_km=15_000)
    assert result["status"] == "available"
    assert result["methodology"] == "cross_sectional_conditional_projection"
    assert [row["projected_vehicle_age_years"] for row in result["forecasts"]] == [4, 5, 6, 7, 8]
    assert [row["projected_mileage_km"] for row in result["forecasts"]] == [60_000, 75_000, 90_000, 105_000, 120_000]
    assert all(row["estimated_future_advertised_price_eur"] < 36_100 for row in result["forecasts"])
    assert result["assumptions"]["annual_mileage_is_user_supplied"] is True
    assert result["uncertainty"] is None


def test_default_mileage_is_explicit_and_forecast_uses_model_baseline(service):
    result = service.forecast(_vehicle(), horizons=(1, 3))
    assert result["assumptions"]["annual_mileage_km"] == 15_000
    assert result["assumptions"]["annual_mileage_is_user_supplied"] is False
    assert result["current_estimated_advertised_price_eur"] == pytest.approx(40_000 - 700 * 3 - 0.04 * 45_000)
    assert [row["forecast_horizon_years"] for row in result["forecasts"]] == [1, 3]


def test_forecasts_mark_age_and_mileage_extrapolation_as_unsupported(service):
    result = service.forecast(_vehicle(reg_year=2016, mileage_km=290_000), annual_mileage_km=20_000, horizons=(1, 2))
    assert result["status"] == "unsupported_extrapolation"
    assert all(row["status"] == "unsupported_extrapolation" for row in result["forecasts"])
    assert result["forecasts"][0]["estimated_future_advertised_price_eur"] is None
    assert "projected_age_outside_reference_support" in result["forecasts"][0]["unsupported_reasons"]
    assert "projected_mileage_outside_reference_support" in result["forecasts"][0]["unsupported_reasons"]


@pytest.mark.parametrize("horizons", [(), (0,), (6,), (1.5,), (True,), (1, 1), "3"])
def test_invalid_forecast_horizons_are_rejected(service, horizons):
    with pytest.raises(ValueError):
        service.forecast(_vehicle(), horizons=horizons)


@pytest.mark.parametrize("annual_mileage", [-1, float("nan"), float("inf"), True, "unknown"])
def test_invalid_annual_mileage_is_rejected(service, annual_mileage):
    with pytest.raises(ValueError):
        service.forecast(_vehicle(), annual_mileage_km=annual_mileage)


def test_missing_current_mileage_is_rejected(service):
    with pytest.raises((TypeError, ValueError)):
        service.forecast(_vehicle(mileage_km=None))
