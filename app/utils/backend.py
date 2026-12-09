"""Streamlit-facing adapter for the CarWise analytical services."""

from __future__ import annotations

from collections.abc import Mapping, MutableMapping
from datetime import datetime, timezone
import logging
import math
from typing import Any
from uuid import uuid4

import streamlit as st

from src.services.carwise_service import CarWiseService


LOGGER = logging.getLogger(__name__)
_MISSING_TEXT = {"", "not specified", "unknown", "n/a", "na", "none"}


class BackendInitializationError(RuntimeError):
    """Raised when the model or required serving data cannot be loaded."""


@st.cache_resource(show_spinner=False)
def get_carwise_service() -> CarWiseService:
    """Create one shared heavy backend instance per Streamlit process."""
    try:
        return CarWiseService()
    except Exception as exc:
        LOGGER.exception("Could not initialize the CarWise analysis backend")
        raise BackendInitializationError(
            "CarWise could not load its model and similarity data. Confirm that the "
            "saved model and similarity_pool.parquet are present and readable, then restart the app."
        ) from exc


def _optional_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return None if text.lower() in _MISSING_TEXT else text


def prepare_vehicle_submission(ui_input: Mapping[str, Any]) -> dict[str, Any]:
    """Separate backend features, EUR asking price, and display-only form values."""
    if not isinstance(ui_input, Mapping):
        raise TypeError("Vehicle form input must be a mapping.")

    currency = str(ui_input.get("currency", "")).strip().upper()
    if currency != "EUR":
        raise ValueError("The integrated analysis currently supports EUR asking prices only.")

    try:
        asking_price = float(ui_input.get("asking_price"))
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
        "model": model,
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
            # The UI and downstream report services use the two neighbor frames
            # and evidence fields; retain no duplicate wrapper around those frames.
            comparative = dict(comparative)
            comparative.pop("similarity_result", None)
            stored_result["comparative_result"] = comparative
        analysis_id = f"live_{uuid4().hex}"
        record = {
            "id": analysis_id,
            "created_at": datetime.now(timezone.utc).isoformat(),
            **prepared,
            "backend_result": stored_result,
            "source": "live_backend",
        }
        state["cw_live_analyses"][analysis_id] = record
        state["cw_active_live_analysis_id"] = analysis_id
        state["cw_live_submission_status"] = "succeeded"
        state["cw_live_submission_error"] = None
        return record
    except Exception as exc:
        LOGGER.exception("Vehicle analysis submission failed")
        mark_analysis_submission_failed(state, str(exc))
        raise


def get_active_live_analysis(state: Mapping[str, Any]) -> dict[str, Any] | None:
    """Return the active real analysis, never falling back to a mock record."""
    analysis_id = state.get("cw_active_live_analysis_id")
    analyses = state.get("cw_live_analyses", {})
    if analysis_id is None or not isinstance(analyses, Mapping):
        return None
    record = analyses.get(analysis_id)
    return dict(record) if isinstance(record, Mapping) else None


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

    pattern_keys = (
        "global_price_patterns", "global_non_price_patterns",
        "within_brand_price_patterns", "within_brand_non_price_patterns",
    )
    pattern_count = sum(len(patterns.get(key, ())) for key in pattern_keys if isinstance(patterns.get(key, ()), (list, tuple)))
    return {
        "point_prediction_eur": finite_or_none(regression.get("point_prediction_eur")),
        "interval_lower_eur": finite_or_none(interval.get("lower")),
        "interval_upper_eur": finite_or_none(interval.get("upper")),
        "asking_price_eur": finite_or_none(record.get("seller_asking_price_eur")),
        "comparable_status": comparative.get("status_code", "unavailable"),
        "comparable_status_text": comparative.get("status", "Comparable evidence unavailable"),
        "comparable_price_eligible": comparative.get("price_estimate_eligible") is True,
        "comparable_median_eur": finite_or_none(stats.get("median")),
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
