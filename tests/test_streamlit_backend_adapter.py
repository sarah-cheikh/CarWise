from __future__ import annotations

import pytest
from concurrent.futures import Future

from app.utils import backend


def _ui_input(**updates):
    values = {
        "make": "BMW",
        "model": "320d Touring",
        "year": 2022,
        "mileage_km": 54_200,
        "fuel": "Diesel",
        "transmission": "Automatic",
        "power_hp": 190,
        "displacement_cc": 1995,
        "body_type": "Estate / Wagon",
        "drivetrain": "RWD",
        "doors": 5,
        "seats": 5,
        "previous_owners": 1,
        "accident_history": "No accidents reported",
        "service_history": "Full authorized service history",
        "country": "Germany",
        "asking_price": 27_000,
        "currency": "EUR",
    }
    values.update(updates)
    return values


def test_reference_image_fetch_does_not_reuse_expired_session_url(monkeypatch):
    from src.services import vehicle_image_service

    calls = []

    class _ImageService:
        def __init__(self, **_kwargs):
            pass

        def get_reference_image(self, vehicle):
            calls.append(dict(vehicle))
            return {"retrieval_status": "available", "image_url": f"https://cdn.example/{len(calls)}.webp"}

    monkeypatch.setattr(backend.os, "getenv", lambda key, default="": "configured" if key == "CARIMAGES_API_KEY" else default)
    monkeypatch.setattr(vehicle_image_service, "VehicleImageService", _ImageService)
    record = {"id": "same-analysis", "vehicle_features": {"make": "Volkswagen", "model": "Golf", "year": 2022}}

    first = backend.get_optional_reference_image(record)
    second = backend.get_optional_reference_image(record)

    assert first["image_url"] != second["image_url"]
    assert calls == [record["vehicle_features"], record["vehicle_features"]]


class _ControlledManager:
    def __init__(self):
        self.futures = {}
        self.payloads = {}

    def submit(self, job_id, stage, payload):
        future = Future()
        self.futures[(job_id, stage)] = future
        self.payloads[(job_id, stage)] = dict(payload)

    def get(self, job_id, stage):
        return self.futures.get((job_id, stage))

    def discard(self, job_id):
        self.futures = {key: value for key, value in self.futures.items() if key[0] != job_id}

    def finish(self, job_id, stage, result):
        self.futures[(job_id, stage)].set_result(result)

    def fail(self, job_id, stage, error):
        self.futures[(job_id, stage)].set_exception(error)


def test_ui_fields_are_mapped_and_price_fields_are_separate():
    prepared = backend.prepare_vehicle_submission(_ui_input())

    assert prepared["vehicle_features"] == {
        "make": "BMW",
        "model": "320d Touring",
        "reg_year": 2022,
        "mileage_km": 54_200.0,
        "fuel": "Diesel",
        "transmission": "Automatic",
        "power_hp": 190.0,
        "body_type": "Estate / Wagon",
        "seller_country": "Germany",
    }
    assert "asking_price" not in prepared["vehicle_features"]
    assert "currency" not in prepared["vehicle_features"]
    assert prepared["seller_asking_price_eur"] == 27_000.0
    assert prepared["display_vehicle"]["displacement_cc"] == 1995.0
    assert prepared["display_vehicle"]["accident_history"] == "No accidents reported"


def test_canonical_model_family_stays_internal_while_display_name_is_human_readable():
    prepared = backend.prepare_vehicle_submission(
        _ui_input(make="ford", model="focus", model_display="Focus")
    )

    assert prepared["vehicle_features"]["make"] == "ford"
    assert prepared["vehicle_features"]["model"] == "focus"
    assert prepared["display_vehicle"]["model"] == "Focus"
    assert prepared["display_vehicle"]["model_family_key"] == "focus"


@pytest.mark.parametrize("currency", ["CHF", "GBP", "PLN", "", "eurx"])
def test_non_eur_currency_is_rejected(currency):
    with pytest.raises(ValueError, match="EUR"):
        backend.prepare_vehicle_submission(_ui_input(currency=currency))


