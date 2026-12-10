"""Page 5 — Listing co-occurrence patterns related to the selected vehicle."""

from __future__ import annotations

import html

import streamlit as st

from app.components.charts import build_association_rules_bar_chart
from app.components.data_tables import _plain_market_value, render_association_rules_table
from app.components.metric_cards import render_kpi_card, render_section_header
from app.utils.backend import get_active_live_analysis, render_module_state_notice
from app.utils.formatting import format_status_label
from app.utils.navigation import navigate_to
from app.utils.vehicle_catalog import display_make

_GROUPS = (
    ("Price patterns across all listings", "global_price_patterns"),
    ("Price patterns within this brand", "within_brand_price_patterns"),
    ("Attributes listed together across all cars", "global_non_price_patterns"),
    ("Attributes listed together within this brand", "within_brand_non_price_patterns"),
)


def render() -> None:
    record = get_active_live_analysis(st.session_state)
    if record is None:
        st.info("Vehicle Market Matches compare saved associations with a selected vehicle's recorded attributes. Start a vehicle analysis or reopen one from this browser session first.")
        c1, c2 = st.columns(2)
        with c1:
            if st.button("New Vehicle Analysis", key="vehicle_matches_start", type="primary", use_container_width=True):
                navigate_to("new_analysis")
        with c2:
            if st.button("Open Session History", key="vehicle_matches_history", use_container_width=True):
                navigate_to("analysis_history")
        return
    if render_module_state_notice(record, "market_patterns"):
        return
    if st.button("Explore Market Associations", key="vehicle_patterns_market_associations"):
        navigate_to("market_associations")
        return

    result = record.get("backend_result", {})
    patterns = result.get("market_patterns_result", {}) if isinstance(result, dict) else {}
    status = patterns.get("status", "unavailable")
    brand = patterns.get("canonical_brand")
    matched_attrs = list(patterns.get("matched_attributes") or [])
    omitted_attrs = list(patterns.get("omitted_attributes") or [])

    groups = {
        key: [row for row in (patterns.get(key) or []) if isinstance(row, dict)]
        for _, key in _GROUPS
    }
    all_rules = [rule for rows in groups.values() for rule in rows]
    total = len(all_rules)

    c1, c2, c3 = st.columns(3)
    with c1:
        render_kpi_card(
            "Pattern Availability",
            format_status_label(status),
            f"Brand scope: {display_make(brand)}" if brand else "Global listing rules",
            badge=format_status_label(status),
            accent=True,
        )
    with c2:
        render_kpi_card(
            "Matched Rules",
            str(total),
            "Across price and equipment groups",
        )
    with c3:
        render_kpi_card(
            "Attributes Matched",
            str(len(matched_attrs)),
            f"{len(omitted_attrs)} omitted due to missing input" if omitted_attrs else "All available inputs encoded",
        )

    if patterns.get("error"):
        st.warning("Vehicle Market Matches could not be loaded for this vehicle.")

    # Matched & Omitted Attribute Chips
    with st.container(border=True):
        render_section_header(
            "Characteristics from this vehicle",
            "The IF conditions shown below are the exact encoded characteristics that matched each saved rule. A match is market context, not a price prediction or cause.",
        )
        if matched_attrs:
            chips = "".join(
                f'<span class="cw-chip">{html.escape(_plain_market_value(attr))}</span>'
                for attr in matched_attrs
            )
            st.markdown(chips, unsafe_allow_html=True)
        else:
            st.caption("No attributes could be encoded for pattern matching.")

        if omitted_attrs:
            omitted_html = "".join(
                f'<span class="cw-chip cw-chip-muted">Omitted: {html.escape(str(attr).replace("_", " "))}</span>'
                for attr in omitted_attrs
            )
            st.markdown(f'<div style="margin-top:0.35rem;">{omitted_html}</div>', unsafe_allow_html=True)

    # Plain-language metric guide
    with st.container(border=True):
        render_section_header(
            "How to read these numbers",
            "These numbers describe past listings. They do not explain prices and are not a promise for this car.",
        )
        m1, m2, m3 = st.columns(3)
        with m1:
            st.markdown("**How common**  \nHow many of all listings have both details together.")
        with m2:
            st.markdown("**How often it holds**  \nAmong listings with the first detail, the share that also have the second.")
        with m3:
            st.markdown("**Times more likely**  \nHow many times more often they appear together than by chance (1× = no link; not a cause).")

    if total == 0:
        st.info("No saved association rules matched this exact combination of vehicle attributes.")
        return

    # Visualization of top rules by Lift
    with st.container(border=True):
        render_section_header(
            "Strongest patterns found in listings",
            "Ranked by how much more often two details appear together than on average. Hover a bar for details.",
        )
        st.plotly_chart(
            build_association_rules_bar_chart(all_rules, label_formatter=_plain_market_value),
            use_container_width=True,
        )

    # Rule Groups in clean tabs (or expandable sections)
    non_empty = [(title, groups[key]) for title, key in _GROUPS if groups[key]]
    tabs = st.tabs([f"{title} ({len(rows)})" for title, rows in non_empty])
    for tab, (title, rows) in zip(tabs, non_empty):
        with tab:
            render_section_header(title, f"{len(rows)} matched pattern(s) from saved listing rules.")
            render_association_rules_table(rows)
            top = rows[0]
            ant_txt = _plain_market_value(top.get("antecedents", ()))
            con_txt = _plain_market_value(top.get("consequent", ""))
            conf_pct = float(top.get("confidence", 0)) * 100
            lift_val = float(top.get("lift", 1))
            st.caption(
                f"Example: listings with {ant_txt} also have {con_txt} in "
                f"{conf_pct:.0f}% of cases ({lift_val:.2f}× as often as average listings). "
                "Treat this as market context only—not a pricing rule."
            )
