"""Page 3 — Analysis Overview."""

from __future__ import annotations

import streamlit as st

from app.components.charts import build_price_comparison_chart
from app.components.metric_cards import render_kpi_card, render_section_header
from app.components.status_badges import render_demo_banner
from app.components.vehicle_card import render_vehicle_summary_card
from app.components.workflow_navigation import render_workflow_strip
from app.data.mock_data import WORKFLOW_STAGES
from app.utils.formatting import (
    format_currency,
    format_currency_range,
    format_delta_currency,
)
from app.utils.navigation import get_active_analysis, navigate_to


def render() -> None:
    """Render the Analysis Overview page introducing the active vehicle evaluation."""
    analysis = get_active_analysis()
    v = analysis["vehicle"]
    pe = analysis["price_estimation"]
    sim = analysis["similar_vehicles"]
    mp = analysis["market_patterns"]
    deal = analysis["deal_intelligence"]
    currency = v.get("currency", "EUR")

    render_demo_banner(
        "Illustrative Demo Data — All values below (including €30,500 estimate and €24,258–€38,349 interval "
        "for the benchmark listing) are static frontend demonstration data."
    )

    # Vehicle Summary
    render_vehicle_summary_card(analysis)

    # Workflow Progress
    with st.container(border=True):
        render_section_header(
            "Analysis Workflow Progress",
            "Navigate directly to any of the six decision-support modules",
        )
        render_workflow_strip(show_descriptions=False, key_prefix="overview_wf")

    # Main Price Summary
    with st.container(border=True):
        render_section_header(
            "Main Price Summary (Illustrative Demo Data)",
            "Comparison of advertised asking price against the illustrative market estimate and 90% prediction interval",
        )
        p1, p2, p3 = st.columns(3)
        with p1:
            render_kpi_card(
                "Estimated Advertised Price",
                format_currency(pe["estimated_price"], currency),
                "Illustrative point estimate (demo data)",
                accent=True,
            )
        with p2:
            render_kpi_card(
                "90% Prediction Interval",
                format_currency_range(pe["interval_low"], pe["interval_high"], currency),
                "Expected advertised asking-price range",
            )
        with p3:
            render_kpi_card(
                "Seller Asking Price",
                format_currency(pe["asking_price"], currency),
                f"vs. estimate: {format_delta_currency(pe['asking_price'], pe['estimated_price'], currency)}",
                badge=deal["verdict"],
            )

        fig = build_price_comparison_chart(
            asking_price=pe["asking_price"],
            estimated_price=pe["estimated_price"],
            interval_low=pe["interval_low"],
            interval_high=pe["interval_high"],
            comparable_median=sim.get("comparable_median"),
            currency=currency,
        )
        st.plotly_chart(fig, use_container_width=True)

    # Evidence Summary
    with st.container(border=True):
        render_section_header(
            "Cross-Module Evidence Summary",
            "Key indicators synthesized from the six CarWise modules (illustrative demo data)",
        )
        e1, e2, e3, e4, e5 = st.columns(5)
        with e1:
            render_kpi_card(
                "Comparable Vehicles",
                f"{sim['verified_count']} verified",
                f"+ {sim['exploratory_count']} exploratory matches",
            )
        with e2:
            med_text = (
                format_currency(sim["comparable_median"], currency)
                if sim["comparable_median"] is not None
                else "Insufficient"
            )
            render_kpi_card(
                "Comparable Median",
                med_text,
                format_currency_range(sim["comparable_min"], sim["comparable_max"], currency),
            )
        with e3:
            render_kpi_card(
                "Market Patterns",
                f"{mp['rules_discovered']} rules",
                f"{mp['frequent_itemsets_count']} frequent itemsets",
            )
        with e4:
            render_kpi_card(
                "Forecast Availability",
                "Available",
                "0–5 yr conditional projection",
            )
        with e5:
            render_kpi_card(
                "Current Deal Verdict",
                deal["verdict"],
                deal["evidence_quality"],
                badge=deal["verdict"],
            )

    # Direct Navigation Cards to all 6 Detailed Module Pages
    with st.container(border=True):
        render_section_header(
            "Explore Detailed Modules",
            "Open each stage for charts, methodology boundaries, and interactive controls",
        )
        row1 = st.columns(3)
        row2 = st.columns(3)
        all_cols = row1 + row2
        for col, stage in zip(all_cols, WORKFLOW_STAGES):
            with col:
                st.markdown(
                    f"""
                    <div class="cw-card-muted" style="margin-bottom:0.45rem;">
                        <div style="font-size:0.74rem;font-weight:700;color:#0D9488;text-transform:uppercase;">
                            Module {stage['step']} · {stage['label']}
                        </div>
                        <div style="font-size:0.98rem;font-weight:700;color:#14263D;margin:0.15rem 0;">
                            {stage['full_name']}
                        </div>
                        <div style="font-size:0.82rem;color:#718096;min-height:2.3rem;">
                            {stage['description']}
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                if st.button(
                    f"Open {stage['full_name']}",
                    key=f"overview_open_{stage['key']}",
                    type="secondary",
                    use_container_width=True,
                ):
                    st.session_state["cw_nav_origin"] = "workflow"
                    navigate_to(stage["key"])
