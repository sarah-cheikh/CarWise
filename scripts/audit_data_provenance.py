"""Create a read-only, checksummed inventory of the local CarWise Parquet data."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import pyarrow.parquet as pq


ROOT = Path(__file__).resolve().parents[1]
DATA_FILES = (
    Path("data/raw/train-00000-of-00001 (1).parquet"),
    Path("data/processed/d2_cleaned.parquet"),
    Path("data/processed/module2_transactions.parquet"),
    Path("data/processed/similarity_pool.parquet"),
)
SUMMARY_COLUMNS = (
    "id",
    "price_eur",
    "previous_price_eur",
    "seller_country",
    "mileage_km",
    "power_hp",
    "first_seen_at",
    "last_verified_at",
    "first_registration",
    "first_registration_date",
    "listing_group_id",
    "normalized_listing_group_id",
)
REGISTRATION_DATE_FORMATS = (
    (r"\d{4}-\d{2}-\d{2}", "%Y-%m-%d"),
    (r"\d{2}/\d{4}", "%m/%Y"),
    (r"\d{2}\.\d{4}", "%m.%Y"),
    (r"\d{2}-\d{4}", "%m-%Y"),
)


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    """Return a streaming SHA-256 without loading the file into memory."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _column_footer_summary(parquet: pq.ParquetFile, column: str) -> dict[str, Any]:
    field_index = parquet.schema_arrow.get_field_index(column)
    null_count = 0
    null_count_complete = True
    minima: list[Any] = []
    maxima: list[Any] = []
    for group_index in range(parquet.metadata.num_row_groups):
        stats = parquet.metadata.row_group(group_index).column(field_index).statistics
        if stats is None or stats.null_count is None:
            null_count_complete = False
        else:
            null_count += int(stats.null_count)
        if stats is not None and stats.has_min_max:
            minima.append(stats.min)
            maxima.append(stats.max)

    # Parquet statistics for string fields are lexicographic and are reported as
    # such; the source notebook's explicit parse supplies the UTC-normalized dates.
    return {
        "null_count": null_count if null_count_complete else None,
        "null_count_source": "parquet_row_group_statistics" if null_count_complete else "unavailable",
        "footer_min": min(minima).isoformat() if minima and hasattr(min(minima), "isoformat") else (str(min(minima)) if minima else None),
        "footer_max": max(maxima).isoformat() if maxima and hasattr(max(maxima), "isoformat") else (str(max(maxima)) if maxima else None),
        "footer_extrema_note": "Parquet footer values; string extrema are lexicographic, not parsed dates.",
    }


def inventory_file(relative_path: Path) -> dict[str, Any]:
    path = ROOT / relative_path
    if not path.is_file():
        return {"path": relative_path.as_posix(), "status": "missing"}

    parquet = pq.ParquetFile(path)
    schema = parquet.schema_arrow
    summaries = {
        name: _column_footer_summary(parquet, name)
        for name in SUMMARY_COLUMNS
        if name in schema.names
    }
    return {
        "path": relative_path.as_posix(),
        "status": "present",
        "size_bytes": path.stat().st_size,
        "sha256": sha256_file(path),
        "row_count": parquet.metadata.num_rows,
        "column_count": len(schema),
        "row_group_count": parquet.metadata.num_row_groups,
        "schema": [{"name": field.name, "type": str(field.type)} for field in schema],
        "selected_column_summaries": summaries,
    }


