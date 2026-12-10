"""Interactive Plotly charts following the CarWise visual design system.

Every chart accepts real CarWise backend outputs and omits unavailable series
rather than fabricating data. Labels use plain language and never overlap.

Style: no chart borders or axis lines, very light grid, rounded bars, filled
label "pills" and soft row backgrounds. Pass ``config=CHART_CONFIG`` to
``st.plotly_chart`` to hide Plotly's toolbar.
"""

from __future__ import annotations

from typing import Any, Optional

import pandas as pd
import plotly.graph_objects as go

from app.utils.constants import COLORS
from app.utils.formatting import CURRENCY_SYMBOLS, format_currency

FONT_FAMILY = "Inter, Segoe UI, Arial, sans-serif"
CHART_CONFIG: dict[str, Any] = {"displayModeBar": False, "responsive": True}

_GRID = "#EEF2F6"
_ROW_BAND = "#F6F8FB"
_TEAL_TINT = "#CDEFEA"
_NAVY_TINT = "#DCE4F0"

BASE_LAYOUT: dict[str, Any] = {
    "font": {"family": FONT_FAMILY, "color": COLORS["main_text"], "size": 14},
    "paper_bgcolor": COLORS["white"],
    "plot_bgcolor": COLORS["white"],
    "hoverlabel": {
        "bgcolor": COLORS["primary_navy"], "bordercolor": COLORS["primary_navy"],
        "font": {"color": "#FFFFFF", "size": 13, "family": FONT_FAMILY}, "align": "left",
    },
}


def _axis(grid: bool = False, **extra: Any) -> dict[str, Any]:
    """Quiet axis: no line, no ticks, small grey text, optional hairline grid."""
    axis: dict[str, Any] = {
        "showline": False, "zeroline": False, "ticks": "", "automargin": True,
        "showgrid": grid, "gridcolor": _GRID, "gridwidth": 1,
        "tickfont": {"size": 12, "color": COLORS["secondary_text"]},
        "title": {"font": {"size": 12, "color": COLORS["secondary_text"]}},
    }
    title = extra.pop("title", None)
    axis.update(extra)
    if title:
        axis["title"] = {"text": title, "font": {"size": 12, "color": COLORS["secondary_text"]}, "standoff": 12}
    return axis


def _apply_layout(fig: go.Figure, **overrides: Any) -> go.Figure:
    layout = dict(BASE_LAYOUT)
    layout["margin"] = {"l": 48, "r": 28, "t": 46, "b": 52}
    layout.update(overrides)
    fig.update_layout(**layout)
    return fig


def _round_bars(fig: go.Figure, radius: int = 20) -> None:
    """Pill-shaped bars (needs plotly >= 5.19; older versions simply stay square)."""
    try:
        fig.update_traces(marker_cornerradius=radius, selector={"type": "bar"})
    except ValueError:
        pass


def _currency_prefix(currency: str) -> str:
    return CURRENCY_SYMBOLS.get(currency.upper(), f"{currency.upper()} ")


def _rgba(hex_color: str, alpha: float) -> str:
    h = hex_color.lstrip("#")
    if len(h) != 6:
        return hex_color
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{alpha})"


def _mix(c1: str, c2: str, t: float) -> str:
    a, b = c1.lstrip("#"), c2.lstrip("#")
    if len(a) != 6 or len(b) != 6:
        return c2
    t = min(1.0, max(0.0, t))
    ch = [round(int(a[i:i + 2], 16) * (1 - t) + int(b[i:i + 2], 16) * t) for i in (0, 2, 4)]
    return "#{:02X}{:02X}{:02X}".format(*ch)


def _wrap(text: str, width: int = 38) -> str:
    """Wrap a label over several lines with <br> so nothing is cut off."""
    words = str(text).split()
    lines: list[str] = []
    current = ""
    for word in words:
        if current and len(current) + len(word) + 1 > width:
            lines.append(current)
            current = word
        else:
            current = f"{current} {word}".strip()
    if current:
        lines.append(current)
    return "<br>".join(lines)


def _pill(fig: go.Figure, x: Any, y: Any, text: str, bg: str, *, yshift: int = 0,
          fg: str = "#FFFFFF", size: int = 12, yref: str = "y") -> None:
    """Filled label badge."""
    fig.add_annotation(
        x=x, y=y, xref="x", yref=yref, yshift=yshift, showarrow=False,
        text=f"<b>{text}</b>", font={"color": fg, "size": size},
        bgcolor=bg, bordercolor=bg, borderwidth=1, borderpad=5,
    )


