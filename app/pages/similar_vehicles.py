"""Page 6 — Similar Vehicle Analysis (Module 3)."""

from __future__ import annotations

import streamlit as st

from app.components.charts import build_comparables_distribution_chart
from app.components.data_tables import render_comparables_table
from app.components.metric_cards import render_kpi_card, render_section_header
from app.components.status_badges import render_demo_banner
from app.components.vehicle_card import render_comparable_vehicle_cards
from app.components.workflow_navigation import render_workflow_strip
from app.utils.formatting import format_currency, format_currency_range
from app.utils.navigation import get_active_analysis


def render() -> None:
    """Render Module 3 — Similar Vehicle Analysis."""
    analysis = get_active_analysis()
    v = analysis["vehicle"]
    pe = analysis["price_estimation"]
    sim = analysis["similar_vehicles"]
    currency = v.get("currency", "EUR")

    render_demo_banner(
        "Module 3 Demo Data — Comparable listings, similarity scores, and tier classifications "
        "are static mock records illustrating verified vs. exploratory matching."
    )
    render_workflow_strip(show_descriptions=False, key_prefix="m3_wf")
    st.markdown("<div style='height:0.35rem;'></div>", unsafe_allow_html=True)

    # Interactive controls including insufficient-evidence state preview
    ctrl1, ctrl2, ctrl3 = st.columns([1.4, 1.3, 1.3], vertical_alignment="center")
    with ctrl1:
        view_mode = st.radio(
            "Display layout",
            options=["Vehicle Cards", "Compact Table"],
            horizontal=True,
            key="sim_view_mode",
        )
    with ctrl2:
        min_sim = st.slider(
            "Minimum similarity (%)",
            min_value=70,
            max_value=95,
            value=75,
            step=5,
            key="sim_min_score",
        )
    with ctrl3:
        simulate_insufficient = st.toggle(
            "Preview insufficient-evidence state",
            value=bool(sim.get("insufficient_evidence", False)),
            key=f"sim_insuff_{analysis['id']}",
        )

    if simulate_insufficient:
        c1, c2, c3 = st.columns(3)
        with c1:
            render_kpi_card("Verified Comparables", "2 matches", "Below 5-listing threshold", badge="Insufficient evidence")
        with c2:
            render_kpi_card("Comparable Median", "Withheld", "Insufficient verified sample size")
        with c3:
            render_kpi_card("Exploratory Context", f"{len(sim['exploratory_listings'])} matches", "Relaxed attribute criteria only")

        with st.container(border=True):
            st.warning(
                "**Insufficient Verified Comparable Evidence** — Fewer than 5 strictly attribute-compatible "
                "listings exist for this configuration. CarWise withholds a comparable median benchmark "
                "rather than anchoring on sparse or mismatched listings."
            )
            st.markdown(
                "You can still inspect **exploratory matches** (broader year, trim, or peer-model tolerances) "
                "below as directional context only."
            )
            exploratory_only = sim["exploratory_listings"]
            if view_mode == "Vehicle Cards":
                render_comparable_vehicle_cards(exploratory_only, currency=currency)
            else:
                render_comparables_table(exploratory_only, currency=currency)
        return

    # Standard evidence view
    verified = [r for r in sim["verified_listings"] if r["similarity"] * 100 >= min_sim]
    exploratory = [r for r in sim["exploratory_listings"] if r["similarity"] * 100 >= min_sim]

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card(
            "Verified Comparables",
            f"{sim['verified_count']} listings",
            "Strictly attribute-compatible matches",
            badge="Verified",
            accent=True,
        )
    with k2:
        med_str = format_currency(sim["comparable_median"], currency) if sim["comparable_median"] else "—"
        render_kpi_card(
            "Comparable Median",
            med_str,
            "Median asking price of verified matches",
        )
    with k3:
        render_kpi_card(
            "Comparable Price Range",
            format_currency_range(sim["comparable_min"], sim["comparable_max"], currency),
            "Min–max verified comparable spread",
        )
    with k4:
        render_kpi_card(
            "Exploratory Matches",
            f"{sim['exploratory_count']} listings",
            "Relaxed trim / year / peer tolerance",
            badge="Exploratory",
        )

    # Price distribution chart
    with st.container(border=True):
        render_section_header(
            "Comparable Price Distribution (Verified vs. Exploratory)",
            "Verified matches share exact make, model, fuel, and transmission; exploratory matches broaden tolerances",
        )
        st.plotly_chart(
            build_comparables_distribution_chart(
                verified=verified,
                exploratory=exploratory,
                asking_price=pe["asking_price"],
                estimated_price=pe["estimated_price"],
                currency=currency,
            ),
            use_container_width=True,
        )

    # Separate tabs for Verified vs. Exploratory matches
    tab_ver, tab_exp = st.tabs([
        f"Verified Comparables ({len(verified)} shown)",
        f"Exploratory Matches ({len(exploratory)} shown)",
    ])

    with tab_ver:
        st.caption("Listings matching core observable attributes (make, model, fuel, transmission, year window).")
        if view_mode == "Vehicle Cards":
            render_comparable_vehicle_cards(verified, currency=currency)
        else:
            render_comparables_table(verified, currency=currency)

    with tab_exp:
        st.caption("Relaxed-criteria listings (adjacent trims, years, or cross-brand peers) shown separately from verified benchmarks.")
        if view_mode == "Vehicle Cards":
            render_comparable_vehicle_cards(exploratory, currency=currency)
        else:
            render_comparables_table(exploratory, currency=currency)
