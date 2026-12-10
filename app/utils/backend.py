"""Streamlit-facing adapter for the CarWise analytical services."""

from __future__ import annotations

import copy
from collections.abc import Mapping, MutableMapping
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import datetime, timezone
import logging
import math
import os
from pathlib import Path
from threading import Lock
from typing import Any
from uuid import uuid4

import streamlit as st
import joblib

from src.services.carwise_service import CarWiseService, DEFAULT_MODEL_PATH


LOGGER = logging.getLogger(__name__)
_MISSING_TEXT = {"", "not specified", "unknown", "n/a", "na", "none"}
EVALUATION_SNAPSHOT_SCHEMA_VERSION = "1.0"
M8_ARTIFACT_PATH = Path(__file__).resolve().parents[2] / "models" / "module8_configuration_a_v1_carwise_sklearn_1_9_1.joblib"
M8_INPUT_FIELDS = (
    "make", "model", "reg_year", "vehicle_age", "mileage_km", "power_hp",
    "fuel", "fuel_std", "transmission", "transmission_std", "body_type",
    "body_type_std", "seller_country",
)


class BackendInitializationError(RuntimeError):
    """Raised when the model or required serving data cannot be loaded."""


@st.cache_resource(show_spinner=False)
def get_carwise_service() -> CarWiseService:
    """Create one shared heavy backend instance per Streamlit process."""
    try:
        return CarWiseService(model_bundle=get_price_model_bundle())
    except Exception as exc:
        LOGGER.exception("Could not initialize the CarWise analysis backend")
        raise BackendInitializationError(
            "CareWise could not load its model and similarity data. Confirm that the "
            "saved model and similarity_pool.parquet are present and readable, then restart the app."
        ) from exc


@st.cache_resource(show_spinner=False)
def get_price_model_bundle() -> dict[str, Any]:
    """Load Module 1 separately so the primary estimate does not wait for dataset modules."""
    bundle = joblib.load(DEFAULT_MODEL_PATH)
    required = {"feature_builder", "model", "conformal", "smearing_factor"}
    missing = required - set(bundle)
    if missing:
        raise BackendInitializationError(f"Saved price model is missing required components: {sorted(missing)}")
    return bundle


@st.cache_resource(show_spinner=False)
def get_module8_artifact() -> dict[str, Any]:
    """Load the optional M8 artifact once per Streamlit process."""
    from src.evaluation.module8_inference_artifact import load_artifact

    return load_artifact(M8_ARTIFACT_PATH)


def _run_optional_module8(prepared: Mapping[str, Any]) -> dict[str, Any]:
    """Run Configuration A without price/currency and convert failures to optional states."""
    if not M8_ARTIFACT_PATH.is_file():
        return {"status": "unavailable", "message": "The experimental score is not available right now."}
    try:
        from src.evaluation.module8_inference_artifact import score_configuration_a

        features = prepared.get("vehicle_features", {})
        if not isinstance(features, Mapping):
            raise TypeError("Vehicle features must be a mapping.")
        approved_features = {key: features.get(key) for key in M8_INPUT_FIELDS if key in features}
        score = score_configuration_a(get_module8_artifact(), approved_features)
        return {"status": "completed", "score": float(score)}
    except FileNotFoundError:
        return {"status": "unavailable", "message": "The experimental score is not available right now."}
    except Exception:
        LOGGER.exception("Optional Module 8 score could not be produced")
        return {"status": "error", "message": "The experimental score could not be produced. Other analysis results remain available."}


def _store_optional_module8(record: MutableMapping[str, Any], result: Mapping[str, Any]) -> None:
    """Persist M8 outside core module_status and core error aggregation."""
    status = str(result.get("status", "error"))
    if status not in {"completed", "unavailable", "error"}:
        status = "error"
    score = result.get("score")
    valid_score = isinstance(score, (int, float)) and not isinstance(score, bool) and math.isfinite(float(score))
    if status == "completed" and not valid_score:
        status = "error"
    record.setdefault("optional_module_status", {})["M8"] = status
    backend_result = record.setdefault("backend_result", {})
    if status == "completed":
        backend_result["m8_unusualness_result"] = {"score": float(score)}
        record.setdefault("optional_module_errors", {}).pop("M8", None)
    else:
        backend_result.pop("m8_unusualness_result", None)
        if status == "error":
            record.setdefault("optional_module_errors", {})["M8"] = str(result.get("message") or "The experimental score could not be produced.")
        else:
            record.setdefault("optional_module_errors", {}).pop("M8", None)


