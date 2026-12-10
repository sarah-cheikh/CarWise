"""Interactive Plotly charts following the CarWise visual design system.

Every chart accepts real CarWise backend outputs and omits unavailable series
rather than fabricating data.
"""

from __future__ import annotations

from typing import Any, Optional

import pandas as pd
import plotly.graph_objects as go

from app.utils.constants import COLORS
from app.utils.formatting import CURRENCY_SYMBOLS, format_currency

BASE_LAYOUT: dict[str, Any] = {
    "font": {"family": "Inter, Segoe UI, Arial, sans-serif", "color": COLORS["main_text"], "size": 14},
    "paper_bgcolor": COLORS["white"],
    "plot_bgcolor": COLORS["white"],
    "hoverlabel": {"bgcolor": COLORS["primary_navy"], "font": {"color": "#FFFFFF", "size": 12}},
}


def _apply_layout(fig: go.Figure, **overrides: Any) -> go.Figure:
    layout = dict(BASE_LAYOUT)
    layout["margin"] = {"l": 48, "r": 28, "t": 46, "b": 52}
    layout.update(overrides)
    fig.update_layout(**layout)
    return fig


def _currency_prefix(currency: str) -> str:
    return CURRENCY_SYMBOLS.get(currency.upper(), f"{currency.upper()} ")


def build_price_comparison_chart(
    asking_price: Optional[float],
    estimated_price: float,
    interval_low: Optional[float],
    interval_high: Optional[float],
    comparable_median: Optional[float] = None,
    comparable_p25: Optional[float] = None,
    comparable_p75: Optional[float] = None,
    currency: str = "EUR",
) -> go.Figure:
    """Horizontal range chart comparing asking price, model estimate/interval, and comparables."""
    sym = _currency_prefix(currency)
    fig = go.Figure()

    y_model = "Estimated price (likely range)"
    x_values: list[float] = [float(estimated_price)]

    if interval_low is not None and interval_high is not None:
        lo, hi = float(interval_low), float(interval_high)
        x_values.extend([lo, hi])
        fig.add_trace(
            go.Scatter(
                x=[lo, hi],
                y=[y_model, y_model],
                mode="lines+markers",
                line={"color": "#CBD5E1", "width": 16},
                marker={"color": COLORS["secondary_navy"], "size": 11, "symbol": "line-ns-open"},
                name="Likely Price Range",
                hovertemplate=f"90% Interval bound: {sym}%{{x:,.0f}}<extra></extra>",
            )
        )

    fig.add_trace(
        go.Scatter(
            x=[float(estimated_price)],
            y=[y_model],
            mode="markers+text",
            marker={"color": COLORS["teal"], "size": 15, "symbol": "diamond", "line": {"color": "#FFFFFF", "width": 1.5}},
            text=[f"Est. {format_currency(estimated_price, currency)}"],
            textposition="top center",
            textfont={"size": 13, "color": COLORS["teal_dark"]},
            name="Estimated Asking Price",
            hovertemplate=f"Model Estimate: {sym}%{{x:,.0f}}<extra></extra>",
        )
    )

    if comparable_median is not None:
        y_comp = "Similar cars (typical range)"
        med = float(comparable_median)
        x_values.append(med)
        if comparable_p25 is not None and comparable_p75 is not None:
            p25, p75 = float(comparable_p25), float(comparable_p75)
            x_values.extend([p25, p75])
            fig.add_trace(
                go.Scatter(
                    x=[p25, p75],
                    y=[y_comp, y_comp],
                    mode="lines+markers",
                    line={"color": "#99F6E4", "width": 14},
                    marker={"color": COLORS["teal_dark"], "size": 10, "symbol": "line-ns-open"},
                    name="Comparable Typical Range of Similar Cars",
                    hovertemplate=f"Comparable IQR bound: {sym}%{{x:,.0f}}<extra></extra>",
                )
            )
        fig.add_trace(
            go.Scatter(
                x=[med],
                y=[y_comp],
                mode="markers+text",
                marker={"color": COLORS["secondary_navy"], "size": 13, "symbol": "circle", "line": {"color": "#FFFFFF", "width": 1.5}},
                text=[f"Median {format_currency(med, currency)}"],
                textposition="top center",
                textfont={"size": 13, "color": COLORS["secondary_navy"]},
                name="Typical Price of Similar Cars",
                hovertemplate=f"Typical Price of Similar Cars: {sym}%{{x:,.0f}}<extra></extra>",
            )
        )

    if asking_price is not None:
        ask = float(asking_price)
        x_values.append(ask)
        fig.add_vline(
            x=ask,
            line_color=COLORS["primary_navy"],
            line_width=2.5,
            line_dash="dash",
            annotation_text=f"Asking {format_currency(ask, currency)}",
            annotation_position="top right",
            annotation_font={"color": COLORS["primary_navy"], "size": 13},
        )

    span = max(x_values) - min(x_values)
    pad = max(1800.0, span * 0.16)
    min_x = max(0.0, min(x_values) - pad)
    max_x = max(x_values) + pad

    return _apply_layout(
        fig,
        height=330 if comparable_median is not None else 270,
        margin={"l": 180 if comparable_median is not None else 175, "r": 28, "t": 44, "b": 56},
        title={"text": "Asking price compared with the likely price range", "font": {"size": 17}},
        xaxis={"range": [min_x, max_x], "tickprefix": sym, "tickformat": ",.0f", "gridcolor": COLORS["grid"]},
        yaxis={"title": "", "gridcolor": COLORS["grid"]},
        legend={"orientation": "h", "yanchor": "top", "y": -0.25, "xanchor": "center", "x": 0.5},
    )


