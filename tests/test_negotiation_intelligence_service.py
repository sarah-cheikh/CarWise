from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from src.services.negotiation_intelligence_service import NegotiationIntelligenceService


@pytest.fixture
def service():
    return NegotiationIntelligenceService()


def _analysis(*, eligible=True, n=8, regression=True, disjoint=False, asking=34_000.0, exploratory=2, patterns=None):
    lower, upper = (30_000.0, 40_000.0) if disjoint else (22_000.0, 33_000.0)
    verified = pd.DataFrame([
        {
            "id": f"v-{i}", "price_eur": 23_000.0 + i * 500,
            "distance": i / 10, "vehicle_age": 3, "mileage_km": 30_000 + i * 1000,
            "power_hp": 150, "fuel_std": "petrol", "transmission_std": "manual",
            "body_type_std": "small_hatchback", "seller_country": "DE", "source_site": "site-a",
        }
        for i in range(n)
    ])
    exploratory_rows = pd.DataFrame([{"id": f"x-{i}", "price_eur": 1.0} for i in range(exploratory)])
    return {
        "seller_asking_price_eur": asking,
        "regression_result": ({
            "point_prediction_eur": 27_000.0,
            "point_prediction_kind": "conditional_median",
            "prediction_interval_90_eur": {"lower": lower, "upper": upper},
        } if regression else {}),
        "comparative_result": {
            "status": "moderate evidence" if eligible else "limited evidence",
            "status_code": "moderate" if eligible else "limited",
            "verified_neighbors": verified,
            "exploratory_neighbors": exploratory_rows,
            "price_estimate_eligible": eligible,
            "price_stats": ({
                "n": n, "median": 25_000.0, "p25": 24_000.0,
                "p75": 26_000.0, "relative_iqr": 0.08,
            } if eligible else None),
            "evidence": {"verified_returned": n, "exploratory_returned": exploratory},
            "reasons": (),
        },
        "market_patterns_result": patterns or {"status": "no_match"},
        "deal_intelligence_result": {
            "status": "overpriced", "decision_basis": ["module1_prediction_interval", "module3_verified_comparables"],
            "reasons": ("module1_module3_conflicting_signals",) if disjoint else (),
        },
    }


def _vehicle():
    return {
        "vehicle_age": 3, "mileage_km": 30_000, "power_hp": 150,
        "fuel": "Petrol", "transmission": "Manual", "body_type": "Hatchback",
    }


def test_eligible_comparables_generate_quartile_references(service):
    report = service.build_report(_analysis(), vehicle_features=_vehicle())
    strategy = report["offer_strategy"]
    assert report["status"] == "ready"
    assert strategy["opening_reference_eur"] == 24_000.0
    assert strategy["target_reference_eur"] == 25_000.0
    assert strategy["comparable_evidence_range_eur"] == {"lower_eur": 24_000.0, "upper_eur": 26_000.0}
    assert strategy["evidence_ceiling_eur"] == 26_000.0
    assert "not a maximum fair value" in strategy["evidence_ceiling_definition"]


@pytest.mark.parametrize("analysis", [
    _analysis(eligible=False),
    _analysis(eligible=True, n=4),
])
def test_ineligible_or_insufficient_comparables_suppress_strategy(service, analysis):
    report = service.build_report(analysis)
    strategy = report["offer_strategy"]
    assert strategy["automatic_comparable_recommendations_suppressed"] is True
    assert strategy["opening_reference_eur"] is None
    assert strategy["target_reference_eur"] is None
    assert strategy["evidence_ceiling_eur"] is None


def test_explicit_price_eligibility_gate_suppresses_direct_module3_price_payload(service):
    analysis = _analysis(n=5)
    analysis["price_evidence_eligibility"] = {
        "status": "insufficient", "module1": False, "module3": False,
        "reasons": ["price_currency_market_provenance_unverified"],
    }
    report = service.build_report(analysis, vehicle_features=_vehicle())

    assert report["status"] == "insufficient_evidence"
    assert report["negotiation_position"]["module3"]["median_eur"] is None
    assert report["offer_strategy"]["opening_reference_eur"] is None
    assert not any(arg.get("type") == "lower_priced_verified_listing" for arg in report["negotiation_arguments"])
    assert any("price_currency_market_provenance_unverified" in reason for reason in report["evidence_limitations"])


