"""Shared prerequisite and empty-state patterns for vehicle analysis routes."""

from __future__ import annotations

import streamlit as st

from app.utils.navigation import navigate_to


def render_vehicle_required(message: str, key: str) -> None:
    st.info(message)
    left, right = st.columns(2)
    with left:
        if st.button("New Vehicle Analysis", key=f"{key}_new", type="primary", use_container_width=True):
            navigate_to("new_analysis")
    with right:
        if st.button("Open Session History", key=f"{key}_history", use_container_width=True):
            navigate_to("analysis_history")
