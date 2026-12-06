# CarWise Module 3 Feature Audit and Design Assessment

**Audit date:** 6 December 2026
**Scope:** Read-only feature/data/architecture audit. No application or model code was changed.
**Data inspected:** `data/processed/d2_cleaned.parquet` and `data/processed/similarity_pool.parquet`.

## 1. Executive summary

**Established:** The current finder is a compatibility-filtered nearest-listing engine. It restricts retrieval to an exact normalized make/model key, excludes known technical mismatches, keeps incomplete technical records in a separate exploratory result, and calculates `price_stats` only from returned complete matches. Its distance is a weighted mixture of age, mileage, power, fuel, transmission, body, and country. It is not a price model and does not currently control for condition, listing age, or market.

**Established:** The source data is much richer than the similarity pool, but the fields omitted from the pool do not currently solve the largest evidence gaps. `drive_type` is null in every D2 row. `accident_free` is missing on 84.2% of D2 rows and 85.2% of pool IDs; doors and seats are over 92% missing. `model_group` is absent from the pool and is itself missing on 34.9% of D2 rows. `version` is present on nearly all rows, but is extremely high-cardinality, mostly one-off free text. Although joining by ID is cardinality-safe, stored normalized fuel/body values disagree for 2,566 and 18,310 shared IDs respectively, indicating normalization-version drift between the files.

Only **981,321 of 1,639,534 pool rows (59.9%)** have all four currently required technical attributes available after treating generic `other`, missing values, and invalid power as unknown. The rate is 59.1% for Golf, 49.6% for Mustang, and 20.1% for Tesla Model S. These are dataset coverage rates, not expected query-level retrieval rates.

Age and mileage have clear negative descriptive price associations in the sampled families. Power is also associated with price in most families, but not Tesla Model S, and the association is confounded by trim, drivetrain, generation, and mislabeled records. Within-family prices differ materially by fuel, transmission, body, seller country, and source site. The visible data therefore supports preserving configuration and market context, but it does not justify treating the current technical match as a fully controlled comparable-price sample.

**Recommendation:** Keep Module 1 and Module 3 independent. Module 1 should provide its model-based asking-price estimate and conformal interval. Module 3 should provide actual observed asking listings and a clearly labeled distribution from eligible comparables. Show both side by side. Do not regression-normalize comparable prices or residual-correct Module 1 until a separately designed, out-of-fold study shows added value.

**Verdict:** Module 3 is **not ready to certify for production integration**. The finder has useful safeguards and low measured warm-query latency, but no independent final evaluation has been run, the IQR cutoff still needs a separate calibration split, peak memory is unknown, the app has no similarity call site (`app/app.py` is empty), and current family keys contain suspicious label/configuration mixtures. The prior seed-4217 report is inspected development evidence, not an untouched final evaluation.

## 2. Current repository and implementation snapshot

### Data and pool construction

| Artifact | Rows | Columns | Observations |
|---|---:|---:|---|
| `d2_cleaned.parquet` | 2,003,635 | 33 | D2 cleaned listing rows; IDs are unique; includes source and condition fields omitted from the pool. |
| `similarity_pool.parquet` | 1,639,534 | 15 | One row per `normalized_listing_group_id`; one representative per group. |

The pool’s `id` values are unique, and every one of the 1,639,534 pool IDs matches exactly one D2 row. A one-to-one left join on `id` preserves all 1,639,534 pool rows with zero unmatched pool IDs. D2 also has unique IDs, so the join does not multiply rows. The join is cardinality-safe, but persisted normalized categories are not fully consistent: `fuel_std` differs on 2,566 shared IDs and `body_type_std` on 18,310. In the latter, 14,268 pool rows are `commercial_van` while the joined D2 value is `other`; raw examples use `Bedrijfswagen`. The pool also has `ethanol` where the D2 standard column has no such category. Re-derive normalized categories from raw values with one pinned normalizer version before using joined normalized fields. Core year, mileage, power, country, source, price, and version agreed on the shared IDs in the checked join. Only 1,639,534 of 2,003,635 D2 rows (81.8%) are represented as pool rows; the pool is not the full listing table.

`notebooks/04_similarity.ipynb` imports `SimilarListingFinder` from `src.similarity.finder`, and its optional rebuild path uses the shared normalizer, feed-error filter, and `select_group_representatives`. It loads the prebuilt pool by default (`REBUILD_POOL = False`). The notebook has no execution counts or saved outputs, so its source uses the production implementation but does not itself document a completed run. `scripts/validate_similarity_engine.py` also imports the production finder. The current validation JSON and comparison report remain from seed 4217; the newer script configuration has not produced an independent final result in this audit.

`app/app.py` is zero bytes. There is no Module 3 application call site, no visible Streamlit wiring, and no app-level resource cache. The public Python API exists, but integration and user-facing behavior are unverified.

The raw `listing_group_id` in D2 has 1,662,674 distinct values; the pool’s normalized group ID has one value per pool row. Grouping is based on exact keys and does not prove physical-car identity. The project’s split documentation correctly calls out false-positive groups (different cars with identical keys) and false negatives (reposts with changed mileage/price or missing keys).

### Feature creation and Module 1

`clean_and_normalize` preserves raw fields, lowercases/aliases makes, lowercases model text, maps multilingual fuel/transmission/body/color strings with ordered regex rules, uppercases country codes, parses registration information, and derives `vehicle_age = 2026 - reg_year`. It also applies mileage validity rules and flags suspect feed values. `make_clean`, `model_clean`, and `vehicle_age` are derived at processing/inference time; they are not columns persisted in `d2_cleaned.parquet`, but the pool contains them.

The primary Module 1 feature builder uses numeric `vehicle_age`, `mileage_km`, and `power_hp`, plus categorical make, model, fuel, transmission, body, and seller country. The primary model excludes `source_site`; source site has a reported optional ablation, while `drive_type` is only an optional feature-builder toggle and is 100% null. It excludes identifiers, timestamps, `price_evaluation`, `previous_price_eur`, and target price from model inputs. Its saved results report EUR MAE €3,684.93, EUR RMSE €20,997.15, log R² 0.94085, and 90.04% marginal 90% conformal coverage; subgroup coverage is weaker for older/high-mileage and price-tail segments. See [the Module 1 experiment log](MODULE1_EXPERIMENT_LOG.md).