def test_exploratory_listing_prices_never_enter_statistics_or_arguments(service):
    report = service.build_report(_analysis(), vehicle_features=_vehicle())
    assert report["negotiation_position"]["module3"]["median_eur"] == 25_000.0
    assert all(arg.get("neighbor_id") != "x-0" for arg in report["negotiation_arguments"])
    assert all(arg.get("observed_asking_price_eur") != 1.0 for arg in report["negotiation_arguments"])
    assert report["negotiation_position"]["module3"]["exploratory_neighbor_count"] == 2


def test_four_verified_prices_plus_exploratory_rows_do_not_meet_minimum(service):
    analysis = _analysis(n=4, exploratory=10)
    analysis["comparative_result"]["price_stats"] = {
        "n": 5, "median": 25_000.0, "p25": 24_000.0,
        "p75": 26_000.0, "relative_iqr": 0.08,
    }

    report = service.build_report(analysis)

    assert report["negotiation_position"]["module3"]["verified_neighbor_count"] == 4
    assert report["negotiation_position"]["module3"]["exploratory_neighbor_count"] == 10
    assert report["negotiation_position"]["module3"]["verified_priced_neighbor_count"] == 4
    assert report["offer_strategy"]["automatic_comparable_recommendations_suppressed"] is True


def test_exactly_five_valid_verified_prices_are_eligible(service):
    report = service.build_report(_analysis(n=5))

    assert report["negotiation_position"]["module3"]["verified_priced_neighbor_count"] == 5
    assert report["negotiation_position"]["module3"]["available"] is True
    assert report["offer_strategy"]["target_reference_eur"] == 25_000.0


def test_reported_statistics_count_must_equal_actual_priced_neighbor_count(service):
    analysis = _analysis(n=5)
    analysis["comparative_result"]["price_stats"]["n"] = 4

    report = service.build_report(analysis)

    assert report["negotiation_position"]["module3"]["verified_priced_neighbor_count"] == 5
    assert report["negotiation_position"]["module3"]["available"] is False
    assert report["offer_strategy"]["automatic_comparable_recommendations_suppressed"] is True
    assert report["offer_strategy"]["target_reference_eur"] is None


@pytest.mark.parametrize("invalid_price", [None, "bad", 0, -1, float("nan"), float("inf"), -float("inf")])
def test_invalid_verified_prices_do_not_count_toward_minimum(service, invalid_price):
    analysis = _analysis(n=5)
    neighbors = analysis["comparative_result"]["verified_neighbors"]
    neighbors["price_eur"] = neighbors["price_eur"].astype(object)
    neighbors.loc[4, "price_eur"] = invalid_price
    analysis["comparative_result"]["price_stats"]["n"] = 4

    report = service.build_report(analysis)

    assert report["negotiation_position"]["module3"]["verified_neighbor_count"] == 5
    assert report["negotiation_position"]["module3"]["verified_priced_neighbor_count"] == 4
    assert report["negotiation_position"]["module3"]["available"] is False
    assert report["offer_strategy"]["target_reference_eur"] is None


def test_disjoint_module_references_suppress_automatic_recommendations(service):
    report = service.build_report(_analysis(disjoint=True))
    assert report["negotiation_position"]["references_disagree"] is True
    assert report["offer_strategy"]["status"] == "references_conflict"
    assert report["offer_strategy"]["opening_reference_eur"] is None


def test_inconsistent_seller_ask_across_service_outputs_suppresses_strategy(service):
    analysis = _analysis()
    analysis["deal_intelligence_result"]["seller_asking_price_eur"] = 30_000
    report = service.build_report(analysis)
    assert report["negotiation_position"]["evidence_quality"]["seller_asking_price_consistent_across_service_outputs"] is False
    assert report["offer_strategy"]["automatic_comparable_recommendations_suppressed"] is True
    assert "seller_asking_price_mismatch_between_service_and_module4" in report["evidence_limitations"]


