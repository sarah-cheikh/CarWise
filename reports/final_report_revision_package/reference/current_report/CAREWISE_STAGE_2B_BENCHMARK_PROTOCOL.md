# CareWise Stage 2B Benchmark Protocol

## Purpose and boundary

Stage 2B compares the frozen production HistGradientBoostingRegressor recipe with a separate group-aware target-encoding candidate. Results are internal development evidence only. The production service, model artifact, v2 manifest, datasets, and existing reports remain unchanged. Use only `reports/experiments/module1-dev-groupcv-seed42-v2/`; the `module1-dev-groupcv-seed42/` v1 manifest is superseded and prohibited.

## Population and folds

The population is exactly the 1,191,679 filtered rows and 975,463 normalized listing groups reconstructed by the v2 manifest from the SHA-256-pinned `data/processed/d2_cleaned.parquet`. Reconstruct the original seed-42 grouped train/calibration/test partitions, retain only the filtered historical training rows, then exclude every group in the seed-20261207 sensitivity-test partition. Historical calibration/test rows and sensitivity-test groups are excluded. Reconstruct the five seeded greedy group folds and verify the stored assignment digest, per-fold row/group counts, and isolation before fitting.

The grouping key is the existing normalized make/model/registration-year/mileage/asking-price tuple proxy. It is not a physical vehicle identifier. Asking price is used only as the target and as part of this pre-existing duplicate grouping proxy; it is never supplied as an estimator feature. No final test set is created or accessed.

## Candidates

1. **Production baseline recipe:** `CarWiseFeatureBuilder` with `include_source_site=False`, `include_drive_type=False`, native missing-value handling, and `min_model_freq=50`; `build_hgbr_pipeline()` with its production defaults; existing row-wise, inner five-fold scikit-learn `TargetEncoder` for `make_clean` and `model_clean`.
2. **Group-aware encoding candidate:** identical fold-local feature building and HistGBR hyperparameters. Replace only high-cardinality make/model encoding with `GroupAwareTargetEncoder`, passing outer-training group IDs. Encode low-cardinality categories using the production `OrdinalEncoder` settings. This candidate is experimental and is not promoted into production.

Each outer fold fits the feature builder, rare-model vocabulary/imputation, categorical encoders, and estimator using only that fold's fit rows. Validation rows are transformed and predicted only. Validation targets are used only for scoring and retrospective actual-price segments. The row-wise baseline encoder remains row-wise by definition, so baseline results quantify the current recipe under group-disjoint outer evaluation; they do not make its inner cross-fitting group-aware.

## Metrics and reporting

Save per-fold metrics and pooled out-of-fold metrics for each candidate using the existing standardized metric utility: EUR MAE (primary), EUR RMSE, median absolute error, log-price MAE/RMSE/R², MdAPE, sMAPE, and WAPE. Save every out-of-fold prediction with candidate, fold, source row index, group ID, actual log/EUR price, and predicted log/EUR price. Report subgroup row/group counts and metrics for country, vehicle age, mileage, make/model, missing primary features, and retrospective actual-price ranges. Derive the missing-feature flag from normalized validation metadata before categorical nulls are replaced by the model's `Missing` sentinel; keep other segment labels based on the feature-builder representation. Suppress low-support cells using the established minimum of 500 rows and 500 groups; retain their counts/status.

Record fold-level and wall time through evaluation, shared preprocessing time, candidate encoding/model time, full candidate and encoder configurations, production HistGBR parameters, realized iteration count, feature count, package versions, Python/OS, Git commit/dirty state, SHA-256 hashes of the runner and relevant implementation files, dataset checksum, frozen manifest and split-manifest checksums, and fold assignment checksum. Output serialization time is excluded from the wall-time field. Model complexity comparison is descriptive (same HistGBR configuration, realized iteration count, and feature count); this stage is not a hyperparameter search.

No conformal interval coverage is computed in Stage 2B: the v2 protocol has no calibration partition, and historical calibration rows are excluded. Do not load the production conformal object or claim 90% interval coverage from these CV scores. Interval evaluation requires a separately approved calibration/evaluation design.

## Leakage controls

- Load only the exact v2 experiment and split manifests and verify the dataset checksum before loading rows.
- Reconstruct exclusions and folds; reject count, digest, or isolation mismatches before any fit.
- Never access v1, historical calibration/test labels for selection, or sensitivity-test groups for fitting/scoring.
- Do not pass `price_eur`, asking-price aliases, prior-price fields, price evaluation labels, identifiers, group IDs, timestamps, or metadata into features or encoders. `price_eur` is used as `y` and for explicitly retrospective segment labels only.
- Fit all transformations, target encodings, and the estimator inside each outer fit fold. Do not pass outer-validation targets or groups to fit/encoding methods.
- Reserve the run ID and create a `running` status marker before loading data or fitting. Refuse existing run IDs. Mark successful output `completed`; mark caught failures `failed`. A run left at `running` after interruption is incomplete and must not be treated as a result. Never overwrite the frozen manifests, production artifact, or earlier reports.

## Experiment sequence and selection

1. Validate v2 manifest schema, dataset checksum, reconstruction counts, excluded partitions, fold digest, and group isolation. Stop on any mismatch.
2. Run focused synthetic tests and a limited technical smoke test for both candidate paths and output serialization. Do not use these results for model selection.
3. Run one five-fold baseline reproduction and one five-fold group-aware candidate using identical outer folds and fixed HistGBR parameters. No broad search or feature expansion.
4. Compare pooled out-of-fold EUR MAE as the primary criterion, with EUR RMSE and log-space metrics as secondary evidence. Show paired per-fold differences, fold variability, and subgroup support/performance. A candidate is not recommended solely on a pooled gain if fold results or supported segments show material regressions; document tradeoffs instead of applying an unvalidated numeric cutoff.
5. Preserve both candidate results and the production artifact. Any production change, conformal recalibration, or final-test claim requires a separate review and evaluation protocol.

## Interpretation limits

The grouping is a listing-duplicate proxy, the dataset's upstream revision/currency lineage is not fully established, and no independent future snapshot or untouched final test exists. Results must be described as development-only performance on this fixed snapshot, not vehicle-independent or future-market performance. The historical seed-42 test and seed-20261207 sensitivity evaluation have already informed prior work and remain unavailable for Stage 2B selection.
