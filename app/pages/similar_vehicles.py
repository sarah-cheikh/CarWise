"""Show confirmed listings and listings with missing details for the selected vehicle."""

from __future__ import annotations

import math

import pandas as pd
import streamlit as st

from app.components.metric_cards import render_kpi_card, render_section_header
from app.components.status_badges import render_live_banner
from app.utils.backend import get_active_live_analysis
from app.utils.formatting import format_currency
from app.utils.vehicle_catalog import display_make, display_model


def render() -> None:
    record = get_active_live_analysis(st.session_state)
    if record is None:
        st.info("Select or create a vehicle analysis to view similar listings.")
        return
    result = record.get("backend_result", {})
    comparison = result.get("comparative_result", {}) if isinstance(result, dict) else {}
    verified = _frame(comparison.get("verified_neighbors"))
    exploratory = _frame(comparison.get("exploratory_neighbors"))
    evidence = comparison.get("evidence") if isinstance(comparison.get("evidence"), dict) else {}
    stats = comparison.get("price_stats") if isinstance(comparison.get("price_stats"), dict) else {}

    render_live_banner(
        "Confirmed listings have matching recorded technical details. Listings with unknown details are shown separately and are not used for the comparable-price reference."
    )
    a, b, c = st.columns(3)
    with a:
        render_kpi_card("Confirmed listings", str(len(verified)), "Recorded technical details match")
    with b:
        render_kpi_card("More listings to review", str(len(exploratory)), "One or more details are unknown")
    with c:
        eligible = comparison.get("price_estimate_eligible") is True
        render_kpi_card(
            "Comparable price reference",
            format_currency(stats.get("median"), "EUR") if eligible else "Unavailable",
            "Based on confirmed, priced listings only",
        )

    status = str(comparison.get("status", "unavailable")).replace("_", " ").capitalize()
    st.caption(
        f"Evidence: {status} · {evidence.get('verified_returned', len(verified))} confirmed · "
        f"{evidence.get('exploratory_returned', len(exploratory))} with unknown details"
    )
    if comparison.get("reasons"):
        st.info("Evidence notes: " + "; ".join(map(str, comparison["reasons"])))

    _render_listing_group(
        "Confirmed similar listings",
        "Every recorded technical detail used for verification agrees. This does not confirm condition or that listings are identical.",
        verified,
    )
    _render_listing_group(
        "Listings with missing details",
        "These listings may be useful for context, but at least one technical detail is missing. They do not support the comparable-price reference.",
        exploratory,
    )
    st.caption(
        "Distance describes how close the recorded details are under the comparison method; a lower value means closer. "
        "It is not a match probability. Coverage shows how many comparison details were recorded."
    )


def _render_listing_group(title: str, description: str, frame: pd.DataFrame) -> None:
    with st.container(border=True):
        render_section_header(title, description)
        if frame.empty:
            st.info("No listings are available in this group for the selected vehicle.")
            return
        st.dataframe(_display_frame(frame), use_container_width=True, hide_index=True)


def _display_frame(frame: pd.DataFrame) -> pd.DataFrame:
    columns = (
        ("Vehicle", "version"),
        ("Year", "reg_year"),
        ("Mileage", "mileage_km"),
        ("Power", "power_hp"),
        ("Fuel", "fuel_std"),
        ("Transmission", "transmission_std"),
        ("Body type", "body_type_std"),
        ("Seller country", "seller_country"),
        ("Asking price", "price_eur"),
        ("Distance (lower is closer)", "distance"),
        ("Details recorded", "feature_coverage"),
        ("Technical details recorded", "technical_coverage"),
    )
    available = [(label, key) for label, key in columns if key in frame.columns]
    shown = pd.DataFrame(index=frame.index)
    for label, key in available:
        values = frame[key]
        if key == "version":
            make = frame.get("make_clean", pd.Series("", index=frame.index)).fillna("").astype(str)
            model = frame.get("model_clean", pd.Series("", index=frame.index)).fillna("").astype(str)
            version = values.fillna("").astype(str)
            family = pd.Series(
                [" ".join(part for part in (display_make(m), display_model(md)) if part) for m, md in zip(make, model)],
                index=frame.index,
            ).str.strip()
            shown[label] = [f"{family.loc[i]} · {version.loc[i]}" if version.loc[i] else family.loc[i] for i in frame.index]
        elif key == "mileage_km":
            shown[label] = values.map(lambda value: f"{float(value):,.0f} km" if _finite(value) else "Not provided")
        elif key == "power_hp":
            shown[label] = values.map(lambda value: f"{float(value):,.0f} hp" if _finite(value) and float(value) > 0 else "Not available")
        elif key == "price_eur":
            shown[label] = values.map(lambda value: format_currency(value, "EUR") if _finite(value) and float(value) > 0 else "Not provided")
        elif key in {"feature_coverage", "technical_coverage"}:
            shown[label] = values.map(lambda value: f"{float(value) * 100:.0f}%" if _finite(value) else "Not available")
        elif key == "distance":
            shown[label] = values.map(lambda value: f"{float(value):.3f}" if _finite(value) else "Not available")
        elif key in {"fuel_std", "transmission_std", "body_type_std"}:
            shown[label] = values.map(lambda value: _readable(value))
        elif key == "reg_year":
            shown[label] = values.map(lambda value: str(int(value)) if _finite(value) and float(value) > 0 else "Not available")
        else:
            shown[label] = values.map(_readable)
    return shown.reset_index(drop=True)


def _readable(value) -> str:
    if value is None or pd.isna(value) or not str(value).strip():
        return "Not provided"
    return str(value).replace("_", " ").strip().title()


def _finite(value) -> bool:
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError, OverflowError):
        return False


def _frame(value) -> pd.DataFrame:
    if isinstance(value, pd.DataFrame):
        return value.copy()
    if isinstance(value, (list, tuple)):
        return pd.DataFrame(value)
    return pd.DataFrame()
