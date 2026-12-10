"""Vehicle Evaluation home and current-session entry point."""

from __future__ import annotations

import streamlit as st

from app.components.data_tables import render_analyses_action_table
from app.components.metric_cards import render_section_header
from app.utils.backend import get_live_analyses
from app.utils.navigation import get_active_analysis, navigate_to, open_analysis


def render() -> None:
    records = get_live_analyses(st.session_state)
    active = get_active_analysis()
    with st.container(border=True):
        st.markdown('<div class="cw-eyebrow">VEHICLE EVALUATION</div>', unsafe_allow_html=True)
        st.markdown("### Review a listing with connected evidence")
        st.write(
            "Enter a vehicle once, then review its advertised-price estimate, comparable listings, "
            "matched market associations, current deal evidence, conditional price scenarios and negotiation support."
        )
        a, b = st.columns([1, 1])
        with a:
            if st.button("New Vehicle Analysis", key="evaluation_new", type="primary", use_container_width=True):
                navigate_to("new_analysis")
        with b:
            if active and st.button("Open active Analysis Overview", key="evaluation_active", use_container_width=True):
                open_analysis(active["id"], "analysis_overview")

    if not records:
        st.info("No vehicle analyses are available in this browser session yet. Enter a listing to begin; the seller's asking price is optional for vehicle-only analysis.")
        with st.container(border=True):
            render_section_header("What an evaluation can include")
            cols = st.columns(3)
            cols[0].markdown("**Price evidence**  \nModel estimate and its prediction interval, kept separate from comparable listing prices.")
            cols[1].markdown("**Market context**  \nSimilar listings and saved associations matched to recorded vehicle characteristics.")
            cols[2].markdown("**Decision support**  \nCurrent asking-price assessment, price scenarios and offer planning when the required evidence is available.")
        return

    with st.container(border=True):
        title_left, action_right = st.columns([3, 1], vertical_alignment="center")
        with title_left:
            render_section_header("Recent evaluations", "Analyses are available for this browser session; they are not a permanent archive.")
        with action_right:
            if st.button("Session History", key="evaluation_history", use_container_width=True):
                navigate_to("analysis_history")
        render_analyses_action_table(
            records[:6],
            on_open=lambda analysis_id: open_analysis(analysis_id, "analysis_overview"),
            key_prefix="evaluation_recent",
        )
