"""Page 1 — Live session dashboard."""

from __future__ import annotations

import streamlit as st
import plotly.express as px

from app.components.data_tables import render_analyses_action_table
from app.components.metric_cards import render_kpi_card, render_section_header
from app.components.workflow_navigation import render_workflow_strip
from app.utils.backend import get_live_analyses, summarize_live_analysis
from app.utils.formatting import format_currency, format_delta_currency, format_status_label
from app.utils.navigation import navigate_to, open_analysis
from app.utils.market_overview import load_market_overview
from app.utils.vehicle_catalog import display_make, display_model


def render() -> None:
    """Show live session workspace overview and recent evaluations."""
    records = get_live_analyses(st.session_state)

    st.markdown(
        """
        <div class="cw-hero">
            <div style="font-size:0.74rem;font-weight:700;letter-spacing:0.06em;text-transform:uppercase;color:#0D9488;margin-bottom:0.32rem;">
                Used-Car Decision Support
            </div>
            <h2 style="font-size:1.65rem;font-weight:700;color:#14263D;margin:0 0 0.4rem 0;line-height:1.2;">
                Evaluate any listing before you negotiate.
            </h2>
            <p style="font-size:0.95rem;color:#475569;margin:0;max-width:740px;line-height:1.5;">
                Compare a seller's asking price against advertised-price estimates, verified comparable listings,
                market patterns, and conditional future-value scenarios—with transparent uncertainty bounds.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    cta1, cta2, cta3 = st.columns([1.2, 1.55, 1.45])
    with cta1:
        if st.button("Analyze a vehicle", key="dash_analyze_btn", type="primary", use_container_width=True):
            navigate_to("new_analysis")
    with cta2:
        if st.button("Explore Market Associations", key="dash_market_associations", type="secondary", use_container_width=True):
            navigate_to("market_associations")
    with cta3:
        if records:
            if st.button("Open latest analysis", key="dash_latest_btn", type="secondary", use_container_width=True):
                open_analysis(records[0]["id"], "analysis_overview")
        else:
            if st.button("View session history", key="dash_hist_btn", type="secondary", use_container_width=True):
                navigate_to("analysis_history")

    if not records:
        with st.container(border=True):
            render_section_header(
                "How the evaluation works",
                "Enter a listing once. The price estimate appears first while supporting analyses finish in the background.",
            )
            render_workflow_strip(show_descriptions=True, key_prefix="dash_wf_guide", include_overview=False)
            st.info(
                "No vehicles have been evaluated in this browser session yet. "
                "Have the make, model, registration year, mileage, fuel, transmission, power (hp), and EUR asking price ready, then click **Analyze a vehicle**."
            )

    _render_market_overview()
    if not records:
        return

    latest = records[0]
    latest_sum = summarize_live_analysis(latest)
    latest_v = latest.get("display_vehicle") or {}
    latest_name = " ".join(
        str(x) for x in (
            latest_v.get("year"),
            display_make(latest_v.get("make", "")) if latest_v.get("make") else "",
            display_model(latest_v.get("model", "")) if latest_v.get("model") else "",
        ) if x
    )
    below_count = sum(summarize_live_analysis(r)["deal_status"] == "underpriced" for r in records)

    k1, k2, k3 = st.columns(3)
    with k1:
        render_kpi_card(
            "Session Evaluations",
            str(len(records)),
            "Saved analyses in this browser session",
            accent=True,
        )
    with k2:
        est_str = format_currency(latest_sum["point_prediction_eur"], "EUR") if latest_sum["point_prediction_eur"] is not None else "Unavailable"
        delta_str = (
            format_delta_currency(latest_sum["asking_price_eur"], latest_sum["point_prediction_eur"], "EUR")
            if latest_sum["asking_price_eur"] is not None and latest_sum["point_prediction_eur"] is not None
            else "—"
        )
        render_kpi_card(
            "Latest Vehicle",
            latest_name or "Selected analysis",
            f"Est. {est_str} · Ask diff {delta_str}",
            badge=format_status_label(latest_sum["deal_status"]),
        )
    with k3:
        render_kpi_card(
            "Below Market Range",
            str(below_count),
            f"Out of {len(records)} evaluated listing(s)",
        )

    with st.container(border=True):
        top_left, top_right = st.columns([3.5, 1.0], vertical_alignment="center")
        with top_left:
            render_section_header("Recent Evaluations", "Open an evaluation to review its available results and processing state.")
        with top_right:
            if st.button("View all", key="dash_view_all", type="secondary", use_container_width=True):
                navigate_to("analysis_history")

        render_analyses_action_table(
            records[:6],
            on_open=lambda analysis_id: open_analysis(analysis_id, "analysis_overview"),
            key_prefix="dash_live",
        )


def _render_market_overview() -> None:
    """Show descriptive statistics from the real, saved listing pool."""
    try:
        market = load_market_overview()
    except Exception:
        st.warning("Market overview is unavailable because the saved listing dataset could not be loaded.")
        return

    count = int(market["listing_count"])
    st.markdown('<div class="cw-market-kicker">LISTING MARKET · DATASET SNAPSHOT</div>', unsafe_allow_html=True)
    render_section_header(
        "Market overview",
        f"Observed advertised listings with recorded prices from €500 to €300,000 · {count:,} listings. Descriptive snapshot; this is not a live feed.",
    )
    k1, k2, k3 = st.columns(3)
    k1.metric("Median asking price", f"€{market['price_median']:,.0f}")
    k2.metric("Middle half of listings", f"€{market['price_p25']:,.0f} – €{market['price_p75']:,.0f}")
    k3.metric("Listings in this view", f"{count:,}")

    dist_col, fuel_col = st.columns([1.5, 1])
    with dist_col:
        with st.container(border=True):
            render_section_header("Asking-price distribution", "The shape shows where listings cluster; the horizontal axis is capped at €100,000 for readability.")
            fig = px.bar(
                market["price_bins"], x="price_midpoint_eur", y="listings",
                color_discrete_sequence=["#147D78"],
                labels={"price_midpoint_eur": "Advertised price (€)", "listings": "Listings"},
            )
            fig.update_layout(showlegend=False, bargap=.08, xaxis_title="Advertised price (€)", yaxis_title="Listings")
            st.plotly_chart(_style_market_figure(fig), use_container_width=True, config={"displayModeBar": False})
    with fuel_col:
        with st.container(border=True):
            render_section_header("Powertrain mix", "Counts of priced listings by the recorded category.")
            powertrain_view = st.selectbox(
                "Show distribution",
                ["Fuel type", "Transmission"],
                key="dash_market_powertrain",
                label_visibility="collapsed",
            )
            if powertrain_view == "Fuel type":
                fig = px.bar(market["fuels"].sort_values("listings"), x="listings", y="fuel", orientation="h",
                             color_discrete_sequence=["#203A56"], labels={"fuel": "Recorded fuel", "listings": "Listings"})
                fig.update_layout(showlegend=False, yaxis_title="", xaxis_title="Listings")
                st.plotly_chart(_style_market_figure(fig), use_container_width=True, config={"displayModeBar": False})
            else:
                fig = px.bar(market["transmissions"].sort_values("listings"), x="listings", y="transmission", orientation="h",
                             color_discrete_sequence=["#203A56"], labels={"transmission": "Recorded transmission", "listings": "Listings"})
                fig.update_layout(showlegend=False, yaxis_title="", xaxis_title="Listings")
                st.plotly_chart(_style_market_figure(fig), use_container_width=True, config={"displayModeBar": False})

    by_make, mileage = st.columns(2)
    with by_make:
        with st.container(border=True):
            render_section_header("Manufacturer price position", "Median prices among the 14 most represented manufacturers, each with at least 100 priced listings. Count shown on hover.")
            makes = market["manufacturers"].sort_values("median")
            fig = px.bar(makes, x="median", y="make_clean", orientation="h", color_discrete_sequence=["#147D78"],
                         custom_data=["listings"], labels={"median": "Median asking price (€)", "make_clean": "Manufacturer"})
            fig.update_traces(hovertemplate="%{y}<br>Median: €%{x:,.0f}<br>Priced listings: %{customdata[0]:,}<extra></extra>")
            fig.update_layout(showlegend=False, xaxis_title="Median advertised price (€)", yaxis_title="")
            st.plotly_chart(_style_market_figure(fig), use_container_width=True, config={"displayModeBar": False})
    with mileage:
        with st.container(border=True):
            render_section_header("Mileage and asking price", "Fixed sample of listings priced up to €100,000 and mileage up to 350,000 km. The relationship is descriptive and does not control for vehicle differences.")
            fig = px.scatter(market["scatter"], x="mileage_km", y="price_eur", opacity=.32,
                             color_discrete_sequence=["#147D78"], labels={"mileage_km": "Mileage (km)", "price_eur": "Advertised price (€)"})
            fig.update_xaxes(range=[0, 350_000])
            fig.update_yaxes(range=[0, 100_000])
            fig.update_layout(showlegend=False, xaxis_title="Mileage (km)", yaxis_title="Advertised price (€)")
            st.plotly_chart(_style_market_figure(fig), use_container_width=True, config={"displayModeBar": False})


def _style_market_figure(fig):
    """Apply the shared light chart treatment to Plotly Express figures."""
    fig.update_layout(
        font={"family": "Inter, Segoe UI, Arial, sans-serif", "color": "#172B4D"},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )
    fig.update_xaxes(showgrid=True, gridcolor="#EEF2F6", zeroline=False)
    fig.update_yaxes(showgrid=False, zeroline=False)
    return fig
