import numpy as np
import pytest

from src.services import deal_intelligence_service as deal_service
from src.services.deal_intelligence_service import DealIntelligenceService


@pytest.fixture
def service():
    return DealIntelligenceService()


def _regression(*, point=25_000.0, lower=20_000.0, upper=30_000.0):
    return {
        "point_prediction_eur": point,
        "point_prediction_kind": "conditional_median",
        "prediction_interval_90_eur": {"lower": lower, "upper": upper},
    }


_DEFAULT_STATS = object()


def _comparative(*, eligible=True, status="moderate", stats=_DEFAULT_STATS):
    return {
        "price_estimate_eligible": eligible,
        "status_code": status,
        "price_stats": {
            "n": 8, "median": 25_000.0, "p25": 22_000.0, "p75": 28_000.0,
            "min": 19_000.0, "max": 31_000.0, "iqr": 6_000.0,
            "relative_iqr": 0.24,
        } if stats is _DEFAULT_STATS else stats,
        "exploratory_neighbors": "must not be used",
    }


_DEFAULT = object()


def _evaluate(service, ask, *, regression=_DEFAULT, comparative=_DEFAULT, patterns=None, depreciation=None):
    return service.evaluate_deal(
        seller_asking_price_eur=ask,
        regression_result=_regression() if regression is _DEFAULT else regression,
        comparative_result=_comparative() if comparative is _DEFAULT else comparative,
        market_patterns_result=patterns,
        depreciation_result=depreciation,
    )


@pytest.mark.parametrize(
    ("ask", "status", "signal"),
    [
        (19_000.0, "underpriced", "below"),
        (25_000.0, "within_expected_range", "within"),
        (31_000.0, "overpriced", "above"),
    ],
)
def test_module1_and_module3_agree_on_decision(service, ask, status, signal):
    result = _evaluate(service, ask)
    assert result["status"] == status
    assert result["model_comparison"]["signal"] == signal
    assert result["comparable_comparison"]["signal"] == signal


@pytest.mark.parametrize("ask", [20_000.0, 30_000.0])
def test_reference_boundaries_are_inclusive_within_range(service, ask):
    result = _evaluate(service, ask, comparative={"status_code": "limited", "price_estimate_eligible": False})
    assert result["model_comparison"]["signal"] == "within"
    assert result["status"] == "within_expected_range"


@pytest.mark.parametrize("ask", [22_000.0, 28_000.0])
def test_comparable_quartile_boundaries_are_inclusive(service, ask):
    result = _evaluate(service, ask, regression=None)
    assert result["status"] == "within_expected_range"


@pytest.mark.parametrize(
    ("ask", "expected"),
    [(19_000.0, "underpriced"), (25_000.0, "within_expected_range"), (31_000.0, "overpriced")],
)
def test_module1_only_can_classify(service, ask, expected):
    result = _evaluate(service, ask, comparative={"status_code": "limited", "price_estimate_eligible": False})
    assert result["status"] == expected
    assert result["decision_basis"] == ["module1_prediction_interval"]
    assert result["comparable_comparison"]["available"] is False


@pytest.mark.parametrize(
    ("ask", "expected"),
    [(21_000.0, "underpriced"), (25_000.0, "within_expected_range"), (29_000.0, "overpriced")],
)
def test_module3_only_can_classify(service, ask, expected):
    result = _evaluate(service, ask, regression=None, comparative=_comparative())
    assert result["status"] == expected
    assert result["decision_basis"] == ["module3_verified_comparables"]
    assert result["model_comparison"]["available"] is False


def test_conflicting_module_signals_return_insufficient_with_reason(service):
    # The ask is above Module 1's interval but below the eligible comparable IQR.
    stats = {"n": 8, "median": 40_000.0, "p25": 35_000.0, "p75": 45_000.0}
    result = _evaluate(service, 32_000.0, comparative=_comparative(stats=stats))
    assert result["model_comparison"]["signal"] == "above"
    assert result["comparable_comparison"]["signal"] == "below"
    assert result["status"] == "insufficient_evidence"
    assert "module1_module3_conflicting_signals" in result["reasons"]


def test_neither_price_reference_produces_insufficient_evidence(service):
    result = _evaluate(
        service, 25_000.0,
        regression=None,
        comparative={"status_code": "error", "price_estimate_eligible": False},
    )
    assert result["status"] == "insufficient_evidence"
    assert result["decision_basis"] == []
    assert "no_usable_price_references" in result["reasons"]


@pytest.mark.parametrize("ask", [None, 0, -1, float("nan"), float("inf"), "not a price", np.bool_(True), np.bool_(False)])
def test_invalid_asking_price_is_safely_rejected(service, ask):
    result = _evaluate(service, ask)
    assert result["status"] == "insufficient_evidence"
    assert result["seller_asking_price_eur"] is None
    assert result["model_comparison"]["deviation_from_point_eur"] is None
    assert "invalid_seller_asking_price" in result["reasons"]


@pytest.mark.parametrize("value", [np.bool_(True), np.bool_(False)])
def test_numpy_booleans_are_rejected_as_evidence_values(service, value):
    assert deal_service._positive_finite(value) is None
    assert deal_service._finite_metric(value) is None
    result = _evaluate(
        service, 25_000.0,
        regression=None,
        comparative=_comparative(stats={
            "n": 8, "median": value, "p25": 20_000.0, "p75": 30_000.0,
        }),
    )
    assert result["status"] == "insufficient_evidence"
    assert result["comparable_comparison"]["available"] is False