## 3. Dataset feature inventory

“D2” below means the persisted cleaned parquet. “Pool” means the persisted similarity pool. A feature noted as “derived” is produced by the current normalizer, not stored in D2. Missing percentages and cardinalities are computed from the inspected files. `M1` means the primary Module 1 feature builder; `M3` means current finder behavior. User-input feasibility refers to a reasonable vehicle form, not an existing UI.

| Feature | D2 presence; type; missing; distinct; example | Pool presence; type; missing; distinct; example | Current use and realistic user input |
|---|---|---|---|
| `id` | Yes; string; 0%; 2,003,635; `ah_ah313332` | Yes; string; 0%; 1,639,534 | Neither model feature; join/retrieval exclusion key only. System-supplied, not user-entered. |
| Make / `make_clean` | Raw `make`: string; 0.112%; 451; `Land Rover`; clean value is derived at runtime | `make_clean`: string; 0.137%; 359; `land rover` | M1 feature; M3 exact family eligibility. Required user selection is feasible. Generic `andere` remains a value. |
| Model / `model_clean` | Raw `model`: string; 1.590%; 3,623; `Range Rover Evoque`; clean value is derived at runtime | `model_clean`: string; 1.943%; 3,135; `range rover evoque` | M1 feature; M3 exact family eligibility. Required selection is feasible, but the source labels are not uniformly trustworthy. |
| `model_group` | Yes; string; 34.915%; 2,735; examples often resemble a model label | No | Not used by M1/M3. Could be a grouping aid only after its meaning and completeness are audited. Not normally user-entered. |
| `version` / trim | Yes; string; 0.184%; 1,144,984; examples mix trims/specs | Yes; string; 0.198%; 1,084,419 | Not used by M1/M3. Can be pasted by a user, but exact strings are unreliable for filtering. |
| Generation/platform/engine family | No explicit field | No | Not used. No user input can repair absent reference data. |
| `reg_year` | Yes; int32; 0%; 11 values, 2016–2026 | Yes; int32; 0%; 11 values | Used to derive age, not directly by M1/M3 distance. Feasible user input. |
| `vehicle_age` | Not persisted; derived from `reg_year` and fixed `SNAPSHOT_YEAR=2026` | Yes; double; 0%; 11 values, 0–10 | M1 feature; M3 numeric ranking. User can supply year or age. Fixed snapshot year will become stale after 2026 unless refreshed. |
| `mileage_km` | Yes; double; 0.194%; 187,696 values | Yes; double; 0.237%; 187,694 | M1 feature; M3 numeric ranking. Feasible user input, usually approximate. |
| `power_hp` | Yes; double; 7.842%; 825 values | Yes; double; 6.846%; 822 | M1 feature; M3 compatibility and ranking. Feasible if known, but users may know kW or a trim rather than hp; current form would need consistent units. |
| Engine displacement | No | No | Not used. Could add useful configuration signal only if sourced and validated. |
| Raw `fuel` / `fuel_std` | Raw: string; 1.797%; 102 labels. Standard: string; 1.832%; 9 non-null labels | Raw absent. Standard: string; 1.786%; 10 non-null labels, including `other` | M1 categorical; M3 compatibility and ranking. Feasible dropdown, but `hybrid` is broad and `other` is ambiguous. |
| Raw `transmission` / `transmission_std` | Raw: string; 0.427%; 13 labels. Standard: string; 0.434%; 3 labels | Raw absent. Standard: string; 0.440%; 3 labels | M1 categorical; M3 compatibility and ranking. Feasible dropdown; mappings collapse multilingual values. |
| Raw `body_type` / `body_type_std` | Raw: string; 32.750%; 107 labels. Standard: string; 32.750%; 8 non-null labels | Raw absent. Standard: string; 30.541%; 9 non-null labels, including `other` | M1 categorical; M3 compatibility and ranking. Feasible dropdown, but missingness is large and source-dependent. |
| `drive_type` | Yes; null type; 100%; 0 values | No | Not used by M1 default or M3. Not currently useful; never treat “present in schema” as usable. |
| `doors` | Yes; double; 96.227%; 8 values; includes 0, 1, 7 | No | Not used. Too sparse and includes suspicious counts; exclude for now. |
| `seats` | Yes; double; 92.498%; 23 values; includes 0 and 14 | No | Not used. Too sparse and includes suspicious counts; exclude for now. |
| `accident_free` | Yes; double/flag-like; 84.212% missing; observed values 0/1 | No; joining from D2 leaves 85.207% missing | Not used. Only 1,061 D2 rows are coded false versus 315,264 true, so unknown is not evidence of accident-free condition. Not sufficient for filtering or reliable price control. |
| Service history, previous owners, inspection | No | No | Not used; unavailable for query or comparable. These can materially affect price but are not represented. |
| `color` / `color_std` | Raw: string; 56.367%; 99 labels. Standard: string; 59.798%; 14 values | No | Neither model uses it. Weak/sparse price evidence; omit. |
| `images_count` | Yes; int32; 0%; 252 values; median 16 | No | Neither model uses it. Likely source/listing-quality proxy, not a vehicle-condition measure. Exclude from vehicle similarity. |
| `seller_country` | Yes; string; 0%; 33 values; `DE`, `ES`, `NL` | Yes; string; 0%; 33 values | M1 categorical; M3 soft-ranking feature. Feasible market selection. Long tail has very few rows; should be explicit market context. |
| `source_site` | Yes; string; 0%; 6 values; `autohus`, `autoscout`, `mobilede` | Yes; string; 0%; 6 values | Excluded from primary M1, available in ablation; not used by M3. System metadata, not user input; useful for bias/coverage reporting, not a hard vehicle match. |
| `first_seen_at`, `last_verified_at` | Yes; timestamps; 0% missing; 285,626 and 162,099 distinct | No | Not used. System metadata. D2 first-seen range is 20 Sep–15 Oct 2026; last-verified range is 4–15 Oct 2026. Useful for freshness if retained in a refreshed pool. |
| `first_registration`, `first_registration_date` | Raw string: 0% null, 1,371 labels. Parsed timestamp: 10.958% missing, 1,069 values | No | Not used directly. `reg_year` is fully populated and is the practical user input. Parser intentionally masks dates for Marktplaats/Willhaben. |
| `price_eur` | Yes; double; 0%; 56,383 values | Yes; double; 0%; 56,356 values | Target for M1, observed comparable price for M3 only. A target vehicle’s price should be used only after retrieval for comparison. |
| `previous_price_eur` | Yes; double; 89.679%; 13,851 values | No | Excluded from M1 to prevent target leakage; not used by M3. Do not use as peer price. |
| `price_evaluation` | Yes; string; 63.674%; 11 labels, including numeric and text values | No | Excluded from M1 and M3. It is price-derived/site-provided and risks target leakage. |
| `currency` / FX provenance | No | No | `price_eur` is named in EUR, but source currency and conversion rate/date are not retained for audit. Do not assume cross-country normalization is verifiable from these files. |
| `seller_city` | Yes; string; 31.524%; 40,338 values | No | Not used; too sparse for exact matching and not a reasonable required input. |
| `listing_group_id`, normalized group ID | D2 raw group ID: int64; 0% null; 1,662,674 distinct. Normalized ID is generated at runtime. | Normalized group ID: int64; 0% null; unique on all 1,639,534 rows | Split/deduplication metadata only. Never a similarity feature or proof of physical-car identity. |

