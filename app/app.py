"""CareWise Streamlit application entry point and route registry."""

from __future__ import annotations

from pathlib import Path
import sys

import streamlit as st

REPO_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT_TEXT = str(REPO_ROOT)
sys.path[:] = [entry for entry in sys.path if Path(entry or ".").resolve() != REPO_ROOT]
sys.path.insert(0, REPO_ROOT_TEXT)

try:
    from dotenv import load_dotenv

    load_dotenv(REPO_ROOT / ".env", override=False)
except Exception:
    pass

from app.components.header import render_header
from app.components.sidebar import render_sidebar
from app.components.styles import inject_global_styles
from app.components.vehicle_banner import render_vehicle_bar
from app.components.workflow_navigation import render_workflow_strip
from app.pages import (
    analysis_history,
    analysis_overview,
    dashboard,
    deal_intelligence,
    depreciation_forecast,
    landing,
    market_associations,
    market_overview,
    market_patterns,
    negotiation,
    new_analysis,
    price_estimation,
    research_methodology,
    similar_vehicles,
)
from app.utils.backend import (
    get_active_live_analysis,
    get_optional_reference_image,
    render_analysis_job_status,
    summarize_live_analysis,
)
from app.utils.navigation import PAGES, VEHICLE_ANALYSIS_PAGES, get_current_page, init_session_state

PAGE_RENDERERS = {
    "landing": landing.render,
    "dashboard": dashboard.render,
    "new_analysis": new_analysis.render,
    "analysis_overview": analysis_overview.render,
    "analysis_history": analysis_history.render,
    "price_estimation": price_estimation.render,
    "similar_vehicles": similar_vehicles.render,
    "market_patterns": market_patterns.render,
    "deal_intelligence": deal_intelligence.render,
    "depreciation_forecast": depreciation_forecast.render,
    "negotiation": negotiation.render,
    "market_overview": market_overview.render,
    "market_associations": market_associations.render,
    "research_methodology": research_methodology.render,
}


def main() -> None:
    st.set_page_config(
        page_title="CareWise — Used-Car Market Intelligence",
        page_icon="◈",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    inject_global_styles()
    init_session_state()
    render_sidebar()
    render_header()
    render_analysis_job_status()

    current_page = get_current_page()
    record = get_active_live_analysis(st.session_state)
    if current_page in VEHICLE_ANALYSIS_PAGES and current_page != "analysis_overview" and record is not None:
        render_vehicle_bar(record, summarize_live_analysis(record), get_optional_reference_image(record))
    if current_page in VEHICLE_ANALYSIS_PAGES and current_page != "analysis_overview":
        render_workflow_strip()

    renderer = PAGE_RENDERERS.get(current_page, landing.render)
    renderer()


if set(PAGE_RENDERERS) != set(PAGES):
    raise RuntimeError("Every CareWise route must have exactly one page renderer.")


if __name__ == "__main__":
    main()
