from __future__ import annotations

from concurrent.futures import Future

import pytest

from app.utils import backend


def _ui_input(**updates):
    values = {
        "make": "Toyota", "model": "Corolla", "year": 2020,
        "mileage_km": 42_000, "fuel": "Petrol", "transmission": "Manual",
        "power_hp": 125, "body_type": "Sedan", "country": "Germany",
        "asking_price": 18_000, "currency": "EUR",
    }
    values.update(updates)
    return values


class ControlledManager:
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


def _finish_core_success(manager, state, job_id):
    manager.finish(job_id, "price_estimation", {"regression_result": {"point_prediction_eur": 17_500}})
    manager.finish(job_id, "similar_vehicles", {"comparative_result": {"status_code": "insufficient"}})
    manager.finish(job_id, "market_patterns", {"market_patterns_result": {"status": "no_match"}})
    assert backend.poll_live_analysis_job(state) is True
    manager.finish(job_id, "depreciation_forecast", {"depreciation_result": {"status": "available"}})
    assert backend.poll_live_analysis_job(state) is True
    manager.finish(job_id, "deal_intelligence", {"deal_intelligence_result": {"status": "insufficient_evidence"}})
    assert backend.poll_live_analysis_job(state) is True


def test_real_artifact_scores_through_vehicle_evaluation_orchestration(monkeypatch):
    if not backend.M8_ARTIFACT_PATH.is_file():
        pytest.skip("M8 Configuration A artifact is unavailable in this checkout")
    manager = ControlledManager()
    monkeypatch.setattr(backend, "_get_analysis_job_manager", lambda: manager)
    backend.get_module8_artifact.clear()

    state = {}
    job_id = backend.start_live_analysis_job(_ui_input(), state=state)
    record = backend.get_active_live_analysis(state)

    assert record["optional_module_status"]["M8"] == "completed"
    assert set(record["backend_result"]["m8_unusualness_result"]) == {"score"}
    assert isinstance(record["backend_result"]["m8_unusualness_result"]["score"], float)
    assert "M8" not in record["module_status"]
    assert record["evaluation_snapshot"]["optional_modules"]["M8"]["status"] == "completed"
    assert manager.payloads[(job_id, "price_estimation")]["vehicle_features"] == record["vehicle_features"]
    assert backend.get_module8_artifact() is backend.get_module8_artifact()
    _finish_core_success(manager, state, job_id)
    assert state["cw_live_submission_status"] == "succeeded"


def test_successful_mocked_score_is_persisted_through_backend_orchestration(monkeypatch):
    manager = ControlledManager()
    monkeypatch.setattr(backend, "_get_analysis_job_manager", lambda: manager)

    class PresentPath:
        def is_file(self):
            return True

    monkeypatch.setattr(backend, "M8_ARTIFACT_PATH", PresentPath())
    monkeypatch.setattr(backend, "get_module8_artifact", lambda: object())
    import src.evaluation.module8_inference_artifact as inference
    monkeypatch.setattr(inference, "score_configuration_a", lambda _artifact, vehicle: 0.314)

    state = {}
    job_id = backend.start_live_analysis_job(_ui_input(), state=state)
    record = backend.get_active_live_analysis(state)

    assert record["optional_module_status"]["M8"] == "completed"
    assert record["backend_result"]["m8_unusualness_result"] == {"score": 0.314}
    assert record["evaluation_snapshot"]["optional_modules"]["M8"] == {"status": "completed", "score": 0.314}
    assert record["module_status"]["price_estimation"] == "processing"
    assert state["cw_live_submission_status"] == "running"
    assert (job_id, "price_estimation") in manager.futures


def test_m8_error_does_not_stop_core_modules_or_make_core_status_partial(monkeypatch):
    manager = ControlledManager()
    monkeypatch.setattr(backend, "_get_analysis_job_manager", lambda: manager)
    monkeypatch.setattr(backend, "get_module8_artifact", lambda: (_ for _ in ()).throw(RuntimeError("load failed")))

    state = {}
    job_id = backend.start_live_analysis_job(_ui_input(), state=state)
    record = backend.get_active_live_analysis(state)
    assert record["optional_module_status"]["M8"] == "error"
    assert all(record["module_status"][key] == "processing" for key in ("price_estimation", "similar_vehicles", "market_patterns"))

    _finish_core_success(manager, state, job_id)
    final = backend.get_active_live_analysis(state)
    assert state["cw_live_submission_status"] == "succeeded"
    assert final["module_status"]["price_estimation"] == "completed"
    assert final["module_status"]["similar_vehicles"] == "completed"
    assert final["module_status"]["market_patterns"] == "completed"
    assert final["module_status"]["deal_intelligence"] == "completed"
    assert final["module_status"]["negotiation"] == "not_started"
    assert final["evaluation_snapshot"]["optional_modules"]["M8"]["status"] == "error"


