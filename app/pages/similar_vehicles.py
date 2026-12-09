"""Live Module 3 verified and exploratory listing evidence."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app.components.metric_cards import render_kpi_card, render_section_header
from app.components.status_badges import render_live_banner
from app.components.workflow_navigation import render_workflow_strip
from app.utils.backend import get_active_live_analysis
from app.utils.formatting import format_currency


def render() -> None:
    record = get_active_live_analysis(st.session_state)
    if record is None:
        st.info("Select or create a live vehicle analysis to view comparable listings.")
        return
    result = record.get("backend_result", {})
    comparison = result.get("comparative_result", {}) if isinstance(result, dict) else {}
    verified = _frame(comparison.get("verified_neighbors"))
    exploratory = _frame(comparison.get("exploratory_neighbors"))
    evidence = comparison.get("evidence") if isinstance(comparison.get("evidence"), dict) else {}
    stats = comparison.get("price_stats") if isinstance(comparison.get("price_stats"), dict) else {}

    render_live_banner("Verified neighbors and exploratory listings are separate. Unknown technical fields are not confirmations; exploratory rows never support the comparable-price reference.")
    render_workflow_strip(show_descriptions=False, key_prefix="live_m3")
    a, b, c = st.columns(3)
    with a:
        render_kpi_card("Verified Returned", str(len(verified)), "Backend strict criteria")
    with b:
        render_kpi_card("Exploratory Returned", str(len(exploratory)), "Relaxed candidates; context only")
    with c:
        render_kpi_card("Comparable Price Reference", format_currency(stats.get("median"), "EUR") if comparison.get("price_estimate_eligible") else "Withheld", "Verified priced neighbors only")

    st.caption(f"Evidence status: {comparison.get('status', 'unavailable')} · {evidence.get('verified_returned', len(verified))} verified returned · {evidence.get('exploratory_returned', len(exploratory))} exploratory returned")
    if comparison.get("reasons"):
        st.info("Evidence notes: " + "; ".join(map(str, comparison["reasons"])))
    threshold = st.slider("Maximum normalized distance", 0.0, 1.0, 1.0, 0.05, key=f"live_m3_dist_{record['id']}")
    for label, frame in (("Verified listings", verified), ("Exploratory listings", exploratory)):
        shown = frame
        if "distance" in shown.columns:
            shown = shown[pd.to_numeric(shown["distance"], errors="coerce") <= threshold]
        with st.container(border=True):
            render_section_header(label, "Lower normalized distance means closer within the backend's distance definition; it is not a calibrated match percentage.")
            if shown.empty:
                st.info("No listings in this category meet the selected distance filter.")
            else:
                st.dataframe(shown, use_container_width=True, hide_index=True)
    st.caption("No similarity percentage is displayed: distance and feature coverage are not calibrated probabilities or percentages of equivalence.")


def _frame(value) -> pd.DataFrame:
    if isinstance(value, pd.DataFrame):
        return value.copy()
    if isinstance(value, (list, tuple)):
        return pd.DataFrame(value)
    return pd.DataFrame()
