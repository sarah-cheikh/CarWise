"""Fast synthetic unit tests for CarWise shared preprocessing and feature pipeline."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.data.clean_and_normalize import (
    assign_listing_groups,
    clean_and_normalize,
)
from src.data.schema import (
    CLEANED_D2_COLUMNS,
    LEAKAGE_COLS,
    RAW_D2_COLUMNS,
    validate_d2_schema,
)
from src.data.splits import assert_no_group_overlap, grouped_train_cal_test_split
from src.features.build_features import CarWiseFeatureBuilder


def _make_synthetic_d2(n: int = 24) -> pd.DataFrame:
    """Create a small synthetic D2-shaped raw DataFrame covering edge cases."""
    rows = []
    for i in range(n):
        rows.append(
            {
                "id": f"id_{i}",
                "source_site": ["autoscout", "mobilede", "marktplaats", "willhaben"][i % 4],
                "seller_country": ["de", "NL", "it", "at"][i % 4],
                "make": "VW" if i % 3 == 0 else ("MERCEDES-BENZ" if i % 3 == 1 else "Volkswagen"),
                "model": "Golf" if i % 2 == 0 else "  A 180  ",
                "model_group": "Golf",
                "version": "1.5 TSI",
                "price_eur": 20000.0 + (i % 5) * 1500.0,
                "previous_price_eur": 20000.0 + (i % 5) * 1500.0,
                "price_evaluation": "Fairer Preis",
                "mileage_km": 45000 + (i % 4) * 5000,
                "first_registration": "01/2022" if i % 4 >= 2 else "05/2022",
                "reg_year": 2022,
                "power_hp": 150.0 if i % 4 != 2 else 0.0,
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
        )
    return pd.DataFrame(rows)


def test_multilingual_fuel_body_and_color_preservation() -> None:
    df = pd.DataFrame(
        {
            "fuel": [
                "Eléctrico",
                "Electro/Diésel",
                "Gas licuado (GLP)",
                "Gaz naturel comprimé",
                "Éthanol",
                "Hybrid (Benzin/Elektro), Plug-in-Hybrid",
            ],
            "body_type": [
                "Bedrijfswagen",
                "Kastenwagen",
                "Utilitaire",
                "Citadine",
                "Monospace",
                "OtherCar",
            ],
            "color": ["GrÃƒÆ’Ã‚Â¼n", "GrÃ¼n", "Plateado", "Marrón", "14", "WeiÃƒÆ’Ã…Â¸"],
            "transmission": ["Automatik", "Schaltgetriebe", "Halbautomatik", "None", "Automaat", ""],
            "make": ["VW", "MERCEDES-BENZ", "Volkswagen", "Bmw", "AUDI", "McLaren"],
            "model": ["Golf", "A 180", "  golf ", "X5", "A4", "720S"],
        }
    )
    raw_fuel_before = df["fuel"].tolist()
    raw_body_before = df["body_type"].tolist()
    raw_make_before = df["make"].tolist()

    out = clean_and_normalize(df, compute_normalized_groups=False, add_flags=False)

    # Original raw columns are preserved untouched.
    assert out["fuel"].tolist() == raw_fuel_before
    assert out["body_type"].tolist() == raw_body_before
    assert out["make"].tolist() == raw_make_before

    assert out["fuel_std"].tolist() == [
        "electric",
        "hybrid",
        "lpg",
        "cng",
        "ethanol",
        "plug_in_hybrid",
    ]
    assert out["body_type_std"].tolist() == [
        "commercial_van",
        "commercial_van",
        "commercial_van",
        "small_hatchback",
        "van_minibus",
        "other",
    ]
    assert out["color_std"].iloc[0] == "green"
    assert out["color_std"].iloc[1] == "green"
    assert out["color_std"].iloc[2] == "silver"
    assert out["color_std"].iloc[3] == "brown"
    assert pd.isna(out["color_std"].iloc[4])
    assert out["color_std"].iloc[5] == "white"
    assert pd.isna(out["transmission_std"].iloc[3])
    assert pd.isna(out["transmission_std"].iloc[5])
    assert out["make_clean"].tolist() == [
        "volkswagen",
        "mercedes-benz",
        "volkswagen",
        "bmw",
        "audi",
        "mclaren",
    ]
    assert out["model_clean"].tolist() == ["golf", "a 180", "golf", "x5", "a4", "720s"]


def test_numeric_rules_and_non_destructive_extreme_price_flags() -> None:
    df = pd.DataFrame(
        {
            "make": ["Ford", "MERCEDES-BENZ", "Ferrari", "Volkswagen"],
            "model": ["Focus", "GLE", "488", "Golf"],
            "reg_year": [2016, 2025, 2020, 2021],
            "mileage_km": [0, 0, 2_500_000, 50_000],
            "power_hp": [0.0, 5.0, 670.0, 130.0],
            "price_eur": [999_999.0, 10_722_006.0, 1_500_000.0, 22_000.0],
            "first_registration": ["05/2016", "12/2026", "06/2020", "03/2021"],
            "first_seen_at": ["2026-10-05 10:00:00"] * 4,
            "source_site": ["autoscout"] * 4,
        }
    )

    out = clean_and_normalize(df, compute_normalized_groups=False, add_flags=True)

    # No rows deleted.
    assert len(out) == 4
    # NB 02 numeric cleaning rules preserved.
    assert pd.isna(out.loc[0, "mileage_km"])  # 0 km with reg_year <= 2023 -> NaN
    assert out.loc[1, "mileage_km"] == 0.0  # 0 km with reg_year >= 2024 kept
    assert pd.isna(out.loc[2, "mileage_km"])  # > 1,000,000 -> NaN
    assert pd.isna(out.loc[0, "power_hp"])  # power_hp == 0 -> NaN

    # Investigation flags set without deleting rows.
    assert out["flag_price_999999"].tolist() == [True, False, False, False]
    assert out["flag_price_gt_1m_non_exotic"].tolist() == [False, True, False, False]
    assert out["flag_low_power_hp"].tolist() == [False, True, False, False]
    assert out["flag_future_reg"].tolist() == [False, True, False, False]


def test_missing_keys_not_grouped_and_near_duplicates_preserved() -> None:
    df = pd.DataFrame(
        {
            "id": ["a", "b", "c", "d", "e"],
            "make": ["VW", "Volkswagen", "Ford", "Ford", "Audi"],
            "model": ["Golf", "golf", None, "", "A3"],
            "reg_year": [2021, 2021, 2022, 2022, 2020],
            "mileage_km": [30_000.0, 30_000.0, 10_000.0, 10_000.0, np.nan],
            "price_eur": [22_000.0, 22_000.0, 25_000.0, 25_000.0, 19_000.0],
        }
    )

    out = clean_and_normalize(df, compute_normalized_groups=True, add_flags=False)
    # Near-duplicates are NOT deleted.
    assert len(out) == 5
    # Aliased VW/Volkswagen Golf rows share a normalized group.
    assert out.loc[0, "normalized_listing_group_id"] == out.loc[1, "normalized_listing_group_id"]
    assert out.loc[0, "normalized_listing_group_size"] == 2
    # Records with missing model or missing mileage_km are NEVER grouped together.
    g_c = out.loc[2, "normalized_listing_group_id"]
    g_d = out.loc[3, "normalized_listing_group_id"]
    g_e = out.loc[4, "normalized_listing_group_id"]
    assert len({g_c, g_d, g_e}) == 3
    assert out.loc[[2, 3, 4], "normalized_listing_group_size"].tolist() == [1, 1, 1]


def test_grouped_split_zero_overlap() -> None:
    df = _make_synthetic_d2(40)
    df = assign_listing_groups(
        clean_and_normalize(df, compute_normalized_groups=False, add_flags=False)
    )
    train_df, cal_df, test_df = grouped_train_cal_test_split(
        df, group_col="normalized_listing_group_id", random_state=42
    )
    assert len(train_df) + len(cal_df) + len(test_df) == len(df)
    assert_no_group_overlap(train_df, cal_df, test_df, group_col="normalized_listing_group_id")


def test_feature_builder_leakage_ablation_drive_type_and_user_input_parity() -> None:
    df = _make_synthetic_d2(24)
    # Add one listing with populated drive_type and one rare model.
    df.loc[0, "drive_type"] = "All-Wheel Drive"
    df.loc[1, "model"] = "Rare Prototype"

    builder_prod = CarWiseFeatureBuilder(
        include_source_site=False,
        include_drive_type=False,
        imputation="group_median",
        min_model_freq=2,
    )
    X_train = builder_prod.fit_transform(df)
    y_train = builder_prod.transform_target(df)

    assert len(X_train) == len(y_train) == 24
    # Leakage columns and source_site must be absent from primary production model.
    for col in (*LEAKAGE_COLS, "source_site", "drive_type", "price_eur", "id"):
        assert col not in X_train.columns
    assert X_train["power_hp"].isna().sum() == 0
    assert (X_train["model_clean"] == "rare_model").sum() >= 1

    # Forbidden leakage columns cannot be injected even via extra_categorical_features.
    with pytest.raises(ValueError):
        CarWiseFeatureBuilder(extra_categorical_features=("price_evaluation",)).fit(df)

    # Separate ablation with source_site and candidate drive_type enabled.
    builder_ablation = CarWiseFeatureBuilder(
        include_source_site=True,
        include_drive_type=True,
        imputation="native",
        min_model_freq=2,
    )
    X_abl = builder_ablation.fit_transform(df)
    assert "source_site" in X_abl.columns
    assert "drive_type" in X_abl.columns
    assert X_abl.loc[0, "drive_type"] == "All-Wheel Drive"
    assert X_abl.loc[2, "power_hp"] != 0.0 and pd.isna(X_abl.loc[2, "power_hp"])

    # User input parity: single dict without id/timestamps/leakage/source_site.
    user_dict = {
        "make": "VW",
        "model": "Golf",
        "reg_year": 2022,
        "mileage_km": 45000,
        "power_hp": 0.0,  # should be treated as missing and imputed
        "fuel": "Eléctrico",
        "transmission": "Automatik",
        "body_type": "Citadine",
        "seller_country": "de",
    }
    X_user = builder_prod.transform_user_input(user_dict)
    assert list(X_user.columns) == list(X_train.columns)
    assert X_user.loc[0, "make_clean"] == "volkswagen"
    assert X_user.loc[0, "fuel_std"] == "electric"
    assert X_user.loc[0, "body_type_std"] == "small_hatchback"
    assert X_user.loc[0, "seller_country"] == "DE"
    assert pd.notna(X_user.loc[0, "power_hp"])

    # The UI supplies a readable country name, while direct callers commonly use
    # the ISO code. Both representations must yield the same model feature row.
    X_user_country_name = builder_prod.transform_user_input(
        {**user_dict, "seller_country": "Germany"}
    )
    assert X_user_country_name.equals(X_user)


def test_schema_validation_contracts() -> None:
    df_raw = _make_synthetic_d2(4)[list(RAW_D2_COLUMNS)]
    validate_d2_schema(df_raw, stage="raw")

    with pytest.raises(ValueError):
        validate_d2_schema(df_raw.drop(columns=["last_verified_at"]), stage="raw")

    df_cleaned_like = df_raw.copy()
    for col in set(CLEANED_D2_COLUMNS) - set(RAW_D2_COLUMNS):
        df_cleaned_like[col] = np.nan
    validate_d2_schema(df_cleaned_like, stage="cleaned")