@pytest.mark.parametrize("asking_price", [0, -1, float("nan"), float("inf"), "bad"])
def test_invalid_asking_price_is_rejected(asking_price):
    with pytest.raises(ValueError, match="asking price"):
        backend.prepare_vehicle_submission(_ui_input(asking_price=asking_price))


def test_feature_only_submission_is_accepted_without_price_fields():
    prepared = backend.prepare_vehicle_submission(_ui_input(asking_price=None, currency=None))

    assert prepared["seller_asking_price_eur"] is None
    assert "asking_price" not in prepared["vehicle_features"]
    assert "currency" not in prepared["vehicle_features"]


def test_not_specified_optional_features_become_missing_but_display_info_is_preserved():
    prepared = backend.prepare_vehicle_submission(
        _ui_input(power_hp=None, fuel="Not specified", body_type="Not specified")
    )

    assert prepared["vehicle_features"]["power_hp"] is None
    assert prepared["vehicle_features"]["fuel"] is None
    assert prepared["vehicle_features"]["body_type"] is None
    assert prepared["display_vehicle"]["fuel"] is None


def test_successful_analysis_is_persisted_as_a_live_session_record():
    class FakeService:
        def __init__(self):
            self.calls = []

        def evaluate_vehicle(self, vehicle, *, seller_asking_price_eur):
            self.calls.append((dict(vehicle), seller_asking_price_eur))
            return {"regression_result": {"point_prediction_eur": 25_000.0}}

    fake = FakeService()
    state = {"cw_analyses": {"mock": {"id": "mock"}}}
    record = backend.submit_live_analysis(
        _ui_input(), state=state, service_factory=lambda: fake
    )

    assert state["cw_active_live_analysis_id"] == record["id"]
    assert state["cw_live_submission_status"] == "succeeded"
    assert state["cw_live_analyses"][record["id"]] == record
    assert record["source"] == "live_backend"
    assert record["original_inputs"]["currency"] == "EUR"
    assert record["seller_asking_price_eur"] == 27_000.0
    assert backend.get_active_live_analysis(state) == record
    features, ask = fake.calls[0]
    assert ask == 27_000.0
    assert "asking_price" not in features and "currency" not in features
    snapshot = record["evaluation_snapshot"]
    assert snapshot["schema_version"] == backend.EVALUATION_SNAPSHOT_SCHEMA_VERSION
    assert snapshot["modules"]["M3"]["price_evidence"]["status"] == "insufficient"
    assert snapshot["modules"]["M5"]["evidence_status"] == "insufficient"
    assert snapshot["modules"]["M5"]["orchestration_status"] == "completed"


def test_failed_analysis_clears_active_live_result_and_does_not_fall_back_to_mock():
    old_record = {"id": "live_old", "source": "live_backend"}
    state = {
        "cw_analyses": {"demo": {"id": "demo", "source": "mock"}},
        "cw_live_analyses": {"live_old": old_record},
        "cw_active_live_analysis_id": "live_old",
        "cw_live_submission_status": "succeeded",
    }

    class BrokenService:
        def evaluate_vehicle(self, *_args, **_kwargs):
            raise RuntimeError("synthetic backend error")

    with pytest.raises(RuntimeError, match="synthetic backend error"):
        backend.submit_live_analysis(
            _ui_input(), state=state, service_factory=BrokenService
        )

    assert state["cw_active_live_analysis_id"] is None
    assert state["cw_live_submission_status"] == "failed"
    assert "synthetic backend error" in state["cw_live_submission_error"]
    assert state["cw_live_analyses"]["live_old"] == old_record
    assert backend.get_active_live_analysis(state) is None


def test_invalid_submission_also_invalidates_old_active_result():
    state = {
        "cw_live_analyses": {"old": {"id": "old"}},
        "cw_active_live_analysis_id": "old",
    }

    with pytest.raises(ValueError, match="EUR"):
        backend.submit_live_analysis(
            _ui_input(currency="GBP"), state=state, service_factory=lambda: pytest.fail("must not load service")
        )

    assert state["cw_active_live_analysis_id"] is None
    assert state["cw_live_submission_status"] == "failed"


