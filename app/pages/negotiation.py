"""Page 9 — Live interactive negotiation workspace, scoped to one analysis."""

from __future__ import annotations

import html
import math

import pandas as pd
import streamlit as st

from app.components.data_tables import _plain_market_value
from app.components.metric_cards import render_kpi_card, render_section_header
from app.components.status_badges import render_badge_html
from app.utils.backend import get_active_live_analysis, get_optional_reference_image, render_module_state_notice
from app.utils.constants import REASON_LABELS
from app.utils.formatting import (
    format_currency,
    format_currency_range,
    format_delta_currency,
    format_status_label,
)
from app.utils.navigation import navigate_to, start_analysis_with_asking_price
from src.services.negotiation_session_manager import NegotiationSessionManager


def render() -> None:
    record = get_active_live_analysis(st.session_state)
    if record is None:
        st.info("Negotiation Assistant uses a selected vehicle analysis. Start a new analysis or reopen one from Session History.")
        c1, c2 = st.columns(2)
        with c1:
            if st.button("New Vehicle Analysis", key="negotiation_start", type="primary", use_container_width=True):
                navigate_to("new_analysis")
        with c2:
            if st.button("Open Session History", key="negotiation_history", use_container_width=True):
                navigate_to("analysis_history")
        return
    if render_module_state_notice(record, "negotiation"):
        return

    asking = record.get("seller_asking_price_eur")
    if not isinstance(asking, (int, float)) or not math.isfinite(float(asking)) or asking <= 0:
        st.warning("Negotiation requires a valid EUR asking price to compare offers with this listing. Add a price and submit a new analysis using the same vehicle details.")
        if st.button("Add asking price to this vehicle", key=f"neg_add_asking_{record['id']}", type="primary"):
            start_analysis_with_asking_price(record)
        return

    manager = st.session_state.get("cw_negotiation_manager")
    if not isinstance(manager, NegotiationSessionManager):
        manager = NegotiationSessionManager()
        st.session_state["cw_negotiation_manager"] = manager
    ids = st.session_state.setdefault("cw_negotiation_session_ids", {})
    reset_notice_for = st.session_state.get("cw_negotiation_reset_analysis_id")
    if reset_notice_for == record["id"]:
        st.info("The previous negotiation session was reset. Its offers and draft message were cleared.")
        if not st.button("Start a new negotiation session", key=f"neg_start_after_reset_{record['id']}"):
            return
        st.session_state.pop("cw_negotiation_reset_analysis_id", None)
    session_id = ids.get(record["id"])
    try:
        session = manager.get_session(session_id) if session_id else None
    except KeyError:
        session = None
    if session is None:
        try:
            analysis = dict(record["backend_result"])
            # The session manager validates the original asking price as part
            # of the analysis snapshot; the live backend stores it alongside
            # backend_result to keep it out of feature/model payloads.
            analysis["seller_asking_price_eur"] = asking
            session = manager.create_session(
                analysis,
                vehicle_features=record["vehicle_features"],
                seller_asking_price_eur=asking,
            )
            session_id = session["session_id"]
            ids[record["id"]] = session_id
        except Exception:
            st.error("The Negotiation Assistant could not be started for this vehicle.")
            return

    if session.get("status") == "closed":
        st.info("This negotiation session is closed and read-only. Its history remains available for this browser session.")
        history = session.get("offer_history", []) or []
        if history:
            st.dataframe(pd.DataFrame([
                {"#": item.get("sequence"), "Offer type": _humanize(item.get("offer_kind")),
                 "Offer (EUR)": item.get("offer_eur")}
                for item in history
            ]), use_container_width=True, hide_index=True)
        confirmed = st.checkbox(
            "Confirm clearing this closed session, offer history, and draft message",
            key=f"neg_reset_closed_confirm_{record['id']}",
        )
        if st.button(
            "Reset closed session",
            key=f"neg_reset_closed_{record['id']}",
            disabled=not confirmed,
        ):
            _reset_negotiation_session(manager, record["id"], session_id, ids)
        return

    st.caption("Session status: Active · stored for this browser session only")
    close_col, reset_col = st.columns(2)
    with close_col:
        if st.button("Close session", key=f"neg_close_{record['id']}"):
            manager.close_session(session_id)
            st.rerun()
            return
    with reset_col:
        confirmed = st.checkbox(
            "Confirm reset and clear offers and draft",
            key=f"neg_reset_confirm_{record['id']}",
        )
        if st.button(
            "Reset session",
            key=f"neg_reset_{record['id']}",
            disabled=not confirmed,
        ):
            _reset_negotiation_session(manager, record["id"], session_id, ids)
            return

    report = session.get("negotiation_report", {})
    pos = report.get("negotiation_position", {})
    strategy = report.get("offer_strategy", {})
    explanation = session.get("latest_explanation", {})
    constraints = session.get("buyer_constraints", {})

    st.caption(
        "All guidance uses this vehicle's saved analysis and your personal limits. "
        "CareWise never predicts seller acceptance probability or hidden reservation prices."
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
                "Price Estimate",
                format_currency(m1.get("point_prediction_eur"), "EUR"),
                f"Likely range: {format_currency_range(m1_interval.get('lower_eur'), m1_interval.get('upper_eur'), 'EUR')}",
            )
        else:
            render_kpi_card("Price Estimate", "Unavailable", "Model reference unavailable")
    with k3:
        if not strategy_suppressed and strategy.get("target_reference_eur"):
            render_kpi_card(
                "Similar Cars: Typical Price",
                format_currency(strategy.get("target_reference_eur"), "EUR"),
                f"Good opening offer: {format_currency(strategy.get('opening_reference_eur'), 'EUR')}",
            )
        else:
            render_kpi_card(
                "Similar Cars Price",
                "Withheld",
                "Hidden when similar cars are too few or disagree with the estimate",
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
                    f"Typical range of similar cars: "
                    f"{format_currency_range(rng.get('lower_eur'), rng.get('upper_eur'), 'EUR')}. "
                    "These are asking prices, not a guaranteed final price."
                )

    # 3. Facts, Estimates & Talking Points + Draft Message
    with st.container(border=True):
        render_section_header(
            "Facts and talking points for your negotiation",
            "What the data says, and what you can say to the seller.",
        )

        # Price Evidence summary
        ev_items = [item for item in (explanation.get("price_evidence") or []) if isinstance(item, dict)]
        if ev_items:
            st.markdown("##### Price summary")
            for item in ev_items:
                src = simplify_text(item.get("source", "Evidence"))
                st.markdown(f"- **{src}:** {simplify_text(item.get('statement', 'Unavailable'))}")

        # Categorized Arguments
        raw_args = report.get("negotiation_arguments") or []
        comp_args = [a for a in raw_args if isinstance(a, dict) and a.get("type") == "lower_priced_verified_listing"]
        pattern_args = [a for a in raw_args if isinstance(a, dict) and a.get("type") == "descriptive_market_pattern"]
        note_args = [
            a for a in raw_args
            if isinstance(a, dict) and a.get("type") not in {"lower_priced_verified_listing", "descriptive_market_pattern"}
        ]

        if comp_args:
            st.markdown("##### Similar cars that cost less than this one")
            for idx, arg in enumerate(comp_args, start=1):
                obs_price = arg.get("observed_asking_price_eur")
                below_by = arg.get("below_seller_ask_by_eur")
                dist = arg.get("distance")
                site = arg.get("source_site") or "Listing pool"
                diffs = arg.get("observed_feature_differences") or []
                diff_txt = (
                    "; ".join(
                        f"{_attr_label(d.get('attribute', ''))}: yours {_fmt_val(d.get('query_value'))} vs. this car {_fmt_val(d.get('neighbor_value'))}"
                        for d in diffs
                    )
                    if diffs
                    else "No differences found in the compared details"
                )
                st.markdown(
                    f"- **Similar car {idx}** ({site}): listed at **{format_currency(obs_price, 'EUR')}** "
                    f"(**{format_currency(below_by, 'EUR')}** less than the seller asks"
                    + ""
                    + f"). Differences: {diff_txt}."
                )

        if pattern_args:
            with st.expander(f"Market context ({len(pattern_args)} observations, for information only)"):
                for arg in pattern_args[:6]:
                    pat = arg.get("pattern") or {}
                    ant = _plain_market_value(pat.get("antecedents", ()))
                    con = _plain_market_value(pat.get("consequent", ""))
                    conf = pat.get("confidence")
                    lift = pat.get("lift")
                    metric_str = (
                        f" (true for {float(conf) * 100:.0f}% of these listings, {float(lift):.1f}× more often than average)"
                        if conf is not None and lift is not None
                        else ""
                    )
                    st.markdown(f"- Listings with {ant} often also have {con}{metric_str}. *For information only, not a price rule.*")

        if note_args:
            for arg in note_args:
                st.caption("• " + str(arg.get("statement", "")))

        if explanation.get("suggested_message"):
            st.markdown("##### Message you can send to the seller")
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
                st.caption(f"Estimate check: {m_status} · Similar cars check: {c_status}")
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
                        "Similar cars check": _humanize(ev.get("comparable_status", "unavailable")),
                        "Estimate check": _humanize(ev.get("module1_interval_status", "unavailable")),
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
                        file_name=f"carewise-negotiation-{record['id']}.pdf",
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
        "module2": "vehicle market matches",
        "module3": "confirmed listing evidence",
        "module4": "price scenarios",
        "module5": "deal assessment",
        "module6": "negotiation guidance",
        "verified neighbors": "confirmed similar listings",
    }.items():
        text = text.replace(source, target)
    return text[:1].upper() + text[1:]


def _reset_negotiation_session(manager, analysis_id: str, session_id: str, ids: dict) -> None:
    """Reset only after the page has captured explicit user confirmation."""
    manager.reset_session(session_id, confirmed=True)
    ids.pop(analysis_id, None)
    st.session_state.pop(f"neg_draft_{analysis_id}", None)
    st.session_state["cw_negotiation_reset_analysis_id"] = analysis_id
    st.rerun()

# --- plain-language helpers (added by wording fix) ---
from app.utils.plain_language import simplify_text


def _fmt_val(value) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    if number != number:
        return "not available"
    return f"{int(round(number)):,}" if abs(number - round(number)) < 1e-9 else f"{number:,.1f}"


def _attr_label(name) -> str:
    key = str(name or "").strip()
    labels = {
        "mileage_km": "mileage (km)", "reg_year": "year", "power_hp": "power (hp)",
        "fuel_std": "fuel", "transmission_std": "transmission",
        "body_type_std": "body type", "seller_country": "country",
    }
    return labels.get(key, key.replace("_", " "))
