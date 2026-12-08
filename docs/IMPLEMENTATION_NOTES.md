# CarWise Module 1 Implementation Notes

## 1. Preprocessing & Feature Pipeline
- **Normalization (`src/data/clean_and_normalize.py`):**
  - Standardizes multilingual `fuel`, `transmission`, `body_type`, and `color` into canonical `*_std` categories; normalizes `make` and `model` (`make_clean`, `model_clean`) with alias mapping.
  - Parses registration dates/years and derives `vehicle_age = SNAPSHOT_YEAR - reg_year` (`SNAPSHOT_YEAR = 2026`).
  - Flags verified non-exotic feed errors (`€999,999` placeholders and non-exotic `> €1M` glitches) via `identify_verified_feed_errors` in `src/models/baselines.py` while preserving legitimate exotic makes/hypercars.
- **Shared Feature Builder (`src/features/build_features.py`):**
  - `CarWiseFeatureBuilder` fits strictly on training data to learn:
    - Frequent `(make_clean, model_clean)` vocabulary (`min_model_freq=50`; rarer pairs map to `"rare_model"`).
    - Hierarchical group medians for `power_hp` (`(make, model, fuel)` → `(make, fuel)` → `make` → global), `mileage_km` (by `reg_year` → global), and `vehicle_age` (global) when `imputation="group_median"`.
  - Uses `imputation="native"` for `HistGBR_Primary` (leveraging `HistGradientBoostingRegressor`'s native `NaN` handling) and `imputation="group_median"` for `GroupMedianPriceRegressor`, `Ridge`, `DecisionTree`, and `RandomForest`.
  - Provides `transform_user_input()` so serving-time inputs undergo identical normalization and feature derivation without requiring `price_eur`.

## 2. Grouped Splitting (`src/data/splits.py`)
- `grouped_train_cal_test_split` performs a two-stage `GroupShuffleSplit` (`70%` train / `15%` calibration / `15%` test, `random_state=42`) on `normalized_listing_group_id`.
- `assert_no_group_overlap` enforces zero shared group tokens across train, calibration, and test splits.
- **Methodological boundary:** Grouping prevents known listing groups from crossing splits, but exact-key grouping does not establish physical vehicle identity (distinct fleet/demo cars with identical specs can share a key, while edited cross-site listings may remain separate).

## 3. Leakage Prevention (`src/data/schema.py`, `src/features/build_features.py`)
- `FORBIDDEN_FEATURE_COLS` blocks direct target-leakage fields (`price_evaluation`, `previous_price_eur`), identifiers (`id`, `listing_group_id`, `normalized_listing_group_id`), group-size metadata (`listing_group_size`, `normalized_listing_group_size`), timestamps, and target columns (`price_eur`, `log_price`).
- `source_site` is excluded from `HistGBR_Primary` (`include_source_site=False`) to reduce dependence on platform-specific information and assess whether the model relies on source-site effects and is isolated to an ablation run.
- High-cardinality categoricals (`make_clean`, `model_clean`) are encoded with out-of-fold `TargetEncoder(cv=5)` inside `sklearn.pipeline.Pipeline` (`src/models/baselines.py`), fitted strictly on training folds.

## 4. Conformal Validation & Metric Definitions (`src/evaluation/conformal.py`, `src/evaluation/metrics.py`)
- **`SplitConformalRegressor`:** Computes symmetric log-space residuals `s_i = |y_log_cal - pred_log_cal|` on `cal_filt` and selects the finite-sample quantile `ceil((n + 1) * (1 - alpha)) / n` using `np.quantile(..., method="higher")`. Back-transforms `[pred_log - q_hat, pred_log + q_hat]` to EUR, yielding multiplicative intervals.
  - Provides a finite-sample marginal coverage guarantee of at least 1 − alpha under the exchangeability assumption.
- **EUR point estimates (`compute_regression_metrics`):**
  - `exp(pred_log)` represents the conditional **median** EUR price under the log-error interpretation (evaluated by `MdAE_eur`, `MAE_eur`, `RMSE_eur`, `MAPE_pct`, `MdAPE_pct`).
  - `exp(pred_log) * smearing_factor` (via 3-fold grouped OOF `estimate_oof_smearing_factor`) estimates the conditional **mean** EUR price (evaluated by `MAE_eur_smear`, `RMSE_eur_smear`, `MdAE_eur_smear`).

## 5. Recent Engineering Corrections (Reliability Only)
These targeted fixes improve code robustness and methodological clarity without changing model architecture, hyperparameters, or baseline accuracy:
1. **Missing group IDs (`src/data/splits.py`):** Missing group IDs are assigned unique temporary singleton IDs in `_resolve_group_ids_with_singletons` and `_effective_group_set`, ensuring unrelated rows with missing IDs are never grouped together.
2. **Training-derived top makes (`src/evaluation/metrics.py`, `src/models/train_price_models.py`):** Added `get_top_makes(df_train, top_n=15)` and `evaluate_segments(..., top_makes=...)` so top-15 makes are determined from `train_filt` rather than `test_filt`.
3. **Retrospective price-band labeling (`src/evaluation/metrics.py`):** `evaluate_segments` now tags `price_band` rows with `diagnostic_scope="retrospective_actual_price"` (vs. `"ex_ante_feature"` for observable features).
4. **Conformal input & refit hardening (`src/evaluation/conformal.py`):** Added 1D, non-empty, equal-length, and `np.isfinite` validation across `fit`, `predict_intervals`, and `evaluate`; `fit` resets `q_hat_ = np.nan` and `n_cal_ = 0` upfront so a failed refit cannot leave an old quantile usable.
5. **Metric & methodology docstrings (`src/evaluation/metrics.py`, `src/evaluation/conformal.py`, `src/data/splits.py`):** Clarified median vs. Duan-smearing mean EUR estimates, marginal conformal guarantees, retrospective price-band scope, and group-ID limitations.

## 6. Module 1 Performance Snapshot

| Metric | Group Median | HistGradientBoosting |
|---|---:|---:|
| EUR MAE | €5,204.44 | €3,684.93 |
| EUR RMSE | €22,414.35 | €20,997.15 |
| Log MAE | 0.16664 | 0.11031 |
| Log R² | 0.86773 | 0.94085 |

EUR MAE improved by 29.2%, EUR RMSE improved by 6.3%, and 90% conformal test coverage was 90.04% with a median interval width of approximately €10,923. The target is advertised asking price rather than realized transaction price, and subgroup coverage varies across segments, especially for low-price and high-mileage vehicles.

## 7. Verification & Tests
- **Test suite after corrections:** `12 passed, 0 failed` (`pytest -v` in the `carwise` Python 3.11 environment):
  - `tests/test_module1_models_and_conformal.py` (6 tests): hypercar/feed-error filtering, split conformal coverage/widths, end-to-end model + OOF smearing + segment evaluation, singleton handling of missing group IDs, training-derived `top_makes` & retrospective `price_band` tagging, and conformal validation/failed-refit state reset.
  - `tests/test_preprocessing_pipeline.py` (6 tests): multilingual normalization, numeric rules & extreme-price flags, missing-key non-grouping, zero-overlap grouped splits, feature-builder leakage/ablation/user-input parity, and schema validation contracts.

## Updated evaluation and architecture notes (December 2026)

The D2 processed parquet is the training runner's source and reproduces the existing seed-42 split exactly. The current raw parquet differs by ten source rows and six feed-error flags; do not treat the raw file as a replay of the saved model run. The historical test partition was compared across candidates and ablations, so historical metrics are not independent final performance. `scripts/evaluate_frozen_primary_resplit.py` reports a new deterministic split with a frozen primary configuration as post-selection sensitivity, not a pristine/external holdout. It writes a separate report and segment table without replacing the model or historical metrics.

The Module 4 service reuses the persisted Module 1 model for conditional cross-sectional advertised-price scenarios under projected age/mileage assumptions. D2 does not establish longitudinal physical-car identity or reliable repeated timestamped prices, so this is not observed individual-vehicle depreciation or a validated future-price forecast. The service provides no future uncertainty interval, checks marginal age/mileage support from the processed similarity pool, and states that inflation/market shocks are not modeled. Module 5 keeps the current asking-price comparison separate from the M4 scenario. Module 6 can carry that scenario as long-term context without converting it to an automatic current discount.

Data audit and cleaning are documented in `notebooks/data_preparation/`. Module notebooks are numbered 01–06; shared figures are exported at 300 DPI under `reports/figures/data_preparation/` and `module_01/` through `module_06/`. The Streamlit entry point remains empty; see `docs/architecture.md` for the service integration contract and explicit UI status.

### Frozen-configuration resplit sensitivity (seed 20261207)

The new grouped split has 1,401,845 training, 300,989 calibration, and 300,718 test rows after the 83 verified feed-error rows are filtered. With the already-selected HistGBR configuration frozen, the split produced EUR MAE €3,750.41, RMSE €19,837.81, EUR R² 0.7694, log-price R² 0.9392, and 89.92% empirical coverage for the nominal 90% interval; median interval width was €10,944.32. Segment results remain weak: mileage >300,000 km (n=1,125) had MAE €6,144.13 and 56.62% coverage; asking price >=€100,000 (n=6,841) had MAE €40,535.03 and 75.41% coverage. This is a post-selection sensitivity evaluation on a previously used dataset, not an independent external or pristine holdout. See `reports/results/metrics/module1_resplit_sensitivity_seed_20261207.json` and the segment CSV for full precision.