@pytest.mark.parametrize(
    "regression",
    [
        None,
        {"point_prediction_eur": float("inf"), "prediction_interval_90_eur": {"lower": 20_000, "upper": 30_000}},
        {"point_prediction_eur": 25_000, "prediction_interval_90_eur": {"lower": 0, "upper": 30_000}},
        {"point_prediction_eur": 25_000, "prediction_interval_90_eur": {"lower": 30_000, "upper": 20_000}},
    ],
)
def test_invalid_or_missing_module1_evidence_is_unavailable(service, regression):
    result = _evaluate(
        service, 25_000.0, regression=regression,
        comparative={"status_code": "limited", "price_estimate_eligible": False},
    )
    assert result["status"] == "insufficient_evidence"
    assert result["model_comparison"]["signal"] == "unavailable"
    assert result["comparable_comparison"]["signal"] == "unavailable"


@pytest.mark.parametrize(
    ("eligible", "status", "stats"),
    [
        (False, "moderate", {"n": 10, "median": 25_000, "p25": 20_000, "p75": 30_000}),
        (True, "limited", {"n": 10, "median": 25_000, "p25": 20_000, "p75": 30_000}),
        (True, "moderate", {"n": 4, "median": 25_000, "p25": 20_000, "p75": 30_000}),
        (True, "moderate", {"n": 8, "median": 25_000, "p25": 30_000, "p75": 20_000}),
        (True, "moderate", {"n": 8, "median": 25_000, "p25": float("nan"), "p75": 30_000}),
        (True, "moderate", None),
    ],
)
def test_module3_requires_eligibility_moderate_status_and_valid_stats(service, eligible, status, stats):
    result = _evaluate(
        service, 19_000.0,
        comparative=_comparative(eligible=eligible, status=status, stats=stats),
    )
    assert result["comparable_comparison"]["available"] is False
    assert result["comparable_comparison"]["signal"] == "unavailable"
    # Only the valid Module 1 interval can drive this result.
    assert result["status"] == "underpriced"


def test_exploratory_rows_do_not_override_module3_eligibility(service):
    comparison = {
        "status_code": "limited", "price_estimate_eligible": False,
        "price_stats": None, "exploratory_neighbors": [{"price_eur": 1}],
    }
    result = _evaluate(service, 25_000.0, regression=None, comparative=comparison)
    assert result["status"] == "insufficient_evidence"
    assert result["comparable_comparison"]["available"] is False


def test_module2_patterns_are_preserved_as_context_not_verdict(service):
    rule = {
        "antecedents": ["age_band=8+"], "consequent": "price_band=<10k",
        "support": 0.03, "confidence": 0.99, "lift": 9.5,
        "metric_scope": "within_brand:volkswagen", "matched_attributes": ["age_band=8+"],
    }
    patterns = {
        "status": "matched", "canonical_brand": "volkswagen",
        "global_price_patterns": [], "within_brand_price_patterns": [rule],
        "metric_scopes": {"global": "global transactions", "within_brand": "transactions for brand volkswagen"},
    }
    result = _evaluate(
        service, 25_000.0,
        regression=None,
        comparative={"status_code": "error", "price_estimate_eligible": False},
        patterns=patterns,
    )
    assert result["status"] == "insufficient_evidence"
    assert result["market_patterns_context"]["within_brand_price_patterns"] == [rule]
    assert result["market_patterns_context"]["global_price_patterns"] == []


def test_invalid_module2_metrics_are_omitted(service):
    bad_rule = {
        "antecedents": ["age_band=8+"], "consequent": "price_band=<10k",
        "support": 0.1, "confidence": float("inf"), "lift": 2.0,
        "metric_scope": "global",
    }
    result = _evaluate(
        service, 25_000.0,
        regression=None,
        comparative={"status_code": "error", "price_estimate_eligible": False},
        patterns={"status": "matched", "global_price_patterns": [bad_rule]},
    )
    assert result["market_patterns_context"]["global_price_patterns"] == []


def test_module1_point_deviation_is_ask_minus_prediction(service):
    result = _evaluate(service, 27_500.0)
    assert result["model_comparison"]["point_prediction_eur"] == 25_000.0
    assert result["model_comparison"]["deviation_from_point_eur"] == 2_500.0


def test_future_projection_is_separate_and_cannot_change_current_deal_verdict(service):
    base = _evaluate(service, 25_000.0)
    outlook = {
        "status": "available",
        "methodology": "cross_sectional_conditional_projection",
        "forecasts": [{"forecast_horizon_years": 3, "estimated_future_advertised_price_eur": 17_000.0}],
        "assumptions": {"annual_mileage_km": 15_000},
        "uncertainty": None,
        "limitations": ["Not guaranteed resale value."],
    }
    integrated = _evaluate(service, 25_000.0, depreciation=outlook)
    assert integrated["status"] == base["status"] == "within_expected_range"
    assert integrated["current_deal_assessment"] == base["current_deal_assessment"]
    assert integrated["future_ownership_outlook"]["forecasts"] == outlook["forecasts"]
    assert "immediate discount" in integrated["future_ownership_outlook"]["interpretation"]
