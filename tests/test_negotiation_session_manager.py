from __future__ import annotations

import copy
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from src.services import carwise_service
from src.services.negotiation_explanation_service import NegotiationExplanationService
from src.services.negotiation_intelligence_service import NegotiationIntelligenceService
from src.services.negotiation_session_manager import NegotiationSessionManager


def _analysis(asking=27_000.0):
    neighbors = pd.DataFrame([
        {"id": f"v-{i}", "price_eur": 23_000.0 + i * 500, "distance": i / 10,
         "vehicle_age": 3, "mileage_km": 30_000 + i * 1_000, "power_hp": 150,
         "fuel_std": "petrol", "transmission_std": "manual", "body_type_std": "small_hatchback",
         "source_site": "site-a", "nested_metadata": [{"tags": [f"tag-{i}"]}]}
        for i in range(8)
    ])
    return {
        "seller_asking_price_eur": asking,
        "regression_result": {"point_prediction_eur": 26_000.0, "point_prediction_kind": "conditional_median",
                              "prediction_interval_90_eur": {"lower": 22_000.0, "upper": 33_000.0}},
        "comparative_result": {"status": "moderate evidence", "status_code": "moderate",
            "verified_neighbors": neighbors, "exploratory_neighbors": pd.DataFrame(),
            "price_estimate_eligible": True,
            "price_stats": {"n": 8, "median": 25_000.0, "p25": 24_000.0, "p75": 26_000.0, "relative_iqr": 0.08},
            "evidence": {"verified_returned": 8}, "reasons": ()},
        "market_patterns_result": {"status": "no_match", "global_price_patterns": []},
        "deal_intelligence_result": {"status": "overpriced", "seller_asking_price_eur": asking,
            "decision_basis": ["module1_prediction_interval", "module3_verified_comparables"], "reasons": []},
    }


def _vehicle():
    return {"make": "VW", "model": "Golf", "reg_year": 2021, "vehicle_age": 3,
            "mileage_km": 30_000, "power_hp": 150, "fuel": "Petrol",
            "transmission": "Manual", "body_type": "Hatchback"}


@pytest.fixture
def manager():
    return NegotiationSessionManager(NegotiationIntelligenceService(), NegotiationExplanationService())


def _create(manager, **kwargs):
    return manager.create_session(_analysis(), vehicle_features=_vehicle(), seller_asking_price_eur=27_000,
                                  buyer_constraints={"max_budget_eur": 28_000, "target_price_eur": 25_000, "region": "DE"}, **kwargs)


def _assert_session_unchanged(manager, session_id, expected):
    actual = manager.get_session(session_id)
    assert {key: value for key, value in actual.items() if key != "original_analysis"} == {
        key: value for key, value in expected.items() if key != "original_analysis"
    }
    actual_frame = actual["original_analysis"]["comparative_result"]["verified_neighbors"]
    expected_frame = expected["original_analysis"]["comparative_result"]["verified_neighbors"]
    pd.testing.assert_frame_equal(actual_frame, expected_frame)
    assert actual_frame.iat[0, 10] == expected_frame.iat[0, 10]


def test_create_session_from_carwise_shaped_result_builds_report_and_explanation(manager):
    state = _create(manager)
    assert state["status"] == "active"
    assert state["negotiation_report"]["negotiation_position"]["module4"]["verdict"] == "overpriced"
    assert state["latest_explanation"]["overall_assessment"]["verdict"] == "overpriced"
    assert state["offer_history"] == []


@pytest.mark.parametrize("analysis, features, ask, error", [
    (None, _vehicle(), 27_000, TypeError),
    ({"seller_asking_price_eur": 27_000}, _vehicle(), 27_000, ValueError),
    (_analysis(), None, 27_000, TypeError),
    (_analysis(), _vehicle(), 0, ValueError),
    (_analysis(), _vehicle(), 28_000, ValueError),
])
def test_session_creation_rejects_malformed_analysis_or_ask(manager, analysis, features, ask, error):
    with pytest.raises(error):
        manager.create_session(analysis, vehicle_features=features, seller_asking_price_eur=ask)


def test_constraint_updates_are_partial_and_do_not_add_history(manager):
    created = _create(manager)
    changed = manager.update_buyer_constraints(created["session_id"], {"max_budget_eur": 26_000})
    assert changed["buyer_constraints"] == {"max_budget_eur": 26_000.0, "target_price_eur": 25_000.0, "region": "DE"}
    assert changed["offer_history"] == []
    assert changed["latest_explanation"]["suggested_approach"]["maximum_budget_eur"] == 26_000.0


