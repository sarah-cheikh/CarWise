"""Reusable table renderers for analyses lists, association rules, and comparables."""

from __future__ import annotations

import html
import re
from typing import Any, Callable

import pandas as pd
import streamlit as st

from app.components.status_badges import render_badge_html
from app.utils.backend import summarize_live_analysis
from app.utils.formatting import (
    format_currency,
    format_delta_currency,
    format_mileage,
    format_status_label,
)
from app.utils.vehicle_catalog import display_make, display_model


def render_analyses_action_table(
    records: list[dict[str, Any]],
    on_open: Callable[[str], None],
    key_prefix: str = "tbl",
) -> None:
    """Render successful live analyses with values from their backend result."""
    if not records:
        st.info("No matching vehicle analyses found.")
        return

    header_cols = st.columns([2.35, 1.05, 1.05, 1.15, 1.3, 0.9, 0.75])
    headers = ["Vehicle", "Asking", "Estimate", "Difference", "Deal / Analysis", "Date", "Action"]
    for col, title in zip(header_cols, headers):
        col.markdown(
            f'<div style="font-size:0.73rem;font-weight:700;text-transform:uppercase;'
            f'letter-spacing:0.04em;color:#64748B;padding-bottom:0.35rem;border-bottom:1px solid #E2E8F0;">'
            f'{html.escape(title)}</div>',
            unsafe_allow_html=True,
        )

    for idx, item in enumerate(records):
        v = item.get("display_vehicle", {})
        summary = summarize_live_analysis(item)
        estimate = summary["point_prediction_eur"]
        asking = summary["asking_price_eur"]
        diff_str = (
            format_delta_currency(asking, estimate, "EUR")
            if asking is not None and estimate is not None
            else "—"
        )
        raw_status = str(summary.get("deal_status") or "unavailable")
        stages = item.get("module_status") or {}
        if stages.get("deal_intelligence") in {"waiting", "processing"}:
            verdict = "Analysis in progress"
        elif stages.get("deal_intelligence") == "failed":
            verdict = "Partial results"
        else:
            verdict = format_status_label(raw_status)
        make_txt = display_make(v.get("make", "")) if v.get("make") else ""
        model_txt = display_model(v.get("model", "")) if v.get("model") else ""
        vehicle_label = " ".join(str(x) for x in (v.get("year"), make_txt, model_txt) if x)
        sub_label = (
            f"{format_mileage(v.get('mileage_km'))} · "
            f"{v.get('fuel') or 'Fuel not specified'} · "
            f"{v.get('country') or 'Country not specified'}"
        )
        created_at = str(item.get("created_at", ""))
        display_date = created_at[:10] if created_at else "—"

        row_cols = st.columns([2.35, 1.05, 1.05, 1.15, 1.3, 0.9, 0.75], vertical_alignment="center")
        with row_cols[0]:
            st.markdown(
                f'<div style="font-weight:600;color:#14263D;font-size:0.9rem;">{html.escape(vehicle_label)}</div>'
                f'<div style="font-size:0.76rem;color:#64748B;">{html.escape(sub_label)}</div>',
                unsafe_allow_html=True,
            )
        with row_cols[1]:
            st.markdown(
                f'<span class="cw-num" style="font-weight:600;color:#172B4D;">{html.escape(format_currency(asking, "EUR"))}</span>',
                unsafe_allow_html=True,
            )
        with row_cols[2]:
            st.markdown(
                f'<span class="cw-num" style="color:#475569;font-weight:500;">{html.escape(format_currency(estimate, "EUR"))}</span>',
                unsafe_allow_html=True,
            )
        with row_cols[3]:
            st.markdown(
                f'<span class="cw-num" style="font-size:0.83rem;color:#475569;">{html.escape(diff_str)}</span>',
                unsafe_allow_html=True,
            )
        with row_cols[4]:
            st.markdown(render_badge_html(verdict, tone=None), unsafe_allow_html=True)
        with row_cols[5]:
            st.markdown(
                f'<span class="cw-num" style="font-size:0.82rem;color:#64748B;">{html.escape(display_date)}</span>',
                unsafe_allow_html=True,
            )
        with row_cols[6]:
            if st.button("Open", key=f"{key_prefix}_open_{item['id']}_{idx}", type="secondary", use_container_width=True):
                on_open(item["id"])

        st.markdown(
            '<hr style="margin:0.32rem 0;border:none;border-top:1px solid #F1F5F9;"/>',
            unsafe_allow_html=True,
        )


def render_association_rules_table(rules: list[dict[str, Any]]) -> None:
    """Show plain-language listing patterns using the returned evidence only."""
    if not rules:
        st.info("No listing patterns are available for this selection.")
        return

    rows = []
    for rule in rules:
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
        scope_raw = str(rule.get("metric_scope", "Unavailable"))
        if scope_raw == "global":
            scope_text = "All listings"
        elif scope_raw.startswith("within_brand:"):
            brand = scope_raw.split(":", 1)[1]
            scope_text = f"{display_make(brand)} listings"
        else:
            scope_text = scope_raw
        scope_n = int(rule.get("transactions_in_scope", 0) or 0)
        support_count = int(rule.get("support_count", round(support * scope_n)))
        rows.append({
            "Cars with": antecedent_text,
            "Often also have": _plain_market_value(rule.get("consequent", "Unavailable")),
            "Listing groups": f"{support_count:,}" if scope_n else "—",
            "Support": f"{support * 100:.1f}%",
            "Confidence": f"{confidence * 100:.0f}%",
            "Lift": f"{lift:.2f}×",
            "Scope": scope_text,
            "What this means": (
                f"Among groups with {antecedent_text}, {confidence:.0%} also had "
                f"{_plain_market_value(rule.get('consequent', 'Unavailable'))}; this combination appeared in "
                f"{support:.1%} of the {scope_n:,} groups ({support_count:,}). "
                f"The THEN item was {lift:.2f}× as common in this group as overall."
            ),
        })
    df = pd.DataFrame(rows)
    st.dataframe(df, use_container_width=True, hide_index=True)


def _plain_market_value(value: Any) -> str:
    """Translate canonical pattern tokens into readable listing details."""
    if isinstance(value, (list, tuple, set)):
        return ", ".join(_plain_market_value(item) for item in value)
    text = str(value or "Unavailable").replace("_", " ").strip()
    labels = {
        "make item": "Make",
        "fuel std": "Fuel",
        "transmission std": "Transmission",
        "body type std": "Body type",
        "seller country": "Seller country",
        "make clean": "Make",
        "model clean": "Model family",
        "price band": "Price band",
        "age band": "Age band",
        "mileage band": "Mileage band",
        "power band": "Power band",
        "reg year": "Registration year",
    }
    for source, target in labels.items():
        text = re.sub(rf"\b{re.escape(source)}\s*=", f"{target}: ", text, flags=re.IGNORECASE)
    text = text.replace("=", ": ").strip()
    return text[:1].upper() + text[1:]
