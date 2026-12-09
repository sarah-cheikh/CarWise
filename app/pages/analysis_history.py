"""Session-only history for successful live backend analyses."""

from __future__ import annotations

import streamlit as st

from app.components.data_tables import render_analyses_action_table
from app.components.metric_cards import render_kpi_card, render_section_header
from app.components.status_badges import render_live_banner
from app.utils.backend import get_live_analyses, summarize_live_analysis
from app.utils.navigation import navigate_to, open_analysis


def render() -> None:
    records = get_live_analyses(st.session_state)
    render_live_banner("History contains only successful analyses stored in this browser session.")
    with st.container(border=True):
        c1, c2, c3 = st.columns([1.8, 1.2, 1.0], vertical_alignment="bottom")
        with c1:
            query = st.text_input("Search vehicle", placeholder="Make, model, year, fuel, or country", key="live_hist_search")
        with c2:
            verdicts = ["All statuses"] + sorted({_status(r) for r in records})
            selected = st.selectbox("Deal status", verdicts, key="live_hist_status")
        with c3:
            if st.button("New Analysis", key="live_hist_new", type="primary", use_container_width=True):
                navigate_to("new_analysis")

    q = query.strip().casefold()
    filtered = []
    for record in records:
        vehicle = record.get("display_vehicle") or {}
        summary = summarize_live_analysis(record)
        haystack = " ".join(str(vehicle.get(k, "")) for k in ("make", "model", "year", "fuel", "country")).casefold()
        if q and q not in haystack:
            continue
        if selected != "All statuses" and _status(record) != selected:
            continue
        filtered.append(record)

    k1, k2, k3 = st.columns(3)
    with k1:
        render_kpi_card("Matching Analyses", str(len(filtered)), f"Out of {len(records)} session analyses")
    with k2:
        render_kpi_card("Under Asking Reference", str(sum(summarize_live_analysis(r)["deal_status"] == "underpriced" for r in filtered)), "Backend deal status only")
    with k3:
        render_kpi_card("Session Storage", "Temporary", "Not saved to a database")
    with st.container(border=True):
        render_section_header("Successful Vehicle Analyses", "Open a live result across the analysis workflow.")
        if filtered:
            render_analyses_action_table(filtered, on_open=lambda aid: open_analysis(aid, "analysis_overview"), key_prefix="live_history")
        else:
            st.info("No completed live analyses match this search. Run a new analysis to populate this list.")


def _status(record: dict) -> str:
    status = summarize_live_analysis(record).get("deal_status") or "unavailable"
    return str(status).replace("_", " ").title()
