from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from src.services import carwise_service


class _FeatureBuilder:
    def __init__(self):
        self.inputs = []

    def transform_user_input(self, vehicle):
        self.inputs.append(dict(vehicle))
        row = dict(vehicle)
        if "vehicle_age" not in row and "reg_year" in row:
            row["vehicle_age"] = 2026 - float(row["reg_year"])
        return pd.DataFrame([row])


class _Model:
    def __init__(self):
        self.inputs = []

    def predict(self, X):
        self.inputs.append(X.copy())
        return np.array([np.log(24_000.0)])


class _Conformal:
    def __init__(self):
        self.inputs = []

    def predict_intervals(self, pred_log):
        self.inputs.append(np.asarray(pred_log).copy())
        return (
            np.array([np.log(18_000.0)]),
            np.array([np.log(32_000.0)]),
            np.array([18_000.0]),
            np.array([32_000.0]),
        )


def _similarity_result(*, status="moderate evidence", status_code="moderate"):
    verified = pd.DataFrame({"id": ["verified-1"], "price_eur": [22_500.0]})
    exploratory = pd.DataFrame({"id": ["exploratory-1"], "price_eur": [23_000.0]})
    return SimpleNamespace(
        status=status,
        status_code=status_code,
        verified_neighbors=verified,
        exploratory_neighbors=exploratory,
        price_stats={"n": 5, "median": 22_500.0} if status_code == "moderate" else None,
        price_estimate_eligible=status_code == "moderate",
        evidence={"verified_returned": len(verified)},
        reasons=(),
    )


@pytest.fixture
def service_factory(monkeypatch):
    created = {}

    class _Finder:
        def __init__(self, pool):
            created["pool"] = pool
            self.queries = []
            self.result = _similarity_result()
            self.error = None
            created["finder"] = self

        def query(self, vehicle, **kwargs):
            self.queries.append((dict(vehicle), kwargs))
            if self.error is not None:
                raise self.error
            return self.result

    class _MarketPatterns:
        error = None

        def retrieve_patterns(self, vehicle):
            created.setdefault("market_inputs", []).append(dict(vehicle))
            if self.error is not None:
                raise self.error
            return {"status": "matched", "test_marker": True}

    builder, model, conformal = _FeatureBuilder(), _Model(), _Conformal()
    bundle = {
        "feature_builder": builder,
        "model": model,
        "conformal": conformal,
        "smearing_factor": 1.25,
    }
    created.update(bundle=bundle, builder=builder, model=model, conformal=conformal)
    created["market_patterns"] = _MarketPatterns()
    monkeypatch.setattr(carwise_service.joblib, "load", lambda path: created.setdefault("loaded", []).append(path) or bundle)
    monkeypatch.setattr(carwise_service.pd, "read_parquet", lambda path: created.setdefault("read", []).append(path) or pd.DataFrame({
        "make_clean": ["x", "x"], "vehicle_age": [0.0, 10.0], "mileage_km": [0.0, 200_000.0],
    }))
    monkeypatch.setattr(carwise_service, "SimilarListingFinder", _Finder)

    def create():
        return carwise_service.CarWiseService(
            "fake-model.joblib", "fake-pool.parquet", created["market_patterns"]
        )

    return create, created


def _vehicle(**overrides):
    vehicle = {
        "make": "Volkswagen", "model": "Golf", "reg_year": 2021,
        "mileage_km": 45_000, "power_hp": 150,
        "fuel": "Petrol", "transmission": "Manual",
        "body_type": "Hatchback", "seller_country": "DE",
    }
    vehicle.update(overrides)
    return vehicle


