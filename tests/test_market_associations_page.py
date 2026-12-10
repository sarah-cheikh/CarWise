from __future__ import annotations

from contextlib import nullcontext

import pytest

from app.pages import market_associations


class _FakeStreamlit:
    def __init__(self):
        self.session_state = {}
        self.frames = []
        self.figures = []
        self.messages = []
        self.selection_override = {}
        self.button_result = False

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def columns(self, spec, **_kwargs):
        return [self] * (spec if isinstance(spec, int) else len(spec))

    def container(self, **_kwargs):
        return nullcontext(self)

    def expander(self, *_args, **_kwargs):
        return nullcontext(self)

    def tabs(self, labels):
        return [nullcontext(self) for _ in labels]

    def selectbox(self, _label, options, **kwargs):
        return self.selection_override.get(kwargs.get("key"), options[kwargs.get("index", 0)])

    def slider(self, _label, _minimum, _maximum, value, *_args, **_kwargs):
        return value

    def multiselect(self, *_args, **kwargs):
        return kwargs.get("default", [])

    def text_input(self, *_args, **_kwargs):
        return ""

    def button(self, *_args, **_kwargs):
        return self.button_result

    def metric(self, *args, **kwargs):
        self.messages.append(("metric", args, kwargs))

    def dataframe(self, frame, **_kwargs):
        self.frames.append(frame)

    def plotly_chart(self, fig, **_kwargs):
        self.figures.append(fig)

    def __getattr__(self, name):
        if name in {"markdown", "info", "error", "warning", "success", "caption", "subheader", "header", "divider", "title", "write"}:
            return lambda *args, **kwargs: self.messages.append((name, args, kwargs))
        raise AttributeError(name)


def test_audited_run_metrics_and_real_example_rules():
    data = market_associations.load_association_results()
    metadata = data["metadata"]

    assert metadata["status"] == "completed"
    assert metadata["transactions_after_representatives"] == 975_463
    assert metadata["global_stats"]["n_frequent_itemsets"] == 1_165
    assert metadata["global_stats"]["n_raw_rules"] == 1_085
    assert "historical_test_seed42" in metadata["excluded_partitions"]

    rules = data["rules"]["global_price"]
    match = rules.loc[
        rules["antecedents_str"].eq("transmission_std=manual")
        & rules["consequent_str"].eq("price_band=10k-20k")
    ].iloc[0]
    assert match["support"] == pytest.approx(0.173369979179118)
    assert match["confidence"] == pytest.approx(0.554766075540772)
    assert match["lift"] == pytest.approx(1.7496533384155684)
    assert int(match["support_count"]) == 169_116

    explanation = market_associations._rule_explanation(match)
    assert "55% also had Price segment: €10,000–€20,000" in explanation
    assert "169,116 groups" in explanation
    assert "1.75×" in explanation


def test_itemset_support_filters_search_and_sort_use_real_scope_counts():
    data = market_associations.load_association_results()
    itemsets = data["itemsets"]["global"]
    result = market_associations._prepare_itemsets(itemsets, 975_463, 0.05, [2, 3, 4], "diesel")

    assert not result.empty
    assert result["length"].ge(2).all()
    assert result["support"].ge(0.05).all()
    assert result["support_count"].equals((result["support"] * 975_463).round().astype("int64"))
    assert result["Combination"].str.contains("Diesel", case=False).all()


def test_rule_filters_support_feature_values_and_empty_results():
    data = market_associations.load_association_results()
    rules = data["rules"]["global_price"].copy()
    filtered = rules.loc[
        rules["support"].ge(0.05)
        & rules["confidence"].ge(0.55)
        & rules["lift"].ge(1.5)
    ]
    mask = market_associations._rule_mask(filtered, fuel=["petrol"], transmission=["manual"], price=["10k-20k"])
    selected = filtered.loc[mask]

    assert not selected.empty
    assert selected["support"].ge(0.05).all()
    assert selected["confidence"].ge(0.55).all()
    assert selected["lift"].ge(1.5).all()
    assert all("fuel_std=petrol" in a + " & " + c for a, c in zip(selected["antecedents_str"], selected["consequent_str"]))
    assert all("transmission_std=manual" in a + " & " + c for a, c in zip(selected["antecedents_str"], selected["consequent_str"]))
    assert all(c == "price_band=10k-20k" for c in selected["consequent_str"])
    assert market_associations._rule_mask(selected, fuel=["electric"], transmission=[], price=[]).sum() == 0