## 4. Data-quality and missingness analysis

### Technical and numeric quality

- The pool’s four technical attributes are usable on **59.854%** of rows when power is restricted to `10 < hp < 1000`, `fuel_std` and `body_type_std` are non-null and not `other`, and transmission is non-null. The complementary **658,213 rows** have at least one missing, generic, or out-of-policy technical value.
- The current code treats `other` fuel/body as unknown and treats power `<=10` or `>=1000` as invalid. The pool contains 910 powers `<=10` and 62 `>=1000`; min/max are 1 and 1,500 hp. Some values inside those bounds can still be wrong. Preprocessing flags `power_hp <=10` and `>1000`, while finder validity is strict `>10` and `<1000`; the boundary at exactly 1,000 is not aligned with the flag condition.
- Mileage has 7,201 zero values, 785 values above 500,000 km, and two at exactly 1,000,000 km in the pool. The cleaner masks zero mileage for registrations through 2023 and masks values above 1,000,000, but zeros remain for newer registrations. Zero can be a legitimate new/demo listing or missingness encoded as zero; the current distance treats any finite zero as observed. High mileage can be real, so a new exclusion cutoff needs calibration rather than an arbitrary bound.
- `vehicle_age` is exactly `2026 - reg_year` on all pool rows. The parsed registration year matches `reg_year` on every D2 row with a parsed date. `reg_year` is restricted in this dataset to 2016–2026, and the fixed snapshot year will need updating for later data.
- `price_eur` is positive in the pool; median €23,490, 99th percentile €167,895, 99.9th percentile about €475,000, and maximum €11,765,067. There are 7,660 prices above €250,000 and 205 above €1,000,000. Re-running the project’s feed-error detector on the current pool found **zero** flagged rows; the >€1M rows are primarily exotic makes (e.g., Ferrari 83, McLaren 32, Aston Martin 24, Bugatti 23). The extreme tail is not automatically an error, but min/max should not be presented as a typical comparable range.

### Category quality and systematic missingness

The standardizer is rule-based, not a verified vehicle registry. It folds accents/encoding, uses aliases for a short list of makes, lowercases model labels, and applies ordered regex rules to fuel/transmission/body. This handles common multilingual values well, but the rules do not prove the resulting category is correct. For example, `hybrid` combines different hybrid systems, body rules include broad substrings, and normalized `other` remains ambiguous. The pool has 8,329 `other` fuel rows (0.51%) and 40,918 `other` body rows (2.50%), in addition to nulls. Distinct counts also differ: D2 stores nine non-null fuel labels and eight body labels, while the pool has ten and nine. The current pool labels `Éthanol` as `ethanol` and Dutch `Bedrijfswagen` as `commercial_van`; persisted D2 standard values still show `other`. This is consistent with normalizer-version drift, so 100% ID join coverage alone does not make all joined normalized fields interchangeable.

Missingness differs sharply by feed. Percentages below are calculated in D2:

| Source | Rows | Power missing | Body missing | Accident flag missing | Relevant implication |
|---|---:|---:|---:|---:|---|
| AutoScout | 1,059,116 | 1.54% | 53.35% | 70.37% | Body evidence is frequently absent. |
| mobile.de | 650,262 | 0.75% | 0.05% | 99.92% | Accident field is effectively unavailable. |
| Marktplaats | 135,415 | **100.00%** | 12.46% | 100.00% | No row from this feed has usable power for a recorded-attribute match. |
| Willhaben | 84,136 | 0.11% | 0.00% | 99.95% | Accident field is unavailable. |
| Switzerland feed | 72,166 | 0.59% | **99.65%** | 100.00% | Body-based confirmation is unavailable for nearly all records. |
| Autohus | 2,540 | 0.00% | 78.62% | 21.38% | Small source and sparse body data. |

Missingness also varies by country: CH body type is missing on 99.58% of D2 rows; the Netherlands has 46.87% power missing, versus 0.51% in Germany. These patterns mean “unknown” is informative about data source/market, not random. A strict complete-field policy can exclude whole feeds or markets. Missingness should be reported by feed and market, not summarized as a single global rate.

