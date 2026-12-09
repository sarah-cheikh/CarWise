"""Status badges, deal verdict pills, and demo-mode notices."""

from __future__ import annotations

import html
import streamlit as st

from app.data.mock_data import DEMO_BANNER_TEXT

VERDICT_STYLE_MAP: dict[str, str] = {
    "Underpriced": "success",
    "Favorable": "success",
    "Strong Value": "success",
    "Fairly priced": "teal",
    "Aligned": "teal",
    "Target Zone": "teal",
    "Verified": "teal",
    "Overpriced": "danger",
    "Unfavorable": "danger",
    "Conflicting evidence": "warning",
    "Caution": "warning",
    "Divergent": "warning",
    "Exploratory": "warning",
    "Insufficient evidence": "neutral",
    "Insufficient": "neutral",
}


def render_badge_html(label: str, tone: str | None = None) -> str:
    """Return safe HTML markup for a pill badge."""
    resolved_tone = tone or VERDICT_STYLE_MAP.get(label, "neutral")
    safe_label = html.escape(str(label))
    return f'<span class="cw-badge cw-badge-{resolved_tone}">{safe_label}</span>'


def render_badge(label: str, tone: str | None = None) -> None:
    """Render a pill badge directly in Streamlit."""
    st.markdown(render_badge_html(label, tone), unsafe_allow_html=True)


def render_demo_banner(custom_text: str | None = None) -> None:
    """Display the consistent non-intrusive demo data indicator."""
    text = html.escape(custom_text or DEMO_BANNER_TEXT)
    st.markdown(
        f'<div class="cw-demo-banner"><strong>Demo Data:</strong> {text}</div>',
        unsafe_allow_html=True,
    )


def render_live_banner(custom_text: str) -> None:
    """Display a clearly labeled live-backend indicator using the shared banner style."""
    text = html.escape(custom_text)
    st.markdown(
        f'<div class="cw-demo-banner"><strong>Live Backend:</strong> {text}</div>',
        unsafe_allow_html=True,
    )