class _AnalysisJobManager:
    """Bounded process-wide workers; only the Streamlit script commits results."""

    def __init__(self) -> None:
        self.executor = ThreadPoolExecutor(max_workers=3, thread_name_prefix="carwise-analysis")
        self.lock = Lock()
        self.futures: dict[tuple[str, str], Future[dict[str, Any]]] = {}

    def submit(self, job_id: str, stage: str, prepared: Mapping[str, Any]) -> None:
        with self.lock:
            key = (job_id, stage)
            if key in self.futures:
                raise RuntimeError("This analysis stage has already been submitted.")
            if job_id not in {key[0] for key in self.futures} and len({key[0] for key in self.futures}) >= 3:
                raise RuntimeError("CarWise is processing other analyses. Please wait and try again.")
            self.futures[key] = self.executor.submit(_run_analysis_job, stage, dict(prepared))

    def get(self, job_id: str, stage: str) -> Future[dict[str, Any]] | None:
        with self.lock:
            return self.futures.get((job_id, stage))

    def discard(self, job_id: str) -> None:
        with self.lock:
            for key in [key for key in self.futures if key[0] == job_id]:
                self.futures.pop(key, None)


@st.cache_resource(show_spinner=False)
def _get_analysis_job_manager() -> _AnalysisJobManager:
    """Share one bounded worker across Streamlit sessions in this process."""
    return _AnalysisJobManager()


def _run_analysis_job(stage: str, prepared: Mapping[str, Any]) -> dict[str, Any]:
    """Run one existing analytical stage off the Streamlit script thread."""
    if stage == "module8_unusualness":
        return _run_optional_module8(prepared)
    features = prepared["vehicle_features"]
    if stage == "price_estimation":
        return {"regression_result": CarWiseService.estimate_price_from_bundle(features, get_price_model_bundle())}
    service = get_carwise_service()
    result = {
        "similar_vehicles": lambda: {"comparative_result": service.find_comparables(features)},
        "market_patterns": lambda: {"market_patterns_result": service.get_market_patterns(features)},
        "depreciation_forecast": lambda: {"depreciation_result": service.forecast_depreciation(
            features, prepared["regression_result"]["point_prediction_eur"]
        )},
        "deal_intelligence": lambda: {"deal_intelligence_result": service.assess_deal(
            prepared["seller_asking_price_eur"], prepared["regression_result"],
            prepared["comparative_result"], prepared["market_patterns_result"],
            prepared["depreciation_result"],
        )},
    }[stage]()
    if not isinstance(result, Mapping):
        raise TypeError("The analysis service returned an invalid result.")
    return dict(result)


def _optional_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return None if text.lower() in _MISSING_TEXT else text


def prepare_vehicle_submission(ui_input: Mapping[str, Any]) -> dict[str, Any]:
    """Separate required vehicle features, an optional EUR ask, and display values."""
    if not isinstance(ui_input, Mapping):
        raise TypeError("Vehicle form input must be a mapping.")

    raw_asking_price = ui_input.get("asking_price")
    if raw_asking_price is None or (isinstance(raw_asking_price, str) and not raw_asking_price.strip()):
        asking_price = None
    else:
        currency = str(ui_input.get("currency", "")).strip().upper()
        if currency != "EUR":
            raise ValueError("The integrated analysis currently supports EUR asking prices only.")
        try:
            asking_price = float(raw_asking_price)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("Enter a valid seller asking price in EUR.") from exc
        if not math.isfinite(asking_price) or asking_price <= 0:
            raise ValueError("Enter a seller asking price greater than zero in EUR.")

    make = _optional_text(ui_input.get("make"))
    model = _optional_text(ui_input.get("model"))
    if make is None or model is None:
        raise ValueError("Make and model are required.")

    try:
        reg_year = int(ui_input.get("year"))
        mileage = float(ui_input.get("mileage_km"))
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("Enter a valid registration year and mileage.") from exc
    if reg_year <= 0 or not math.isfinite(mileage) or mileage < 0:
        raise ValueError("Registration year must be positive and mileage must be non-negative.")

    def optional_number(key: str) -> float | None:
        value = ui_input.get(key)
        if value is None or (isinstance(value, str) and value.strip() == ""):
            return None
        try:
            number = float(value)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError(f"{key.replace('_', ' ').capitalize()} must be a number.") from exc
        if not math.isfinite(number):
            raise ValueError(f"{key.replace('_', ' ').capitalize()} must be finite.")
        return number

    # Only features recognized by the shared model/normalization pipeline are
    # included. In particular, neither asking_price nor currency enters here.
    vehicle_features = {
        "make": make,
        "model": model,
        "reg_year": reg_year,
        "mileage_km": mileage,
        "fuel": _optional_text(ui_input.get("fuel")),
        "transmission": _optional_text(ui_input.get("transmission")),
        "power_hp": optional_number("power_hp"),
        "body_type": _optional_text(ui_input.get("body_type")),
        "seller_country": _optional_text(ui_input.get("country")),
    }

    display_vehicle = {
        "make": make,
        "model": _optional_text(ui_input.get("model_display")) or model,
        "model_family_key": model,
        "year": reg_year,
        "mileage_km": mileage,
        "fuel": _optional_text(ui_input.get("fuel")),
        "transmission": _optional_text(ui_input.get("transmission")),
        "power_hp": optional_number("power_hp"),
        "displacement_cc": optional_number("displacement_cc"),
        "body_type": _optional_text(ui_input.get("body_type")),
        "drivetrain": _optional_text(ui_input.get("drivetrain")),
        "doors": optional_number("doors"),
        "seats": optional_number("seats"),
        "previous_owners": optional_number("previous_owners"),
        "accident_history": _optional_text(ui_input.get("accident_history")),
        "service_history": _optional_text(ui_input.get("service_history")),
        "country": _optional_text(ui_input.get("country")),
    }
    return {
        "original_inputs": dict(ui_input),
        "vehicle_features": vehicle_features,
        "display_vehicle": display_vehicle,
        "seller_asking_price_eur": asking_price,
    }


