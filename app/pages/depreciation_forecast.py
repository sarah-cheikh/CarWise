"""Page 7 — Conditional Advertised-Price Scenarios (Module 4)."""

from __future__ import annotations

import html
import pandas as pd
import streamlit as st

from app.components.charts import build_depreciation_forecast_chart
from app.components.metric_cards import render_kpi_card, render_section_header
from app.components.status_badges import render_demo_banner
from app.components.workflow_navigation import render_workflow_strip
from app.data.mock_data import compute_custom_mileage_projection
from app.utils.formatting import format_currency
from app.utils.navigation import get_active_analysis


def render() -> None:
    """Render Module 4 — conditional cross-sectional advertised-price scenarios."""
    analysis = get_active_analysis()
    v = analysis["vehicle"]
    dep = analysis["depreciation"]
    currency = v.get("currency", "EUR")
    ref_price = dep["current_reference_price"]
    scenarios = dep["scenarios"]
    years = dep["years"]

    render_demo_banner(
        "Demo only — conditional cross-sectional advertised-price scenarios based on age and annual mileage. "
        "They are not observed depreciation for this vehicle or validated future-price forecasts."
    )
    render_workflow_strip(show_descriptions=False, key_prefix="m4_wf")
    st.markdown("<div style='height:0.35rem;'></div>", unsafe_allow_html=True)

    # Interactive scenario + annual mileage assumption controls
    with st.container(border=True):
        render_section_header(
            "Conditional Cross-Sectional Advertised-Price Scenarios",
            "Select a benchmark mileage scenario and test your own annual driving assumption.",
        )
        c1, c2 = st.columns([1.3, 1.3], vertical_alignment="center")
        scenario_names = list(scenarios.keys())
        default_scen = st.session_state.get("cw_selected_scenario", scenario_names[1])
        if default_scen not in scenario_names:
            default_scen = scenario_names[1]

        with c1:
            selected_scenario = st.selectbox(
                "Primary benchmark scenario",
                options=scenario_names,
                index=scenario_names.index(default_scen),
                key="dep_scenario_select",
            )
            st.session_state["cw_selected_scenario"] = selected_scenario

        with c2:
            custom_km = st.slider(
                "Annual mileage assumption (km/year)",
                min_value=5000,
                max_value=35000,
                value=int(st.session_state.get("cw_mileage_assumption", 15000)),
                step=1000,
                key="dep_mileage_slider",
            )
            st.session_state["cw_mileage_assumption"] = custom_km

    active_prices = scenarios[selected_scenario]["prices"]
    custom_prices = compute_custom_mileage_projection(ref_price, custom_km)

    # Year 0 to Year 5 projection KPI cards
    st.markdown(
        f'<div style="font-size:0.86rem;font-weight:600;color:#14263D;margin:0.35rem 0 0.45rem 0;">'
        f'Selected Scenario Milestones — {html.escape(selected_scenario)}</div>',
        unsafe_allow_html=True,
    )
    cols = st.columns(6)
    labels = ["Reference (Yr 0)", "1-Year", "2-Year", "3-Year", "4-Year", "5-Year"]
    for idx, (col, lbl) in enumerate(zip(cols, labels)):
        val = active_prices[idx]
        pct_change = ((val - ref_price) / ref_price) * 100.0
        sub = "Current reference" if idx == 0 else f"{pct_change:+.1f}% vs. Yr 0"
        with col:
            render_kpi_card(
                lbl,
                format_currency(val, currency),
                sub,
                accent=(idx == 0),
            )

    # Multi-scenario line chart (NO confidence interval!)
    with st.container(border=True):
        st.plotly_chart(
            build_depreciation_forecast_chart(
                years=years,
                scenarios=scenarios,
                selected_scenario=selected_scenario,
                custom_prices=custom_prices,
                custom_km=custom_km,
                currency=currency,
            ),
            use_container_width=True,
        )

    # Scenario comparison table + Prominent Assumptions & Limitations
    tbl_col, note_col = st.columns([1.35, 1.0])
    with tbl_col:
        with st.container(border=True):
            render_section_header(
                "Scenario Comparison Table (Years 0–5)",
                "Illustrative conditional market-price projection across mileage bands",
            )
            rows = []
            for yr_idx, yr in enumerate(years):
                row = {"Horizon": "Today (Yr 0)" if yr == 0 else f"Year {yr}"}
                for name, payload in scenarios.items():
                    short = name.split("(")[0].strip()
                    row[short] = format_currency(payload["prices"][yr_idx], currency)
                row[f"Custom ({custom_km:,} km/yr)"] = format_currency(custom_prices[yr_idx], currency)
                rows.append(row)
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    with note_col:
        with st.container(border=True):
            render_section_header(
                "Assumptions & Methodological Boundaries",
                dep["support_status"],
            )
            for item in dep["assumptions"]:
                st.markdown(f"- {item}")
            st.info(
                "No future confidence interval is shown, and no inflation or macroeconomic market shocks are modelled."
            )
