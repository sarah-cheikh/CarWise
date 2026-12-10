"""Tests for canonical vehicle choices shown in the Streamlit form."""

from __future__ import annotations

import pandas as pd

from app.utils import vehicle_catalog
from app.utils.vehicle_catalog import (
    build_vehicle_catalog,
    display_make,
    display_model,
    model_families_for_make,
)


def test_catalog_uses_only_observed_canonical_make_and_model_families():
    frame = pd.DataFrame({
        "make_clean": ["ford", "ford", "ford", "ford", "bmw", None, ""],
        "model_clean": ["focus", "focus", "fiesta", "andere", "3er", "focus", ""],
        "version": ["ST-Line", "Titanium", "Trend", "Other listing", "320d Touring", "Ignored", "Ignored"],
    })

    catalog = build_vehicle_catalog(frame, min_make_records=1)

    assert catalog == {"bmw": ("3er",), "ford": ("fiesta", "focus")}
    assert model_families_for_make(catalog, "ford") == ("fiesta", "focus")
    assert model_families_for_make(catalog, "not-a-make") == ()
    assert model_families_for_make(catalog, None) == ()


def test_catalog_display_names_do_not_change_canonical_keys():
    assert display_make("bmw") == "BMW"
    assert display_make("ford") == "Ford"
    assert display_model("focus") == "Focus"
    assert display_model("t-roc") == "T-Roc"


def test_catalog_loader_reads_only_lookup_columns_and_uses_cache(monkeypatch):
    calls = []

    def read_parquet(path, *, columns):
        calls.append((path, columns))
        return pd.DataFrame({"make_clean": ["ford"] * 20, "model_clean": ["focus"] * 20})

    monkeypatch.setattr(vehicle_catalog.pd, "read_parquet", read_parquet)
    vehicle_catalog._load_vehicle_catalog.clear()
    try:
        first = vehicle_catalog._load_vehicle_catalog("catalog-cache-test.parquet", 91, 101)
        second = vehicle_catalog._load_vehicle_catalog("catalog-cache-test.parquet", 91, 101)
        refreshed = vehicle_catalog._load_vehicle_catalog("catalog-cache-test.parquet", 92, 101)
    finally:
        vehicle_catalog._load_vehicle_catalog.clear()

    assert first == second == refreshed == {"ford": ("focus",)}
    assert calls == [
        ("catalog-cache-test.parquet", ["make_clean", "model_clean"]),
        ("catalog-cache-test.parquet", ["make_clean", "model_clean"]),
    ]