def build_comparables_distribution_chart(
    verified_df: pd.DataFrame,
    exploratory_df: pd.DataFrame,
    asking_price: Optional[float],
    estimated_price: Optional[float],
    currency: str = "EUR",
) -> go.Figure:
    """Compare verified vs. exploratory comparable listing prices against target vehicle."""
    sym = _currency_prefix(currency)
    fig = go.Figure()

    def _extract_priced(df: pd.DataFrame) -> tuple[list[float], list[str]]:
        if df is None or df.empty or "price_eur" not in df.columns:
            return [], []
        prices_series = pd.to_numeric(df["price_eur"], errors="coerce")
        valid_mask = prices_series.notna() & (prices_series > 0)
        sub = df.loc[valid_mask]
        prices = prices_series.loc[valid_mask].astype(float).tolist()
        labels: list[str] = []
        for _, row in sub.iterrows():
            mk = str(row.get("make_clean") or "").strip().title()
            md = str(row.get("model_clean") or "").strip().title()
            ver = str(row.get("version") or "").strip()
            yr = row.get("reg_year")
            yr_txt = str(int(yr)) if pd.notna(yr) else ""
            name = " ".join(part for part in (yr_txt, mk, md, ver) if part)
            labels.append(name or "Comparable listing")
        return prices, labels

    v_prices, v_labels = _extract_priced(verified_df)
    e_prices, e_labels = _extract_priced(exploratory_df)

    if e_prices:
        fig.add_trace(
            go.Box(
                x=e_prices,
                y=["Missing-Detail Listings"] * len(e_prices),
                orientation="h",
                boxpoints="all",
                jitter=0.32,
                pointpos=0,
                marker={"color": COLORS["warning"], "size": 7, "opacity": 0.8},
                line={"color": COLORS["warning"]},
                name="Missing-Detail Listings",
                text=e_labels,
                hovertemplate=f"%{{text}}<br>Asking: {sym}%{{x:,.0f}}<extra></extra>",
            )
        )

    if v_prices:
        fig.add_trace(
            go.Box(
                x=v_prices,
                y=["Confirmed Comparables"] * len(v_prices),
                orientation="h",
                boxpoints="all",
                jitter=0.32,
                pointpos=0,
                marker={"color": COLORS["teal"], "size": 8, "opacity": 0.9},
                line={"color": COLORS["teal_dark"]},
                name="Confirmed Comparables",
                text=v_labels,
                hovertemplate=f"%{{text}}<br>Asking: {sym}%{{x:,.0f}}<extra></extra>",
            )
        )

    if estimated_price is not None:
        fig.add_vline(
            x=float(estimated_price),
            line_color=COLORS["teal_dark"],
            line_width=2,
            annotation_text=f"Estimate {format_currency(estimated_price, currency)}",
            annotation_position="bottom right",
            annotation_font={"color": COLORS["teal_dark"], "size": 13},
        )

    if asking_price is not None:
        fig.add_vline(
            x=float(asking_price),
            line_color=COLORS["primary_navy"],
            line_dash="dash",
            line_width=2.2,
            annotation_text=f"Asking {format_currency(asking_price, currency)}",
            annotation_position="top left",
            annotation_font={"color": COLORS["primary_navy"], "size": 13},
        )

    return _apply_layout(
        fig,
        height=290,
        margin={"l": 165, "r": 28, "t": 44, "b": 46},
        title={"text": "Comparable Asking-Price Spread: Confirmed vs. Missing-Detail Listings", "font": {"size": 17}},
        xaxis={"title": f"Advertised Asking Price ({currency})", "tickprefix": sym, "tickformat": ",.0f", "gridcolor": COLORS["grid"]},
        yaxis={"title": ""},
        showlegend=False,
    )


