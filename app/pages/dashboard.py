"""Page 1 — Dashboard."""

from __future__ import annotations

import streamlit as st

from app.components.data_tables import render_analyses_action_table
from app.components.metric_cards import render_kpi_card, render_section_header
from app.components.status_badges import render_demo_banner
from app.components.workflow_navigation import render_workflow_strip
from app.data.mock_data import DASHBOARD_STATS
from app.utils.navigation import navigate_to, open_analysis


def render() -> None:
    """Render the CarWise Dashboard page."""
    render_demo_banner()

    # Welcome hero
    st.markdown(
        """
        <div class="cw-hero">
            <div style="font-size:0.78rem;font-weight:700;letter-spacing:0.06em;text-transform:uppercase;color:#0D9488;margin-bottom:0.35rem;">
                Used-Car Decision Support
            </div>
            <h2 style="font-size:1.75rem;font-weight:700;color:#14263D;margin:0 0 0.45rem 0;line-height:1.2;">
                Your next car decision starts here.
            </h2>
            <p style="font-size:1rem;color:#475569;margin:0;max-width:720px;line-height:1.5;">
                Understand the market, evaluate the price and negotiate with confidence.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    cta1, cta2, _ = st.columns([1.25, 1.35, 2.4])
    with cta1:
        if st.button("Analyze a vehicle", key="dash_analyze_btn", type="primary", use_container_width=True):
            st.session_state["cw_nav_origin"] = "main"
            navigate_to("new_analysis")
    with cta2:
        if st.button("Explore market insights", key="dash_insights_btn", type="secondary", use_container_width=True):
            st.session_state["cw_nav_origin"] = "main"
            navigate_to("market_patterns")

    st.markdown("<div style='height:0.65rem;'></div>", unsafe_allow_html=True)

    # Statistics row
    analyses_map = st.session_state["cw_analyses"]
    analyses_list = list(analyses_map.values())
    total_analyzed = DASHBOARD_STATS["vehicles_analyzed"] + st.session_state.get("cw_total_analyzed_offset", 0)
    saved_count = len(analyses_list)
    recent_count = min(6, len(analyses_list))

    k1, k2, k3 = st.columns(3)
    with k1:
        render_kpi_card(
            "Vehicles Analysed",
            f"{total_analyzed:,}",
            "Cumulative workspace evaluations (demo metric)",
            accent=True,
        )
    with k2:
        render_kpi_card(
            "Saved Analyses",
            str(saved_count),
            "Interactive listings ready to inspect",
        )
    with k3:
        render_kpi_card(
            "Recent Analyses",
            str(recent_count),
            "Most recent evaluations across European markets",
        )

    st.markdown("<div style='height:0.4rem;'></div>", unsafe_allow_html=True)

    # Workflow Overview
    with st.container(border=True):
        render_section_header(
            "Six-Stage Decision Workflow",
            "Estimate → Discover → Compare → Forecast → Decide → Negotiate",
        )
        render_workflow_strip(show_descriptions=True, key_prefix="dash_wf")

    st.markdown("<div style='height:0.5rem;'></div>", unsafe_allow_html=True)

    # Recent Analyses Table
    with st.container(border=True):
        top_left, top_right = st.columns([3.5, 1.0], vertical_alignment="center")
        with top_left:
            render_section_header(
                "Recent Analyses",
                "Open any saved vehicle evaluation to explore its 6-module decision workflow",
            )
        with top_right:
            if st.button("View all analyses", key="dash_view_all", type="secondary", use_container_width=True):
                st.session_state["cw_nav_origin"] = "main"
                navigate_to("analysis_history")

        recent_records = sorted(
            analyses_list,
            key=lambda x: x.get("analysis_date", ""),
            reverse=True,
        )[:6]
        render_analyses_action_table(
            recent_records,
            on_open=lambda aid: open_analysis(aid, "analysis_overview"),
            key_prefix="dash_recent",
        )
