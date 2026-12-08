"""Reusable table renderers for analyses lists, rules, and comparables."""

from __future__ import annotations

import html
from typing import Any, Callable

import pandas as pd
import streamlit as st

from app.components.status_badges import render_badge_html
from app.utils.formatting import format_currency, format_mileage, format_percent


def render_analyses_action_table(
    records: list[dict[str, Any]],
    on_open: Callable[[str], None],
    key_prefix: str = "tbl",
) -> None:
    """Render an interactive vehicle analyses table with Deal Status badges and Open buttons."""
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
        v = item["vehicle"]
        est = item["price_estimation"]["estimated_price"]
        verdict = item["deal_intelligence"]["verdict"]
        currency = v.get("currency", "EUR")
        vehicle_label = f"{v['year']} {v['make']} {v['model']}"
        sub_label = f"{format_mileage(v.get('mileage_km'))} · {v.get('fuel', '—')} · {v.get('country', '—')}"

        row_cols = st.columns([2.5, 1.15, 1.15, 1.4, 1.0, 0.8], vertical_alignment="center")
        with row_cols[0]:
            st.markdown(
                f'<div style="font-weight:600;color:#14263D;font-size:0.91rem;">{html.escape(vehicle_label)}</div>'
                f'<div style="font-size:0.77rem;color:#718096;">{html.escape(sub_label)}</div>',
                unsafe_allow_html=True,
            )
        with row_cols[1]:
            st.markdown(
                f'<span style="font-weight:600;color:#172B4D;">{html.escape(format_currency(v["asking_price"], currency))}</span>',
                unsafe_allow_html=True,
            )
        with row_cols[2]:
            st.markdown(
                f'<span style="color:#475569;font-weight:500;">{html.escape(format_currency(est, currency))}</span>',
                unsafe_allow_html=True,
            )
        with row_cols[3]:
            st.markdown(render_badge_html(verdict), unsafe_allow_html=True)
        with row_cols[4]:
            st.markdown(
                f'<span style="font-size:0.84rem;color:#718096;">{html.escape(item.get("analysis_date", "—"))}</span>',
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
    """Render ranked association rules cleanly."""
    if not rules:
        st.info("No association rules match the selected filter thresholds.")
        return

    df = pd.DataFrame(
        [
            {
                "Rule": r["rule_id"],
                "Antecedent (If observed)": r["antecedent"],
                "Consequent (Co-occurs with)": r["consequent"],
                "Support": f"{r['support'] * 100:.1f}%",
                "Confidence": f"{r['confidence'] * 100:.0f}%",
                "Lift": round(r["lift"], 2),
                "Category": r["category"],
            }
            for r in rules
        ]
    )
    st.dataframe(df, use_container_width=True, hide_index=True)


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
