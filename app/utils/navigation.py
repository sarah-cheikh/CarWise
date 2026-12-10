"""Centralized page registry, routing, and Streamlit session-state management."""

from __future__ import annotations

from typing import Any

import streamlit as st

from app.utils.backend import get_active_live_analysis, select_live_analysis, submit_live_analysis
from app.utils.constants import WORKFLOW_STAGES

MAIN_EXPERIENCES: tuple[tuple[str, str, str], ...] = (
    ("market_associations", "Market Insights", "nav_market_insights"),
    ("dashboard", "Vehicle Evaluation", "nav_vehicle_evaluation"),
    ("negotiation", "Negotiation Assistant", "nav_negotiation_assistant"),
    ("depreciation_forecast", "Price Scenarios", "nav_price_scenarios"),
)

EXPERIENCE_PAGES: dict[str, frozenset[str]] = {
    "Market Insights": frozenset({"market_associations", "market_patterns"}),
    "Vehicle Evaluation": frozenset({
        "dashboard", "new_analysis", "analysis_overview", "analysis_history",
        "price_estimation", "similar_vehicles", "deal_intelligence",
    }),
    "Negotiation Assistant": frozenset({"negotiation"}),
    "Price Scenarios": frozenset({"depreciation_forecast"}),
}


def experience_for_page(page_key: str) -> str | None:
    """Return the primary experience that contains an existing page route."""
    return next((name for name, pages in EXPERIENCE_PAGES.items() if page_key in pages), None)

PAGES: dict[str, dict[str, Any]] = {
    "dashboard": {
        "title": "Vehicle Evaluation",
        "subtitle": "Start or reopen a vehicle evaluation and review its available evidence",
        "breadcrumb": "CarWise / Vehicle Evaluation",
        "group": "main",
        "icon": "◈",
        "cta_label": "New Analysis",
        "cta_target": "new_analysis",
    },
    "new_analysis": {
        "title": "Vehicle Evaluation · New Analysis",
        "subtitle": "Enter vehicle specifications; seller asking price is optional",
        "breadcrumb": "CarWise / Vehicle Evaluation / New Analysis",
        "group": "main",
        "icon": "⊕",
        "cta_label": "View Saved History",
        "cta_target": "analysis_history",
    },
    "analysis_overview": {
        "title": "Analysis Overview",
        "subtitle": "Executive summary of estimated price, market evidence, and deal assessment",
        "breadcrumb": "CarWise / Analyses / Overview",
        "group": "analysis",
        "icon": "◎",
        "cta_label": "Start Price Review",
        "cta_target": "price_estimation",
    },
    "analysis_history": {
        "title": "Analysis History",
        "subtitle": "Search, sort, and reopen saved evaluations and their current processing state",
        "breadcrumb": "CarWise / Analysis History",
        "group": "main",
        "icon": "▤",
        "cta_label": "New Analysis",
        "cta_target": "new_analysis",
    },
    "market_associations": {
        "title": "Market Insights",
        "subtitle": "Discover recurring relationships between vehicle characteristics and used-car market segments",
        "breadcrumb": "CarWise / Market Insights",
        "group": "main",
        "icon": "⇄",
        "cta_label": "Start a Vehicle Analysis",
        "cta_target": "new_analysis",
    },
    "price_estimation": {
        "title": "Price Estimation",
        "subtitle": "Estimated advertised price and historical 90% prediction interval",
        "breadcrumb": "CarWise / Price Estimation",
        "group": "workflow",
        "stage": 1,
        "icon": "01",
        "cta_label": "Next: Similar Vehicles",
        "cta_target": "similar_vehicles",
    },
    "market_patterns": {
        "title": "Vehicle Market Matches",
        "subtitle": "Saved market associations whose characteristics match this vehicle",
        "breadcrumb": "CarWise / Vehicle Market Matches",
        "group": "workflow",
        "stage": 2,
        "icon": "02",
        "cta_label": "Next: Similar Vehicles",
        "cta_target": "similar_vehicles",
    },
    "similar_vehicles": {
        "title": "Similar Vehicle Analysis",
        "subtitle": "Confirmed comparable listings shown separately from incomplete matches",
        "breadcrumb": "CarWise / Similar Vehicles",
        "group": "workflow",
        "stage": 3,
        "icon": "03",
        "cta_label": "Next: Deal Assessment",
        "cta_target": "deal_intelligence",
    },
    "depreciation_forecast": {
        "title": "Price Scenarios",
        "subtitle": "Conditional advertised-price scenarios under explicit mileage and age assumptions",
        "breadcrumb": "CarWise / Price Scenarios",
        "group": "workflow",
        "stage": 4,
        "icon": "04",
        "cta_label": "Back to Vehicle Evaluation",
        "cta_target": "dashboard",
    },
    "deal_intelligence": {
        "title": "Deal Assessment",
        "subtitle": "Seller asking price evaluated against model and comparable evidence",
        "breadcrumb": "CarWise / Deal Assessment",
        "group": "workflow",
        "stage": 5,
        "icon": "05",
        "cta_label": "Next: Negotiation Assistant",
        "cta_target": "negotiation",
    },
    "negotiation": {
        "title": "Negotiation Assistant",
        "subtitle": "Prepare evidence-backed arguments and test offers against your limits",
        "breadcrumb": "CarWise / Negotiation Assistant",
        "group": "workflow",
        "stage": 6,
        "icon": "06",
        "cta_label": "Vehicle Evaluation",
        "cta_target": "dashboard",
    },
}


def init_session_state() -> None:
    """Initialize live analysis and page state without loading mock analyses."""
    st.session_state.setdefault("cw_live_analyses", {})
    st.session_state.setdefault("cw_active_live_analysis_id", None)
    st.session_state.setdefault("cw_live_submission_status", "idle")
    st.session_state.setdefault("cw_live_submission_error", None)
    st.session_state.setdefault("cw_reference_images", {})
    if "cw_initialized" in st.session_state:
        return

    st.session_state["cw_initialized"] = True
    st.session_state["cw_current_page"] = "dashboard"
    st.session_state["cw_negotiation_manager"] = None
    st.session_state["cw_negotiation_session_ids"] = {}


def navigate_to(page_key: str) -> None:
    """Update the active page key and trigger a clean rerun."""
    if page_key in PAGES:
        st.session_state["cw_current_page"] = page_key
        st.rerun()


def set_page(page_key: str) -> None:
    """Set current page without forcing an immediate rerun (for callbacks)."""
    if page_key in PAGES:
        st.session_state["cw_current_page"] = page_key


def get_current_page() -> str:
    """Return the active page key."""
    return st.session_state.get("cw_current_page", "dashboard")


def get_active_analysis() -> dict[str, Any] | None:
    """Return the selected successful live analysis; never fall back to mock data."""
    return get_active_live_analysis(st.session_state)


def open_analysis(analysis_id: str, target_page: str = "analysis_overview") -> None:
    """Select a successful session analysis and navigate to its overview."""
    if select_live_analysis(st.session_state, analysis_id):
        st.session_state["cw_current_page"] = target_page
        st.rerun()


def submit_new_vehicle_analysis(vehicle_input: dict[str, Any]) -> str:
    """Run and store a live analysis, then navigate to the overview."""
    analysis_record = submit_live_analysis(vehicle_input, state=st.session_state)
    st.session_state["cw_current_page"] = "analysis_overview"
    return str(analysis_record["id"])


def get_workflow_stages() -> list[dict[str, str]]:
    """Return ordered metadata for the six CarWise analysis stages."""
    return WORKFLOW_STAGES
