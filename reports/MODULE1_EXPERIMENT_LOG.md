# CarWise Module 1 Experiment Log

## 1. Dataset, Target, and Population Filtering
- **Primary dataset:** Cleaned D2 European used-car listings (`2,003,635` total rows across `1,639,617` normalized listing groups).
- **Target variable:** `log_price = log(price_eur)`, where `price_eur` is the **advertised asking price** in EUR (not a realized transaction price or mechanical valuation).
- **Feed-error filtering:** `identify_verified_feed_errors` removes `83` verified non-exotic extreme-price feed errors (`63` train, `13` calibration, `7` test) such as `€999,999` placeholders and non-exotic `> €1M` scaling glitches, while retaining legitimate exotic makes and hypercars.
  - Filtered modelling population: `1,402,648` train / `300,241` calibration / `300,663` test (`2,003,552` total rows).

## 2. Grouped Splitting and Leakage Exclusions
- **Two-stage grouped split (70 / 15 / 15):** `grouped_train_cal_test_split` on `normalized_listing_group_id` (`random_state=42`) yields:
  - Train: `1,402,711` rows (`70.008%`), `1,147,731` groups (`70.0%`)
  - Calibration: `300,254` rows (`14.985%`), `245,943` groups (`15.0%`)
  - Test: `300,670` rows (`15.006%`), `245,943` groups (`15.0%`)
  - Zero group overlap across train, calibration, and test splits is verified via `assert_no_group_overlap`.
- **Leakage exclusions:** `CarWiseFeatureBuilder` unconditionally excludes direct target-leakage columns (`price_evaluation`, `previous_price_eur`), identifiers (`id`, `listing_group_id`, `normalized_listing_group_id`), group-size metadata (`listing_group_size`, `normalized_listing_group_size`), raw timestamps (`first_registration`, `first_registration_date`, `first_seen_at`, `last_verified_at`), and targets (`price_eur`, `log_price`).
- **Primary feature set:**
  - Numeric (`3`): `vehicle_age`, `mileage_km`, `power_hp`.
  - Categorical (`6`): `make_clean`, `model_clean`, `fuel_std`, `transmission_std`, `body_type_std`, `seller_country`.
  - `source_site` is excluded from the primary model (`include_source_site=False`) to avoid platform leakage and evaluated only in ablation; `drive_type` is excluded by default (`100%` missing in D2).

## 3. Models Compared & Primary Test Results
All models are trained on `train_filt` (`1,402,648` rows) and evaluated on `test_filt` (`300,663` rows) with 90% split conformal calibration on `cal_filt` (`300,241` rows).

| Model | Log MAE | Log RMSE | Log R² | EUR MAE (Median) | EUR RMSE (Median) | Smearing Factor | EUR MAE (Smear Mean) | 90% Coverage | Median Width (EUR) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `GroupMedianBaseline` | 0.16664 | 0.24117 | 0.86773 | €5,204.44 | €22,414.35 | 1.0000* | €5,204.44 | 90.0507% | €17,149.06 |
| `Ridge` | 0.13024 | 0.19046 | 0.91750 | €4,399.85 | €24,552.85 | 1.0217 | €4,467.75 | 90.1368% | €12,836.44 |
| `DecisionTree` | 0.12312 | 0.18159 | 0.92501 | €3,970.67 | €21,047.10 | 1.0189 | €4,020.59 | 90.0254% | €12,514.66 |
| `RandomForest` | 0.11848 | 0.17637 | 0.92926 | €3,910.28 | €22,338.46 | 1.0000* | €3,910.28 | 90.0314% | €11,903.90 |
| **`HistGBR_Primary`** | **0.11031** | **0.16127** | **0.94085** | **€3,684.93** | **€20,997.15** | **1.0135** | **€3,709.36** | **90.0413%** | **€10,922.66** |

*\*`GroupMedianBaseline` and `RandomForest` skip 3-fold OOF smearing (`smearing_factor = 1.0`).*

- **Headline improvement (`HistGBR_Primary` vs `GroupMedianBaseline`):**
  - EUR MAE reduced by **29.2%** (€5,204.44 → €3,684.93).
  - EUR RMSE reduced by **6.3%** (€22,414.35 → €20,997.15).
  - Median 90% conformal interval width narrowed by 36.3% (€17,149.06 → €10,922.66) while maintaining target marginal coverage.