def test_missing_model_prediction_does_not_invalidate_independently_eligible_comparables(service):
    report = service.build_report(_analysis(regression=False))
    assert report["negotiation_position"]["module1"]["available"] is False
    assert report["negotiation_position"]["module3"]["available"] is True
    assert report["offer_strategy"]["target_reference_eur"] == 25_000.0
    assert "module1_prediction_or_interval_unavailable_or_invalid" in report["evidence_limitations"]


@pytest.mark.parametrize("ask", [None, 0, -1, float("nan"), float("inf"), "bad", True])
def test_invalid_asking_price_is_missing_but_does_not_crash(service, ask):
    report = service.build_report(_analysis(asking=ask))
    assert report["negotiation_position"]["seller_asking_price_eur"] is None
    assert "seller_asking_price_missing_or_invalid" in report["evidence_limitations"]


@pytest.mark.parametrize("budget", [0, -1, float("nan"), float("inf"), "bad", True])
def test_invalid_buyer_budget_is_ignored_with_warning(service, budget):
    report = service.build_report(_analysis(), buyer_constraints={"max_budget_eur": budget})
    assert report["buyer_constraints"]["max_budget_eur"] is None
    assert "invalid_max_budget_ignored" in report["buyer_constraints"]["warnings"]


@pytest.mark.parametrize(
    ("offer", "expected"),
    [(20_000, "within_budget"), (29_500, "within_budget"), (31_000, "above_budget")],
)
def test_offer_budget_boundaries(service, offer, expected):
    report = service.build_report(
        _analysis(), buyer_constraints={"max_budget_eur": 29_500}, offer_eur=offer,
        offer_kind="seller_counteroffer",
    )
    assert report["counteroffer_evaluation"]["budget_status"] == expected
    assert report["counteroffer_evaluation"]["acceptance_recommendation"] is None


@pytest.mark.parametrize(
    ("offer", "expected"),
    [(24_000, "within_comparable_iqr"), (26_000, "within_comparable_iqr"),
     (23_999, "below_comparable_p25"), (26_001, "above_comparable_p75")],
)
def test_offer_comparable_quartile_boundaries(service, offer, expected):
    result = service.build_report(
        _analysis(), offer_eur=offer, offer_kind="seller_counteroffer",
    )["counteroffer_evaluation"]
    assert result["comparable_status"] == expected


@pytest.mark.parametrize(
    ("offer", "expected"),
    [(22_000, "within_module1_interval"), (33_000, "within_module1_interval"),
     (21_999, "below_module1_interval"), (33_001, "above_module1_interval")],
)
def test_offer_module1_interval_boundaries(service, offer, expected):
    result = service.build_report(
        _analysis(), offer_eur=offer, offer_kind="seller_counteroffer",
    )["counteroffer_evaluation"]
    assert result["module1_interval_status"] == expected


def test_offer_compares_buyer_target_and_initial_offer_separately(service):
    report = service.build_report(
        _analysis(), buyer_constraints={"target_price_eur": 25_500, "initial_offer_eur": 24_000},
        offer_eur=25_000, offer_kind="buyer_initial_offer",
    )
    result = report["counteroffer_evaluation"]
    assert result["offer_kind"] == "buyer_initial_offer"
    assert result["buyer_target_status"] == "below_buyer_reference"
    assert result["initial_offer_status"] == "above_buyer_reference"


def test_offer_evaluator_accepts_original_carwise_analysis_result(service):
    result = service.evaluate_offer(
        25_000, analysis=_analysis(), buyer_constraints={"max_budget_eur": 30_000},
        offer_kind="seller_counteroffer",
    )
    assert result["status"] == "evaluated"
    assert result["comparable_status"] == "within_comparable_iqr"
    assert result["budget_status"] == "within_budget"


