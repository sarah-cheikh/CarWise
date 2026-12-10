"""Focused frontend contract tests for polished user-facing labels and listings."""

from __future__ import annotations

import pandas as pd

from app.pages import similar_vehicles
from app.pages import new_analysis
from app.components import sidebar, workflow_navigation
from app.utils.navigation import AREA_HOME, AREA_NAV, PAGES, VEHICLE_ANALYSIS_NAV
from app.utils.vehicle_catalog import display_model, model_families_for_make


def test_navigation_uses_product_language_without_module_labels():
    visible_labels = []
    for page in PAGES.values():
        visible_labels.extend(str(page.get(key, "")) for key in ("title", "subtitle", "breadcrumb", "cta_label"))

    assert all("module " not in label.casefold() and "module1" not in label.casefold() for label in visible_labels)
    assert PAGES["market_patterns"]["title"] == "Vehicle Market Matches"
    assert PAGES["landing"]["title"] == "CareWise"
    assert PAGES["market_overview"]["title"] == "Market Overview"
    assert PAGES["market_associations"]["title"] == "Market Associations"
    assert PAGES["research_methodology"]["title"] == "Research & Methodology"
    assert PAGES["depreciation_forecast"]["title"] == "Price Scenarios"
    assert PAGES["deal_intelligence"]["title"] == "Deal Assessment"
    assert PAGES["negotiation"]["title"] == "Negotiation Assistant"


def test_similar_listing_table_hides_internal_keys_and_formats_distance_and_coverage():
    frame = pd.DataFrame([{
        "id": "internal-id",
        "normalized_listing_group_id": 123,
        "make_clean": "ford",
        "model_clean": "focus",
        "version": "Titanium",
        "reg_year": 2021,
        "mileage_km": 42_000,
        "power_hp": 125,
        "fuel_std": "petrol",
        "transmission_std": "automatic",
        "body_type_std": "hatchback",
        "seller_country": "Germany",
        "price_eur": 18_900,
        "distance": 0.1234,
        "feature_coverage": 6 / 7,
        "technical_coverage": 1.0,
    }])

    shown = similar_vehicles._display_frame(frame)

    assert "Ford Focus · Titanium" in shown.loc[0, "Vehicle"]
    assert shown.loc[0, "Distance (lower is closer)"] == "0.123"
    assert shown.loc[0, "Details recorded"] == "86%"
    assert shown.loc[0, "Technical details recorded"] == "100%"
    assert not {"id", "normalized_listing_group_id", "distance", "price_eur"}.intersection(shown.columns)
    assert not any("similarity" in column.casefold() or "match %" in column.casefold() for column in shown.columns)


def test_unknown_candidate_fields_display_as_unavailable_not_zero():
    frame = pd.DataFrame([{
        "make_clean": "ford", "model_clean": "focus", "version": None,
        "reg_year": 2020, "mileage_km": 0, "power_hp": None,
        "fuel_std": None, "transmission_std": "automatic", "body_type_std": "hatchback",
        "seller_country": None, "price_eur": None,
        "distance": 0.0, "feature_coverage": 0.5, "technical_coverage": 0.75,
    }])

    shown = similar_vehicles._display_frame(frame)

    assert shown.loc[0, "Power"] == "Not available"
    assert shown.loc[0, "Fuel"] == "Not provided"
    assert shown.loc[0, "Asking price"] == "Not provided"
    assert shown.loc[0, "Mileage"] == "0 km"
    assert model_families_for_make({"ford": ("focus",)}, "ford") == ("focus",)
    assert display_model("focus") == "Focus"


class _Context:
    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False


class _FormStreamlit:
    def __init__(self):
        self.session_state = {"cw_form_prefill": {"make": "ford"}, "form_model": "ST-Line"}
        self.selectboxes = []
        self.submit_analysis = False

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def columns(self, spec, **_kwargs):
        return [self] * (spec if isinstance(spec, int) else len(spec))

    def container(self, **_kwargs):
        return _Context()

    def selectbox(self, label, options, **kwargs):
        self.selectboxes.append((label, list(options), kwargs))
        key = kwargs.get("key")
        if key in self.session_state:
            return self.session_state[key]
        index = kwargs.get("index", 0)
        return options[index]

    def number_input(self, _label, **kwargs):
        return self.session_state.get(kwargs.get("key"), kwargs.get("value"))

    def text_input(self, _label, **kwargs):
        key = kwargs.get("key")
        if key in self.session_state:
            return self.session_state[key]
        return kwargs.get("value", "")

    def button(self, label, *_args, **_kwargs):
        return self.submit_analysis and label == "Analyze this vehicle"

    def spinner(self, *_args, **_kwargs):
        return _Context()

    def rerun(self):
        return None

    def markdown(self, *_args, **_kwargs):
        return None

    def info(self, *_args, **_kwargs):
        return None

    def caption(self, *_args, **_kwargs):
        return None

    def error(self, *_args, **_kwargs):
        return None


