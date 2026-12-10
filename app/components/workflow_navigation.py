"""Horizontal top workflow navigation bar with separate module buttons."""

from __future__ import annotations

import html

import streamlit as st

from app.utils.constants import WORKFLOW_STAGES
from app.utils.navigation import get_active_analysis, get_current_page, navigate_to


def render_workflow_strip(
    show_descriptions: bool = False,
    key_prefix: str = "wf_strip",
    include_overview: bool = True,
) -> None:
    """Render the horizontal module navigation strip with Overview + 6 stages."""
    current_page = get_current_page()
    active = get_active_analysis()
    module_status = active.get("module_status", {}) if active else {}

    # Keep the horizontal module bar visible across analysis pages and whenever an
    # active evaluation is loaded (except mid-form on New Analysis, to avoid distraction).
    if key_prefix == "wf_strip":
        is_analysis_page = current_page == "analysis_overview" or any(
            s["key"] == current_page for s in WORKFLOW_STAGES
        )
        if not is_analysis_page and (active is None or current_page == "new_analysis"):
            return

    if active is not None and key_prefix == "wf_strip":
        vehicle = active.get("display_vehicle") or {}
        v_name = " ".join(
            str(x) for x in (vehicle.get("year"), vehicle.get("make"), vehicle.get("model")) if x
        ).strip()
        if v_name:
            st.markdown(
                f'<div class="cw-wf-bar-label">Evaluation Modules · {html.escape(v_name)}</div>',
                unsafe_allow_html=True,
            )

    items: list[dict[str, str]] = []
    if include_overview:
        items.append({
            "step": "◎",
            "key": "analysis_overview",
            "label": "Overview",
            "description": "Executive summary across all evidence modules",
        })
    items.extend(WORKFLOW_STAGES)

    cols = st.columns(len(items))
    for col, stage in zip(cols, items):
        is_current = current_page == stage["key"]
        with col:
            if stage["key"] == "analysis_overview":
                btn_label = "◎ Overview"
            else:
                btn_label = f"{stage['step']}. {stage['label']}"
                stage_status = module_status.get(stage["key"])
                if stage_status == "completed":
                    btn_label += "  ✓"
                elif stage_status == "processing":
                    btn_label += "  ···"
                elif stage_status == "failed":
                    btn_label += "  !"
            if st.button(
                btn_label,
                key=f"{key_prefix}_{stage['key']}",
                type="primary" if is_current else "secondary",
                disabled=(active is None and key_prefix == "wf_strip"),
                use_container_width=True,
            ):
                navigate_to(stage["key"])
            if show_descriptions:
                st.markdown(
                    f'<div style="font-size:0.75rem;color:#64748B;text-align:center;line-height:1.35;margin-top:0.2rem;">'
                    f'{html.escape(stage["description"])}</div>',
                    unsafe_allow_html=True,
                )

    if key_prefix == "wf_strip":
        st.markdown("<div style='height:0.35rem;'></div>", unsafe_allow_html=True)