def scan_timestamp_columns(
    path: Path,
    columns: tuple[str, ...] = ("first_seen_at", "last_verified_at", "first_registration", "source_site"),
    *,
    batch_size: int = 100_000,
) -> dict[str, Any]:
    """Parse selected raw timestamp-like fields in bounded-memory batches.

    Naive `first_seen_at` and `last_verified_at` values are interpreted as UTC
    only to make a consistent range report; the source timezone is not known.
    """
    parquet = pq.ParquetFile(path)
    selected = tuple(column for column in columns if column in parquet.schema_arrow.names)
    summary: dict[str, dict[str, Any]] = {
        column: {"row_count": 0, "null_count": 0, "blank_count": 0, "parse_count": 0, "parse_failures_nonblank": 0, "min_utc_assumption": None, "max_utc_assumption": None}
        for column in selected
        if column != "source_site"
    }
    if "first_registration" in summary:
        summary["first_registration"]["future_registration_date_count"] = 0
    for batch in parquet.iter_batches(columns=list(selected), batch_size=batch_size):
        frame = batch.to_pandas()
        for column in selected:
            source = frame[column]
            blank = source.astype("string").str.strip().eq("").fillna(False)
            if column == "first_registration":
                raw_text = source.astype("string").str.strip()
                parsed = pd.Series(pd.NaT, index=source.index, dtype="datetime64[ns]")
                for pattern, date_format in REGISTRATION_DATE_FORMATS:
                    mask = raw_text.str.fullmatch(pattern).fillna(False) & parsed.isna()
                    if mask.any():
                        parsed.loc[mask] = pd.to_datetime(raw_text.loc[mask], format=date_format, errors="coerce")
            else:
                if column == "source_site":
                    continue
                parsed = pd.to_datetime(source, format="%Y-%m-%d %H:%M:%S", errors="coerce", utc=True)
            record = summary[column]
            record["row_count"] += int(len(source))
            record["null_count"] += int(source.isna().sum())
            record["blank_count"] += int(blank.sum())
            record["parse_count"] += int(parsed.notna().sum())
            record["parse_failures_nonblank"] += int((parsed.isna() & source.notna() & ~blank).sum())
            if parsed.notna().any():
                minimum = parsed.min().isoformat()
                maximum = parsed.max().isoformat()
                if record["min_utc_assumption"] is None or minimum < record["min_utc_assumption"]:
                    record["min_utc_assumption"] = minimum
                if record["max_utc_assumption"] is None or maximum > record["max_utc_assumption"]:
                    record["max_utc_assumption"] = maximum
        if all(column in frame for column in ("first_registration", "first_seen_at", "source_site")):
            site = frame["source_site"].astype("string").str.strip().str.lower()
            registration = pd.Series(pd.NaT, index=frame.index, dtype="datetime64[ns]")
            raw_registration = frame["first_registration"].astype("string").str.strip()
            for pattern, date_format in REGISTRATION_DATE_FORMATS:
                mask = raw_registration.str.fullmatch(pattern).fillna(False) & registration.isna()
                if mask.any():
                    registration.loc[mask] = pd.to_datetime(raw_registration.loc[mask], format=date_format, errors="coerce")
            registration_utc = registration.dt.tz_localize("UTC")
            first_seen_utc = pd.to_datetime(frame["first_seen_at"], format="%Y-%m-%d %H:%M:%S", errors="coerce", utc=True)
            excluded_sites = site.isin(["marktplaats", "willhaben"])
            future = (registration_utc.notna() & first_seen_utc.notna() & (registration_utc > first_seen_utc) & ~excluded_sites)
            summary["first_registration"]["future_registration_date_count"] += int(future.sum())
    for column, record in summary.items():
        record["timezone_assumption"] = "naive strings parsed with utc=True; source timezone unverified"
        record["meaning"] = (
            "vehicle registration attribute, not a listing event"
            if column == "first_registration"
            else "source event semantics unverified; field name does not prove publication time"
        )
        if column == "first_registration":
            record["timezone_assumption"] = "date-only parse; no timezone applies"
            record["parse_formats"] = [date_format for _, date_format in REGISTRATION_DATE_FORMATS]
            record["future_date_comparison"] = "compared with first_seen_at after UTC localization; marktplaats/willhaben dates masked as in production preprocessing"
    return summary


def reconcile_counts(
    raw_rows: int | None,
    processed_rows: int | None,
    raw_feed_errors: int | None,
    processed_feed_errors: int | None,
) -> dict[str, Any]:
    """Return explicit row and feed-flag deltas without inventing explanations."""
    return {
        "raw_rows": raw_rows,
        "processed_rows": processed_rows,
        "processed_minus_raw_rows": processed_rows - raw_rows if raw_rows is not None and processed_rows is not None else None,
        "row_delta_explanation": "unresolved; no row-level transformation manifest or exclusion list is checked in",
        "raw_feed_error_count": raw_feed_errors,
        "processed_feed_error_count": processed_feed_errors,
        "processed_minus_raw_feed_errors": processed_feed_errors - raw_feed_errors if raw_feed_errors is not None and processed_feed_errors is not None else None,
        "feed_error_delta_explanation": "unresolved; the deterministic rule applies to different local file populations",
    }