def mark_analysis_submission_failed(state: MutableMapping[str, Any], error: str) -> None:
    """Invalidate the active live result so a failed attempt cannot look current."""
    state.setdefault("cw_live_analyses", {})
    state["cw_active_live_analysis_id"] = None
    state["cw_live_submission_status"] = "failed"
    state["cw_live_submission_error"] = str(error)


def _result_reasons(value: Any) -> list[str]:
    if not isinstance(value, Mapping):
        return []
    reasons = value.get("reasons", ())
    if isinstance(reasons, str):
        return [reasons]
    if isinstance(reasons, (list, tuple, set)):
        return [str(reason) for reason in reasons if reason]
    return []


def _evidence_state(
    module: str,
    job_status: str,
    output: Any,
    *,
    errors: Mapping[str, Any],
    has_asking_price: bool,
) -> dict[str, Any]:
    result = output if isinstance(output, Mapping) else {}
    reasons = _result_reasons(result)
    if job_status == "failed":
        status = "failed"
        reasons = [str(errors.get(module, "module_execution_failed"))]
    elif module == "M5" and not has_asking_price:
        status = "insufficient"
        reasons = ["seller_asking_price_missing_or_invalid"]
    elif module == "M6" and not has_asking_price:
        status = "unavailable"
        reasons = ["seller_asking_price_missing_or_invalid"]
    elif job_status in {"waiting", "processing"}:
        status = "pending"
    elif module == "M1":
        status = "available" if result.get("point_prediction_eur") is not None else "unavailable"
        if status == "unavailable" and not reasons:
            reasons = ["module1_result_unavailable"]
    elif module == "M2":
        result_status = str(result.get("status", "unavailable")).casefold()
        status = "failed" if result_status == "error" else "no_match" if result_status == "no_match" else "available"
        if status == "failed" and not reasons:
            reasons = ["module2_result_error"]
    elif module == "M3":
        result_status = str(result.get("status_code", "unavailable")).casefold()
        status = "failed" if result_status == "error" else "insufficient" if result_status in {"insufficient", "unavailable"} else "available"
        if status == "failed" and not reasons:
            reasons = ["module3_result_error"]
    elif module == "M4":
        result_status = str(result.get("status", "unavailable")).casefold()
        status = "available" if result_status == "available" else "insufficient" if result_status == "unsupported_extrapolation" else "unavailable"
        if status in {"unavailable", "insufficient"} and not reasons:
            reasons = [f"module4_{result_status}"]
    elif module == "M5":
        result_status = str(result.get("status", "unavailable")).casefold()
        status = (
            "failed" if result_status == "error"
            else "insufficient" if result_status in {"unavailable", "insufficient_evidence"} or not result
            else "available"
        )
        if status == "insufficient" and not reasons:
            reasons = ["module5_price_evidence_insufficient"]
    else:  # M6 is not started by the analysis job; the page creates its session.
        status = "not_started" if has_asking_price else "unavailable"
        reasons = [] if has_asking_price else ["seller_asking_price_missing_or_invalid"]
    return {"orchestration_status": job_status, "evidence_status": status, "reasons": reasons}


