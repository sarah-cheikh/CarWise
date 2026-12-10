"""Centralized routes and session-state navigation for CareWise."""

from __future__ import annotations

from typing import Any

import streamlit as st


AREA_HOME = {
    "vehicle_evaluation": "dashboard",
    "market_intelligence": "market_overview",
}

AREA_LABELS = {
    "vehicle_evaluation": "Vehicle Evaluation",
    "market_intelligence": "Market Intelligence",
}

PAGES: dict[str, dict[str, Any]] = {
    "landing": {"title": "CareWise", "subtitle": "Used-car market intelligence and decision support", "area": None, "parent": None},
    "dashboard": {"title": "Evaluation Home", "subtitle": "Start an evaluation or reopen a vehicle from this browser session.", "area": "vehicle_evaluation", "parent": "landing"},
    "new_analysis": {"title": "New Vehicle Analysis", "subtitle": "Enter a listing's specifications; seller asking price is optional.", "area": "vehicle_evaluation", "parent": "dashboard"},
    "analysis_overview": {"title": "Analysis Overview", "subtitle": "Review the evidence for this vehicle and open a focused analysis.", "area": "vehicle_evaluation", "parent": "dashboard"},
    "analysis_history": {"title": "Session History", "subtitle": "Reopen evaluations held in this browser session.", "area": "vehicle_evaluation", "parent": "dashboard"},
    "price_estimation": {"title": "Price Estimation", "subtitle": "M1 estimated advertised listing price and prediction interval.", "area": "vehicle_evaluation", "parent": "analysis_overview"},
    "similar_vehicles": {"title": "Similar Vehicles", "subtitle": "M3 comparable listing evidence, separated by match completeness.", "area": "vehicle_evaluation", "parent": "analysis_overview"},
    "market_patterns": {"title": "Vehicle Market Matches", "subtitle": "M2 associations matched to this vehicle's recorded characteristics.", "area": "vehicle_evaluation", "parent": "analysis_overview"},
    "deal_intelligence": {"title": "Deal Assessment", "subtitle": "M5 synthesis of the asking price, model estimate and eligible comparable evidence.", "area": "vehicle_evaluation", "parent": "analysis_overview"},
    "depreciation_forecast": {"title": "Price Scenarios", "subtitle": "M4 conditional advertised-price scenarios under explicit assumptions.", "area": "vehicle_evaluation", "parent": "analysis_overview"},
    "negotiation": {"title": "Negotiation Assistant", "subtitle": "M6 evidence-based offer planning and message preparation.", "area": "vehicle_evaluation", "parent": "analysis_overview"},
    "market_overview": {"title": "Market Overview", "subtitle": "Descriptive summaries from the processed listing pool used by CareWise.", "area": "market_intelligence", "parent": "landing"},
    "market_associations": {"title": "Market Associations", "subtitle": "Explore saved FP-Growth associations and itemsets in the application artifacts.", "area": "market_intelligence", "parent": "market_overview"},
    "research_methodology": {"title": "Research & Methodology", "subtitle": "Inspect the saved experiment configuration, artifacts and methodological boundaries.", "area": "market_intelligence", "parent": "market_overview"},
}

VEHICLE_ANALYSIS_PAGES = frozenset({
    "analysis_overview", "price_estimation", "similar_vehicles", "market_patterns",
    "deal_intelligence", "depreciation_forecast", "negotiation",
})

VEHICLE_ANALYSIS_NAV: tuple[tuple[str, str], ...] = (
    ("analysis_overview", "Analysis Overview"),
    ("price_estimation", "Price Estimation"),
    ("similar_vehicles", "Similar Vehicles"),
    ("market_patterns", "Vehicle Market Matches"),
    ("deal_intelligence", "Deal Assessment"),
    ("depreciation_forecast", "Price Scenarios"),
    ("negotiation", "Negotiation Assistant"),
)

AREA_NAV: dict[str, tuple[tuple[str, str], ...]] = {
    "vehicle_evaluation": (
        ("dashboard", "Evaluation Home"),
        ("new_analysis", "New Vehicle Analysis"),
        ("analysis_history", "Session History"),
    ),
    "market_intelligence": (
        ("market_overview", "Market Overview"),
        ("market_associations", "Market Associations"),
        ("research_methodology", "Research & Methodology"),
    ),
}


def area_for_page(page_key: str) -> str | None:
    return PAGES.get(page_key, PAGES["landing"]).get("area")


