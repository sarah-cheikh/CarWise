"""Compact application brand header and page title."""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from app.utils.navigation import AREA_LABELS, PAGES, area_for_page, get_current_page


LOGO_PATH = Path(__file__).resolve().parent.parent / "assets" / "logo" / "carwise_logo.svg"


def render_header() -> None:
    """Keep the CareWise identity visible without a wide breadcrumb row."""
    page_key = get_current_page()
    meta = PAGES[page_key]

    if LOGO_PATH.is_file():
        logo = LOGO_PATH.read_text(encoding="utf-8")
        st.markdown(
            f'<div class="cw-app-brand" role="img" aria-label="CareWise, used-car market intelligence and decision support">{logo}</div>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown('<div class="cw-app-brand-name">CareWise</div>', unsafe_allow_html=True)

    if page_key == "landing":
        return

    area = area_for_page(page_key)
    eyebrow = AREA_LABELS.get(area, "")
    st.markdown(
        f'<div class="cw-page-heading">'
        f'<div class="cw-page-context">{eyebrow}</div>'
        f'<h1>{meta["title"]}</h1>'
        f'<p>{meta["subtitle"]}</p>'
        '</div>',
        unsafe_allow_html=True,
    )
