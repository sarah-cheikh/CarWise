"""Vehicle photo, spec chips, and the slim vehicle bar shown above every analysis step."""

from __future__ import annotations

import base64
import html
from pathlib import Path
import re
from typing import Any

import streamlit as st

from app.components.status_badges import render_badge_html
from app.utils.formatting import format_currency, format_mileage, format_power
from app.utils.vehicle_catalog import display_make, display_model

PLACEHOLDER_SVG = Path(__file__).resolve().parent.parent / "assets" / "images" / "vehicle_placeholder.svg"
MAKE_IMAGES_DIR = PLACEHOLDER_SVG.parent / "makes"


def vehicle_title(vehicle: dict[str, Any]) -> str:
    make = display_make(vehicle.get("make", "")) if vehicle.get("make") else ""
    model = display_model(vehicle.get("model", "")) if vehicle.get("model") else ""
    return " ".join(str(x) for x in (vehicle.get("year"), make, model) if x)


def vehicle_chips_html(vehicle: dict[str, Any]) -> str:
    """Small pills with the key specs of the car."""
    mileage = vehicle.get("mileage_km")
    power = vehicle.get("power_hp")
    parts = [
        format_mileage(mileage) if mileage is not None else None,
        vehicle.get("fuel"),
        vehicle.get("transmission"),
        format_power(power) if power else None,
        vehicle.get("body_type"),
        vehicle.get("country"),
    ]
    chips = "".join(
        f'<span class="cw-spec-chip">{html.escape(str(p))}</span>'
        for p in parts
        if p and str(p).strip() and str(p).strip().lower() != "not specified"
    )
    return f'<div class="cw-chip-row">{chips}</div>'


def render_vehicle_photo(
    image_result: dict[str, Any] | None,
    vehicle: dict[str, Any] | None = None,
) -> None:
    """Show a reference photo, local make illustration, or a neutral placeholder."""
    available = (
        isinstance(image_result, dict)
        and image_result.get("retrieval_status") == "available"
        and image_result.get("image_url")
    )
    if available:
        st.image(image_result["image_url"], use_container_width=True)
        st.markdown(
            '<div class="cw-photo-caption">Representative photo of this model, not the car for sale.</div>',
            unsafe_allow_html=True,
        )
        return

    make = vehicle.get("make") if isinstance(vehicle, dict) else None
    if make is not None:
        make_slug = re.sub(r"\s+", "-", str(make).strip().lower())
        if (
            make_slug
            and make_slug not in {".", ".."}
            and not re.search(r'[<>:"/\\|?*]', make_slug)
        ):
            for extension in (".jpg", ".jpeg", ".png", ".webp"):
                make_image = MAKE_IMAGES_DIR / f"{make_slug}{extension}"
                if make_image.is_file():
                    st.image(str(make_image), use_container_width=True)
                    st.caption("Illustration for this make.")
                    return

    if PLACEHOLDER_SVG.exists():
        svg_data = base64.b64encode(PLACEHOLDER_SVG.read_bytes()).decode("ascii")
        title = vehicle_title(vehicle) if vehicle is not None else "Car illustration placeholder"
        st.markdown(
            '<div style="max-width:260px;margin:0 auto;">'
            f'<img src="data:image/svg+xml;base64,{svg_data}" '
            f'alt="{html.escape(title, quote=True)}" '
            'style="display:block;width:100%;height:auto;" />'
            '</div>',
            unsafe_allow_html=True,
        )
    else:
        title = vehicle_title(vehicle) if vehicle is not None else "Car photo"
        st.markdown(
            f'<div class="cw-photo-placeholder">{html.escape(title)}</div>',
            unsafe_allow_html=True,
        )


def render_vehicle_bar(
    record: dict[str, Any],
    summary: dict[str, Any],
    image_result: dict[str, Any] | None,
) -> None:
    """Slim banner: photo, name, key specs, asking price and verdict."""
    vehicle = record.get("display_vehicle") or {}
    asking = summary.get("asking_price_eur")
    asking_text = format_currency(asking, "EUR") if asking is not None else "Not specified"
    badge = render_badge_html(summary.get("deal_status", "unavailable"), humanize=True)

    with st.container(border=True):
        c_img, c_info, c_price = st.columns([1.1, 3.3, 1.6], vertical_alignment="center")
        with c_img:
            render_vehicle_photo(image_result, vehicle)
        with c_info:
            st.markdown(
                f'<div class="cw-bar-title">{html.escape(vehicle_title(vehicle))}</div>'
                + vehicle_chips_html(vehicle),
                unsafe_allow_html=True,
            )
        with c_price:
            st.markdown(
                '<div class="cw-bar-price-box">'
                '<div class="cw-bar-price-label">Seller asking price</div>'
                f'<div class="cw-bar-price cw-num">{html.escape(asking_text)}</div>'
                f'<div style="margin-top:0.35rem;">{badge}</div>'
                "</div>",
                unsafe_allow_html=True,
            )
