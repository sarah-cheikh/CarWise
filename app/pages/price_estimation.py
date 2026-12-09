"""Page 4 — Live Module 1 advertised-price estimate."""

from __future__ import annotations

import streamlit as st

from app.components.metric_cards import render_info_card, render_kpi_card, render_section_header
from app.components.status_badges import render_live_banner
from app.components.workflow_navigation import render_workflow_strip
from app.utils.backend import get_active_live_analysis, summarize_live_analysis
from app.utils.formatting import format_currency, format_currency_range, format_delta_currency


def render() -> None:
    """Render only the actual Module 1 result stored for the active live analysis."""
    record = get_active_live_analysis(st.session_state)
    if record is None:
        error = st.session_state.get("cw_live_submission_error")
        if st.session_state.get("cw_live_submission_status") == "failed" and error:
            st.error(f"The latest vehicle analysis failed. No new estimate is available. {error}")
        else:
            st.info("No completed live vehicle analysis is selected. Submit a vehicle from New Analysis first.")
        return

    summary = summarize_live_analysis(record)
    vehicle = record.get("display_vehicle") or {}
    render_live_banner("Module 1 output. The seller asking price is compared separately and is not a model feature.")
    render_workflow_strip(show_descriptions=False, key_prefix="m1_wf")

    render_section_header(
        "Advertised-Price Estimate",
        f"{vehicle.get('year', 'Year unavailable')} {vehicle.get('make', '')} {vehicle.get('model', '')}".strip(),
    )
    estimate = summary["point_prediction_eur"]
    lower = summary["interval_lower_eur"]
    upper = summary["interval_upper_eur"]
    ask = summary["asking_price_eur"]

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Predicted Advertised Price", format_currency(estimate, "EUR") if estimate is not None else "Unavailable", "Module 1 point estimate", accent=True)
    with c2:
        interval = format_currency_range(lower, upper, "EUR") if lower is not None and upper is not None else "Unavailable"
        render_kpi_card("90% Prediction Interval", interval, "Historical marginal coverage interval")
    with c3:
        render_kpi_card("Seller Asking Price", format_currency(ask, "EUR") if ask is not None else "Unavailable", "Buyer-provided listing price")
    with c4:
        delta = format_delta_currency(ask, estimate, "EUR") if ask is not None and estimate is not None else "Unavailable"
        render_kpi_card("Asking vs. Estimate", delta, "Asking price minus estimated advertised price")

    with st.container(border=True):
        render_section_header("How to interpret this estimate", "This is a model reference for advertised listing prices.")
        render_info_card(
            "The interval is not a guarantee",
            "The interval reflects nominal marginal coverage calibrated from historical listings. "
            "The historical coverage is a population-level measure, not a guarantee that this individual "
            "vehicle's advertised price falls inside the interval.",
            muted=True,
        )
        render_info_card(
            "Advertised price, not transaction price",
            "The model was trained on advertised asking prices. It does not estimate the final amount paid "
            "after negotiation or predict what a seller will accept.",
            muted=True,
        )

    render_workflow_strip(show_descriptions=False, key_prefix="m1_wf_bottom")
