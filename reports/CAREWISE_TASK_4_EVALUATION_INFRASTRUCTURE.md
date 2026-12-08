# CareWise Task 4 — Development Evaluation Infrastructure

**Audit date:** 2026-12-08
**Status:** development-only split and additive metric utilities; no model training or selection.

## Split design

`src/evaluation/splits.py` creates deterministic, group-disjoint folds using seeded greedy assignment by row count. Repeated group keys are assigned together. Missing group IDs are unique singleton groups. The resulting split manifest records the dataset checksum, strategy, random state, fold row/group counts, assignment checksum, role and limitations. It refuses roles other than `development_train`, labels itself `development_only`, and does not create a final test partition. The writer uses exclusive creation to protect previous outputs.

`scripts/create_evaluation_manifest.py` reconstructs the historical seed-42 grouped partition, excludes its calibration and test rows, and removes every group in the filtered seed-20261207 sensitivity-test partition before assigning the five development folds. Final verification found the earlier manifest overlapped 210,969 rows with that sensitivity-test partition; it is superseded. The corrected v2 manifest records 1,191,679 eligible rows and 975,463 groups. It asserts the expected historical filtered counts, sensitivity-test exclusion counts, and zero overlap with historical calibration/test rows. These partitions are recreated only to exclude them; no predictions, metrics or candidate-selection decisions use their outcomes. It is not a new untouched test set.

The group is `normalized_listing_group_id`, an exact normalized listing tuple proxy based on make/model/year/mileage/asking price. It is not persistent physical-vehicle identity and cannot keep the same vehicle listed at different prices together. Consequently, these folds measure internal development behavior under this proxy, not future listings or vehicle-level independence.

## Standardized metrics

Additive utilities in `src/evaluation/metrics.py` leave existing public metric functions unchanged. The new `compute_standardized_metrics` validates aligned, finite, strictly positive EUR target/prediction arrays and refuses to drop invalid rows. It reports MAE, RMSE and median absolute error in EUR; MAE/RMSE/R² in log-price space; MdAPE, bounded sMAPE and WAPE; and, when both valid interval endpoints are supplied, marginal coverage, mean/median width and relative width. R² is `None` for a single row or constant log target. MdAPE retains its low-price sensitivity rather than hiding it; sMAPE is bounded for positive values and WAPE is price-weighted.

`build_standard_segment_frame` supports country, age, mileage, make/model, missing-primary-feature, retrospective actual-price band and an optional explicitly documented time period. Actual price bands are tagged retrospective and are never declared model features. `evaluate_standardized_segments` reports every observed segment with row/group counts and labels low-support slices `insufficient_evidence`, returning null metric values rather than silently dropping them. Its default minimum is 500 rows and 500 groups. The output identifies row-weighted aggregation; group-weighted summaries are not computed. Relative interval width is normalized by the point prediction.

Interval coverage is marginal on the evaluated sample. Segment coverage is available by applying the same metric bundle per segment, but neither marginal nor segment coverage establishes conditional coverage guarantees. Future reports should expose known undercoverage among high-mileage, high-price and low-price vehicles and include support counts.

## Temporal and final-test boundary

The current local snapshot has only a narrow, semantically unverified observation window; it lacks independently collected later snapshots and timestamped repeated prices. It cannot support a defensible chronological future-market benchmark, same-vehicle price tracking, or longitudinal depreciation claim. This infrastructure intentionally does not manufacture a temporal split. No genuinely untouched final test set is created here.
