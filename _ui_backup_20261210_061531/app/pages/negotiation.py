"""Page 9 — Live interactive negotiation workspace, scoped to one analysis."""

from __future__ import annotations

import html
import math

import pandas as pd
import streamlit as st

from app.components.data_tables import _plain_market_value
from app.components.metric_cards import render_kpi_card, render_section_header
from app.components.status_badges import render_badge_html
from app.utils.backend import get_active_live_analysis, get_optional_reference_image
from app.utils.constants import REASON_LABELS
from app.utils.formatting import (
    format_currency,
    format_currency_range,
    format_delta_currency,
    format_status_label,
)
from src.services.negotiation_session_manager import NegotiationSessionManager


def render() -> None:
    record = get_active_live_analysis(st.session_state)
    if record is None:
        st.info("Select or create a vehicle analysis before preparing offers.")
        return

    asking = record.get("seller_asking_price_eur")
    if not isinstance(asking, (int, float)) or not math.isfinite(float(asking)) or asking <= 0:
        st.warning("Negotiation is unavailable because this analysis has no valid EUR asking price.")
        return

    manager = st.session_state.get("cw_negotiation_manager")
    if not isinstance(manager, NegotiationSessionManager):
        manager = NegotiationSessionManager()
        st.session_state["cw_negotiation_manager"] = manager
    ids = st.session_state.setdefault("cw_negotiation_session_ids", {})
    session_id = ids.get(record["id"])
    try:
        session = manager.get_session(session_id) if session_id else None
    except KeyError:
        session = None
    if session is None:
        try:
            session = manager.create_session(
                record["backend_result"],
                vehicle_features=record["vehicle_features"],
                seller_asking_price_eur=asking,
            )
            ids[record["id"]] = session["session_id"]
        except Exception:
            st.error("The Negotiation Assistant could not be started for this vehicle.")
            return

    report = session.get("negotiation_report", {})
    pos = report.get("negotiation_position", {})
    strategy = report.get("offer_strategy", {})
    explanation = session.get("latest_explanation", {})
    constraints = session.get("buyer_constraints", {})

    st.caption(
        "All guidance uses this vehicle's saved analysis and your personal limits. "
        "CarWise never predicts seller acceptance probability or hidden reservation prices."
    )

    # 1. Reference Anchors (only when backend strategy_eligible is True)
    strategy_suppressed = strategy.get("automatic_comparable_recommendations_suppressed", True)
    m1 = pos.get("module1") or {}
    m1_interval = m1.get("prediction_interval_90_eur") or {}
    m3 = pos.get("module3") or {}

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card(
            "Seller Asking Price",
            format_currency(asking, "EUR"),
            "Current advertised ask",
            accent=True,
        )
    with k2:
        if m1.get("available"):
            render_kpi_card(
                "Model Estimate",
                format_currency(m1.get("point_prediction_eur"), "EUR"),
                f"90% range: {format_currency_range(m1_interval.get('lower_eur'), m1_interval.get('upper_eur'), 'EUR')}",
            )
        else:
            render_kpi_card("Model Estimate", "Unavailable", "Model reference unavailable")
    with k3:
        if not strategy_suppressed and strategy.get("target_reference_eur"):
            render_kpi_card(
                "Comparable Median Anchor",
                format_currency(strategy.get("target_reference_eur"), "EUR"),
                f"Opening ref (P25): {format_currency(strategy.get('opening_reference_eur'), 'EUR')}",
            )
        else:
            render_kpi_card(
                "Comparable Anchor",
                "Withheld",
                "Suppressed when comparables are sparse or conflict with model",
            )
    with k4:
        budget_val = constraints.get("max_budget_eur")
        target_val = constraints.get("target_price_eur")
        render_kpi_card(
            "Your Max Budget",
            format_currency(budget_val, "EUR") if budget_val else "Unset",
            f"Target: {format_currency(target_val, 'EUR')}" if target_val else "Personal limit (not market value)",
        )

    # 2. Buyer Limits + Evidence-Backed Strategy
    col_limits, col_strategy = st.columns([1.0, 1.45])

    with col_limits:
        with st.container(border=True):
            render_section_header(
                "Your Personal Limits",
                "Set your affordability ceiling and goal (leave 0 to clear).",
            )
            max_budget = st.number_input(
                "Maximum budget (EUR)",
                min_value=0.0,
                value=float(constraints.get("max_budget_eur") or 0),
                step=500.0,
                key=f"neg_budget_{record['id']}",
            )
            target = st.number_input(
                "Target price (EUR)",
                min_value=0.0,
                value=float(constraints.get("target_price_eur") or 0),
                step=500.0,
                key=f"neg_target_{record['id']}",
            )
            initial = st.number_input(
                "Initial offer (EUR)",
                min_value=0.0,
                value=float(constraints.get("initial_offer_eur") or 0),
                step=500.0,
                key=f"neg_initial_{record['id']}",
            )
            if st.button("Update buyer constraints", key=f"neg_save_constraints_{record['id']}", use_container_width=True):
                try:
                    session = manager.update_buyer_constraints(
                        session["session_id"],
                        {
                            "max_budget_eur": max_budget or None,
                            "target_price_eur": target or None,
                            "initial_offer_eur": initial or None,
                        },
                    )
                    report = session.get("negotiation_report", {})
                    explanation = session.get("latest_explanation", {})
                    constraints = session.get("buyer_constraints", {})
                    st.success("Your limits were updated.")
                except Exception:
                    st.error("Limits could not be updated. Check that amounts are valid.")

            for warn in constraints.get("warnings") or []:
                st.warning(_humanize(warn))

    with col_strategy:
        with st.container(border=True):
            render_section_header(
                "Assessment & Recommended Approach",
                "Grounded strictly in observed listing evidence—never an acceptance forecast.",
            )
            overall_stmt = (explanation.get("overall_assessment") or {}).get(
                "statement", "Negotiation evidence is unavailable."
            )
            approach = explanation.get("suggested_approach") or {}
            st.markdown(f"**Position summary:** {overall_stmt}")
            st.info(approach.get("recommendation", "No approach is available from the current evidence."))
            if approach.get("buyer_affordability"):
                st.caption(approach["buyer_affordability"])

            if not strategy_suppressed and strategy.get("comparable_evidence_range_eur"):
                rng = strategy["comparable_evidence_range_eur"]
                st.caption(
                    f"Descriptive comparable range (P25–P75 of verified listings): "
                    f"{format_currency_range(rng.get('lower_eur'), rng.get('upper_eur'), 'EUR')}. "
                    "These are advertised listing quartiles, not a guaranteed settlement price."
                )

    # 3. Facts, Estimates & Talking Points + Draft Message
    with st.container(border=True):
        render_section_header(
            "Supporting Facts, Estimates & Talking Points",
            "Separates verified comparable facts from model estimates, broad context, and suggested seller phrasing.",
        )

        # Price Evidence summary
        ev_items = [item for item in (explanation.get("price_evidence") or []) if isinstance(item, dict)]
        if ev_items:
            st.markdown("##### Price Reference Summary")
            for item in ev_items:
                src = _humanize(item.get("source", "Evidence"))
                st.markdown(f"- **{src}:** {item.get('statement', 'Unavailable')}")

        # Categorized Arguments
        raw_args = report.get("negotiation_arguments") or []
        comp_args = [a for a in raw_args if isinstance(a, dict) and a.get("type") == "lower_priced_verified_listing"]
        pattern_args = [a for a in raw_args if isinstance(a, dict) and a.get("type") == "descriptive_market_pattern"]
        note_args = [
            a for a in raw_args
            if isinstance(a, dict) and a.get("type") not in {"lower_priced_verified_listing", "descriptive_market_pattern"}
        ]

        if comp_args:
            st.markdown("##### Verified Lower-Priced Comparable Listings (Factual Reference)")
            for idx, arg in enumerate(comp_args, start=1):
                obs_price = arg.get("observed_asking_price_eur")
                below_by = arg.get("below_seller_ask_by_eur")
                dist = arg.get("distance")
                site = arg.get("source_site") or "Listing pool"
                diffs = arg.get("observed_feature_differences") or []
                diff_txt = (
                    "; ".join(
                        f"{str(d.get('attribute', '')).replace('_', ' ')}: yours `{d.get('query_value')}` vs. comp `{d.get('neighbor_value')}`"
                        for d in diffs
                    )
                    if diffs
                    else "No differences recorded across compared attributes"
                )
                st.markdown(
                    f"- **Comparable #{idx}** ({site}) — Advertised at **{format_currency(obs_price, 'EUR')}** "
                    f"(**{format_currency(below_by, 'EUR')}** below seller ask"
                    + (f", distance `{float(dist):.3f}`" if dist is not None else "")
                    + f"). Recorded differences: {diff_txt}."
                )

        if pattern_args:
            with st.expander(f"Market context patterns ({len(pattern_args)} descriptive observations — non-causal)"):
                for arg in pattern_args[:6]:
                    pat = arg.get("pattern") or {}
                    ant = _plain_market_value(pat.get("antecedents", ()))
                    con = _plain_market_value(pat.get("consequent", ""))
                    conf = pat.get("confidence")
                    lift = pat.get("lift")
                    metric_str = (
                        f" ({float(conf) * 100:.0f}% confidence, {float(lift):.2f}× lift)"
                        if conf is not None and lift is not None
                        else ""
                    )
                    st.markdown(f"- Listings with {ant} often include {con}{metric_str} — *context only, not a price rule.*")

        if note_args:
            for arg in note_args:
                st.caption("• " + str(arg.get("statement", "")))

        if explanation.get("suggested_message"):
            st.markdown("##### Adaptable Seller Message")
            st.text_area(
                "Edit before sending to the seller",
                value=explanation["suggested_message"],
                height=115,
                key=f"neg_draft_{record['id']}",
            )

        with st.expander("Evidence limitations & scope"):
            for limitation in explanation.get("evidence_limitations", []) or []:
                st.caption("• " + _humanize(limitation))

    # 4. Evaluate Offer & History + PDF Export
    col_eval, col_hist = st.columns([1.0, 1.35])

    with col_eval:
        with st.container(border=True):
            render_section_header(
                "Test an Offer or Counteroffer",
                "Compare any amount against your budget, model interval, and comparable quartiles.",
            )
            kind_label = st.selectbox(
                "Offer type",
                ["Buyer initial offer", "Seller counteroffer", "Buyer revised offer"],
                key=f"neg_kind_{record['id']}",
            )
            amount = st.number_input(
                "Offer amount (EUR)",
                min_value=1.0,
                value=float(asking),
                step=250.0,
                key=f"neg_amount_{record['id']}",
            )
            kinds = {
                "Buyer initial offer": "buyer_initial_offer",
                "Seller counteroffer": "seller_counteroffer",
                "Buyer revised offer": "buyer_revised_offer",
            }
            if st.button("Evaluate offer", type="primary", key=f"neg_submit_{record['id']}", use_container_width=True):
                try:
                    session = manager.submit_offer(session["session_id"], amount, kinds[kind_label])
                    st.rerun()
                except Exception:
                    st.error("This offer could not be evaluated. Check the amount and try again.")

            evaluation = session.get("latest_offer_evaluation")
            if isinstance(evaluation, dict):
                st.markdown("##### Latest Offer Result")
                offer_amt = evaluation.get("offer_eur")
                ask_move = ((evaluation.get("movement") or {}).get("from_original_seller_asking_price") or {})
                move_txt = (
                    format_delta_currency(offer_amt, asking, "EUR")
                    if offer_amt is not None
                    else "—"
                )
                b_status = _humanize(evaluation.get("budget_status", "not provided"))
                c_status = _humanize(evaluation.get("comparable_status", "unavailable"))
                m_status = _humanize(evaluation.get("module1_interval_status", "unavailable"))
                st.markdown(
                    f"{render_badge_html(b_status)} &nbsp; "
                    f"**vs. Ask:** {html.escape(move_txt)}",
                    unsafe_allow_html=True,
                )
                st.caption(f"Model range check: {m_status} · Comparable check: {c_status}")
                explanations = evaluation.get("explanation", [])
                for line in explanations if isinstance(explanations, list) else [str(explanations)]:
                    st.markdown(f"- {line}")

    with col_hist:
        with st.container(border=True):
            render_section_header(
                "Session Offer Timeline",
                "Chronological sequence of offers evaluated for this vehicle.",
            )
            history = session.get("offer_history", []) or []
            if history:
                hist_rows = []
                for idx, item in enumerate(history, start=1):
                    ev = item.get("evaluation") or {}
                    amt = item.get("offer_eur")
                    hist_rows.append({
                        "#": item.get("sequence", idx),
                        "Offer type": _humanize(item.get("offer_kind")),
                        "Amount": format_currency(amt, "EUR") if amt is not None else "—",
                        "vs. Asking": format_delta_currency(amt, asking, "EUR") if amt is not None else "—",
                        "Budget check": _humanize(ev.get("budget_status", "not evaluated")),
                        "Comparable check": _humanize(ev.get("comparable_status", "unavailable")),
                        "Model interval": _humanize(ev.get("module1_interval_status", "unavailable")),
                    })
                st.dataframe(pd.DataFrame(hist_rows), use_container_width=True, hide_index=True)
            else:
                st.info("No offers have been evaluated yet. Use the evaluator on the left to test an opening offer or counteroffer.")

            st.markdown("<div style='height:0.35rem;'></div>", unsafe_allow_html=True)
            if st.button("Prepare Negotiation Report (PDF)", key=f"neg_pdf_btn_{record['id']}", type="secondary"):
                try:
                    from src.services.pdf_report_service import PDFReportService

                    img_res = get_optional_reference_image(record)
                    neg_pdf = PDFReportService().generate_negotiation_report(
                        record["backend_result"],
                        record.get("vehicle_features", {}),
                        session,
                        image_result=img_res,
                    )
                    st.download_button(
                        "Download Negotiation Report (PDF)",
                        data=neg_pdf,
                        file_name=f"carwise-negotiation-{record['id']}.pdf",
                        mime="application/pdf",
                        key=f"neg_pdf_dl_{record['id']}",
                    )
                except Exception:
                    st.error("Could not generate the negotiation PDF report.")


def _humanize(value) -> str:
    raw = str(value or "Unavailable").strip()
    if raw in REASON_LABELS:
        return REASON_LABELS[raw]
    text = raw.replace("_", " ")
    for source, target in {
        "module1": "estimated price",
        "module2": "market insights",
        "module3": "confirmed listing evidence",
        "module4": "future value",
        "module5": "deal assessment",
        "module6": "negotiation guidance",
        "verified neighbors": "confirmed similar listings",
    }.items():
        text = text.replace(source, target)
    return text[:1].upper() + text[1:]
