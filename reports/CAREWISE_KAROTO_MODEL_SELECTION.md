# CareWise × Karoto: D2 Model Selection for Price-History Research

**Audit date:** 2026-12-08  
**Purpose:** Select an initial set of make/model candidates using D2 frequency and publicly visible Karoto France/Germany listing availability.  
**Access boundary:** No Karoto API endpoints were called, no free-trial requests were consumed, and no datasets were downloaded. Counts below were taken from public Karoto model pages and the public price-index page, not from the live `/catalog/*` API response.

## Recommendation

Start with the **15 pairs in the recommendation table** below. The first 12 are D2's 12 most frequent make/model pairs and each has substantial Karoto listing availability in both countries. Add Opel Astra, Peugeot 308 and Audi A3 as high-volume extensions: they rank next among D2's frequent pairs and each has over 27,000 or 40,000 Karoto listings reported across France and Germany.

Use the selection only to prioritize a sample feasibility check. Karoto's counts describe listings available/analyzed now, **not listings with at least two observed prices**. Its data-history cohort is short, so these counts do not tell us how many candidate records have a price change, or how much observation time each provides. Before defining a predictive target, request the number of candidate listings with dated histories and at least one observed change by model and country. The research outcome should remain seller asking-price changes, not transaction discounts or vehicle depreciation.

## 1. D2 make/model frequency

Counts are row counts in `data/processed/d2_cleaned.parquet` (2,003,635 rows), streamed from its `make` and `model` fields. They are not unique vehicles or price histories.

| D2 rank | Make | Model | D2 rows |
|---:|---|---|---:|
| 1 | Volkswagen | Golf | 27,737 |
| 2 | Volkswagen | Tiguan | 25,812 |
| 3 | Volkswagen | T-Roc | 25,745 |
| 4 | Ford | Focus | 23,490 |
| 5 | Opel | Corsa | 22,753 |
| 6 | Ford | Kuga | 22,158 |
| 7 | Volkswagen | Polo | 21,513 |
| 8 | Peugeot | 2008 | 20,008 |
| 9 | Peugeot | 208 | 19,682 |
| 10 | Peugeot | 3008 | 19,482 |
| 11 | Skoda | Octavia | 18,295 |
| 12 | Renault | Clio | 18,068 |
| 13 | Ford | Puma | 17,426 |
| 14 | Opel | Astra | 16,918 |
| 15 | Renault | Captur | 16,080 |
| 16 | Fiat | 500 | 15,271 |
| 17 | Peugeot | 308 | 14,263 |
| 18 | BMW | X1 | 14,175 |
| 19 | Audi | A3 | 13,200 |
| 20 | Hyundai | TUCSON | 13,157 |

