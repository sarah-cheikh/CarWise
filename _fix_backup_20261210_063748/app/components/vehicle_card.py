"""Reusable live vehicle summary banner and comparable vehicle cards."""

from __future__ import annotations

import html
import math
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

from app.components.status_badges import render_badge_html
from app.utils.formatting import (
    format_currency,
    format_delta_currency,
    format_displacement,
    format_mileage,
    format_optional_text,
    format_percent,
    format_power,
)
from app.utils.vehicle_catalog import display_make, display_model

VEHICLE_SVG_PATH = Path(__file__).resolve().parent.parent / "assets" / "images" / "vehicle_placeholder.svg"


def render_vehicle_summary_card(
    record: dict[str, Any],
    summary: dict[str, Any],
    image_result: dict[str, Any] | None = None,
) -> None:
    """Render the active live vehicle summary card with specs, price, and verdict."""
    v = record.get("display_vehicle") or {}
    deal_status = summary.get("deal_status", "unavailable")
    created_at = str(record.get("created_at", ""))
    analysis_date = created_at[:10] if created_at else "Current session"

    with st.container(border=True):
        col_img, col_info, col_price = st.columns([1.05, 2.35, 1.15], vertical_alignment="center")

        with col_img:
            if (
                isinstance(image_result, dict)
                and image_result.get("retrieval_status") == "available"
                and image_result.get("image_url")
            ):
                st.image(image_result["image_url"], use_container_width=True)
                source_url = image_result.get("source_url") or image_result.get("context_url")
                caption_html = "Representative model image — not the actual listing."
                if source_url:
                    caption_html += f' <a href="{html.escape(str(source_url), quote=True)}" target="_blank" style="color:#0D9488;">Source</a>'
                st.markdown(
                    f'<div style="font-size:0.72rem;color:#64748B;text-align:center;line-height:1.3;">{caption_html}</div>',
                    unsafe_allow_html=True,
                )
            elif VEHICLE_SVG_PATH.exists():
                st.markdown(
                    f'<div style="max-width:210px;margin:0 auto;">{VEHICLE_SVG_PATH.read_text(encoding="utf-8")}</div>',
                    unsafe_allow_html=True,
                )

        with col_info:
            make_txt = display_make(v.get("make", "")) if v.get("make") else ""
            model_txt = display_model(v.get("model", "")) if v.get("model") else ""
            title = " ".join(str(x) for x in (v.get("year"), make_txt, model_txt) if x)
            badge_html = render_badge_html(deal_status, humanize=True)
            body_drive = " · ".join(
                part
                for part in (
                    format_optional_text(v.get("body_type"), ""),
                    format_optional_text(v.get("drivetrain"), ""),
                )
                if part
            ) or "Not specified"
            st.markdown(
                f"""
                <div style="display:flex;align-items:center;gap:0.6rem;flex-wrap:wrap;margin-bottom:0.35rem;">
                    <span style="font-size:1.25rem;font-weight:700;color:#14263D;">{html.escape(title)}</span>
                    {badge_html}
                </div>
                <div style="font-size:0.82rem;color:#64748B;margin-bottom:0.65rem;">
                    Session evaluation · Analyzed {html.escape(analysis_date)}
                </div>
                <div style="display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:0.4rem 0.85rem;font-size:0.84rem;color:#334155;">
                    <div><span style="color:#64748B;">Mileage:</span> <strong>{html.escape(format_mileage(v.get('mileage_km')))}</strong></div>
                    <div><span style="color:#64748B;">Fuel:</span> <strong>{html.escape(format_optional_text(v.get('fuel')))}</strong></div>
                    <div><span style="color:#64748B;">Transmission:</span> <strong>{html.escape(format_optional_text(v.get('transmission')))}</strong></div>
                    <div><span style="color:#64748B;">Power:</span> <strong>{html.escape(format_power(v.get('power_hp')))}</strong></div>
                    <div><span style="color:#64748B;">Engine:</span> <strong>{html.escape(format_displacement(v.get('displacement_cc')))}</strong></div>
                    <div><span style="color:#64748B;">Body / Drive:</span> <strong>{html.escape(body_drive)}</strong></div>
                    <div><span style="color:#64748B;">Country:</span> <strong>{html.escape(format_optional_text(v.get('country')))}</strong></div>
                    <div><span style="color:#64748B;">Owners:</span> <strong>{html.escape(format_optional_text(v.get('previous_owners')))}</strong></div>
                    <div><span style="color:#64748B;">History:</span> <strong>{html.escape(format_optional_text(v.get('accident_history')))}</strong></div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        with col_price:
            asking = summary.get("asking_price_eur")
            est = summary.get("point_prediction_eur")
            asking_str = format_currency(asking, "EUR") if asking is not None else "Not specified"
            est_str = format_currency(est, "EUR") if est is not None else "Unavailable"
            delta_str = format_delta_currency(asking, est, "EUR") if asking is not None and est is not None else "—"
            st.markdown(
                f"""
                <div style="background:#F8FAFC;border:1px solid #E2E8F0;border-radius:10px;padding:0.9rem 1rem;text-align:right;">
                    <div style="font-size:0.72rem;font-weight:600;text-transform:uppercase;color:#64748B;letter-spacing:0.04em;">
                        Seller Asking Price
                    </div>
                    <div class="cw-num" style="font-size:1.5rem;font-weight:700;color:#14263D;margin:0.15rem 0 0.3rem 0;">
                        {html.escape(asking_str)}
                    </div>
                    <div class="cw-num" style="font-size:0.81rem;color:#475569;">
                        Estimate: <strong>{html.escape(est_str)}</strong>
                    </div>
                    <div class="cw-num" style="font-size:0.78rem;color:#64748B;margin-top:0.15rem;">
                        Diff: {html.escape(delta_str)}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def render_comparable_vehicle_cards(
    frame: pd.DataFrame,
    *,
    tier_label: str,
    asking_price: float | None = None,
    target_mileage: float | None = None,
    target_year: int | None = None,
    currency: str = "EUR",
) -> None:
    """Render live comparable listings as a responsive 2-column card grid using honest metrics."""
    if frame is None or frame.empty:
        st.info("No listings in this group match the current filters.")
        return

    rows = frame.to_dict(orient="records")
    tier_badge = render_badge_html(tier_label, tone="teal" if tier_label == "Confirmed" else "warning")

    for i in range(0, len(rows), 2):
        cols = st.columns(2)
        for col, row in zip(cols, rows[i : i + 2]):
            with col:
                make_txt = display_make(str(row.get("make_clean") or "")) if row.get("make_clean") else ""
                model_txt = display_model(str(row.get("model_clean") or "")) if row.get("model_clean") else ""
                ver_txt = str(row.get("version") or "").strip()
                title = " ".join(part for part in (make_txt, model_txt) if part) or "Vehicle listing"
                if ver_txt:
                    title = f"{title} · {ver_txt}"

                price_val = _finite(row.get("price_eur"))
                price_str = format_currency(price_val, currency) if price_val and price_val > 0 else "Price not provided"
                price_delta = (
                    format_delta_currency(price_val, asking_price, currency)
                    if price_val and price_val > 0 and asking_price and asking_price > 0
                    else "—"
                )

                dist_val = _finite(row.get("distance"))
                dist_str = f"{dist_val:.3f}" if dist_val is not None else "N/A"
                cov_val = _finite(row.get("feature_coverage"))
                cov_str = format_percent(cov_val, decimals=0) if cov_val is not None else "N/A"

                yr_val = _finite(row.get("reg_year"))
                yr_str = str(int(yr_val)) if yr_val and yr_val > 0 else "Year unknown"
                km_val = _finite(row.get("mileage_km"))
                km_str = format_mileage(km_val) if km_val is not None else "Mileage unknown"
                hp_val = _finite(row.get("power_hp"))
                hp_str = format_power(hp_val) if hp_val and hp_val > 0 else "Power unknown"

                fuel_str = _readable(row.get("fuel_std"))
                trans_str = _readable(row.get("transmission_std"))
                country_str = _readable(row.get("seller_country"))

                diff_notes: list[str] = []
                if yr_val and target_year:
                    dy = int(yr_val) - int(target_year)
                    if dy != 0:
                        diff_notes.append(f"{dy:+d} yr")
                if km_val is not None and target_mileage is not None:
                    dkm = int(round(km_val - float(target_mileage)))
                    if abs(dkm) >= 500:
                        diff_notes.append(f"{dkm:+,d} km")
                diff_line = " · ".join(diff_notes) if diff_notes else "Matches target year & mileage"

                st.markdown(
                    f"""
                    <div class="cw-card" style="padding:0.95rem 1.1rem;margin-bottom:0.75rem;">
                        <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:0.6rem;">
                            <div>
                                <div style="font-weight:700;color:#14263D;font-size:0.95rem;line-height:1.25;">
                                    {html.escape(title)}
                                </div>
                                <div style="font-size:0.79rem;color:#64748B;margin-top:0.15rem;">
                                    {html.escape(country_str)} · {html.escape(diff_line)}
                                </div>
                            </div>
                            <div style="text-align:right;flex-shrink:0;">
                                <div class="cw-num" style="font-size:1.1rem;font-weight:700;color:#14263D;">{html.escape(price_str)}</div>
                                <div class="cw-num" style="font-size:0.76rem;color:#475569;">vs. ask: {html.escape(price_delta)}</div>
                            </div>
                        </div>
                        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.4rem;margin-top:0.65rem;padding-top:0.55rem;border-top:1px solid #F1F5F9;font-size:0.8rem;color:#475569;">
                            <span>{html.escape(yr_str)} · {html.escape(km_str)} · {html.escape(hp_str)} · {html.escape(fuel_str)} · {html.escape(trans_str)}</span>
                            <span>
                                <span style="font-size:0.75rem;color:#64748B;margin-right:0.35rem;">Dist: <strong>{html.escape(dist_str)}</strong> · Cov: <strong>{html.escape(cov_str)}</strong></span>
                                {tier_badge}
                            </span>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )


def _finite(value: Any) -> float | None:
    try:
        num = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return num if math.isfinite(num) else None


def _readable(value: Any) -> str:
    if value is None or pd.isna(value) or not str(value).strip():
        return "Not provided"
    text = str(value).replace("_", " ").strip()
    return text.upper() if len(text) == 2 else text.title()
