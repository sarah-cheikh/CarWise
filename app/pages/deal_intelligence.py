"""Assess the asking price using the available vehicle evidence."""

from __future__ import annotations

import streamlit as st

from app.components.metric_cards import render_kpi_card, render_section_header
from app.components.status_badges import render_live_banner
from app.utils.backend import get_active_live_analysis
from app.utils.formatting import format_currency, format_currency_range


def render() -> None:
    record = get_active_live_analysis(st.session_state)
    if record is None:
        st.info("Select or create a vehicle analysis to review the asking price.")
        return
    result = record.get("backend_result", {})
    deal = result.get("deal_intelligence_result", {}) if isinstance(result, dict) else {}
    assessment = deal.get("current_deal_assessment", {}) if isinstance(deal, dict) else {}
    model = assessment.get("model_comparison", {}) if isinstance(assessment, dict) else {}
    comp = assessment.get("comparable_comparison", {}) if isinstance(assessment, dict) else {}
    stats = comp.get("price_stats", {}) if isinstance(comp, dict) else {}
    future = deal.get("future_ownership_outlook", {}) if isinstance(deal, dict) else {}
    ask = record.get("seller_asking_price_eur")
    render_live_banner("The asking price is compared with the estimated price and any eligible confirmed listings. Future-value scenarios are separate; no sale price or seller behavior is predicted.")
    with st.container(border=True):
        render_section_header("Asking-price assessment", "The result reflects the evidence available for this vehicle.")
        st.subheader(str(assessment.get("status", deal.get("status", "unavailable")).replace("_", " ")).title())
        a, b, c = st.columns(3)
        with a:
            render_kpi_card("Seller asking price", format_currency(ask, "EUR"), "Listing price provided separately")
        with b:
            render_kpi_card("Estimated price", format_currency(model.get("point_prediction_eur"), "EUR") if model.get("available") else "Unavailable", f"Comparison: {_signal(model.get('signal'))}")
        with c:
            render_kpi_card("Confirmed-listing reference", format_currency(stats.get("median"), "EUR") if comp.get("available") else "Unavailable", f"Comparison: {_signal(comp.get('signal'))}")
        interval = model.get("prediction_interval_90_eur") or {}
        if interval.get("lower") is not None and interval.get("upper") is not None:
            st.caption("Estimated price range: " + format_currency_range(interval["lower"], interval["upper"], "EUR") + ". Its historical coverage is not a guarantee for this vehicle.")
        if comp.get("available"):
            st.caption(f"Confirmed listings with prices: {stats.get('n', 'unavailable')} · middle half of prices: {format_currency_range(stats.get('p25'), stats.get('p75'), 'EUR')}")
        else:
            st.info("There are not enough confirmed listings with valid prices for a comparable-price reference. Listings with missing details are not used for this assessment.")
        basis = assessment.get("decision_basis") or []
        st.write("**Evidence used:** " + (", ".join(_plain_reason(value) for value in basis) if basis else "No usable price references"))
        for reason in assessment.get("reasons", []) or []:
            st.caption("• " + _plain_reason(reason))
    with st.container(border=True):
        render_section_header("Future value", "Shown separately from today's asking-price assessment.")
        st.write("Evidence status: " + str(future.get("status", "unavailable")).replace("_", " ").capitalize())
        forecasts = future.get("forecasts", []) or []
        supported = [row for row in forecasts if isinstance(row, dict) and row.get("status") == "estimated"]
        if supported:
            rows = [{
                "Years from now": row.get("forecast_horizon_years", "Unavailable"),
                "Vehicle age": row.get("projected_vehicle_age_years", "Unavailable"),
                "Mileage (km)": row.get("projected_mileage_km", "Unavailable"),
                "Estimated advertised price": format_currency(row.get("estimated_future_advertised_price_eur"), "EUR") if row.get("estimated_future_advertised_price_eur") is not None else "Unavailable",
            } for row in supported]
            st.dataframe(rows, use_container_width=True, hide_index=True)
        else:
            st.info("No supported future price scenarios are available for the saved assumptions.")
        for limitation in future.get("limitations", []) or []:
            st.caption("• " + str(limitation))


def _signal(value) -> str:
    return {
        "below": "asking price is below the reference",
        "above": "asking price is above the reference",
        "within": "asking price is within the reference range",
        "unavailable": "not enough evidence",
    }.get(str(value or "unavailable"), str(value).replace("_", " "))


def _plain_reason(value) -> str:
    text = str(value or "").replace("_", " ")
    replacements = {
        "module1": "estimated price",
        "module2": "market insights",
        "module3": "confirmed listing evidence",
        "module4": "future value",
        "module5": "deal assessment",
        "module6": "negotiation guidance",
        "prediction interval": "estimated price range",
        "price reference ineligible": "price reference unavailable",
    }
    for source, target in replacements.items():
        text = text.replace(source, target)
    return text.strip().capitalize()
