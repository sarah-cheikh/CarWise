"""Single, hierarchical sidebar for CareWise product areas and destinations."""

from __future__ import annotations

import html
from pathlib import Path

import streamlit as st

from app.components.status_badges import render_badge_html
from app.utils.backend import summarize_live_analysis
from app.utils.formatting import format_currency
from app.utils.navigation import (
    AREA_HOME,
    AREA_LABELS,
    AREA_NAV,
    VEHICLE_ANALYSIS_NAV,
    area_for_page,
    get_active_analysis,
    get_current_page,
    navigate_to,
)

LOGO_PATH = Path(__file__).resolve().parent.parent / "assets" / "logo" / "carwise_logo.svg"


def _render_brand_block() -> None:
    if LOGO_PATH.exists():
        svg_markup = LOGO_PATH.read_text(encoding="utf-8")
        st.markdown(
            f'<div class="cw-brand">{svg_markup}<p>Used-car market intelligence and decision support</p></div>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown('<div class="cw-brand-name">CareWise</div>', unsafe_allow_html=True)


def _nav_button(route: str, label: str, current: str, key: str, active: bool = False) -> None:
    clicked = st.button(
        label,
        key=key,
        type="primary" if route == current or active else "secondary",
        use_container_width=True,
    )
    if clicked:
        navigate_to(route)


def render_sidebar() -> None:
    current = get_current_page()
    active = get_active_analysis()
    current_area = area_for_page(current)
    with st.sidebar:
        _render_brand_block()
        _nav_button("landing", "Home", current, "nav_carewise_home")

        if current != "landing":
            st.markdown('<div class="cw-sidebar-section-label">Product areas</div>', unsafe_allow_html=True)
            for area, route in AREA_HOME.items():
                _nav_button(route, AREA_LABELS[area], current, f"nav_area_{area}", active=current_area == area)

        if current_area and current != "landing":
            st.markdown('<div class="cw-sidebar-section-label">' + html.escape(AREA_LABELS[current_area]) + '</div>', unsafe_allow_html=True)
            for route, label in AREA_NAV[current_area]:
                _nav_button(route, label, current, f"nav_route_{route}")
            if current_area == "vehicle_evaluation" and active:
                st.markdown('<div class="cw-sidebar-section-label">Selected vehicle analysis</div>', unsafe_allow_html=True)
                for route, label in VEHICLE_ANALYSIS_NAV:
                    _nav_button(route, label, current, f"nav_analysis_{route}")

        st.markdown('<div class="cw-sidebar-section-label">Current session</div>', unsafe_allow_html=True)
        if active:
            vehicle = active.get("display_vehicle") or {}
            title = " ".join(str(vehicle.get(key)) for key in ("year", "make", "model") if vehicle.get(key))
            summary = summarize_live_analysis(active)
            ask = summary.get("asking_price_eur")
            estimate = summary.get("point_prediction_eur")
            st.markdown(
                '<div class="cw-sidebar-context"><span class="cw-sidebar-context-label">Active evaluation</span>'
                f'<strong>{html.escape(title or "Vehicle analysis")}</strong>'
                f'<span>Asking price: {html.escape(format_currency(ask, "EUR") if ask is not None else "Not provided")}</span>'
                f'<span>Estimate: {html.escape(format_currency(estimate, "EUR") if estimate is not None else "Unavailable")}</span>'
                f'{render_badge_html(summary.get("deal_status", "unavailable"), humanize=True)}</div>',
                unsafe_allow_html=True,
            )
        else:
            st.info("No vehicle analysis is selected. Market Intelligence is available without one.")

        st.markdown(
            '<div class="cw-sidebar-scope"><strong>Price scope</strong><br/>Values refer to advertised listing prices, not completed transactions.<br/><br/>Vehicle evaluations and negotiation sessions are held in this browser session.</div>',
            unsafe_allow_html=True,
        )
