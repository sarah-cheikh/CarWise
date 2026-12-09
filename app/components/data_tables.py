"""Reusable table renderers for analyses lists, rules, and comparables."""

from __future__ import annotations

import html
import re
from typing import Any, Callable

import pandas as pd
import streamlit as st

from app.components.status_badges import render_badge_html
from app.utils.formatting import format_currency, format_mileage, format_percent
from app.utils.backend import summarize_live_analysis


def render_analyses_action_table(
    records: list[dict[str, Any]],
    on_open: Callable[[str], None],
    key_prefix: str = "tbl",
) -> None:
    """Render successful live analyses with values from their backend result."""
    if not records:
        st.info("No matching vehicle analyses found.")
        return

    # Table Header
    header_cols = st.columns([2.5, 1.15, 1.15, 1.4, 1.0, 0.8])
    headers = ["Vehicle", "Asking Price", "Estimated Price", "Deal Status", "Date", "Action"]
    for col, title in zip(header_cols, headers):
        col.markdown(
            f'<div style="font-size:0.75rem;font-weight:700;text-transform:uppercase;'
            f'letter-spacing:0.04em;color:#718096;padding-bottom:0.35rem;border-bottom:1px solid #E2E8F0;">'
            f'{html.escape(title)}</div>',
            unsafe_allow_html=True,
        )

    for idx, item in enumerate(records):
        v = item.get("display_vehicle", {})
        summary = summarize_live_analysis(item)
        estimate = summary["point_prediction_eur"]
        asking = summary["asking_price_eur"]
        verdict = str(summary["deal_status"]).replace("_", " ").title()
        vehicle_label = " ".join(str(x) for x in (v.get("year"), v.get("make"), v.get("model")) if x)
        sub_label = f"{format_mileage(v.get('mileage_km'))} · {v.get('fuel') or 'Fuel not specified'} · {v.get('country') or 'Country not specified'}"
        created_at = str(item.get("created_at", ""))
        display_date = created_at[:10] if created_at else "—"

        row_cols = st.columns([2.5, 1.15, 1.15, 1.4, 1.0, 0.8], vertical_alignment="center")
        with row_cols[0]:
            st.markdown(
                f'<div style="font-weight:600;color:#14263D;font-size:0.91rem;">{html.escape(vehicle_label)}</div>'
                f'<div style="font-size:0.77rem;color:#718096;">{html.escape(sub_label)}</div>',
                unsafe_allow_html=True,
            )
        with row_cols[1]:
            st.markdown(
                f'<span style="font-weight:600;color:#172B4D;">{html.escape(format_currency(asking, "EUR"))}</span>',
                unsafe_allow_html=True,
            )
        with row_cols[2]:
            st.markdown(
                f'<span style="color:#475569;font-weight:500;">{html.escape(format_currency(estimate, "EUR"))}</span>',
                unsafe_allow_html=True,
            )
        with row_cols[3]:
            st.markdown(render_badge_html(verdict), unsafe_allow_html=True)
        with row_cols[4]:
            st.markdown(
                f'<span style="font-size:0.84rem;color:#718096;">{html.escape(display_date)}</span>',
                unsafe_allow_html=True,
            )
        with row_cols[5]:
            if st.button("Open", key=f"{key_prefix}_open_{item['id']}_{idx}", type="secondary", use_container_width=True):
                on_open(item["id"])

        st.markdown(
            '<hr style="margin:0.35rem 0;border:none;border-top:1px solid #F1F5F9;"/>',
            unsafe_allow_html=True,
        )


def render_association_rules_table(rules: list[dict[str, Any]]) -> None:
    """Show plain-language listing patterns using the returned evidence only."""
    if not rules:
        st.info("No listing patterns are available for this selection.")
        return

    rows = []
    for index, rule in enumerate(rules, start=1):
        antecedents = rule.get("antecedents", rule.get("antecedent", ()))
        if isinstance(antecedents, (list, tuple)):
            antecedent_text = ", ".join(_plain_market_value(value) for value in antecedents)
        else:
            antecedent_text = _plain_market_value(antecedents)
        try:
            support = float(rule["support"])
            confidence = float(rule["confidence"])
            lift = float(rule["lift"])
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
        rows.append({
            "When listings include": antecedent_text,
            "They also often include": _plain_market_value(rule.get("consequent", "Unavailable")),
            "Share of all listings": f"{support * 100:.1f}%",
            "Share with these details": f"{confidence * 100:.0f}%",
            "Compared with typical listings": f"{lift:.2f}× as often",
            "Listing group": rule.get("metric_scope", "Unavailable"),
        })
    df = pd.DataFrame(rows)
    st.dataframe(df, use_container_width=True, hide_index=True)


def _plain_market_value(value: Any) -> str:
    """Translate canonical pattern tokens into readable listing details."""
    if isinstance(value, (list, tuple, set)):
        return ", ".join(_plain_market_value(item) for item in value)
    text = str(value or "Unavailable").replace("_", " ").strip()
    labels = {
        "fuel std": "Fuel",
        "transmission std": "Transmission",
        "body type std": "Body type",
        "seller country": "Seller country",
        "make clean": "Make",
        "model clean": "Model family",
        "price band": "Price range",
        "reg year": "Registration year",
    }
    for source, target in labels.items():
        text = re.sub(rf"\b{re.escape(source)}\s*=", f"{target}: ", text, flags=re.IGNORECASE)
    text = text.replace("=", ": ").strip()
    return text[:1].upper() + text[1:]


def render_comparables_table(listings: list[dict[str, Any]], currency: str = "EUR") -> None:
    """Render comparable vehicles as a formatted dataframe."""
    if not listings:
        st.info("No listings in this tier match the current filters.")
        return

    df = pd.DataFrame(
        [
            {
                "Vehicle": row["vehicle"],
                "Year": row["year"],
                "Mileage": format_mileage(row["mileage_km"]),
                "Fuel": row["fuel"],
                "Transmission": row["transmission"],
                "Advertised Price": format_currency(row["price"], currency),
                "Similarity": format_percent(row["similarity"], decimals=0),
                "Country": row["country"],
                "Tier": row["tier"],
            }
            for row in listings
        ]
    )
    st.dataframe(df, use_container_width=True, hide_index=True)