def test_market_associations_page_renders_real_rule_and_itemset_views(monkeypatch):
    fake = _FakeStreamlit()
    fake.selection_override["assoc_experiment_detail"] = "ID not recorded · support 3%"
    monkeypatch.setattr(market_associations, "st", fake)

    market_associations.render()

    assert len(fake.figures) == 8
    assert len(fake.frames) == 6
    assert fake.frames[2]["If"].str.contains("Manual").any()
    assert set(["If", "Then", "Support", "Confidence", "Lift"]).issubset(fake.frames[2].columns)
    assert "Explanation" in fake.frames[4].columns
    assert "Combination" in fake.frames[5].columns
    assert any("975,463" in str(args) for name, args, _ in fake.messages if name == "metric")
    assert any("584 generated rules" in str(args) for name, args, _ in fake.messages if name == "caption")


def test_market_insights_links_to_selected_vehicle_patterns(monkeypatch):
    fake = _FakeStreamlit()
    fake.button_result = True
    routes = []
    monkeypatch.setattr(market_associations, "st", fake)
    monkeypatch.setattr(market_associations, "get_active_live_analysis", lambda _state: {"id": "live-1"})
    monkeypatch.setattr(market_associations, "navigate_to", routes.append)

    market_associations.render()

    assert routes == ["market_patterns"]


def test_experiment_history_verifies_saved_counts_and_selection():
    data = market_associations.load_association_results()
    experiments, rules, itemsets = market_associations._experiment_history(data)

    assert len(experiments) == 4
    selected = experiments.loc[experiments["eligible_for_selection"]]
    assert len(selected) == 1
    assert selected.iloc[0]["min_support"] == pytest.approx(0.02)
    assert selected.iloc[0]["transactions"] == 975_463
    assert len(rules[selected.iloc[0]["experiment_id"]]) == 1_085
    assert len(itemsets[selected.iloc[0]["experiment_id"]]) == 1_165
    legacy = experiments.loc[~experiments["eligible_for_selection"]]
    assert legacy["frequent_itemsets"].tolist() == [319, 723, 1_387]
    assert legacy["generated_rules"].tolist() == [238, 584, 1_221]
    assert not legacy["eligible_for_selection"].any()


def test_experiment_history_handles_missing_legacy_artifacts(monkeypatch):
    monkeypatch.setattr(market_associations, "LEGACY_SUMMARY_PATH", market_associations.PROJECT_ROOT / "missing-summary.json")
    monkeypatch.setattr(market_associations, "LEGACY_SENSITIVITY_PATH", market_associations.PROJECT_ROOT / "missing-sensitivity.csv")
    data = market_associations.load_association_results()
    experiments, rules, _itemsets = market_associations._experiment_history(data)

    assert len(experiments) == 1
    assert experiments.iloc[0]["status"].startswith("Completed")
    assert len(rules[experiments.iloc[0]["experiment_id"]]) == 1_085

    fake = _FakeStreamlit()
    monkeypatch.setattr(market_associations, "st", fake)
    monkeypatch.setattr(market_associations, "_incomplete_experiment_attempts", lambda: [])
    market_associations.render()
    assert any("Only one completed" in str(args) for name, args, _ in fake.messages if name == "info")
    assert len(fake.figures) == 4


def test_experiment_rule_selection_and_filters():
    data = market_associations.load_association_results()
    _experiments, rules_by_id, _itemsets = market_associations._experiment_history(data)
    rules = next(iter(rules_by_id.values()))

    filtered = market_associations._filter_experiment_rules(rules, confidence_floor=0.80, search="manual")
    assert not filtered.empty
    assert filtered["confidence"].ge(0.80).all()
    assert filtered["antecedents_str"].str.contains("manual", case=False).any() or filtered["consequent_str"].str.contains("manual", case=False).any()

