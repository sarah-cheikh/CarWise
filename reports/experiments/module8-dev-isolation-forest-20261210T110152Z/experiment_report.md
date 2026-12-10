# M8 Isolation Forest development proof of concept

Run: `module8-dev-isolation-forest-20261210T110152Z`

## Method

M2 FP-Growth remains the principal unsupervised market-pattern discovery method. M8 is an additional unsupervised unusual-listing detector; M3 supplies supporting investigation evidence; M1 remains complementary supervised price estimation.

Isolation Forest was fit on development folds 1–2 only. Fold 0 was held out for candidate scoring, fold 3 calibrated M3 evidence gates, and fold 4 supplied a separate M3 reference pool. Historical calibration/test and sensitivity-test groups were excluded by the frozen loader. All roles are group-disjoint.

The specification-only model uses vehicle age, mileage, horsepower, make, model, fuel, transmission, body type, and seller country. The price-aware model adds the log of finite positive recorded advertised price. Each configuration is fit once; the three contamination settings use training-score quantiles, matching Isolation Forest's contamination threshold behavior. Scores are not probabilities.

## Contamination sensitivity

| Configuration | Contamination | Flagged candidates | Candidate rate |
|---|---:|---:|---:|
| specification_only | 0.5% | 1,221 | 0.51% |
| specification_only | 1.0% | 2,441 | 1.02% |
| specification_only | 2.0% | 5,089 | 2.14% |
| price_aware | 0.5% | 1,296 | 0.54% |
| price_aware | 1.0% | 2,543 | 1.07% |
| price_aware | 2.0% | 5,069 | 2.13% |

## M3 investigation

Calibration policy: `{"status": "calibrated", "calibration_queries": 300, "same_country_reference_cases": 137, "usable_distance_cases": 137, "usable_coverage_cases": 137, "minimum_similarity_distance": 0.12071742676198483, "minimum_feature_coverage": 1.0, "calibration_scope": "calibration queries matched only against reference listings with the same known seller_country; no mixed-country calibration", "derivation": "distance cap = 90th percentile of per-query median verified-neighbor distance; coverage floor = 10th percentile of per-query minimum verified-neighbor feature coverage; calibration fold only"}`.
Candidates were selected by deterministic sampling from the union of 2% flags. Candidate groups were excluded at retrieval. Calibration queries and investigations use same-country reference listings only; the runner returns insufficient evidence when candidate country is missing or no same-country reference exists. It does not fall back to a mixed-country price pool. Valid comparables require distinct normalized groups, recorded-attribute verification, finite positive asking prices, the calibration-derived distance and feature-coverage gates, and at least five prices. Country composition is recorded per case.

Currency provenance is unresolved. No conversion was attempted; any price distribution is limited to the recorded values and is not a cross-market or overpricing conclusion. Where evidence gates fail, the outcome is explicitly insufficient evidence.

## Representative cases

See `representative_cases.csv` for up to five deterministic examples. Values in that file may include explicit insufficient-evidence outcomes.

## Limitations

This development-only proof of concept has no ground-truth anomaly labels and therefore reports no accuracy, precision, recall, fraud detection, or validated overpricing detection. Listings are not physical-car identities; normalized groups are duplicate proxies. Anomaly scores are relative ranking signals, not probabilities. Asking-price currency provenance and cross-source comparability remain unresolved.

## Reproducibility

See `configuration.json` and `run_metadata.json` for seed, frozen dataset and manifest hashes, package versions, populations, score thresholds, feature lists, and source hashes.

## Population and integrity checks

| Role | Fold(s) | Rows | Normalized groups |
|---|---:|---:|---:|
| candidate_test | 0 | 238,336 | 195,091 |
| training | 1, 2 | 476,671 | 390,185 |
| m3_calibration | 3 | 238,336 | 195,094 |
| m3_reference | 4 | 238,336 | 195,093 |

All 6 role-pair group intersections were zero. The frozen loader verified the dataset/manifest hashes, excluded historical calibration/test and sensitivity-test groups, and verified grouped folds. For the 100 investigated candidates, M3 returned zero candidate-group overlaps and zero duplicate groups among returned neighbors.

## Anomaly-score distributions

Scores are `-score_samples`; larger values are more unusual, not probabilities.

| Configuration | Min | P25 | Median | P75 | P95 | P99 | Max |
|---|---:|---:|---:|---:|---:|---:|---:|
| specification_only | 0.305179 | 0.320643 | 0.325067 | 0.329946 | 0.337229 | 0.342780 | 0.363081 |
| price_aware | 0.301609 | 0.316066 | 0.319699 | 0.323935 | 0.330651 | 0.336241 | 0.360590 |

## M3 investigation outcomes

- `insufficient_evidence`: 69 of 100 sampled flagged candidates.
- `evidence_sufficient_currency_provenance_unresolved`: 25 of 100 sampled flagged candidates.
- `insufficient_evidence_similarity_or_coverage`: 6 of 100 sampled flagged candidates.

Same-country references were used for all 100 cases. The minimum comparable count was 5 for price summaries; 25 cases passed the evidence gates, with currency provenance still unresolved. The other cases returned insufficient-evidence outcomes.

## Execution record

See `execution_record.json` for the exact command, exit status, environment versions, timing, and console log. No runtime warnings or errors were emitted. Peak process memory was not captured by the execution host.
