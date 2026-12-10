"""Persistent left sidebar with CarWise branding, workspace links, and active vehicle context."""

from __future__ import annotations

import html
from pathlib import Path

import streamlit as st

from app.components.status_badges import render_badge_html
from app.utils.backend import summarize_live_analysis
from app.utils.formatting import format_currency, format_delta_currency, format_status_label
from app.utils.navigation import get_active_analysis, get_current_page, navigate_to

LOGO_PATH = Path(__file__).resolve().parent.parent / "assets" / "logo" / "carwise_logo.svg"


def _render_brand_block() -> None:
    """Render the CarWise logo, brand name, and tagline."""
    if LOGO_PATH.exists():
        svg_markup = LOGO_PATH.read_text(encoding="utf-8")
        st.markdown(
            f"""
            <div style="padding: 0.2rem 0.2rem 0.65rem 0.2rem; border-bottom: 1px solid #2C4A6B;">
                <div style="margin-bottom: 0.3rem;">{svg_markup}</div>
                <div style="font-size: 0.76rem; color: #CBD5E1; line-height: 1.35; padding-left: 0.1rem;">
                    Used-car price &amp; deal decision support
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            """
            <div style="padding: 0.2rem 0.2rem 0.65rem 0.2rem; border-bottom: 1px solid #2C4A6B;">
                <div style="font-size: 1.3rem; font-weight: 700; color: #FFFFFF;">
                    Car<span style="color:#14B8A6;">Wise</span>
                </div>
                <div style="font-size: 0.76rem; color: #CBD5E1;">
                    Used-car price &amp; deal decision support
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_sidebar() -> None:
    """Render the clean workspace sidebar without duplicating the top module strip."""
    current_page = get_current_page()
    active = get_active_analysis()
    vehicle = active.get("display_vehicle", {}) if active else {}
    summary = summarize_live_analysis(active) if active else {}

    with st.sidebar:
        _render_brand_block()

        st.markdown('<div class="cw-sidebar-section-label">Workspace</div>', unsafe_allow_html=True)

        nav_items = [
            ("dashboard", "◈  Dashboard", "nav_dashboard"),
            ("new_analysis", "⊕  New Analysis", "nav_new_analysis"),
            ("market_associations", "⇄  Market Associations", "nav_market_associations"),
            ("analysis_history", "▤  Analysis History", "nav_my_analyses"),
        ]

        for target_key, label, btn_key in nav_items:
            is_active = current_page == target_key
            if st.button(
                label,
                key=btn_key,
                type="primary" if is_active else "secondary",
                use_container_width=True,
            ):
                navigate_to(target_key)

        st.markdown(
            '<div class="cw-sidebar-section-label">Active Evaluation</div>',
            unsafe_allow_html=True,
        )

        if active:
            vehicle_title = " ".join(
                str(x) for x in (vehicle.get("year"), vehicle.get("make"), vehicle.get("model")) if x
            )
            asking = summary.get("asking_price_eur")
            est = summary.get("point_prediction_eur")
            asking_str = format_currency(asking, "EUR") if asking is not None else "Not provided"
            est_str = format_currency(est, "EUR") if est is not None else "Unavailable"
            delta_str = (
                format_delta_currency(asking, est, "EUR")
                if asking is not None and est is not None
                else "—"
            )
            verdict = format_status_label(summary.get("deal_status"))
            badge_html = render_badge_html(summary.get("deal_status", "unavailable"), humanize=True)
            st.markdown(
                f"""
                <div style="background:#203A56;border:1px solid #2C4A6B;border-radius:9px;padding:0.75rem 0.8rem;margin-bottom:0.6rem;">
                    <div style="font-size:0.67rem;text-transform:uppercase;letter-spacing:0.06em;color:#94A3B8;font-weight:600;">
                        Selected Vehicle
                    </div>
                    <div style="font-size:0.9rem;font-weight:600;color:#FFFFFF;margin-top:0.18rem;line-height:1.25;">
                        {html.escape(vehicle_title)}
                    </div>
                    <div style="font-size:0.77rem;color:#CBD5E1;margin-top:0.35rem;line-height:1.45;">
                        Asking: <strong>{html.escape(asking_str)}</strong><br/>
                        Estimate: <strong>{html.escape(est_str)}</strong> ({html.escape(delta_str)})
                    </div>
                    <div style="margin-top:0.45rem;">{badge_html}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if st.button(
                "◎  Open Overview",
                key="wf_overview",
                type="primary" if current_page == "analysis_overview" else "secondary",
                use_container_width=True,
            ):
                navigate_to("analysis_overview")
        else:
            st.markdown(
                """
                <div style="background:#203A56;border:1px solid #2C4A6B;border-radius:9px;padding:0.75rem 0.8rem;margin-bottom:0.6rem;">
                    <div style="font-size:0.67rem;text-transform:uppercase;letter-spacing:0.06em;color:#94A3B8;font-weight:600;">
                        No Active Vehicle
                    </div>
                    <div style="font-size:0.78rem;color:#CBD5E1;margin-top:0.25rem;line-height:1.4;">
                        Run a New Analysis to unlock Price, Market Insights, Comparables, Future Value, Deal Check, and Negotiation.
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        st.markdown(
            """
            <div style="margin-top:1.5rem;padding-top:0.75rem;border-top:1px solid #2C4A6B;font-size:0.72rem;color:#94A3B8;line-height:1.45;">
                <strong>Scope note:</strong> All values reflect advertised listing prices, not completed transaction prices.<br/>
                <span style="color:#64748B;">Evaluations persist for this browser session only.</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