def test_saved_buyer_constraints_are_reused_when_evaluating_report(service):
    report = service.build_report(
        _analysis(),
        buyer_constraints={
            "max_budget_eur": 30_000, "target_price_eur": 25_500,
            "initial_offer_eur": 24_500, "priority": "price",
        },
    )
    result = service.evaluate_offer(
        25_000, analysis=report, offer_kind="seller_counteroffer",
    )
    assert result["budget_status"] == "within_budget"
    assert result["buyer_target_status"] == "below_buyer_reference"
    assert result["initial_offer_status"] == "above_buyer_reference"
    assert result["buyer_constraints"]["priority"] == "price"
    assert result["buyer_constraints"]["max_budget_eur"] == 30_000


def test_partial_constraint_update_preserves_saved_and_unrelated_constraints(service):
    report = service.build_report(
        _analysis(),
        buyer_constraints={
            "max_budget_eur": 30_000, "target_price_eur": 25_500,
            "initial_offer_eur": 24_500, "priority": "price",
        },
    )
    result = service.evaluate_offer(
        26_000, analysis=report,
        buyer_constraints={"target_price_eur": 26_500},
        offer_kind="buyer_revised_offer",
    )
    assert result["buyer_constraints"]["max_budget_eur"] == 30_000
    assert result["buyer_constraints"]["target_price_eur"] == 26_500
    assert result["buyer_constraints"]["initial_offer_eur"] == 24_500
    assert result["buyer_constraints"]["priority"] == "price"
    assert result["buyer_target_status"] == "below_buyer_reference"


@pytest.mark.parametrize("offer_kind", ["buyer_initial_offer", "seller_counteroffer", "buyer_revised_offer"])
def test_offer_kind_is_explicit_and_preserved(service, offer_kind):
    report = service.build_report(
        _analysis(), offer_eur=25_000, offer_kind=offer_kind,
    )
    assert report["counteroffer_evaluation"]["offer_kind"] == offer_kind


def test_missing_or_invalid_offer_kind_is_rejected(service):
    with pytest.raises(ValueError, match="offer_kind is required"):
        service.build_report(_analysis(), offer_eur=25_000)
    with pytest.raises(ValueError, match="offer_kind"):
        service.build_report(_analysis(), offer_eur=25_000, offer_kind="unknown")
    with pytest.raises(ValueError, match="offer_kind is required"):
        service.evaluate_offer(25_000, analysis=_analysis())


def test_offer_movement_is_compared_to_each_explicit_reference(service):
    result = service.evaluate_offer(
        25_000, analysis=_analysis(), offer_kind="seller_counteroffer",
        previous_buyer_offer_eur=24_500,
        previous_seller_counteroffer_eur=28_000,
    )
    movement = result["movement"]
    ask = movement["from_original_seller_asking_price"]
    assert ask["difference_eur"] == -9_000
    assert ask["percentage_difference_pct"] == pytest.approx(-9_000 / 34_000 * 100)
    assert ask["direction"] == "lower"
    assert movement["from_previous_buyer_offer"]["difference_eur"] == 500
    assert movement["from_previous_buyer_offer"]["direction"] == "higher"
    assert movement["from_previous_seller_counteroffer"]["difference_eur"] == -3_000
    assert movement["from_previous_seller_counteroffer"]["direction"] == "lower"


def test_missing_and_invalid_previous_offer_references_are_not_inferred(service):
    result = service.evaluate_offer(
        25_000, analysis=_analysis(), offer_kind="buyer_initial_offer",
        previous_buyer_offer_eur=0,
    )
    movement = result["movement"]
    assert movement["from_previous_buyer_offer"]["status"] == "invalid_reference"
    assert movement["from_previous_seller_counteroffer"]["status"] == "not_provided"
    assert movement["from_original_seller_asking_price"]["status"] == "available"


def test_zero_original_asking_price_is_an_invalid_movement_reference(service):
    report = service.build_report(_analysis(asking=0))
    result = service.evaluate_offer(
        25_000, analysis=report, offer_kind="seller_counteroffer",
    )
    movement = result["movement"]["from_original_seller_asking_price"]
    assert movement["status"] == "invalid_reference"
    assert movement["difference_eur"] is None
    assert movement["percentage_difference_pct"] is None


