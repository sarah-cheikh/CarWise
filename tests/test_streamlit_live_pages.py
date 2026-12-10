"""Render-level checks for live Streamlit pages without loading model assets."""

from __future__ import annotations

from io import BytesIO
from types import SimpleNamespace

import pandas as pd
import pytest

from app.pages import (
    analysis_history,
    analysis_overview,
    dashboard,
    deal_intelligence,
    depreciation_forecast,
    market_patterns,
    negotiation,
    price_estimation,
    similar_vehicles,
)


class FakeStreamlit:
    def __init__(self, state=None):
        self.session_state = state or {}
        self.messages = []
        self.button_overrides = {}
        self.checkbox_value = False

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def rerun(self):
        return None

    def __getattr__(self, name):
        if name in {"container", "expander", "form", "tabs", "sidebar"}:
            return lambda *args, **kwargs: _Context(self)
        if name == "columns":
            return lambda spec, **kwargs: [self] * (spec if isinstance(spec, int) else len(spec))
        if name in {"button", "form_submit_button", "toggle"}:
            return lambda label, *args, **kwargs: bool(self.button_overrides.get(label, False)) and not kwargs.get("disabled", False)
        if name == "checkbox":
            return lambda *args, **kwargs: self.checkbox_value
        if name in {"selectbox", "radio"}:
            return lambda *args, **kwargs: (kwargs.get("options") or (args[1] if len(args) > 1 else [None]))[kwargs.get("index", 0)]
        if name == "slider":
            return lambda *args, **kwargs: kwargs.get("value", args[3] if len(args) > 3 else kwargs.get("min_value", 0))
        if name == "number_input":
            return lambda *args, **kwargs: kwargs.get("value", args[3] if len(args) > 3 else kwargs.get("min_value", 0))
        if name in {"text_input", "text_area"}:
            return lambda *args, **kwargs: kwargs.get("value", "")
        if name == "download_button":
            return lambda *args, **kwargs: False
        if name in {"dataframe", "plotly_chart", "metric", "subheader", "header", "title", "json", "write", "markdown", "caption", "info", "warning", "error", "success", "divider", "set_page_config"}:
            return lambda *args, **kwargs: self.messages.append((name, args, kwargs))
        raise AttributeError(name)


class _Context:
    def __init__(self, fake):
        self.fake = fake

    def __enter__(self):
        return self.fake

    def __exit__(self, *args):
        return False


def live_record():
    return {
        "id": "live_test", "created_at": "2026-12-09T10:00:00+00:00",
        "display_vehicle": {"make": "Tesla", "model": "Model S", "year": 2021, "mileage_km": 30000, "fuel": "electric", "country": "Germany"},
        "vehicle_features": {"make": "Tesla", "model": "Model S", "reg_year": 2021, "mileage_km": 30000, "fuel": "electric", "transmission": "automatic", "power_hp": None, "body_type": "sedan", "seller_country": "Germany"},
        "seller_asking_price_eur": 50000,
        "backend_result": {
            "regression_result": {"point_prediction_eur": 47000, "prediction_interval_90_eur": {"lower": 40000, "upper": 56000}},
            "comparative_result": {"status": "insufficient evidence", "status_code": "insufficient", "price_estimate_eligible": False, "verified_neighbors": pd.DataFrame(), "exploratory_neighbors": pd.DataFrame(), "price_stats": None, "price_evidence": {"status": "insufficient", "reasons": ["price_currency_market_provenance_unverified"]}, "evidence": {}, "reasons": ["not_enough_verified_neighbors"]},
            "market_patterns_result": {"status": "no_match", "global_price_patterns": [], "global_non_price_patterns": [], "within_brand_price_patterns": [], "within_brand_non_price_patterns": [], "matched_attributes": []},
            "depreciation_result": {"status": "available", "methodology": "cross_sectional_conditional_projection", "current_estimated_advertised_price_eur": 47000, "assumptions": {"annual_mileage_km": 15000}, "forecasts": [], "limitations": ["No future interval"]},
            "deal_intelligence_result": {"status": "insufficient_evidence", "current_deal_assessment": {"status": "insufficient_evidence", "model_comparison": {"available": True, "point_prediction_eur": 47000, "signal": "within", "prediction_interval_90_eur": {"lower": 40000, "upper": 56000}}, "comparable_comparison": {"available": False, "signal": "unavailable", "price_stats": None}, "decision_basis": ["module1_prediction_interval"], "reasons": ["module3_price_reference_ineligible"]}, "future_ownership_outlook": {"status": "available", "forecasts": [], "limitations": ["No future interval"]}, "seller_asking_price_eur": 50000},
            "seller_asking_price_eur": 50000,
        },
    }


def attach(monkeypatch, module, record=None):
    fake = FakeStreamlit({"cw_live_analyses": {"live_test": record or live_record()}, "cw_active_live_analysis_id": "live_test"})
    monkeypatch.setattr(module, "st", fake)
    from app.components import data_tables, metric_cards, status_badges, vehicle_card, workflow_navigation
    for component in (data_tables, metric_cards, status_badges, vehicle_card, workflow_navigation):
        monkeypatch.setattr(component, "st", fake)
    if hasattr(module, "get_active_live_analysis"):
        monkeypatch.setattr(module, "get_active_live_analysis", lambda state: record or live_record())
    return fake


