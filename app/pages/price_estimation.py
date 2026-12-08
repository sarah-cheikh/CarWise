"""Page 4 — Price Estimation (Module 1)."""

from __future__ import annotations

import streamlit as st

from app.components.charts import (
    build_actual_vs_predicted_chart,
    build_price_comparison_chart,
    build_price_distribution_chart,
    build_residual_chart,
)
from app.components.metric_cards import render_info_card, render_kpi_card, render_section_header
from app.components.status_badges import render_demo_banner
from app.components.workflow_navigation import render_workflow_strip
from app.data.mock_data import ACTUAL_VS_PREDICTED_DEMO
from app.utils.formatting import (
    format_currency,
    format_currency_range,
    format_delta_currency,
)
from app.utils.navigation import get_active_analysis


def render() -> None:
    """Render Module 1 — Price Estimation."""
    analysis = get_active_analysis()
    v = analysis["vehicle"]
    pe = analysis["price_estimation"]
    sim = analysis["similar_vehicles"]
    currency = v.get("currency", "EUR")

    render_demo_banner(
        "Module 1 Demo Data — Price estimates, intervals, and benchmark scatter charts use static "
        "illustrative mock data and do not come from a live model evaluation."
    )
    render_workflow_strip(show_descriptions=False, key_prefix="m1_wf")
    st.markdown("<div style='height:0.35rem;'></div>", unsafe_allow_html=True)

    # Top Metrics
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card(
            "Estimated Advertised Price",
            format_currency(pe["estimated_price"], currency),
            f"{v['year']} {v['make']} {v['model']}",
            accent=True,
        )
    with c2:
        render_kpi_card(
            "90% Prediction Interval",
            format_currency_range(pe["interval_low"], pe["interval_high"], currency),
            f"Width: {format_currency(pe['interval_high'] - pe['interval_low'], currency)}",
        )
    with c3:
        render_kpi_card(
            "Seller Asking Price",
            format_currency(pe["asking_price"], currency),
            "Listing target price",
        )
    with c4:
        render_kpi_card(
            "Asking vs. Estimate",
            format_delta_currency(pe["asking_price"], pe["estimated_price"], currency),
            "Negative = below estimated market price",
            badge=analysis["deal_intelligence"]["verdict"],
        )

    # Price Comparison & Segment Distribution
    with st.container(border=True):
        render_section_header(
            "Asking Price vs. Estimated Range",
            "Position of the seller's asking price relative to the illustrative point estimate and 90% interval",
        )
        st.plotly_chart(
            build_price_comparison_chart(
                asking_price=pe["asking_price"],
                estimated_price=pe["estimated_price"],
                interval_low=pe["interval_low"],
                interval_high=pe["interval_high"],
                comparable_median=sim.get("comparable_median"),
                currency=currency,
            ),
            use_container_width=True,
        )

    col_dist, col_exp = st.columns([1.8, 1.0])
    with col_dist:
        with st.container(border=True):
            render_section_header(
                "Market Segment Price Distribution (Mock Data)",
                "Illustrative advertised price distribution for comparable specifications",
            )
            st.plotly_chart(
                build_price_distribution_chart(
                    segment_prices=pe["segment_prices"],
                    asking_price=pe["asking_price"],
                    estimated_price=pe["estimated_price"],
                    interval_low=pe["interval_low"],
                    interval_high=pe["interval_high"],
                    currency=currency,
                ),
                use_container_width=True,
            )

    with col_exp:
        with st.container(border=True):
            render_section_header(
                "What the Prediction Interval Means",
                "Understanding conformal uncertainty bounds",
            )
            render_info_card(
                "Advertised Price Spread, Not Transaction Price",
                pe["interval_explanation"],
                muted=True,
            )
            render_info_card(
                "Why Intervals Widen or Narrow",
                "Intervals reflect observed listing dispersion across trim levels, equipment packages, "
                "seller type, and condition notes not captured in core structured attributes.",
                muted=True,
            )

    # Illustrative Historical Benchmark Charts
    with st.container(border=True):
        render_section_header(
            "Illustrative Historical Benchmark Examples (Static Demo Data)",
            "These charts depict illustrative historical reference examples—not an evaluation of a live model in this prototype.",
        )
        ch1, ch2 = st.columns(2)
        with ch1:
            st.plotly_chart(
                build_actual_vs_predicted_chart(ACTUAL_VS_PREDICTED_DEMO, currency="EUR"),
                use_container_width=True,
            )
        with ch2:
            st.plotly_chart(
                build_residual_chart(ACTUAL_VS_PREDICTED_DEMO, currency="EUR"),
                use_container_width=True,
            )