@pytest.mark.parametrize("missing", [None, float("nan"), pd.NA])
def test_missing_query_feature_values_are_reported_as_unknown_not_differences(service, missing):
    vehicle = _vehicle()
    vehicle["fuel"] = missing
    report = service.build_report(_analysis(), vehicle_features=vehicle)
    lower_args = [a for a in report["negotiation_arguments"] if a["type"] == "lower_priced_verified_listing"]
    assert lower_args
    assert all(not any(d["attribute"] == "fuel" for d in a["observed_feature_differences"]) for a in lower_args)
    assert any(
        item == {"attribute": "fuel", "reason": "query_value_missing"}
        for argument in lower_args for item in argument["uncompared_features"]
    )


def test_missing_neighbor_feature_is_uncompared_not_reported_as_different(service):
    analysis = _analysis()
    analysis["comparative_result"]["verified_neighbors"]["transmission_std"] = pd.NA
    report = service.build_report(analysis, vehicle_features=_vehicle())
    lower_args = [a for a in report["negotiation_arguments"] if a["type"] == "lower_priced_verified_listing"]
    assert all(not any(d["attribute"] == "transmission" for d in a["observed_feature_differences"]) for a in lower_args)
    assert any(
        item == {"attribute": "transmission", "reason": "value_missing_or_not_comparable"}
        for argument in lower_args for item in argument["uncompared_features"]
    )


@pytest.mark.parametrize(
    ("field", "value"),
    [("fuel", "Benzin"), ("transmission", "Schaltgetriebe"), ("body_type", "Kleinwagen")],
)
def test_project_pipeline_aliases_match_standardized_neighbor_values(service, field, value):
    vehicle = _vehicle()
    vehicle[field] = value
    report = service.build_report(_analysis(), vehicle_features=vehicle)
    lower_args = [a for a in report["negotiation_arguments"] if a["type"] == "lower_priced_verified_listing"]
    assert all(
        not any(d["attribute"] == {"fuel": "fuel", "transmission": "transmission", "body_type": "body_type"}[field]
                for d in argument["observed_feature_differences"])
        for argument in lower_args
    )


def test_version_labels_use_text_only_normalization(service):
    analysis = _analysis()
    analysis["comparative_result"]["verified_neighbors"]["version"] = " Sport  Line "
    report = service.build_report(
        analysis,
        vehicle_features={**_vehicle(), "version": "sport line"},
    )
    lower_args = [a for a in report["negotiation_arguments"] if a["type"] == "lower_priced_verified_listing"]

    assert all(
        not any(difference["attribute"] == "version label" for difference in argument["observed_feature_differences"])
        for argument in lower_args
    )


def test_genuine_normalized_feature_difference_is_still_reported(service):
    vehicle = _vehicle()
    vehicle["power_hp"] = 180
    report = service.build_report(_analysis(), vehicle_features=vehicle)
    lower_args = [a for a in report["negotiation_arguments"] if a["type"] == "lower_priced_verified_listing"]
    assert any(
        difference == {
            "attribute": "power_hp", "query_value": 180.0,
            "neighbor_value": 150.0, "comparison_status": "observed_difference",
        }
        for argument in lower_args for difference in argument["observed_feature_differences"]
    )


def test_unknown_normalized_categories_are_not_claimed_as_matching_or_different(service):
    analysis = _analysis()
    analysis["comparative_result"]["verified_neighbors"].loc[:, "fuel_std"] = "other"
    report = service.build_report(analysis, vehicle_features={**_vehicle(), "fuel": "unmapped fuel"})
    lower_args = [a for a in report["negotiation_arguments"] if a["type"] == "lower_priced_verified_listing"]
    assert all(not any(d["attribute"] == "fuel" for d in a["observed_feature_differences"]) for a in lower_args)


def test_missing_patterns_do_not_break_report(service):
    analysis = _analysis()
    analysis["market_patterns_result"] = None
    report = service.build_report(analysis)
    assert report["status"] == "ready"


def test_arguments_use_verified_prices_and_never_claim_vehicle_condition(service):
    report = service.build_report(_analysis(), vehicle_features=_vehicle())
    lower_args = [a for a in report["negotiation_arguments"] if a["type"] == "lower_priced_verified_listing"]
    assert lower_args
    assert all(a["evidence_source"] == "Module 3 verified_neighbors" for a in lower_args)
    assert all("condition" not in a["statement"].lower() and "defect" not in a["statement"].lower() for a in lower_args)


