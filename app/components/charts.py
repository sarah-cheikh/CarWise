"""Interactive Plotly charts following the CarWise visual design system."""

from __future__ import annotations

import math
from typing import Any, Optional

import plotly.graph_objects as go

from app.data.mock_data import COLORS
from app.utils.formatting import CURRENCY_SYMBOLS

BASE_LAYOUT: dict[str, Any] = {
    "font": {"family": "Inter, Segoe UI, Arial, sans-serif", "color": COLORS["main_text"], "size": 12},
    "paper_bgcolor": COLORS["white"],
    "plot_bgcolor": COLORS["white"],
    "margin": {"l": 45, "r": 25, "t": 44, "b": 42},
    "hoverlabel": {"bgcolor": COLORS["primary_navy"], "font": {"color": "#FFFFFF", "size": 12}},
}


def _currency_prefix(currency: str) -> str:
    return CURRENCY_SYMBOLS.get(currency.upper(), f"{currency.upper()} ")


def build_price_comparison_chart(
    asking_price: int,
    estimated_price: int,
    interval_low: int,
    interval_high: int,
    comparable_median: Optional[int] = None,
    currency: str = "EUR",
) -> go.Figure:
    """Horizontal range & marker comparison of asking price vs. estimate & prediction interval."""
    sym = _currency_prefix(currency)
    fig = go.Figure()

    # Prediction interval band
    fig.add_trace(
        go.Scatter(
            x=[interval_low, interval_high],
            y=["Market Range", "Market Range"],
            mode="lines+markers",
            line={"color": "#CBD5E1", "width": 14},
            marker={"color": COLORS["secondary_navy"], "size": 10, "symbol": "line-ns-open"},
            name="90% Prediction Interval",
            hovertemplate=f"Interval bound: {sym}%{{x:,.0f}}<extra></extra>",
        )
    )

    if comparable_median is not None:
        fig.add_trace(
            go.Scatter(
                x=[comparable_median],
                y=["Market Range"],
                mode="markers+text",
                marker={"color": COLORS["secondary_navy"], "size": 13, "symbol": "circle"},
                text=[f"Comp. Median<br>{sym}{comparable_median:,.0f}"],
                textposition="bottom center",
                name="Comparable Median",
                hovertemplate=f"Comparable Median: {sym}%{{x:,.0f}}<extra></extra>",
            )
        )

    fig.add_trace(
        go.Scatter(
            x=[estimated_price],
            y=["Market Range"],
            mode="markers+text",
            marker={"color": COLORS["teal"], "size": 15, "symbol": "diamond"},
            text=[f"Estimated Price<br>{sym}{estimated_price:,.0f}"],
            textposition="top center",
            name="Estimated Market Price",
            hovertemplate=f"Estimated Price: {sym}%{{x:,.0f}}<extra></extra>",
        )
    )

    fig.add_trace(
        go.Scatter(
            x=[asking_price],
            y=["Market Range"],
            mode="markers+text",
            marker={"color": COLORS["primary_navy"], "size": 16, "symbol": "star"},
            text=[f"Asking Price<br>{sym}{asking_price:,.0f}"],
            textposition="bottom center" if comparable_median is None else "top center",
            name="Seller Asking Price",
            hovertemplate=f"Seller Asking Price: {sym}%{{x:,.0f}}<extra></extra>",
        )
    )

    pad = max(2500, int((interval_high - interval_low) * 0.14))
    min_x = min(interval_low, asking_price) - pad
    max_x = max(interval_high, asking_price) + pad

    fig.update_layout(
        **BASE_LAYOUT,
        height=230,
        title={"text": "Asking Price vs. Illustrative Estimate & 90% Interval", "font": {"size": 14}},
        xaxis={"range": [min_x, max_x], "tickprefix": sym, "tickformat": ",.0f", "gridcolor": "#F1F5F9"},
        yaxis={"visible": False},
        legend={"orientation": "h", "yanchor": "bottom", "y": -0.28, "xanchor": "center", "x": 0.5},
    )
    return fig