def test_missing_artifact_is_unavailable_and_core_work_is_queued(monkeypatch, tmp_path):
    manager = ControlledManager()
    monkeypatch.setattr(backend, "_get_analysis_job_manager", lambda: manager)
    monkeypatch.setattr(backend, "M8_ARTIFACT_PATH", tmp_path / "missing.joblib")
    state = {}

    job_id = backend.start_live_analysis_job(_ui_input(asking_price=None, currency=None), state=state)
    record = backend.get_active_live_analysis(state)

    assert record["optional_module_status"]["M8"] == "unavailable"
    assert set(manager.futures) == {(job_id, "price_estimation"), (job_id, "similar_vehicles"), (job_id, "market_patterns")}
    assert state["cw_live_submission_status"] == "running"
    assert record["evaluation_snapshot"]["optional_modules"]["M8"]["status"] == "unavailable"


def test_invalid_m8_vehicle_input_becomes_optional_error_not_exception(monkeypatch):
    class PresentPath:
        def is_file(self):
            return True

    monkeypatch.setattr(backend, "M8_ARTIFACT_PATH", PresentPath())
    monkeypatch.setattr(backend, "get_module8_artifact", lambda: object())
    import src.evaluation.module8_inference_artifact as inference

    def reject_missing_required_features(_artifact, vehicle):
        if not {"make", "model"}.issubset(vehicle):
            raise ValueError("make and model are required")
        return 0.3

    monkeypatch.setattr(inference, "score_configuration_a", reject_missing_required_features)
    result = backend._run_analysis_job("module8_unusualness", {"vehicle_features": {"model": "Corolla"}})
    assert result["status"] == "error"
    assert "score" not in result


def test_m8_stage_receives_only_approved_features_and_returns_score_only(monkeypatch):
    captured = {}

    class FakeArtifact:
        pass

    class PresentPath:
        def is_file(self):
            return True

    monkeypatch.setattr(backend, "M8_ARTIFACT_PATH", PresentPath())
    monkeypatch.setattr(backend, "get_module8_artifact", lambda: FakeArtifact())

    def fake_score(_artifact, vehicle):
        captured.update(vehicle)
        return 0.31

    import src.evaluation.module8_inference_artifact as inference
    monkeypatch.setattr(inference, "score_configuration_a", fake_score)
    prepared = {"vehicle_features": {
        "make": "Toyota", "model": "Corolla", "reg_year": 2020,
        "mileage_km": 42_000, "power_hp": 125, "fuel": "Petrol",
        "transmission": "Manual", "body_type": "Sedan", "seller_country": "Germany",
        "asking_price": 18_000, "price_eur": 18_000, "currency": "EUR",
    }}
    result = backend._run_analysis_job("module8_unusualness", prepared)
    record = {"backend_result": {}, "optional_module_status": {}, "optional_module_errors": {}}
    backend._store_optional_module8(record, result)

    assert result == {"status": "completed", "score": 0.31}
    assert set(captured) == {"make", "model", "reg_year", "mileage_km", "power_hp", "fuel", "transmission", "body_type", "seller_country"}
    assert not {"asking_price", "price_eur", "currency"} & set(captured)
    assert set(record["backend_result"]["m8_unusualness_result"]) == {"score"}
    assert not any("flag" in key or "threshold" in key for key in record["backend_result"]["m8_unusualness_result"])


def test_snapshot_adds_optional_m8_without_changing_version_or_old_module_keys():
    legacy = {"id": "legacy", "module_status": {}, "backend_result": {}, "cw_live_submission_status": "succeeded"}
    snapshot = backend.build_vehicle_evaluation_snapshot(legacy)
    assert snapshot["schema_version"] == backend.EVALUATION_SNAPSHOT_SCHEMA_VERSION == "1.0"
    assert set(snapshot["modules"]) == {"M1", "M2", "M3", "M4", "M5", "M6"}
    assert snapshot["optional_modules"]["M8"]["status"] == "unavailable"

    current = {
        **legacy,
        "optional_module_status": {"M8": "completed"},
        "backend_result": {"m8_unusualness_result": {"score": 0.31}},
    }
    restored_snapshot = backend.build_vehicle_evaluation_snapshot(current)
    assert restored_snapshot["optional_modules"]["M8"] == {"status": "completed", "score": 0.31}
