"""CarWise standalone Streamlit frontend application entrypoint.

This prototype demonstrates all six CarWise conceptual modules using static
mock data and session state only. No ML models, datasets, or backend services
are imported or invoked.
"""

from __future__ import annotations

from pathlib import Path
import sys

import streamlit as st

# Ensure repo root is importable regardless of the working directory used to launch Streamlit.
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.components.header import render_header
from app.components.sidebar import render_sidebar
from app.components.styles import inject_global_styles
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

    current_page = get_current_page()
    renderer = PAGE_RENDERERS.get(current_page, dashboard.render)
    renderer()


if __name__ == "__main__":
    main()
