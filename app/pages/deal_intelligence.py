"""Page 8 — Assess the asking price against model and comparable evidence."""

from __future__ import annotations

import html

import pandas as pd
import streamlit as st

from app.components.charts import build_deal_positioning_chart
from app.components.metric_cards import render_kpi_card, render_section_header
from app.components.status_badges import render_badge_html
from app.utils.backend import get_active_live_analysis, render_module_state_notice
from app.utils.constants import REASON_LABELS
from app.utils.formatting import (
    format_currency,
    format_currency_range,
    format_delta_currency,
    format_status_label,
)


def render() -> None:
    record = get_active_live_analysis(st.session_state)
    if record is None:
        st.info("Select or create a vehicle analysis to review the asking price.")
        return
    if render_module_state_notice(record, "deal_intelligence"):
        return

    result = record.get("backend_result", {})
    deal = result.get("deal_intelligence_result", {}) if isinstance(result, dict) else {}
    assessment = deal.get("current_deal_assessment", {}) if isinstance(deal, dict) else {}
    model = assessment.get("model_comparison", {}) if isinstance(assessment, dict) else {}
    comp = assessment.get("comparable_comparison", {}) if isinstance(assessment, dict) else {}
    stats = comp.get("price_stats", {}) if isinstance(comp, dict) else {}
    future = deal.get("future_ownership_outlook", {}) if isinstance(deal, dict) else {}
    ask = record.get("seller_asking_price_eur")

    raw_status = str(assessment.get("status", deal.get("status", "unavailable")))
    reasons = list(assessment.get("reasons", []) or [])
    has_conflict = "module1_module3_conflicting_signals" in reasons
    verdict_display = (
        "Mixed / Conflicting Signals"
        if has_conflict and raw_status == "insufficient_evidence"
        else format_status_label(raw_status)
    )
    verdict_tone = "warning" if has_conflict else None
    badge_html = render_badge_html(verdict_display, tone=verdict_tone)

    # Section A: Current Deal Assessment
    with st.container(border=True):
        st.markdown(
            f"""
            <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.75rem;margin-bottom:0.75rem;padding-bottom:0.65rem;border-bottom:1px solid #E2E8F0;">
                <div>
                    <div style="font-size:0.72rem;font-weight:700;text-transform:uppercase;letter-spacing:0.06em;color:#0D9488;">
                        Section A · Current Asking-Price Assessment
                    </div>
                    <div style="font-size:1.25rem;font-weight:700;color:#14263D;margin-top:0.15rem;">
                        Is the seller's asking price reasonable today?
                    </div>
                </div>
                <div style="display:flex;align-items:center;gap:0.5rem;">
                    {badge_html}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        model_point = model.get("point_prediction_eur") if model.get("available") else None
        interval = model.get("prediction_interval_90_eur") or {}
        model_lo = interval.get("lower") if model.get("available") else None
        model_hi = interval.get("upper") if model.get("available") else None
        comp_med = stats.get("median") if comp.get("available") else None
        comp_p25 = stats.get("p25") if comp.get("available") else None
        comp_p75 = stats.get("p75") if comp.get("available") else None

        k1, k2, k3 = st.columns(3)
        with k1:
            ask_sub = (
                f"{format_delta_currency(ask, model_point, 'EUR')} vs. model estimate"
                if ask is not None and model_point is not None
                else "Listing price provided separately"
            )
            render_kpi_card(
                "Seller Asking Price",
                format_currency(ask, "EUR") if ask is not None else "Unavailable",
                ask_sub,
                accent=True,
            )
        with k2:
            render_kpi_card(
                "Model Reference",
                format_currency(model_point, "EUR") if model_point is not None else "Unavailable",
                f"Likely range: {format_currency_range(model_lo, model_hi, 'EUR')}" if model_lo is not None and model_hi is not None else _signal_text(model.get("signal")),
                badge=_signal_badge(model.get("signal")),
                badge_tone=_signal_tone(model.get("signal")),
            )
        with k3:
            render_kpi_card(
                "Confirmed Listings Reference",
                format_currency(comp_med, "EUR") if comp_med is not None else "Unavailable",
                f"Middle half (n={stats.get('n', '—')}): {format_currency_range(comp_p25, comp_p75, 'EUR')}" if comp.get("available") else "Requires >= 5 consistent confirmed listings",
                badge=_signal_badge(comp.get("signal")),
                badge_tone=_signal_tone(comp.get("signal")),
            )

        if model_point is not None or comp_med is not None:
            fig = build_deal_positioning_chart(
                asking_price=ask,
                model_point=model_point,
                model_low=model_lo,
                model_high=model_hi,
                comp_median=comp_med,
                comp_p25=comp_p25,
                comp_p75=comp_p75,
                currency="EUR",
            )
            st.plotly_chart(fig, use_container_width=True)

        # Evidence basis & plain-language reasoning
        basis = assessment.get("decision_basis") or []
        st.markdown(
            "**Evidence references active in this assessment:** "
            + (", ".join(_plain_reason(value) for value in basis) if basis else "No usable price references")
        )
        if reasons:
            for reason in reasons:
                st.info(_human_reason(reason))
        elif raw_status == "underpriced":
            st.success("The asking price sits below all available market reference bounds. Verify vehicle history, service records, and condition before assuming a bargain.")
        elif raw_status == "within_expected_range":
            st.info("The asking price sits within the available reference range(s). Focus inspection on condition, trim equipment, and documentation.")
        elif raw_status == "overpriced":
            st.warning("The asking price exceeds the available reference bound(s). Review comparable listings and prepare factual talking points before negotiating.")

    # Section B: Future Ownership Outlook (Strictly Separated)
    with st.container(border=True):
        render_section_header(
            "Section B · Separate Future Ownership Outlook",
            "Cross-sectional age/mileage scenarios are shown separately—they never adjust today's fair asking price or verdict.",
        )
        st.caption(f"Projection status: **{format_status_label(future.get('status', 'unavailable'))}**")
        forecasts = future.get("forecasts", []) or []
        supported = [row for row in forecasts if isinstance(row, dict) and row.get("status") == "estimated"]
        if supported:
            rows = [{
                "Years from now": f"Year {row.get('forecast_horizon_years', '—')}",
                "Projected age": f"{int(row['projected_vehicle_age_years'])} yr" if row.get("projected_vehicle_age_years") is not None else "Unavailable",
                "Projected mileage": f"{int(round(float(row['projected_mileage_km']))):,} km" if row.get("projected_mileage_km") is not None else "Unavailable",
                "Estimated asking price": format_currency(row.get("estimated_future_advertised_price_eur"), "EUR") if row.get("estimated_future_advertised_price_eur") is not None else "Unavailable",
                "% of today's estimate": f"{float(row['value_retained_pct']):.1f}%" if row.get("value_retained_pct") is not None else "—",
            } for row in supported]
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
        else:
            st.info("No supported future price scenarios are available for the saved assumptions.")
        for limitation in future.get("limitations", []) or []:
            st.caption("• " + str(limitation))


def _signal_text(value) -> str:
    return {
        "below": "Asking price is below reference range",
        "above": "Asking price is above reference range",
        "within": "Asking price is within reference range",
        "unavailable": "Reference unavailable",
    }.get(str(value or "unavailable"), str(value).replace("_", " "))


def _signal_badge(value) -> str:
    return {
        "below": "Below Range",
        "above": "Above Range",
        "within": "Within Range",
        "unavailable": "Unavailable",
    }.get(str(value or "unavailable"), str(value).replace("_", " ").title())


def _signal_tone(value) -> str:
    return {
        "below": "success",
        "above": "danger",
        "within": "teal",
        "unavailable": "neutral",
    }.get(str(value or "unavailable"), "neutral")


def _human_reason(code: object) -> str:
    raw = str(code or "").strip()
    if raw in REASON_LABELS:
        return REASON_LABELS[raw]
    return _plain_reason(raw)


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


# --- plain-language override (added by UI refresh) ---
from app.utils.plain_language import plain_reason as _cw_plain_reason


def _plain_reason(value) -> str:
    return _cw_plain_reason(value)


def _human_reason(code: object) -> str:
    return _cw_plain_reason(code)