def test_normal_vehicle_returns_median_prediction_interval_and_comparables(service_factory):
    create, state = service_factory
    service = create()
    result = service.evaluate_vehicle(_vehicle())

    regression = result["regression_result"]
    assert regression["point_prediction_eur"] == pytest.approx(24_000.0)
    assert regression["point_prediction_kind"] == "conditional_median"
    assert regression["prediction_interval_90_eur"] == {"lower": 18_000.0, "upper": 32_000.0}
    assert result["comparative_result"]["similarity_result"] is not state["finder"].result
    assert result["comparative_result"]["similarity_result"].status == state["finder"].result.status
    assert result["comparative_result"]["price_stats"] is None
    assert result["comparative_result"]["price_evidence"]["status"] == "insufficient"
    assert result["comparative_result"]["verified_neighbors"]["id"].tolist() == ["verified-1"]
    assert result["comparative_result"]["verified_neighbors"]["price_eur"].isna().all()
    assert result["market_patterns_result"] == {"status": "matched", "test_marker": True}
    assert result["depreciation_result"]["methodology"] == "cross_sectional_conditional_projection"
    assert result["deal_intelligence_result"]["current_deal_assessment"]["status"] == result["deal_intelligence_result"]["status"]
    assert result["deal_intelligence_result"]["future_ownership_outlook"]["status"] == "available"
    service.evaluate_vehicle(_vehicle())
    assert len(state["loaded"]) == len(state["read"]) == 1


def test_insufficient_evidence_keeps_module1_result_when_technical_features_are_missing(service_factory):
    create, state = service_factory
    service = create()
    state["finder"].result = _similarity_result(status="insufficient evidence", status_code="insufficient")
    vehicle = _vehicle()
    vehicle.pop("fuel")
    vehicle["body_type"] = None

    result = service.evaluate_vehicle(vehicle)

    assert result["regression_result"]["point_prediction_eur"] == pytest.approx(24_000.0)
    assert result["comparative_result"]["status_code"] == "insufficient"
    queried = state["finder"].queries[-1][0]
    assert "fuel" not in queried and queried["body_type"] is None


def test_module3_query_error_preserves_module1_result_and_returns_structured_error(service_factory, caplog):
    create, state = service_factory
    service = create()
    state["finder"].error = RuntimeError("synthetic retrieval failure")

    with caplog.at_level("ERROR", logger=carwise_service.__name__):
        result = service.evaluate_vehicle(_vehicle())

    regression = result["regression_result"]
    assert regression["point_prediction_eur"] == pytest.approx(24_000.0)
    assert regression["prediction_interval_90_eur"] == {"lower": 18_000.0, "upper": 32_000.0}
    comparative = result["comparative_result"]
    assert comparative["similarity_result"] is None
    assert comparative["status_code"] == "error"
    assert "Module 3 comparison failed" in comparative["status"]
    assert comparative["price_stats"] is None
    assert comparative["price_estimate_eligible"] is False
    assert comparative["verified_neighbors"].empty
    assert comparative["exploratory_neighbors"].empty
    assert comparative["evidence"] == {}
    assert comparative["reasons"] == ("module3_query_failed",)
    assert "Module 3 similarity query failed" in caplog.text


@pytest.mark.parametrize("horsepower", [0, 10, 1000, 1200, "not-a-number"])
def test_invalid_horsepower_is_missing_for_both_modules(service_factory, horsepower):
    create, state = service_factory
    service = create()
    service.evaluate_vehicle(_vehicle(power_hp=horsepower))

    assert state["builder"].inputs[-1]["power_hp"] is None
    assert state["finder"].queries[-1][0]["power_hp"] is None
    assert state["market_inputs"][-1]["power_hp"] == horsepower


@pytest.mark.parametrize("identity", [{"make": None, "model": None}, {"make": "Unknown", "model": "Unknown"}])
def test_missing_or_unmatched_family_does_not_suppress_module1(service_factory, identity):
    create, state = service_factory
    service = create()
    no_family = _similarity_result(status="insufficient evidence", status_code="insufficient")
    no_family.reasons = ("no_family_candidates",)
    state["finder"].result = no_family
    vehicle = _vehicle(**identity)

    result = service.evaluate_vehicle(vehicle)

    assert result["regression_result"]["point_prediction_eur"] == pytest.approx(24_000.0)
    assert result["comparative_result"]["status_code"] == "insufficient"


