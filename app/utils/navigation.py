"""Centralized page registry, routing, and Streamlit session-state management."""

from __future__ import annotations

from typing import Any

import streamlit as st

from app.data.mock_data import WORKFLOW_STAGES
from app.utils.backend import get_active_live_analysis, select_live_analysis, submit_live_analysis

PAGES: dict[str, dict[str, Any]] = {
    "dashboard": {
        "title": "Dashboard",
        "subtitle": "A quick view of your recent vehicle analyses",
        "breadcrumb": "CarWise / Dashboard",
        "group": "main",
        "icon": "◈",
        "cta_label": "New Analysis",
        "cta_target": "new_analysis",
    },
    "new_analysis": {
        "title": "New Vehicle Analysis",
        "subtitle": "Add vehicle details to review an advertised-price estimate and supporting evidence",
        "breadcrumb": "CarWise / New Vehicle Analysis",
        "group": "main",
        "icon": "⊕",
        "cta_label": "View Saved History",
        "cta_target": "analysis_history",
    },
    "analysis_overview": {
        "title": "Analysis Overview",
        "subtitle": "A clear summary of the selected vehicle and its available evidence",
        "breadcrumb": "CarWise / Analyses / Overview",
        "group": "analysis",
        "icon": "◎",
        "cta_label": "Open Negotiation",
        "cta_target": "negotiation",
    },
    "analysis_history": {
        "title": "Analysis History",
        "subtitle": "Search and reopen analyses saved in this browser session",
        "breadcrumb": "CarWise / Analysis History",
        "group": "main",
        "icon": "▤",
        "cta_label": "New Analysis",
        "cta_target": "new_analysis",
    },
    "price_estimation": {
        "title": "Price Estimation",
        "subtitle": "Estimated advertised price and its historical 90% range",
        "breadcrumb": "CarWise / Price Estimation",
        "group": "workflow",
        "stage": 1,
        "icon": "01",
        "cta_label": "Next: Market Insights",
        "cta_target": "market_patterns",
    },
    "market_patterns": {
        "title": "Market Insights",
        "subtitle": "Listing patterns that may provide context for this vehicle",
        "breadcrumb": "CarWise / Market Insights",
        "group": "workflow",
        "stage": 2,
        "icon": "02",
        "cta_label": "Next: Similar Vehicles",
        "cta_target": "similar_vehicles",
    },
    "similar_vehicles": {
        "title": "Similar Vehicle Analysis",
        "subtitle": "Listings with confirmed details, shown separately from listings with unknown details",
        "breadcrumb": "CarWise / Similar Vehicles",
        "group": "workflow",
        "stage": 3,
        "icon": "03",
        "cta_label": "Next: Future Value",
        "cta_target": "depreciation_forecast",
    },
    "depreciation_forecast": {
        "title": "Future Value",
        "subtitle": "Conditional advertised-price projections under stated age and mileage assumptions",
        "breadcrumb": "CarWise / Future Value",
        "group": "workflow",
        "stage": 4,
        "icon": "04",
        "cta_label": "Next: Deal Assessment",
        "cta_target": "deal_intelligence",
    },
    "deal_intelligence": {
        "title": "Deal Assessment",
        "subtitle": "Compare the asking price with available estimates and verified listings",
        "breadcrumb": "CarWise / Deal Assessment",
        "group": "workflow",
        "stage": 5,
        "icon": "05",
        "cta_label": "Next: Negotiation Assistant",
        "cta_target": "negotiation",
    },
    "negotiation": {
        "title": "Negotiation Assistant",
        "subtitle": "Explore offers using your budget and the evidence available for this vehicle",
        "breadcrumb": "CarWise / Negotiation Assistant",
        "group": "workflow",
        "stage": 6,
        "icon": "06",
        "cta_label": "Back to Overview",
        "cta_target": "analysis_overview",
    },
}


def init_session_state() -> None:
    """Initialize live analysis and page state without loading mock analyses."""
    # These defaults also support sessions that were already initialized by an
    # earlier app version during Streamlit hot reload.
    st.session_state.setdefault("cw_live_analyses", {})
    st.session_state.setdefault("cw_active_live_analysis_id", None)
    st.session_state.setdefault("cw_live_submission_status", "idle")
    st.session_state.setdefault("cw_live_submission_error", None)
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