def build_provenance_record() -> dict[str, Any]:
    files = [inventory_file(path) for path in DATA_FILES]
    by_path = {entry["path"]: entry for entry in files}
    raw = by_path.get(DATA_FILES[0].as_posix(), {})
    processed = by_path.get(DATA_FILES[1].as_posix(), {})
    raw_rows = raw.get("row_count")
    processed_rows = processed.get("row_count")
    raw_timestamps = scan_timestamp_columns(ROOT / DATA_FILES[0]) if raw.get("status") == "present" else {}
    return {
        "schema_version": "1.0",
        "audit_created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "audit_method": "Parquet footer/schema inspection and streaming SHA-256; no model or notebook execution.",
        "upstream": {
            "recorded_reference": "https://huggingface.co/datasets/KTHESAT/european-used-cars-100k-sample",
            "revision": None,
            "retrieval_timestamp": None,
            "license_recorded_locally": "CC-BY-NC-4.0",
            "license_applicability_to_local_snapshot": "unverified",
            "notes": [
                "The repository README names this upstream dataset, but no immutable revision or retrieval receipt is present.",
                "The current public card's displayed schema/size differs from the local 2M-row files; do not infer an exact source revision.",
            ],
        },
        "files": files,
        "reconciliation": {
            **reconcile_counts(raw_rows, processed_rows, 89, 83),
            "verified_feed_error_counts": {
                "raw_reported": 89,
                "processed_reported": 83,
                "delta_processed_minus_raw": -6,
                "status": "unresolved; rules are deterministic, but the changed row populations have not been reconciled",
                "source": "notebooks/data_preparation/02_cleaning_and_preprocessing.ipynb saved output and reports/MODULE1_EXPERIMENT_LOG.md",
            },
            "extreme_price_rule": {
                "rule": "flag price == 999999 EUR or price > 1000000 EUR for non-exotic makes/models; retain recognized exotic/hypercar cases",
                "implementation": "src/models/baselines.py::identify_verified_feed_errors",
                "effect": "83 rows excluded from the processed-data Module 1 population; raw file's prior audit reported 89",
                "generic_iqr_trimming": False,
            },
        },
        "target_and_time_semantics": {
            "target_column": "price_eur",
            "target_description": "advertised listing price; not a completed transaction price",
            "currency_column": None,
            "currency_assumption": "EUR from field name and repository documentation; conversion/provenance not independently verified",
            "timestamps": {
                "first_seen_at": {
                    "meaning": "source semantics unverified; repository notebook calls these collection dates",
                    **raw_timestamps.get("first_seen_at", {}),
                },
                "last_verified_at": {
                    "meaning": "verification/collection marker by field name; upstream definition unverified",
                    **raw_timestamps.get("last_verified_at", {}),
                },
                "first_registration": {
                    "meaning": "vehicle registration field, not listing publication/collection time",
                    **raw_timestamps.get("first_registration", {}),
                    "parse_count_caveat": "mixed registration formats; generic parser count is not a comprehensive invalid-date count",
                },
                "first_registration_date": {
                    "meaning": "derived parsed registration date; not listing publication/collection time",
                    "implementation": "src/data/clean_and_normalize.py::_parse_first_registration",
                    "processed_footer_max": "2026-12-01T00:00:00",
                    "future_registration_date_count_vs_first_seen": raw_timestamps.get("first_registration", {}).get("future_registration_date_count"),
                    "suspicious_value": "the processed registration-date maximum is later than all recorded first_seen_at values; future-registration rows are counted using the production site-masking policy",
                },
            },
            "temporal_evaluation": {
                "current_snapshot_supports_defensible_chronological_future_market_evaluation": False,
                "future_unseen_listings_evaluation": False,
                "same_physical_vehicle_price_tracking": False,
                "longitudinal_depreciation": False,
                "reason": "single snapshot; only about 25 days of unverified observation dates; no timestamped price trajectory or persistent vehicle identity",
            },
        },
        "transformation_lineage": {
            "cleaning_implementation": "src/data/clean_and_normalize.py::clean_and_normalize",
            "training_input": "data/processed/d2_cleaned.parquet",
            "raw_to_processed_reproduction": "not established: the notebook's in-memory raw normalization preserves 2,003,645 rows and does not write the processed file",
        },
    }


def serialize_provenance_record(record: dict[str, Any]) -> str:
    """Serialize a fixed provenance record in a stable JSON representation."""
    return json.dumps(record, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "reports/data/carewise_dataset_provenance_v1.json",
        help="Output JSON path (must not exist unless --overwrite is supplied).",
    )
    parser.add_argument("--overwrite", action="store_true", help="Replace the requested output file.")
    args = parser.parse_args()
    output = args.output if args.output.is_absolute() else ROOT / args.output
    if output.exists() and not args.overwrite:
        parser.error(f"refusing to overwrite existing output: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    payload = serialize_provenance_record(build_provenance_record())
    if args.overwrite:
        output.write_text(payload, encoding="utf-8")
    else:
        with output.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(payload)
    print(output.relative_to(ROOT).as_posix())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
