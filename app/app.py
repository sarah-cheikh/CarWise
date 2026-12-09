"""CarWise Streamlit application entrypoint.

Vehicle analyses and workflow pages use the live backend where results are
available; unsupported evidence is shown as unavailable rather than mocked.
"""

from __future__ import annotations

from pathlib import Path
import sys

import streamlit as st

# Ensure repo root is importable regardless of the working directory used to launch Streamlit.
REPO_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT_TEXT = str(REPO_ROOT)
# Streamlit may place the script's own ``app`` directory before the repository
# root. Move the root to the front so ``import app.components`` resolves the
# package (``app/__init__.py``), rather than this ``app.py`` entrypoint.
sys.path[:] = [
    entry for entry in sys.path
    if Path(entry or ".").resolve() != REPO_ROOT
]
sys.path.insert(0, REPO_ROOT_TEXT)

from app.components.header import render_header
from app.components.sidebar import render_sidebar
from app.components.styles import inject_global_styles
from app.components.workflow_navigation import render_workflow_strip
from app.utils.backend import render_analysis_job_status
from app.pages import (
    analysis_history,
    analysis_overview,
    dashboard,
    deal_intelligence,
    depreciation_forecast,
    market_patterns,
    negotiation,
    new_analysis,
    price_estimation,
    similar_vehicles,
)
from app.utils.navigation import get_current_page, init_session_state

PAGE_RENDERERS = {
    "dashboard": dashboard.render,
    "new_analysis": new_analysis.render,
    "analysis_overview": analysis_overview.render,
    "price_estimation": price_estimation.render,
    "market_patterns": market_patterns.render,
    "similar_vehicles": similar_vehicles.render,
    "depreciation_forecast": depreciation_forecast.render,
    "deal_intelligence": deal_intelligence.render,
    "negotiation": negotiation.render,
    "analysis_history": analysis_history.render,
}


def main() -> None:
    """Configure Streamlit and render the active CarWise frontend page."""
    st.set_page_config(
        page_title="CarWise — Make smarter decisions before you buy",
        page_icon="◈",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    inject_global_styles()
    init_session_state()

    render_sidebar()
    render_header()
    render_workflow_strip()

    current_page = get_current_page()
    renderer = PAGE_RENDERERS.get(current_page, dashboard.render)
    renderer()
    render_analysis_job_status()


if __name__ == "__main__":
    main()