def _optional_module8_snapshot_state(record: Mapping[str, Any], backend_result: Mapping[str, Any]) -> dict[str, Any]:
    statuses = record.get("optional_module_status")
    statuses = statuses if isinstance(statuses, Mapping) else {}
    errors = record.get("optional_module_errors")
    errors = errors if isinstance(errors, Mapping) else {}
    status = str(statuses.get("M8", "unavailable"))
    result = backend_result.get("m8_unusualness_result")
    result = result if isinstance(result, Mapping) else {}
    state: dict[str, Any] = {"status": status}
    if status == "completed" and isinstance(result.get("score"), (int, float)) and math.isfinite(float(result["score"])):
        state["score"] = float(result["score"])
    elif status == "error":
        state["message"] = str(errors.get("M8", "The experimental score could not be produced."))
    else:
        state["status"] = "unavailable"
        state["message"] = "The experimental score is not available for this analysis."
    return state


def build_vehicle_evaluation_snapshot(record: Mapping[str, Any]) -> dict[str, Any]:
    """Build the versioned, session-scoped contract without replacing legacy fields."""
    backend_result = record.get("backend_result")
    backend_result = backend_result if isinstance(backend_result, Mapping) else {}
    orchestration = record.get("module_status")
    orchestration = orchestration if isinstance(orchestration, Mapping) else {}
    errors = record.get("module_errors")
    errors = errors if isinstance(errors, Mapping) else {}
    has_asking_price = record.get("seller_asking_price_eur") is not None
    stages = {
        "M1": ("price_estimation", "regression_result"),
        "M2": ("market_patterns", "market_patterns_result"),
        "M3": ("similar_vehicles", "comparative_result"),
        "M4": ("depreciation_forecast", "depreciation_result"),
        "M5": ("deal_intelligence", "deal_intelligence_result"),
        "M6": ("negotiation", "negotiation_result"),
    }
    modules = {}
    for module, (stage, output_key) in stages.items():
        modules[module] = _evidence_state(
            module,
            str(orchestration.get(stage, "unavailable")),
            backend_result.get(output_key),
            errors=errors,
            has_asking_price=has_asking_price,
        )
        modules[module]["output"] = copy.deepcopy(backend_result.get(output_key))
        if module == "M3":
            price_evidence = backend_result.get("comparative_result", {})
            price_evidence = price_evidence.get("price_evidence", {}) if isinstance(price_evidence, Mapping) else {}
            modules[module]["price_evidence"] = {
                "status": price_evidence.get("status", "insufficient"),
                "reasons": list(price_evidence.get("reasons", ("price_provenance_unverified",))),
            }
    return {
        "schema_version": EVALUATION_SNAPSHOT_SCHEMA_VERSION,
        "analysis_id": record.get("id"),
        "created_at": record.get("created_at"),
        "source": record.get("source", "live_backend"),
        "overall_status": record.get("cw_live_submission_status", "pending"),
        "vehicle_features": copy.deepcopy(record.get("vehicle_features", {})),
        "seller_asking_price_eur": record.get("seller_asking_price_eur"),
        "modules": modules,
        # Additive optional field: existing M1-M6 module keys and schema version stay stable.
        "optional_modules": {"M8": _optional_module8_snapshot_state(record, backend_result)},
    }


def _refresh_vehicle_evaluation_snapshot(record: MutableMapping[str, Any]) -> None:
    record["evaluation_snapshot"] = build_vehicle_evaluation_snapshot(record)


