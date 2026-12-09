"""Page 3 — Overview of the active live vehicle analysis."""

from __future__ import annotations

from typing import Any

import streamlit as st

from app.components.metric_cards import render_kpi_card, render_section_header
from app.components.status_badges import render_live_banner
from app.utils.backend import get_active_live_analysis, summarize_live_analysis
from app.utils.formatting import format_currency, format_currency_range, format_delta_currency


def _label(value: Any) -> str:
    text = str(value or "unavailable").replace("_", " ")
    for source, target in {
        "module1": "estimated price",
        "module2": "market insights",
        "module3": "similar listing",
        "module4": "future value",
        "module5": "deal assessment",
        "module6": "negotiation guidance",
        "prediction interval": "estimated price range",
    }.items():
        text = text.replace(source, target)
    return text.capitalize()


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
            st.info("No completed vehicle analysis is selected. Start with New Analysis.")
        return

    summary = summarize_live_analysis(record)
    vehicle = record.get("display_vehicle") or {}

    render_live_banner(
        "Every section below uses the same saved analysis. Evidence that is missing or not strong enough is shown as unavailable."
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
        render_section_header("Price overview", "The estimate uses vehicle details. The seller's asking price is assessed separately.")
        a, b, c, d = st.columns(4)
        with a:
            render_kpi_card("Estimated advertised price", _price(summary["point_prediction_eur"]), "A reference based on listed prices", accent=True)
        with b:
            interval_text = (
                format_currency_range(summary["interval_lower_eur"], summary["interval_upper_eur"], "EUR")
                if summary["interval_lower_eur"] is not None and summary["interval_upper_eur"] is not None
                else "Unavailable"
            )
            render_kpi_card("Estimated price range", interval_text, "90% historical coverage; not a guarantee for this car")
        with c:
            render_kpi_card("Seller Asking Price", _price(summary["asking_price_eur"]), "Provided separately by the buyer")
        with d:
            delta = format_delta_currency(summary["asking_price_eur"], summary["point_prediction_eur"], "EUR") if summary["asking_price_eur"] is not None and summary["point_prediction_eur"] is not None else "Unavailable"
            render_kpi_card("Asking price vs. estimate", delta, "Difference relative to the estimate")

    with st.container(border=True):
        render_section_header("Available evidence", "Missing evidence is shown as unavailable.")
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            render_kpi_card(
                "Similar-listing evidence",
                _label(summary["comparable_status"]),
                f"{summary['verified_neighbor_count']} confirmed · {summary['exploratory_neighbor_count']} with missing details",
            )
        with c2:
            median = summary["comparable_median_eur"] if summary["comparable_price_eligible"] else None
            render_kpi_card("Comparable price reference", _price(median), "Confirmed listings only; shown when eligible")
        with c3:
            render_kpi_card(
                "Market insights",
                _label(summary["market_patterns_status"]),
                f"{summary['market_pattern_count']} matched patterns" if summary["market_patterns_status"] == "matched" else "No matched pattern results",
            )
        with c4:
            render_kpi_card("Future value", _label(summary["depreciation_status"]), "Conditional advertised-price projection")

        if summary["comparable_status"] in {"insufficient", "limited", "error", "unavailable"}:
            st.info(
                f"Comparable status: {summary['comparable_status_text']}. "
                "A comparable-price reference is shown only when enough confirmed listings with valid prices are available."
            )
        if summary["market_patterns_status"] == "error":
            st.warning("Market insights are unavailable for this analysis.")
        if summary["depreciation_status"] in {"unsupported_extrapolation", "unavailable", "partially_supported"}:
            st.info("Some or all future projections are unsupported for these input characteristics.")

    with st.container(border=True):
        render_section_header("Deal Assessment", "The verdict uses the available price references and may report insufficient evidence.")
        status = _label(summary["deal_status"])
        st.markdown(f"### {status}")
        signals = st.columns(2)
        with signals[0]:
            st.write(f"**Estimated-price signal:** {_label(summary['deal_model_signal'])}")
        with signals[1]:
            st.write(f"**Confirmed-listing signal:** {_label(summary['deal_comparable_signal'])}")
        if summary["deal_comparable_count"] >= 5 and summary["deal_comparable_p25_eur"] is not None and summary["deal_comparable_p75_eur"] is not None:
            st.write(
                f"The similar-listing signal uses {summary['deal_comparable_count']} eligible confirmed listings with prices; "
                f"their middle half is {format_currency_range(summary['deal_comparable_p25_eur'], summary['deal_comparable_p75_eur'], 'EUR')}."
            )
        else:
            st.caption("No eligible verified comparable-price range was used for the deal assessment.")
        basis = summary["deal_decision_basis"]
        if basis:
            st.caption("Evidence considered: " + ", ".join(_label(item) for item in basis))
        reasons = summary["deal_reasons"]
        if reasons:
            st.info("Assessment notes: " + "; ".join(_label(item) for item in reasons))

    with st.container(border=True):
        render_section_header("Price history", "A trend requires dated observations for the same listing.")
        st.info("Price history is unavailable because dated listing records are not included in this analysis. No trend is inferred from today's asking price.")

    if st.button("Create analysis report", key=f"analysis_pdf_{record['id']}"):
        try:
            from src.services.pdf_report_service import PDFReportService

            report_bytes = PDFReportService().generate_full_analysis_report(
                record["backend_result"], record.get("vehicle_features", {}),
            )
            st.download_button(
                "Download report (PDF)", data=report_bytes,
                file_name=f"carwise-analysis-{record['id']}.pdf", mime="application/pdf",
                key=f"analysis_pdf_download_{record['id']}",
            )
        except Exception:
            st.error("The report could not be created. Please try again.")
