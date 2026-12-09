"""Live Module 5 asking-price deal assessment."""

from __future__ import annotations

import streamlit as st

from app.components.metric_cards import render_kpi_card, render_section_header
from app.components.status_badges import render_live_banner
from app.components.workflow_navigation import render_workflow_strip
from app.utils.backend import get_active_live_analysis
from app.utils.formatting import format_currency, format_currency_range


def render() -> None:
    record = get_active_live_analysis(st.session_state)
    if record is None:
        st.info("Select or create a live vehicle analysis to view deal intelligence.")
        return
    result = record.get("backend_result", {})
    deal = result.get("deal_intelligence_result", {}) if isinstance(result, dict) else {}
    assessment = deal.get("current_deal_assessment", {}) if isinstance(deal, dict) else {}
    model = assessment.get("model_comparison", {}) if isinstance(assessment, dict) else {}
    comp = assessment.get("comparable_comparison", {}) if isinstance(assessment, dict) else {}
    stats = comp.get("price_stats", {}) if isinstance(comp, dict) else {}
    future = deal.get("future_ownership_outlook", {}) if isinstance(deal, dict) else {}
    ask = record.get("seller_asking_price_eur")
    render_live_banner("The current deal assessment compares the asking price with available model and verified-comparable references. Future scenarios are separate; no transaction price or seller behavior is predicted.")
    render_workflow_strip(show_descriptions=False, key_prefix="live_m5")
    with st.container(border=True):
        render_section_header("Current asking-price assessment", "Only the service's returned assessment and evidence are shown.")
        st.subheader(str(assessment.get("status", deal.get("status", "unavailable")).replace("_", " ")).title())
        a, b, c = st.columns(3)
        with a:
            render_kpi_card("Seller asking price", format_currency(ask, "EUR"), "Listing price provided separately")
        with b:
            render_kpi_card("Model reference", format_currency(model.get("point_prediction_eur"), "EUR") if model.get("available") else "Unavailable", f"Signal: {model.get('signal', 'unavailable')}")
        with c:
            render_kpi_card("Verified comparable reference", format_currency(stats.get("median"), "EUR") if comp.get("available") else "Withheld", f"Signal: {comp.get('signal', 'unavailable')}")
        interval = model.get("prediction_interval_90_eur") or {}
        if interval.get("lower") is not None and interval.get("upper") is not None:
            st.caption("Model 90% prediction interval: " + format_currency_range(interval["lower"], interval["upper"], "EUR") + ". Historical marginal coverage, not a guarantee for this vehicle.")
        if comp.get("available"):
            st.caption(f"Verified comparable priced listings: {stats.get('n', 'unavailable')} · middle half: {format_currency_range(stats.get('p25'), stats.get('p75'), 'EUR')}")
        else:
            st.info("No eligible comparable-price reference was used. Exploratory listings do not support this verdict.")
        basis = assessment.get("decision_basis") or []
        st.write("**Decision evidence:** " + (", ".join(map(str, basis)) if basis else "No usable price references"))
        for reason in assessment.get("reasons", []) or []:
            st.caption("• " + str(reason).replace("_", " "))
    with st.container(border=True):
        render_section_header("Future ownership outlook", "Displayed separately from today's asking-price assessment.")
        st.write("Status: " + str(future.get("status", "unavailable")).replace("_", " "))
        forecasts = future.get("forecasts", []) or []
        supported = [row for row in forecasts if isinstance(row, dict) and row.get("status") == "estimated"]
        if supported:
            st.dataframe(supported, use_container_width=True, hide_index=True)
        else:
            st.info("No supported future price scenarios are available for the saved assumptions.")
        for limitation in future.get("limitations", []) or []:
            st.caption("• " + str(limitation))