def test_primary_areas_have_clear_home_and_direct_routes():
    assert AREA_HOME == {
        "vehicle_evaluation": "dashboard",
        "market_intelligence": "market_overview",
    }
    assert [label for _target, label in AREA_NAV["vehicle_evaluation"]] == [
        "Evaluation Home", "New Vehicle Analysis", "Session History",
    ]
    assert [label for _target, label in AREA_NAV["market_intelligence"]] == [
        "Market Overview", "Market Associations", "Research & Methodology",
    ]
    assert all(target in PAGES for routes in AREA_NAV.values() for target, _label in routes)


def test_sidebar_has_the_two_product_areas(monkeypatch):
    class SidebarFake:
        def __init__(self, clicked=None):
            self.sidebar = self
            self.clicked = clicked
            self.labels = []

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def markdown(self, *_args, **_kwargs):
            return None

        def info(self, *_args, **_kwargs):
            return None

        def button(self, label, **_kwargs):
            self.labels.append(label)
            return label == self.clicked

    expected = ["Vehicle Evaluation", "Market Intelligence"]

    for target, label in (("vehicle_evaluation", expected[0]), ("market_intelligence", expected[1])):
        fake = SidebarFake(clicked=label)
        routed = []
        monkeypatch.setattr(sidebar, "st", fake)
        monkeypatch.setattr(sidebar, "get_active_analysis", lambda: None)
        monkeypatch.setattr(sidebar, "get_current_page", lambda: "dashboard")
        monkeypatch.setattr(sidebar, "navigate_to", routed.append)
        sidebar.render_sidebar()
        assert fake.labels[1:3] == expected
        assert routed == [AREA_HOME[target]]


def test_vehicle_evaluation_strip_links_all_direct_destinations(monkeypatch):
    class StripFake:
        def __init__(self):
            self.labels = []

        def columns(self, count):
            return [self] * count

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def button(self, label, **_kwargs):
            self.labels.append(label)
            return False

        def markdown(self, *_args, **_kwargs):
            return None

    fake = StripFake()
    monkeypatch.setattr(workflow_navigation, "st", fake)
    monkeypatch.setattr(workflow_navigation, "get_active_analysis", lambda: {"id": "vehicle-1"})
    monkeypatch.setattr(workflow_navigation, "get_current_page", lambda: "analysis_overview")

    workflow_navigation.render_workflow_strip()

    assert fake.labels == [label for _route, label in VEHICLE_ANALYSIS_NAV]


def test_new_analysis_renders_make_dependent_canonical_model_choices(monkeypatch):
    fake = _FormStreamlit()
    monkeypatch.setattr(new_analysis, "st", fake)
    monkeypatch.setattr(new_analysis, "get_vehicle_catalog", lambda: {
        "bmw": ("3er",), "ford": ("fiesta", "focus"),
    })
    monkeypatch.setattr(new_analysis, "render_section_header", lambda *_args, **_kwargs: None)

    new_analysis.render()

    make = next(item for item in fake.selectboxes if item[0] == "Make *")
    model = next(item for item in fake.selectboxes if item[0] == "Model family *")
    assert make[1] == [None, "bmw", "ford"]
    assert model[1] == [None, "fiesta", "focus"]
    assert model[2]["key"] == "form_model"
    assert fake.session_state["form_model"] is None  # stale trim text was not fuzzy-matched
    fake.session_state["form_model"] = "focus"
    make[2]["on_change"]()
    assert fake.session_state["form_model"] is None  # changing make clears the prior family


def test_ford_focus_submission_keeps_canonical_family_key(monkeypatch):
    fake = _FormStreamlit()
    fake.session_state = {"cw_form_prefill": {"make": "ford", "model": "focus", "year": 2020, "mileage_km": 45000}, "form_asking_price": "27000"}
    fake.submit_analysis = True
    monkeypatch.setattr(new_analysis, "st", fake)
    monkeypatch.setattr(new_analysis, "get_vehicle_catalog", lambda: {
        "bmw": ("3er",), "ford": ("fiesta", "focus"),
    })
    monkeypatch.setattr(new_analysis, "render_section_header", lambda *_args, **_kwargs: None)
    calls = []
    monkeypatch.setattr(new_analysis, "start_live_analysis_job", lambda payload, *, state: calls.append((payload, state)) or "job-1")

    new_analysis.render()

    assert len(calls) == 1
    payload, _state = calls[0]
    assert payload["make"] == "ford"
    assert payload["model"] == "focus"
    assert payload["model_display"] == "Focus"
    assert payload["currency"] == "EUR"
    assert payload["asking_price"] == 27_000


def test_new_analysis_form_submits_feature_only_when_asking_price_is_blank(monkeypatch):
    fake = _FormStreamlit()
    fake.session_state = {
        "cw_form_prefill": {"make": "ford", "model": "focus"},
        "form_year": 2020,
        "form_mileage": 45000,
        "form_asking_price": "",
    }
    fake.submit_analysis = True
    monkeypatch.setattr(new_analysis, "st", fake)
    monkeypatch.setattr(new_analysis, "get_vehicle_catalog", lambda: {"ford": ("focus",)})
    monkeypatch.setattr(new_analysis, "render_section_header", lambda *_args, **_kwargs: None)
    calls = []
    monkeypatch.setattr(new_analysis, "start_live_analysis_job", lambda payload, *, state: calls.append(payload) or "job-1")

    new_analysis.render()

    assert len(calls) == 1
    assert calls[0]["asking_price"] is None
    assert calls[0]["currency"] is None
