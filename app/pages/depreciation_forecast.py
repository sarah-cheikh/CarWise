"""Conditional future advertised-price projections."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app.components.metric_cards import render_section_header
from app.components.status_badges import render_live_banner
from app.utils.backend import get_active_live_analysis, get_carwise_service
from app.utils.formatting import format_currency


def render() -> None:
    record = get_active_live_analysis(st.session_state)
    if record is None:
        st.info("Select or create a vehicle analysis to view future-value scenarios.")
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

    render_live_banner("These projections use the age and annual mileage assumptions below. They are not guaranteed resale prices or observed changes in this car's value.")
    st.metric("Current estimated price", format_currency(current, "EUR") if current is not None else "Unavailable")
    with st.container(border=True):
        render_section_header("Your assumptions", "Change the yearly mileage and projection period to explore a different scenario.")
        km = st.number_input("Annual mileage assumption (km/year)", min_value=0, max_value=100000, value=max(0, min(default_km, 100000)), step=1000, key=f"live_m4_km_{record['id']}")
        horizon = st.slider("Projection horizon (years)", 1, 5, 5, key=f"live_m4_horizon_{record['id']}")
    try:
        service = get_carwise_service()
        forecast = service.depreciation_forecasting_service.forecast(
            feature_map, current_estimated_price_eur=current,
            annual_mileage_km=float(km), horizons=tuple(range(1, horizon + 1)),
        )
    except Exception as exc:
        st.error("A future-value scenario could not be produced for these details. Please review the assumptions and try again.")
        return
    st.caption(f"Evidence status: {str(forecast.get('status', 'unavailable')).replace('_', ' ').capitalize()}")
    forecasts = forecast.get("forecasts", [])
    rows = [row for row in forecasts if isinstance(row, dict)]
    if rows:
        frame = pd.DataFrame(rows)
        frame = frame.rename(columns={"forecast_horizon_years":"Years from now", "projected_vehicle_age_years":"Vehicle age", "projected_mileage_km":"Mileage (km)", "status":"Evidence status", "estimated_future_advertised_price_eur":"Estimated advertised price", "estimated_value_change_eur":"Change from today's estimate", "unsupported_reasons":"Why a projection is unavailable"})
        for col in ("Estimated advertised price", "Change from today's estimate"):
            if col in frame:
                frame[col] = frame[col].map(lambda value: format_currency(value, "EUR") if value is not None and pd.notna(value) else "Unavailable")
        if "Why a projection is unavailable" in frame:
            frame["Why a projection is unavailable"] = frame["Why a projection is unavailable"].map(lambda values: "; ".join(map(str, values)) if isinstance(values, (list, tuple)) else (str(values) if values else "—"))
        cols = [col for col in ("Years from now", "Vehicle age", "Mileage (km)", "Evidence status", "Estimated advertised price", "Change from today's estimate", "Why a projection is unavailable") if col in frame]
        st.dataframe(frame[cols], use_container_width=True, hide_index=True)
    else:
        st.info("The service returned no supported projection rows.")
    for limitation in forecast.get("limitations", []):
        st.caption("• " + str(limitation))
