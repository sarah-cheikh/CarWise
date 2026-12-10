# CareWise Stage 2C: M1 conformal intervals

## Method and data lineage

The existing `models/hgbr_primary.joblib` bundle was reused; the HistGBR and its fitted feature builder were not retrained. The original grouped 70/15/15 split (seed 42; `normalized_listing_group_id`) was replayed from `data/processed/d2_cleaned.parquet`, and verified feed-error rows were excluded as in `src/models/train_price_models.py`. The filtered partitions were 1,402,648 train, 300,241 calibration, and 300,663 test rows. Group overlap checks passed (1,147,668 / 245,930 / 245,936 unique groups respectively).

Split conformal uses absolute residuals in log-price space and the exact finite-sample order statistic `k = ceil((n_cal + 1) * 0.90)`. For `n_cal=300,241`, `k=270,218` and the corrected `q_hat_log=0.2289902451`. EUR bounds are `exp(pred_log ± q_hat_log)`; the point estimate remains `exp(pred_log)` (conditional median).

The estimator was fit on the training partition, not calibration rows. The calibration partition is group-disjoint and its labels were used only to calibrate intervals in the original training workflow. However, the original model comparison and ablations reported interval metrics derived from this same calibration partition, so complete independence from prior model-selection evidence cannot be established. The historical test partition was also used for model comparison and is **exploratory**, not an untouched final test. Results below do not establish a fresh conformal coverage guarantee.

## Exploratory historical-test results

On 300,663 rows, empirical 90% interval coverage was **90.0407%**. Mean and median widths were **€14,275.61** and **€10,922.56**. Mean lower and upper bounds were **€24,575.91** and **€38,851.51**. Median point prediction was not used to form an interval via smearing. The saved model's ordinary point metrics reproduced the historical results: EUR MAE **€3,684.93**, EUR RMSE **€20,997.15**, log MAE **0.11031**, log RMSE **0.16127**, log R² **0.94085**.

Observed subgroup coverage (descriptive only; coverage is marginal overall, not guaranteed within segments):

| Segment | n | Coverage | Median width |
|---|---:|---:|---:|
| Missing one or more primary features | 124,762 | 88.72% | €12,102.97 |
| All primary features present | 175,901 | 90.97% | €10,144.81 |
| Seller country DE | 142,235 | 91.28% | €11,490.92 |
| Seller country NL | 45,583 | 87.52% | €10,884.59 |
| Registration year 2016 | 15,753 | 77.57% | €5,045.93 |
| Registration year 2026 | 49,369 | 94.76% | €17,377.33 |
| Mileage 200k–300k km | 7,107 | 72.65% | €5,184.15 |
| Mileage >300k km | 1,076 | 56.13% | €4,682.63 |
| Missing mileage | 594 | 43.77% | €16,513.11 |
| Actual price <€10k | 25,946 | 76.40% | €4,027.74 |
| Actual price ≥€100k | 6,812 | 77.29% | €66,498.53 |

Actual-price bands are retrospective diagnostics; they are not available at prediction time. The coverage gaps in older, high-mileage, missing-mileage, and price-tail segments show that the global interval does not provide reliable conditional coverage.

## Quantile correction and production status

The prior helper converted `k/n` through `np.quantile(..., method="higher")`, which may select score `k+1` instead of the required `k`-th score. The Stage 2C runner recalculated the exact order statistic and did not modify the saved artifact. Its stored `q_hat_log` was `0.2289922863`, slightly higher than the corrected threshold. `src/evaluation/conformal.py` now selects the exact order statistic; for sample sizes too small to provide a finite threshold, it returns an unbounded interval rather than claiming finite-sample coverage.

Focused tests pass: `8 passed` (six existing scikit-learn `TargetEncoder` deprecation warnings). The evaluation completed in **24.5 seconds**. Process RSS snapshots were 193 MB at start, 2.93 GB after grouped split construction, and 1.65 GB at completion; peak system memory was not available through the host query. Stage 2C is **partially validated**, not ready for an unqualified production coverage claim. Before production integration, refresh the serialized conformal state with the corrected quantile from a calibration partition whose role is frozen before model selection, then evaluate on a genuinely untouched, group-disjoint population. Keep the displayed explanation explicit that bounds concern advertised prices and subgroup coverage is not guaranteed.

## Artifacts

- Experiment: `reports/experiments/module1-stage2c-conformal-20261208T151200Z/`
- `prediction_intervals.csv`: row-aligned predictions, EUR intervals, actual prices, and coverage indicators.
- `subgroup_metrics.csv`: overall feature, country, registration-year, mileage, and retrospective price-band slices.
- `metrics.json` and `run_metadata.json`: metrics, partition checks, hashes, calibrator values, package versions, runtime, and status.
