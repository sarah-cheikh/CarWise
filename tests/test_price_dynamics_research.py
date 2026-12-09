import json

import pytest

from src.research.price_dynamics import normalize_history, write_analysis


def _entry(*, changes, fully_observed=True, drops=2, status="for_sale"):
    return {
        "listing_id": "abc123456789",
        "candidate": {"listing_id": "abc123456789", "make": "Peugeot", "model": "208", "country": "DE"},
        "history": {
            "listing": {
                "id": "abc123456789",
                "published_on": "2026-11-01T00:00:00Z",
                "first_seen_at": "2026-11-01T00:00:00Z",
                "last_seen_at": "2026-11-21T00:00:00Z",
                "days_on_market": 20,
                "days_on_market_fully_observed": fully_observed,
                "initial_price_eur": 12_500,
                "current_price_eur": 11_500,
                "price_drops": drops,
                "status": status,
            },
            "price_changes": changes,
        },
    }


def test_normalizes_reductions_and_time_metrics_without_leakage_fields():
    summary, events = normalize_history(_entry(changes=[
        {"date": "2026-11-05T00:00:00Z", "old_price_eur": 12_500, "new_price_eur": 12_000},
        {"date": "2026-11-15T00:00:00Z", "old_price_eur": 12_000, "new_price_eur": 11_500},
    ]))

    assert summary["reduction_count"] == 2
    assert summary["total_advertised_reductions_eur"] == 1_000
    assert summary["total_advertised_reductions_pct_initial"] == 8
    assert summary["net_change_eur"] == 1_000
    assert summary["days_to_first_reduction_from_publication"] == 4
    assert summary["mean_days_between_reductions"] == 10
    assert summary["price_arithmetic_matches_history"] is True
    assert summary["reported_drop_count_matches_dated_reductions"] is True
    assert summary["history_event_dates_ordered"] is True
    assert "future_price" not in summary
    assert len(events) == 2


def test_zero_reductions_are_qualified_by_lifetime_completeness():
    complete_summary, _ = normalize_history(_entry(changes=[], fully_observed=True, drops=0))
    partial_summary, _ = normalize_history(_entry(changes=[], fully_observed=False, drops=0))
    unknown_summary, _ = normalize_history(_entry(changes=[], fully_observed=None, drops=0))

    assert complete_summary["zero_change_interpretation"] == "no_reduction_recorded_over_fully_observed_lifetime"
    assert partial_summary["zero_change_interpretation"] == "no_reduction_recorded_but_history_not_fully_observed"
    assert unknown_summary["zero_change_interpretation"] == "no_reduction_recorded_completeness_unknown"


def test_price_increases_are_not_counted_as_reductions_and_count_mismatch_is_visible():
    summary, events = normalize_history(_entry(changes=[
        {"date": "2026-11-05", "old_price_eur": 12_500, "new_price_eur": 12_000},
        {"date": "2026-11-10", "old_price_eur": 12_000, "new_price_eur": 12_200},
    ], drops=1))

    assert summary["reduction_count"] == 1
    assert summary["increase_count"] == 1
    assert summary["reported_drop_count_matches_dated_reductions"] is True
    assert events[1]["change_eur"] == -200

    mismatch, _ = normalize_history(_entry(
        changes=[{"date": "2026-11-05", "old_price_eur": 12_500, "new_price_eur": 12_000}], drops=2
    ))
    assert mismatch["reported_drop_count_matches_dated_reductions"] is False


def test_unordered_or_unparseable_dates_are_flagged():
    summary, _ = normalize_history(_entry(changes=[
        {"date": "2026-11-15", "old_price_eur": 12_500, "new_price_eur": 12_000},
        {"date": "not-a-date", "old_price_eur": 12_000, "new_price_eur": 11_500},
        {"date": "2026-11-10", "old_price_eur": 11_500, "new_price_eur": 11_000},
    ], drops=3))

    assert summary["history_events_have_dates"] is False
    assert summary["history_event_dates_ordered"] is False
    assert summary["price_arithmetic_matches_history"] is False


def test_absent_event_array_is_not_misreported_as_zero_change():
    entry = _entry(changes=[], fully_observed=True, drops=0)
    del entry["history"]["price_changes"]
    summary, events = normalize_history(entry)

    assert summary["history_event_array_found"] is False
    assert summary["reduction_count"] == 0
    assert summary["zero_change_interpretation"] == "price_event_array_missing_or_unrecognized"
    assert summary["reported_drop_count_matches_dated_reductions"] is None
    assert events == []


def test_karoto_documented_history_field_names_are_normalized():
    entry = {
        "listing_id": "3ws68jjb0hzr",
        "candidate": {"listing_id": "3ws68jjb0hzr", "make": "Peugeot", "model": "208", "country": "DE"},
        "history": {
            "id": "3ws68jjb0hzr", "make": "Peugeot", "model": "208", "version": "1.2 100 Allure",
            "year": 2023, "mileage_km": 70000, "country": "DE", "seller_type": "pro",
            "published_on": "2026-11-05", "published_date_estimated": False,
            "first_seen_on": "2026-11-06", "last_seen_on": "2026-12-08", "status": "for_sale",
            "days_on_market": 34, "days_on_market_fully_observed": True,
            "first_asking_price_eur": 12500, "current_or_final_asking_price_eur": 10500,
            "price_drops": 5,
            "price_history": [
                {"on": "2026-11-13", "from_eur": 12500, "to_eur": 12000},
                {"on": "2026-11-19", "from_eur": 12000, "to_eur": 11500},
                {"on": "2026-11-27", "from_eur": 11500, "to_eur": 11000},
                {"on": "2026-12-02", "from_eur": 11000, "to_eur": 10900},
                {"on": "2026-12-08", "from_eur": 10900, "to_eur": 10500},
            ],
        },
    }

    summary, events = normalize_history(entry)

    assert summary["initial_price_eur"] == 12500
    assert summary["latest_price_eur"] == 10500
    assert summary["reduction_count"] == 5
    assert summary["total_advertised_reductions_eur"] == 2000
    assert summary["total_advertised_reductions_pct_initial"] == 16
    assert summary["mean_reduction_eur"] == 400
    assert summary["median_reduction_eur"] == 500
    assert summary["days_to_first_reduction_from_publication"] == 8
    assert summary["days_on_market_fully_observed"] is True
    assert summary["status"] == "for_sale"
    assert summary["price_arithmetic_matches_history"] is True
    assert summary["reported_drop_count_matches_dated_reductions"] is True
    assert summary["history_events_have_dates"] is True
    assert summary["history_event_dates_ordered"] is True
    assert len(events) == 5


def test_analysis_refuses_to_overwrite_existing_outputs(tmp_path):
    input_path = tmp_path / "histories.jsonl"
    input_path.write_text(json.dumps(_entry(changes=[])) + "\n", encoding="utf-8")
    output_dir = tmp_path / "processed"
    output_dir.mkdir()
    existing = output_dir / "listing_summary.csv"
    existing.write_text("preserve me", encoding="utf-8")

    with pytest.raises(FileExistsError):
        write_analysis(input_path, output_dir)

    assert existing.read_text(encoding="utf-8") == "preserve me"
