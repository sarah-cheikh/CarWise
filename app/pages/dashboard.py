"""Page 1 — Live session dashboard."""

from __future__ import annotations

import streamlit as st

from app.components.data_tables import render_analyses_action_table
from app.components.metric_cards import render_kpi_card, render_section_header
from app.components.status_badges import render_live_banner
from app.components.workflow_navigation import render_workflow_strip
from app.utils.backend import get_live_analyses
from app.utils.navigation import navigate_to, open_analysis


def render() -> None:
    """Show only successful analyses created in the current browser session."""
    records = get_live_analyses(st.session_state)
    render_live_banner("Dashboard totals and recent analyses come only from successful backend analyses in this session.")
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
                Review actual advertised-price evidence and the limits of each analysis.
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
        if st.button("Open latest analysis", key="dash_latest_btn", type="secondary", use_container_width=True):
            if records:
                open_analysis(records[0]["id"], "analysis_overview")
            else:
                st.info("There is no completed analysis to open yet.")

    k1, k2, k3 = st.columns(3)
    with k1:
        render_kpi_card("Successful Analyses", str(len(records)), "Current browser session", accent=True)
    with k2:
        render_kpi_card("Latest Deal Status", "—" if not records else _deal_label(records[0]), "From the selected latest backend result")
    with k3:
        render_kpi_card("History Storage", "Session only", "Cleared when this browser session is lost")

    with st.container(border=True):
        render_section_header("Analysis Workflow", "Estimate → Patterns → Compare → Scenarios → Deal → Negotiate")
        render_workflow_strip(show_descriptions=True, key_prefix="dash_wf")

    with st.container(border=True):
        render_section_header("Recent Analyses", "Only successful live backend runs are listed.")
        if records:
            render_analyses_action_table(
                records[:6],
                on_open=lambda analysis_id: open_analysis(analysis_id, "analysis_overview"),
                key_prefix="dash_live",
            )
        else:
            st.info("No successful analyses in this session. Start with Analyze a vehicle.")


def _deal_label(record: dict) -> str:
    result = record.get("backend_result", {})
    deal = result.get("deal_intelligence_result", {}) if isinstance(result, dict) else {}
    assessment = deal.get("current_deal_assessment", {}) if isinstance(deal, dict) else {}
    status = assessment.get("status", deal.get("status", "unavailable")) if isinstance(assessment, dict) else "unavailable"
    return str(status).replace("_", " ").title()
