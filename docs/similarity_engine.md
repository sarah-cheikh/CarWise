# Module 3 Similarity Engine

## Matching and evidence contract

The finder requires an exact normalized make/model family and then ranks within
that family. It filters candidates that disagree on known technical attributes.
Missing or generic make/model keys (`andere` or `other`) do not form an eligible
family and return no comparable estimate.
The returned `neighbors` (also exposed as `verified_neighbors`) are listings
matched on the recorded power, fuel, transmission, and body attributes when all
of those query and candidate fields are present. This is a match on recorded
data, not proof of engine-code or mechanical identity; the values are produced
by upstream normalization and may be incomplete or misclassified.

Rows with unknown technical attributes are returned separately in
`exploratory_neighbors`. Missing values and the normalized generic value
`other` count as unknown. They never enter `neighbors` or the comparable-price
aggregation. Known mismatches are excluded from both sets. Exploratory asking
prices are raw listing details only and must not be combined into an estimate.

`k` must be at least 5 so the evidence status is not determined by a caller
requesting a result list too short to satisfy the product minimum. The initial
product policy is:

| Recorded-attribute matches | Status | Comparable-price estimate |
|---:|---|---|
| 0–2 | `insufficient` | Suppressed |
| 3–4 | `limited` | Suppressed |
| 5+ with at least 5 positive prices and acceptable dispersion | `moderate` | Eligible |
| 5+ but fewer than 5 positive prices | `limited` | Suppressed |
| 5+ with excessive/undefined relative price IQR | `limited` | Suppressed |

The status thresholds are initial product thresholds, not statistically
optimal values or confidence intervals. `SimilarityResult.status` preserves a
human-readable string; `status_code` is a stable machine-readable value
(`insufficient`, `limited`, or `moderate`), and `reasons` gives structured
reason codes. `evidence` repeats these fields and reports missing query fields,
candidate/returned counts, coverage, distance, price dispersion, median age
difference, and median mileage ratio.

Price dispersion is measured as `(Q3 - Q1) / median` over positive prices from
the returned recorded-attribute matches. The initial maximum is
`DEFAULT_MAX_RELATIVE_PRICE_IQR = 0.2300707934983913`. It was calibrated on the
already inspected seed-4217 development split and is only an initial product
guardrail. It has not received independent calibration and is not claimed to be
statistically optimal or a confidence score. The implementation has not passed
an independent final evaluation. No query price is used by retrieval, ranking,
compatibility, or the evidence policy; it may be compared with the returned
distribution only after retrieval.

## Power compatibility threshold

For each reference listing with valid power (`10 < hp < 1000`), the finder
groups by normalized make, model, fuel, and eight-year registration cohort
(`reg_year // 8`). It sorts the distinct horsepower values within each cohort,
computes each positive adjacent gap as `ln(hp[i+1]) - ln(hp[i])`, concatenates
those gaps, and takes their median. That median is the single global threshold
`T`. A candidate with known power is admitted when:

```text
abs(ln(candidate_hp / query_hp)) <= T
```

The measured full-pool value is about `0.0318` (an upward ratio step of about
3.2%). The inspected seed-4217 80% reference split produced `0.0337`; each value
comes from applying the formula above to a different pool. The finder estimates
`T` once from its reference pool, so it is data-composition-sensitive and can
vary across datasets. A single global log-power gap is only a specification
proxy; it does not establish engine-code equivalence. The threshold algorithm
and compatibility rule are unchanged.

## Validation and diagnostic scripts

`scripts/validate_similarity_engine.py` is configured for one grouped 80/20
holdout with seed `20261206`, capped samples across the represented vehicle
families, and `k=20`. Query groups are excluded again at retrieval, and query
prices are removed from retrieval payloads and used only for scoring. It
compares the broad-tier baseline, the recorded-attribute matches, and a
counterfactual exploratory listing-price diagnostic. Exploratory scores are not
product estimates. The earlier checked results in
`reports/results/metrics/similarity_engine_validation.json` use seed `4217`;
that holdout has already been inspected and is not an untouched final
evaluation.

`scripts/diagnose_proximity.py` uses the seed-4217 development split to report
eligible price error by data-derived quartiles of neighbor distance, age
difference, and mileage ratio. It is diagnostic only and adds no proximity
gate.

The pool does not contain usable `drive_type`; source review found that field
fully missing. `version` is sparse free text and is not treated as a reliable
configuration key. These gaps limit technical equivalence claims, particularly
for configurations whose trim or battery variant is not represented in the
structured fields.

Other known data limitations:

- These are advertised asking prices, not transaction prices.
- Version/trim matching is not implemented.
- Drivetrain and engine displacement are unavailable in the pool.
- Accident and service history are not sufficiently available.
- Vehicle condition is not controlled.
- Country and source differences can affect asking-price distributions.
- A normalized family label can contain different vehicle configurations.
- Seed-4217 results are development evidence, not independent final validation.
- The relative-IQR cutoff has not received independent calibration.
- The current implementation has not passed independent final evaluation.

## API and operation

Create one `SimilarListingFinder` from the reference pool and reuse it across
queries. `SimilarityResult` exposes verified/recorded-attribute matches in
`neighbors` and `verified_neighbors`, exploratory listings in
`exploratory_neighbors`, `price_stats` only when price eligibility passes,
`price_estimate_eligible`, and the machine-readable `status_code` and `reasons`.
Returned rows include `distance`, `feature_coverage`, and
`technical_coverage`. Distance/proximity measures are descriptive; the
proximity diagnostic does not gate estimates.

For an existing listing, callers must pass its known
`normalized_listing_group_id` as `exclude_group_id`; exclusion happens before
eligibility, ranking, and price aggregation. The group key is a duplicate-group
proxy, not proof of physical-car identity. For a manually entered vehicle with
no known group ID, repost detection is not guaranteed.

The app has no Module 3 call site yet. Streamlit integration and resource
caching are outside this change. Do not load the pool separately for each
query. In the current local benchmark on the 1,639,534-row pool, parquet load
took 0.945 s and finder initialization took 27.151 s. Thirty warm Volkswagen
Golf queries (`k=20`) had 157.93 ms median, 232.36 ms p95, and 367.72 ms maximum
latency. A 10 ms polling sample measured process peak RSS at 1,170.2 MiB; short
transient peaks between polls may be missed. These are single-environment
measurements, not production service guarantees.

## Similarity validation clarifications

The development validation artifact's 100% strict-tier compatibility is a recorded-attribute compatibility check, not price accuracy and not proof of engine/trim identity. Query duplicate groups are excluded from the retrieval pool in that protocol; the group key is only a near-duplicate proxy, and unseen reposts/physical-car identity are not guaranteed. The `feature_coverage` diagnostic is reported, but the current finder has no default 6/7 coverage cutoff (`min_feature_coverage=None`); such a cutoff is not an active policy. Comparable price aggregation still requires at least five eligible positive-price recorded-attribute matches with acceptable relative IQR. The saved seed-4217 development result is distinct from the current seed-20261206 validation script protocol.
