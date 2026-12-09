"""Page 1 — Live session dashboard."""

from __future__ import annotations

import streamlit as st

from app.components.data_tables import render_analyses_action_table
from app.components.metric_cards import render_kpi_card, render_section_header
from app.components.workflow_navigation import render_workflow_strip
from app.utils.backend import get_live_analyses, summarize_live_analysis
from app.utils.formatting import format_currency, format_delta_currency, format_status_label
from app.utils.navigation import navigate_to, open_analysis
from app.utils.vehicle_catalog import display_make, display_model


def render() -> None:
    """Show live session workspace overview and recent evaluations."""
    records = get_live_analyses(st.session_state)

    st.markdown(
        """
        <div class="cw-hero">
            <div style="font-size:0.74rem;font-weight:700;letter-spacing:0.06em;text-transform:uppercase;color:#0D9488;margin-bottom:0.32rem;">
                Used-Car Decision Support
            </div>
            <h2 style="font-size:1.65rem;font-weight:700;color:#14263D;margin:0 0 0.4rem 0;line-height:1.2;">
                Evaluate any listing before you negotiate.
            </h2>
            <p style="font-size:0.95rem;color:#475569;margin:0;max-width:740px;line-height:1.5;">
                Compare a seller's asking price against advertised-price estimates, verified comparable listings,
                market patterns, and conditional future-value scenarios—with transparent uncertainty bounds.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    cta1, cta2, _ = st.columns([1.25, 1.35, 2.4])
    with cta1:
        if st.button("Analyze a vehicle", key="dash_analyze_btn", type="primary", use_container_width=True):
            navigate_to("new_analysis")
    with cta2:
        if records:
            if st.button("Open latest analysis", key="dash_latest_btn", type="secondary", use_container_width=True):
                open_analysis(records[0]["id"], "analysis_overview")
        else:
            if st.button("View session history", key="dash_hist_btn", type="secondary", use_container_width=True):
                navigate_to("analysis_history")

    if not records:
        with st.container(border=True):
            render_section_header(
                "How the 6-Stage Evaluation Works",
                "Start by entering a listing's specifications and asking price. CarWise runs all six analytical stages together.",
            )
            render_workflow_strip(show_descriptions=True, key_prefix="dash_wf_guide", include_overview=False)
            st.info(
                "No vehicles have been evaluated in this browser session yet. "
                "Have the make, model, registration year, mileage, fuel, transmission, power (hp), and EUR asking price ready, then click **Analyze a vehicle**."
            )
        return

    latest = records[0]
    latest_sum = summarize_live_analysis(latest)
    latest_v = latest.get("display_vehicle") or {}
    latest_name = " ".join(
        str(x) for x in (
            latest_v.get("year"),
            display_make(latest_v.get("make", "")) if latest_v.get("make") else "",
            display_model(latest_v.get("model", "")) if latest_v.get("model") else "",
        ) if x
    )
    below_count = sum(summarize_live_analysis(r)["deal_status"] == "underpriced" for r in records)

    k1, k2, k3 = st.columns(3)
    with k1:
        render_kpi_card(
            "Session Evaluations",
            str(len(records)),
            "Completed analyses in this browser session",
            accent=True,
        )
    with k2:
        est_str = format_currency(latest_sum["point_prediction_eur"], "EUR") if latest_sum["point_prediction_eur"] is not None else "Unavailable"
        delta_str = (
            format_delta_currency(latest_sum["asking_price_eur"], latest_sum["point_prediction_eur"], "EUR")
            if latest_sum["asking_price_eur"] is not None and latest_sum["point_prediction_eur"] is not None
            else "—"
        )
        render_kpi_card(
            "Latest Vehicle",
            latest_name or "Selected analysis",
            f"Est. {est_str} · Ask diff {delta_str}",
            badge=format_status_label(latest_sum["deal_status"]),
        )
    with k3:
        render_kpi_card(
            "Below Market Range",
            str(below_count),
            f"Out of {len(records)} evaluated listing(s)",
        )

    with st.container(border=True):
        top_left, top_right = st.columns([3.5, 1.0], vertical_alignment="center")
        with top_left:
            render_section_header("Recent Evaluations", "Select any completed vehicle analysis to review across all modules.")
        with top_right:
            if st.button("View all", key="dash_view_all", type="secondary", use_container_width=True):
                navigate_to("analysis_history")

        render_analyses_action_table(
            records[:6],
            on_open=lambda analysis_id: open_analysis(analysis_id, "analysis_overview"),
            key_prefix="dash_live",
        )
