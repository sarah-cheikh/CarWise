"""Consistent workspace header with title, breadcrumb, profile badge, and contextual CTA."""

from __future__ import annotations

import html

import streamlit as st

from app.utils.navigation import PAGES, get_current_page, navigate_to


def render_header() -> None:
    """Render the top workspace header bar for the active page."""
    page_key = get_current_page()
    meta = PAGES.get(page_key, PAGES["dashboard"])

    col_title, col_actions = st.columns([3.2, 1.0], vertical_alignment="center")

    with col_title:
        st.markdown(
            f"""
            <div style="margin-bottom:0.2rem;">
                <div style="font-size:0.76rem;font-weight:600;color:#718096;letter-spacing:0.02em;margin-bottom:0.2rem;">
                    {html.escape(meta['breadcrumb'])}
                </div>
                <h1 style="font-size:1.68rem;font-weight:700;color:#14263D;margin:0;line-height:1.2;">
                    {html.escape(meta['title'])}
                </h1>
                <div style="font-size:0.9rem;color:#718096;margin-top:0.2rem;">
                    {html.escape(meta['subtitle'])}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with col_actions:
        cta_label = meta.get("cta_label")
        cta_target = meta.get("cta_target")
        if cta_label and cta_target:
            if st.button(
                cta_label,
                key=f"header_cta_{page_key}",
                type="primary",
                use_container_width=True,
            ):
                if cta_target in (
                    "price_estimation",
                    "market_patterns",
                    "similar_vehicles",
                    "depreciation_forecast",
                    "deal_intelligence",
                    "negotiation",
                    "analysis_overview",
                ):
                    st.session_state["cw_nav_origin"] = "workflow"
                else:
                    st.session_state["cw_nav_origin"] = "main"
                navigate_to(cta_target)

    st.markdown(
        '<hr style="margin:0.75rem 0 1.05rem 0;border:none;border-top:1px solid #E2E8F0;"/>',
        unsafe_allow_html=True,
    )
