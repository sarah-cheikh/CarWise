"""Centralized page registry, routing, and Streamlit session-state management."""

from __future__ import annotations

from copy import deepcopy
from datetime import date
from typing import Any

import streamlit as st

from app.data.mock_data import (
    DEFAULT_ANALYSIS_ID,
    WORKFLOW_STAGES,
    build_mock_analysis_from_submission,
    get_mock_analyses_catalog,
)

PAGES: dict[str, dict[str, Any]] = {
    "dashboard": {
        "title": "Dashboard",
        "subtitle": "Portfolio overview and recent vehicle evaluations",
        "breadcrumb": "CarWise / Dashboard",
        "group": "main",
        "icon": "◈",
        "cta_label": "New Analysis",
        "cta_target": "new_analysis",
    },
    "new_analysis": {
        "title": "New Vehicle Analysis",
        "subtitle": "Enter listing specifications to launch an illustrative 6-stage evaluation",
        "breadcrumb": "CarWise / New Vehicle Analysis",
        "group": "main",
        "icon": "⊕",
        "cta_label": "View Saved History",
        "cta_target": "analysis_history",
    },
    "analysis_overview": {
        "title": "Analysis Overview",
        "subtitle": "Executive snapshot across all six decision-support modules",
        "breadcrumb": "CarWise / Analyses / Overview",
        "group": "analysis",
        "icon": "◎",
        "cta_label": "Open Negotiation",
        "cta_target": "negotiation",
    },
    "analysis_history": {
        "title": "My Analyses",
        "subtitle": "Search, filter, and reopen previous mock vehicle evaluations",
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
    """Initialize frontend session state once per browser session."""
    if "cw_initialized" in st.session_state:
        return

    catalog = get_mock_analyses_catalog()
    st.session_state["cw_initialized"] = True
    st.session_state["cw_current_page"] = "dashboard"
    st.session_state["cw_analyses"] = deepcopy(catalog)
    st.session_state["cw_active_analysis_id"] = DEFAULT_ANALYSIS_ID
    st.session_state["cw_negotiation_states"] = {}
    st.session_state["cw_mileage_assumption"] = 15000
    st.session_state["cw_selected_scenario"] = "Typical annual mileage (15,000 km/yr)"
    st.session_state["cw_total_analyzed_offset"] = 0

    _sync_negotiation_state(DEFAULT_ANALYSIS_ID)


def _sync_negotiation_state(analysis_id: str) -> None:
    """Ensure negotiation state exists for the given analysis ID."""
    neg_states = st.session_state["cw_negotiation_states"]
    if analysis_id in neg_states:
        return

    analysis = st.session_state["cw_analyses"][analysis_id]
    neg = analysis["negotiation"]
    neg_states[analysis_id] = {
        "max_budget": int(neg["default_max_budget"]),
        "target_price": int(neg["default_target_price"]),
        "offers": deepcopy(neg["initial_offers"]),
        "suggested_message": neg["suggested_message"],
        "last_submission_feedback": None,
    }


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


def get_active_analysis() -> dict[str, Any]:
    """Return the active mock analysis record from session state."""
    analyses = st.session_state["cw_analyses"]
    active_id = st.session_state.get("cw_active_analysis_id", DEFAULT_ANALYSIS_ID)
    if active_id not in analyses:
        active_id = DEFAULT_ANALYSIS_ID
        st.session_state["cw_active_analysis_id"] = active_id
    _sync_negotiation_state(active_id)
    return analyses[active_id]


def get_active_negotiation_state() -> dict[str, Any]:
    """Return mutable session state for the active analysis negotiation."""
    active_id = st.session_state.get("cw_active_analysis_id", DEFAULT_ANALYSIS_ID)
    _sync_negotiation_state(active_id)
    return st.session_state["cw_negotiation_states"][active_id]


def open_analysis(analysis_id: str, target_page: str = "analysis_overview") -> None:
    """Activate a saved or newly created analysis and navigate to overview."""
    if analysis_id in st.session_state["cw_analyses"]:
        st.session_state["cw_active_analysis_id"] = analysis_id
        _sync_negotiation_state(analysis_id)
        st.session_state["cw_current_page"] = target_page
        st.rerun()


def submit_new_vehicle_analysis(vehicle_input: dict[str, Any]) -> str:
    """Store user-entered specs, attach a predefined mock analysis, and navigate."""
    new_id = f"custom_{len(st.session_state['cw_analyses']) + 1}_{date.today().strftime('%Y%m%d')}"
    analysis_record = build_mock_analysis_from_submission(new_id, vehicle_input)
    st.session_state["cw_analyses"][new_id] = analysis_record
    st.session_state["cw_active_analysis_id"] = new_id
    st.session_state["cw_total_analyzed_offset"] = (
        st.session_state.get("cw_total_analyzed_offset", 0) + 1
    )
    _sync_negotiation_state(new_id)
    st.session_state["cw_current_page"] = "analysis_overview"
    return new_id


def get_workflow_stages() -> list[dict[str, str]]:
    """Return ordered metadata for the six CarWise analysis stages."""
    return WORKFLOW_STAGES