Generic identity labels are present: the pool has 9,788 `make_clean="andere"`, 18,786 `model_clean="andere"`, and 9,698 rows where both are `andere`. Another 32,813 rows are missing make or model. About 1.175% have at least one generic `andere` value. An exact `andere/andere` family is not a meaningful vehicle family and must not be treated as a usable comparator key.

`version` has 1,084,419 distinct values among 1,636,286 non-missing pool rows; 937,050 distinct values occur only once, accounting for 57.27% of non-missing rows. Within the sampled families, singleton-version rates are 89.43% for Golf, 95.53% for M3, 84.08% for Mustang, and 86.04% for XC60. The text can contain useful trim clues, but also seller copy, language variants, abbreviations, and inconsistent formatting. Exact version matching is not safe; token matching would need a labeled normalization audit first.

BMW M3 is a clear identity-quality warning: all 4,814 pool rows map to raw `model="M3"`, yet 1,804 are labeled diesel, 232 electric, 1,742 SUV/off-road body, and 1,277 estate. Version snippets include text resembling unrelated BMW configurations (for example, xDrive45/M Sport and i-series descriptions). This is suspicious cross-field/model-family contamination and can defeat an exact make/model filter without a brand-specific fix. Mustang likewise has 202 electric rows and 171 SUV/off-road rows under its family key, potentially mixing Mach-E-like and sports-car configurations. These are data-quality findings, not assertions that every such listing is wrong.

## 5. Price-relevance findings

The following associations are **descriptive within the current asking-listing pool**. Spearman correlations measure monotonic association, not causal price effects; they do not control for trim, market, generation, or condition.

| Family | Rows | Age vs. price ρ (n) | Mileage vs. price ρ (n) | Power vs. price ρ (n) |
|---|---:|---:|---:|---:|
| Volkswagen Golf | 26,728 | −0.771 (26,728) | −0.789 (26,632) | +0.533 (24,949) |
| BMW M3 | 4,814 | −0.530 (4,814) | −0.638 (4,795) | +0.744 (4,791) |
| Ford Mustang | 2,255 | −0.478 (2,255) | −0.740 (2,244) | +0.654 (2,040) |
| Volvo XC60 | 9,941 | −0.879 (9,941) | −0.865 (9,913) | +0.660 (9,392) |
| Tesla Model S | 557 | −0.763 (557) | −0.736 (557) | +0.030 (503) |
| Skoda Octavia | 15,545 | −0.826 (15,545) | −0.862 (15,493) | +0.426 (15,043) |

The near-zero Model S power correlation is a reminder that recorded horsepower alone is not a sufficient price/configuration summary for every family. Large sample sizes make small rank associations statistically detectable; that is not evidence of a useful causal price correction.

### 5.1 Family-level distributions

| Family | Rows | Median asking price | Q1–Q3 | Technical completeness* |
|---|---:|---:|---:|---:|
| Volkswagen Golf | 26,728 | €20,495 | €15,000–€27,490 | 59.1% |
| BMW M3 | 4,814 | €47,402 | €35,990–€74,880 | 84.1% |
| Ford Mustang | 2,255 | €39,900 | €30,900–€52,250 | 49.6% |
| Volvo XC60 | 9,941 | €38,890 | €29,885–€49,990 | 82.3% |
| BMW X3 | 9,222 | €41,010 | €31,789–€57,950 | 46.6% |
| Skoda Octavia | 15,545 | €20,790 | €14,999–€28,800 | 71.7% |
| Peugeot 3008 | 14,339 | €19,500 | €15,490–€24,290 | 79.4% |
| Volkswagen Tiguan | 23,919 | €27,990 | €20,990–€37,990 | 60.0% |
| Tesla Model S | 557 | €29,900 | €23,740–€52,990 | 20.1% |

\*Completeness requires valid power, known fuel/transmission/body, and excludes `other` values; it is a row-level data availability statistic, not an engine accuracy score.

Median asking prices by within-family age and mileage quartiles generally fall as vehicles get older or accumulate mileage. The following table gives first-to-fourth-bin medians, with bins formed from that family’s observed values; it is not adjusted for trim or market.

| Family | Age-quartile median price, newest → oldest | Mileage-quartile median price, lowest → highest |
|---|---:|---:|
| Golf | €28,990 → €13,300 | €29,900 → €13,500 |
| BMW M3 | €69,490 → €32,050 | €80,880 → €32,900 |
| Mustang | €54,640 → €32,995 | €57,990 → €28,990 |
| XC60 | €56,890 → €24,490 | €57,500 → €24,900 |
| Skoda Octavia | €32,104 → €12,500 | €33,337 → €12,500 |

Configuration categories also split price distributions. Examples (raw medians; categories differ in age/mileage mix):

| Family | Observed category comparison |
|---|---|
| Golf | Automatic €23,950 vs manual €16,390; petrol €22,040, diesel €17,000, hybrid €24,360, plug-in hybrid €30,950. Body labels include sedan (9,474 rows, €21,000 median), estate (4,404, €16,999), and small hatchback (3,408, €22,774). |
| BMW M3 | Petrol €59,909 vs diesel €41,150; the “M3” family also contains 1,742 SUV/off-road listings and 232 electric listings. This is a family-quality issue, not a safe market segment. |
| Mustang | Petrol €41,000 vs electric €29,650; coupe/sports €41,990 vs SUV/off-road €28,964. Treating all `mustang` records as one price segment is questionable. |
| XC60 | Plug-in hybrid €51,985, hybrid €45,900, diesel €27,500, petrol €37,900. These differences likely include trim, age, powertrain, and generation composition. |
| Skoda Octavia | Diesel €19,490 vs petrol €23,999; estate dominates (10,767 rows, €20,880 median). |

The median is resistant to a few extreme listings, but each distribution still reflects the sampled configurations and market. For M3, Mustang, and Tesla, the family key demonstrably hides materially different configuration groups. Condition history is largely absent, so residual price variation cannot be attributed to trim or condition from these data alone.

## 6. Market segmentation findings