def test_registration_year_is_used_when_vehicle_age_is_omitted(service):
    vehicle = _vehicle()
    vehicle.pop("vehicle_age")
    vehicle["reg_year"] = 2022
    report = service.build_report(_analysis(), vehicle_features=vehicle)
    differences = [
        difference
        for argument in report["negotiation_arguments"]
        if argument["type"] == "lower_priced_verified_listing"
        for difference in argument["observed_feature_differences"]
        if difference["attribute"] == "vehicle_age"
    ]
    assert differences
    assert differences[0]["query_value"] == 4.0


def test_missing_original_vehicle_mapping_is_reported(service):
    report = service.build_report(_analysis())
    assert any(a["type"] == "vehicle_feature_context_unavailable" for a in report["negotiation_arguments"])
    assert "vehicle_features_not_supplied_for_argument_comparison" in report["evidence_limitations"]


def test_missing_and_noncausal_pattern_context_is_preserved(service):
    rule = {
        "antecedents": ["age_band=8+"], "consequent": "price_band=<10k",
        "support": 0.03, "confidence": 0.8, "lift": 2.0, "metric_scope": "global",
    }
    report = service.build_report(_analysis(patterns={"global_price_patterns": [rule]}))
    pattern_args = [a for a in report["negotiation_arguments"] if a["type"] == "descriptive_market_pattern"]
    assert pattern_args[0]["pattern"] == rule
    assert "not causal" in pattern_args[0]["statement"]


def test_report_is_json_serializable_and_deterministic(service):
    analysis = _analysis()
    first = service.build_report(analysis, vehicle_features=_vehicle(), offer_eur=29_000, offer_kind="seller_counteroffer")
    second = service.build_report(analysis, vehicle_features=_vehicle(), offer_eur=29_000, offer_kind="seller_counteroffer")
    assert first == second
    json.dumps(first, allow_nan=False)


def test_currency_display_rounds_but_numeric_reference_preserves_precision(service):
    analysis = _analysis()
    analysis["comparative_result"]["price_stats"].update(
        {"p25": 24_000.25, "median": 25_000.49, "p75": 26_000.75}
    )
    report = service.build_report(analysis)
    assert report["offer_strategy"]["target_reference_eur"] == 25_000.49
    assert report["offer_strategy"]["target_reference_display"] == "€25,000"


def test_invalid_offer_is_reported_without_upstream_retrieval(service):
    report = service.build_report(_analysis(), offer_eur="invalid", offer_kind="seller_counteroffer")
    assert report["counteroffer_evaluation"]["status"] == "invalid_offer"
    assert report["counteroffer_evaluation"]["acceptance_recommendation"] is None


def test_explicit_offer_kind_with_missing_amount_returns_invalid_offer(service):
    report = service.build_report(
        _analysis(), offer_eur=None, offer_kind="buyer_initial_offer",
    )
    assert report["counteroffer_evaluation"]["status"] == "invalid_offer"
    assert report["counteroffer_evaluation"]["offer_kind"] == "buyer_initial_offer"


def test_future_outlook_is_carried_as_separate_evidence_without_changing_verdict(service):
    analysis = _analysis()
    analysis["depreciation_result"] = {
        "status": "available",
        "methodology": "cross_sectional_conditional_projection",
        "assumptions": {"annual_mileage_km": 15_000},
        "forecasts": [{"forecast_horizon_years": 3, "status": "estimated",
                       "estimated_future_advertised_price_eur": 18_000}],
        "uncertainty": None,
        "limitations": ["No guaranteed resale value."],
    }
    report = service.build_report(analysis, vehicle_features=_vehicle())
    assert report["negotiation_position"]["module5"]["verdict"] == "overpriced"
    assert report["negotiation_position"]["future_ownership_outlook"]["status"] == "available"
    future_argument = [a for a in report["negotiation_arguments"] if a["type"] == "future_ownership_outlook"]
    assert len(future_argument) == 1
    assert "does not establish an immediate discount" in future_argument[0]["statement"]