def submit_live_analysis(
    ui_input: Mapping[str, Any],
    *,
    state: MutableMapping[str, Any],
    service_factory=get_carwise_service,
) -> dict[str, Any]:
    """Run one real analysis and atomically save its input and backend result."""
    state.setdefault("cw_live_analyses", {})
    state["cw_active_live_analysis_id"] = None
    state["cw_live_submission_status"] = "running"
    state["cw_live_submission_error"] = None

    try:
        prepared = prepare_vehicle_submission(ui_input)
        service = service_factory()
        backend_result = service.evaluate_vehicle(
            prepared["vehicle_features"],
            seller_asking_price_eur=prepared["seller_asking_price_eur"],
        )
        if not isinstance(backend_result, Mapping):
            raise TypeError("The analysis service returned an invalid result.")
        stored_result = dict(backend_result)
        comparative = stored_result.get("comparative_result")
        if isinstance(comparative, Mapping) and "similarity_result" in comparative:
            comparative = dict(comparative)
            comparative.pop("similarity_result", None)
            stored_result["comparative_result"] = comparative
        analysis_id = f"live_{uuid4().hex}"
        created_at = datetime.now(timezone.utc).isoformat()
        job_statuses = {
            "price_estimation": "completed",
            "similar_vehicles": "completed",
            "market_patterns": "completed",
            "depreciation_forecast": "completed",
            "deal_intelligence": "completed" if prepared["seller_asking_price_eur"] is not None else "skipped",
            "negotiation": "not_started" if prepared["seller_asking_price_eur"] is not None else "unavailable",
        }
        record = {
            "id": analysis_id,
            "created_at": created_at,
            **prepared,
            "backend_result": stored_result,
            "module_status": job_statuses,
            "module_errors": {},
            "optional_module_status": {},
            "optional_module_errors": {},
            "source": "live_backend",
            "cw_live_submission_status": "succeeded",
        }
        _store_optional_module8(record, _run_analysis_job("module8_unusualness", prepared))
        _refresh_vehicle_evaluation_snapshot(record)
        state["cw_live_analyses"][analysis_id] = record
        state["cw_active_live_analysis_id"] = analysis_id
        state["cw_live_submission_status"] = "succeeded"
        state["cw_live_submission_error"] = None
        return record
    except Exception as exc:
        LOGGER.exception("Vehicle analysis submission failed")
        mark_analysis_submission_failed(state, str(exc))
        raise


def start_live_analysis_job(
    ui_input: Mapping[str, Any],
    *,
    state: MutableMapping[str, Any],
) -> str:
    """Queue one real analysis while returning control to Streamlit immediately."""
    if state.get("cw_live_submission_status") == "running":
        raise RuntimeError("A vehicle analysis is already running for this session.")
    prepared = prepare_vehicle_submission(ui_input)
    job_id = f"live_{uuid4().hex}"
    created_at = datetime.now(timezone.utc).isoformat()
    manager = _get_analysis_job_manager()
    manager.submit(job_id, "price_estimation", prepared)
    manager.submit(job_id, "similar_vehicles", prepared)
    manager.submit(job_id, "market_patterns", prepared)
    state.setdefault("cw_live_analyses", {})
    state["cw_active_live_analysis_id"] = job_id
    state["cw_live_analyses"][job_id] = {
        "id": job_id,
        "created_at": created_at,
        **prepared,
        "backend_result": {},
        "module_status": {
            "price_estimation": "processing",
            "similar_vehicles": "processing",
            "market_patterns": "processing",
            "depreciation_forecast": "waiting",
            "deal_intelligence": "waiting",
            "negotiation": "not_started" if prepared["seller_asking_price_eur"] is not None else "unavailable",
        },
        "module_errors": {},
        "optional_module_status": {"M8": "processing"},
        "optional_module_errors": {},
        "source": "live_backend",
        "cw_live_submission_status": "running",
    }
    # Queue M1/M2/M3 first. M8 runs independently and cannot gate their work.
    m8_result = _run_analysis_job("module8_unusualness", prepared)
    _store_optional_module8(state["cw_live_analyses"][job_id], m8_result)
    state["cw_live_pending_analysis"] = {
        "id": job_id,
        "created_at": created_at,
        **prepared,
    }
    state["cw_live_submission_status"] = "running"
    state["cw_live_submission_error"] = None
    _refresh_vehicle_evaluation_snapshot(state["cw_live_analyses"][job_id])
    return job_id