def test_offer_events_keep_the_constraints_that_applied_when_submitted(manager):
    created = _create(manager)
    sid = created["session_id"]
    first = manager.submit_offer(sid, 24_000, "buyer_initial_offer")
    assert first["offer_history"][0]["buyer_constraints"]["max_budget_eur"] == 28_000
    changed = manager.update_buyer_constraints(sid, {"max_budget_eur": 26_000})
    assert changed["offer_history"][0]["buyer_constraints"]["max_budget_eur"] == 28_000
    assert changed["latest_offer_evaluation"]["buyer_constraints"]["max_budget_eur"] == 26_000


@pytest.mark.parametrize("constraints", [{"max_budget_eur": 0}, {"target_price_eur": "bad"}, {"initial_offer_eur": float("inf")}])
def test_invalid_numeric_constraints_are_rejected(manager, constraints):
    created = _create(manager)
    with pytest.raises(ValueError):
        manager.update_buyer_constraints(created["session_id"], constraints)


def test_complete_offer_sequence_has_correct_typed_references_movements_and_order(manager):
    state = _create(manager)
    sid = state["session_id"]
    initial = manager.submit_offer(sid, 24_000, "buyer_initial_offer")
    counter = manager.submit_offer(sid, 26_000, "seller_counteroffer")
    revised = manager.submit_offer(sid, 25_000, "buyer_revised_offer")
    counter2 = manager.submit_offer(sid, 27_000, "seller_counteroffer")
    revised2 = manager.submit_offer(sid, 26_500, "buyer_revised_offer")
    history = revised2["offer_history"]
    assert [e["offer_kind"] for e in history] == ["buyer_initial_offer", "seller_counteroffer", "buyer_revised_offer", "seller_counteroffer", "buyer_revised_offer"]
    assert [e["sequence"] for e in history] == [1, 2, 3, 4, 5]
    assert len({e["event_id"] for e in history}) == 5
    assert initial["offer_history"][0]["movement"]["from_original_seller_asking_price"]["difference_eur"] == -3_000
    assert counter["latest_offer_evaluation"]["movement"]["from_original_seller_asking_price"]["difference_eur"] == -1_000
    movement = revised["latest_offer_evaluation"]["movement"]
    assert movement["from_original_seller_asking_price"]["difference_eur"] == -2_000
    assert movement["from_previous_buyer_offer"]["difference_eur"] == 1_000
    assert movement["from_previous_seller_counteroffer"]["difference_eur"] == -1_000
    assert counter2["latest_offer_evaluation"]["movement"]["from_previous_buyer_offer"]["difference_eur"] == 2_000
    assert counter2["latest_offer_evaluation"]["movement"]["from_previous_seller_counteroffer"]["difference_eur"] == 1_000
    movement2 = revised2["latest_offer_evaluation"]["movement"]
    assert movement2["from_original_seller_asking_price"]["difference_eur"] == -500
    assert movement2["from_previous_buyer_offer"]["difference_eur"] == 1_500
    assert movement2["from_previous_seller_counteroffer"]["difference_eur"] == -500
    assert revised2["latest_explanation"]["suggested_approach"]["suggested_offer_eur"] == 26_500
    for event in history:
        assert event["evaluation"]["offer_kind"] == event["offer_kind"]
    first_movements = history[0]["movement"]
    assert first_movements["from_previous_buyer_offer"]["status"] == "not_provided"
    assert first_movements["from_previous_seller_counteroffer"]["status"] == "not_provided"


def test_flexible_sequence_does_not_infer_nonexistent_previous_offers(manager):
    state = _create(manager)
    first = manager.submit_offer(state["session_id"], 26_000, "seller_counteroffer")
    movement = first["latest_offer_evaluation"]["movement"]
    assert movement["from_previous_buyer_offer"]["status"] == "not_provided"
    assert movement["from_previous_seller_counteroffer"]["status"] == "not_provided"
    second = manager.submit_offer(state["session_id"], 25_000, "buyer_revised_offer")
    movement = second["latest_offer_evaluation"]["movement"]
    assert movement["from_previous_buyer_offer"]["status"] == "not_provided"
    assert movement["from_previous_seller_counteroffer"]["reference_amount_eur"] == 26_000


@pytest.mark.parametrize("amount, kind", [(0, "buyer_initial_offer"), (float("nan"), "buyer_initial_offer"), (25_000, "buyer")])
def test_invalid_offers_do_not_create_events(manager, amount, kind):
    state = _create(manager)
    with pytest.raises(ValueError):
        manager.submit_offer(state["session_id"], amount, kind)
    assert manager.get_session(state["session_id"])["offer_history"] == []