There are 33 seller countries and six sources, but the sample is concentrated: Germany has 775,439 pool rows (47.3%), Netherlands 248,969 (15.2%), Italy 212,597 (13.0%), and Austria 122,590 (7.5%). AutoScout is 808,353 rows (49.3%), mobile.de 602,594 (36.8%); the smallest source, Autohus, has 2,124 rows. Many countries have fewer than 1,000 listings, so exact country strata are not equally supportable.

For Golf, unadjusted median prices range from €17,488 in Belgium (1,166 rows) and €18,680 in Spain (995) to €30,135 in Switzerland (1,190). The Swiss listings have median age 2 and median mileage 25,000 km, compared with Germany’s age 4 and 60,500 km (German median €20,490). Source differences show the same composition issue: Switzerland source median €29,925 (median age 1, mileage 24,750), versus AutoScout €20,690 (age 4, mileage 70,452) and mobile.de €19,800 (age 4, mileage 67,929). These contrasts do not establish a country or site premium; younger, lower-mileage listings and market composition confound them.

**Recommended policy:** use seller country as an explicit market segment for the primary comparable-price distribution where the sample permits. If same-country evidence is sparse, show cross-country listings in a separately labeled context panel rather than silently pooling them into the primary estimate. Keep `source_site` as diagnostic provenance and report sample mix; do not hard-filter by source without an evaluation showing the benefit. Before cross-country price comparison is considered normalized, retain and audit original currency, exchange-rate date, taxes/fees, and market-specific listing conventions. Those fields are absent here.

Listing-time context should also be retained in a future pool. Current D2 rows span only 25 days by `first_seen_at`, the pool omits timestamps, and no meaningful multi-year market trend can be estimated from this snapshot. A freshness rule should be calibrated, not invented.

## 7. Existing similarity-engine assessment

### Candidate eligibility

1. `_model_candidates` requires exact `make_clean` and `model_clean`; no make/body, make-only, or full-pool fallback exists. However, the implementation does not reject generic `andere` make/model keys.
2. `_eligible` excludes candidates with a known different fuel, transmission, or body when the query supplies that attribute. `other` is converted to unknown.
3. If query power is valid (`10 < hp < 1000`), a candidate with valid power is excluded when `abs(log(candidate_hp / query_hp))` exceeds the global power log-step. Invalid/missing candidate power remains eligible for the exploratory set.
4. A row is placed in `neighbors`/`verified_neighbors` only if query power and all three query technical categoricals are present, and the candidate has valid matching power and known matching fuel, transmission, and body. Other eligible rows go to `exploratory_neighbors`.

The power step is computed once at finder construction from the finder’s reference pool: valid power rows are grouped by make/model/fuel and `reg_year // 8`; unique horsepower values are sorted per group; positive adjacent `ln(hp)` gaps are concatenated and their median becomes one global `T`. Compatibility uses `abs(ln(candidate_hp/query_hp)) <= T`. Current docs report about 0.0318 on the full pool and 0.0337 on the inspected 80% reference split. It is fixed for repeated queries on one finder but changes with the reference dataset. It is not a validated engine-code equivalence threshold.

### Distance and ranking

`_distance` ranks on numeric vehicle age, mileage, and power plus categorical fuel, transmission, body, and seller country. The domain weights are age 3, mileage 2, power 1.5, fuel 1.5, transmission 1, body 0.5, and country 0.5. Numeric differences are divided by a pool-wide P99–P1 range and clipped at 1; categorical distances are 0/1. Uniform and numeric-only weight strategies are also exposed. `source_site`, `version`, `model_group`, condition fields, and timestamps do not affect retrieval.

Missing values are omitted from the distance numerator and denominator. Therefore a row with fewer observed ranking dimensions may be compared on fewer terms; it can have a deceptively small distance unless the caller sets `min_feature_coverage`. The default is no minimum coverage. Verified technical rows still may lack mileage; status does not require a minimum distance, age proximity, mileage proximity, or overall feature coverage.

There is no progressive relaxation ladder. The legacy `min_candidates` constructor argument is ignored. The `relaxation_level` field describes whether an exploratory set exists; it does not mean the engine successively relaxed one rule at a time. Known mismatches are not relaxed.

### Price aggregation, status, and proximity

`price_stats` is computed on positive `price_eur` values from the returned top-`k` matched-on-recorded-attributes neighbors only. It reports `n`, median, Q1/Q3, min, max, IQR, and relative IQR. It requires at least five positive prices and relative IQR no greater than the configurable `DEFAULT_MAX_RELATIVE_PRICE_IQR = 0.2300707934983913`. The median/IQR are reasonably resistant to isolated price outliers, but min/max are not. With only five observations, quantiles and the median are unstable; there is no sampling interval or price uncertainty calibration.

The product bands are fewer than three returned rows = insufficient; three or four = limited; five or more with five positive prices and acceptable relative IQR = moderate; missing prices or excessive dispersion = limited. `status_code`/`reasons` are structured. Query technical missingness is included in reasons. `k` must be at least five, but status and dispersion are still based on the returned top-k rows, so changing `k` can change both status and price distribution. These are product thresholds, not calibrated confidence levels. The IQR cutoff uses an already inspected development split and is not independent final calibration.

The median absolute age difference and median mileage ratio are computed over returned matched rows. Median verified distance is also reported. These values are diagnostic only and do not affect evidence status. No target asking price enters the distance or compatibility functions. The query object is not sanitized to remove a `price_eur` column, however; current evaluation code removes it before retrieval. A serving boundary should pass a feature-only query object and use the target ask only afterward to compare it with the output distribution.

### Conceptual assessment

The engine prioritizes **recorded technical similarity**, then ranks with a mixture of vehicle and market features. It does not yet directly optimize **price comparability**. Its price estimate is the raw median of the closest eligible listing prices; it does not normalize for age, mileage, country, site, trim, or condition. This is a useful market-evidence baseline, but a technically matched sample can still be poor price evidence when market or condition differs. Conversely, some technically different listings may provide broad context but should not be folded into the primary estimate without separate validation.

