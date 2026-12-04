"""Focused synthetic unit tests for CarWise Module 1 models, OOF smearing, and conformal."""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.data.clean_and_normalize import clean_and_normalize
from src.data.splits import assert_no_group_overlap, grouped_train_cal_test_split
from src.evaluation.conformal import SplitConformalRegressor
from src.evaluation.metrics import (
    compute_regression_metrics,
    estimate_oof_smearing_factor,
    evaluate_segments,
)
from src.features.build_features import CarWiseFeatureBuilder
from src.models.baselines import (
    GroupMedianPriceRegressor,
    build_decision_tree_pipeline,
    build_hgbr_pipeline,
    build_random_forest_pipeline,
    build_ridge_pipeline,
    identify_verified_feed_errors,
)


def _make_synthetic_cars(n: int = 120) -> pd.DataFrame:
    rng = np.random.default_rng(42)
    makes = np.array(["Volkswagen", "BMW", "Audi", "Renault"])
    models = np.array(["Golf", "320", "A4", "Clio"])
    fuels = np.array(["Benzin", "Diesel", "Elektro"])
    trans = np.array(["Automatik", "Schaltgetriebe"])
    bodies = np.array(["Limousine", "SUV/Geländewagen/Pickup", "Kleinwagen"])
    countries = np.array(["DE", "NL", "IT", "AT"])
    sites = np.array(["autoscout", "mobilede", "marktplaats", "willhaben"])

    idx = np.arange(n)
    reg_year = 2016 + (idx % 11)
    mileage = np.where(reg_year >= 2025, 50.0, 20_000.0 + (idx % 8) * 15_000.0)
    hp = 100.0 + (idx % 5) * 35.0
    base_price = 12_000.0 + (reg_year - 2016) * 2_200.0 + hp * 60.0 - mileage * 0.04
    noise = rng.normal(1.0, 0.08, size=n)
    price = np.clip(base_price * noise, 3_000.0, 120_000.0)

    return pd.DataFrame(
        {
            "id": [f"car_{i}" for i in range(n)],
            "source_site": sites[idx % 4],
            "seller_country": countries[idx % 4],
            "make": makes[idx % 4],
            "model": models[idx % 4],
            "model_group": models[idx % 4],
            "version": "v1",
            "price_eur": price,
            "previous_price_eur": price,
            "price_evaluation": "Fairer Preis",
            "mileage_km": mileage,
            "first_registration": [f"05/{yr}" for yr in reg_year],
            "reg_year": reg_year,
            "power_hp": hp,
            "fuel": fuels[idx % 3],
            "transmission": trans[idx % 2],
            "body_type": bodies[idx % 3],
            "color": "Schwarz",
            "drive_type": None,
            "doors": np.nan,
            "seats": np.nan,
            "seller_city": "Berlin",
            "images_count": 8,
            "accident_free": 1.0,
            "first_seen_at": "2026-10-05 10:00:00",
            "last_verified_at": "2026-10-06T12:00:00Z",
        }
    )


def test_identify_verified_feed_errors_preserves_hypercars() -> None:
    df = pd.DataFrame(
        {
            "make": ["Ford", "Mercedes-Benz", "MERCEDES-BENZ", "Volkswagen", "Ferrari", "Fiat"],
            "model": ["GT", "AMG ONE", "GLE", "Polo", "488", "Tipo"],
            "price_eur": [999_999.0, 3_750_000.0, 10_722_006.0, 999_999.0, 1_800_000.0, 7_999_000.0],
        }
    )
    cleaned = clean_and_normalize(df, compute_normalized_groups=False, add_flags=True)
    err_mask = identify_verified_feed_errors(cleaned)
    assert err_mask.tolist() == [False, False, True, True, False, True]


def test_split_conformal_coverage_and_positive_widths() -> None:
    rng = np.random.default_rng(7)
    y_cal = 10.0 + rng.normal(0.0, 0.2, size=500)
    pred_cal = np.full(500, 10.0)
    y_test = 10.0 + rng.normal(0.0, 0.2, size=400)
    pred_test = np.full(400, 10.0)

    conf = SplitConformalRegressor(alpha=0.10).fit(y_cal, pred_cal)
    metrics = conf.evaluate(y_test, pred_test)

    assert 0.85 <= metrics["empirical_coverage"] <= 0.96
    assert metrics["median_width_eur"] > 0.0
    assert metrics["median_rel_width_pct"] > 0.0