def _row_band(fig: go.Figure, y: float, half_height: float = 0.4) -> None:
    fig.add_shape(
        type="rect", xref="paper", yref="y", x0=0, x1=1, y0=y - half_height, y1=y + half_height,
        fillcolor=_ROW_BAND, line={"width": 0}, layer="below",
    )


def _top_labels(fig: go.Figure, items: list[tuple[float, str, str]]) -> None:
    """Thin vertical reference lines (behind the data) with stacked, filled labels on top."""
    for level, (x, text, color) in enumerate(items):
        fig.add_shape(
            type="line", x0=x, x1=x, y0=0, y1=1, xref="x", yref="paper",
            line={"color": _rgba(color, 0.55), "width": 1.6, "dash": "dot"}, layer="below",
        )
        _pill(fig, x, 1.0, text, color, yshift=8 + level * 32, yref="paper", size=12)


def _price_headline(asking: Optional[float], estimate: float, currency: str) -> str:
    """One plain sentence that says what the chart means."""
    if asking is None or estimate <= 0:
        return "<b>What we think this car is worth</b>"
    diff = float(asking) - float(estimate)
    pct = abs(diff) / float(estimate) * 100
    if pct < 3:
        return "<b>The asking price is in line with what we expect</b>"
    amount = format_currency(abs(diff), currency)
    if diff < 0:
        return f"<b>The asking price is about {amount} below our estimate</b> (good for you)"
    return f"<b>The asking price is about {amount} above our estimate</b> (room to negotiate)"


def _range_pill(fig: go.Figure, lo: float, hi: float, y: float, fill: str, edge: str,
                hover_labels: tuple[str, str], sym: str, thickness: float = 0.26) -> None:
    """A rounded range bar with small round end caps."""
    fig.add_trace(
        go.Bar(
            x=[hi - lo], base=[lo], y=[y], orientation="h", width=thickness,
            marker={"color": fill, "line": {"width": 0}}, hoverinfo="skip", showlegend=False,
        )
    )
    fig.add_trace(
        go.Scatter(
            x=[lo, hi], y=[y, y], mode="markers", text=list(hover_labels),
            marker={"color": "#FFFFFF", "size": 11, "line": {"color": edge, "width": 2.5}},
            hovertemplate=f"%{{text}}: {sym}%{{x:,.0f}}<extra></extra>", showlegend=False,
        )
    )