def test_retrieval_and_original_analysis_are_defensively_copied(manager):
    analysis = _analysis()
    expected_nested = copy.deepcopy(analysis["comparative_result"]["verified_neighbors"].iat[0, 10])
    state = manager.create_session(analysis, vehicle_features=_vehicle(), seller_asking_price_eur=27_000)
    analysis["comparative_result"]["verified_neighbors"].iat[0, 10][0]["tags"].append("mutated caller input")
    returned = manager.get_session(state["session_id"])
    returned["original_analysis"]["comparative_result"]["verified_neighbors"].iat[0, 10][0]["tags"].append("mutated retrieval")
    returned["offer_history"].append({"fake": True})
    final = manager.get_session(state["session_id"])
    nested = final["original_analysis"]["comparative_result"]["verified_neighbors"].iat[0, 10]
    assert nested == expected_nested
    assert final["offer_history"] == []


def test_stage1_receives_copies_and_cannot_mutate_the_internal_analysis(manager):
    base = manager.negotiation_service

    class MutatingStage1:
        def build_report(self, analysis, **kwargs):
            report = base.build_report(analysis, **kwargs)
            analysis["regression_result"]["point_prediction_eur"] = 999
            analysis["comparative_result"]["verified_neighbors"].iat[0, 10][0]["tags"].append("stage1 mutation")
            return report

        def evaluate_offer(self, offer_eur, **kwargs):
            evaluation = base.evaluate_offer(offer_eur, **kwargs)
            kwargs["analysis"]["negotiation_position"]["module1"]["point_prediction_eur"] = 999
            return evaluation

    isolated = NegotiationSessionManager(MutatingStage1(), NegotiationExplanationService())
    source = _analysis()
    created = isolated.create_session(source, vehicle_features=_vehicle(), seller_asking_price_eur=27_000)
    isolated.submit_offer(created["session_id"], 24_000, "buyer_initial_offer")
    isolated.update_buyer_constraints(created["session_id"], {"max_budget_eur": 26_000})
    final = isolated.get_session(created["session_id"])
    assert final["original_analysis"]["regression_result"]["point_prediction_eur"] == 26_000
    assert final["original_analysis"]["comparative_result"]["verified_neighbors"].iat[0, 10] == [{"tags": ["tag-0"]}]
    assert final["negotiation_report"]["negotiation_position"]["module1"]["point_prediction_eur"] == 26_000
    assert source["regression_result"]["point_prediction_eur"] == 26_000


def test_failed_report_evaluation_or_explanation_leaves_session_unchanged(manager, monkeypatch):
    created = _create(manager)
    sid = created["session_id"]
    manager.submit_offer(sid, 24_000, "buyer_initial_offer")
    baseline = manager.get_session(sid)

    def fail(*_args, **_kwargs):
        raise RuntimeError("injected failure")

    original_build, original_evaluate, original_explain = (
        manager.negotiation_service.build_report,
        manager.negotiation_service.evaluate_offer,
        manager.explanation_service.explain,
    )
    monkeypatch.setattr(manager.negotiation_service, "build_report", fail)
    with pytest.raises(RuntimeError, match="injected failure"):
        manager.update_buyer_constraints(sid, {"max_budget_eur": 26_000})
    _assert_session_unchanged(manager, sid, baseline)

    monkeypatch.setattr(manager.negotiation_service, "build_report", original_build)
    monkeypatch.setattr(manager.explanation_service, "explain", fail)
    with pytest.raises(RuntimeError, match="injected failure"):
        manager.update_buyer_constraints(sid, {"max_budget_eur": 26_000})
    _assert_session_unchanged(manager, sid, baseline)

    monkeypatch.setattr(manager.negotiation_service, "evaluate_offer", fail)
    with pytest.raises(RuntimeError, match="injected failure"):
        manager.update_buyer_constraints(sid, {"max_budget_eur": 26_000})
    _assert_session_unchanged(manager, sid, baseline)

    with pytest.raises(RuntimeError, match="injected failure"):
        manager.submit_offer(sid, 24_000, "buyer_initial_offer")
    _assert_session_unchanged(manager, sid, baseline)

    monkeypatch.setattr(manager.negotiation_service, "evaluate_offer", original_evaluate)
    with pytest.raises(RuntimeError, match="injected failure"):
        manager.submit_offer(sid, 24_000, "buyer_initial_offer")
    _assert_session_unchanged(manager, sid, baseline)


def test_closed_session_rejects_offers_and_constraint_updates(manager):
    state = _create(manager)
    closed = manager.close_session(state["session_id"])
    assert closed["status"] == "closed"
    with pytest.raises(ValueError, match="closed"):
        manager.submit_offer(state["session_id"], 24_000, "buyer_initial_offer")
    with pytest.raises(ValueError, match="closed"):
        manager.update_buyer_constraints(state["session_id"], {"max_budget_eur": 26_000})