These names use the values as stored in D2. Karoto accepts free-text model aliases, but the canonical model mapping must be checked before extracting histories (for example, D2 `Skoda` corresponds to Karoto's displayed `Škoda`).

## 2. Karoto catalogue and available listings

### What the catalogue API documents

Karoto documents `GET /api/v1/catalog/makes` and `/api/v1/catalog/models`. They return makes/models and their listing counts, most-listed first; a `country=FR` or `country=DE` filter returns the count and catalogue for that country. The documented maximum is 300 makes or 500 models per response. `/catalog/models` requires a make. Karoto says it recognizes free-text make/model aliases and returns stable slugs. The public index reports **1,055 tracked models** as of 3 December 2026. [Karoto API catalogue documentation](https://karoto.fr/en/data/documentation), [Karoto price index](https://karoto.fr/en/price-index)

The live catalogue endpoint was **not called** because it would consume an API request and the task prohibits consuming trial requests. To avoid that, I used the publicly indexed model pages and public price-index entries for per-model availability. As a result, the report gives the public counts for the selected overlap rather than a full API catalogue dump.

### Publicly visible overlap counts

Karoto's model pages report the count of cars analyzed from current online listings, split by country. The table below records those published counts. Karoto recomputes them frequently; individual pages had reference dates between 26 November and 8 December 2026, so treat the figures as a current availability snapshot, not fixed population totals or history counts. Some source pages were crawled earlier than the report date.

| Sample priority | Make / model | D2 rows | Karoto FR | Karoto DE | Karoto total | Karoto source |
|---:|---|---:|---:|---:|---:|---|
| 1 | Volkswagen Golf | 27,737 | 22,588 | 63,816 | 86,404 | [Model page](https://karoto.fr/en/car-valuation/volkswagen/golf) |
| 2 | Volkswagen Tiguan | 25,812 | 11,701 | 31,253 | 42,954 | [Model page](https://karoto.fr/en/car-valuation/volkswagen/tiguan) |
| 3 | Volkswagen T-Roc | 25,745 | 8,773 | 24,259 | 33,032 | [Model page](https://karoto.fr/en/car-valuation/volkswagen/t-roc) |
| 4 | Ford Focus | 23,490 | 5,035 | 19,576 | 24,611 | [Model page](https://karoto.fr/en/car-valuation/ford/focus) |
| 5 | Opel Corsa | 22,753 | 7,456 | 25,424 | 32,880 | [Model page](https://karoto.fr/en/car-valuation/opel/corsa) |
| 6 | Ford Kuga | 22,158 | 4,335 | 14,890 | 19,225 | [Model page](https://karoto.fr/en/car-valuation/ford/kuga) |
| 7 | Volkswagen Polo | 21,513 | 13,522 | 23,868 | 37,390 | [Model page](https://karoto.fr/en/car-valuation/volkswagen/polo) |
| 8 | Peugeot 2008 | 20,008 | 17,829 | 6,645 | 24,474 | [Model page](https://karoto.fr/en/car-valuation/peugeot/2008) |
| 9 | Peugeot 208 | 19,682 | 22,905 | 5,597 | 28,502 | [Model page](https://karoto.fr/en/car-valuation/peugeot/208) |
| 10 | Peugeot 3008 | 19,482 | 18,768 | 5,855 | 24,623 | [Model page](https://karoto.fr/en/car-valuation/peugeot/3008) |
| 11 | Škoda Octavia | 18,295 | 2,512 | 19,573 | 22,085 | [Model page](https://karoto.fr/en/car-valuation/skoda/octavia) |
| 12 | Renault Clio | 18,068 | 35,631 | 7,355 | 42,986 | [Model page](https://karoto.fr/en/car-valuation/renault/clio) |
| 13 | Opel Astra | 16,918 | 3,424 | 24,049 | 27,473 | [Model page](https://karoto.fr/en/car-valuation/opel/astra) |
| 14 | Peugeot 308 | 14,263 | 22,104 | 6,068 | 28,172 | [Model page](https://karoto.fr/en/car-valuation/peugeot/308) |
| 15 | Audi A3 | 13,200 | 14,776 | 25,275 | 40,051 | [Model page](https://karoto.fr/en/car-valuation/audi/a3) |

The counts are available-listed-car/model coverage. They are not a headcount of confirmed, deduplicated price-change trajectories. Several Karoto pages also publish listing activity and observed event counts for recent cohorts, but those metrics have different definitions and are not interchangeable with these inventory counts.

## 3. Overlap and selection logic

- **Verified name/market overlap:** Every selected pair appears as a model on Karoto's public model pages, and Karoto reports nonzero listings in both France and Germany for each. Thus this overlap is stronger than inferring support from make names alone.
- **Coverage strength:** Across the 15 selected pairs, public Karoto counts range from 19,225 to 86,404, with at least 2,512 in each country. Germany has substantially more listings for most German-origin models; France has more listings for Peugeot 2008/208/3008 and Renault Clio. Keep country as a sampling stratum rather than pooling without checking composition.
- **D2 strength:** D2 counts are 13,200–27,737 rows per pair. This gives adequate D2 representation for prioritization but does not indicate Karoto history yield.
- **Why not Ford Puma or Hyundai Tucson:** Both rank highly in D2, but they were not present among the public index's most widely listed models reviewed, and this audit did not verify country-specific Karoto counts for them. Revisit them if the catalogue response shows substantial availability.
- **Why include three extensions:** Astra and 308 rank immediately after the first 12 D2 pairs and have ~27–28K Karoto current listings. Audi A3 has 13.2K D2 rows and ~40K Karoto listings. These offer evidence of broad two-country coverage without relying only on Volkswagen/Peugeot.

## 4. Recommended initial sample

Use the 15 table pairs for the first **availability screen**, ideally stratifying each by country and limiting to a common registration-year/mileage window. If collection cost or effort requires a smaller first pass, begin with these six: **Volkswagen Golf, Volkswagen Tiguan, Ford Focus, Opel Corsa, Peugeot 208 and Renault Clio**. This compact pilot includes very high Karoto volume, substantial D2 frequency, and different country skews.

Before selecting actual listings, obtain or calculate for each pair and country:

1. current listing count from `/catalog/models?make=...&country=FR|DE` or `/market/model?make=...&model=...`;
2. count of listings with accessible `/listings/{id}/history` records;
3. number and share with at least two distinct dated asking prices, and with at least one downward price change;
4. the history observation period, missing/estimated publication dates, and any re-listing/duplicate flags;
5. a balanced eligible sample count after applying one prespecified age/mileage rule.

Only then set the sample size. Current inventory volume alone cannot establish statistical power for a price-change outcome. The history collection has only recently started; it may yield too few matured listings for long follow-up or predictive evaluation.

## 5. Free-trial access to an individual listing history

Karoto offers 100 free successful requests per account, once, with 60 requests per minute. Its documentation expressly reserves `/listings/feed`, `/listings/events`, `/valuation/batch`, and `/residual-value/batch` for paid plans. It describes `/listings/{id}/history` as a separate endpoint returning publication date, first/last sighting, first/current/final asking prices, every dated change, and listing duration. The history endpoint is **not named among the paid-only endpoints**, so the documentation suggests an individual history request is available during the free trial. However, the free-trial inclusion sentence explicitly names listing search and details, not the history endpoint itself; therefore this is **likely allowed but not unambiguously confirmed in writing**. No request was sent to test it.

Do not assume a full sample can be built within 100 requests: every successful call counts against the trial (the docs do not specify a separate multi-history allowance). The sandbox key `krt_test_sandbox` does not consume quota but always returns the same recorded example, so it cannot estimate real counts or availability. Confirm the treatment of `/listings/{id}/history` with Karoto before using live trial requests. [Trial/quota rules](https://karoto.fr/en/data/documentation#free-trial-and-quotas), [listing history endpoint](https://karoto.fr/en/data/documentation#life-of-a-listing)

## 6. Limits and interpretation

- The complete Karoto catalogue and current model-specific country counts can be retrieved from documented endpoints, but this audit intentionally did not call them. Public model pages provide the selected-pair counts only; catalogue counts may differ as listings change.
- A current listing is not guaranteed to have a usable historical path, a price reduction, or a fully observed publication date.
- Karoto's listing data are advertised asking prices. A listing disappearing is not proof of sale; the API separates removed, probable sale and still listed elsewhere. Do not describe a price drop as a realized discount or accepted negotiation.
- D2 and Karoto counts have different sources, periods, cleaning, deduplication and geography. The ratios in the table are not cross-source retention rates.
- Model naming and aliases require canonicalization; for example, D2 `Skoda` versus Karoto `Škoda`, possible generations in names such as Golf 7, and body/model variants.
- Public pages are dynamically refreshed and their data dates vary. Store retrieval date and the source's own as-of date when any future counts are obtained.

## Sources

- Local D2: `data/processed/d2_cleaned.parquet`; project provenance and interpretation: `data/README.md`.
- [Karoto Data API documentation](https://karoto.fr/en/data/documentation)
- [Karoto price index / widely listed models](https://karoto.fr/en/price-index)
- Per-model Karoto listing counts are linked in the recommendation table.

