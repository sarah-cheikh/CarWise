"""Page 6 — Confirmed similar listings and listings with missing details."""

from __future__ import annotations

import math

import pandas as pd
import streamlit as st

from app.components.charts import build_comparables_distribution_chart
from app.components.empty_states import render_vehicle_required
from app.components.metric_cards import render_kpi_card, render_section_header
from app.components.vehicle_card import render_comparable_vehicle_cards
from app.utils.backend import get_active_live_analysis, render_module_state_notice, summarize_live_analysis
from app.utils.constants import REASON_LABELS
from app.utils.formatting import format_currency, format_currency_range, format_status_label
from app.utils.vehicle_catalog import display_make, display_model


def render() -> None:
    record = get_active_live_analysis(st.session_state)
    if record is None:
        render_vehicle_required("Similar Vehicles needs a selected vehicle analysis. Start one or reopen an analysis from Session History.", "similar_vehicles_empty")
        return
    if render_module_state_notice(record, "similar_vehicles"):
        return

    result = record.get("backend_result", {})
    comparison = result.get("comparative_result", {}) if isinstance(result, dict) else {}
    summary = summarize_live_analysis(record)
    verified = _frame(comparison.get("verified_neighbors"))
    exploratory = _frame(comparison.get("exploratory_neighbors"))
    evidence = comparison.get("evidence") if isinstance(comparison.get("evidence"), dict) else {}
    price_evidence = comparison.get("price_evidence") if isinstance(comparison.get("price_evidence"), dict) else {}
    stats = comparison.get("price_stats") if isinstance(comparison.get("price_stats"), dict) else {}
    vehicle = record.get("display_vehicle") or {}

    eligible = comparison.get("price_estimate_eligible") is True
    status_code = comparison.get("status_code", "unavailable")
    ask = summary.get("asking_price_eur")
    est = summary.get("point_prediction_eur")

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card(
            "Confirmed Listings",
            str(len(verified)),
            "All recorded technical specs match",
            badge=format_status_label(status_code),
            accent=True,
        )
    with k2:
        render_kpi_card(
            "Typical Price of Similar Cars",
            format_currency(stats.get("median"), "EUR") if eligible else "Withheld",
            "Confirmed, priced listings only" if eligible else "Withheld unless >= 5 tight verified prices",
        )
    with k3:
        iqr_text = (
            format_currency_range(stats.get("p25"), stats.get("p75"), "EUR")
            if eligible and stats.get("p25") is not None and stats.get("p75") is not None
            else "Withheld"
        )
        render_kpi_card(
            "Typical Range of Similar Cars",
            iqr_text,
            f"Full spread: {format_currency_range(stats.get('min'), stats.get('max'), 'EUR')}" if eligible else "Requires eligible verified sample",
        )
    with k4:
        render_kpi_card(
            "Missing-Detail Listings",
            str(len(exploratory)),
            "Context only; excluded from price stats",
        )

    if price_evidence.get("status") == "insufficient":
        st.info(
            "Cross-list price statistics are withheld because "
            "compatible currency and market provenance have not been verified. Seller country alone "
            "does not establish currency compatibility."
        )

    # Evidence completeness & funnel explanation
    with st.container(border=True):
        render_section_header(
            "Evidence Completeness & Retrieval Diagnostics",
            "How candidates were filtered into confirmed comparables vs. incomplete listings.",
        )
        m_fam = evidence.get("model_family_candidates")
        m_comp = evidence.get("known_compatible_candidates")
        m_ver = evidence.get("verified_candidates")
        m_exp = evidence.get("exploratory_candidates")
        if any(x is not None for x in (m_fam, m_comp, m_ver, m_exp)):
            d1, d2, d3, d4 = st.columns(4)
            d1.metric("Model-family pool", f"{int(m_fam):,}" if m_fam is not None else "—")
            d2.metric("Compatible specs", f"{int(m_comp):,}" if m_comp is not None else "—")
            d3.metric("Confirmed candidates", f"{int(m_ver):,}" if m_ver is not None else "—")
            d4.metric("Missing-detail candidates", f"{int(m_exp):,}" if m_exp is not None else "—")

        missing_tech = evidence.get("query_missing_technical") or []
        if missing_tech:
            st.warning(
                "Input missing technical attribute(s): **"
                + ", ".join(str(x).replace("_", " ") for x in missing_tech)
                + "**. Confirmed comparable matching requires Power (hp), Fuel, Transmission, and Body type."
            )

        reasons = comparison.get("reasons") or ()
        if reasons:
            for r in reasons:
                st.caption("• " + REASON_LABELS.get(str(r), str(r).replace("_", " ").capitalize()))

        rel_iqr = evidence.get("relative_price_iqr")
        med_age_diff = evidence.get("median_abs_age_diff")
        med_km_ratio = evidence.get("median_mileage_ratio")
        diag_parts = []
        if rel_iqr is not None:
            diag_parts.append(f"Relative price IQR: {float(rel_iqr) * 100:.1f}%")
        if med_age_diff is not None:
            diag_parts.append(f"Median age difference: {float(med_age_diff):.1f} yr")
        if med_km_ratio is not None:
            diag_parts.append(f"Median mileage ratio vs. target: {float(med_km_ratio):.2f}×")
        if diag_parts:
            st.caption(" · ".join(diag_parts))

    # Distribution chart when priced rows exist
    has_priced = _has_priced_rows(verified) or _has_priced_rows(exploratory)
    if has_priced:
        with st.container(border=True):
            render_section_header(
                "Comparable Price Spread",
                "Confirmed listings (teal) vs. listings with missing details (amber), plotted against your target ask and estimate.",
            )
            fig = build_comparables_distribution_chart(verified, exploratory, ask, est, currency="EUR")
            st.plotly_chart(fig, use_container_width=True)

    # Filter & view controls
    all_countries = sorted(
        {
            _readable(val)
            for df in (verified, exploratory)
            if not df.empty and "seller_country" in df.columns
            for val in df["seller_country"].dropna().tolist()
            if str(val).strip()
        }
    )
    ctrl1, ctrl2, ctrl3 = st.columns([1.2, 1.3, 1.1], vertical_alignment="center")
    with ctrl1:
        view_mode = st.radio("Layout", ["Vehicle Cards", "Detailed Table"], horizontal=True, key="sim_view_mode")
    with ctrl2:
        sort_by = st.selectbox(
            "Sort listings by",
            ["Closest distance", "Price: low to high", "Price: high to low", "Lowest mileage", "Newest year"],
            key="sim_sort_by",
        )
    with ctrl3:
        country_filter = st.selectbox("Seller country", ["All countries", *all_countries], key="sim_country")

    verified_filtered = _filter_and_sort(verified, sort_by, country_filter)
    exploratory_filtered = _filter_and_sort(exploratory, sort_by, country_filter)

    target_mileage = vehicle.get("mileage_km")
    target_year = vehicle.get("year")

    with st.container(border=True):
        render_section_header(
            f"Confirmed Similar Listings ({len(verified_filtered)})",
            "Every recorded verification attribute matches (power band, fuel, transmission, body type). Condition and trim packages may still differ.",
        )
        if verified_filtered.empty:
            st.info("No confirmed comparable listings match the current criteria.")
        elif view_mode == "Vehicle Cards":
            render_comparable_vehicle_cards(
                verified_filtered,
                tier_label="Confirmed",
                asking_price=ask,
                target_mileage=target_mileage,
                target_year=target_year,
            )
        else:
            st.dataframe(_display_frame(verified_filtered), use_container_width=True, hide_index=True)

    with st.container(border=True):
        render_section_header(
            f"Listings with Missing Details ({len(exploratory_filtered)})",
            "Compatible on known attributes, but missing one or more verification fields. Shown for directional context only—excluded from price statistics.",
        )
        if exploratory_filtered.empty:
            st.info("No listings with missing details match the current criteria.")
        elif view_mode == "Vehicle Cards":
            render_comparable_vehicle_cards(
                exploratory_filtered,
                tier_label="Missing details",
                asking_price=ask,
                target_mileage=target_mileage,
                target_year=target_year,
            )
        else:
            st.dataframe(_display_frame(exploratory_filtered), use_container_width=True, hide_index=True)

    st.caption(
        "Distance measures attribute closeness across age, mileage, power, fuel, transmission, body type, and country (lower = closer; not a match probability). "
        "Coverage shows the percentage of comparison fields recorded on each listing."
    )