def build_association_rules_bar_chart(rules: list[dict[str, Any]], label_formatter=None) -> go.Figure:
    """Horizontal bar chart of matched association rules ranked by lift."""
    valid_rules = []
    for r in rules:
        try:
            lift = float(r["lift"])
            conf = float(r["confidence"])
            supp = float(r["support"])
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
        valid_rules.append({**r, "_lift": lift, "_conf": conf, "_supp": supp})

    top_rules = sorted(valid_rules, key=lambda r: r["_lift"], reverse=True)[:10][::-1]

    def _fmt(val: Any) -> str:
        if label_formatter is not None:
            return label_formatter(val)
        if isinstance(val, (list, tuple)):
            return ", ".join(str(x) for x in val)
        return str(val)

    labels = []
    for r in top_rules:
        ant = _fmt(r.get("antecedents", r.get("antecedent", ())))
        con = _fmt(r.get("consequent", ""))
        ant_short = ant if len(ant) <= 32 else ant[:29] + "…"
        con_short = con if len(con) <= 26 else con[:23] + "…"
        labels.append(f"{ant_short} → {con_short}")

    lifts = [r["_lift"] for r in top_rules]
    confs = [r["_conf"] * 100 for r in top_rules]
    supps = [r["_supp"] * 100 for r in top_rules]

    fig = go.Figure(
        go.Bar(
            x=lifts,
            y=labels,
            orientation="h",
            marker={"color": COLORS["teal"], "line": {"color": COLORS["teal_dark"], "width": 0.6}},
            customdata=list(zip(confs, supps)),
            text=[f"{l:.2f}×" for l in lifts],
            textposition="outside",
            hovertemplate=(
                "%{y}<br>Lift: %{x:.2f}×<br>Confidence: %{customdata[0]:.0f}%<br>"
                "Support: %{customdata[1]:.1f}%<extra></extra>"
            ),
        )
    )
    fig.add_vline(
        x=1.0,
        line_dash="dot",
        line_color=COLORS["secondary_text"],
        annotation_text="Independence (1.0×)",
        annotation_position="top right",
        annotation_font={"size": 10, "color": COLORS["secondary_text"]},
    )
    return _apply_layout(
        fig,
        height=max(260, 75 + 36 * len(top_rules)),
        margin={"l": 280, "r": 50, "t": 44, "b": 44},
        title={"text": "Patterns that appear together in listings (context only)", "font": {"size": 17}},
        xaxis={"title": "How much more often they appear together than by chance (1.0× = no link)", "range": [0, max(lifts or [2.0]) * 1.18], "gridcolor": COLORS["grid"]},
        yaxis={"title": ""},
    )


def build_depreciation_forecast_chart(
    current_price: float,
    scenario_series: list[dict[str, Any]],
    horizon_years: int,
    currency: str = "EUR",
) -> go.Figure:
    """Line chart comparing conditional mileage scenarios (strictly no confidence interval)."""
    sym = _currency_prefix(currency)
    fig = go.Figure()

    x_labels = ["Today"] + [f"Year {y}" for y in range(1, horizon_years + 1)]
    for series in scenario_series:
        y_vals = [float(current_price)] + list(series["prices"])
        # Keep x/y paired only where supported values exist
        paired_x = [lbl for lbl, val in zip(x_labels, y_vals) if val is not None]
        paired_y = [val for val in y_vals if val is not None]
        if len(paired_y) <= 1:
            continue
        fig.add_trace(
            go.Scatter(
                x=paired_x,
                y=paired_y,
                mode="lines+markers",
                name=series["label"],
                line={
                    "color": series["color"],
                    "width": series.get("width", 2.4),
                    "dash": series.get("dash", "solid"),
                },
                marker={"size": series.get("marker_size", 7), "symbol": series.get("symbol", "circle")},
                hovertemplate=f"{series['label']}<br>%{{x}}: {sym}%{{y:,.0f}}<extra></extra>",
            )
        )

    return _apply_layout(
        fig,
        height=350,
        margin={"l": 60, "r": 25, "t": 46, "b": 68},
        title={"text": "Possible future asking prices (estimates, not guarantees)", "font": {"size": 17}},
        xaxis={"title": "Ownership Horizon", "gridcolor": COLORS["grid"]},
        yaxis={"title": f"Conditional Advertised Price ({currency})", "tickprefix": sym, "tickformat": ",.0f", "gridcolor": COLORS["grid"]},
        legend={"orientation": "h", "yanchor": "top", "y": -0.22, "xanchor": "center", "x": 0.5},
    )


def build_deal_positioning_chart(
    asking_price: Optional[float],
    model_point: Optional[float],
    model_low: Optional[float],
    model_high: Optional[float],
    comp_median: Optional[float],
    comp_p25: Optional[float],
    comp_p75: Optional[float],
    currency: str = "EUR",
) -> go.Figure:
    """Dual-reference alignment chart keeping model and comparable ranges separate."""
    return build_price_comparison_chart(
        asking_price=asking_price,
        estimated_price=model_point if model_point is not None else (comp_median or 0.0),
        interval_low=model_low,
        interval_high=model_high,
        comparable_median=comp_median,
        comparable_p25=comp_p25,
        comparable_p75=comp_p75,
        currency=currency,
    )
