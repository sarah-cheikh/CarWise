from __future__ import annotations

from copy import deepcopy

from src.services.negotiation_explanation_service import NegotiationExplanationService


def _report(*, verdict="within_expected_range", model=True, comps=True, conflict=False):
    return {
        "status": "ready" if comps else "insufficient_evidence",
        "negotiation_position": {
            "seller_asking_price_eur": 27_000,
            "module1": {"available": model, "point_prediction_eur": 26_000,
                        "prediction_interval_90_eur": {"lower_eur": 23_000, "upper_eur": 30_000}},
            "module3": {"available": comps, "verified_priced_neighbor_count": 8,
                        "median_eur": 25_000, "p25_eur": 24_000, "p75_eur": 26_000},
            "module4": {"verdict": verdict, "decision_basis": ["module1_prediction_interval", "module3_verified_comparables"], "reasons": []},
            "references_disagree": conflict,
            "disagreement_details": {"model_interval_and_comparable_iqr_disjoint": conflict},
        },
        "negotiation_arguments": [{"type": "lower_priced_verified_listing", "neighbor_id": "v1",
            "observed_asking_price_eur": 24_000, "evidence_source": "Module 3 verified_neighbors",
            "statement": "A retrieved verified comparable listing is advertised below the seller's asking price."}],
        "evidence_limitations": ["Prices are advertisements."],
        "buyer_constraints": {"max_budget_eur": 28_000, "target_price_eur": 25_000},
    }


def test_buyer_facing_explanation_uses_actual_verdict_and_price_evidence():
    result = NegotiationExplanationService().explain(_report())
    assert result["overall_assessment"]["verdict"] == "within_expected_range"
    assert "broadly supported" in result["overall_assessment"]["statement"]
    assert "€26,000" in result["price_evidence"][0]["statement"]
    assert "8 eligible verified" in result["price_evidence"][1]["statement"]
    assert result["price_evidence"][1]["asking_price_position"] == "above_comparable_middle_half"
    assert "not completed sale prices" in result["price_evidence"][1]["statement"]


def test_overpriced_and_conflicting_results_are_not_flattened_into_certainty():
    svc = NegotiationExplanationService()
    overpriced = svc.explain(_report(verdict="overpriced"))
    assert "above the available model and comparable-listing references" in overpriced["overall_assessment"]["statement"]
    mixed = svc.explain(_report(verdict="overpriced", conflict=True))
    assert "mixed" in mixed["overall_assessment"]["statement"]
    assert "insufficient" not in mixed["suggested_approach"]["recommendation"]
    assert "conflict" in mixed["price_evidence"][-1]["statement"]


def test_missing_estimate_and_comparables_are_explicit():
    result = NegotiationExplanationService().explain(_report(model=False, comps=False))
    assert result["price_evidence"][0]["available"] is False
    assert result["price_evidence"][1]["available"] is False
    assert "could not find enough reliable" in result["overall_assessment"]["statement"]
    assert "insufficient evidence" in result["suggested_approach"]["recommendation"]


def test_reasonable_verdict_with_missing_comparables_names_the_available_basis():
    result = NegotiationExplanationService().explain(_report(verdict="within_expected_range", comps=False))
    assert "available model reference supports" in result["overall_assessment"]["statement"]
    assert "comparable-price statistics are unavailable" in result["overall_assessment"]["statement"]
    assert result["price_evidence"][1]["available"] is False


def test_insufficient_verified_comparables_are_not_represented_as_a_price_range():
    report = _report(verdict="within_expected_range", comps=False)
    report["negotiation_position"]["module3"]["verified_priced_neighbor_count"] = 4
    result = NegotiationExplanationService().explain(report)
    assert "4 verified priced listings" in result["price_evidence"][1]["statement"]
    assert result["price_evidence"][1]["values"] is None


def test_offer_below_asking_but_above_available_references_is_not_described_as_supported():
    evaluation = {"status": "evaluated", "offer_kind": "buyer_revised_offer", "offer_eur": 26_500,
                  "comparable_status": "above_comparable_p75", "module1_interval_status": "above_module1_interval"}
    result = NegotiationExplanationService().explain(_report(verdict="within_expected_range"), offer_evaluation=evaluation)
    assert "above the available verified comparable range and model interval" in result["suggested_approach"]["recommendation"]
    assert "does not support it as a lower-price argument" in result["suggested_approach"]["recommendation"]