def init_session_state() -> None:
    """Initialize navigation and live-analysis state and migrate old form defaults."""
    st.session_state.setdefault("cw_live_analyses", {})
    st.session_state.setdefault("cw_active_live_analysis_id", None)
    st.session_state.setdefault("cw_live_submission_status", "idle")
    st.session_state.setdefault("cw_live_submission_error", None)
    st.session_state.setdefault("cw_reference_images", {})
    st.session_state.setdefault("cw_negotiation_manager", None)
    st.session_state.setdefault("cw_negotiation_session_ids", {})
    if st.session_state.get("cw_ui_architecture_version") != 2:
        for key in (
            "form_make", "form_model", "form_year", "form_mileage", "form_fuel",
            "form_transmission", "form_power", "form_body", "form_country",
            "form_asking_price", "form_currency", "form_disp", "form_drive",
            "form_doors", "form_seats", "form_owners", "form_accident", "form_service",
        ):
            st.session_state.pop(key, None)
        st.session_state["cw_ui_architecture_version"] = 2
    if not st.session_state.get("cw_initialized"):
        st.session_state["cw_initialized"] = True
        st.session_state["cw_current_page"] = "landing"
    elif st.session_state.get("cw_current_page") not in PAGES:
        st.session_state["cw_current_page"] = "landing"


def navigate_to(page_key: str) -> None:
    """Navigate only to registered routes and keep the area in sync."""
    if page_key in PAGES:
        st.session_state["cw_current_page"] = page_key
        st.session_state["cw_active_area"] = area_for_page(page_key)
        st.rerun()


def set_page(page_key: str) -> None:
    """Set current page without forcing an immediate rerun (for callbacks)."""
    if page_key in PAGES:
        st.session_state["cw_current_page"] = page_key
        st.session_state["cw_active_area"] = area_for_page(page_key)


def get_current_page() -> str:
    page_key = st.session_state.get("cw_current_page", "landing")
    return page_key if page_key in PAGES else "landing"


def get_active_analysis() -> dict[str, Any] | None:
    from app.utils.backend import get_active_live_analysis

    return get_active_live_analysis(st.session_state)


def open_analysis(analysis_id: str, target_page: str = "analysis_overview") -> None:
    from app.utils.backend import select_live_analysis

    if target_page not in PAGES or area_for_page(target_page) != "vehicle_evaluation":
        target_page = "analysis_overview"
    if select_live_analysis(st.session_state, analysis_id):
        st.session_state["cw_current_page"] = target_page
        st.session_state["cw_active_area"] = "vehicle_evaluation"
        st.rerun()


def start_analysis_with_asking_price(record: dict[str, Any]) -> None:
    """Open the form with the selected vehicle's values for a price-enabled rerun."""
    vehicle = record.get("display_vehicle") or {}
    st.session_state["cw_form_prefill"] = {
        "make": vehicle.get("make"),
        "model": vehicle.get("model_family_key") or vehicle.get("model"),
        "year": vehicle.get("year"),
        "mileage_km": vehicle.get("mileage_km"),
        "fuel": vehicle.get("fuel"),
        "transmission": vehicle.get("transmission"),
        "power_hp": vehicle.get("power_hp"),
        "body_type": vehicle.get("body_type"),
        "country": vehicle.get("country"),
        "asking_price": None,
        "displacement_cc": vehicle.get("displacement_cc"),
        "drivetrain": vehicle.get("drivetrain"),
        "doors": vehicle.get("doors"),
        "seats": vehicle.get("seats"),
        "previous_owners": vehicle.get("previous_owners"),
        "accident_history": vehicle.get("accident_history"),
        "service_history": vehicle.get("service_history"),
    }
    for key in (
        "form_make", "form_model", "form_year", "form_mileage", "form_fuel",
        "form_transmission", "form_power", "form_body", "form_country",
        "form_asking_price", "form_currency", "form_disp", "form_drive",
        "form_doors", "form_seats", "form_owners", "form_accident", "form_service",
    ):
        st.session_state.pop(key, None)
    st.session_state["cw_current_page"] = "new_analysis"
    st.session_state["cw_active_area"] = "vehicle_evaluation"
    st.rerun()


def submit_new_vehicle_analysis(vehicle_input: dict[str, Any]) -> str:
    from app.utils.backend import submit_live_analysis

    analysis_record = submit_live_analysis(vehicle_input, state=st.session_state)
    st.session_state["cw_current_page"] = "analysis_overview"
    st.session_state["cw_active_area"] = "vehicle_evaluation"
    return str(analysis_record["id"])