def test_all_live_analysis_pages_render_without_mock_data(monkeypatch):
    page_modules = [analysis_overview, price_estimation, market_patterns, similar_vehicles, deal_intelligence, negotiation]
    for module in page_modules:
        fake = attach(monkeypatch, module)
        module.render()
        assert fake.messages, module.__name__
        assert not any("Demo Data" in str(args) for _, args, _ in fake.messages)


def test_listing_unusualness_section_renders_score_only_with_disclaimer(monkeypatch):
    record = live_record()
    record["optional_module_status"] = {"M8": "completed"}
    record["backend_result"]["m8_unusualness_result"] = {"score": 0.3296}
    fake = attach(monkeypatch, analysis_overview, record)

    analysis_overview._render_listing_unusualness(record)

    rendered = str(fake.messages)
    assert "Listing Unusualness (Experimental)" in rendered
    assert any(name == "metric" and args[0] == "Unusualness score" and args[1] == "0.330" for name, args, _ in fake.messages)
    assert "Higher scores indicate greater unusualness relative to the reference training population." in rendered
    assert "not a probability" in rendered
    assert "threshold" not in rendered.casefold()
    assert "flag" not in rendered.casefold()


@pytest.mark.parametrize("status,expected_message", [
    ("unavailable", "currently unavailable"),
    ("error", "could not be produced"),
])
def test_listing_unusualness_section_renders_neutral_unavailable_and_error_states(monkeypatch, status, expected_message):
    record = live_record()
    record["optional_module_status"] = {"M8": status}
    fake = attach(monkeypatch, analysis_overview, record)

    analysis_overview._render_listing_unusualness(record)

    assert any(name == "info" and expected_message in str(args) for name, args, _ in fake.messages)
    assert any("Other vehicle evaluation results remain available" in str(args) for name, args, _ in fake.messages)


def test_similar_vehicle_page_explains_withheld_cross_list_price_evidence(monkeypatch):
    fake = attach(monkeypatch, similar_vehicles)

    similar_vehicles.render()

    assert any(
        name == "info" and "currency and market provenance" in str(args)
        for name, args, _ in fake.messages
    )


def test_vehicle_market_patterns_links_back_to_population_insights(monkeypatch):
    fake = attach(monkeypatch, market_patterns)
    fake.button_overrides["Explore Market Associations"] = True
    routes = []
    monkeypatch.setattr(market_patterns, "navigate_to", routes.append)

    market_patterns.render()

    assert routes == ["market_associations"]


def test_depreciation_page_calls_existing_forecast_service_only(monkeypatch):
    fake = attach(monkeypatch, depreciation_forecast)
    calls = []
    forecast = {"status": "partially_supported", "forecasts": [{"forecast_horizon_years": 1, "projected_vehicle_age_years": 6, "projected_mileage_km": 45000, "status": "estimated", "estimated_future_advertised_price_eur": 43000, "estimated_value_change_eur": -4000, "unsupported_reasons": []}], "limitations": ["Conditional scenario"]}
    service = SimpleNamespace(depreciation_forecasting_service=SimpleNamespace(forecast=lambda *args, **kwargs: calls.append((args, kwargs)) or forecast))
    monkeypatch.setattr(depreciation_forecast, "get_carwise_service", lambda: service)
    fake.slider = lambda *args, **kwargs: 2
    fake.number_input = lambda *args, **kwargs: 22000
    depreciation_forecast.render()
    assert len(calls) == 1
    assert calls[0][1]["horizons"] == (1, 2)
    assert calls[0][1]["annual_mileage_km"] == 22000
    assert not any("evaluate_vehicle" in str(item) for item in calls)


def test_negotiation_page_close_keeps_session_read_only(monkeypatch):
    fake = attach(monkeypatch, negotiation)
    fake.button_overrides["Close session"] = True

    negotiation.render()

    manager = fake.session_state["cw_negotiation_manager"]
    session_id = fake.session_state["cw_negotiation_session_ids"]["live_test"]
    assert manager.get_session(session_id)["status"] == "closed"


def test_negotiation_page_supplies_original_ask_from_live_record(monkeypatch):
    record = live_record()
    # Actual live backend records keep the ask beside backend_result.
    record["backend_result"].pop("seller_asking_price_eur")
    fake = attach(monkeypatch, negotiation, record)

    negotiation.render()

    assert not any(name == "error" for name, _, _ in fake.messages)
    manager = fake.session_state["cw_negotiation_manager"]
    session_id = fake.session_state["cw_negotiation_session_ids"]["live_test"]
    assert manager.get_session(session_id)["original_seller_asking_price_eur"] == 50_000