## 8. Recommended feature-role policy

Roles below are recommendations for the next design iteration, not changes to the current code.

| Feature | Recommended role | Reason and data support | Missing/unknown behavior and price-statistics policy | User-facing availability |
|---|---|---|---|---|
| Normalized make/model | Hard family constraint, with generic-key rejection | Strongest available identity fields; exact key avoids unrelated vehicles. Current labels still show contamination and generic values. | Missing/generic means no primary estimate; show insufficient evidence, never fall back to all makes/models. | Required selection. |
| `fuel_std` | Strong compatibility constraint | Powertrain affects price; categories have substantial within-family price differences. Broad hybrid and noisy source mappings limit certainty. | Known mismatch excluded from primary comparable set; missing/`other` is exploratory only and never silently verified. | Required if known; allow unknown explicitly. |
| `power_hp` | Strong compatibility/ranking feature; threshold requires calibration | Price association is substantial for many families, but is near zero for Model S and affected by errors/trim. | Invalid/missing power stays unknown; do not treat it as matching. Power cutoff should be data-calibrated and reported. | Ask for hp or kW with unit conversion; allow “not sure.” |
| `transmission_std` | Strong compatibility constraint | Meaningful price splits in Golf and other families; three categories and low missingness. | Known mismatch excluded from primary price set; unknown displayed separately. | Feasible dropdown. |
| `body_type_std` | Strong compatibility constraint when observed | Often separates market configurations; but 30.5% missing in pool, with near-total missing for CH/Switzerland source. | Known mismatch excluded from primary estimate; unknown is exploratory, not a confirmed body match. | Feasible dropdown; allow unknown. |
| `vehicle_age` / registration year | Numerical similarity/ranking; optional price stratum | Strong negative within-family price association; age derives cleanly from year, though fixed snapshot year can stale. | Missing age reduces ranking evidence; do not exclude on an arbitrary age gap. Show age of comps. | Ask registration year. |
| `mileage_km` | Numerical similarity/ranking; optional price stratum | Strong negative within-family association. Some zero/high values and missingness need quality flags. | Missing/implausible should reduce coverage or enter exploratory set; do not treat zero as ordinary without review. No arbitrary max threshold. | Ask mileage; allow approximate/unknown. |
| `seller_country` | Market segmentation | Golf median and composition vary by country; 33 markets, long sparse tail; no FX provenance. | Prefer same-country primary stats if enough support; cross-country results separate and labeled, not silently merged. | Ask/select target market. |
| `source_site` | Market/data-quality context; soft diagnostic | Listings and missingness are feed-dependent; source differs by country and listing mix. Module 1 primary model excludes it. | Report composition; do not use as hard compatibility or correction until tested. | System metadata, not a vehicle input. |
| `version` | Excluded now; candidate future soft matching | Trim matters, but 66.3% of values unique; 57.3% of rows carry singleton text; family singleton rates exceed 84%. | Do not hard-filter or pool by exact text. Any token/group approach needs labeled validation. | Optional free text only; not a required form field. |
| `model_group` | Excluded pending semantic and missingness audit | Possible curated grouping signal, but 34.9% missing D2 and 39.5% among pool IDs; absent from pool. | Unknown; do not use in price statistics until evaluated. | Not user-entered. |
| `drive_type` | Excluded | 100% null in D2; absent from pool. | Do not infer from model/brand. Revisit only with new validated data. | Not currently supportable. |
| Engine displacement / generation/platform | Excluded (unavailable) | Not in either parquet. | No current use; requires a new trusted source. | Users may know trim but cannot supply reference coverage. |
| `accident_free` | Excluded from current eligibility; future condition disclosure only | 84.2% missing D2, 85.2% missing on pool join, and only 1,061 observed false rows versus 315,264 true. Feed-dependent. | Unknown never means accident-free. If reintroduced, use known condition labels as separate comparison/stratification and keep unknown explicit. | Optional only when user has documented history. |
| Service history, owner count, inspections | Excluded (unavailable) | Not present. Condition is an important unobserved price determinant. | Do not infer; explicitly disclose that condition is uncontrolled. | Optional user-reported context later, not a match filter. |
| Doors/seats | Excluded | Over 92% missing and suspicious values. | Do not use until coverage/range data improve. | Not required. |
| `color` | Excluded | 56–60% missing and usually secondary to configuration/condition. | No price-statistic use. | Not required. |
| `images_count` | Excluded from vehicle similarity | Complete, but likely listing/source behavior rather than intrinsic vehicle quality. | Do not interpret as condition. | System-only. |
| `first_seen_at` / `last_verified_at` | Market freshness filter/metadata, not vehicle similarity | D2 has a narrow 25-day snapshot, pool drops timestamps. | Retain in a new pool; set freshness policy only after measuring staleness. | System-only. |
| `price_eur` | Outcome only | Actual asking price is what Module 3 summarizes; it is not a transaction price. | Candidate price may contribute only after eligibility; query price is never a retrieval feature. | Target ask may be entered for final comparison after retrieval. |
| `previous_price_eur`, `price_evaluation` | Excluded from matching and estimates | Directly related to target/listing price; leakage risk. | Never use to select peers or make estimates. | Not requested. |
| `seller_city`, `currency` | Excluded currently | City sparse; currency provenance absent. | No inference from absent values. | City not required; preserve currency provenance in future data. |
| IDs/group sizes | Excluded from features; use only for dedupe/exclusion/splitting | Useful to isolate known listing groups, not identity proof. | Use for leakage control; never rank or estimate on ID. | System-only. |

Do not make every Module 1 feature a Module 3 feature. Module 1 optimizes prediction from population-level relationships; Module 3 needs defensible peer selection and market interpretation.

## 9. Missing and unknown-value policy

