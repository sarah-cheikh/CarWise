"""Page 3 — Overview of the active live vehicle analysis (verdict first, plain language)."""

from __future__ import annotations

import html
import math

import streamlit as st

from app.components.charts import build_price_comparison_chart
from app.components.metric_cards import render_kpi_card, render_section_header
from app.components.vehicle_banner import render_vehicle_photo, vehicle_chips_html, vehicle_title
from app.utils.backend import (
    get_active_live_analysis,
    get_active_negotiation_session,
    get_optional_reference_image,
    summarize_live_analysis,
)
from app.utils.formatting import format_currency, format_currency_range
from app.utils.navigation import navigate_to
from app.utils.plain_language import plain_reason, signal_phrase, verdict_summary


def _price(value) -> str:
    return format_currency(value, "EUR") if value is not None else "Unavailable"


def _meaning_lines(summary: dict) -> list[str]:
    """Short plain-language bullets explaining the analysis."""
    lines: list[str] = []
    est = summary["point_prediction_eur"]
    ask = summary["asking_price_eur"]
    pct = summary["asking_vs_estimate_pct"]
    if est is not None and ask is not None and pct is not None:
        direction = "above" if pct > 0 else "below"
        lines.append(
            f"**Price:** the seller asks {_price(ask)}. Our estimate for this kind of car is {_price(est)}, "
            f"so the asking price is about {abs(pct):.0f}% {direction} it."
        )

    n_ver = summary["verified_neighbor_count"]
    if summary["comparable_price_eligible"] and summary["comparable_median_eur"] is not None:
        lines.append(
            f"**Similar cars:** we found {n_ver} very similar cars for sale. "
            f"Their typical price is {_price(summary['comparable_median_eur'])}."
        )
    elif n_ver > 0:
        lines.append(
            f"**Similar cars:** we found {n_ver} similar cars, but not enough (at least 5 are needed) "
            "to give a reliable typical price."
        )
    else:
        lines.append(
            "**Similar cars:** we could not find very similar cars for this exact combination, "
            "so the verdict relies mostly on our price estimate."
        )

    if summary["market_patterns_status"] == "matched":
        lines.append(
            f"**Market context:** {summary['market_pattern_count']} listing pattern(s) match this car. "
            "They add context but do not change the price."
        )
    else:
        lines.append("**Market context:** no listing patterns matched this car.")

    if summary["depreciation_status"] == "available":
        lines.append("**Future value:** scenarios for the next years are ready in step 4.")
    else:
        lines.append("**Future value:** can only be partly estimated for this car (see step 4).")
    return lines


def _render_listing_unusualness(record: dict) -> None:
    statuses = record.get("optional_module_status")
    statuses = statuses if isinstance(statuses, dict) else {}
    status = statuses.get("M8", "unavailable")
    backend_result = record.get("backend_result")
    backend_result = backend_result if isinstance(backend_result, dict) else {}
    result = backend_result.get("m8_unusualness_result")
    result = result if isinstance(result, dict) else {}

    with st.container(border=True):
        render_section_header("Listing Unusualness (Experimental)")
        score = result.get("score")
        if status == "completed" and isinstance(score, (int, float)) and not isinstance(score, bool) and math.isfinite(float(score)):
            st.metric("Unusualness score", f"{float(score):.3f}")
            st.write("Higher scores indicate greater unusualness relative to the reference training population.")
            st.caption(
                "Experimental score only. It is not a probability and does not indicate fraud, overpricing, "
                "incorrect vehicle details, or mechanical problems."
            )
        elif status == "error":
            st.info("The experimental unusualness score could not be produced. Other vehicle evaluation results remain available.")
        else:
            st.info("The experimental unusualness score is currently unavailable. Other vehicle evaluation results remain available.")


