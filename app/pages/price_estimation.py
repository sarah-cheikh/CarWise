"""Estimated advertised price for the selected vehicle."""

from __future__ import annotations

import streamlit as st

from app.components.metric_cards import render_info_card, render_kpi_card, render_section_header
from app.components.status_badges import render_live_banner
from app.utils.backend import get_active_live_analysis, summarize_live_analysis
from app.utils.formatting import format_currency, format_currency_range, format_delta_currency


def render() -> None:
    """Render the saved advertised-price estimate for the selected analysis."""
    record = get_active_live_analysis(st.session_state)
    if record is None:
        error = st.session_state.get("cw_live_submission_error")
        if st.session_state.get("cw_live_submission_status") == "failed" and error:
            st.error(f"The latest vehicle analysis failed. No new estimate is available. {error}")
        else:
            st.info("No completed vehicle analysis is selected. Start with New Analysis.")
        return

    summary = summarize_live_analysis(record)
    vehicle = record.get("display_vehicle") or {}
    render_live_banner("The estimate uses vehicle details. The seller's asking price is considered separately.")

    render_section_header(
        "Estimated advertised price",
        f"{vehicle.get('year', 'Year unavailable')} {vehicle.get('make', '')} {vehicle.get('model', '')}".strip(),
    )
    estimate = summary["point_prediction_eur"]
    lower = summary["interval_lower_eur"]
    upper = summary["interval_upper_eur"]
    ask = summary["asking_price_eur"]

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Estimated price", format_currency(estimate, "EUR") if estimate is not None else "Unavailable", "Based on advertised listing prices", accent=True)
    with c2:
        interval = format_currency_range(lower, upper, "EUR") if lower is not None and upper is not None else "Unavailable"
        render_kpi_card("Estimated price range", interval, "90% historical coverage range")
    with c3:
        render_kpi_card("Seller Asking Price", format_currency(ask, "EUR") if ask is not None else "Unavailable", "Buyer-provided listing price")
    with c4:
        delta = format_delta_currency(ask, estimate, "EUR") if ask is not None and estimate is not None else "Unavailable"
        render_kpi_card("Asking vs. Estimate", delta, "Asking price minus estimated advertised price")

    with st.container(border=True):
        render_section_header("How to read this estimate", "This is a reference for advertised listing prices.")
        render_info_card(
            "The interval is not a guarantee",
            "Across past listings, about 90% of comparable predictions were expected to fall within ranges of this kind. "
            "That historical rate does not guarantee that this individual vehicle's price falls inside its range.",
            muted=True,
        )
        render_info_card(
            "Advertised price, not transaction price",
            "The model was trained on advertised asking prices. It does not estimate the final amount paid "
            "after negotiation or predict what a seller will accept.",
            muted=True,
        )