def _has_priced_rows(frame: pd.DataFrame) -> bool:
    if frame is None or frame.empty or "price_eur" not in frame.columns:
        return False
    prices = pd.to_numeric(frame["price_eur"], errors="coerce")
    return bool((prices > 0).any())


def _filter_and_sort(frame: pd.DataFrame, sort_by: str, country_filter: str) -> pd.DataFrame:
    if frame is None or frame.empty:
        return pd.DataFrame() if frame is None else frame
    out = frame.copy()
    if country_filter != "All countries" and "seller_country" in out.columns:
        out = out[out["seller_country"].map(_readable) == country_filter]
    if out.empty:
        return out
    if sort_by == "Price: low to high" and "price_eur" in out.columns:
        out = out.assign(_k=pd.to_numeric(out["price_eur"], errors="coerce")).sort_values("_k", ascending=True, na_position="last").drop(columns="_k")
    elif sort_by == "Price: high to low" and "price_eur" in out.columns:
        out = out.assign(_k=pd.to_numeric(out["price_eur"], errors="coerce")).sort_values("_k", ascending=False, na_position="last").drop(columns="_k")
    elif sort_by == "Lowest mileage" and "mileage_km" in out.columns:
        out = out.assign(_k=pd.to_numeric(out["mileage_km"], errors="coerce")).sort_values("_k", ascending=True, na_position="last").drop(columns="_k")
    elif sort_by == "Newest year" and "reg_year" in out.columns:
        out = out.assign(_k=pd.to_numeric(out["reg_year"], errors="coerce")).sort_values("_k", ascending=False, na_position="last").drop(columns="_k")
    elif "distance" in out.columns:
        out = out.assign(_k=pd.to_numeric(out["distance"], errors="coerce")).sort_values("_k", ascending=True, na_position="last").drop(columns="_k")
    return out.reset_index(drop=True)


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
    text = str(value).replace("_", " ").strip()
    return text.upper() if len(text) == 2 else text.title()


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