1. Represent missing and generic `other` as **unknown**, not as a matching value and not as proof of incompatibility.
2. Keep exact known matches, known mismatches, and unknowns distinguishable in the API and UI.
3. Never include rows with unknown required technical attributes in the primary comparable-price distribution. They can appear as exploratory listings with the missing attributes named.
4. A query missing a core technical input cannot establish a complete technical match. Return the available family listings and a clear insufficient-evidence status; prompt for the missing input if the user can provide it.
5. Show candidate counts before and after each constraint, returned matched count, priced count, market mix, and feature coverage. Do not summarize a conditional “100% compatible among observed fields” as 100% of all returned results.
6. Price statistics should use only the eligible matched set. Report the median and IQR with the priced neighbor count; treat min/max as secondary raw observations. Do not return an estimate when the evidence policy fails.
7. Do not hide source-correlated missingness. A status should explain whether insufficiency is caused by the query, reference-data gaps, low family support, market split, or dispersion.

## 10. Progressive-relaxation recommendation

The current implementation does not progressively relax constraints; it returns the two disjoint sets together. Preserve that separation in product behavior.

- **Never relax for the primary price estimate:** known make/model mismatch; known power incompatibility; known fuel mismatch; known transmission mismatch; known body mismatch; or market/currency mismatch that has not been calibrated. A known mismatch can be shown as context only with an explicit label.
- **May be relaxed for exploration:** missing candidate/query technical attributes, country when same-market evidence is sparse, and lower age/mileage proximity. These rows should remain outside the primary price aggregation unless a later independent evaluation validates a clearly named tier.
- **Order:** (1) exact family, same market, known matching technical attributes; (2) exact family and known matching technical attributes with market/source differences labeled separately; (3) exact family but one or more unknown technical attributes, listings only; (4) no cross-family fallback. Do not turn an unknown into a “match” to fill `k`.
- **Price statistics:** only stage 1 should supply the default comparable-price distribution. Stage 2 can show a separate cross-market context distribution only when a user explicitly sees the market difference and the calibration supports it. Stages 3 and 4 never enter price statistics.

If evidence is insufficient, say so and explain why. Do not silently lower the technical bar or substitute Module 1’s prediction as if it were Module 3’s observed comparable price.

## 11. Module 1 versus Module 3 architecture

**Recommend Option 1: independent outputs.** Module 1 provides its expected advertised asking price and conformal interval. Module 3 provides the matched listing set, observed asking-price median/IQR, neighbor count, market split, and data limitations. Module 4 can compare the user’s ask with both references, but should preserve source labels and explain disagreements rather than average them.

The two outputs are methodologically different, but they are not statistically independent merely because they are separate modules: both draw on D2-derived data. Group exclusion and no-self-match protection are essential. The production query path must prevent a target listing already present in the pool from retrieving itself or a known repost. `exclude_group_id` is optional in the Python API; a free-form user query will not automatically know its pool group. Imported listings need a reliable ID/group mapping or a conservative duplicate check.

**Option 2 (regression-assisted normalization):** It is theoretically possible to scale each comparable’s observed price by its ratio to a Module 1 predicted price, then apply that ratio to the target prediction. This may adjust for age/mileage/configuration differences, but it makes Module 3 inherit Module 1’s errors and can wash out actual market/trim effects. It needs group-disjoint out-of-fold predictions for every comparable, a target prediction produced without its target price, and independent evaluation by family/market. Do not use as default.

**Option 3 (residual correction):** Adjusting Module 1 from residuals of nearby listings risks using in-sample fitted residuals, leakage, double counting, and reproducing the regression model rather than adding observed evidence. Any serious study would require grouped out-of-fold residuals, a separate calibration/test design, and a demonstrated gain over independent side-by-side outputs. Do not implement before that evidence exists.

## 12. Validation gaps and production readiness

### Existing artifacts are development evidence

The checked report uses 240 queries, six families, seed 4217, a grouped 80/20 split, and says query price is removed before retrieval. It reports previous broad-tier baseline MdAE €2,501.50, strict-match MdAE €2,782 across 224 predictions, and exploratory counterfactual MdAE €5,387 across 16. Those are descriptive results from an already inspected split and an earlier result contract, not final validation. The stored report’s status/relaxation terminology does not fully match the current structured API.

The earlier “100% compatibility” statement was conditional on observed technical fields. A prior audit counted 2,345 returned neighbors: 1,623 had all four technical fields (69.2%) and 722 (30.8%) had at least one unknown. Among fields actually supplied on the query, 132 were unknown. This illustrates why a conditional match rate can conceal coverage gaps. The current engine now separates unknowns, but the stored artifact should not be presented as current full-population compatibility evidence.

The IQR cutoff comes from the inspected seed-4217 development split. A different seed for evaluation is not enough if decisions are still changed after looking at it; freeze the feature policy, thresholds, and metric definitions first, keep a separate calibration set for dispersion policy, then run the untouched grouped final evaluation once.

### Prioritized readiness checks

| Dimension | Current evidence | Required before calling production-ready |
|---|---|---|
| Algorithm correctness | Focused tests previously reported 10 passing; current code has structured statuses and separated exploratory rows. | Add integration-contract tests for generic family labels, self-match exclusion, `k` sensitivity, no-query-price use, missing-feature counts, and price eligibility. Review distance behavior when dimensions are missing. |
| Data quality | Key fields have high/source-dependent missingness; M3/Mustang family labels show suspicious configuration mixtures; condition and trim are not reliable. | Freeze a defensible feature policy; audit exact family contamination and exclude generic keys; document query coverage by family/market. |
| Statistical validity | Seed 4217 is inspected; the IQR threshold uses the same development split; older price errors were not better than baseline overall. | Use disjoint grouped calibration and untouched final evaluation; report per-family estimate coverage, candidate counts, unknown shares, price dispersion, MdAE/MdAPE, baseline comparison, and uncertainty. Do not tune on final. |
| Leakage/self-comparison | Evaluation removes query price and excludes query group. Production API accepts optional `exclude_group_id`; no app supplies it. | Enforce feature-only retrieval payloads and self/repost exclusion in the serving boundary. Keep query ask for post-retrieval comparison only. |
| Runtime | Prior local benchmark: 83.79 ms median, 120.95 ms p95 warm Golf query; 0.649 s pool read; 18.071 s finder initialization. | Measure peak memory on deployment hardware and startup behavior in Streamlit. Cache one finder per process/session lifecycle; assess reload and pool-refresh behavior. No memory estimate is established here. |
| Integration | Notebook imports production finder; `app/app.py` is empty and has no similarity call. | Define UI states for no family, insufficient, limited, moderate, exploratory listings, market differences, and no estimate; do not integrate until the independent validation passes. |
| Interpretability | `status_code` and `reasons` exist; price stats are descriptive asking prices. | Present the price range as observed asking listings, include priced count and market/source mix, and state that condition is not controlled and asking prices are not transactions. |