def render() -> None:
    """Display saved backend results; never fall back to a mock record."""
    record = get_active_live_analysis(st.session_state)
    if record is None:
        error = st.session_state.get("cw_live_submission_error")
        if st.session_state.get("cw_live_submission_status") == "failed" and error:
            st.error(f"The latest vehicle analysis failed. No new result is available. {error}")
        else:
            st.info("No completed vehicle analysis is selected. Start with New Analysis.")
        return

    if st.session_state.get("cw_just_completed_analysis_id") == record["id"]:
        st.success("Analysis complete. Here is the summary of this car.")
        st.session_state["cw_just_completed_analysis_id"] = None

    summary = summarize_live_analysis(record)
    img_res = get_optional_reference_image(record)
    vehicle = record.get("display_vehicle") or {}
    verdict = verdict_summary(summary)

    est = summary["point_prediction_eur"]
    lo = summary["interval_lower_eur"]
    hi = summary["interval_upper_eur"]
    ask = summary["asking_price_eur"]
    eligible = summary["comparable_price_eligible"]
    comp_med = summary["comparable_median_eur"] if eligible else None
    comp_p25 = summary["comparable_p25_eur"] if eligible else None
    comp_p75 = summary["comparable_p75_eur"] if eligible else None

    # 1. Hero: photo + car + verdict
    with st.container(border=True):
        left, right = st.columns([1.35, 2.65], vertical_alignment="center")
        with left:
            render_vehicle_photo(img_res, vehicle)
        with right:
            st.markdown(
                f'<div class="cw-hero-title">{html.escape(vehicle_title(vehicle))}</div>'
                + vehicle_chips_html(vehicle),
                unsafe_allow_html=True,
            )
            st.markdown(
                f'<div class="cw-verdict cw-verdict-{verdict["tone"]}">'
                '<div class="cw-verdict-label">Our verdict</div>'
                f'<div class="cw-verdict-title">{html.escape(verdict["title"])}</div>'
                f'<div class="cw-verdict-text">{html.escape(verdict["message"])}</div>'
                "</div>",
                unsafe_allow_html=True,
            )

    # 2. Three numbers that matter
    a, b, c = st.columns(3)
    with a:
        render_kpi_card("Seller asking price", _price(ask), "What the seller wants", accent=True)
    with b:
        render_kpi_card("Estimated asking price", _price(est), "Typical price for this kind of car")
    with c:
        range_text = format_currency_range(lo, hi, "EUR") if lo is not None and hi is not None else "Unavailable"
        render_kpi_card("Likely price range", range_text, "Most similar cars are listed in this range")

    # 3. Chart
    if est is not None:
        with st.container(border=True):
            render_section_header(
                "Where the asking price sits",
                "The dashed line is the seller's price. The bars show what we expect for this kind of car.",
            )
            st.plotly_chart(
                build_price_comparison_chart(
                    asking_price=ask,
                    estimated_price=est,
                    interval_low=lo,
                    interval_high=hi,
                    comparable_median=comp_med,
                    comparable_p25=comp_p25,
                    comparable_p75=comp_p75,
                    currency="EUR",
                ),
                use_container_width=True,
            )

    # 4. What it means
    with st.container(border=True):
        render_section_header("What this means for you", "The main points in plain words.")
        st.markdown("\n".join(f"- {line}" for line in _meaning_lines(summary)))

    _render_listing_unusualness(record)

    # 5. Next steps
    with st.container(border=True):
        render_section_header("What would you like to do next?")
        n1, n2, n3 = st.columns(3)
        with n1:
            if st.button("See similar cars", key=f"ov_sim_{record['id']}", type="secondary", use_container_width=True):
                navigate_to("similar_vehicles")
        with n2:
            if st.button("Check the deal in detail", key=f"ov_deal_{record['id']}", type="secondary", use_container_width=True):
                navigate_to("deal_intelligence")
        with n3:
            if st.button("Prepare my negotiation", key=f"ov_neg_{record['id']}", type="primary", use_container_width=True):
                navigate_to("negotiation")

    # 6. Details (kept, but out of the way)
    with st.expander("More details about how this verdict was built"):
        st.write(signal_phrase(summary.get("deal_model_signal"), "Price model"))
        st.write(signal_phrase(summary.get("deal_comparable_signal"), "Similar cars"))
        if summary["deal_comparable_count"] >= 5 and summary["deal_comparable_p25_eur"] is not None and summary["deal_comparable_p75_eur"] is not None:
            st.write(
                f"Typical range of {summary['deal_comparable_count']} similar cars: "
                f"{format_currency_range(summary['deal_comparable_p25_eur'], summary['deal_comparable_p75_eur'], 'EUR')}."
            )
        basis = summary["deal_decision_basis"]
        if basis:
            st.caption("Used for this verdict: " + ", ".join(plain_reason(item) for item in basis))
        reasons = summary.get("deal_reasons") or []
        if reasons:
            st.info(" ".join(plain_reason(item) for item in reasons))
        st.caption(
            "All prices are advertised asking prices, not final sale prices. "
            "Price history over time is not available in the data."
        )

    # 7. Export
    with st.container(border=True):
        render_section_header(
            "Download a PDF report",
            "Share this analysis. Negotiation limits and offers you prepared are included in the full report.",
        )
        neg_session = get_active_negotiation_session(record["id"])
        r1, r2, _ = st.columns([1.3, 1.3, 2.4])
        with r1:
            if st.button("Create full report (PDF)", key=f"analysis_pdf_{record['id']}", type="primary", use_container_width=True):
                try:
                    from src.services.pdf_report_service import PDFReportService

                    report_bytes = PDFReportService().generate_full_analysis_report(
                        record["backend_result"],
                        record.get("vehicle_features", {}),
                        negotiation_session=neg_session,
                        image_result=img_res,
                    )
                    st.download_button(
                        "Download full report (PDF)",
                        data=report_bytes,
                        file_name=f"carwise-analysis-{record['id']}.pdf",
                        mime="application/pdf",
                        key=f"analysis_pdf_download_{record['id']}",
                        use_container_width=True,
                    )
                except Exception:
                    st.error("The full report could not be created. Please try again.")
        with r2:
            if st.button("Create buyer summary (PDF)", key=f"buyer_pdf_{record['id']}", type="secondary", use_container_width=True):
                try:
                    from src.services.pdf_report_service import PDFReportService

                    buyer_bytes = PDFReportService().generate_buyer_summary_report(
                        record["backend_result"],
                        record.get("vehicle_features", {}),
                        image_result=img_res,
                    )
                    st.download_button(
                        "Download buyer summary (PDF)",
                        data=buyer_bytes,
                        file_name=f"carwise-buyer-summary-{record['id']}.pdf",
                        mime="application/pdf",
                        key=f"buyer_pdf_download_{record['id']}",
                        use_container_width=True,
                    )
                except Exception:
                    st.error("The buyer summary could not be created. Please try again.")