def test_conflicting_sources_are_described_as_conflicting_even_when_verdict_exists():
    result = NegotiationExplanationService().explain(_report(verdict="within_expected_range", conflict=True))
    assert "price evidence is mixed" in result["overall_assessment"]["statement"]
    assert "considered separately" in result["price_evidence"][-1]["statement"]


def test_missing_prediction_interval_and_comparable_statistics_are_spelled_out():
    report = _report()
    position = report["negotiation_position"]
    position["module1"]["prediction_interval_90_eur"] = None
    position["module3"].update(median_eur=None, p25_eur=None, p75_eur=None)
    result = NegotiationExplanationService().explain(report)
    assert "prediction interval is unavailable" in result["price_evidence"][0]["statement"]
    assert "position could not be calculated" in result["price_evidence"][1]["statement"]


def test_supported_arguments_retain_traceable_evidence_and_no_condition_claims():
    result = NegotiationExplanationService().explain(_report(verdict="overpriced"))
    argument = result["negotiation_arguments"][0]
    assert argument["source"] == "Module 3 verified_neighbors"
    assert argument["supporting_evidence"]["neighbor_id"] == "v1"
    assert "condition" not in argument["statement"].lower()
    assert not any(word in argument["statement"].lower() for word in ("defect", "maintenance problem", "seller motivation"))


def test_suggested_message_with_and_without_explicit_offer():
    service = NegotiationExplanationService()
    no_offer = service.explain(_report(verdict="overpriced"))
    assert "€" not in no_offer["suggested_message"]
    with_offer = service.explain(_report(), offer_evaluation={"status": "evaluated", "offer_eur": 24_500, "offer_kind": "buyer_initial_offer"})
    assert "€24,500" in with_offer["suggested_message"]
    assert with_offer["suggested_approach"]["suggested_offer_eur"] == 24_500
    seller_counter = service.explain(_report(), offer_evaluation={"status": "evaluated", "offer_eur": 26_000, "offer_kind": "seller_counteroffer"})
    assert "counteroffer of €26,000" in seller_counter["suggested_message"]
    assert "I would like to discuss an offer" not in seller_counter["suggested_message"]


def test_no_supported_reason_does_not_claim_the_car_is_overpriced():
    report = _report(verdict="within_expected_range")
    report["negotiation_arguments"] = []
    result = NegotiationExplanationService().explain(report)
    assert result["negotiation_arguments"] == []
    assert "asking price may be high" not in result["suggested_message"]


def test_budget_and_target_are_kept_separate_from_market_assessment():
    result = NegotiationExplanationService().explain(_report(), buyer_constraints={"max_budget_eur": 20_000, "target_price_eur": 18_000})
    assert result["overall_assessment"]["verdict"] == "within_expected_range"
    assert "above your stated budget" in result["suggested_approach"]["buyer_affordability"]
    assert "personal affordability, not market valuation" in result["suggested_approach"]["buyer_affordability"]


def test_technical_explanation_mentions_decision_basis_and_data_limits():
    result = NegotiationExplanationService().explain(_report())
    assert "module1_prediction_interval" in result["technical_explanation"]
    assert "not transaction prices" in result["technical_explanation"]


def test_future_projection_is_explained_separately_from_current_verdict():
    report = _report(verdict="within_expected_range")
    report["negotiation_position"]["module5"] = report["negotiation_position"].pop("module4")
    report["negotiation_position"]["future_ownership_outlook"] = {
        "status": "available",
        "methodology": "cross_sectional_conditional_projection",
        "assumptions": {"annual_mileage_km": 12_000},
        "forecasts": [
            {"forecast_horizon_years": 1, "status": "estimated", "estimated_future_advertised_price_eur": 23_000},
            {"forecast_horizon_years": 3, "status": "estimated", "estimated_future_advertised_price_eur": 19_000},
        ],
        "limitations": ["Not guaranteed resale value."],
        "uncertainty": None,
        "interpretation": "Separate ownership view.",
    }
    result = NegotiationExplanationService().explain(report)
    assert result["overall_assessment"]["verdict"] == "within_expected_range"
    assert result["future_ownership_outlook"]["available"] is True
    assert result["future_ownership_outlook"]["assumptions"]["annual_mileage_km"] == 12_000
    future_evidence = result["price_evidence"][-1]
    assert future_evidence["available"] is True
    assert "not a guaranteed resale value" in future_evidence["statement"]


def test_explanations_are_deterministic_and_do_not_mutate_input():
    report = _report()
    before = deepcopy(report)
    service = NegotiationExplanationService()
    assert service.explain(report) == service.explain(report)
    assert report == before
