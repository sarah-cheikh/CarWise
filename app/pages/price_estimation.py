"""Page 4 — Estimated advertised price and 90% prediction interval."""

from __future__ import annotations

import streamlit as st

from app.components.charts import build_price_comparison_chart
from app.components.metric_cards import render_info_card, render_kpi_card, render_section_header
from app.utils.backend import get_active_live_analysis, summarize_live_analysis
from app.utils.formatting import (
    format_currency,
    format_currency_range,
    format_delta_currency,
)
from app.utils.vehicle_catalog import display_make, display_model


def render() -> None:
    """Render the saved advertised-price estimate and interval visualization."""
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
    estimate = summary["point_prediction_eur"]
    lower = summary["interval_lower_eur"]
    upper = summary["interval_upper_eur"]
    ask = summary["asking_price_eur"]
    comp_med = summary["comparable_median_eur"] if summary["comparable_price_eligible"] else None
    comp_p25 = summary["comparable_p25_eur"] if summary["comparable_price_eligible"] else None
    comp_p75 = summary["comparable_p75_eur"] if summary["comparable_price_eligible"] else None

    make_txt = display_make(vehicle.get("make", "")) if vehicle.get("make") else ""
    model_txt = display_model(vehicle.get("model", "")) if vehicle.get("model") else ""
    vehicle_title = " ".join(str(x) for x in (vehicle.get("year"), make_txt, model_txt) if x)

    render_section_header(
        vehicle_title or "Estimated advertised price",
        "Model prediction uses vehicle specifications only; seller asking price is plotted separately for comparison.",
    )

    # Interval spread & position badge
    width_sub = "90% historical coverage range"
    if lower is not None and upper is not None and estimate and estimate > 0:
        width_eur = upper - lower
        half_pct = (width_eur / 2.0) / estimate * 100.0
        width_sub = f"Interval width: {format_currency(width_eur, 'EUR')} (±{half_pct:.0f}% around estimate)"

    pos_badge = None
    pos_tone = None
    if ask is not None and lower is not None and upper is not None:
        if ask < lower:
            pos_badge, pos_tone = "Below 90% Range", "success"
        elif ask > upper:
            pos_badge, pos_tone = "Above 90% Range", "danger"
        else:
            pos_badge, pos_tone = "Within 90% Range", "teal"

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card(
            "Estimated Advertised Price",
            format_currency(estimate, "EUR") if estimate is not None else "Unavailable",
            "Conditional median advertised listing price",
            accent=True,
        )
    with c2:
        interval = format_currency_range(lower, upper, "EUR") if lower is not None and upper is not None else "Unavailable"
        render_kpi_card("90% Prediction Interval", interval, width_sub)
    with c3:
        render_kpi_card(
            "Seller Asking Price",
            format_currency(ask, "EUR") if ask is not None else "Unavailable",
            "Entered separately by buyer",
        )
    with c4:
        delta = format_delta_currency(ask, estimate, "EUR") if ask is not None and estimate is not None else "Unavailable"
        render_kpi_card(
            "Asking vs. Estimate",
            delta,
            "Positive = asking above model median",
            badge=pos_badge,
            badge_tone=pos_tone,
        )

    # Visualization
    with st.container(border=True):
        render_section_header(
            "Price Positioning & Uncertainty Range",
            "Where the seller's asking price sits relative to the model estimate, its 90% prediction interval, and eligible confirmed comparables.",
        )
        if estimate is not None:
            fig = build_price_comparison_chart(
                asking_price=ask,
                estimated_price=estimate,
                interval_low=lower,
                interval_high=upper,
                comparable_median=comp_med,
                comparable_p25=comp_p25,
                comparable_p75=comp_p75,
                currency="EUR",
            )
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("Price positioning chart is unavailable because the point estimate could not be computed.")

    # Plain-language interpretation & caveats
    with st.container(border=True):
        render_section_header(
            "How to Interpret This Estimate",
            "Understanding model uncertainty and advertised-price boundaries before comparing listings.",
        )
        e1, e2, e3 = st.columns(3)
        with e1:
            render_info_card(
                "What the estimate represents",
                "The model outputs the conditional median advertised asking price for listings with these core specifications. "
                "Trim packages, cosmetic condition, and optional equipment are not included in structured model features.",
                muted=True,
            )
        with e2:
            render_info_card(
                "What the 90% interval means",
                "Across past calibration listings, roughly 90% of advertised prices fell within intervals constructed this way. "
                "It measures historical dispersion—not a guarantee that this exact car's value lies inside the bounds.",
                muted=True,
            )
        with e3:
            render_info_card(
                "Advertised vs. transaction price",
                "All training data consists of public asking prices rather than completed sale prices. "
                "The model does not predict final negotiated settlement amounts or seller flexibility.",
                muted=True,
            )
