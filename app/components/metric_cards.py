"""Reusable KPI metric cards and section callout cards."""

from __future__ import annotations

import html
from typing import Optional

import streamlit as st

from app.components.status_badges import render_badge_html


def render_kpi_card(
    label: str,
    value: str,
    subtitle: str = "",
    badge: Optional[str] = None,
    accent: bool = False,
    badge_tone: Optional[str] = None,
) -> None:
    """Render a clean metric card with optional status badge."""
    card_cls = "cw-card-accent" if accent else "cw-card"
    badge_html = (
        f'<div style="margin-top:0.45rem;">{render_badge_html(badge, tone=badge_tone)}</div>'
        if badge
        else ""
    )
    sub_html = f'<div class="cw-kpi-sub">{html.escape(subtitle)}</div>' if subtitle else ""
    st.markdown(
        f'<div class="{card_cls}">'
        f'<div class="cw-kpi-label">{html.escape(label)}</div>'
        f'<div class="cw-kpi-value">{html.escape(value)}</div>'
        f"{sub_html}{badge_html}</div>",
        unsafe_allow_html=True,
    )


def render_section_header(title: str, subtitle: str = "") -> None:
    """Render a consistent section heading and supporting subtitle."""
    sub_html = f'<div class="cw-section-sub">{html.escape(subtitle)}</div>' if subtitle else ""
    st.markdown(
        f'<div class="cw-section-title">{html.escape(title)}</div>{sub_html}',
        unsafe_allow_html=True,
    )


def render_info_card(title: str, body: str, muted: bool = False) -> None:
    """Render a concise narrative card."""
    cls = "cw-card-muted" if muted else "cw-card"
    st.markdown(
        f'<div class="{cls}">'
        f'<div style="font-weight:700;color:#14263D;margin-bottom:0.35rem;font-size:1.02rem;">{html.escape(title)}</div>'
        f'<div style="color:#475569;font-size:0.95rem;line-height:1.55;">{html.escape(body)}</div>'
        "</div>",
        unsafe_allow_html=True,
    )
