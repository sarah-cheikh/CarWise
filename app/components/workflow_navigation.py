"""Six-stage CarWise workflow progress bar and clickable navigation strip."""

from __future__ import annotations

import streamlit as st

from app.data.mock_data import WORKFLOW_STAGES
from app.utils.navigation import get_current_page, navigate_to


def render_workflow_strip(show_descriptions: bool = False, key_prefix: str = "wf_strip") -> None:
    """Render the six CarWise decision-support stages with interactive navigation."""
    current_page = get_current_page()
    cols = st.columns(len(WORKFLOW_STAGES))

    for col, stage in zip(cols, WORKFLOW_STAGES):
        is_current = current_page == stage["key"]
        with col:
            btn_label = f"{stage['step']}. {stage['label']}"
            if st.button(
                btn_label,
                key=f"{key_prefix}_{stage['key']}",
                type="primary" if is_current else "secondary",
                use_container_width=True,
            ):
                st.session_state["cw_nav_origin"] = "workflow"
                navigate_to(stage["key"])
            if show_descriptions:
                st.markdown(
                    f'<div style="font-size:0.76rem;color:#718096;text-align:center;line-height:1.35;margin-top:0.2rem;">'
                    f'{stage["description"]}</div>',
                    unsafe_allow_html=True,
                )
