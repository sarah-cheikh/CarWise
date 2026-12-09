"""Live interactive negotiation workspace, scoped to one analysis."""

from __future__ import annotations

import math
import streamlit as st

from app.components.metric_cards import render_kpi_card, render_section_header
from app.components.status_badges import render_live_banner
from app.utils.backend import get_active_live_analysis
from app.utils.formatting import format_currency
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
                record["backend_result"], vehicle_features=record["vehicle_features"],
                seller_asking_price_eur=asking,
            )
            ids[record["id"]] = session["session_id"]
        except Exception as exc:
            st.error("The Negotiation Assistant could not be started for this vehicle.")
            return

    render_live_banner("Guidance uses this vehicle's saved analysis and your stated limits. It does not predict whether a seller will accept an offer.")
    constraints = session.get("buyer_constraints", {})
    with st.container(border=True):
        render_section_header("Your budget and target", "These are your personal limits. They do not tell us how flexible the seller may be.")
        c1, c2, c3 = st.columns(3)
        with c1:
            max_budget = st.number_input("Maximum budget (EUR; 0 means unset)", min_value=0.0, value=float(constraints.get("max_budget_eur") or 0), step=500.0, key=f"neg_budget_{record['id']}")
        with c2:
            target = st.number_input("Target price (EUR; 0 means unset)", min_value=0.0, value=float(constraints.get("target_price_eur") or 0), step=500.0, key=f"neg_target_{record['id']}")
        with c3:
            initial = st.number_input("Initial offer (EUR; 0 means unset)", min_value=0.0, value=float(constraints.get("initial_offer_eur") or 0), step=500.0, key=f"neg_initial_{record['id']}")
        if st.button("Update buyer constraints", key=f"neg_save_constraints_{record['id']}"):
            try:
                session = manager.update_buyer_constraints(session["session_id"], {
                    "max_budget_eur": max_budget or None, "target_price_eur": target or None,
                    "initial_offer_eur": initial or None,
                })
                st.success("Your constraints were updated.")
            except Exception:
                st.error("Your budget and target could not be updated. Please check the amounts and try again.")

    report = session.get("negotiation_report", {})
    explanation = session.get("latest_explanation", {})
    st.write(explanation.get("overall_assessment", {}).get("statement", "Negotiation evidence is unavailable."))
    with st.container(border=True):
        render_section_header("Evidence and suggested approach", "Recommendations use current listing evidence; they are not acceptance predictions.")
        st.write(explanation.get("suggested_approach", {}).get("recommendation", "No approach is available from the current evidence."))
        for item in explanation.get("price_evidence", []) or []:
            if isinstance(item, dict):
                st.markdown(f"**{_humanize(item.get('source', 'Evidence'))}** — {item.get('statement', 'Unavailable')}")
        for argument in explanation.get("negotiation_arguments", []) or []:
            if isinstance(argument, dict):
                st.markdown(f"- **{_humanize(argument.get('title', argument.get('category', 'Point')))}:** {argument.get('statement', '')}")
        for limitation in explanation.get("evidence_limitations", []) or []:
            st.caption("Evidence limit: " + _humanize(limitation))
        if explanation.get("suggested_message"):
            st.text_area("Evidence-based draft to adapt", value=explanation["suggested_message"], height=140, key=f"neg_draft_{record['id']}")

    with st.container(border=True):
        render_section_header("Evaluate an offer or counteroffer", "Offers are evaluated against the same saved references and your budget.")
        kind_label = st.selectbox("Offer type", ["Buyer initial offer", "Seller counteroffer", "Buyer revised offer"], key=f"neg_kind_{record['id']}")
        amount = st.number_input("Offer amount (EUR)", min_value=1.0, value=float(asking), step=250.0, key=f"neg_amount_{record['id']}")
        kinds = {"Buyer initial offer":"buyer_initial_offer", "Seller counteroffer":"seller_counteroffer", "Buyer revised offer":"buyer_revised_offer"}
        if st.button("Evaluate offer", type="primary", key=f"neg_submit_{record['id']}"):
            try:
                session = manager.submit_offer(session["session_id"], amount, kinds[kind_label])
                st.rerun()
            except Exception as exc:
                st.error("This offer could not be evaluated. Check the amount and offer type, then try again.")
        evaluation = session.get("latest_offer_evaluation")
        if isinstance(evaluation, dict):
            st.subheader("Offer evaluated")
            explanations = evaluation.get("explanation", [])
            for line in explanations if isinstance(explanations, list) else [str(explanations)]:
                st.write(str(line))
            budget_status = _humanize(evaluation.get("budget_status", "not provided"))
            st.caption(f"Budget check: {budget_status}. This reflects your stated budget, not a market valuation.")

    history = session.get("offer_history", []) or []
    with st.container(border=True):
        render_section_header("Offer history", "Recorded in this browser session for this analysis only.")
        if history:
            st.dataframe([{"Offer": format_currency(item.get("offer_eur"), "EUR"), "Offer type": _humanize(item.get("offer_kind")), "Assessment": _humanize(item.get("evaluation", {}).get("status", item.get("evaluation", {}).get("assessment")))} for item in history], use_container_width=True, hide_index=True)
        else:
            st.info("No offers have been evaluated in this session.")


def _humanize(value) -> str:
    text = str(value or "Unavailable").replace("_", " ")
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