def test_reset_requires_confirmation_and_clears_session_and_events(manager):
    state = _create(manager)
    sid = state["session_id"]
    manager.submit_offer(sid, 24_000, "buyer_initial_offer")

    with pytest.raises(ValueError, match="confirmed=True"):
        manager.reset_session(sid)
    assert manager.get_session(sid)["offer_history"]

    assert manager.reset_session(sid, confirmed=True) == {
        "session_id": sid, "status": "reset", "offer_history": []
    }
    with pytest.raises(KeyError, match="unknown negotiation session"):
        manager.get_session(sid)


def test_asking_price_change_requires_a_fresh_analysis(manager):
    with pytest.raises(ValueError, match="fresh CarWise analysis"):
        manager.create_session(_analysis(28_000), vehicle_features=_vehicle(), seller_asking_price_eur=27_000)


def test_end_to_end_sequence_does_not_repeat_upstream_analysis(manager, monkeypatch):
    verified = _analysis()["comparative_result"]["verified_neighbors"]
    similarity = SimpleNamespace(
        status="moderate evidence", status_code="moderate", verified_neighbors=verified, neighbors=verified,
        exploratory_neighbors=pd.DataFrame(),
        price_stats={"n": 8, "median": 25_000.0, "p25": 24_000.0, "p75": 26_000.0, "relative_iqr": 0.08},
        price_estimate_eligible=True, evidence={"verified_returned": 8}, reasons=(),
    )

    class FeatureBuilder:
        def transform_user_input(self, vehicle):
            return pd.DataFrame([vehicle])

    class Model:
        def predict(self, _features):
            return np.array([np.log(26_000.0)])

    class Conformal:
        def predict_intervals(self, _prediction):
            return (np.array([np.log(22_000.0)]), np.array([np.log(33_000.0)]), np.array([22_000.0]), np.array([33_000.0]))

    class Finder:
        def __init__(self, _pool):
            pass

        def query(self, _vehicle, **_kwargs):
            return similarity

    class MarketPatterns:
        def retrieve_patterns(self, _vehicle):
            return {"status": "no_match", "global_price_patterns": []}

    bundle = {"feature_builder": FeatureBuilder(), "model": Model(), "conformal": Conformal(), "smearing_factor": 1.0}
    monkeypatch.setattr(carwise_service.joblib, "load", lambda _path: bundle)
    monkeypatch.setattr(carwise_service.pd, "read_parquet", lambda _path: pd.DataFrame({
        "make_clean": ["vw", "vw"], "vehicle_age": [0.0, 10.0],
        "mileage_km": [0.0, 200_000.0],
    }))
    monkeypatch.setattr(carwise_service, "SimilarListingFinder", Finder)
    upstream = carwise_service.CarWiseService("test-model", "test-pool", MarketPatterns())
    analysis_calls = 0
    original_evaluate = upstream.evaluate_vehicle

    def counted_evaluate(*args, **kwargs):
        nonlocal analysis_calls
        analysis_calls += 1
        return original_evaluate(*args, **kwargs)

    upstream.evaluate_vehicle = counted_evaluate
    analysis = upstream.evaluate_vehicle(_vehicle(), seller_asking_price_eur=27_000)
    created = manager.create_session(analysis, vehicle_features=_vehicle(), seller_asking_price_eur=27_000)
    created["original_analysis"]["comparative_result"]["similarity_result"].neighbors.loc[0, "id"] = "mutated returned copy"
    sid = created["session_id"]
    assert manager.get_session(sid)["original_analysis"]["comparative_result"]["similarity_result"].neighbors.loc[0, "id"] == "v-0"
    manager.update_buyer_constraints(sid, {"max_budget_eur": 26_000})
    manager.submit_offer(sid, 24_000, "buyer_initial_offer")
    manager.submit_offer(sid, 26_000, "seller_counteroffer")
    manager.submit_offer(sid, 25_000, "buyer_revised_offer")
    manager.submit_offer(sid, 27_000, "seller_counteroffer")
    manager.submit_offer(sid, 26_500, "buyer_revised_offer")
    final = manager.get_session(sid)
    assert analysis_calls == 1
    assert [item["offer_kind"] for item in final["offer_history"]] == ["buyer_initial_offer", "seller_counteroffer", "buyer_revised_offer", "seller_counteroffer", "buyer_revised_offer"]
    assert final["latest_explanation"]["suggested_message"]
    assert final["original_analysis"]["regression_result"]["point_prediction_eur"] == pytest.approx(26_000)
