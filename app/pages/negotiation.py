"""Page 9 — Negotiation Intelligence (Module 6)."""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime
import html

import streamlit as st

from app.components.metric_cards import render_kpi_card, render_section_header
from app.components.status_badges import render_badge_html, render_demo_banner
from app.components.workflow_navigation import render_workflow_strip
from app.utils.formatting import format_currency, format_currency_range, format_delta_currency
from app.utils.navigation import get_active_analysis, get_active_negotiation_state


def _evaluate_offer_frontend(
    offer_amount: int,
    asking_price: int,
    estimated_price: int,
    comp_median: int | None,
    max_budget: int,
    target_price: int,
) -> tuple[str, str]:
    """Produce a purely frontend mock evaluation badge and explanation."""
    anchor = comp_median or estimated_price
    diff_est_pct = ((offer_amount - estimated_price) / estimated_price) * 100.0

    if offer_amount <= target_price:
        badge = "Target Zone"
    elif offer_amount <= max_budget and offer_amount <= asking_price:
        badge = "Below Mock References" if offer_amount <= anchor else "Within Budget"
    elif offer_amount > max_budget:
        badge = "Caution"
    else:
        badge = "Aligned"

    market_note = (
        f"Mock advertised-price references: {format_currency(offer_amount)} sits {diff_est_pct:+.1f}% vs. the "
        f"illustrative model advertised-price estimate ({format_currency(estimated_price)})"
        + (f" and {format_delta_currency(offer_amount, comp_median)} vs. the comparable median." if comp_median else ".")
    )
    return badge, market_note


