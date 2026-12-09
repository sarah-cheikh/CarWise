"""Live, query-specific Module 2 association patterns."""

from __future__ import annotations

import streamlit as st

from app.components.data_tables import render_association_rules_table
from app.components.metric_cards import render_kpi_card, render_section_header
from app.components.status_badges import render_live_banner
from app.components.workflow_navigation import render_workflow_strip
from app.utils.backend import get_active_live_analysis

_GROUPS = (
    ("Global price patterns", "global_price_patterns"),
    ("Global non-price patterns", "global_non_price_patterns"),
    ("Within-brand price patterns", "within_brand_price_patterns"),
    ("Within-brand non-price patterns", "within_brand_non_price_patterns"),
)


def render() -> None:
    record = get_active_live_analysis(st.session_state)
    if record is None:
        st.info("Select or create a live vehicle analysis to view market patterns.")
        return
    result = record.get("backend_result", {})
    patterns = result.get("market_patterns_result", {}) if isinstance(result, dict) else {}
    render_live_banner("These are patterns returned for the selected vehicle. Association indicates co-occurrence in listings, not causation or an effect on price.")
    render_workflow_strip(show_descriptions=False, key_prefix="live_m2")
    status = patterns.get("status", "unavailable")
    groups = {key: patterns.get(key, []) if isinstance(patterns.get(key), (list, tuple)) else [] for _, key in _GROUPS}
    total = sum(map(len, groups.values()))
    c1, c2, c3 = st.columns(3)
    with c1:
        render_kpi_card("Retrieval Status", str(status).replace("_", " ").title(), "Backend response")
    with c2:
        render_kpi_card("Returned Rules", str(total), "Across the four returned groups")
    with c3:
        render_kpi_card("Matched Attributes", str(len(patterns.get("matched_attributes", []) or [])), "For this query")
    if patterns.get("error"):
        st.warning("Pattern retrieval is unavailable: " + str(patterns["error"]))
    if total == 0:
        st.info("No relevant rules were returned for this vehicle. The application does not substitute demo patterns, networks, or itemsets.")
    min_conf = st.slider("Minimum confidence", 0.0, 1.0, 0.0, 0.05, key=f"live_m2_conf_{record['id']}")
    min_lift = st.number_input("Minimum lift", min_value=0.0, value=0.0, step=0.1, key=f"live_m2_lift_{record['id']}")
    for title, key in _GROUPS:
        rows = [row for row in groups[key] if isinstance(row, dict) and _num(row.get("confidence")) >= min_conf and _num(row.get("lift")) >= min_lift]
        with st.container(border=True):
            render_section_header(title, f"{len(rows)} of {len(groups[key])} returned rules meet the selected filters.")
            if rows:
                render_association_rules_table(rows)
            else:
                st.caption("No rules to show in this group under the current filters.")
    st.caption("Frequent itemsets and a market-wide co-occurrence network are not exposed by the current query service and are therefore not shown.")


def _num(value) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0