- **Median vs. smearing-corrected mean EUR estimates:** Exponentiating log predictions (`exp(pred_log)`) yields conditional median EUR estimates under log-error symmetry; multiplying by the 3-fold grouped OOF Duan smearing factor (`1.0135` for `HistGBR_Primary`) yields conditional mean EUR estimates (`MAE_eur_smear = €3,709.36`, `RMSE_eur_smear = €20,927.99`).

## 4. Conformal Prediction Findings
- **Marginal calibration:** Symmetric nonconformity scores `|y_log_cal - pred_log_cal|` on `cal_filt` (`n = 300,241`) with finite-sample quantile (`method="higher"`) yield `q_hat_log = 0.22899` for `HistGBR_Primary`.
- **Empirical test coverage:** **90.0413%** (`target = 90.0%`), with median EUR interval width **€10,922.66** (median relative width `46.20%` of predicted median price).
- **Marginal vs. subgroup guarantee:** Standard split conformal prediction guarantees **marginal** finite-sample coverage (`>= 1 - alpha`) under exchangeability of calibration and test observations, **not** conditional coverage within individual subgroups.

## 5. Ablations and Sensitivity Analysis (`HistGBR`)
| Variant | Log MAE | Log RMSE | Log R² | EUR MAE | EUR RMSE | 90% Coverage | Median Width (EUR) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `HistGBR_Primary` (no `source_site`, native NaNs, filtered) | 0.11031 | 0.16127 | 0.94085 | €3,684.93 | €20,997.15 | 90.0413% | €10,922.66 |
| `HistGBR_WithSourceSite` | 0.10961 | 0.15925 | 0.94233 | €3,680.35 | €20,880.92 | 90.0513% | €10,882.45 |
| `HistGBR_ImputedNumeric` | 0.10934 | 0.15988 | 0.94187 | €3,650.16 | €20,838.23 | 90.0387% | €10,819.42 |
| `HistGBR_Unfiltered_EvalOnFilteredTest` | 0.11056 | 0.16131 | 0.94083 | €3,701.38 | €20,892.14 | 89.9908% | €10,938.24 |
| `HistGBR_Unfiltered_EvalOnAllTest` | 0.11065 | 0.16260 | 0.93993 | €3,751.70 | €27,456.99 | 89.9887% | €10,938.14 |

- **Takeaways:** Excluding `source_site` avoids platform-specific leakage at a minimal cost (`+0.00070` Log MAE). Removing the 83 verified feed errors prevents extreme tail distortion in unfiltered test RMSE (`€27,456.99` → `€20,997.15`).

## 6. Segment Diagnostic Findings (`HistGBR_Primary`)
Segment evaluation on `test_filt` (`results/tables/module1_segment_evaluation.csv`, `min_n = 500`) reveals **uneven subgroup coverage** despite accurate marginal coverage (`90.04%`):
- **Higher coverage / lower log error:** New/Demo listings (`km <= 100 & yr >= 2025`, `n=30,134`: `94.67%` coverage, Log MAE `0.08917`), recent years (`2026`: `94.76%`), hybrids (`93.22%`), and mid-market price bands (`20k-35k`: `93.41%`).
- **Substantial under-coverage in tail/aged segments:**
  - High-mileage listings: `200k-300k` km (`72.66%`), `>300k` km (`56.13%`), `Missing` mileage (`43.77%`, `n=594`).
  - Older registration years: `2016` (`77.57%`), `2017` (`81.84%`).
  - Retrospective actual-price tails: `<10k` EUR (`76.40%`), `>=100k` EUR (`77.29%`).
  - Markets/platforms: `marktplaats` (`82.36%`), `CH` (`85.55%`), `diesel` (`85.79%`).
- **Note:** Actual-price bands (`price_band`) are **retrospective diagnostics** conditioned on realized `price_eur` (unknown at inference time).

## 7. Limitations & Engineering Reliability
1. **Asking price vs. transaction price:** Models predict advertised asking prices, not negotiated transaction prices or mechanical condition.
2. **Marginal conformal coverage:** Constant log-space half-width (`±q_hat_log`) produces uniform relative width (`~46.2%`) and under-covers heteroscedastic high-mileage, older, and extreme-price segments.
3. **Group IDs ≠ physical identity:** `normalized_listing_group_id` isolates exact-key listing groups across splits but does not establish physical vehicle identity or merge cross-site listings with edited prices/rounded mileage.
4. **Performance vs. engineering reliability:** Subsequent engineering corrections (singleton handling for missing group IDs, training-derived top-15 makes, retrospective labeling of actual-price bands, conformal input/refit hardening, and median-vs-smearing documentation) improve **methodological rigor and runtime safety**—they **did not** alter or improve the baseline model accuracy reported above.
