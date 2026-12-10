# CareWise Price Dynamics Intelligence — D3 Data Feasibility Audit

**Audit date:** 8 December 2026
**Scope:** Read-only local data/schema/quality review and comparison with the public dataset description. No source records were changed, no model was trained, and no project dependency or production module was changed.

## Executive finding

The exact renamed file exists and matches the expected dataset’s reported row count and column schema: `data/raw/d3_price_dynamics.parquet`, 679,148 rows × 24 columns. The local file’s schema and dimensions match the public KTHESAT dataset card, but the local file’s checksum was not found in an immutable upstream release manifest, so exact byte-for-byte provenance is not established.

**D3 is not currently suitable for price-reduction modeling.** Its `price_drop_eur` is zero for every row. Where `previous_price_eur` is populated (451,120 rows), it exactly equals `price_eur`; neither `previous_price_eur > price_eur` nor `previous_price_eur < price_eur` occurs. This conflicts with the dataset card’s description of `previous_price_eur` as an initial price and `price_eur` as a final price. The data therefore does not verify that `previous_price_eur` represents an earlier asking price, despite the field name and publisher description.

Every row has an `id`, and all IDs are unique. The file is a one-row-per-ID table, not a repeated timestamped price series. It includes a first-seen timestamp, a delisting timestamp, and a duration-like value, but no observed price-change timestamps, active/censored indicator, or verified sale outcome. Delisting must not be treated as a confirmed sale.

**Recommendation:** Do not train or claim a Price Dynamics model from this file as it currently stands. The strongest immediate contribution is this data-validity finding. Reopen the modeling question only after the data provider explains or corrects the price-history fields and supplies a versioned data dictionary/source snapshot. If reliable dated price observations become available, a focused within-listing price-change analysis would complement M4; it would answer a different question from M4’s cross-sectional age/mileage scenarios.

## 1. Dataset identity and provenance

| Property | Verified local result |
|---|---|
| Exact path | `data/raw/d3_price_dynamics.parquet` |
| File size | 27,320,023 bytes (about 26.1 MiB) |
| Parquet rows / row groups | 679,148 / 6 |
| Columns | 24 |
| SHA-256 | `90e675b571ef995534c530c0f09f1635a7e91688095a24e896a9e36c622c1df2` |
| Filesystem modified time | 20 November 2026 (local file metadata; not a source-version date) |
| Format | Apache Parquet; queried using local PyArrow metadata and bounded record batches |