def build_price_distribution_chart(
    segment_prices: list[int],
    asking_price: int,
    estimated_price: int,
    interval_low: int,
    interval_high: int,
    currency: str = "EUR",
) -> go.Figure:
    """Histogram of illustrative segment prices with asking & interval markers."""
    sym = _currency_prefix(currency)
    fig = go.Figure()

    fig.add_vrect(
        x0=interval_low,
        x1=interval_high,
        fillcolor="rgba(20, 184, 166, 0.08)",
        line_width=0,
        annotation_text="90% Prediction Interval",
        annotation_position="top left",
        annotation_font={"size": 11, "color": COLORS["teal_dark"]},
    )

    fig.add_trace(
        go.Histogram(
            x=segment_prices,
            nbinsx=14,
            marker={"color": "#94A3B8", "line": {"color": "#FFFFFF", "width": 1}},
            opacity=0.82,
            name="Illustrative Segment Listings",
            hovertemplate=f"Price bin: {sym}%{{x:,.0f}}<br>Count: %{{y}}<extra></extra>",
        )
    )

    fig.add_vline(
        x=estimated_price,
        line_width=2.5,
        line_color=COLORS["teal"],
        annotation_text=f"Est. {sym}{estimated_price:,.0f}",
        annotation_position="top right",
        annotation_font={"color": COLORS["teal_dark"], "size": 11},
    )
    fig.add_vline(
        x=asking_price,
        line_width=2.5,
        line_dash="dash",
        line_color=COLORS["primary_navy"],
        annotation_text=f"Asking {sym}{asking_price:,.0f}",
        annotation_position="bottom right",
        annotation_font={"color": COLORS["primary_navy"], "size": 11},
    )

    fig.update_layout(
        **BASE_LAYOUT,
        height=320,
        title={"text": "Illustrative Segment Price Distribution", "font": {"size": 14}},
        xaxis={"title": f"Advertised Price ({currency})", "tickprefix": sym, "tickformat": ",.0f", "gridcolor": "#F1F5F9"},
        yaxis={"title": "Mock Listing Count", "gridcolor": "#F1F5F9"},
        showlegend=False,
    )
    return fig


def build_actual_vs_predicted_chart(points: list[dict[str, Any]], currency: str = "EUR") -> go.Figure:
    """Illustrative historical Actual vs. Predicted scatter plot (static mock examples)."""
    sym = _currency_prefix(currency)
    actuals = [p["actual"] for p in points]
    preds = [p["predicted"] for p in points]
    segments = [p["segment"] for p in points]

    min_val = min(min(actuals), min(preds)) * 0.9
    max_val = max(max(actuals), max(preds)) * 1.05

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=[min_val, max_val],
            y=[min_val, max_val],
            mode="lines",
            line={"color": COLORS["teal"], "dash": "dash", "width": 2},
            name="Perfect Alignment (y = x)",
            hoverinfo="skip",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=actuals,
            y=preds,
            mode="markers",
            text=segments,
            marker={"color": COLORS["primary_navy"], "size": 9, "opacity": 0.8, "line": {"color": "#FFFFFF", "width": 1}},
            name="Illustrative Historical Examples",
            hovertemplate=f"%{{text}}<br>Actual: {sym}%{{x:,.0f}}<br>Predicted: {sym}%{{y:,.0f}}<extra></extra>",
        )
    )

    fig.update_layout(
        **BASE_LAYOUT,
        height=330,
        title={"text": "Actual vs. Predicted (Illustrative Historical Examples)", "font": {"size": 14}},
        xaxis={"title": f"Observed Asking Price ({currency})", "tickprefix": sym, "tickformat": ",.0f", "gridcolor": "#F1F5F9"},
        yaxis={"title": f"Predicted Price ({currency})", "tickprefix": sym, "tickformat": ",.0f", "gridcolor": "#F1F5F9"},
        legend={"orientation": "h", "yanchor": "bottom", "y": -0.26, "xanchor": "center", "x": 0.5},
    )
    return fig


def build_residual_chart(points: list[dict[str, Any]], currency: str = "EUR") -> go.Figure:
    """Illustrative historical residual chart (Actual - Predicted)."""
    sym = _currency_prefix(currency)
    preds = [p["predicted"] for p in points]
    residuals = [p["actual"] - p["predicted"] for p in points]
    segments = [p["segment"] for p in points]
    colors = [COLORS["success"] if abs(r) <= 1200 else COLORS["warning"] for r in residuals]

    fig = go.Figure()
    fig.add_hline(y=0, line_color=COLORS["teal"], line_width=2, line_dash="dash")
    fig.add_trace(
        go.Scatter(
            x=preds,
            y=residuals,
            mode="markers",
            text=segments,
            marker={"color": colors, "size": 9, "opacity": 0.85, "line": {"color": "#FFFFFF", "width": 1}},
            name="Residual (Actual - Predicted)",
            hovertemplate=f"%{{text}}<br>Predicted: {sym}%{{x:,.0f}}<br>Residual: {sym}%{{y:+,.0f}}<extra></extra>",
        )
    )

    fig.update_layout(
        **BASE_LAYOUT,
        height=330,
        title={"text": "Residuals vs. Predicted (Illustrative Historical Examples)", "font": {"size": 14}},
        xaxis={"title": f"Predicted Price ({currency})", "tickprefix": sym, "tickformat": ",.0f", "gridcolor": "#F1F5F9"},
        yaxis={"title": f"Residual Error ({currency})", "tickprefix": sym, "tickformat": "+,.0f", "gridcolor": "#F1F5F9"},
        showlegend=False,
    )
    return fig


