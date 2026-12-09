"""Live conditional advertised-price projections from Module 4."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app.components.metric_cards import render_section_header
from app.components.status_badges import render_live_banner
from app.components.workflow_navigation import render_workflow_strip
from app.utils.backend import get_active_live_analysis, get_carwise_service
from app.utils.formatting import format_currency


def render() -> None:
    record = get_active_live_analysis(st.session_state)
    if record is None:
        st.info("Select or create a live vehicle analysis to view conditional price scenarios.")
        return
    result = record.get("backend_result", {})
    regression = result.get("regression_result", {})
    current = regression.get("point_prediction_eur")
    feature_map = record.get("vehicle_features", {})
    dep = result.get("depreciation_result", {})
    assumptions = dep.get("assumptions", {}) if isinstance(dep, dict) else {}
    default_km = assumptions.get("annual_mileage_km", 15000)
    try:
        default_km = int(default_km)
    except (TypeError, ValueError):
        default_km = 15000

    render_live_banner("These are conditional cross-sectional advertised-price projections under stated age and mileage assumptions, not observed depreciation or guaranteed resale values.")
    render_workflow_strip(show_descriptions=False, key_prefix="live_m4")
    st.metric("Current Module 1 estimate", format_currency(current, "EUR") if current is not None else "Unavailable")
    with st.container(border=True):
        render_section_header("Projection assumptions", "The saved finder/model service is reused; vehicle analysis and retrieval are not rerun.")
        km = st.number_input("Annual mileage assumption (km/year)", min_value=0, max_value=100000, value=max(0, min(default_km, 100000)), step=1000, key=f"live_m4_km_{record['id']}")
        horizon = st.slider("Projection horizon (years)", 1, 5, 5, key=f"live_m4_horizon_{record['id']}")
    try:
        service = get_carwise_service()
        forecast = service.depreciation_forecasting_service.forecast(
            feature_map, current_estimated_price_eur=current,
            annual_mileage_km=float(km), horizons=tuple(range(1, horizon + 1)),
        )
    except Exception as exc:
        st.error(f"The conditional projection could not be produced: {exc}")
        return
    st.caption(f"Status: {str(forecast.get('status', 'unavailable')).replace('_', ' ')}")
    forecasts = forecast.get("forecasts", [])
    rows = [row for row in forecasts if isinstance(row, dict)]
    if rows:
        frame = pd.DataFrame(rows)
        frame = frame.rename(columns={"forecast_horizon_years":"Year", "projected_vehicle_age_years":"Projected age", "projected_mileage_km":"Projected mileage (km)", "status":"Evidence status", "estimated_future_advertised_price_eur":"Estimated advertised price (EUR)", "estimated_value_change_eur":"Change vs current estimate (EUR)"})
        cols = [col for col in ("Year", "Projected age", "Projected mileage (km)", "Evidence status", "Estimated advertised price (EUR)", "Change vs current estimate (EUR)", "unsupported_reasons") if col in frame]
        st.dataframe(frame[cols], use_container_width=True, hide_index=True)
    else:
        st.info("The service returned no supported projection rows.")
    for limitation in forecast.get("limitations", []):
        st.caption("• " + str(limitation))
