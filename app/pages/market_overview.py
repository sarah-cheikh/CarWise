"""Dataset-level description of the processed listing pool used by CareWise."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from app.components.metric_cards import render_section_header
from app.utils.market_overview import load_market_overview


def _style_figure(fig):
    fig.update_layout(
        font={"family": "Inter, Segoe UI, Arial, sans-serif", "color": "#172B4D"},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin={"l": 20, "r": 16, "t": 18, "b": 34},
    )
    fig.update_xaxes(showgrid=True, gridcolor="#E9EEF3", zeroline=False)
    fig.update_yaxes(showgrid=False, zeroline=False)
    return fig


def render() -> None:
    st.markdown(
        '<div class="cw-info-panel">The charts below summarize the processed <code>similarity_pool.parquet</code> '
        'used by CareWise for comparable retrieval and as an age/mileage reference for Price Scenarios. Repository data notes trace this pool to the D2 European Used Cars 100k Sample source; the local processed pool can contain a different number of records than the source title suggests. '
        'It is a saved listing pool, not a live marketplace feed. Prices are advertised EUR asking prices.</div>',
        unsafe_allow_html=True,
    )
    try:
        market = load_market_overview()
    except Exception:
        st.error("Market Overview is unavailable because the processed listing pool could not be loaded.")
        return

    k1, k2, k3 = st.columns(3)
    k1.metric("Records in processed pool", f"{market['pool_count']:,}")
    k2.metric("Records with recorded price", f"{market['price_recorded_count']:,}")
    k3.metric("Records in displayed price range", f"{market['listing_count']:,}", "€500–€300,000")

    with st.container(border=True):
        render_section_header("Asking-price distribution", "Counts of records priced from €500 to €300,000; the chart axis is capped at €100,000 for readability.")
        st.metric("Median asking price", f"€{market['price_median']:,.0f}", help="Calculated among records in the displayed €500–€300,000 price range.")
        st.metric("Middle half of asking prices", f"€{market['price_p25']:,.0f}–€{market['price_p75']:,.0f}", help="25th to 75th percentile among records in the displayed price range.")
        fig = px.bar(
            market["price_bins"], x="price_midpoint_eur", y="listings",
            color_discrete_sequence=["#147D78"],
            labels={"price_midpoint_eur": "Advertised price (€)", "listings": "Listings"},
        )
        fig.update_layout(showlegend=False, bargap=0.08, xaxis_title="Advertised price (€)", yaxis_title="Listings")
        fig.update_xaxes(tickprefix="€", tickformat=",.0f")
        st.plotly_chart(_style_figure(fig), use_container_width=True, config={"displayModeBar": False})

    powertrain_col, make_col = st.columns([1, 1.35])
    with powertrain_col:
        with st.container(border=True):
            render_section_header("Market composition", "Counts among records in the displayed price range.")
            dimension = st.selectbox("Composition", ["Fuel type", "Transmission"], key="market_overview_composition")
            if dimension == "Fuel type":
                frame = market["fuels"].sort_values("listings")
                category = "fuel"
            else:
                frame = market["transmissions"].sort_values("listings")
                category = "transmission"
            fig = px.bar(
                frame, x="listings", y=category, orientation="h",
                color_discrete_sequence=["#203A56"], labels={category: dimension, "listings": "Listings"},
            )
            fig.update_layout(showlegend=False, xaxis_title="Listings", yaxis_title="")
            st.plotly_chart(_style_figure(fig), use_container_width=True, config={"displayModeBar": False})

    with make_col:
        with st.container(border=True):
            render_section_header("Manufacturer price position", "Median advertised prices for the 14 most represented manufacturers, with at least 100 priced records each. Hover for counts.")
            makes = market["manufacturers"].sort_values("median")
            fig = px.bar(
                makes, x="median", y="make_clean", orientation="h", custom_data=["listings"],
                color_discrete_sequence=["#147D78"],
                labels={"median": "Median asking price (€)", "make_clean": "Manufacturer"},
            )
            fig.update_traces(hovertemplate="%{y}<br>Median: €%{x:,.0f}<br>Priced records: %{customdata[0]:,}<extra></extra>")
            fig.update_layout(showlegend=False, xaxis_title="Median advertised price (€)", yaxis_title="")
            fig.update_xaxes(tickprefix="€", tickformat=",.0f")
            st.plotly_chart(_style_figure(fig), use_container_width=True, config={"displayModeBar": False})

    with st.container(border=True):
        render_section_header("Mileage and asking price", "A reproducible sample of up to 2,500 records priced at €500–€100,000 and with mileage up to 350,000 km. This is descriptive and does not adjust for vehicle differences.")
        fig = px.scatter(
            market["scatter"], x="mileage_km", y="price_eur", opacity=0.32,
            color_discrete_sequence=["#147D78"],
            labels={"mileage_km": "Mileage (km)", "price_eur": "Advertised price (€)"},
        )
        fig.update_xaxes(range=[0, 350_000], tickformat=",.0f")
        fig.update_yaxes(range=[0, 100_000], tickprefix="€", tickformat=",.0f")
        fig.update_layout(showlegend=False)
        st.plotly_chart(_style_figure(fig), use_container_width=True, config={"displayModeBar": False})

    with st.expander("Data coverage and interpretation", expanded=False):
        coverage = pd.DataFrame([
            {"Attribute": field, "Records with a value": f"{int(count):,}", "Coverage": f"{int(count) / int(market['pool_count']) * 100:.1f}%"}
            for field, count in market["feature_coverage"].items()
        ])
        st.dataframe(coverage, use_container_width=True, hide_index=True)
        st.markdown(
            "- The runtime artifact is the processed listing pool used by CareWise's comparable and scenario services. "
            "Its row count is not a count of unique physical cars.\n"
            "- Prices are seller asking prices; completed transaction prices are not present in this analysis.\n"
            "- Registration year is a vehicle attribute, not a listing capture date. The application page does not establish a listing-time coverage window.\n"
            "- Trim, vehicle condition and other value drivers are incomplete or unavailable in the serving pool.\n"
            "- This page reports the application's processed pool; it does not claim to represent every European used-car listing."
        )