def build_association_rules_bar_chart(rules: list[dict[str, Any]]) -> go.Figure:
    """Horizontal bar chart of top association rules ranked by lift."""
    top_rules = sorted(rules, key=lambda r: r["lift"], reverse=True)[:10][::-1]
    labels = [f"{r['rule_id']}: {r['antecedent'][:26]}… → {r['consequent'][:22]}" for r in top_rules]
    lifts = [r["lift"] for r in top_rules]
    confs = [r["confidence"] * 100 for r in top_rules]
    supps = [r["support"] * 100 for r in top_rules]

    fig = go.Figure(
        go.Bar(
            x=lifts,
            y=labels,
            orientation="h",
            marker={"color": COLORS["teal"], "line": {"color": COLORS["teal_dark"], "width": 0.5}},
            customdata=list(zip(confs, supps)),
            text=[f"{l:.2f}x" for l in lifts],
            textposition="outside",
            hovertemplate=(
                "%{y}<br>Lift: %{x:.2f}x<br>Confidence: %{customdata[0]:.0f}%<br>"
                "Support: %{customdata[1]:.1f}%<extra></extra>"
            ),
        )
    )
    fig.add_vline(x=1.0, line_dash="dot", line_color=COLORS["secondary_text"])
    fig.update_layout(
        **BASE_LAYOUT,
        height=370,
        margin={"l": 230, "r": 40, "t": 44, "b": 40},
        title={"text": "Top Co-occurrence Rules Ranked by Lift (Demo Data)", "font": {"size": 14}},
        xaxis={"title": "Lift (Baseline Independence = 1.0)", "range": [0, max(lifts or [2.5]) * 1.18], "gridcolor": "#F1F5F9"},
        yaxis={"title": ""},
    )
    return fig


def build_pattern_network_chart(edges: list[tuple[str, str, float, float]]) -> go.Figure:
    """Circular co-occurrence network graph using Plotly."""
    nodes: list[str] = []
    for src, dst, _, _ in edges:
        if src not in nodes:
            nodes.append(src)
        if dst not in nodes:
            nodes.append(dst)

    n = max(1, len(nodes))
    coords = {
        node: (math.cos(2 * math.pi * i / n), math.sin(2 * math.pi * i / n))
        for i, node in enumerate(nodes)
    }

    edge_x: list[Optional[float]] = []
    edge_y: list[Optional[float]] = []
    for src, dst, _, _ in edges:
        x0, y0 = coords[src]
        x1, y1 = coords[dst]
        edge_x.extend([x0, x1, None])
        edge_y.extend([y0, y1, None])

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=edge_x,
            y=edge_y,
            mode="lines",
            line={"width": 1.6, "color": "#CBD5E1"},
            hoverinfo="none",
            showlegend=False,
        )
    )

    node_x = [coords[node][0] for node in nodes]
    node_y = [coords[node][1] for node in nodes]
    node_colors = [
        COLORS["teal"] if "Tier" in node else COLORS["primary_navy"]
        for node in nodes
    ]

    fig.add_trace(
        go.Scatter(
            x=node_x,
            y=node_y,
            mode="markers+text",
            text=nodes,
            textposition="top center",
            textfont={"size": 11, "color": COLORS["main_text"]},
            marker={"size": 18, "color": node_colors, "line": {"color": "#FFFFFF", "width": 2}},
            hovertemplate="%{text}<extra></extra>",
            showlegend=False,
        )
    )

    fig.update_layout(
        **BASE_LAYOUT,
        height=370,
        title={"text": "Attribute Co-occurrence Network (Illustrative Demo)", "font": {"size": 14}},
        xaxis={"visible": False, "range": [-1.35, 1.35]},
        yaxis={"visible": False, "range": [-1.3, 1.35]},
    )
    return fig