def test_models_oof_smearing_and_segment_eval_end_to_end() -> None:
    raw = _make_synthetic_cars(120)
    cleaned = clean_and_normalize(raw, compute_normalized_groups=True, add_flags=True)
    train_df, cal_df, test_df = grouped_train_cal_test_split(
        cleaned, group_col="normalized_listing_group_id", random_state=42
    )
    assert_no_group_overlap(train_df, cal_df, test_df, group_col="normalized_listing_group_id")

    fb_imp = CarWiseFeatureBuilder(include_source_site=False, imputation="group_median", min_model_freq=2)
    X_tr_i = fb_imp.fit_transform(train_df)
    X_ca_i = fb_imp.transform(cal_df)
    X_te_i = fb_imp.transform(test_df)

    fb_nat = CarWiseFeatureBuilder(include_source_site=False, imputation="native", min_model_freq=2)
    X_tr_n = fb_nat.fit_transform(train_df)
    X_ca_n = fb_nat.transform(cal_df)
    X_te_n = fb_nat.transform(test_df)

    y_tr = fb_nat.transform_target(train_df).to_numpy()
    y_ca = fb_nat.transform_target(cal_df).to_numpy()
    y_te = fb_nat.transform_target(test_df).to_numpy()
    g_tr = train_df["normalized_listing_group_id"].to_numpy()

    num_cols = fb_nat.numeric_features_
    cat_cols = fb_nat.categorical_features_

    # Group median baseline + Ridge + DT + RF + HGBR
    gm = GroupMedianPriceRegressor().fit(X_tr_i, y_tr)
    assert gm.predict(X_te_i).shape == (len(test_df),)

    ridge = build_ridge_pipeline(num_cols, cat_cols)
    smear_ridge = estimate_oof_smearing_factor(ridge, X_tr_i, y_tr, g_tr, n_splits=3)
    assert 0.8 <= smear_ridge <= 1.5
    ridge.fit(X_tr_i, y_tr)
    m_ridge = compute_regression_metrics(y_te, ridge.predict(X_te_i), smearing_factor=smear_ridge)
    assert "MdAE_eur" in m_ridge and "MAE_eur_smear" in m_ridge

    dt = build_decision_tree_pipeline(num_cols, cat_cols, max_depth=6, min_samples_leaf=3).fit(X_tr_i, y_tr)
    rf = build_random_forest_pipeline(
        num_cols, cat_cols, n_estimators=5, max_depth=6, min_samples_leaf=3, max_samples=None
    ).fit(X_tr_i, y_tr)
    assert dt.predict(X_te_i).shape == rf.predict(X_te_i).shape == (len(test_df),)

    hgbr = build_hgbr_pipeline(num_cols, cat_cols, max_iter=20, max_leaf_nodes=15, min_samples_leaf=3)
    smear_hgbr = estimate_oof_smearing_factor(hgbr, X_tr_n, y_tr, g_tr, n_splits=3)
    hgbr.fit(X_tr_n, y_tr)
    pred_ca = hgbr.predict(X_ca_n)
    pred_te = hgbr.predict(X_te_n)

    conf = SplitConformalRegressor(alpha=0.10).fit(y_ca, pred_ca)
    lo_log, hi_log, _, _ = conf.predict_intervals(pred_te)

    # min_n=5 verifies segment evaluation structure while min_n=500 filters small synthetic slices.
    seg_small = evaluate_segments(test_df, y_te, pred_te, lo_log=lo_log, hi_log=hi_log, min_n=5)
    assert not seg_small.empty and "coverage_90" in seg_small.columns
    seg_strict = evaluate_segments(test_df, y_te, pred_te, lo_log=lo_log, hi_log=hi_log, min_n=500)
    assert seg_strict.empty
