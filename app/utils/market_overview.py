"""Cached, data-backed summaries for the market overview dashboard."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st
import numpy as np

DATA_PATH = Path(__file__).resolve().parents[2] / "data" / "processed" / "similarity_pool.parquet"
PRICE_MIN_EUR = 500
PRICE_MAX_EUR = 300_000


@st.cache_data(show_spinner="Loading the listing market…")
def load_market_overview() -> dict[str, object]:
    """Load only fields needed for truthful market distribution charts."""
    columns = ["make_clean", "reg_year", "vehicle_age", "mileage_km", "fuel_std", "transmission_std", "price_eur"]
    frame = pd.read_parquet(DATA_PATH, columns=columns)
    frame["price_eur"] = pd.to_numeric(frame["price_eur"], errors="coerce")
    pool_count = len(frame)
    price_recorded_count = int(frame["price_eur"].notna().sum())
    coverage = {
        "Manufacturer recorded": int(frame["make_clean"].notna().sum()),
        "Registration year recorded": int(pd.to_numeric(frame["reg_year"], errors="coerce").notna().sum()),
        "Mileage recorded": int(pd.to_numeric(frame["mileage_km"], errors="coerce").notna().sum()),
        "Fuel recorded": int(frame["fuel_std"].notna().sum()),
        "Transmission recorded": int(frame["transmission_std"].notna().sum()),
        "Asking price recorded": price_recorded_count,
    }
    valid = frame["price_eur"].between(PRICE_MIN_EUR, PRICE_MAX_EUR)
    priced = frame.loc[valid].copy()
    priced["mileage_km"] = pd.to_numeric(priced["mileage_km"], errors="coerce")
    priced["vehicle_age"] = pd.to_numeric(priced["vehicle_age"], errors="coerce")
    histogram_values = priced.loc[priced["price_eur"] <= 100_000, "price_eur"].to_numpy(dtype=float)
    hist_counts, hist_edges = np.histogram(histogram_values, bins=55, range=(0, 100_000))
    price_bins = pd.DataFrame({
        "price_midpoint_eur": (hist_edges[:-1] + hist_edges[1:]) / 2,
        "listings": hist_counts,
    })

    manufacturers = (
        priced.dropna(subset=["make_clean"])
        .groupby("make_clean", observed=True)["price_eur"]
        .agg(median="median", listings="size")
        .query("listings >= 100")
        .sort_values("listings", ascending=False)
        .head(14)
        .sort_values("median")
        .reset_index()
    )
    # Keep the plotted population inside the displayed axes, then sample reproducibly.
    scatter_pool = priced.loc[
        priced["mileage_km"].between(0, 350_000) & priced["price_eur"].between(PRICE_MIN_EUR, 100_000)
    ]
    scatter = scatter_pool.sample(n=min(2500, len(scatter_pool)), random_state=37)
    fuels = (
        priced["fuel_std"].fillna("Not recorded").replace("", "Not recorded")
        .value_counts().head(8).rename_axis("fuel").reset_index(name="listings")
    )
    transmissions = (
        priced["transmission_std"].fillna("Not recorded").replace("", "Not recorded")
        .value_counts().rename_axis("transmission").reset_index(name="listings")
    )
    return {
        "price_bins": price_bins,
        "scatter": scatter,
        "manufacturers": manufacturers,
        "fuels": fuels,
        "transmissions": transmissions,
        "listing_count": len(priced),
        "pool_count": pool_count,
        "price_recorded_count": price_recorded_count,
        "feature_coverage": coverage,
        "price_median": float(priced["price_eur"].median()),
        "price_p25": float(priced["price_eur"].quantile(.25)),
        "price_p75": float(priced["price_eur"].quantile(.75)),
    }