def build_comparables_distribution_chart(
    verified: list[dict[str, Any]],
    exploratory: list[dict[str, Any]],
    asking_price: int,
    estimated_price: int,
    currency: str = "EUR",
) -> go.Figure:
    """Compare verified vs. exploratory comparable listing prices against target vehicle."""
    sym = _currency_prefix(currency)
    fig = go.Figure()

    if verified:
        fig.add_trace(
            go.Box(
                x=[r["price"] for r in verified],
                y=["Verified Comparables"] * len(verified),
                orientation="h",
                boxpoints="all",
                jitter=0.35,
                pointpos=0,
                marker={"color": COLORS["teal"], "size": 8},
                line={"color": COLORS["teal_dark"]},
                name="Verified Comparables",
                text=[r["vehicle"] for r in verified],
                hovertemplate=f"%{{text}}<br>Price: {sym}%{{x:,.0f}}<extra></extra>",
            )
        )

    if exploratory:
        fig.add_trace(
            go.Box(
                x=[r["price"] for r in exploratory],
                y=["Exploratory Matches"] * len(exploratory),
                orientation="h",
                boxpoints="all",
                jitter=0.35,
                pointpos=0,
                marker={"color": COLORS["warning"], "size": 8},
                line={"color": "#D97706"},
                name="Exploratory Matches",
                text=[r["vehicle"] for r in exploratory],
                hovertemplate=f"%{{text}}<br>Price: {sym}%{{x:,.0f}}<extra></extra>",
            )
        )

    fig.add_vline(
        x=asking_price,
        line_color=COLORS["primary_navy"],
        line_dash="dash",
        line_width=2.2,
        annotation_text=f"Asking {sym}{asking_price:,.0f}",
        annotation_position="top left",
    )
    fig.add_vline(
        x=estimated_price,
        line_color=COLORS["teal_dark"],
        line_width=2,
        annotation_text=f"Estimate {sym}{estimated_price:,.0f}",
        annotation_position="bottom right",
    )

    fig.update_layout(
        **BASE_LAYOUT,
        height=300,
        title={"text": "Comparable Asking-Price Spread: Verified vs. Exploratory", "font": {"size": 14}},
        xaxis={"title": f"Advertised Price ({currency})", "tickprefix": sym, "tickformat": ",.0f", "gridcolor": "#F1F5F9"},
        yaxis={"title": ""},
        showlegend=False,
    )
    return fig


def build_depreciation_forecast_chart(
    years: list[int],
    scenarios: dict[str, dict[str, Any]],
    selected_scenario: str,
    custom_prices: Optional[list[int]] = None,
    custom_km: Optional[int] = None,
    currency: str = "EUR",
) -> go.Figure:
    """Line chart of 3 conditional annual-mileage scenarios plus optional custom slider trajectory.

    Strictly omits any confidence interval per Module 4 methodological boundaries.
    """
    sym = _currency_prefix(currency)
    fig = go.Figure()

    palette = {
        "Low annual mileage (8,000 km/yr)": COLORS["success"],
        "Typical annual mileage (15,000 km/yr)": COLORS["primary_navy"],
        "High annual mileage (25,000 km/yr)": COLORS["danger"],
    }

    x_labels = [f"Year {y}" if y > 0 else "Today (Yr 0)" for y in years]

    for name, payload in scenarios.items():
        is_selected = name == selected_scenario
        fig.add_trace(
            go.Scatter(
                x=x_labels,
                y=payload["prices"],
                mode="lines+markers",
                name=name,
                line={
                    "color": palette.get(name, COLORS["secondary_navy"]),
                    "width": 3.5 if is_selected else 2.0,
                },
                marker={"size": 8 if is_selected else 6},
                hovertemplate=f"{name}<br>%{{x}}: {sym}%{{y:,.0f}}<extra></extra>",
            )
        )

    if custom_prices is not None and custom_km is not None:
        fig.add_trace(
            go.Scatter(
                x=x_labels,
                y=custom_prices,
                mode="lines+markers",
                name=f"Custom Assumption ({custom_km:,} km/yr)",
                line={"color": COLORS["teal"], "width": 3, "dash": "dot"},
                marker={"size": 7, "symbol": "diamond"},
                hovertemplate=f"Custom ({custom_km:,} km/yr)<br>%{{x}}: {sym}%{{y:,.0f}}<extra></extra>",
            )
        )

    fig.update_layout(
        **BASE_LAYOUT,
        height=360,
        title={"text": "Illustrative Conditional Market-Price Projection (No Confidence Interval)", "font": {"size": 14}},
        xaxis={"title": "Ownership Horizon", "gridcolor": "#F1F5F9"},
        yaxis={"title": f"Projected Advertised Price ({currency})", "tickprefix": sym, "tickformat": ",.0f", "gridcolor": "#F1F5F9"},
        legend={"orientation": "h", "yanchor": "bottom", "y": -0.30, "xanchor": "center", "x": 0.5},
    )
    return fig
