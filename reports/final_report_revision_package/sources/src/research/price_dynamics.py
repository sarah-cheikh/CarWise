"""Offline normalization and quality checks for Karoto listing histories."""

from __future__ import annotations

import csv
import json
import statistics
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable


DATE_KEYS = ("date", "on", "changed_at", "changed_on", "occurred_at", "timestamp", "price_changed_on", "observed_at")
OLD_PRICE_KEYS = ("old_price_eur", "previous_price_eur", "from_price_eur", "old_price", "from_eur")
NEW_PRICE_KEYS = ("new_price_eur", "price_eur", "to_price_eur", "new_price", "to_eur")
EVENT_LIST_KEYS = ("price_changes", "price_history", "price_events", "price_drops", "changes", "events", "history", "prices")


def _as_float(value: Any) -> float | None:
    try:
        if value is None or isinstance(value, bool):
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def _first(mapping: dict[str, Any], names: Iterable[str]) -> Any:
    for name in names:
        if name in mapping and mapping[name] is not None:
            return mapping[name]
    return None


def _walk(value: Any):
    if isinstance(value, dict):
        yield value
        for nested in value.values():
            yield from _walk(nested)
    elif isinstance(value, list):
        for nested in value:
            yield from _walk(nested)


def _find_event_list(payload: dict[str, Any]) -> list[dict[str, Any]] | None:
    for key in EVENT_LIST_KEYS:
        for node in _walk(payload):
            candidate = node.get(key)
            if isinstance(candidate, list) and all(isinstance(item, dict) for item in candidate):
                if not candidate or any(_first(item, DATE_KEYS) is not None for item in candidate):
                    return candidate
    return None