def test_negotiation_page_confirmed_reset_does_not_recreate_session(monkeypatch):
    fake = attach(monkeypatch, negotiation)
    fake.checkbox_value = True
    fake.button_overrides["Reset session"] = True

    negotiation.render()

    manager = fake.session_state["cw_negotiation_manager"]
    assert "live_test" not in fake.session_state["cw_negotiation_session_ids"]
    assert fake.session_state["cw_negotiation_reset_analysis_id"] == "live_test"
    assert manager._sessions == {}

    fake.button_overrides.clear()
    negotiation.render()
    assert manager._sessions == {}
    assert "live_test" not in fake.session_state["cw_negotiation_session_ids"]


def test_dashboard_and_history_use_only_live_session_records(monkeypatch):
    record = live_record()
    state = {"cw_live_analyses": {"live_test": record}, "cw_active_live_analysis_id": "live_test"}
    for module in (dashboard, analysis_history):
        fake = FakeStreamlit(state)
        monkeypatch.setattr(module, "st", fake)
        from app.components import data_tables, metric_cards, status_badges, workflow_navigation
        for component in (data_tables, metric_cards, status_badges, workflow_navigation):
            monkeypatch.setattr(component, "st", fake)
        module.render()
        assert any("Tesla" in str(args) or "Tesla" in str(kwargs) for _, args, kwargs in fake.messages)


def test_deal_page_handles_missing_asking_price(monkeypatch):
    record = live_record()
    record["seller_asking_price_eur"] = None
    record["backend_result"]["seller_asking_price_eur"] = None
    fake = attach(monkeypatch, deal_intelligence, record)
    deal_intelligence.render()
    assert any("unavailable" in str(args).casefold() for _, args, _ in fake.messages)


def test_pdf_generated_from_live_record_contains_vehicle_and_analysis_values():
    from pypdf import PdfReader
    from src.services.pdf_report_service import PDFReportService

    record = live_record()
    pdf = PDFReportService().generate_full_analysis_report(record["backend_result"], record["vehicle_features"])
    text = " ".join(page.extract_text() or "" for page in PdfReader(BytesIO(pdf)).pages)
    assert "Tesla" in text and "Model S" in text
    assert "47,000" in text
    assert "50,000" in text


def test_live_charts_render_real_backend_structures():
    from app.components import charts
    from app.utils.constants import COLORS

    price_fig = charts.build_price_comparison_chart(
        asking_price=24_000,
        estimated_price=22_000,
        interval_low=18_500,
        interval_high=26_000,
        comparable_median=21_800,
        comparable_p25=20_500,
        comparable_p75=23_200,
    )
    assert len(price_fig.data) >= 4
    assert "mock" not in str(price_fig.layout.title.text).casefold()

    verified = pd.DataFrame([
        {"make_clean": "vw", "model_clean": "golf", "version": "TDI", "reg_year": 2021, "price_eur": 21_500},
    ])
    exploratory = pd.DataFrame([
        {"make_clean": "vw", "model_clean": "golf", "version": "", "reg_year": 2020, "price_eur": 19_800},
    ])
    comp_fig = charts.build_comparables_distribution_chart(verified, exploratory, 24_000, 22_000)
    assert len(comp_fig.data) >= 4  # two price groups plus one median marker per group

    rules_fig = charts.build_association_rules_bar_chart([
        {"antecedents": ["fuel_std=diesel"], "consequent": "price_band=20k-30k", "support": 0.12, "confidence": 0.72, "lift": 1.45},
    ])
    assert len(rules_fig.data) == 1

    dep_fig = charts.build_depreciation_forecast_chart(
        22_000,
        [{"label": "Your assumption (15,000 km/yr)", "prices": [20_000, 18_200], "color": COLORS["teal"]}],
        horizon_years=2,
    )
    assert len(dep_fig.data) == 1
    assert "no future confidence interval" in str(dep_fig.layout.title.text).casefold()


def test_status_badges_map_live_backend_codes_to_semantic_tones():
    from app.components.status_badges import render_badge_html

    assert "cw-badge-success" in render_badge_html("underpriced", humanize=True)
    assert "cw-badge-teal" in render_badge_html("within_expected_range", humanize=True)
    assert "cw-badge-danger" in render_badge_html("overpriced", humanize=True)
    assert "cw-badge-neutral" in render_badge_html("insufficient_evidence", humanize=True)
    assert "cw-badge-teal" in render_badge_html("moderate", humanize=True)
    assert "cw-badge-warning" in render_badge_html("limited", humanize=True)


def test_empty_dashboard_renders_workflow_guidance(monkeypatch):
    fake = FakeStreamlit({"cw_live_analyses": {}, "cw_active_live_analysis_id": None})
    monkeypatch.setattr(dashboard, "st", fake)
    from app.components import data_tables, metric_cards, status_badges, workflow_navigation
    for component in (data_tables, metric_cards, status_badges, workflow_navigation):
        monkeypatch.setattr(component, "st", fake)
    dashboard.render()
    assert any("no vehicle analyses are available" in str(args).casefold() for _, args, _ in fake.messages)