def poll_live_analysis_job(state: MutableMapping[str, Any]) -> bool:
    """Collect isolated stage results and schedule only genuinely dependent work."""
    pending = state.get("cw_live_pending_analysis")
    if not isinstance(pending, Mapping):
        return False
    job_id = str(pending.get("id", ""))
    manager = _get_analysis_job_manager()
    record = state.get("cw_live_analyses", {}).get(job_id)
    if not isinstance(record, MutableMapping):
        state["cw_live_pending_analysis"] = None
        mark_analysis_submission_failed(state, "The analysis record is no longer available. Please submit it again.")
        manager.discard(job_id)
        return True

    statuses = record.setdefault("module_status", {})
    backend_result = record.setdefault("backend_result", {})
    errors = record.setdefault("module_errors", {})
    changed = False
    for stage in ("price_estimation", "similar_vehicles", "market_patterns", "depreciation_forecast", "deal_intelligence"):
        if statuses.get(stage) != "processing":
            continue
        future = manager.get(job_id, stage)
        if future is None:
            statuses[stage] = "failed"
            errors[stage] = "The analysis worker is no longer available."
            changed = True
            continue
        if not future.done():
            continue
        try:
            stage_result = future.result()
            if not isinstance(stage_result, Mapping):
                raise TypeError(f"{stage} returned a non-mapping result")
            stage_result = dict(stage_result)
            comparative = stage_result.get("comparative_result")
            if isinstance(comparative, Mapping) and "similarity_result" in comparative:
                comparative = dict(comparative)
                comparative.pop("similarity_result", None)
                stage_result["comparative_result"] = comparative
            backend_result.update(stage_result)
            statuses[stage] = "completed"
        except Exception as exc:
            LOGGER.exception("Analysis stage %s failed", stage)
            statuses[stage] = "failed"
            errors[stage] = str(exc)
        changed = True

    # Module 4 depends on M1. M2 and M3 are feature-only work and continue if M1 fails.
    if statuses.get("price_estimation") in {"completed", "failed"} and statuses.get("depreciation_forecast") == "waiting":
        if statuses.get("price_estimation") == "completed":
            statuses["depreciation_forecast"] = "processing"
            stage_payload = dict(pending)
            stage_payload.update(backend_result)
            manager.submit(job_id, "depreciation_forecast", stage_payload)
        else:
            statuses["depreciation_forecast"] = "skipped"
            backend_result["depreciation_result"] = {
                "status": "unavailable",
                "reasons": ["module1_price_estimate_required_for_module4_scenario"],
            }
        changed = True

    dependencies = ("price_estimation", "similar_vehicles", "market_patterns", "depreciation_forecast")
    terminal = {"completed", "failed", "skipped"}
    if all(statuses.get(key) in terminal for key in dependencies) and statuses.get("deal_intelligence") == "waiting":
        asking = pending.get("seller_asking_price_eur")
        if asking is None:
            statuses["deal_intelligence"] = "skipped"
            backend_result["deal_intelligence_result"] = {
                "status": "insufficient_evidence",
                "current_deal_assessment": {
                    "status": "insufficient_evidence",
                    "decision_basis": [],
                    "reasons": ["seller_asking_price_missing_or_invalid"],
                },
                "reasons": ["seller_asking_price_missing_or_invalid"],
            }
        else:
            stage_payload = dict(pending)
            stage_payload.update(backend_result)
            for target in ("regression_result", "comparative_result", "market_patterns_result", "depreciation_result"):
                stage_payload.setdefault(target, {})
            statuses["deal_intelligence"] = "processing"
            manager.submit(job_id, "deal_intelligence", stage_payload)
        changed = True

    if statuses.get("deal_intelligence") in {"completed", "failed", "skipped"}:
        statuses["negotiation"] = (
            "not_started" if pending.get("seller_asking_price_eur") is not None else "unavailable"
        )
        failed = any(status == "failed" for status in statuses.values())
        state["cw_live_submission_status"] = "partial" if failed else "succeeded"
        state["cw_live_submission_error"] = None
        record["cw_live_submission_status"] = state["cw_live_submission_status"]
        record["cw_live_pending_analysis"] = False
        state["cw_live_pending_analysis"] = None
        manager.discard(job_id)
        _refresh_vehicle_evaluation_snapshot(record)
        return True
    if changed:
        record["cw_live_submission_status"] = "running"
        _refresh_vehicle_evaluation_snapshot(record)
    return changed


@st.fragment(run_every="1s")
def _render_running_analysis_status() -> None:
    """Poll in a fragment so navigation controls remain interactive."""
    changed = poll_live_analysis_job(st.session_state)
    if changed:
        st.rerun()
    pending = st.session_state.get("cw_live_pending_analysis")
    active_id = pending.get("id") if isinstance(pending, Mapping) else None
    records = st.session_state.get("cw_live_analyses", {})
    record = records.get(active_id, {}) if active_id else {}
    statuses = record.get("module_status", {}) if isinstance(record, Mapping) else {}
    if statuses:
        st.caption("Analysis progress")
        labels = {
            "price_estimation": "Price Estimation", "similar_vehicles": "Similar Vehicles",
            "market_patterns": "Vehicle Market Matches", "depreciation_forecast": "Price Scenarios",
            "deal_intelligence": "Deal Assessment", "negotiation": "Negotiation Assistant",
        }
        cols = st.columns(len(labels))
        for col, (key, label) in zip(cols, labels.items()):
            with col:
                status = statuses.get(key, "waiting")
                icon = {"waiting": "◷", "processing": "⟳", "completed": "✓", "failed": "!"}.get(status, "◷")
                st.caption(f"{icon} {label}: {status.title()}")