def build_price_comparison_chart(
    asking_price: Optional[float],
    estimated_price: float,
    interval_low: Optional[float],
    interval_high: Optional[float],
    comparable_median: Optional[float] = None,
    comparable_p25: Optional[float] = None,
    comparable_p75: Optional[float] = None,
    currency: str = "EUR",
    show_headline: bool = True,
) -> go.Figure:
    """Where the asking price sits compared with our estimate and similar cars."""
    sym = _currency_prefix(currency)
    fig = go.Figure()
    has_comp = comparable_median is not None

    y_est, y_comp = 0, 1
    x_values: list[float] = [float(estimated_price)]

    _row_band(fig, y_est)
    if has_comp:
        _row_band(fig, y_comp)

    if interval_low is not None and interval_high is not None:
        lo, hi = float(interval_low), float(interval_high)
        x_values.extend([lo, hi])
        _range_pill(fig, lo, hi, y_est, _TEAL_TINT, COLORS["teal_dark"],
                    ("Lowest price we would expect", "Highest price we would expect"), sym)
        for x in (lo, hi):
            fig.add_annotation(
                x=x, y=y_est, yshift=-30, showarrow=False, text=format_currency(x, currency),
                font={"size": 12, "color": COLORS["secondary_text"]},
            )

    fig.add_trace(
        go.Scatter(
            x=[float(estimated_price)], y=[y_est], mode="markers",
            marker={"color": COLORS["teal"], "size": 20, "symbol": "diamond", "line": {"color": "#FFFFFF", "width": 2.5}},
            hovertemplate=f"Our estimate: {sym}%{{x:,.0f}}<extra></extra>", showlegend=False,
        )
    )
    _pill(fig, float(estimated_price), y_est, f"Our estimate {format_currency(estimated_price, currency)}",
          COLORS["teal_dark"], yshift=32)

    if has_comp:
        med = float(comparable_median)
        x_values.append(med)
        if comparable_p25 is not None and comparable_p75 is not None:
            p25, p75 = float(comparable_p25), float(comparable_p75)
            x_values.extend([p25, p75])
            _range_pill(fig, p25, p75, y_comp, _NAVY_TINT, COLORS["secondary_navy"],
                        ("Cheaper end of similar cars", "Pricier end of similar cars"), sym)
        fig.add_trace(
            go.Scatter(
                x=[med], y=[y_comp], mode="markers",
                marker={"color": COLORS["secondary_navy"], "size": 17, "symbol": "circle", "line": {"color": "#FFFFFF", "width": 2.5}},
                hovertemplate=f"Middle price of similar cars: {sym}%{{x:,.0f}}<extra></extra>", showlegend=False,
            )
        )
        _pill(fig, med, y_comp, f"Usually around {format_currency(med, currency)}",
              COLORS["secondary_navy"], yshift=32)

    top_margin = 78
    if asking_price is not None:
        ask = float(asking_price)
        x_values.append(ask)
        _top_labels(fig, [(ask, f"Seller asks {format_currency(ask, currency)}", COLORS["primary_navy"])])

    layout_extra: dict[str, Any] = {}
    if show_headline:
        top_margin = 112
        layout_extra["title"] = {
            "text": _price_headline(asking_price, float(estimated_price), currency),
            "x": 0.01, "xanchor": "left", "y": 0.98, "yanchor": "top",
            "font": {"size": 16, "color": COLORS["main_text"]},
        }

    span = max(x_values) - min(x_values)
    pad = max(1800.0, span * 0.16)
    min_x = max(0.0, min(x_values) - pad)
    max_x = max(x_values) + pad

    tickvals = [y_est] + ([y_comp] if has_comp else [])
    ticktext = ["What we think<br>this car is worth"] + (["What similar cars<br>are selling for"] if has_comp else [])
    return _apply_layout(
        fig,
        height=(380 if has_comp else 290) + (35 if show_headline else 0),
        margin={"l": 150, "r": 30, "t": top_margin, "b": 50},
        xaxis=_axis(grid=True, range=[min_x, max_x], tickprefix=sym, tickformat=",.0f"),
        yaxis=_axis(
            tickmode="array", tickvals=tickvals, ticktext=ticktext,
            range=[-0.7, (1.7 if has_comp else 0.7)], tickfont={"size": 13, "color": COLORS["main_text"]},
        ),
        showlegend=False,
        **layout_extra,
    )


def build_comparables_distribution_chart(
    verified_df: pd.DataFrame,
    exploratory_df: pd.DataFrame,
    asking_price: Optional[float],
    estimated_price: Optional[float],
    currency: str = "EUR",
) -> go.Figure:
    """One dot per similar car, so you can see at a glance where this car's price fits."""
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
            labels.append(name or "Similar car")
        return prices, labels

    v_prices, v_labels = _extract_priced(verified_df)
    e_prices, e_labels = _extract_priced(exploratory_df)
    y_missing, y_confirmed = 0.0, 1.0

    def _add_group(prices: list[float], names: list[str], y: float, color: str, edge: str) -> None:
        _row_band(fig, y)
        if not prices:
            return
        # Fixed (not random) vertical spread so dots with similar prices do not hide each other.
        order = sorted(range(len(prices)), key=lambda i: prices[i])
        ys = [0.0] * len(prices)
        for rank, idx in enumerate(order):
            ys[idx] = y + ((rank % 5) - 2) * 0.085
        fig.add_trace(
            go.Scatter(
                x=prices, y=ys, mode="markers", text=names,
                marker={"color": _rgba(color, 0.78), "size": 13, "line": {"color": "#FFFFFF", "width": 1.5}},
                hovertemplate=f"%{{text}}<br>Asking: {sym}%{{x:,.0f}}<extra></extra>", showlegend=False,
            )
        )
        mid = float(pd.Series(prices).median())
        fig.add_trace(
            go.Scatter(
                x=[mid], y=[y], mode="markers",
                marker={"color": edge, "size": 34, "symbol": "line-ns", "line": {"color": edge, "width": 3}},
                hovertemplate=f"Middle price of this group: {sym}%{{x:,.0f}}<extra></extra>", showlegend=False,
            )
        )
        fig.add_annotation(
            x=mid, y=y, yshift=-38, showarrow=False, text=f"Middle {format_currency(mid, currency)}",
            font={"size": 12, "color": edge},
        )

    _add_group(e_prices, e_labels, y_missing, COLORS["warning"], COLORS["warning"])
    _add_group(v_prices, v_labels, y_confirmed, COLORS["teal"], COLORS["teal_dark"])

    labels: list[tuple[float, str, str]] = []
    if asking_price is not None:
        labels.append((float(asking_price), f"Seller asks {format_currency(asking_price, currency)}", COLORS["primary_navy"]))
    if estimated_price is not None:
        labels.append((float(estimated_price), f"Our estimate {format_currency(estimated_price, currency)}", COLORS["teal_dark"]))
    _top_labels(fig, labels)

    if not v_prices and not e_prices:
        fig.add_annotation(
            xref="paper", yref="paper", x=0.5, y=0.5, showarrow=False,
            text="No similar cars with a price to show yet",
            font={"size": 14, "color": COLORS["secondary_text"]},
        )

    return _apply_layout(
        fig,
        height=350,
        margin={"l": 170, "r": 30, "t": 44 + 32 * len(labels), "b": 60},
        xaxis=_axis(grid=True, title=f"Asking price of each car ({currency})", tickprefix=sym, tickformat=",.0f"),
        yaxis=_axis(
            tickmode="array", tickvals=[y_missing, y_confirmed],
            ticktext=[f"Some details missing<br>({len(e_prices)} cars)", f"Confirmed matches<br>({len(v_prices)} cars)"],
            range=[-0.7, 1.7], tickfont={"size": 13, "color": COLORS["main_text"]},
        ),
        showlegend=False,
    )


