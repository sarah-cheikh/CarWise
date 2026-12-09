"""Persistent left sidebar with CarWise branding, navigation, and workflow links."""

from __future__ import annotations

import html
from pathlib import Path

import streamlit as st

from app.utils.formatting import format_currency
from app.utils.navigation import (
    get_active_analysis,
    get_current_page,
    navigate_to,
)
from app.utils.backend import summarize_live_analysis

LOGO_PATH = Path(__file__).resolve().parent.parent / "assets" / "logo" / "carwise_logo.svg"


def _render_brand_block() -> None:
    """Render the CarWise logo, brand name, and tagline."""
    if LOGO_PATH.exists():
        svg_markup = LOGO_PATH.read_text(encoding="utf-8")
        st.markdown(
            f"""
            <div style="padding: 0.25rem 0.2rem 0.65rem 0.2rem; border-bottom: 1px solid #2C4A6B;">
                <div style="margin-bottom: 0.35rem;">{svg_markup}</div>
                <div style="font-size: 0.78rem; color: #CBD5E1; line-height: 1.35; padding-left: 0.1rem;">
                    Make smarter decisions before you buy.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            """
            <div style="padding: 0.25rem 0.2rem 0.65rem 0.2rem; border-bottom: 1px solid #2C4A6B;">
                <div style="font-size: 1.3rem; font-weight: 700; color: #FFFFFF;">
                    Car<span style="color:#14B8A6;">Wise</span>
                </div>
                <div style="font-size: 0.78rem; color: #CBD5E1;">
                    Make smarter decisions before you buy.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_sidebar() -> None:
    """Render the persistent CarWise sidebar navigation."""
    current_page = get_current_page()
    active = get_active_analysis()
    vehicle = active.get("display_vehicle", {}) if active else {}
    summary = summarize_live_analysis(active) if active else {}

    with st.sidebar:
        _render_brand_block()

        st.markdown('<div class="cw-sidebar-section-label">Navigation</div>', unsafe_allow_html=True)

        nav_items = [
            ("dashboard", "◈  Dashboard", "nav_dashboard"),
            ("new_analysis", "⊕  New Vehicle Analysis", "nav_new_analysis"),
            ("analysis_history", "▤  My Analyses", "nav_my_analyses"),
            ("market_patterns", "❖  Market Insights", "nav_market_insights"),
        ]

        nav_origin = st.session_state.get("cw_nav_origin", "main")
        for target_key, label, btn_key in nav_items:
            is_active = current_page == target_key and (
                target_key != "market_patterns" or nav_origin == "main"
            )
            if st.button(
                label,
                key=btn_key,
                type="primary" if is_active else "secondary",
                use_container_width=True,
            ):
                st.session_state["cw_nav_origin"] = "main"
                navigate_to(target_key)

        st.markdown(
            '<div class="cw-sidebar-section-label">Analysis Workflow</div>',
            unsafe_allow_html=True,
        )

        # Compact active vehicle context card. No sample listing is substituted
        # when the session has no successful live analysis.
        if active:
            vehicle_title = " ".join(str(x) for x in (vehicle.get("year"), vehicle.get("make"), vehicle.get("model")) if x)
            asking = active.get("seller_asking_price_eur")
            asking_str = format_currency(asking, "EUR") if asking is not None else "Not provided"
            verdict = str(summary.get("deal_status", "unavailable")).replace("_", " ").title()
            context_text = f"Asking: {asking_str} · {verdict}"
        else:
            vehicle_title = "No live analysis selected"
            context_text = "Run an analysis to view vehicle context."
        st.markdown(
            f"""
            <div style="background:#203A56;border:1px solid #2C4A6B;border-radius:9px;padding:0.65rem 0.75rem;margin-bottom:0.55rem;">
                <div style="font-size:0.68rem;text-transform:uppercase;letter-spacing:0.06em;color:#94A3B8;font-weight:600;">
                    Active Vehicle
                </div>
                <div style="font-size:0.86rem;font-weight:600;color:#FFFFFF;margin-top:0.15rem;line-height:1.25;">
                    {html.escape(vehicle_title)}
                </div>
                <div style="font-size:0.76rem;color:#CBD5E1;margin-top:0.2rem;">
                    {html.escape(context_text)}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        if st.button(
            "◎  Analysis Overview",
            key="wf_overview",
            type="primary" if current_page == "analysis_overview" else "secondary",
            disabled=active is None,
            use_container_width=True,
        ):
            st.session_state["cw_nav_origin"] = "workflow"
            navigate_to("analysis_overview")

        workflow_items = [
            ("price_estimation", "01  Price Estimation", "wf_price"),
            ("market_patterns", "02  Market Patterns", "wf_patterns"),
            ("similar_vehicles", "03  Similar Vehicles", "wf_similar"),
            ("depreciation_forecast", "04  Conditional Price Scenarios", "wf_depreciation"),
            ("deal_intelligence", "05  Deal Intelligence", "wf_deal"),
            ("negotiation", "06  Negotiation", "wf_negotiation"),
        ]

        for target_key, label, btn_key in workflow_items:
            is_active = current_page == target_key and (
                target_key != "market_patterns" or nav_origin == "workflow"
            )
            if st.button(
                label,
                key=btn_key,
                type="primary" if is_active else "secondary",
                use_container_width=True,
            ):
                st.session_state["cw_nav_origin"] = "workflow"
                navigate_to(target_key)

        st.markdown(
            """
            <div style="margin-top:1.4rem;padding-top:0.75rem;border-top:1px solid #2C4A6B;font-size:0.73rem;color:#94A3B8;line-height:1.4;">
                Live results · Current browser session<br/>
                <span style="color:#64748B;">History is not saved to a database</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