def render_analysis_job_status() -> None:
    """Show running or failed job feedback without pinning stale success banners across pages."""
    status = st.session_state.get("cw_live_submission_status", "idle")
    if status == "running":
        _render_running_analysis_status()
    elif status == "failed" and st.session_state.get("cw_current_page") in {"new_analysis", "analysis_overview", "price_estimation"}:
        error = st.session_state.get("cw_live_submission_error")
        st.error(f"Analysis failed. {error}" if error else "Analysis failed. Please review the vehicle details and try again.")


def get_active_live_analysis(state: Mapping[str, Any]) -> dict[str, Any] | None:
    """Return the active real analysis, never falling back to a mock record."""
    analysis_id = state.get("cw_active_live_analysis_id")
    analyses = state.get("cw_live_analyses", {})
    if analysis_id is None or not isinstance(analyses, Mapping):
        return None
    record = analyses.get(analysis_id)
    return dict(record) if isinstance(record, Mapping) else None


def render_module_state_notice(record: Mapping[str, Any], stage: str) -> bool:
    """Render a truthful module state; return True when no result is ready to render."""
    status = (record.get("module_status") or {}).get(stage)
    labels = {
        "price_estimation": "Price Estimation", "similar_vehicles": "Similar Vehicles",
        "market_patterns": "Vehicle Market Matches", "depreciation_forecast": "Price Scenarios",
        "deal_intelligence": "Deal Assessment", "negotiation": "Negotiation Assistant",
    }
    label = labels.get(stage, "Analysis")
    error = (record.get("module_errors") or {}).get(stage)
    if status in {"waiting", "processing"}:
        st.info(f"{label} is {status}. Completed analysis pages remain available while it runs.")
        return True
    if status == "failed":
        st.error(f"{label} could not be produced. {error or 'Other completed analysis pages remain available.'}")
        return True
    return False


