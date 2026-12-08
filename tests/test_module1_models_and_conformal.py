"""Focused synthetic unit tests for CarWise Module 1 models, OOF smearing, and conformal."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.data.clean_and_normalize import clean_and_normalize
from src.data.splits import assert_no_group_overlap, grouped_train_cal_test_split
from src.evaluation.conformal import SplitConformalRegressor
from src.evaluation.metrics import (
    compute_regression_metrics,
    estimate_oof_smearing_factor,
    evaluate_segments,
    get_top_makes,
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


def test_split_conformal_uses_finite_sample_order_statistic_and_inverse_transform() -> None:
    # n=9, alpha=.2 gives k=ceil((9+1)*.8)=8; the exact 8th score is selected.
    y_cal = np.arange(1.0, 10.0)
    pred_cal = np.zeros(9)
    conf = SplitConformalRegressor(alpha=0.2).fit(y_cal, pred_cal)

    assert conf.n_cal_ == 9
    assert conf.q_hat_ == 8.0
    lo_log, hi_log, lo_eur, hi_eur = conf.predict_intervals(np.array([np.log(100.0)]))
    assert lo_log[0] == pytest.approx(np.log(100.0) - 8.0)
    assert hi_log[0] == pytest.approx(np.log(100.0) + 8.0)
    assert lo_eur[0] == pytest.approx(np.exp(lo_log[0]))
    assert hi_eur[0] == pytest.approx(np.exp(hi_log[0]))
    assert 0.0 < lo_eur[0] < hi_eur[0]


def test_split_conformal_rejects_invalid_calibration_and_evaluation_values() -> None:
    conf = SplitConformalRegressor(alpha=0.10)
    with pytest.raises(ValueError, match="finite"):
        conf.fit(np.array([1.0, np.nan]), np.array([1.0, 1.0]))
    with pytest.raises(RuntimeError, match="must be fitted"):
        conf.predict_intervals(np.array([1.0]))

    conf.fit(np.array([1.0, 2.0]), np.array([1.0, 2.0]))
    with pytest.raises(ValueError, match="finite"):
        conf.evaluate(np.array([1.0, np.inf]), np.array([1.0, 2.0]))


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
    top_makes_train = get_top_makes(train_df, top_n=15)
    seg_small = evaluate_segments(
        test_df, y_te, pred_te, lo_log=lo_log, hi_log=hi_log, min_n=5, top_makes=top_makes_train
    )
    assert not seg_small.empty and "coverage_90" in seg_small.columns
    assert "diagnostic_scope" in seg_small.columns
    pb_rows = seg_small[seg_small["dimension"] == "price_band"]
    if not pb_rows.empty:
        assert set(pb_rows["diagnostic_scope"]) == {"retrospective_actual_price"}
    seg_strict = evaluate_segments(
        test_df, y_te, pred_te, lo_log=lo_log, hi_log=hi_log, min_n=500, top_makes=top_makes_train
    )
    assert seg_strict.empty


def test_grouped_split_treats_missing_group_ids_as_independent_singletons() -> None:
    df = pd.DataFrame(
        {
            "listing_group_id": [None, np.nan, None, np.nan, None, np.nan, "g1", "g1", "g2", "g3"] * 3,
            "val": np.arange(30),
        }
    )
    train_df, cal_df, test_df = grouped_train_cal_test_split(
        df, group_col="listing_group_id", train_size=0.70, cal_size=0.15, test_size=0.15, random_state=42
    )
    assert len(train_df) + len(cal_df) + len(test_df) == len(df)
    # Missing rows are not grouped together into one split; they appear in multiple splits.
    assert train_df["listing_group_id"].isna().sum() > 0
    assert (cal_df["listing_group_id"].isna().sum() + test_df["listing_group_id"].isna().sum()) > 0
    # Overlap assertion treats missing entries as singletons and passes.
    assert_no_group_overlap(train_df, cal_df, test_df, group_col="listing_group_id")

    # Named group overlap must still fail.
    some_train_group = train_df["listing_group_id"].dropna().iloc[0]
    bad_cal = pd.concat([cal_df, train_df[train_df["listing_group_id"] == some_train_group].head(1)])
    with pytest.raises(AssertionError, match="Group overlap"):
        assert_no_group_overlap(train_df, bad_cal, test_df, group_col="listing_group_id")


def test_evaluate_segments_uses_training_top_makes_and_marks_retrospective_price_band() -> None:
    train_df = pd.DataFrame({"make_clean": ["VW"] * 10 + ["BMW"] * 8 + ["Audi"] * 2})
    top_makes = get_top_makes(train_df, top_n=2)
    assert top_makes == ["VW", "BMW"]

    test_df = pd.DataFrame(
        {
            "make_clean": ["Audi"] * 6 + ["VW"] * 6,
            "mileage_km": [50.0] * 6 + [50_000.0] * 6,
            "reg_year": [2025] * 6 + [2020] * 6,
            "fuel_std": ["petrol"] * 12,
            "seller_country": ["DE"] * 12,
            "source_site": ["autoscout"] * 12,
        }
    )
    y_true = np.full(12, np.log(20_000.0))
    y_pred = np.full(12, np.log(20_000.0))

    seg_df = evaluate_segments(test_df, y_true, y_pred, min_n=5, top_makes=top_makes)
    top_make_segs = set(seg_df.loc[seg_df["dimension"] == "top_make", "segment"])
    assert top_make_segs == {"VW"}  # Audi is excluded despite being tied in test_df

    pb_scopes = set(seg_df.loc[seg_df["dimension"] == "price_band", "diagnostic_scope"])
    assert pb_scopes == {"retrospective_actual_price"}
    non_pb_scopes = set(seg_df.loc[seg_df["dimension"] != "price_band", "diagnostic_scope"])
    assert non_pb_scopes == {"ex_ante_feature"}


def test_conformal_validation_and_failed_refit_resets_state() -> None:
    conf = SplitConformalRegressor(alpha=0.10)
    with pytest.raises(ValueError, match="non-empty"):
        conf.fit(np.array([]), np.array([]))
    with pytest.raises(ValueError, match="equal length"):
        conf.fit(np.array([1.0, 2.0]), np.array([1.0]))
    with pytest.raises(ValueError, match="finite"):
        conf.fit(np.array([1.0, np.nan]), np.array([1.0, 1.0]))

    # Valid fit first
    conf.fit(np.array([10.0, 10.2, 9.8, 10.1]), np.array([10.0, 10.0, 10.0, 10.0]))
    # With n=4 and 90% target coverage, k=ceil(5*.9)=5 is beyond
    # the available scores; a finite-sample-valid threshold is unbounded.
    assert np.isposinf(conf.q_hat_)

    # Failed refit must invalidate old q_hat_
    with pytest.raises(ValueError, match="finite"):
        conf.fit(np.array([10.0, np.inf]), np.array([10.0, 10.0]))
    assert np.isnan(conf.q_hat_)
    assert conf.n_cal_ == 0
    with pytest.raises(RuntimeError, match="fitted"):
        conf.predict_intervals(np.array([10.0]))

    # Re-fit cleanly and validate predict_intervals / evaluate input checks
    conf.fit(np.array([10.0, 10.1, 9.9]), np.array([10.0, 10.0, 10.0]))
    with pytest.raises(ValueError, match="finite"):
        conf.predict_intervals(np.array([10.0, np.nan]))
    with pytest.raises(ValueError, match="equal length"):
        conf.evaluate(np.array([10.0, 10.1]), np.array([10.0]))