def render() -> None:
    """Render Module 6 — Negotiation Intelligence workspace."""
    analysis = get_active_analysis()
    neg_state = get_active_negotiation_state()
    v = analysis["vehicle"]
    pe = analysis["price_estimation"]
    sim = analysis["similar_vehicles"]
    deal = analysis["deal_intelligence"]
    neg_static = analysis["negotiation"]
    currency = v.get("currency", "EUR")

    asking_price = pe["asking_price"]
    est_price = pe["estimated_price"]
    comp_median = sim.get("comparable_median")

    render_demo_banner(
        "Module 6 Frontend Simulation — Offer submissions, affordability indicators, and market-support notes "
        "are simulated locally in session state without calling the backend negotiation service or predicting seller acceptance."
    )
    render_workflow_strip(show_descriptions=False, key_prefix="m6_wf")
    st.markdown("<div style='height:0.35rem;'></div>", unsafe_allow_html=True)

    # 1. Vehicle & Deal Summary
    s1, s2, s3, s4, s5 = st.columns(5)
    with s1:
        render_kpi_card("Vehicle", f"{v['year']} {v['make']}", v["model"], accent=True)
    with s2:
        render_kpi_card("Seller Asking Price", format_currency(asking_price, currency), "Listed price")
    with s3:
        render_kpi_card("Estimated Advertised Price", format_currency(est_price, currency), "Illustrative model reference")
    with s4:
        render_kpi_card("Current Deal Verdict", deal["verdict"], "Today's price assessment", badge=deal["verdict"])
    with s5:
        render_kpi_card(
            "Buyer Max Budget",
            format_currency(neg_state["max_budget"], currency),
            f"Target: {format_currency(neg_state['target_price'], currency)}",
        )

    # 2. Editable Buyer Constraints + Negotiation Evidence
    col_left, col_right = st.columns([1.05, 1.35])

    with col_left:
        with st.container(border=True):
            render_section_header(
                "Buyer Constraints",
                "Adjust your personal ceiling and target price (updates affordability indicators below)",
            )
            new_max_budget = st.number_input(
                f"Maximum budget ({currency})",
                min_value=1000,
                max_value=2000000,
                value=int(neg_state["max_budget"]),
                step=250,
                key=f"neg_max_budget_{analysis['id']}",
            )
            new_target_price = st.number_input(
                f"Preferred target price ({currency})",
                min_value=1000,
                max_value=2000000,
                value=int(neg_state["target_price"]),
                step=250,
                key=f"neg_target_price_{analysis['id']}",
            )
            neg_state["max_budget"] = int(new_max_budget)
            neg_state["target_price"] = int(new_target_price)

            if neg_state["target_price"] > neg_state["max_budget"]:
                st.warning("Preferred target price exceeds your maximum budget.")

    with col_right:
        with st.container(border=True):
            render_section_header(
                "Negotiation Evidence",
                "Advertised-price comparisons and future scenarios remain separate from buyer affordability",
            )
            ev1, ev2 = st.columns(2)
            with ev1:
                comp_med_str = format_currency(comp_median, currency) if comp_median else "Insufficient"
                st.markdown(
                    f"""
                    - **Model estimated advertised price:** {format_currency(est_price, currency)}
                    - **Comparable listing median:** {comp_med_str}
                    - **Comparable advertised-price range:** {format_currency_range(sim['comparable_min'], sim['comparable_max'], currency)}
                    - **Current deal assessment:** {deal['verdict']}
                    """
                )
            with ev2:
                st.markdown(
                    f"""
                    **Long-term ownership considerations:**
                    {deal['outlook_summary']}
                    """
                )

    # 3. Offer Timeline + New Offer Form
    tl_col, form_col = st.columns([1.5, 1.0])

    with tl_col:
        with st.container(border=True):
            tl_hdr, tl_rst = st.columns([3.0, 1.0], vertical_alignment="center")
            with tl_hdr:
                render_section_header(
                    "Offer Timeline",
                    "Chronological negotiation history with asking & market deltas",
                )
            with tl_rst:
                if st.button("Reset Demo", key=f"neg_reset_{analysis['id']}", type="secondary", use_container_width=True):
                    neg_state["offers"] = deepcopy(neg_static["initial_offers"])
                    neg_state["last_submission_feedback"] = None
                    st.rerun()

            for entry in neg_state["offers"]:
                amt = entry["amount"]
                diff_ask = format_delta_currency(amt, asking_price, currency)
                diff_est = format_delta_currency(amt, est_price, currency)
                eval_badge = render_badge_html(entry["evaluation"])
                border_color = "#14B8A6" if entry["author"] == "Buyer" else "#14263D"
                st.markdown(
                    f"""
                    <div style="border-left:3px solid {border_color};background:#F8FAFC;border-radius:0 10px 10px 0;
                                padding:0.75rem 1rem;margin-bottom:0.65rem;border-top:1px solid #E2E8F0;
                                border-right:1px solid #E2E8F0;border-bottom:1px solid #E2E8F0;">
                        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.4rem;">
                            <div>
                                <span style="font-weight:700;color:#14263D;font-size:0.95rem;">{html.escape(entry['type'])}</span>
                                <span style="font-size:0.78rem;color:#718096;margin-left:0.4rem;">
                                    · {html.escape(entry['author'])} · {html.escape(entry['timestamp'])}
                                </span>
                            </div>
                            <div style="display:flex;align-items:center;gap:0.5rem;">
                                <span style="font-size:1.08rem;font-weight:700;color:#14263D;">
                                    {html.escape(format_currency(amt, currency))}
                                </span>
                                {eval_badge}
                            </div>
                        </div>
                        <div style="font-size:0.81rem;color:#475569;margin-top:0.35rem;">
                            vs. Asking: <strong>{html.escape(diff_ask)}</strong> &nbsp;|&nbsp;
                            vs. Model Estimate: <strong>{html.escape(diff_est)}</strong>
                        </div>
                        <div style="font-size:0.8rem;color:#64748B;margin-top:0.2rem;">
                            {html.escape(entry.get('note', ''))}
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    with form_col:
        with st.container(border=True):
            render_section_header(
                "Submit New Offer",
                "Simulate an offer event in session state",
            )
            latest_amt = neg_state["offers"][-1]["amount"] if neg_state["offers"] else asking_price
            with st.form(key=f"neg_offer_form_{analysis['id']}", clear_on_submit=False):
                offer_type = st.selectbox(
                    "Offer type",
                    options=[
                        "Buyer initial offer",
                        "Seller counteroffer",
                        "Buyer revised offer",
                    ],
                    index=2,
                )
                offer_amount = st.number_input(
                    f"Offer amount ({currency})",
                    min_value=0,
                    max_value=2000000,
                    value=int(latest_amt),
                    step=100,
                )
                offer_note = st.text_input(
                    "Optional note",
                    placeholder="e.g., Conditional on pre-purchase inspection",
                )
                submitted = st.form_submit_button("Add offer to timeline", type="primary", use_container_width=True)

            if submitted:
                if offer_amount <= 0:
                    st.error("Please enter a positive offer amount.")
                else:
                    author = "Seller" if "Seller" in offer_type else "Buyer"
                    badge_lbl, market_support_msg = _evaluate_offer_frontend(
                        offer_amount=int(offer_amount),
                        asking_price=asking_price,
                        estimated_price=est_price,
                        comp_median=comp_median,
                        max_budget=neg_state["max_budget"],
                        target_price=neg_state["target_price"],
                    )
                    new_entry = {
                        "id": f"off-{len(neg_state['offers']) + 1}",
                        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M"),
                        "type": offer_type,
                        "author": author,
                        "amount": int(offer_amount),
                        "evaluation": badge_lbl,
                        "note": offer_note.strip() or f"Simulated {offer_type.lower()} added via frontend.",
                    }
                    neg_state["offers"].append(new_entry)
                    neg_state["last_submission_feedback"] = market_support_msg
                    st.rerun()

            if neg_state.get("last_submission_feedback"):
                st.success(neg_state["last_submission_feedback"])

    # 4. Negotiation Guidance (Affordability separated from Market Support)
    latest_offer = neg_state["offers"][-1] if neg_state["offers"] else {"amount": asking_price, "type": "Seller asking price"}
    latest_val = latest_offer["amount"]
    budget_headroom = neg_state["max_budget"] - latest_val
    within_budget = budget_headroom >= 0

    g1, g2 = st.columns(2)
    with g1:
        with st.container(border=True):
            render_section_header(
                "Buyer Affordability (Personal Constraints)",
                "Evaluated strictly against your budget & target—independent of market pricing",
            )
            aff_badge = render_badge_html("Within Budget" if within_budget else "Over Budget", "success" if within_budget else "danger")
            st.markdown(
                f"""
                <div style="margin-bottom:0.5rem;">Latest position ({html.escape(latest_offer['type'])}):
                <strong>{html.escape(format_currency(latest_val, currency))}</strong> &nbsp;{aff_badge}</div>
                <ul style="font-size:0.88rem;color:#334155;padding-left:1.2rem;margin-bottom:0;">
                    <li><strong>Max budget headroom:</strong> {html.escape(format_currency(budget_headroom, currency))}
                    ({'available' if within_budget else 'above ceiling'})</li>
                    <li><strong>Distance from preferred target:</strong> {html.escape(format_delta_currency(latest_val, neg_state['target_price'], currency))}</li>
                </ul>
                """,
                unsafe_allow_html=True,
            )

    with g2:
        with st.container(border=True):
            render_section_header(
                "Market Support (Listing Evidence)",
                "Compared with an illustrative model estimate and comparable advertised listings—not an outcome prediction",
            )
            comp_line = (
                f"Comparable median stands at <strong>{html.escape(format_currency(comp_median, currency))}</strong>."
                if comp_median
                else "Comparable median withheld due to sparse verified matches."
            )
            st.markdown(
                f"""
                <ul style="font-size:0.88rem;color:#334155;padding-left:1.2rem;margin-bottom:0;">
                    <li>Latest offer vs. model estimated advertised price ({html.escape(format_currency(est_price, currency))}):
                    <strong>{html.escape(format_delta_currency(latest_val, est_price, currency))}</strong></li>
                    <li>{comp_line}</li>
                    <li><strong>Deal verdict:</strong> {html.escape(deal['verdict'])}</li>
                </ul>
                """,
                unsafe_allow_html=True,
            )

    # Strengths, Weaknesses & Editable Message
    sw_col, msg_col = st.columns([1.0, 1.35])
    with sw_col:
        with st.container(border=True):
            render_section_header("Strengths & Watch-outs", "Key leverage factors for your negotiation")
            st.markdown("**Strengths**")
            for s in neg_static["strengths"]:
                st.markdown(f"- {s}")
            st.markdown("**Weaknesses / Risks**")
            for w in neg_static["weaknesses"]:
                st.markdown(f"- {w}")

    with msg_col:
        with st.container(border=True):
            render_section_header("Suggested Message to Seller", "Edit and tailor before sending")
            edited_msg = st.text_area(
                "Editable outreach draft",
                value=neg_state["suggested_message"],
                height=190,
                key=f"neg_msg_area_{analysis['id']}",
            )
            neg_state["suggested_message"] = edited_msg
            if st.button("Restore Default Template", key=f"neg_restore_msg_{analysis['id']}", type="secondary"):
                neg_state["suggested_message"] = neg_static["suggested_message"]
                st.rerun()