def get_live_analyses(state: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Return successful live analyses newest first from the current session."""
    analyses = state.get("cw_live_analyses", {})
    if not isinstance(analyses, Mapping):
        return []
    records = [dict(record) for record in analyses.values() if isinstance(record, Mapping)]
    return sorted(records, key=lambda item: str(item.get("created_at", "")), reverse=True)


def select_live_analysis(state: MutableMapping[str, Any], analysis_id: str) -> bool:
    """Select a prior successful live analysis without changing its result."""
    analyses = state.get("cw_live_analyses", {})
    if not isinstance(analyses, Mapping) or analysis_id not in analyses:
        return False
    state["cw_active_live_analysis_id"] = analysis_id
    state["cw_live_submission_status"] = "succeeded"
    state["cw_live_submission_error"] = None
    return True


def get_active_negotiation_session(analysis_id: str) -> dict[str, Any] | None:
    """Return the existing negotiation session for an analysis if one was created."""
    manager = st.session_state.get("cw_negotiation_manager")
    ids = st.session_state.get("cw_negotiation_session_ids", {})
    if manager is None or not isinstance(ids, Mapping):
        return None
    session_id = ids.get(analysis_id)
    if not session_id:
        return None
    try:
        return manager.get_session(session_id)
    except Exception:
        return None


def get_optional_reference_image(record: Mapping[str, Any]) -> dict[str, Any] | None:
    """Fetch CarImages reference image metadata only when CARIMAGES_API_KEY is configured."""
    if not os.getenv("CARIMAGES_API_KEY", "").strip():
        return None
    try:
        from src.services.vehicle_image_service import VehicleImageService

        vehicle_features = record.get("vehicle_features") or {}
        # VehicleImageService owns an expiry-aware disk cache. Avoid a second
        # session cache here: CarImages URLs are signed and expire, so retaining
        # one in browser session state can leave a stale image URL on the page.
        result = VehicleImageService(timeout_seconds=8.0).get_reference_image(vehicle_features)
        return result
    except Exception:
        LOGGER.debug("Optional CarImages reference image retrieval failed", exc_info=True)
        return None


def summarize_live_analysis(record: Mapping[str, Any]) -> dict[str, Any]:
    """Extract display-safe statuses and references from one backend record."""
    result = record.get("backend_result") if isinstance(record, Mapping) else None
    result = result if isinstance(result, Mapping) else {}
    regression = result.get("regression_result")
    regression = regression if isinstance(regression, Mapping) else {}
    interval = regression.get("prediction_interval_90_eur")
    interval = interval if isinstance(interval, Mapping) else {}
    comparative = result.get("comparative_result")
    comparative = comparative if isinstance(comparative, Mapping) else {}
    evidence = comparative.get("evidence")
    evidence = evidence if isinstance(evidence, Mapping) else {}
    stats = comparative.get("price_stats")
    stats = stats if isinstance(stats, Mapping) and comparative.get("price_estimate_eligible") is True else {}
    patterns = result.get("market_patterns_result")
    patterns = patterns if isinstance(patterns, Mapping) else {}
    depreciation = result.get("depreciation_result")
    depreciation = depreciation if isinstance(depreciation, Mapping) else {}
    deal = result.get("deal_intelligence_result")
    deal = deal if isinstance(deal, Mapping) else {}
    current_deal = deal.get("current_deal_assessment")
    current_deal = current_deal if isinstance(current_deal, Mapping) else deal
    deal_comparables = current_deal.get("comparable_comparison")
    deal_comparables = deal_comparables if isinstance(deal_comparables, Mapping) else {}
    deal_stats = deal_comparables.get("price_stats")
    deal_stats = deal_stats if isinstance(deal_stats, Mapping) else {}

    def finite_or_none(value: Any) -> float | None:
        try:
            number = float(value)
        except (TypeError, ValueError, OverflowError):
            return None
        return number if math.isfinite(number) else None

    point = finite_or_none(regression.get("point_prediction_eur"))
    lo = finite_or_none(interval.get("lower"))
    hi = finite_or_none(interval.get("upper"))
    ask = finite_or_none(record.get("seller_asking_price_eur"))

    pattern_keys = (
        "global_price_patterns", "global_non_price_patterns",
        "within_brand_price_patterns", "within_brand_non_price_patterns",
    )
    pattern_count = sum(
        len(patterns.get(key, ()))
        for key in pattern_keys
        if isinstance(patterns.get(key, ()), (list, tuple))
    )
    return {
        "point_prediction_eur": point,
        "interval_lower_eur": lo,
        "interval_upper_eur": hi,
        "interval_width_eur": (hi - lo) if (lo is not None and hi is not None) else None,
        "asking_price_eur": ask,
        "asking_vs_estimate_eur": (ask - point) if (ask is not None and point is not None) else None,
        "asking_vs_estimate_pct": ((ask - point) / point * 100.0) if (ask is not None and point is not None and point > 0) else None,
        "comparable_status": comparative.get("status_code", "unavailable"),
        "comparable_status_text": comparative.get("status", "Comparable evidence unavailable"),
        "comparable_price_eligible": comparative.get("price_estimate_eligible") is True,
        "comparable_median_eur": finite_or_none(stats.get("median")),
        "comparable_p25_eur": finite_or_none(stats.get("p25")),
        "comparable_p75_eur": finite_or_none(stats.get("p75")),
        "comparable_min_eur": finite_or_none(stats.get("min")),
        "comparable_max_eur": finite_or_none(stats.get("max")),
        "verified_neighbor_count": int(evidence.get("verified_returned", 0) or 0),
        "exploratory_neighbor_count": int(evidence.get("exploratory_returned", 0) or 0),
        "market_patterns_status": patterns.get("status", "unavailable"),
        "market_pattern_count": pattern_count,
        "depreciation_status": depreciation.get("status", "unavailable"),
        "deal_status": current_deal.get("status", deal.get("status", "unavailable")),
        "deal_model_signal": (current_deal.get("model_comparison") or {}).get("signal", "unavailable"),
        "deal_comparable_signal": (current_deal.get("comparable_comparison") or {}).get("signal", "unavailable"),
        "deal_comparable_count": int(deal_stats.get("n", 0) or 0),
        "deal_comparable_p25_eur": finite_or_none(deal_stats.get("p25")),
        "deal_comparable_median_eur": finite_or_none(deal_stats.get("median")),
        "deal_comparable_p75_eur": finite_or_none(deal_stats.get("p75")),
        "deal_decision_basis": current_deal.get("decision_basis", []),
        "deal_reasons": current_deal.get("reasons", []),
    }
