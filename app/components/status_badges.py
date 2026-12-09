"""Status badges and plain-language analysis notices."""

from __future__ import annotations

import html
import streamlit as st

from app.utils.formatting import format_status_label

VERDICT_STYLE_MAP: dict[str, str] = {
    # Deal verdicts (raw & formatted)
    "underpriced": "success",
    "below market range": "success",
    "underpriced_deal": "success",
    "favorable": "success",
    "within_budget": "success",
    "within budget": "success",
    "within_expected_range": "teal",
    "within expected range": "teal",
    "fairly priced": "teal",
    "aligned": "teal",
    "within": "teal",
    "overpriced": "danger",
    "above market range": "danger",
    "unfavorable": "danger",
    "above_budget": "danger",
    "above budget": "danger",
    "above": "danger",
    "below": "success",
    # Evidence / pattern / projection states
    "moderate": "teal",
    "moderate evidence": "teal",
    "verified": "teal",
    "confirmed": "teal",
    "matched": "teal",
    "patterns matched": "teal",
    "available": "teal",
    "supported": "teal",
    "estimated": "teal",
    "limited": "warning",
    "limited evidence": "warning",
    "partially_supported": "warning",
    "partially supported": "warning",
    "conflicting evidence": "warning",
    "conflicting": "warning",
    "caution": "warning",
    "exploratory": "warning",
    "insufficient_evidence": "neutral",
    "insufficient evidence": "neutral",
    "insufficient": "neutral",
    "no_match": "neutral",
    "no patterns matched": "neutral",
    "unsupported_extrapolation": "neutral",
    "outside dataset support": "neutral",
    "unavailable": "neutral",
    "error": "neutral",
}


def render_badge_html(label: str, tone: str | None = None, *, humanize: bool = False) -> str:
    """Return safe HTML markup for a pill badge."""
    raw = str(label or "Unavailable").strip()
    display_text = format_status_label(raw) if humanize else raw
    resolved_tone = tone or VERDICT_STYLE_MAP.get(raw.casefold()) or VERDICT_STYLE_MAP.get(display_text.casefold()) or "neutral"
    safe_label = html.escape(display_text)
    return f'<span class="cw-badge cw-badge-{resolved_tone}">{safe_label}</span>'


def render_badge(label: str, tone: str | None = None, *, humanize: bool = False) -> None:
    """Render a pill badge directly in Streamlit."""
    st.markdown(render_badge_html(label, tone, humanize=humanize), unsafe_allow_html=True)


def render_demo_banner(custom_text: str | None = None) -> None:
    """Retained only for backward-compatibility; live pages use render_live_banner."""
    text = html.escape(custom_text or "Illustrative data notice.")
    st.markdown(
        f'<div class="cw-notice-bar"><strong>Notice:</strong> {text}</div>',
        unsafe_allow_html=True,
    )


def render_live_banner(custom_text: str) -> None:
    """Display a subtle, restrained context notice without clutter."""
    text = html.escape(custom_text)
    st.markdown(
        f'<div class="cw-notice-bar">{text}</div>',
        unsafe_allow_html=True,
    )
