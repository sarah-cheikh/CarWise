"""Contextual navigation between one vehicle analysis and its evidence."""

from __future__ import annotations

import streamlit as st

from app.utils.navigation import VEHICLE_ANALYSIS_NAV, get_active_analysis, get_current_page, navigate_to


def render_workflow_strip(
    show_descriptions: bool = False,
    key_prefix: str = "analysis_nav",
    include_overview: bool = True,
) -> None:
    """Render direct links to analysis destinations without implying a sequence."""
    current = get_current_page()
    record = get_active_analysis()
    if record is None or current not in {route for route, _ in VEHICLE_ANALYSIS_NAV}:
        return
    st.markdown('<div class="cw-context-nav-label">This vehicle analysis</div>', unsafe_allow_html=True)
    routes = VEHICLE_ANALYSIS_NAV if include_overview else tuple(
        item for item in VEHICLE_ANALYSIS_NAV if item[0] != "analysis_overview"
    )
    rows = (routes[:4], routes[4:])
    for row_routes in rows:
        if not row_routes:
            continue
        cols = st.columns(len(row_routes))
        for col, (route, label) in zip(cols, row_routes):
            with col:
                if st.button(
                    label,
                    key=f"{key_prefix}_{route}",
                    type="primary" if route == current else "secondary",
                    use_container_width=True,
                ):
                    navigate_to(route)
    if show_descriptions:
        st.caption("Open any available evidence directly. These pages are related views, not required sequential steps.")
