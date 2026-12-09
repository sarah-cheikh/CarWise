"""CarWise Streamlit application entrypoint.

Vehicle analyses and workflow pages use the live backend where results are
available; unsupported evidence is shown as unavailable rather than mocked.
"""

from __future__ import annotations

from pathlib import Path
import sys

import streamlit as st

REPO_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT_TEXT = str(REPO_ROOT)
sys.path[:] = [
    entry for entry in sys.path
    if Path(entry or ".").resolve() != REPO_ROOT
]
sys.path.insert(0, REPO_ROOT_TEXT)

from app.components.header import render_header
from app.components.sidebar import render_sidebar
from app.components.styles import inject_global_styles
from app.components.workflow_navigation import render_workflow_strip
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
from app.utils.backend import render_analysis_job_status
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
        page_title="CarWise — Used-Car Decision Support",
        page_icon="◈",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    inject_global_styles()
    init_session_state()

    render_sidebar()
    render_header()
    render_workflow_strip(key_prefix="wf_strip", include_overview=True)
    render_analysis_job_status()

    current_page = get_current_page()
    renderer = PAGE_RENDERERS.get(current_page, dashboard.render)
    renderer()


if __name__ == "__main__":
    main()