The previous full test-suite collection errors belong to two root-level exploratory Module 3 scripts that dereference absent `price_stats` and to Module 2’s missing `mlxtend` dependency. Do not silently alter Module 2 to clear a Module 3 audit. The focused Module 3 suite was reported as 10 passing previously; a full suite that cannot collect is not a passing project-wide suite.

## 13. Prioritized implementation plan for the 10 December deadline

There are four calendar days from this audit date to the stated deadline. Keep the scope narrow and make integration conditional on evidence.

### Priority 1 — Essential

1. Freeze the roles and API contract in Sections 8–10; reject generic family keys and define how the serving layer prevents self/repost matches.
2. Reserve separate grouped calibration and untouched final evaluation groups. Pre-register families, metrics, price-prediction eligibility, candidate thresholds, and handling of query prices; do not run/tune against the final set during implementation.
3. Run the independent evaluation once code and policy are frozen. Report per-family and overall baseline/strict/exploratory coverage, unknowns, counts, price errors, and dispersion. If coverage or price error is poor, return limited evidence rather than weakening constraints.
4. Measure peak memory and cold startup on target hardware, then exercise the public finder API through the intended Streamlit lifecycle without adding per-query pool loads.
5. Resolve Module 3 collection-time exploratory-script failures separately from the missing Module 2 dependency; keep Module 2 unchanged.

### Priority 2 — Valuable if time permits

- Add market-stratified reporting and same-country primary stats where enough observations exist.
- Audit suspicious family labels (especially M3 and Mustang) against source listings or a trusted vehicle registry; do not encode brand-specific exceptions.
- Retain freshness/source provenance and audit country/currency conversions before broad-market price pooling.
- Improve test coverage for status stability when `k` changes and for feature-coverage effects.

### Priority 3 — Future work

- Add validated trim/version, generation, displacement, drivetrain, and condition sources.
- Study data-derived configuration clusters or tokenized version matching with labeled ground truth.
- Investigate regression-assisted normalization only after independent validation establishes value beyond separate Module 1/Module 3 outputs.

## 14. Final recommendation

Proceed with a **simple independent-evidence product**: Module 1 prediction interval plus Module 3’s same-market, same-family, recorded-attribute matched asking listings and a transparent median/IQR/count. Keep missing-technical rows visible as exploratory listings, never as confirmed matches or inputs to the default price distribution. Use age and mileage for ranking and explanation, not arbitrary exclusion. Treat fuel, power, transmission, and body as compatibility evidence only when observed and validated. Treat country as market context and source as provenance.

Do not market the current relative-IQR rule as statistical confidence, do not call the comparable median a transaction value, and do not claim price accuracy or production readiness from the inspected seed-4217 results. If the independent evaluation or memory/integration checks cannot be completed credibly before 10 December, ship no Module 3 price estimate; retain the module as a clearly labeled prototype or show listings without an estimate.

## 15. Established findings, recommendations, and unresolved hypotheses

### Established

- Pool and D2 IDs are unique; all pool IDs join one-to-one to D2 with full pool-side coverage and no row multiplication.
- The pool contains one row per normalized listing group; that grouping is not physical identity.
- `drive_type` is 100% missing; condition-history fields are absent or highly incomplete; version text is high-cardinality and mostly singleton.
- The current finder uses exact make/model eligibility, compatibility filters, weighted ranking, separate exploratory rows, and top-k positive-price median/IQR statistics.
- Technical completeness is only 59.9% overall under the current four-field definition and varies greatly by family/feed.
- Asking prices associate strongly with age and mileage in several families, but those are descriptive, confounded associations.
- Country/source splits have different observed price and vehicle mixes.
- The notebook imports the production finder but has no saved execution output; the app has no Module 3 implementation.

### Recommended

- Keep Modules 1 and 3 independent and present their evidence side by side.
- Never relax known identity/configuration mismatches for the primary price estimate; separate unknowns and cross-market context.
- Add a trusted market segmentation policy, generic-key rejection, self-match enforcement, independent calibration/final splits, and peak-memory/startup measurement before integration.

### Uncertain / unresolved hypotheses

- Whether country differences remain after controlling for age, mileage, trim, configuration, and currency; raw medians do not identify a country premium.
- Whether version/model-group parsing could materially improve price comparability; current data are too noisy for a hard-match rule.
- Whether a family-specific or alternative power threshold would improve technical identity and price accuracy; no independent validation in this audit supports changing the global algorithm.
- Whether condition, platform, or listing-age adjustments would improve out-of-sample comparable-price accuracy; the available data and current validation do not establish this.

## 16. Audit execution record

- **Files inspected:** both parquet datasets; `src/similarity/finder.py`; preprocessing/schema/split code; Module 1 feature builder, training/evaluation code and experiment log; Module 3 tests, notebook, validation/diagnostic scripts, documentation and comparison report; README; app entry point.
- **Analyses performed:** parquet schema and feature inventory; missingness/cardinality/examples; ID uniqueness/join validation; per-source/country missingness; family-level price distributions and rank associations; family configuration coverage; version uniqueness; market mix; code/API review.
- **Final holdout evaluation:** not run, as explicitly out of scope for this audit.
- **Code changes:** none.
- **Report path:** `reports/similarity_feature_audit.md`.