def test_seller_asking_price_is_separate_and_never_passed_to_modules(service_factory):
    create, state = service_factory
    service = create()
    vehicle = _vehicle(price_eur=1, seller_asking_price_eur=2, asking_price_eur=3)

    result = service.evaluate_vehicle(vehicle, seller_asking_price_eur=25_000.0)

    assert result["seller_asking_price_eur"] == 25_000.0
    for query in (state["builder"].inputs[-1], state["finder"].queries[-1][0], state["market_inputs"][-1]):
        assert not {
            "price_eur", "asking_price_eur", "seller_asking_price_eur", "asking_price", "currency",
        }.intersection(query)


def test_outputs_remain_independent_and_exclude_group_is_forwarded(service_factory):
    create, state = service_factory
    service = create()
    state["finder"].result = _similarity_result()

    result = service.evaluate_vehicle(_vehicle(), exclude_group_id="known-group")

    assert result["regression_result"]["point_prediction_eur"] == pytest.approx(24_000.0)
    assert result["comparative_result"]["price_stats"] is None
    assert result["comparative_result"]["price_evidence"]["eligible"] is False
    assert result["regression_result"]["point_prediction_eur"] == pytest.approx(24_000.0)
    assert state["finder"].queries[-1][1]["exclude_group_id"] == "known-group"


def test_market_patterns_error_does_not_change_module1_or_module3_results(service_factory):
    create, state = service_factory
    service = create()
    state["market_patterns"].error = RuntimeError("saved rule read failed")

    result = service.evaluate_vehicle(_vehicle())

    assert result["regression_result"]["point_prediction_eur"] == pytest.approx(24_000.0)
    assert result["comparative_result"]["similarity_result"] is not state["finder"].result
    assert result["market_patterns_result"]["status"] == "error"
    assert "saved rule read failed" in result["market_patterns_result"]["error"]


def test_deal_intelligence_is_added_after_existing_module_results(service_factory):
    create, state = service_factory
    service = create()

    result = service.evaluate_vehicle(_vehicle(), seller_asking_price_eur=17_000.0)

    assert result["regression_result"]["point_prediction_eur"] == pytest.approx(24_000.0)
    assert result["comparative_result"]["similarity_result"] is not state["finder"].result
    assert result["seller_asking_price_eur"] == 17_000.0
    assert result["deal_intelligence_result"]["status"] == "insufficient_evidence"
    assert result["deal_intelligence_result"]["current_deal_assessment"]["price_evidence_status"] == "insufficient"


def test_missing_seller_ask_keeps_feature_analysis_and_marks_m5_insufficient(service_factory):
    create, state = service_factory
    result = create().evaluate_vehicle(_vehicle())

    assert result["regression_result"]["point_prediction_eur"] == pytest.approx(24_000.0)
    assert result["comparative_result"]["status_code"] == "moderate"
    assert result["seller_asking_price_eur"] is None
    assert result["deal_intelligence_result"]["status"] == "insufficient_evidence"
    assert "seller_asking_price_missing_or_invalid" in result["deal_intelligence_result"]["current_deal_assessment"]["reasons"]
    assert state["market_inputs"][-1]["seller_country"] == "DE"


def test_deal_intelligence_exception_does_not_crash_carwise_evaluation(service_factory):
    create, state = service_factory
    service = create()
    service.deal_intelligence_service.evaluate_deal = lambda **kwargs: (_ for _ in ()).throw(RuntimeError("synthetic Module 4 failure"))

    result = service.evaluate_vehicle(_vehicle(), seller_asking_price_eur=25_000.0)

    assert result["regression_result"]["point_prediction_eur"] == pytest.approx(24_000.0)
    assert result["comparative_result"]["similarity_result"] is not state["finder"].result
    assert result["deal_intelligence_result"]["status"] == "insufficient_evidence"
    assert "synthetic Module 4 failure" in result["deal_intelligence_result"]["error"]