def _parse_datetime(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    normalized = value.strip().replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(normalized)
        # API date-only values and timestamps without an offset are treated as UTC
        # for ordering arithmetic; source timezone semantics remain unverified.
        return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed
    except ValueError:
        return None


def _nested_listing(payload: dict[str, Any]) -> dict[str, Any]:
    for key in ("listing", "vehicle", "car"):
        candidate = payload.get(key)
        if isinstance(candidate, dict):
            return candidate
    return payload


def normalize_history(entry: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Return one listing summary and dated event rows from raw JSONL entry."""
    payload = entry.get("history") if isinstance(entry.get("history"), dict) else entry
    listing = _nested_listing(payload)
    candidate = entry.get("candidate") if isinstance(entry.get("candidate"), dict) else {}
    def get(names):
        for source in (listing, payload, candidate):
            value = _first(source, names)
            if value is not None:
                return value
        return None

    event_list = _find_event_list(payload)
    events = event_list or []
    rows: list[dict[str, Any]] = []
    prior = _as_float(get(("initial_price_eur", "first_price_eur", "first_asking_price_eur", "initial_price")))
    for index, event in enumerate(events):
        date_value = _first(event, DATE_KEYS)
        old_price = _as_float(_first(event, OLD_PRICE_KEYS))
        new_price = _as_float(_first(event, NEW_PRICE_KEYS))
        if new_price is None:
            new_price = _as_float(event.get("price"))
        if old_price is None:
            old_price = prior
        rows.append({
            "listing_id": get(("id", "listing_id")) or entry.get("listing_id"),
            "event_index": index,
            "event_date": date_value,
            "old_price_eur": old_price,
            "new_price_eur": new_price,
            "change_eur": old_price - new_price if old_price is not None and new_price is not None else None,
            "event_type": event.get("type") or event.get("event_type"),
        })
        prior = new_price if new_price is not None else prior

    reductions = [row for row in rows if row["change_eur"] is not None and row["change_eur"] > 0]
    increases = [row for row in rows if row["change_eur"] is not None and row["change_eur"] < 0]
    initial = _as_float(get(("initial_price_eur", "first_price_eur", "first_asking_price_eur", "initial_price")))
    latest = _as_float(get(("current_price_eur", "final_price_eur", "current_or_final_asking_price_eur", "latest_price_eur", "last_price_eur", "price_eur", "current_price")))
    if latest is None and rows:
        latest = rows[-1]["new_price_eur"]
    reduction_total = sum(row["change_eur"] for row in reductions)
    all_event_dates = [_parse_datetime(row["event_date"]) for row in rows]
    event_dates = [_parse_datetime(row["event_date"]) for row in reductions]
    event_dates = [date for date in event_dates if date is not None]
    publication_date = _parse_datetime(get(("published_on", "publication_date", "published_at")))
    first_seen = _parse_datetime(get(("first_seen_at", "first_seen_on", "first_seen")))
    last_seen = _parse_datetime(get(("last_seen_at", "last_seen_on", "last_seen", "delisted_at", "removed_at")))
    duration = _as_float(get(("days_on_market", "observed_days_on_market")))
    if duration is None and first_seen and last_seen:
        duration = (last_seen - first_seen).total_seconds() / 86400
    publication_to_last_seen = (last_seen - publication_date).total_seconds() / 86400 if last_seen and publication_date else None
    intervals = [(b - a).total_seconds() / 86400 for a, b in zip(event_dates, event_dates[1:])]
    reported_drops = _as_float(get(("price_drops", "number_of_drops", "drop_count", "reported_price_drops")))
    fully_observed = get(("days_on_market_fully_observed",))
    if reductions:
        zero_change_interpretation = "observed_reductions_present"
    elif event_list is None:
        zero_change_interpretation = "price_event_array_missing_or_unrecognized"
    elif fully_observed is True:
        zero_change_interpretation = "no_reduction_recorded_over_fully_observed_lifetime"
    elif fully_observed is False:
        zero_change_interpretation = "no_reduction_recorded_but_history_not_fully_observed"
    else:
        zero_change_interpretation = "no_reduction_recorded_completeness_unknown"
    first_event_price = rows[0]["old_price_eur"] if rows else None
    last_event_price = rows[-1]["new_price_eur"] if rows else None
    arithmetic_checks = []
    if initial is not None and first_event_price is not None:
        arithmetic_checks.append(abs(initial - first_event_price) <= 1)
    if latest is not None and last_event_price is not None:
        arithmetic_checks.append(abs(latest - last_event_price) <= 1)
    valid_event_dates = [date for date in all_event_dates if date is not None]
    summary = {
        "listing_id": get(("id", "listing_id")) or entry.get("listing_id"),
        "make": get(("make",)), "model": get(("model",)), "version": get(("version",)),
        "country": get(("country",)), "year": get(("year", "reg_year")),
        "mileage_km": get(("mileage_km",)), "seller_type": get(("seller_type",)),
        "publication_date": get(("published_on", "publication_date", "published_at")),
        "publication_date_estimated": get(("publication_date_estimated", "published_date_estimated", "published_on_estimated", "publication_estimated", "publication_date_is_estimated")),
        "first_seen_at": get(("first_seen_at", "first_seen_on", "first_seen")),
        "last_seen_at": get(("last_seen_at", "last_seen_on", "last_seen", "delisted_at", "removed_at")),
        "days_on_market": duration,
        "publication_to_last_seen_days": publication_to_last_seen,
        "days_on_market_duration_difference": duration - publication_to_last_seen if duration is not None and publication_to_last_seen is not None else None,
        "days_on_market_matches_publication_window": abs(duration - publication_to_last_seen) <= 1.5 if duration is not None and publication_to_last_seen is not None else None,
        "days_on_market_fully_observed": fully_observed,
        "initial_price_eur": initial, "latest_price_eur": latest,
        "net_change_eur": initial - latest if initial is not None and latest is not None else None,
        "total_advertised_reductions_eur": reduction_total,
        "total_advertised_reductions_pct_initial": reduction_total / initial * 100 if initial and initial > 0 else None,
        "net_change_pct_initial": (initial - latest) / initial * 100 if initial and latest is not None and initial > 0 else None,
        "dated_price_event_count": len(rows), "reduction_count": len(reductions),
        "increase_count": len(increases), "reported_price_drops": reported_drops,
        "zero_change_interpretation": zero_change_interpretation,
        "mean_reduction_eur": statistics.mean(row["change_eur"] for row in reductions) if reductions else None,
        "median_reduction_eur": statistics.median(row["change_eur"] for row in reductions) if reductions else None,
        "first_reduction_date": reductions[0]["event_date"] if reductions else None,
        "days_to_first_reduction_from_publication": (event_dates[0] - publication_date).total_seconds() / 86400 if event_dates and publication_date else None,
        "mean_days_between_reductions": statistics.mean(intervals) if intervals else None,
        "reduction_frequency_per_observed_day": len(reductions) / duration if duration and duration > 0 else None,
        "status": get(("status", "listing_status")),
        "same_car_other_removal_id": get(("same_car_other_removal_id",)),
        "price_arithmetic_matches_history": all(arithmetic_checks) if arithmetic_checks else None,
        "reported_drop_count_matches_dated_reductions": None if reported_drops is None or event_list is None else int(reported_drops) == len(reductions),
        "history_event_array_found": event_list is not None,
        "history_events_have_dates": event_list is not None and all(_parse_datetime(row["event_date"]) is not None for row in rows),
        "history_event_dates_ordered": event_list is not None and all(
            a <= b for a, b in zip(valid_event_dates, valid_event_dates[1:])
        ),
        "history_event_count": len(rows),
    }
    return summary, rows


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def write_analysis(input_path: Path, output_dir: Path) -> tuple[int, int]:
    entries = load_jsonl(input_path)
    summaries, events = [], []
    for entry in entries:
        summary, listing_events = normalize_history(entry)
        summaries.append(summary)
        events.extend(listing_events)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_files = [output_dir / "listing_summary.csv", output_dir / "price_events.csv", output_dir / "quality_checks.json"]
    existing = [path.name for path in output_files if path.exists()]
    if existing:
        raise FileExistsError(f"Refusing to overwrite existing analysis outputs: {', '.join(existing)}")
    for filename, rows in (("listing_summary.csv", summaries), ("price_events.csv", events)):
        columns = list(rows[0]) if rows else []
        with (output_dir / filename).open("w", encoding="utf-8", newline="") as stream:
            if columns:
                writer = csv.DictWriter(stream, fieldnames=columns)
                writer.writeheader()
                writer.writerows(rows)
    (output_dir / "quality_checks.json").write_text(json.dumps({
        "listings": len(summaries),
        "duplicate_listing_ids": len(summaries) - len({row.get("listing_id") for row in summaries}),
        "histories_with_dated_events": sum(row["dated_price_event_count"] > 0 for row in summaries),
        "histories_with_any_reduction": sum(row["reduction_count"] > 0 for row in summaries),
        "all_event_dates_parse": all(row["history_events_have_dates"] for row in summaries),
        "all_event_dates_ordered": all(row["history_event_dates_ordered"] for row in summaries),
        "listing_duration_match_count": sum(row.get("days_on_market_matches_publication_window") is True for row in summaries),
        "listing_duration_mismatch_count": sum(row.get("days_on_market_matches_publication_window") is False for row in summaries),
        "listing_duration_uncheckable_count": sum(row.get("days_on_market_matches_publication_window") is None for row in summaries),
        "price_arithmetic_match_count": sum(row["price_arithmetic_matches_history"] is True for row in summaries),
        "price_arithmetic_mismatch_count": sum(row["price_arithmetic_matches_history"] is False for row in summaries),
        "price_arithmetic_uncheckable_count": sum(row["price_arithmetic_matches_history"] is None for row in summaries),
        "drop_count_match_count": sum(row["reported_drop_count_matches_dated_reductions"] is True for row in summaries),
        "drop_count_mismatch_count": sum(row["reported_drop_count_matches_dated_reductions"] is False for row in summaries),
        "drop_count_uncheckable_count": sum(row["reported_drop_count_matches_dated_reductions"] is None for row in summaries),
        "history_event_array_found_count": sum(bool(row["history_event_array_found"]) for row in summaries),
        "status_counts": _value_counts(row.get("status") for row in summaries),
        "completeness_flag_counts": _value_counts(row.get("days_on_market_fully_observed") for row in summaries),
        "interpretation": "Descriptive advertised-price/listing-history audit only; not transaction prices or model validation.",
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    return len(summaries), len(events)


def _value_counts(values: Iterable[Any]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for value in values:
        label = "null" if value is None else str(value)
        counts[label] = counts.get(label, 0) + 1
    return counts


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="JSONL file emitted by the PowerShell collector")
    parser.add_argument("output_dir", type=Path, help="Directory for normalized CSV and QA JSON")
    args = parser.parse_args()
    listing_count, event_count = write_analysis(args.input, args.output_dir)
    print(f"Normalized {listing_count} listing histories and {event_count} dated price events.")