The public [KTHESAT European Used Cars Sold & Days on Market dataset card](https://huggingface.co/datasets/KTHESAT/european-used-cars-sold-days-on-market) currently reports 679,148 rows, the same 24 field names/types, and a CC-BY-NC-SA-4.0 license. Its current dataset card calls the records sold/delisted and describes `previous_price_eur` as initial price, `price_eur` as final price, and `price_drop_eur` as the price reduction. The local file matches the advertised schema and row count, but the card is mutable and does not provide a checksum matching this local file. Its displayed total file size also differs from the local file. **Identity is therefore a strong schema/shape match, not proof of the exact upstream revision or data lineage.** Check source revision and license applicability before redistribution.

The existing [data inventory README](../data/README.md) says D3 is absent. That statement predates this renamed file and is now outdated; it was not changed as part of this read-only feasibility audit.

## 2. Columns and physical data types

Types below are read from the local Arrow schema, not inferred from column names.

| Column | Arrow type | Column | Arrow type |
|---|---|---|---|
| `id` | string | `source_site` | string |
| `seller_country` | string | `make` | string |
| `model` | string | `model_group` | string |
| `version` | string | `price_eur` | double |
| `previous_price_eur` | double | `price_drop_eur` | double |
| `price_evaluation` | string | `mileage_km` | int64 |
| `first_registration` | string | `reg_year` | int32 |
| `power_hp` | int32 | `fuel` | string |
| `transmission` | string | `body_type` | string |
| `color` | string | `seller_city` | string |
| `accident_free` | int32 | `first_seen_at` | string |
| `delisted_at` | string | `days_on_market` | double |

## 3. Missingness, duplicates, and validity checks

Nulls are Parquet/Pandas null values; blank counts are whitespace-empty strings and are reported separately. The text columns with notable blanks include `color` (141,812), `body_type` (89,552), `model_group` (22,161), `seller_city` (16,275), `transmission` (3,686), and `model` (3,154). `price_evaluation` has 464,108 nulls and another 2,785 blank strings (466,893/679,148, 68.7% combined). `previous_price_eur` is null in 228,028 rows (33.6%). `accident_free` is null in 102,417 rows (15.1%). `power_hp` has 21 nulls and 7,572 zeros. `color` has one actual null in addition to its high blank count. The core fields `id`, `price_eur`, `price_drop_eur`, `first_seen_at`, `delisted_at`, and `days_on_market` have no Parquet nulls; timestamp strings still require parsing and semantic validation.

`id` is non-null and unique in all 679,148 rows; no repeated ID was found. A full-row fingerprint scan found no duplicate rows. Empty-string conventions mean that “zero nulls” for string columns should not be interpreted as complete information.

Selected numeric distributions (exact quantiles over valid values):

| Field | Valid n | Min | P25 | Median | P75 | P99 | Max |
|---|---:|---:|---:|---:|---:|---:|---:|
| `price_eur` | 679,148 | 2,500 | 17,190 | 24,990 | 36,931.5 | 163,111 | 123,456,789 |
| `previous_price_eur` | 451,120 | 2,500 | 18,244 | 25,990 | 37,990 | 169,990 | 10,000,000 |
| `price_drop_eur` | 679,148 | 0 | 0 | 0 | 0 | 0 | 0 |
| `mileage_km` | 679,148 | 0 | 15,516 | 49,653 | 95,246 | 235,000 | 2,149,384 |
| `days_on_market` | 679,148 | 0 | 0 | 0.7 | 3.4 | 12.0 | 19.5 |

Current prices are positive, but 74 exceed €1,000,000 and the maximum is €123,456,789. These are extreme-value review candidates, not automatically invalid records; no generic trimming or record exclusion was applied. Mileage includes 118 values over 500,000 km and 13 over 1,000,000 km. `reg_year` ranges from 2016 to 2026, while `power_hp` reaches 999. These values warrant source-aware validation before modeling but do not, by themselves, establish errors.

`price_evaluation` is both mostly absent and heterogeneous: observed examples include numeric-looking strings (`0`–`6`) and German text such as `Fairer Preis`, `Guter Preis`, and `Erhöhter Preis`. Its scale, source, and availability meaning are undocumented; do not treat it as a consistent target or feature without clarification.

## 4. Price-history field audit

| Check | Result |
|---|---:|
| `price_eur` present / positive / zero / negative | 679,148 / 679,148 / 0 / 0 |
| `previous_price_eur` present / zero / negative | 451,120 / 0 / 0 |
| Paired previous/current prices equal | **451,120 / 451,120 (100%)** |
| Paired rows with previous price above current | 0 |
| Paired rows with previous price below current | 0 |
| `price_drop_eur` nonzero / positive / negative | **0 / 0 / 0** |
| `price_drop_eur` null | 0 |

For all 451,120 paired rows, `previous_price_eur == price_eur`, and `price_drop_eur == 0`. Arithmetic agrees with a zero change only; the fields contain no positive or negative recorded price reductions. Thus, these checks cannot verify a prior asking price. One plausible explanation is that the exported prior-price field was copied from the current price or that price-change enrichment did not populate this snapshot, but the local data cannot distinguish that from other causes. This is a provider question, not an assumption to bake into a model.

The public card’s initial/final/reduction interpretation conflicts with the local arithmetic. Until clarified, all three fields are unsuitable for estimating price-reduction incidence or magnitude. A nominal zero target for every row would mostly train a detector of the dataset construction, not vehicle/listing price dynamics.

## 5. Timestamps, duration, and delisting status

`first_seen_at` parses for all 679,148 rows. `delisted_at` contains two string encodings: the common space-separated timestamp and 203 ISO timestamps with `T` and trailing `Z`. Parsing with a mixed-format parser handles all 679,148 values. The `Z` suffix explicitly indicates UTC for those 203 records; most other timestamp strings are timezone-naive. Treating naive values as UTC is only a comparison convention, not verified source timezone metadata.

| Field/check | Observed result |
|---|---|
| `first_seen_at` range | 20 Sep 2026 21:36:39 to 11 Oct 2026 12:18:41 |
| `delisted_at` range | 20 Sep 2026 21:36:39 to 12 Oct 2026 23:28:02 |
| Delisted time earlier than first seen | 0 rows |
| Equal parsed first-seen and delisted instants | 288,195 rows |
| `days_on_market` exact zero | 299,975 rows (44.2%) |
| Difference between `days_on_market` and timestamp elapsed duration ≤ 1 day | 679,039 rows |
| Same difference ≤ 2 days | 679,148 rows |
| Maximum absolute duration discrepancy | 1.42 days |

The duration agrees approximately for almost all rows, but is not exactly equal to timestamp subtraction; rounding, collection conventions, timezone handling, or source-side calculation could explain differences. The very high proportion of zero durations and equal timestamps also deserves provider clarification. The data card describes `days_on_market` as time listed before sale, but local timestamp arithmetic alone does not prove listing publication time, removal reason, a completed sale, or the duration’s exact calculation method.

There is no explicit `listing_status`, `is_sold`, `sale_confirmed`, or censoring/event indicator. `delisted_at` is populated for every row and the publisher labels the archive sold/delisted, so this file appears to contain removal/delisting records rather than a current active-listing cohort. It does **not** distinguish a sale from withdrawal, expiration, reposting, or another removal reason. A delisted listing must not be labeled “sold” without independent sale evidence. Nor can active listings be recovered from this all-delisted-only table.

## 6. Listing identity and observation structure

The 679,148 unique `id` values each occur once. There is no URL, repeated-observation timestamp, sequence number, or second row for the same `id` in this file. `first_seen_at` and `delisted_at` are two lifecycle timestamps on a single row; they are not a time series of prices. `previous_price_eur` is a single scalar pair field with current price and does not provide a date or observation key. Repeated `first_seen_at` instants across different IDs do not establish that those rows belong to the same listing or vehicle.

`source_site` plus `id` may identify a record within this file, but no documentation establishes ID persistence across later snapshots. Make/model/year/mileage/city/price combinations are not reliable physical-vehicle identifiers. The file therefore contains **one lifecycle record per listing ID, not repeated timestamped prices per listing**.

## 7. Feasibility by research task

| Task | Feasibility from current D3 | Evidence and limits |
|---|---|---|
| **A. Descriptive price-reduction analysis** | **No-go for real reduction incidence/magnitude.** | `price_drop_eur` is identically zero; paired prior/current prices are identical. Can report this data-quality failure, but not actual price-cut behavior. |
| **B. Regression for reduction magnitude** | **No-go.** | No nonzero or verified reduction target exists. Fitting a regression would learn a constant/field-generation artifact. |
| **C. Classification of future reduction** | **No-go.** | No future observation or verified reduction event label; no repeated time-indexed prices. `price_evaluation` is mostly missing and mixed-format, not a valid substitute. |
| **D. Survival analysis to first reduction** | **No-go for first reduction.** | No time-to-first-cut or cut-event indicator. Lifecycle elapsed time to a delisting-like timestamp is a different outcome. No active/censored cohort or verified sale/removal reason is supplied. |
| **E. Change-point analysis** | **No-go.** | No within-listing price series or timestamped price observations exist; two timestamps and a copied scalar do not define change points. |

Even a descriptive time-to-delisting analysis is not currently a defensible primary target: all records have a `delisted_at` field, there is no active/censored comparison group, and the event meaning is not independently established. It could describe dataset-provided lifecycle durations only after source and timing semantics are confirmed, without calling the duration time-to-sale.

## 8. Recommended CareWise contribution and next step

M4 already produces a **conditional cross-sectional advertised-price scenario** after changing vehicle age and mileage assumptions. D3 would be distinct only if it supplied trustworthy **within-listing price revisions over time** (price-cut incidence, magnitude, timing) or a well-defined listing-removal outcome. The present file does not verify those targets. Do not build a second “depreciation” model or relabel `days_on_market` as sale time.

The strongest realistic contribution now is a documented D3 data-validation gate, not an algorithm. Before approving any predictive target, request from the data provider:

1. A versioned data dictionary and immutable release/checksum for this exact file.
2. The field-generation logic for `previous_price_eur`, `price_drop_eur`, and `price_eur`, including why all paired values are equal and all drops zero.
3. Whether first-seen and delisted times are original listing events or crawler observations, their timezones, and how `days_on_market` is calculated.
4. Whether removal reason is known, how “sold” is verified, and whether the data includes active/censored listings.
5. Whether stable listing IDs persist across repeated snapshots, and a snapshot/delta feed that carries timestamped asking-price observations.

If reliable price-time observations are later verified, first freeze a target definition and estimand. Then begin with descriptive price-cut rates/magnitudes and censoring-aware event definitions; consider regression/classification/survival only when their corresponding labels, observation windows, and held-out evaluation design exist. Do not use historical D2 test data to tune a new D3 model. Keep all conclusions about asking prices and listing behavior separate from actual transaction prices.

## 9. Reproduction and audit limits

The companion `notebooks/06_price_dynamics_data_audit.ipynb` reads the exact D3 path in bounded PyArrow batches and reproduces schema, null/blank counts, price-pair arithmetic, ID/duplicate checks, timestamp parsing/order, duration comparisons, and numeric summaries. It is read-only and does not write derived data.

This audit verifies the local Parquet contents and compares its schema/shape with the current public dataset card. It does not independently verify the source crawler, the meaning of the publisher’s “sold” label, original listing event timestamps, license applicability to this exact byte snapshot, or whether local values match a specific upstream revision.
