"""Page 3 — Overview of the active live vehicle analysis."""

from __future__ import annotations

from typing import Any

import streamlit as st

from app.components.metric_cards import render_kpi_card, render_section_header
from app.components.status_badges import render_live_banner
from app.components.workflow_navigation import render_workflow_strip
from app.utils.backend import get_active_live_analysis, summarize_live_analysis
from app.utils.formatting import format_currency, format_currency_range


def _label(value: Any) -> str:
    return str(value or "unavailable").replace("_", " ").capitalize()


def _price(value: Any) -> str:
    return format_currency(value, "EUR") if value is not None else "Unavailable"


def render() -> None:
    """Display actual saved backend results; never fall back to a mock record."""
    record = get_active_live_analysis(st.session_state)
    if record is None:
        error = st.session_state.get("cw_live_submission_error")
        if st.session_state.get("cw_live_submission_status") == "failed" and error:
            st.error(f"The latest vehicle analysis failed. No new result is available. {error}")
        else:
            st.info("No completed live vehicle analysis is selected. Submit a vehicle from New Analysis first.")
        return

    summary = summarize_live_analysis(record)
    vehicle = record.get("display_vehicle") or {}

    render_live_banner(
        "This page and the workflow pages use the saved result for the selected live backend analysis. Unsupported evidence is shown as unavailable."
    )
    st.subheader(
        " ".join(str(value) for value in (vehicle.get("year"), vehicle.get("make"), vehicle.get("model")) if value)
    )
    st.caption(
        f"{vehicle.get('mileage_km', 'Mileage unavailable'):,.0f} km · "
        f"{vehicle.get('fuel') or 'Fuel not specified'} · {vehicle.get('transmission') or 'Transmission not specified'}"
        if isinstance(vehicle.get("mileage_km"), (int, float))
        else f"{vehicle.get('fuel') or 'Fuel not specified'} · {vehicle.get('transmission') or 'Transmission not specified'}"
    )

    with st.container(border=True):
        render_section_header("Vehicle Price Evidence", "The seller's ask is separate from the model inputs.")
        a, b, c = st.columns(3)
        with a:
            render_kpi_card("Predicted Advertised Price", _price(summary["point_prediction_eur"]), "Module 1 point estimate", accent=True)
        with b:
            interval_text = (
                format_currency_range(summary["interval_lower_eur"], summary["interval_upper_eur"], "EUR")
                if summary["interval_lower_eur"] is not None and summary["interval_upper_eur"] is not None
                else "Unavailable"
            )
            render_kpi_card("90% Prediction Interval", interval_text, "Historical marginal coverage; not an individual guarantee")
        with c:
            render_kpi_card("Seller Asking Price", _price(summary["asking_price_eur"]), "Provided separately by the buyer")

    with st.container(border=True):
        render_section_header("Evidence Availability", "Unavailable evidence is not replaced with a mock value.")
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            render_kpi_card(
                "Comparable Evidence",
                _label(summary["comparable_status"]),
                f"{summary['verified_neighbor_count']} verified · {summary['exploratory_neighbor_count']} exploratory",
            )
        with c2:
            median = summary["comparable_median_eur"] if summary["comparable_price_eligible"] else None
            render_kpi_card("Comparable Price Reference", _price(median), "Verified neighbors only; withheld if ineligible")
        with c3:
            render_kpi_card(
                "Market Patterns",
                _label(summary["market_patterns_status"]),
                f"{summary['market_pattern_count']} matched patterns" if summary["market_patterns_status"] == "matched" else "No matched pattern results",
            )
        with c4:
            render_kpi_card("Depreciation Projection", _label(summary["depreciation_status"]), "Conditional advertised-price scenario")

        if summary["comparable_status"] in {"insufficient", "limited", "error", "unavailable"}:
            st.info(
                f"Comparable status: {summary['comparable_status_text']}. "
                "The comparable price reference is not used unless the backend marks it eligible."
            )
        if summary["market_patterns_status"] == "error":
            st.warning("Market-pattern retrieval is unavailable for this analysis.")
        if summary["depreciation_status"] in {"unsupported_extrapolation", "unavailable", "partially_supported"}:
            st.info("Some or all future projections are unsupported for these input characteristics.")

    with st.container(border=True):
        render_section_header("Deal Assessment", "The verdict uses the available price references and may report insufficient evidence.")
        status = _label(summary["deal_status"])
        st.markdown(f"### {status}")
        signals = st.columns(2)
        with signals[0]:
            st.write(f"**Model signal:** {_label(summary['deal_model_signal'])}")
        with signals[1]:
            st.write(f"**Comparable signal:** {_label(summary['deal_comparable_signal'])}")
        if summary["deal_comparable_count"] >= 5 and summary["deal_comparable_p25_eur"] is not None and summary["deal_comparable_p75_eur"] is not None:
            st.write(
                f"The comparable signal uses {summary['deal_comparable_count']} eligible verified priced listings; "
                f"their middle half is {format_currency_range(summary['deal_comparable_p25_eur'], summary['deal_comparable_p75_eur'], 'EUR')}."
            )
        else:
            st.caption("No eligible verified comparable-price range was used for the deal assessment.")
        basis = summary["deal_decision_basis"]
        if basis:
            st.caption("Decision references: " + ", ".join(_label(item) for item in basis))
        reasons = summary["deal_reasons"]
        if reasons:
            st.info("Assessment notes: " + "; ".join(_label(item) for item in reasons))

    with st.container(border=True):
        render_section_header("Price History", "Historical listing changes require dated observations for the same listing.")
        st.info("Price-history analysis is unavailable: this checkout does not contain the configured D3 price-history source data. No historical trend is inferred from the current asking price.")

    if st.button("Prepare analysis PDF", key=f"analysis_pdf_{record['id']}"):
        try:
            from src.services.pdf_report_service import PDFReportService

            report_bytes = PDFReportService().generate_full_analysis_report(
                record["backend_result"], record.get("vehicle_features", {}),
            )
            st.download_button(
                "Download analysis PDF", data=report_bytes,
                file_name=f"carwise-analysis-{record['id']}.pdf", mime="application/pdf",
                key=f"analysis_pdf_download_{record['id']}",
            )
        except Exception as exc:
            st.error(f"The report could not be generated: {exc}")

    render_workflow_strip(show_descriptions=False, key_prefix="overview_wf")
