"""Reusable vehicle summary banner and comparable vehicle cards."""

from __future__ import annotations

import html
from pathlib import Path
from typing import Any

import streamlit as st

from app.components.status_badges import render_badge_html
from app.utils.formatting import (
    format_currency,
    format_displacement,
    format_mileage,
    format_optional_text,
    format_percent,
    format_power,
)

VEHICLE_SVG_PATH = Path(__file__).resolve().parent.parent / "assets" / "images" / "vehicle_placeholder.svg"


def render_vehicle_summary_card(analysis: dict[str, Any]) -> None:
    """Render the active vehicle summary card with key specs and asking price."""
    v = analysis["vehicle"]
    verdict = analysis["deal_intelligence"]["verdict"]
    currency = v.get("currency", "EUR")

    with st.container(border=True):
        col_img, col_info, col_price = st.columns([1.05, 2.3, 1.15], vertical_alignment="center")

        with col_img:
            if VEHICLE_SVG_PATH.exists():
                st.markdown(
                    f'<div style="max-width:220px;margin:0 auto;">{VEHICLE_SVG_PATH.read_text(encoding="utf-8")}</div>',
                    unsafe_allow_html=True,
                )

        with col_info:
            title = f"{v['year']} {v['make']} {v['model']}"
            badge_html = render_badge_html(verdict)
            st.markdown(
                f"""
                <div style="display:flex;align-items:center;gap:0.65rem;flex-wrap:wrap;margin-bottom:0.4rem;">
                    <span style="font-size:1.25rem;font-weight:700;color:#14263D;">{html.escape(title)}</span>
                    {badge_html}
                </div>
                <div style="font-size:0.84rem;color:#718096;margin-bottom:0.65rem;">
                    {html.escape(analysis.get('source_label', 'Demo Analysis'))} · Analyzed {html.escape(analysis.get('analysis_date', '—'))}
                </div>
                <div style="display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:0.45rem 0.9rem;font-size:0.85rem;">
                    <div><span style="color:#718096;">Mileage:</span> <strong>{html.escape(format_mileage(v.get('mileage_km')))}</strong></div>
                    <div><span style="color:#718096;">Fuel:</span> <strong>{html.escape(format_optional_text(v.get('fuel')))}</strong></div>
                    <div><span style="color:#718096;">Transmission:</span> <strong>{html.escape(format_optional_text(v.get('transmission')))}</strong></div>
                    <div><span style="color:#718096;">Power:</span> <strong>{html.escape(format_power(v.get('power_hp')))}</strong></div>
                    <div><span style="color:#718096;">Engine:</span> <strong>{html.escape(format_displacement(v.get('displacement_cc')))}</strong></div>
                    <div><span style="color:#718096;">Body / Drive:</span> <strong>{html.escape(format_optional_text(v.get('body_type')))} · {html.escape(format_optional_text(v.get('drivetrain')))}</strong></div>
                    <div><span style="color:#718096;">Country:</span> <strong>{html.escape(format_optional_text(v.get('country')))}</strong></div>
                    <div><span style="color:#718096;">Owners:</span> <strong>{html.escape(format_optional_text(v.get('previous_owners')))}</strong></div>
                    <div><span style="color:#718096;">History:</span> <strong>{html.escape(format_optional_text(v.get('accident_history')))}</strong></div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        with col_price:
            asking = format_currency(v["asking_price"], currency)
            est = format_currency(analysis["price_estimation"]["estimated_price"], currency)
            st.markdown(
                f"""
                <div style="background:#F5F7FA;border:1px solid #E2E8F0;border-radius:10px;padding:0.9rem 1rem;text-align:right;">
                    <div style="font-size:0.74rem;font-weight:600;text-transform:uppercase;color:#718096;letter-spacing:0.04em;">
                        Seller Asking Price
                    </div>
                    <div style="font-size:1.55rem;font-weight:700;color:#14263D;margin:0.15rem 0 0.35rem 0;">
                        {html.escape(asking)}
                    </div>
                    <div style="font-size:0.8rem;color:#475569;">
                        Est. market: <strong>{html.escape(est)}</strong>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def render_comparable_vehicle_cards(listings: list[dict[str, Any]], currency: str = "EUR") -> None:
    """Render comparable listings as a responsive 2-column card grid."""
    for i in range(0, len(listings), 2):
        cols = st.columns(2)
        for col, item in zip(cols, listings[i : i + 2]):
            with col:
                tier_badge = render_badge_html(item["tier"])
                sim_pct = format_percent(item["similarity"], decimals=0)
                price_str = format_currency(item["price"], currency)
                mileage_str = format_mileage(item["mileage_km"])
                st.markdown(
                    f"""
                    <div class="cw-card" style="padding:1rem 1.15rem;margin-bottom:0.75rem;">
                        <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:0.5rem;">
                            <div>
                                <div style="font-weight:700;color:#14263D;font-size:0.98rem;">
                                    {html.escape(item['vehicle'])}
                                </div>
                                <div style="font-size:0.8rem;color:#718096;margin-top:0.12rem;">
                                    {html.escape(item['country'])} · {html.escape(item.get('highlight', 'Standard listing'))}
                                </div>
                            </div>
                            <div style="text-align:right;">
                                <div style="font-size:1.12rem;font-weight:700;color:#14263D;">{html.escape(price_str)}</div>
                                <div style="font-size:0.76rem;font-weight:600;color:#0D9488;">{html.escape(sim_pct)} match</div>
                            </div>
                        </div>
                        <div style="display:flex;justify-content:space-between;align-items:center;margin-top:0.65rem;padding-top:0.55rem;border-top:1px solid #EDF2F7;font-size:0.81rem;color:#475569;">
                            <span>{item['year']} · {html.escape(mileage_str)} · {html.escape(item['fuel'])} · {html.escape(item['transmission'])}</span>
                            {tier_badge}
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
