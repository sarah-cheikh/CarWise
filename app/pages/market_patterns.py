"""Listing patterns related to the selected vehicle."""

from __future__ import annotations

import streamlit as st

from app.components.data_tables import render_association_rules_table
from app.components.metric_cards import render_kpi_card, render_section_header
from app.components.status_badges import render_live_banner
from app.utils.backend import get_active_live_analysis

_GROUPS = (
    ("Price patterns across listings", "global_price_patterns"),
    ("Vehicle details often listed together", "global_non_price_patterns"),
    ("Price patterns for this make", "within_brand_price_patterns"),
    ("Details often listed together for this make", "within_brand_non_price_patterns"),
)


def render() -> None:
    record = get_active_live_analysis(st.session_state)
    if record is None:
        st.info("Select or create a vehicle analysis to view market insights.")
        return
    result = record.get("backend_result", {})
    patterns = result.get("market_patterns_result", {}) if isinstance(result, dict) else {}
    render_live_banner("These patterns describe details that appear together in listings. They do not show that one detail causes another or determines this car's price.")
    status = patterns.get("status", "unavailable")
    groups = {key: patterns.get(key, []) if isinstance(patterns.get(key), (list, tuple)) else [] for _, key in _GROUPS}
    total = sum(map(len, groups.values()))
    c1, c2, c3 = st.columns(3)
    with c1:
        render_kpi_card("Availability", str(status).replace("_", " ").title(), "For this vehicle")
    with c2:
        render_kpi_card("Patterns found", str(total), "Across the available listing groups")
    with c3:
        render_kpi_card("Vehicle details found", str(len(patterns.get("matched_attributes", []) or [])), "Used to find related patterns")
    if patterns.get("error"):
        st.warning("Market insights could not be loaded for this vehicle.")
    if total == 0:
        st.info("No relevant patterns were found for this vehicle in the available listing data.")
    st.caption("The shares describe the listings used to find each pattern. A listing detail appearing alongside another does not mean it caused it or changed the price.")
    for title, key in _GROUPS:
        rows = [row for row in groups[key] if isinstance(row, dict)]
        with st.container(border=True):
            render_section_header(title, f"{len(rows)} patterns found in the available listing data.")
            if rows:
                render_association_rules_table(rows)
            else:
                st.caption("No patterns are available in this group for the selected vehicle.")