def build_association_rules_bar_chart(rules: list[dict[str, Any]], label_formatter=None) -> go.Figure:
    """Which listing details tend to show up together (longer bar = stronger link)."""
    valid_rules = []
    for r in rules:
        try:
            lift = float(r["lift"])
            conf = float(r["confidence"])
            supp = float(r["support"])
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
        valid_rules.append({**r, "_lift": lift, "_conf": conf, "_supp": supp})

    top_rules = sorted(valid_rules, key=lambda r: r["_lift"], reverse=True)[:8][::-1]

    def _fmt(val: Any) -> str:
        if label_formatter is not None:
            return label_formatter(val)
        if isinstance(val, (list, tuple)):
            return ", ".join(str(x) for x in val)
        return str(val)

    labels, ants, cons = [], [], []
    for r in top_rules:
        ant = _fmt(r.get("antecedents", r.get("antecedent", ())))
        con = _fmt(r.get("consequent", ""))
        labels.append(f"{_wrap(ant, 34)}<br><span style='color:{COLORS['secondary_text']}'>→ also: {_wrap(con, 34)}</span>")
        ants.append(ant)
        cons.append(con)

    lifts = [r["_lift"] for r in top_rules]
    confs = [r["_conf"] * 100 for r in top_rules]
    supps = [r["_supp"] * 100 for r in top_rules]

    # Stronger links get a deeper colour.
    lo_l, hi_l = (min(lifts), max(lifts)) if lifts else (1.0, 1.0)
    colors = [_mix("#9FE3D9", COLORS["teal_dark"], (v - lo_l) / (hi_l - lo_l) if hi_l > lo_l else 0.6) for v in lifts]

    fig = go.Figure(
        go.Bar(
            x=lifts, y=labels, orientation="h",
            marker={"color": colors, "line": {"width": 0}},
            customdata=list(zip(ants, cons, confs, supps)),
            text=[f"<b>{v:.1f}×</b> more likely" for v in lifts], textposition="outside", cliponaxis=False,
            textfont={"size": 13, "color": COLORS["main_text"]},
            hovertemplate=(
                "Cars with <b>%{customdata[0]}</b> are %{x:.1f}× more likely to also have "
                "<b>%{customdata[1]}</b> than an average car.<br>"
                "This was true for %{customdata[2]:.0f}% of those cars.<br>"
                "%{customdata[3]:.1f}% of all listings have both.<extra></extra>"
            ),
        )
    )
    _round_bars(fig, 14)
    fig.add_vline(
        x=1.0, line_dash="dot", line_color=COLORS["secondary_text"], line_width=1.5,
        annotation_text="1× = no link", annotation_position="top",
        annotation_font={"size": 12, "color": COLORS["secondary_text"]},
    )
    if not top_rules:
        fig.add_annotation(
            xref="paper", yref="paper", x=0.5, y=0.5, showarrow=False,
            text="No clear patterns found in these listings",
            font={"size": 14, "color": COLORS["secondary_text"]},
        )

    return _apply_layout(
        fig,
        height=max(300, 130 + 72 * len(top_rules)),
        margin={"l": 300, "r": 130, "t": 50, "b": 70},
        bargap=0.5,
        xaxis=_axis(
            grid=True, title="How much more likely they are to appear together (longer bar = stronger link)",
            range=[0, max(lifts or [2.0]) * 1.5], ticksuffix="×",
        ),
        yaxis=_axis(tickfont={"size": 13, "color": COLORS["main_text"]}),
        showlegend=False,
    )