def test_cached_service_factory_wraps_initialization_errors(monkeypatch):
    backend.get_carwise_service.clear()

    def fail_init():
        raise FileNotFoundError("missing serving artifact")

    monkeypatch.setattr(backend, "CarWiseService", fail_init)
    try:
        with pytest.raises(backend.BackendInitializationError, match="model and similarity data"):
            backend.get_carwise_service()
    finally:
        backend.get_carwise_service.clear()


def test_unavailable_evidence_stays_unavailable_in_display_summary():
    record = {
        "seller_asking_price_eur": 20_000,
        "backend_result": {
            "regression_result": {"point_prediction_eur": 22_000.0},
            "comparative_result": {
                "status_code": "insufficient",
                "status": "insufficient evidence",
                "price_estimate_eligible": False,
                "price_stats": {"median": 1.0},
                "evidence": {"verified_returned": 2, "exploratory_returned": 4},
            },
            "market_patterns_result": {"status": "error"},
            "depreciation_result": {"status": "unsupported_extrapolation"},
            "deal_intelligence_result": {
                "status": "insufficient_evidence",
                "current_deal_assessment": {
                    "status": "insufficient_evidence",
                    "model_comparison": {"signal": "within"},
                    "comparable_comparison": {"signal": "unavailable"},
                    "decision_basis": ["module1_prediction_interval"],
                    "reasons": ["module3_price_reference_ineligible"],
                },
            },
        },
    }

    summary = backend.summarize_live_analysis(record)

    assert summary["comparable_status"] == "insufficient"
    assert summary["comparable_price_eligible"] is False
    assert summary["comparable_median_eur"] is None
    assert summary["market_patterns_status"] == "error"
    assert summary["depreciation_status"] == "unsupported_extrapolation"
    assert summary["deal_status"] == "insufficient_evidence"
    assert summary["deal_comparable_signal"] == "unavailable"


def test_selecting_older_analysis_makes_its_result_active():
    older = {"id": "live_old", "seller_asking_price_eur": 12000, "backend_result": {"regression_result": {"point_prediction_eur": 12500}}}
    newer = {"id": "live_new", "seller_asking_price_eur": 24000, "backend_result": {"regression_result": {"point_prediction_eur": 24500}}}
    state = {"cw_live_analyses": {"live_old": older, "live_new": newer}, "cw_active_live_analysis_id": "live_new"}

    assert backend.select_live_analysis(state, "live_old") is True
    assert backend.get_active_live_analysis(state) == older


def test_missing_backend_sections_default_to_unavailable_not_demo_values():
    summary = backend.summarize_live_analysis({"backend_result": {}})

    assert summary["point_prediction_eur"] is None
    assert summary["interval_lower_eur"] is None
    assert summary["comparable_status"] == "unavailable"
    assert summary["market_patterns_status"] == "unavailable"
    assert summary["depreciation_status"] == "unavailable"
    assert summary["deal_status"] == "unavailable"


