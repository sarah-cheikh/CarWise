"""Product landing page for CareWise's two primary experiences."""

from __future__ import annotations

import streamlit as st

from app.utils.navigation import navigate_to


def render() -> None:
    st.markdown(
        '<div class="cw-landing-intro"><div class="cw-eyebrow">USED-CAR DECISION SUPPORT</div>'
        '<h2>Make a clearer decision about the market or a specific vehicle.</h2>'
        '<p>CareWise brings together listing data, price evidence and market patterns to support informed review.</p></div>',
        unsafe_allow_html=True,
    )
    left, right = st.columns(2, gap="large")
    with left:
        with st.container(border=True):
            st.markdown('<div class="cw-entry-mark cw-entry-evaluation">01</div>', unsafe_allow_html=True)
            st.subheader("Evaluate a Vehicle")
            st.write("Analyze a used vehicle using price estimation, comparable listings, market patterns, deal assessment and negotiation support.")
            st.markdown("**For a specific listing** · Submit vehicle details to open its evidence and analysis.")
            if st.button("Start Vehicle Evaluation", key="landing_vehicle", type="primary", use_container_width=True):
                navigate_to("dashboard")
    with right:
        with st.container(border=True):
            st.markdown('<div class="cw-entry-mark cw-entry-market">02</div>', unsafe_allow_html=True)
            st.subheader("Explore the Market")
            st.write("Explore the processed listing data used by CareWise, its price distributions, manufacturer comparisons and discovered associations.")
            st.markdown("**For market-level context** · Browse descriptive summaries and saved patterns.")
            if st.button("Explore Market Intelligence", key="landing_market", type="secondary", use_container_width=True):
                navigate_to("market_overview")
