# Module 3 Similarity Engine: Validation Comparison

Validation ran on 240 held-out query listings across six families: Volkswagen
Golf, BMW M3, BMW X3, Ford Mustang, Volvo XC60, and Tesla Model S (40 per
family). The seed was 4217, with a grouped 80/20 reference/query split. No
normalized group crossed the split. `price_eur` was removed from query payloads
and read only after retrieval to score the median neighbor asking price. Prices
are advertised asking prices, not transaction prices.

## Overall results

| Metric | Previous broad-tier baseline | New strict matches | New missing-field relaxation |
|---|---:|---:|---:|
| Queries | 240 | 224 | 16 |
| Median candidates actually ranked | 5,604 | 195 | 35.5 |
| Median eligible, including missing-spec candidates | 5,604 | 334 | 35.5 |
| Median returned | 10 | 10 | 10 |
| Technical compatibility, among fully observed neighbors | 72.7% | 100% | 100% |
| Mean query-relevant feature coverage | 96.7% | 100.0% | 84.5% |
| Median comparable-price IQR | €4,820 | €4,675 | €4,833 |
| Median absolute error of neighbor-price median | €2,502 | €2,782 | €5,387 |
| Median absolute percentage error | 7.40% | 7.53% | 21.26% |

The new matcher eliminated known technical mismatches among fully observed
returned neighbors in this sample and cut the ranked candidate set sharply.
Price error was worse than baseline overall, especially at the missing-field
relaxation. The objective achieved here is technical comparability and explicit
evidence reporting; the results do not support claiming better price estimates.

## Family breakdown

| Family | Baseline compatibility | New compatibility | Baseline price MdAE | New price MdAE | New insufficient share |
|---|---:|---:|---:|---:|---:|
| Volkswagen Golf | 72.2% | 100% | €1,340 | €1,540 | 0.0% |
| BMW M3 | 63.0% | 100% | €2,421 | €3,167 | 2.5% |
| BMW X3 | 84.3% | 100% | €3,365 | €3,550 | 0.0% |
| Ford Mustang | 73.4% | 100% | €3,913 | €3,070 | 0.0% |
| Volvo XC60 | 83.3% | 100% | €2,408 | €2,605 | 0.0% |
| Tesla Model S | 59.4% | 100% | €2,377 | €4,563 | 0.0% |

The Tesla and BMW M3 price errors are clear regressions. The BMW M3 sample also
contains unusual normalized combinations (including SUVs, diesels, and
electric listings under the `m3` family); they pass only when the query and
candidate agree on known technical fields. These cases point to upstream
model-label quality that this engine cannot resolve with the available
columns. The Mustang result improved, while the other family price errors were
slightly worse.

## Evidence bands and limits

Across 240 new-engine queries, 111 (46.3%) were strong, 112 (46.7%) moderate,
16 (6.7%) limited, and 1 (0.4%) insufficient. Strong evidence had a €2,513
median asking-price error versus €3,575 for moderate evidence in this sample;
this is descriptive, not confidence calibration. The power log-step estimated
from the 80% reference split was 0.0337; it is distribution-dependent and can
change with the reference pool. No drivetrain comparison was possible because
`drive_type` is absent from the pool.

Distances are reported for debugging and within-engine ranking. Baseline and
new distances are not directly compared because their eligible sets differ.
The detailed reproducible report, including status and per-family summaries
and representative examples, is in
[`results/metrics/similarity_engine_validation.json`](results/metrics/similarity_engine_validation.json).