def test_analysis_runs_feature_stages_independently_and_commits_partial_modules(monkeypatch):
    manager = _ControlledManager()
    monkeypatch.setattr(backend, "_get_analysis_job_manager", lambda: manager)
    state = {}
    job_id = backend.start_live_analysis_job(_ui_input(), state=state)

    assert backend.get_active_live_analysis(state)["module_status"]["price_estimation"] == "processing"
    assert backend.poll_live_analysis_job(state) is False
    assert set(manager.futures) == {(job_id, "price_estimation"), (job_id, "similar_vehicles"), (job_id, "market_patterns")}
    manager.finish(job_id, "price_estimation", {
        "regression_result": {"point_prediction_eur": 25_000, "prediction_interval_90_eur": {"lower": 20_000, "upper": 30_000}}
    })
    assert backend.poll_live_analysis_job(state) is True
    partial = backend.get_active_live_analysis(state)
    assert partial["backend_result"]["regression_result"]["point_prediction_eur"] == 25_000
    assert partial["module_status"]["price_estimation"] == "completed"
    assert all(partial["module_status"][key] == "processing" for key in ("similar_vehicles", "market_patterns"))
    assert backend.poll_live_analysis_job(state) is False
    assert len(manager.futures) == 4  # reruns poll existing futures; they do not enqueue duplicate stages

    manager.finish(job_id, "similar_vehicles", {"comparative_result": {"verified_neighbors": "real-listings"}})
    manager.fail(job_id, "market_patterns", RuntimeError("patterns unavailable"))
    manager.finish(job_id, "depreciation_forecast", {"depreciation_result": {"status": "available"}})
    assert backend.poll_live_analysis_job(state) is True
    partial = backend.get_active_live_analysis(state)
    assert partial["module_status"]["market_patterns"] == "failed"
    assert partial["backend_result"]["comparative_result"]["verified_neighbors"] == "real-listings"
    assert partial["backend_result"]["depreciation_result"]["status"] == "available"
    assert partial["module_status"]["deal_intelligence"] == "processing"

    manager.finish(job_id, "deal_intelligence", {"deal_intelligence_result": {"status": "insufficient_evidence"}})
    assert backend.poll_live_analysis_job(state) is True
    final = backend.get_active_live_analysis(state)
    assert state["cw_live_submission_status"] == "partial"
    assert state["cw_live_pending_analysis"] is None
    assert final["backend_result"]["regression_result"]["point_prediction_eur"] == 25_000
    assert final["module_status"]["market_patterns"] == "failed"
    assert final["module_status"]["deal_intelligence"] == "completed"
    assert final["module_status"]["negotiation"] == "not_started"


def test_primary_estimation_failure_marks_dependents_without_losing_session(monkeypatch):
    manager = _ControlledManager()
    monkeypatch.setattr(backend, "_get_analysis_job_manager", lambda: manager)
    state = {}
    job_id = backend.start_live_analysis_job(_ui_input(), state=state)
    manager.fail(job_id, "price_estimation", RuntimeError("model unavailable"))

    assert backend.poll_live_analysis_job(state) is True
    record = backend.get_active_live_analysis(state)
    assert state["cw_live_submission_status"] == "running"
    assert record["module_status"]["price_estimation"] == "failed"
    assert record["module_status"]["similar_vehicles"] == "processing"
    assert record["module_status"]["depreciation_forecast"] == "skipped"
    assert record["module_errors"]["price_estimation"] == "model unavailable"


def test_feature_only_async_job_completes_without_m5_or_m6(monkeypatch):
    manager = _ControlledManager()
    monkeypatch.setattr(backend, "_get_analysis_job_manager", lambda: manager)
    state = {}
    job_id = backend.start_live_analysis_job(_ui_input(asking_price=None, currency=None), state=state)

    for stage in ("price_estimation", "similar_vehicles", "market_patterns"):
        manager.finish(job_id, stage, {
            "regression_result": {"point_prediction_eur": 25_000},
            "comparative_result": {"status_code": "moderate", "price_stats": {"median": 22_000}},
            "market_patterns_result": {"status": "matched"},
        })
    assert backend.poll_live_analysis_job(state) is True
    assert manager.get(job_id, "depreciation_forecast") is not None
    manager.finish(job_id, "depreciation_forecast", {"depreciation_result": {"status": "available"}})
    assert backend.poll_live_analysis_job(state) is True

    record = backend.get_active_live_analysis(state)
    assert state["cw_live_submission_status"] == "succeeded"
    assert (job_id, "deal_intelligence") not in manager.futures
    assert record["module_status"]["deal_intelligence"] == "skipped"
    assert record["module_status"]["negotiation"] == "unavailable"
    assert record["backend_result"]["deal_intelligence_result"]["status"] == "insufficient_evidence"
    assert record["evaluation_snapshot"]["overall_status"] == "succeeded"
