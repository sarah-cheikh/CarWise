"""Consistent workspace header with title, breadcrumb, and contextual CTA."""

from __future__ import annotations

import html

import streamlit as st

from app.utils.navigation import PAGES, get_active_analysis, get_current_page, navigate_to


def render_header() -> None:
    """Render the top workspace header bar for the active page."""
    page_key = get_current_page()
    meta = PAGES.get(page_key, PAGES["dashboard"])
    active = get_active_analysis()

    col_title, col_actions = st.columns([3.2, 1.05], vertical_alignment="center")

    with col_title:
        st.markdown(
            f"""
            <div style="margin-bottom:0.15rem;">
                <div style="font-size:0.74rem;font-weight:600;color:#64748B;letter-spacing:0.02em;margin-bottom:0.18rem;">
                    {html.escape(meta['breadcrumb'])}
                </div>
                <h1 style="font-size:1.55rem;font-weight:700;color:#14263D;margin:0;line-height:1.2;">
                    {html.escape(meta['title'])}
                </h1>
                <div style="font-size:0.88rem;color:#64748B;margin-top:0.18rem;">
                    {html.escape(meta['subtitle'])}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with col_actions:
        cta_label = meta.get("cta_label")
        cta_target = meta.get("cta_target")
        # Hide workflow-forward CTA if no active analysis exists on workflow pages.
        is_workflow_target = cta_target in (
            "price_estimation",
            "market_patterns",
            "similar_vehicles",
            "depreciation_forecast",
            "deal_intelligence",
            "negotiation",
            "analysis_overview",
        )
        if is_workflow_target and active is None:
            cta_label = "New Analysis"
            cta_target = "new_analysis"

        if cta_label and cta_target:
            if st.button(
                cta_label,
                key=f"header_cta_{page_key}",
                type="primary",
                use_container_width=True,
            ):
                navigate_to(cta_target)

    st.markdown(
        '<hr style="margin:0.65rem 0 0.85rem 0;border:none;border-top:1px solid #E2E8F0;"/>',
        unsafe_allow_html=True,
    )
