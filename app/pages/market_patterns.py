"""Page 5 — Market Pattern Discovery (Module 2)."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app.components.charts import (
    build_association_rules_bar_chart,
    build_pattern_network_chart,
)
from app.components.data_tables import render_association_rules_table
from app.components.metric_cards import render_kpi_card, render_section_header
from app.components.status_badges import render_demo_banner
from app.components.workflow_navigation import render_workflow_strip
from app.data.mock_data import MARKET_PATTERNS_DATA
from app.utils.navigation import get_active_analysis


def render() -> None:
    """Render Module 2 — Market Pattern Discovery."""
    analysis = get_active_analysis()
    mp = analysis["market_patterns"]
    all_rules = MARKET_PATTERNS_DATA["association_rules"]
    itemsets = MARKET_PATTERNS_DATA["frequent_itemsets"]

    render_demo_banner(
        "Module 2 Demonstration Data — Frequent itemsets and association rules describe historical listing "
        "co-occurrences only. Co-occurrence does not imply causation."
    )
    render_workflow_strip(show_descriptions=False, key_prefix="m2_wf")
    st.markdown("<div style='height:0.35rem;'></div>", unsafe_allow_html=True)

    # Summary KPIs
    k1, k2, k3 = st.columns(3)
    with k1:
        render_kpi_card(
            "Association Rules Discovered",
            str(len(all_rules)),
            "Ranked illustrative patterns",
            accent=True,
        )
    with k2:
        render_kpi_card(
            "Frequent Itemsets",
            str(len(itemsets)),
            "Common attribute combinations in listings",
        )
    with k3:
        render_kpi_card(
            "Vehicle Segment Highlight",
            "Active Match",
            mp["relevant_highlight"],
        )

    # Metric Definitions (non-causal)
    with st.container(border=True):
        render_section_header(
            "How to Read Descriptive Association Metrics",
            "Association rules summarize which vehicle attributes frequently appear together in used-car listings.",
        )
        m1, m2, m3 = st.columns(3)
        with m1:
            st.markdown(
                "**Support**  \n"
                "Share of all listings containing both the antecedent and consequent attributes together."
            )
        with m2:
            st.markdown(
                "**Confidence**  \n"
                "Proportion of listings with the antecedent that also exhibit the consequent attribute."
            )
        with m3:
            st.markdown(
                "**Lift**  \n"
                "How much more often the attributes appear together than expected if independent (> 1.0 indicates positive co-occurrence, not causation)."
            )

    # Interactive Rule Filters
    with st.container(border=True):
        render_section_header("Filter Association Rules", "Adjust thresholds to inspect strongest market co-occurrences")
        f1, f2, f3 = st.columns(3)
        categories = ["All categories"] + sorted({r["category"] for r in all_rules})
        with f1:
            sel_cat = st.selectbox("Pattern category", options=categories, key="mp_cat")
        with f2:
            min_conf = st.slider("Minimum confidence (%)", min_value=50, max_value=95, value=65, step=5, key="mp_conf")
        with f3:
            min_lift = st.slider("Minimum lift", min_value=1.0, max_value=2.4, value=1.6, step=0.1, key="mp_lift")

        filtered_rules = [
            r
            for r in all_rules
            if (sel_cat == "All categories" or r["category"] == sel_cat)
            and r["confidence"] * 100 >= min_conf
            and r["lift"] >= min_lift
        ]

        render_association_rules_table(filtered_rules)

    # Charts Row: Horizontal Bar Chart + Co-occurrence Network
    ch1, ch2 = st.columns(2)
    with ch1:
        with st.container(border=True):
            render_section_header("Top Rules Ranked by Lift", "Horizontal bar chart of co-occurrence strength")
            if filtered_rules:
                st.plotly_chart(build_association_rules_bar_chart(filtered_rules), use_container_width=True)
            else:
                st.info("Relax filter thresholds above to visualize matching rules.")

    with ch2:
        with st.container(border=True):
            render_section_header("Attribute Co-occurrence Network", "Teal nodes represent price tiers; navy nodes represent listing attributes")
            st.plotly_chart(
                build_pattern_network_chart(MARKET_PATTERNS_DATA["network_edges"]),
                use_container_width=True,
            )

    # Frequent Itemsets Section
    with st.container(border=True):
        render_section_header(
            "Frequent Itemsets (Demonstration Data)",
            "Common attribute bundles observed across mock market listings",
        )
        df_items = pd.DataFrame(
            [
                {
                    "Frequent Itemset": item["itemset"],
                    "Category": item["category"],
                    "Support": f"{item['support'] * 100:.1f}%",
                    "Illustrative Listing Count": f"{item['listing_count']:,}",
                }
                for item in itemsets
            ]
        )
        st.dataframe(df_items, use_container_width=True, hide_index=True)
