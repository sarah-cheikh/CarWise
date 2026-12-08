"""Focused synthetic unit tests for CarWise Module 2 preparation and FP-Growth."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.association_rules.mine_rules import (
    build_boolean_matrix,
    mine_subset,
    prepare_within_brand_subset,
)
from src.association_rules.prepare_transactions import (
    GLOBAL_ITEM_COLS,
    WITHIN_BRAND_ITEM_COLS,
    discretize_transactions,
    prepare_transactions_from_df,
    select_group_representatives,
)
from src.association_rules.run_module2_development import (
    _filter_price_antecedent_rules,
    _rank_nonprice_for_export,
)


def _make_raw_row(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "id": "id_1",
        "source_site": "autoscout",
        "seller_country": "DE",
        "make": "Volkswagen",
        "model": "Golf",
        "model_group": "Golf",
        "version": "1.5 TSI",
        "price_eur": 20_000.0,
        "previous_price_eur": 20_500.0,
        "price_evaluation": "Fairer Preis",
        "mileage_km": 30_000.0,
        "first_registration": "05/2023",
        "reg_year": 2023,
        "power_hp": 150.0,
        "fuel": "Benzin",
        "transmission": "Automatik",
        "body_type": "Limousine",
        "color": "Schwarz",
        "drive_type": None,
        "doors": np.nan,
        "seats": np.nan,
        "seller_city": "Berlin",
        "images_count": 10,
        "accident_free": 1.0,
        "first_seen_at": "2026-10-05 10:00:00",
        "last_verified_at": "2026-10-06T12:00:00Z",
    }
    base.update(overrides)
    return base


def test_bin_boundaries_and_invalid_numeric_flagging() -> None:
    df = pd.DataFrame(
        [
            # Exact lower/upper boundaries
            {"normalized_listing_group_id": 1, "make_clean": "vw", "model_clean": "golf", "vehicle_age": 0.0, "mileage_km": 0.0, "power_hp": 100.0, "price_eur": 10_000.0, "fuel_std": "petrol", "transmission_std": "manual", "body_type_std": "sedan", "seller_country": "DE"},
            {"normalized_listing_group_id": 2, "make_clean": "vw", "model_clean": "golf", "vehicle_age": 1.0, "mileage_km": 100.0, "power_hp": 125.0, "price_eur": 20_000.0, "fuel_std": "petrol", "transmission_std": "manual", "body_type_std": "sedan", "seller_country": "DE"},
            {"normalized_listing_group_id": 3, "make_clean": "vw", "model_clean": "golf", "vehicle_age": 3.0, "mileage_km": 10_000.0, "power_hp": 150.0, "price_eur": 35_000.0, "fuel_std": "petrol", "transmission_std": "manual", "body_type_std": "sedan", "seller_country": "DE"},
            {"normalized_listing_group_id": 4, "make_clean": "vw", "model_clean": "golf", "vehicle_age": 5.0, "mileage_km": 60_000.0, "power_hp": 200.0, "price_eur": 60_000.0, "fuel_std": "petrol", "transmission_std": "manual", "body_type_std": "sedan", "seller_country": "DE"},
            {"normalized_listing_group_id": 5, "make_clean": "vw", "model_clean": "golf", "vehicle_age": 7.0, "mileage_km": 150_000.0, "power_hp": 300.0, "price_eur": 100_000.0, "fuel_std": "petrol", "transmission_std": "manual", "body_type_std": "sedan", "seller_country": "DE"},
            # Invalid negative age, negative mileage, zero power_hp, and missing strings
            {"normalized_listing_group_id": 6, "make_clean": "vw", "model_clean": "golf", "vehicle_age": -1.0, "mileage_km": -50.0, "power_hp": 0.0, "price_eur": 9_999.0, "fuel_std": "", "transmission_std": "unknown", "body_type_std": None, "seller_country": "DE"},
        ]
    )
    tx, audit = discretize_transactions(df, top_n_makes=15, min_country_count=1)

    assert tx["age_band"].astype(object).tolist() == ["0-1", "0-1", "2-3", "4-5", "6-7", np.nan]
    assert tx["mileage_band"].astype(object).tolist() == ["0-100", "0-100", "101-10k", "30k-60k", "100k-150k", np.nan]
    assert tx["power_band"].astype(object).tolist() == ["<=100", "101-125", "126-150", "151-200", "201-300", np.nan]
    assert tx["price_band"].astype(object).tolist() == ["10k-20k", "20k-35k", "35k-60k", "60k-100k", ">=100k", "<10k"]

    # Invalid values flagged and not silently binned; missing tokens omitted (NaN)
    assert audit["invalid_negative_or_nonfinite_age"] == 1
    assert audit["invalid_mileage"] == 1
    assert audit["invalid_power_hp"] == 1
    assert pd.isna(tx.loc[5, "fuel_std"])
    assert pd.isna(tx.loc[5, "transmission_std"])
    assert pd.isna(tx.loc[5, "body_type_std"])


def test_representative_selection_completeness_tiebreak_and_exclusions() -> None:
    # Group 10: row b has higher completeness on COMPLETENESS_COLS than row a, even though
    # row a has doors/seats/accident_free populated.
    df = pd.DataFrame(
        [
            {"id": "id_02", "normalized_listing_group_id": 10, "power_hp": np.nan, "body_type_std": "sedan", "fuel_std": "petrol", "transmission_std": "manual", "seller_country": "NL", "doors": 5, "seats": 5, "accident_free": 1.0, "source_site": "marktplaats", "price_eur": 15000},
            {"id": "id_03", "normalized_listing_group_id": 10, "power_hp": 150.0, "body_type_std": "sedan", "fuel_std": "petrol", "transmission_std": "manual", "seller_country": "DE", "doors": np.nan, "seats": np.nan, "accident_free": np.nan, "source_site": "mobilede", "price_eur": 15000},
            # Group 20: equal completeness -> tie-break by ascending id ("id_01" < "id_04")
            {"id": "id_04", "normalized_listing_group_id": 20, "power_hp": 120.0, "body_type_std": "suv_offroad", "fuel_std": "diesel", "transmission_std": "automatic", "seller_country": "DE", "doors": 5, "seats": 5, "accident_free": 1.0, "source_site": "autoscout", "price_eur": 25000},
            {"id": "id_01", "normalized_listing_group_id": 20, "power_hp": 120.0, "body_type_std": "suv_offroad", "fuel_std": "diesel", "transmission_std": "automatic", "seller_country": "DE", "doors": np.nan, "seats": np.nan, "accident_free": np.nan, "source_site": "mobilede", "price_eur": 25000},
        ]
    )
    rep_1 = select_group_representatives(df)
    rep_2 = select_group_representatives(df.iloc[::-1])  # Reversed input order

    assert rep_1["id"].tolist() == ["id_03", "id_01"]
    assert rep_2["id"].tolist() == ["id_03", "id_01"]
    assert rep_1["normalized_listing_group_id"].is_unique


def test_prepare_transactions_feed_errors_singletons_and_schema() -> None:
    rows = [
        # Two duplicate rows forming 1 candidate group
        _make_raw_row(id="c1", source_site="autoscout", power_hp=150.0),
        _make_raw_row(id="c2", source_site="marktplaats", power_hp=np.nan),
        # Two rows with missing model -> must remain 2 independent singletons
        _make_raw_row(id="c3", model=None, price_eur=18_000.0),
        _make_raw_row(id="c4", model=None, price_eur=18_000.0),
        # One verified feed error -> must be excluded
        _make_raw_row(id="c5", make="Volkswagen", model="Polo", price_eur=999_999.0),
    ]
    tx, audit = prepare_transactions_from_df(pd.DataFrame(rows), top_n_makes=15, min_country_count=1)

    assert audit["counts"]["original_rows"] == 5
    assert audit["counts"]["verified_feed_errors_excluded"] == 1
    assert audit["counts"]["filtered_rows_before_dedup"] == 4
    assert audit["counts"]["final_transactions"] == 3
    assert tx["normalized_listing_group_id"].is_unique

    # Excluded columns must not appear
    for forbidden in ("source_site", "id", "previous_price_eur", "price_evaluation", "doors", "seats", "accident_free"):
        assert forbidden not in tx.columns

    # All global item columns present, model_clean kept only as metadata
    assert set(GLOBAL_ITEM_COLS).issubset(tx.columns)
    assert "model_clean" in tx.columns


def test_within_brand_filtering_and_synthetic_support_confidence_lift() -> None:
    # Build 10 deterministic synthetic transactions to verify exact support, confidence, lift
    # 6 transactions: fuel=petrol & age=0-1 -> price=20k-35k (all 6)
    # 2 transactions: fuel=diesel & age=6-7 -> price=10k-20k
    # 2 transactions: fuel=diesel & age=0-1 -> price=35k-60k
    rows = []
    for i in range(6):
        rows.append(
            {
                "make_clean": "volkswagen",
                "model_clean": "golf",
                "price_band": "20k-35k",
                "age_band": "0-1",
                "mileage_band": "0-100",
                "power_band": "126-150",
                "fuel_std": "petrol",
                "transmission_std": "automatic",
                "body_type_std": "compact",
                "seller_country": "DE",
            }
        )
    for i in range(2):
        rows.append(
            {
                "make_clean": "volkswagen",
                "model_clean": "polo",
                "price_band": "10k-20k",
                "age_band": "6-7",
                "mileage_band": "60k-100k",
                "power_band": "<=100",
                "fuel_std": "diesel",
                "transmission_std": "manual",
                "body_type_std": "small_hatchback",
                "seller_country": "DE",
            }
        )
    for i in range(2):
        rows.append(
            {
                "make_clean": "volkswagen",
                "model_clean": "rare_one",
                "price_band": "35k-60k",
                "age_band": "0-1",
                "mileage_band": "0-100",
                "power_band": "201-300",
                "fuel_std": "diesel",
                "transmission_std": "automatic",
                "body_type_std": "suv_offroad",
                "seller_country": "DE",
            }
        )
    tx_df = pd.DataFrame(rows)

    # Test within-brand threshold: golf (6/10) kept, polo/rare_one (<3) omitted without other_model
    sub, kept_models = prepare_within_brand_subset(tx_df, "volkswagen", min_model_pct=0.30, min_model_count=3)
    assert kept_models == ["golf"]
    assert sub["model_clean"].isna().sum() == 4
    assert "other_model" not in sub["model_clean"].dropna().tolist()
    assert "make_clean" not in WITHIN_BRAND_ITEM_COLS
    assert "make_item" not in WITHIN_BRAND_ITEM_COLS

    # Verify exact support/confidence/lift on (fuel_std=petrol -> price_band=20k-35k)
    # P(petrol) = 0.6, P(20k-35k) = 0.6, P(both) = 0.6 => conf = 1.0, lift = 1.0 / 0.6 = 1.6667
    ohe = build_boolean_matrix(tx_df, GLOBAL_ITEM_COLS[1:])  # exclude make_item
    assert "model_clean=rare_one" not in ohe.columns
    itemsets, price_rules, _, _ = mine_subset(
        tx_df,
        ("price_band", "age_band", "fuel_std"),
        min_support=0.5,
        max_len=3,
        min_confidence=0.8,
    )
    match = price_rules[
        (price_rules["antecedents_str"] == "fuel_std=petrol")
        & (price_rules["consequent_str"] == "price_band=20k-35k")
    ]
    assert len(match) == 1
    assert match.iloc[0]["support"] == pytest.approx(0.6)
    assert match.iloc[0]["confidence"] == pytest.approx(1.0)
    assert match.iloc[0]["lift"] == pytest.approx(1.0 / 0.6)

    # FP-Growth and rule ordering are deterministic for this fixed transaction set.
    itemsets_again, price_again, _, _ = mine_subset(
        tx_df,
        ("price_band", "age_band", "fuel_std"),
        min_support=0.5,
        max_len=3,
        min_confidence=0.8,
    )
    assert itemsets["support"].tolist() == itemsets_again["support"].tolist()
    assert price_rules["antecedents_str"].tolist() == price_again["antecedents_str"].tolist()


def test_development_runner_removes_price_to_price_rules() -> None:
    rules = pd.DataFrame(
        {
            "antecedents": [frozenset({"age_band=8+"}), frozenset({"price_band=<10k"})],
            "consequents": [frozenset({"price_band=<10k"}), frozenset({"price_band=10k-20k"})],
            "support": [0.04, 0.03],
            "confidence": [0.7, 0.6],
            "lift": [2.0, 1.8],
        }
    )
    filtered, removed = _filter_price_antecedent_rules(rules)
    assert removed == 1
    assert filtered["antecedents"].tolist() == [frozenset({"age_band=8+"})]


def test_nonprice_display_ranking_uses_support_confidence_and_lift() -> None:
    rules = pd.DataFrame(
        {
            "support": [0.10, 0.05], "confidence": [0.70, 0.95], "lift": [1.30, 5.0],
            "support_count": [1000, 500],
        }
    )
    selected = _rank_nonprice_for_export(rules, limit=1)
    assert selected.iloc[0]["support_count"] == 1000
