"""Page 3 — Overview of the active live vehicle analysis."""

from __future__ import annotations

from typing import Any

import streamlit as st

from app.components.charts import build_price_comparison_chart
from app.components.metric_cards import render_kpi_card, render_section_header
from app.components.status_badges import render_badge_html
from app.components.vehicle_card import render_vehicle_summary_card
from app.utils.backend import (
    get_active_live_analysis,
    get_active_negotiation_session,
    get_optional_reference_image,
    summarize_live_analysis,
)
from app.utils.constants import REASON_LABELS
from app.utils.formatting import (
    format_currency,
    format_currency_range,
    format_delta_currency,
    format_status_label,
)
from app.utils.navigation import navigate_to


def _price(value: Any) -> str:
    return format_currency(value, "EUR") if value is not None else "Unavailable"


def _human_reason(value: Any) -> str:
    raw = str(value or "").strip()
    if raw in REASON_LABELS:
        return REASON_LABELS[raw]
    text = raw.replace("_", " ")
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

    if st.session_state.get("cw_just_completed_analysis_id") == record["id"]:
        st.success("Analysis complete. Review the valuation summary and explore each module above.")
        st.session_state["cw_just_completed_analysis_id"] = None

    summary = summarize_live_analysis(record)
    img_res = get_optional_reference_image(record)

    render_vehicle_summary_card(record, summary, image_result=img_res)

    # 1. Price Overview + Chart
    with st.container(border=True):
        render_section_header(
            "Price Overview",
            "The estimate uses vehicle specifications only. Seller asking price is compared separately.",
        )
        est = summary["point_prediction_eur"]
        lo = summary["interval_lower_eur"]
        hi = summary["interval_upper_eur"]
        ask = summary["asking_price_eur"]
        comp_med = summary["comparable_median_eur"] if summary["comparable_price_eligible"] else None
        comp_p25 = summary["comparable_p25_eur"] if summary["comparable_price_eligible"] else None
        comp_p75 = summary["comparable_p75_eur"] if summary["comparable_price_eligible"] else None

        a, b, c, d = st.columns(4)
        with a:
            render_kpi_card("Estimated Advertised Price", _price(est), "Conditional median listing price", accent=True)
        with b:
            interval_text = (
                format_currency_range(lo, hi, "EUR")
                if lo is not None and hi is not None
                else "Unavailable"
            )
            render_kpi_card("90% Prediction Interval", interval_text, "Historical coverage; not an individual guarantee")
        with c:
            render_kpi_card("Seller Asking Price", _price(ask), "Provided separately by buyer")
        with d:
            delta = (
                format_delta_currency(ask, est, "EUR")
                if ask is not None and est is not None
                else "Unavailable"
            )
            render_kpi_card("Asking vs. Estimate", delta, "Difference relative to estimate")

        if est is not None:
            fig = build_price_comparison_chart(
                asking_price=ask,
                estimated_price=est,
                interval_low=lo,
                interval_high=hi,
                comparable_median=comp_med,
                comparable_p25=comp_p25,
                comparable_p75=comp_p75,
                currency="EUR",
            )
            st.plotly_chart(fig, use_container_width=True)

    # 2. Evidence Readiness Across Modules
    with st.container(border=True):
        render_section_header("Available Evidence Across Modules", "Missing or sparse evidence is marked unavailable rather than estimated.")
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            render_kpi_card(
                "Similar Listings",
                format_status_label(summary["comparable_status"]),
                f"{summary['verified_neighbor_count']} confirmed · {summary['exploratory_neighbor_count']} missing details",
                badge=format_status_label(summary["comparable_status"]),
            )
        with c2:
            render_kpi_card(
                "Comparable Median",
                _price(comp_med),
                "Confirmed priced listings only" if comp_med is not None else "Withheld (insufficient/wide spread)",
            )
        with c3:
            render_kpi_card(
                "Market Insights",
                format_status_label(summary["market_patterns_status"]),
                f"{summary['market_pattern_count']} matched rule(s)" if summary["market_patterns_status"] == "matched" else "No matched patterns",
                badge=format_status_label(summary["market_patterns_status"]),
            )
        with c4:
            render_kpi_card(
                "Future Value",
                format_status_label(summary["depreciation_status"]),
                "Conditional cross-sectional scenarios",
                badge=format_status_label(summary["depreciation_status"]),
            )

        if summary["comparable_status"] in {"insufficient", "limited", "error", "unavailable"}:
            st.info(
                f"Comparable status: {summary['comparable_status_text']}. "
                "Confirmed comparable pricing requires at least 5 listings matching power, fuel, transmission, and body type."
            )
        if summary["market_patterns_status"] == "error":
            st.warning("Market insights are unavailable for this analysis.")
        if summary["depreciation_status"] in {"unsupported_extrapolation", "unavailable", "partially_supported"}:
            st.info("Some future-value horizons fall outside observed dataset age or mileage bounds.")

    # 3. Deal Assessment Summary
    with st.container(border=True):
        render_section_header("Deal Assessment Summary", "Synthesizes model interval and eligible confirmed-listing evidence.")
        raw_status = str(summary.get("deal_status") or "unavailable")
        reasons = summary.get("deal_reasons") or []
        has_conflict = "module1_module3_conflicting_signals" in reasons
        display_status = (
            "Mixed / Conflicting Signals"
            if has_conflict and raw_status == "insufficient_evidence"
            else format_status_label(raw_status)
        )
        st.markdown(
            f'<div style="margin-bottom:0.65rem;">{render_badge_html(display_status, tone="warning" if has_conflict else None)}</div>',
            unsafe_allow_html=True,
        )

        signals = st.columns(2)
        with signals[0]:
            st.write(f"**Model-interval signal:** {format_status_label(summary['deal_model_signal'])}")
        with signals[1]:
            st.write(f"**Confirmed-listing signal:** {format_status_label(summary['deal_comparable_signal'])}")

        if summary["deal_comparable_count"] >= 5 and summary["deal_comparable_p25_eur"] is not None and summary["deal_comparable_p75_eur"] is not None:
            st.write(
                f"Confirmed-listing middle half (n={summary['deal_comparable_count']}): "
                f"{format_currency_range(summary['deal_comparable_p25_eur'], summary['deal_comparable_p75_eur'], 'EUR')}."
            )
        basis = summary["deal_decision_basis"]
        if basis:
            st.caption("Evidence used: " + ", ".join(_human_reason(item) for item in basis))
        if reasons:
            st.info("Assessment notes: " + " ".join(_human_reason(item) for item in reasons))

        nav_col1, nav_col2, _ = st.columns([1.2, 1.2, 2.6])
        with nav_col1:
            if st.button("Open Deal Assessment", key=f"ov_deal_{record['id']}", type="secondary", use_container_width=True):
                navigate_to("deal_intelligence")
        with nav_col2:
            if st.button("Prepare Negotiation", key=f"ov_neg_{record['id']}", type="primary", use_container_width=True):
                navigate_to("negotiation")

    # 4. Report Export (Full Analysis + Buyer Summary)
    with st.container(border=True):
        render_section_header(
            "Export Evaluation Report (PDF)",
            "Generate a shareable A4 report from this saved analysis. If you have active negotiation limits or offers, they are automatically included in the full report.",
        )
        neg_session = get_active_negotiation_session(record["id"])
        r1, r2, _ = st.columns([1.3, 1.3, 2.4])
        with r1:
            if st.button("Create Full Report (PDF)", key=f"analysis_pdf_{record['id']}", type="primary", use_container_width=True):
                try:
                    from src.services.pdf_report_service import PDFReportService

                    report_bytes = PDFReportService().generate_full_analysis_report(
                        record["backend_result"],
                        record.get("vehicle_features", {}),
                        negotiation_session=neg_session,
                        image_result=img_res,
                    )
                    st.download_button(
                        "Download Full Report (PDF)",
                        data=report_bytes,
                        file_name=f"carwise-analysis-{record['id']}.pdf",
                        mime="application/pdf",
                        key=f"analysis_pdf_download_{record['id']}",
                        use_container_width=True,
                    )
                except Exception:
                    st.error("The full report could not be created. Please try again.")
        with r2:
            if st.button("Create Buyer Summary (PDF)", key=f"buyer_pdf_{record['id']}", type="secondary", use_container_width=True):
                try:
                    from src.services.pdf_report_service import PDFReportService

                    buyer_bytes = PDFReportService().generate_buyer_summary_report(
                        record["backend_result"],
                        record.get("vehicle_features", {}),
                        image_result=img_res,
                    )
                    st.download_button(
                        "Download Buyer Summary (PDF)",
                        data=buyer_bytes,
                        file_name=f"carwise-buyer-summary-{record['id']}.pdf",
                        mime="application/pdf",
                        key=f"buyer_pdf_download_{record['id']}",
                        use_container_width=True,
                    )
                except Exception:
                    st.error("The buyer summary could not be created. Please try again.")

    st.caption(
        "Scope note: Dated listing price-history trends are unavailable because the dataset does not provide longitudinal repeated observations per vehicle."
    )
