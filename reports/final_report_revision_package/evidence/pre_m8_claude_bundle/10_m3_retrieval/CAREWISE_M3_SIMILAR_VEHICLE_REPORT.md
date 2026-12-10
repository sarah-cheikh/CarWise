# CareWise M3: Similar Vehicle Analysis

## Existing implementation

`src/similarity/finder.py::SimilarListingFinder` is an indexed, exact make/model-family retrieval engine. It is not a generic nearest-neighbor estimator and does not use the `gower` package. `CarWiseService` constructs one finder from its pool and calls `finder.query()` for each vehicle.

- **Features:** numeric vehicle age, mileage, and horsepower; categorical fuel, transmission, body type, and seller country. The candidate family is restricted to exact normalized make/model.
- **Distance:** a custom weighted Gower-like distance. Numeric absolute differences are divided by each pool feature’s 1st-to-99th percentile range and capped at 1. Categorical values use a 0/1 mismatch. Contributions are averaged over features observed in both query and candidate. `domain` weights age 3, mileage 2, power 1.5, fuel 1.5, transmission 1, body 0.5, country 0.5; `uniform` and `numeric_only` alternatives also exist. Ties use a stable listing-ID order.
- **Technical compatibility:** known disagreements in fuel, transmission, body, or valid horsepower are filtered. Power must satisfy `10 < hp < 1000` and is compared using a log-ratio tolerance estimated from adjacent horsepower levels within make/model/fuel/eight-year cohorts. The pool-level tolerance from this v2 reference was **0.03718**. A single global tolerance is used after estimation.
- **Missing values:** missing dimensions do not contribute to distance or its denominator. Missing/generic technical values prevent verification and remain in `exploratory_neighbors`; known mismatches are excluded. Optional `min_feature_coverage` can filter candidates, but the default is no minimum.
- **Selection and evidence:** default `k=20` (minimum accepted `k=5`). Verified and exploratory lists are separate. Price statistics use only returned verified neighbors; at least five positive prices and relative price IQR ≤0.23007 are required for `moderate` / eligible status. This IQR cutoff is an initial product guardrail, previously calibrated on an inspected development split—not a confidence score or independently calibrated threshold.
- **Backend contract:** `CarWiseService.evaluate_vehicle()` strips asking-price fields before Module 3, calls the finder with `k` and optional `exclude_group_id`, and exposes the existing structured `comparative_result`. Module 1 and M2 outputs are independent of this retrieval. The finder and service/API implementation were not changed.

The finder depends on NumPy, pandas, and `clean_and_normalize`; its distance is implemented locally. An optional Gower dependency in the environment is not invoked. Existing focused tests and artifacts are `tests/test_similarity_engine.py`, `reports/similarity_feature_audit.md`, `reports/similarity_engine_comparison.md`, `reports/results/metrics/similarity_engine_validation.json`, and `docs/similarity_engine.md`. The older seed-4217 comparison was not reused as development evidence because it predates the frozen v2 population and is not an untouched evaluation.

## Controlled v2 development diagnostics

The experiment used only the frozen v2 development population and its reproduced fold assignment digest. Fold 0 supplied **238,336** possible query rows; folds 1–4 supplied **953,343** reference rows, reduced to **780,372** unique listing-group representatives. A deterministic, disclosed sample of **499 queries** was selected: 30 each from the ten most common makes in fold 0, plus up to 200 from other makes. Asking price was excluded from each finder input and read only after retrieval for the descriptive price-median comparison. Query and reference groups had **zero overlap**.

No relevance labels are available. Similarity, feature deltas, output coverage, and post-retrieval price error are diagnostics only; they do not validate retrieval relevance or future price accuracy.

| Diagnostic | Current domain weights | Uniform weights | Domain + minimum 6/7 observed features |
|---|---:|---:|---:|
| Queries | 499 | 499 | 499 |
| Moderate / price eligible | 215 | 214 | 215 |
| Limited | 77 | 78 | 77 |
| Insufficient | 207 | 207 | 207 |
| Queries with ≥5 verified matches | 286 | 286 | 286 |
| Median verified returned | 18 | 18 | 18 |
| Median top-list feature coverage | 100% | 100% | 100% |
| Returned neighbors below 70% feature coverage | 0 | 0 | 0 |
| Group leakage / duplicate-group violations | 0 / 0 | 0 / 0 | 0 / 0 |
| Median relative price IQR among eligible queries | 0.154 | 0.156 | 0.154 |
| Median query-price absolute error after retrieval* | €1,560 | €1,522.50 | €1,560 |

\*Descriptive error of the verified-neighbor median against each held-out development listing’s asking price, for eligible queries only. It is not ground-truth relevance, was not used to tune, and does not establish a performance advantage.

The six-of-seven coverage filter returned exactly the same neighbor counts, statuses, and eligible cases as the current method in this sample. Uniform weights changed distance values (which are not directly comparable across weight schemes) and made negligible changes to eligibility and the post-retrieval price diagnostic. No tested alternative showed evidence sufficient to justify changing the default.

The sample contained missing technical attributes in **37.3%** of queries. Missing technical data and sparse exact make/model families remain the main source of insufficient evidence. For verified returned neighbors, median age difference was 0 years, median absolute mileage difference was about 13,549 km, and median relative horsepower difference was 0; these outcomes are partly enforced by the exact-family and technical-compatibility filters. The sample covers many makes, but has only a few queries for rare makes, so it cannot establish segment-level quality.

## Decision and limitations

No M3 retrieval-algorithm change is justified by this controlled comparison. The current engine already normalizes numeric ranges, separates unverified technical records, excludes known mismatches, and exposes candidate feature coverage. A stricter missing-feature threshold did not improve diagnostics because top returned matches in this sample already had complete query-feature coverage. The default exact-family restriction is conservative and prevents cross-brand matches; the tradeoff is that rare or mislabeled make/model families can return insufficient evidence rather than broader, less comparable vehicles.

Limitations remain: no supervised relevance labels; only one outer fold and a 499-query diagnostic sample were evaluated; group IDs are duplicate proxies, not physical-vehicle identity; version/trim, condition, drivetrain, and listing age are not controlled; normalized categories can be wrong; and the relative-IQR threshold lacks independent calibration. The historical seed-4217 results are not treated as an untouched holdout. The current audit therefore supports preserving the implementation, but does **not** certify retrieval quality or subgroup performance.

## Runtime, reproducibility, and integration

The diagnostic run completed in **86.5 seconds**. Available memory was about **18.5 GB** at start and **17.1 GB** at completion; process RSS was about **0.16 GB** at start and **1.67 GB** at completion. Peak RSS was not sampled. Runtime metadata records Python 3.11.18, NumPy 2.4.6, pandas 3.1.1, scikit-learn 1.9.1, source hashes, dataset and manifest hashes, and the fold digest.

The backend service contract remains unchanged and the focused suite passes. M3 is ready for first-version interface integration through `CarWiseService`; this work did not connect or redesign a Streamlit page. The interface should preserve the verified/exploratory distinction and show status/reasons, feature coverage, and the limitations of observed asking prices.

Experiment artifacts: `reports/experiments/module3-dev-retrieval-20261208T161500Z/` (`summary.json`, `query_diagnostics.csv`, `run_metadata.json`).
