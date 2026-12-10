"""Horizontal top workflow navigation bar with separate module buttons."""

from __future__ import annotations

import html

import streamlit as st

from app.utils.constants import WORKFLOW_STAGES
from app.utils.navigation import experience_for_page, get_active_analysis, get_current_page, navigate_to

_VEHICLE_EVALUATION_STAGES = frozenset({"price_estimation", "similar_vehicles", "deal_intelligence"})


def render_workflow_strip(
    show_descriptions: bool = False,
    key_prefix: str = "wf_strip",
    include_overview: bool = True,
) -> None:
    """Render Vehicle Evaluation's contextual navigation, not the main navigation."""
    current_page = get_current_page()
    active = get_active_analysis()
    module_status = active.get("module_status", {}) if active else {}

    # Keep contextual evaluation navigation out of the other three experiences.
    if key_prefix == "wf_strip":
        if experience_for_page(current_page) != "Vehicle Evaluation":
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
    items.extend(stage for stage in WORKFLOW_STAGES if stage["key"] in _VEHICLE_EVALUATION_STAGES)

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