def build_depreciation_forecast_chart(
    current_price: float,
    scenario_series: list[dict[str, Any]],
    horizon_years: int,
    currency: str = "EUR",
) -> go.Figure:
    """How the car's value may change over the years, for each driving scenario."""
    sym = _currency_prefix(currency)
    fig = go.Figure()

    x_labels = ["Today"] + [f"Year {y}" for y in range(1, horizon_years + 1)]
    base = float(current_price)
    ends: list[tuple[float, str, str]] = []  # (final value, color, x label)
    all_values: list[float] = [base]

    for series in scenario_series:
        y_vals = [base] + list(series["prices"])
        paired_x = [lbl for lbl, val in zip(x_labels, y_vals) if val is not None]
        paired_y = [float(val) for val in y_vals if val is not None]
        if len(paired_y) <= 1:
            continue
        change = [((v / base) - 1) * 100 if base else 0.0 for v in paired_y]
        color = series["color"]
        fig.add_trace(
            go.Scatter(
                x=paired_x, y=paired_y, mode="lines+markers", name=series["label"], customdata=change,
                line={"color": color, "width": series.get("width", 3.2), "dash": series.get("dash", "solid"),
                      "shape": "spline", "smoothing": 0.5},
                marker={"size": series.get("marker_size", 9), "symbol": series.get("symbol", "circle"),
                        "color": "#FFFFFF", "line": {"color": color, "width": 2.5}},
                hovertemplate=f"{series['label']}: {sym}%{{y:,.0f}} (%{{customdata:+.0f}}% vs today)<extra></extra>",
            )
        )
        ends.append((paired_y[-1], color, paired_x[-1]))
        all_values.extend(paired_y)

    # Value labels at the end of each line, nudged apart so they never overlap.
    if ends:
        height_px, plot_px = 390, 390 - 30 - 100
        vmin, vmax = min(all_values), max(all_values)
        span = max(vmax - vmin, 1.0)
        shifts: dict[int, float] = {}
        last_px: Optional[float] = None
        for idx in sorted(range(len(ends)), key=lambda i: -ends[i][0]):
            px = (vmax - ends[idx][0]) / span * plot_px  # distance from top of plot
            if last_px is not None and px - last_px < 20:
                px = last_px + 20
            shifts[idx] = (vmax - ends[idx][0]) / span * plot_px - px  # negative = move down
            last_px = px
        for idx, (val, color, x_lbl) in enumerate(ends):
            fig.add_annotation(
                x=x_lbl, y=val, xanchor="left", xshift=12, yshift=shifts[idx], showarrow=False,
                text=f"<b>{format_currency(val, currency)}</b>", font={"size": 13, "color": color},
            )

    return _apply_layout(
        fig,
        height=390,
        margin={"l": 70, "r": 100, "t": 58, "b": 100},
        title={"text": "Conditional scenarios · no future confidence interval", "x": 0.02, "xanchor": "left",
               "font": {"size": 14, "color": COLORS["secondary_text"]}},
        hovermode="x unified",
        xaxis=_axis(grid=False, title="Projection horizon · real prices depend on the market"),
        yaxis=_axis(grid=True, title=f"Expected asking price ({currency})", tickprefix=sym, tickformat=",.0f"),
        legend={"orientation": "h", "yanchor": "top", "y": -0.32, "xanchor": "center", "x": 0.5,
                "font": {"size": 13}},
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
    """Same chart as the price comparison, fed with the deal-analysis numbers."""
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
