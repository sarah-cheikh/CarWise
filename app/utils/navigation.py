"""Centralized page registry, routing, and Streamlit session-state management."""

from __future__ import annotations

from typing import Any

import streamlit as st

from app.data.mock_data import WORKFLOW_STAGES
from app.utils.backend import get_active_live_analysis, select_live_analysis, submit_live_analysis

PAGES: dict[str, dict[str, Any]] = {
    "dashboard": {
        "title": "Dashboard",
        "subtitle": "Session overview and recent live vehicle evaluations",
        "breadcrumb": "CarWise / Dashboard",
        "group": "main",
        "icon": "◈",
        "cta_label": "New Analysis",
        "cta_target": "new_analysis",
    },
    "new_analysis": {
        "title": "New Vehicle Analysis",
        "subtitle": "Enter listing specifications to run a live CarWise evaluation",
        "breadcrumb": "CarWise / New Vehicle Analysis",
        "group": "main",
        "icon": "⊕",
        "cta_label": "View Saved History",
        "cta_target": "analysis_history",
    },
    "analysis_overview": {
        "title": "Analysis Overview",
        "subtitle": "Evidence summary for the selected live vehicle analysis",
        "breadcrumb": "CarWise / Analyses / Overview",
        "group": "analysis",
        "icon": "◎",
        "cta_label": "Open Negotiation",
        "cta_target": "negotiation",
    },
    "analysis_history": {
        "title": "My Analyses",
        "subtitle": "Search and reopen successful analyses from this browser session",
        "breadcrumb": "CarWise / My Analyses",
        "group": "main",
        "icon": "▤",
        "cta_label": "New Analysis",
        "cta_target": "new_analysis",
    },
    "price_estimation": {
        "title": "Price Estimation",
        "subtitle": "Module 1 — Illustrative advertised-price point estimate and prediction interval",
        "breadcrumb": "CarWise / Workflow / 1. Price Estimation",
        "group": "workflow",
        "stage": 1,
        "icon": "01",
        "cta_label": "Next: Market Patterns",
        "cta_target": "market_patterns",
    },
    "market_patterns": {
        "title": "Market Pattern Discovery",
        "subtitle": "Module 2 — Descriptive co-occurrence patterns and association rules",
        "breadcrumb": "CarWise / Workflow / 2. Market Patterns",
        "group": "workflow",
        "stage": 2,
        "icon": "02",
        "cta_label": "Next: Similar Vehicles",
        "cta_target": "similar_vehicles",
    },
    "similar_vehicles": {
        "title": "Similar Vehicle Analysis",
        "subtitle": "Module 3 — Verified comparable listings and exploratory market matches",
        "breadcrumb": "CarWise / Workflow / 3. Similar Vehicles",
        "group": "workflow",
        "stage": 3,
        "icon": "03",
        "cta_label": "Next: Price Scenarios",
        "cta_target": "depreciation_forecast",
    },
    "depreciation_forecast": {
        "title": "Conditional Price Scenarios",
        "subtitle": "Module 4 — Cross-sectional advertised-price scenarios under age/mileage assumptions",
        "breadcrumb": "CarWise / Workflow / 4. Conditional Price Scenarios",
        "group": "workflow",
        "stage": 4,
        "icon": "04",
        "cta_label": "Next: Deal Intelligence",
        "cta_target": "deal_intelligence",
    },
    "deal_intelligence": {
        "title": "Deal Intelligence",
        "subtitle": "Module 5 — Separate current deal assessment and future ownership outlook",
        "breadcrumb": "CarWise / Workflow / 5. Deal Intelligence",
        "group": "workflow",
        "stage": 5,
        "icon": "05",
        "cta_label": "Next: Negotiation",
        "cta_target": "negotiation",
    },
    "negotiation": {
        "title": "Negotiation Intelligence",
        "subtitle": "Module 6 — Offer timeline, buyer constraints, and market-grounded guidance",
        "breadcrumb": "CarWise / Workflow / 6. Negotiation",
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
