"""Page 10 — Analysis History."""

from __future__ import annotations

import streamlit as st

from app.components.data_tables import render_analyses_action_table
from app.components.metric_cards import render_kpi_card, render_section_header
from app.components.status_badges import render_demo_banner
from app.utils.navigation import navigate_to, open_analysis


def render() -> None:
    """Render the Analysis History page with search, verdict filters, and open actions."""
    render_demo_banner(
        "Mock Analysis History — Includes preloaded demo listings and any custom analyses submitted during this session."
    )

    analyses = list(st.session_state["cw_analyses"].values())

    # Search and filter controls
    with st.container(border=True):
        f1, f2, f3, f4 = st.columns([1.8, 1.2, 1.1, 0.9], vertical_alignment="bottom")
        with f1:
            query = st.text_input(
                "Search vehicle, fuel, or country",
                placeholder="e.g., BMW, Golf, Hybrid, Germany...",
                key="hist_search",
            )
        with f2:
            verdict_options = [
                "All verdicts",
                "Underpriced",
                "Fairly priced",
                "Overpriced",
                "Conflicting evidence",
                "Insufficient evidence",
            ]
            selected_verdict = st.selectbox("Deal verdict", options=verdict_options, key="hist_verdict")
        with f3:
            sort_by = st.selectbox(
                "Sort by",
                options=["Newest date", "Asking price (low–high)", "Asking price (high–low)"],
                key="hist_sort",
            )
        with f4:
            if st.button("New Analysis", key="hist_new_btn", type="primary", use_container_width=True):
                st.session_state["cw_nav_origin"] = "main"
                navigate_to("new_analysis")

    # Apply filtering
    q_norm = query.strip().lower()
    filtered = []
    for item in analyses:
        v = item["vehicle"]
        verdict = item["deal_intelligence"]["verdict"]
        if selected_verdict != "All verdicts" and verdict != selected_verdict:
            continue
        if q_norm:
            haystack = " ".join(
                [
                    str(v.get("make", "")),
                    str(v.get("model", "")),
                    str(v.get("year", "")),
                    str(v.get("fuel", "")),
                    str(v.get("country", "")),
                ]
            ).lower()
            if q_norm not in haystack:
                continue
        filtered.append(item)

    if sort_by == "Newest date":
        filtered.sort(key=lambda x: x.get("analysis_date", ""), reverse=True)
    elif sort_by == "Asking price (low–high)":
        filtered.sort(key=lambda x: x["vehicle"].get("asking_price", 0))
    else:
        filtered.sort(key=lambda x: x["vehicle"].get("asking_price", 0), reverse=True)

    # Quick summary KPIs
    k1, k2, k3 = st.columns(3)
    with k1:
        render_kpi_card("Matching Analyses", str(len(filtered)), f"Out of {len(analyses)} total saved")
    with k2:
        underpriced_n = sum(1 for a in filtered if a["deal_intelligence"]["verdict"] == "Underpriced")
        render_kpi_card("Underpriced Deals", str(underpriced_n), "Below estimated market benchmark")
    with k3:
        flagged_n = sum(
            1
            for a in filtered
            if a["deal_intelligence"]["verdict"] in ("Overpriced", "Conflicting evidence", "Insufficient evidence")
        )
        render_kpi_card("Needs Closer Review", str(flagged_n), "Overpriced, conflicting, or sparse evidence")

    with st.container(border=True):
        render_section_header(
            "Saved Vehicle Analyses",
            "Click Open on any row to load that vehicle across all six decision-support modules",
        )
        render_analyses_action_table(
            filtered,
            on_open=lambda aid: open_analysis(aid, "analysis_overview"),
            key_prefix="hist_tbl",
        )
