"""Page 7 — Conditional future advertised-price projections."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app.components.charts import build_depreciation_forecast_chart
from app.components.metric_cards import render_kpi_card, render_section_header
from app.utils.backend import get_active_live_analysis, get_carwise_service, render_module_state_notice
from app.utils.constants import COLORS, REASON_LABELS
from app.utils.formatting import format_currency, format_delta_currency, format_status_label
from app.utils.navigation import navigate_to


def render() -> None:
    record = get_active_live_analysis(st.session_state)
    if record is None:
        st.info("Price Scenarios are calculated for a selected vehicle analysis. Start a new analysis or reopen one from this browser session.")
        c1, c2 = st.columns(2)
        with c1:
            if st.button("New Vehicle Analysis", key="scenarios_start", type="primary", use_container_width=True):
                navigate_to("new_analysis")
        with c2:
            if st.button("Open Session History", key="scenarios_history", use_container_width=True):
                navigate_to("analysis_history")
        return
    if render_module_state_notice(record, "depreciation_forecast"):
        return

    result = record.get("backend_result", {})
    regression = result.get("regression_result", {}) if isinstance(result, dict) else {}
    current = regression.get("point_prediction_eur")
    feature_map = record.get("vehicle_features", {})
    dep = result.get("depreciation_result", {}) if isinstance(result, dict) else {}
    assumptions = dep.get("assumptions", {}) if isinstance(dep, dict) else {}
    default_km = assumptions.get("annual_mileage_km", 15000)
    try:
        default_km = int(default_km)
    except (TypeError, ValueError):
        default_km = 15000

    with st.container(border=True):
        render_section_header(
            "Scenario Assumptions",
            "Choose annual mileage and a projection horizon. Outputs are conditional advertised-price scenarios, not guaranteed future resale prices.",
        )
        c1, c2 = st.columns(2)
        with c1:
            km = st.number_input(
                "Annual mileage assumption (km/year)",
                min_value=0,
                max_value=100000,
                value=max(0, min(default_km, 100000)),
                step=1000,
                help="Projected kilometres added per year of ownership.",
                key=f"live_m4_km_{record['id']}",
            )
        with c2:
            horizon = st.slider(
                "Projection horizon (years)",
                1,
                5,
                5,
                help="Number of years forward to project conditional advertised price.",
                key=f"live_m4_horizon_{record['id']}",
            )

    try:
        service = get_carwise_service()
        forecast = service.depreciation_forecasting_service.forecast(
            feature_map,
            current_estimated_price_eur=current,
            annual_mileage_km=float(km),
            horizons=tuple(range(1, horizon + 1)),
        )
    except Exception:
        st.error("A Price Scenario could not be produced for these details. Review the assumptions and try again.")
        return

    status = str(forecast.get("status", "unavailable"))
    forecasts = forecast.get("forecasts", [])
    rows = [row for row in forecasts if isinstance(row, dict)]
    supported_rows = [
        row for row in rows
        if row.get("status") == "estimated" and row.get("estimated_future_advertised_price_eur") is not None
    ]

    # Headline KPI summary
    last_supported = supported_rows[-1] if supported_rows else None
    final_price = last_supported.get("estimated_future_advertised_price_eur") if last_supported else None
    final_yr = last_supported.get("forecast_horizon_years") if last_supported else horizon
    retained_pct = last_supported.get("value_retained_pct") if last_supported else None

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card(
            "Today's Estimate (Yr 0)",
            format_currency(current, "EUR") if current is not None else "Unavailable",
            "Typical price today",
            accent=True,
        )
    with k2:
        render_kpi_card(
            f"Year {final_yr} Projection",
            format_currency(final_price, "EUR") if final_price is not None else "Outside support",
            f"At {int(km):,} km/yr assumption",
        )
    with k3:
        change_txt = (
            format_delta_currency(final_price, current, "EUR")
            if final_price is not None and current is not None
            else "Unavailable"
        )
        ret_sub = f"{float(retained_pct):.1f}% of today's estimate retained" if retained_pct is not None else "Requires supported horizon"
        render_kpi_card("Projected Change", change_txt, ret_sub)
    with k4:
        render_kpi_card(
            "Support Status",
            format_status_label(status),
            "Dataset age & mileage support check",
            badge=format_status_label(status),
        )

    # Chart comparing user's scenario with the saved 15,000 km/yr baseline (no extra service calls)
    if current is not None and supported_rows:
        user_prices = [
            row.get("estimated_future_advertised_price_eur") if row.get("status") == "estimated" else None
            for row in rows
        ]
        series = [{
            "label": f"Your assumption ({int(km):,} km/yr)",
            "prices": user_prices,
            "color": COLORS["teal"],
            "width": 3.0,
            "dash": "solid",
            "marker_size": 8,
            "symbol": "diamond",
        }]

        baseline_rows = [
            r for r in (dep.get("forecasts") or [])
            if isinstance(r, dict) and int(r.get("forecast_horizon_years", 0)) <= horizon
        ]
        if baseline_rows and int(km) != default_km:
            baseline_prices = [
                r.get("estimated_future_advertised_price_eur") if r.get("status") == "estimated" else None
                for r in sorted(baseline_rows, key=lambda x: int(x.get("forecast_horizon_years", 0)))
            ]
            if any(p is not None for p in baseline_prices):
                series.append({
                    "label": f"Typical baseline ({default_km:,} km/yr)",
                    "prices": baseline_prices,
                    "color": COLORS["primary_navy"],
                    "width": 2.2,
                    "dash": "dash",
                    "marker_size": 6,
                    "symbol": "circle",
                })

        with st.container(border=True):
            render_section_header(
                "Conditional Advertised-Price Scenarios",
                "How estimated listing prices vary under your selected age and mileage assumptions.",
            )
            fig = build_depreciation_forecast_chart(
                current_price=float(current),
                scenario_series=series,
                horizon_years=horizon,
                currency="EUR",
            )
            st.plotly_chart(fig, use_container_width=True)

    # Year-by-year table
    with st.container(border=True):
        render_section_header(
            "Year-by-Year Scenario Breakdown",
            "Horizons that exceed observed dataset age or mileage bounds are marked outside dataset support.",
        )
        if rows:
            display_rows = []
            for row in rows:
                est_p = row.get("estimated_future_advertised_price_eur")
                chg = row.get("estimated_value_change_eur")
                ret = row.get("value_retained_pct")
                reasons = row.get("unsupported_reasons") or []
                reason_txt = (
                    "; ".join(REASON_LABELS.get(str(r), str(r).replace("_", " ").capitalize()) for r in reasons)
                    if reasons
                    else "—"
                )
                display_rows.append({
                    "Horizon": f"Year {row.get('forecast_horizon_years', '—')}",
                    "Vehicle age": f"{int(row['projected_vehicle_age_years'])} yr" if row.get("projected_vehicle_age_years") is not None else "—",
                    "Projected mileage": f"{int(round(float(row['projected_mileage_km']))):,} km" if row.get("projected_mileage_km") is not None else "—",
                    "Status": format_status_label(row.get("status")),
                    "Estimated price": format_currency(est_p, "EUR") if est_p is not None else "Unavailable",
                    "Change vs. today": format_currency(chg, "EUR") if chg is not None else "Unavailable",
                    "% retained": f"{float(ret):.1f}%" if ret is not None else "—",
                    "Support notes": reason_txt,
                })
            st.dataframe(pd.DataFrame(display_rows), use_container_width=True, hide_index=True)
        else:
            st.info("The service returned no projection rows for these parameters.")

    # Dataset support & methodological limits
    support_info = (forecast.get("assumptions") or {}).get("age_and_mileage_support") or {}
    with st.expander("Methodological boundaries & dataset support limits", expanded=(status != "available")):
        age_sup = support_info.get("vehicle_age_years")
        km_sup = support_info.get("mileage_km")
        if isinstance(age_sup, dict) and isinstance(km_sup, dict):
            st.markdown(
                f"- **Observed age support:** {age_sup.get('lower', 0):.0f} – {age_sup.get('upper', 0):.0f} years ({age_sup.get('source', 'reference pool')})\n"
                f"- **Observed mileage support:** {km_sup.get('lower', 0):,.0f} – {km_sup.get('upper', 0):,.0f} km ({km_sup.get('source', 'reference pool')})"
            )
        for limitation in forecast.get("limitations", []):
            st.markdown(f"- {limitation}")
