"""Page 10 — History of completed vehicle analyses in this browser session."""

from __future__ import annotations

import streamlit as st

from app.components.data_tables import render_analyses_action_table
from app.components.metric_cards import render_kpi_card, render_section_header
from app.utils.backend import get_live_analyses, summarize_live_analysis
from app.utils.formatting import format_status_label
from app.utils.navigation import navigate_to, open_analysis


def render() -> None:
    records = get_live_analyses(st.session_state)

    with st.container(border=True):
        c1, c2, c3, c4 = st.columns([1.6, 1.1, 1.1, 0.9], vertical_alignment="bottom")
        with c1:
            query = st.text_input(
                "Search vehicle",
                placeholder="Make, model, year, fuel, or country",
                key="live_hist_search",
            )
        with c2:
            verdicts = ["All statuses"] + sorted({_status(r) for r in records})
            selected = st.selectbox("Deal status", verdicts, key="live_hist_status")
        with c3:
            sort_by = st.selectbox(
                "Sort by",
                [
                    "Newest first",
                    "Asking price: low to high",
                    "Asking price: high to low",
                    "Estimated price: high to low",
                ],
                key="live_hist_sort",
            )
        with c4:
            if st.button("New Vehicle Analysis", key="live_hist_new", type="primary", use_container_width=True):
                navigate_to("new_analysis")

    q = query.strip().casefold()
    filtered = []
    for record in records:
        vehicle = record.get("display_vehicle") or {}
        haystack = " ".join(
            str(vehicle.get(k, "")) for k in ("make", "model", "year", "fuel", "country")
        ).casefold()
        if q and q not in haystack:
            continue
        if selected != "All statuses" and _status(record) != selected:
            continue
        filtered.append(record)

    if sort_by == "Asking price: low to high":
        filtered.sort(key=lambda r: float(r.get("seller_asking_price_eur") or 0))
    elif sort_by == "Asking price: high to low":
        filtered.sort(key=lambda r: float(r.get("seller_asking_price_eur") or 0), reverse=True)
    elif sort_by == "Estimated price: high to low":
        filtered.sort(
            key=lambda r: float(summarize_live_analysis(r).get("point_prediction_eur") or 0),
            reverse=True,
        )

    if records:
        below_n = sum(summarize_live_analysis(r)["deal_status"] == "underpriced" for r in filtered)
        review_n = sum(
            summarize_live_analysis(r)["deal_status"] in {"overpriced", "insufficient_evidence"}
            for r in filtered
        )
        k1, k2, k3 = st.columns(3)
        with k1:
            render_kpi_card("Matching Evaluations", str(len(filtered)), f"Out of {len(records)} session analyses", accent=True)
        with k2:
            render_kpi_card("Below Market Range", str(below_n), "Asking price below available reference bounds")
        with k3:
            render_kpi_card("Above Range / Mixed / Sparse", str(review_n), "Listings requiring closer review")

    with st.container(border=True):
        render_section_header(
            "Vehicle Evaluations in This Session",
            "Open an evaluation to review its available evidence and reports. This list is held in the current browser session only.",
        )
        if filtered:
            render_analyses_action_table(
                filtered,
                on_open=lambda aid: open_analysis(aid, "analysis_overview"),
                key_prefix="live_history",
            )
        else:
            st.info("No analyses in this session match these filters. Start a New Vehicle Analysis to evaluate a listing.")


def _status(record: dict) -> str:
    status = summarize_live_analysis(record).get("deal_status") or "unavailable"
    return format_status_label(status)
