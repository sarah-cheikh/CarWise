"""Cached, canonical make/model choices for the vehicle analysis form."""

from __future__ import annotations

from pathlib import Path
import re

import pandas as pd
import streamlit as st


DEFAULT_POOL_PATH = Path(__file__).resolve().parents[2] / "data" / "processed" / "similarity_pool.parquet"
_GENERIC_FAMILY_LABELS = {
    "andere", "other", "sonstige", "otros", "hybrid", "benzin", "diesel",
    "petrol", "electric", "electricity", "phev", "bev", "suv", "cabrio",
    "limousine", "coupe", "van", "oldtimer",
}
_NUMERIC_LABEL = re.compile(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)")
_DECIMAL_MODEL_LABEL = re.compile(r"[+-]?\d+\.\d+")
MIN_MAKE_RECORDS = 20


def _clean_family_label(value: object, *, field: str) -> str | None:
    """Keep valid canonical text without converting numeric/missing values to strings."""
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text or text.casefold() in {"nan", "none", "null", "<na>", "n/a", "na"}:
        return None
    if len(text) < 2:
        return None
    if any(ord(char) < 32 for char in text) or "," in text:
        return None
    if field == "make" and _NUMERIC_LABEL.fullmatch(text):
        return None
    # Integer labels are real canonical model families in this pool (for
    # example 911, 2008, and 500); decimal-only labels are engine/trim debris.
    if field == "model" and _DECIMAL_MODEL_LABEL.fullmatch(text):
        return None
    return text


def build_vehicle_catalog(frame: pd.DataFrame, min_make_records: int = MIN_MAKE_RECORDS) -> dict[str, tuple[str, ...]]:
    """Build deterministic make-to-model-family options from canonical pool columns."""
    required = {"make_clean", "model_clean"}
    if not required.issubset(frame.columns):
        missing = sorted(required - set(frame.columns))
        raise ValueError(f"The vehicle pool is missing catalog columns: {missing}")

    # The parquet schema stores both columns as strings, but the data includes
    # numeric and malformed strings. Keep row values as-is until validated.
    pairs = frame.loc[:, ["make_clean", "model_clean"]].copy()
    pairs["make_clean"] = pairs["make_clean"].map(lambda value: _clean_family_label(value, field="make"))
    pairs["model_clean"] = pairs["model_clean"].map(lambda value: _clean_family_label(value, field="model"))
    pairs = pairs.dropna(subset=["make_clean", "model_clean"])
    pairs = pairs[
        ~pairs["make_clean"].str.casefold().isin(_GENERIC_FAMILY_LABELS)
        & ~pairs["model_clean"].str.casefold().isin(_GENERIC_FAMILY_LABELS)
    ]
    make_counts = pairs["make_clean"].value_counts()
    pairs = pairs[pairs["make_clean"].isin(make_counts[make_counts >= min_make_records].index)]
    catalog: dict[str, tuple[str, ...]] = {}
    for make, models in pairs.groupby("make_clean", sort=True)["model_clean"]:
        catalog[make] = tuple(sorted(set(models), key=str.casefold))
    return catalog


def model_families_for_make(catalog: dict[str, tuple[str, ...]], make: str | None) -> tuple[str, ...]:
    """Return only canonical family keys listed for the selected canonical make."""
    return tuple(catalog.get(make, ())) if make is not None else ()


@st.cache_data(show_spinner=False)
def _load_vehicle_catalog(path: str, modified_ns: int, size_bytes: int) -> dict[str, tuple[str, ...]]:
    """Read only the two canonical columns once per pool version and process."""
    del modified_ns, size_bytes  # Included in Streamlit's cache key for invalidation.
    frame = pd.read_parquet(path, columns=["make_clean", "model_clean"])
    return build_vehicle_catalog(frame)


def get_vehicle_catalog(pool_path: str | Path | None = None) -> dict[str, tuple[str, ...]]:
    """Return cached canonical families without loading the complete serving pool."""
    path = Path(pool_path) if pool_path is not None else DEFAULT_POOL_PATH
    path = path.resolve()
    try:
        stat = path.stat()
    except OSError as exc:
        raise FileNotFoundError(f"Vehicle model choices are unavailable because the listing pool cannot be read: {path}") from exc
    return _load_vehicle_catalog(str(path), stat.st_mtime_ns, stat.st_size)


def display_make(make: str) -> str:
    """Format a canonical make key for display without changing its value."""
    value = str(make).strip()
    known = {"bmw": "BMW", "mg": "MG", "ds": "DS", "byd": "BYD"}
    return known.get(value.casefold(), value.title())


def display_model(model: str) -> str:
    """Format a canonical family key for display; never adds trim/version text."""
    return str(model).strip().title()
