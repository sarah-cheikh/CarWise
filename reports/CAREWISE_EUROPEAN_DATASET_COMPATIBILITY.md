# CareWise European Price-History Dataset Compatibility

**Audit date:** 2026-12-08  
**Scope:** Read-only comparison of RWI-GEO-CARMKT V2 and Karoto Data for price-history research. No external data were downloaded and no API requests were made. Local D2 was read by streaming only the make/model columns.

## Executive recommendation

**Do not choose a source for modeling yet.** RWI-GEO-CARMKT V2 has the stronger research-scale opportunity: its codebook describes 30,820,104 observations of German AutoScout24 advertisements over 2019–2024, `ofid` stable across deliveries, and daily temporal resolution. But the public data description does not identify a daily observation-date variable: `created_date` is specifically the listing's creation date, while `carmkt_delivery` is only called a delivery-period classification. Thus ordered same-listing price changes are plausible but not verified from public documentation. RWI additionally restricts access to non-commercial research by researchers at scientific institutions under a signed agreement.

Karoto documents direct per-listing histories with publication/first/last sightings, every dated asking-price change, current/final asking price, and listing duration. Yet its documented collection began 3 October 2026, so history is shallow for long-horizon work; it covers only France and Germany; model-level history counts are not public; and its feed/change-log features are paid and have redistribution restrictions. It is the clearer interface for a small, short-window descriptive study, not a broadly reusable or deep historical research corpus.

The best next step is a **schema-and-access feasibility check**, not training: ask RWI to confirm the exact dated snapshot key and provide an allowed sample/schema summary including repeated `ofid` price trajectories; ask Karoto for model-level counts of listings with at least two observed prices and the history retention start date, plus written academic/research reuse terms and current endpoint prices. Proceed only if those answers establish ordered, repeated prices and a legitimate use right. If RWI confirms its date field and access terms fit CareWise’s research, it is the stronger primary research source. If not, Karoto may support a narrowly scoped descriptive pilot with explicit vendor approval.

## 1. Local D2 reference population

The operative local file is `data/processed/d2_cleaned.parquet` (129,523,485 bytes; 2,003,635 rows; 33 columns). Its schema contains `make`, `model`, `seller_country`, `source_site`, `price_eur`, listing timestamps and project-derived fields. This audit streamed only `make` and `model`; counts below are row counts, not physical vehicles or unique listing groups. The provenance notes identify D2 as the KTHESAT European Used Cars sample and caution that listing IDs identify records rather than vehicles; its price is an advertised price.

### Most common D2 makes

| Rank | Make | D2 rows |
|---:|---|---:|
| 1 | Volkswagen | 238,115 |
| 2 | Mercedes-Benz | 222,089 |
| 3 | Ford | 146,936 |
| 4 | BMW | 143,643 |
| 5 | Audi | 109,115 |
| 6 | Opel | 108,482 |
| 7 | Peugeot | 101,437 |
| 8 | Renault | 91,538 |
| 9 | Skoda | 85,873 |
| 10 | Fiat | 70,171 |
| 11 | Hyundai | 61,362 |
| 12 | Toyota | 54,716 |
| 13 | Kia | 53,892 |
| 14 | Volvo | 44,039 |
| 15 | Nissan | 32,099 |
| 16 | Citroen | 31,717 |
| 17 | SEAT | 28,016 |
| 18 | Mazda | 26,212 |
| 19 | MINI | 23,624 |
| 20 | Porsche | 23,363 |

### Most common make/model pairs

| Rank | Make | Model | D2 rows |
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

### Additional prominent pairs

Volvo XC60 (12,801), Opel Mokka (12,700), Nissan Qashqai (12,645), Volkswagen Passat Variant (11,980), Volkswagen T-Cross (11,858), Audi Q3 (11,807), Skoda Fabia (11,803), Ford Fiesta (11,454), Kia Sportage (11,219), Skoda Karoq (10,989), Skoda Kodiaq (10,868), BMW X3 (10,785), Volkswagen Taigo (10,586).

These D2 figures provide target make/model priorities, not source overlap or likely history counts.

## 2. RWI-GEO-CARMKT V2

### Verified from the published description

- The RWI data description covers AutoScout24 used-car advertisements in Germany from January 2019 through December 2024, with 30,820,104 observations, 38 variables, daily time reference, and a stated full population of platform listings. The advertised price is not necessarily the transaction price. [RWI V2 data description](https://www.rwi-essen.de/fileadmin/user_upload/RWI/FDZ/FDZ_Datensatzbeschreibung_CARMKT_v2.pdf)
- It describes `ofid` as an artificial listing identifier, unique to a listing and constant over time; a paused offer can reappear in later deliveries. `uniqueID_gen` is described as an artificial running ID for each advertisement. This supports the possibility of linking a listing across deliveries, but does not alone prove that price changes are time-ordered or even that every `ofid` has multiple price states. [RWI V2 identifier documentation](https://www.rwi-essen.de/fileadmin/user_upload/RWI/FDZ/FDZ_Datensatzbeschreibung_CARMKT_v2.pdf#page=11)
- The preparation description says raw data are acquired as “spell data” (a spell is an advertisement) and that active ads are procured between deliveries. Together with stable `ofid`, repeated snapshots are plausible. The public description does not specify the observation grain precisely enough to infer that each row is one listing-day or that each change is captured daily.
- `created_date` is listed and defined as the date the listing was created on the platform. It is not the first/last observed date or the date on which a snapshot price was recorded. The published 38-variable list also includes `carmkt_delivery` (“classification of data delivery period”), but does not document its values as dates or daily observation timestamps.
- The short-description table says “Time reference: Daily,” and the introduction says each observation has a listing date for daily analysis. This is not reconciled in the codebook with the temporal variable list, which only identifies `created_date` and `first_registration`. **Therefore the exact field that dates each price observation cannot be verified from public documentation.** Ordering by `created_date` would be invalid for price trajectories because multiple snapshots of one ad may share its creation date.
- The dataset is scientific-use only: non-commercial research; applicants must be researchers at scientific institutions and sign a data use agreement. It is described as free off-site Scientific Use File access by RWI. This does not establish eligibility for a CareWise product or any commercial deployment. [RWI dataset access page](https://www.rwi-essen.de/forschung-beratung/weitere/forschungsdatenzentrum-ruhr/datenangebot/rwi-geo-carmkt)

### Make/model overlap and estimated usable volume

RWI's documentation says the data span a broad range of manufacturers/models, but does not publish a make/model frequency table or a public download of record-level data. Germany is a natural geographic overlap with D2’s European listings, and the leading D2 makes/models are common passenger-car names; however, **exact overlap counts for the top makes or pairs have not been verified**. The 30.82 million figure is observation rows, not unique listings. The count of listings with at least two valid, chronologically ordered price observations is unknown. It cannot responsibly be estimated as a fraction of 30.82 million without the file or a source-produced aggregation.

### Critical data checks before treating RWI as a history source

Request a codebook/schema clarification identifying the actual observation-date field and whether `carmkt_delivery` encodes that date; then, within approved access, quantify (a) distinct `ofid`, (b) observations per `ofid`, (c) valid ordered observation dates, (d) price nonmissingness/changes and duplicate same-day states, (e) time gaps, and (f) changes in other vehicle attributes that may indicate listing reuse/relisting. Verify `ofid` uniqueness at the intended snapshot grain, and do not use `uniqueID_gen` as the longitudinal identifier unless RWI confirms semantics.

## 3. Karoto Data

### Documented API and history fields

Karoto publicly documents `GET /api/v1/listings/{id}/history`: whole listing life, publication date and whether estimated, first and last sighting, first and current/final asking prices, every dated price change, number of drops, days on market, and listing valuation at entry/latest. It distinguishes `for_sale`, `recently_unseen`, removed, probable sale, and still-listed-elsewhere statuses. A probable sale is inferred from the exact-mileage vehicle disappearing from every tracked site; removal alone is not a sale. Asking prices are not transaction prices. [Karoto history API documentation](https://karoto.fr/en/data/documentation)

The change-log endpoint exposes price-change/removal/relisting events with event IDs and `since` timestamps. Default history without cursor/date is the last 24 hours; event queries support `limit=1..1000`, country, make/model, event type, and cursor. Removed-listing results cover at most the previous 90 days with 24 results/page and 40 pages maximum. The live listing search is 24/page, maximum 50 pages. Bulk current-stock export is Pro-only, 200 listings/page and cursor-paginated; it is not described as a historical archive. [Karoto API reference](https://karoto.fr/en/data/documentation)

### Coverage, history depth and counts

- Coverage is currently France and Germany; API make/model parameters accept free-text aliases and the public site visibly lists 16 of D2’s top 20 makes as popular makes (including Volkswagen, Mercedes-Benz, Ford, BMW, Audi, Opel, Peugeot, Renault, Skoda, Fiat, Hyundai, Toyota, Kia, Volvo, Nissan and Citroën). This verifies broad brand overlap but not exact per-model listing/history availability. Make/model aliases are supported (examples include VW/Golf and Peugeot/3008). Exact overlap by model still requires a permitted filtered inventory/count query.
- The current public product page reports around 1.09 million France and 1.77–1.79 million Germany online unique listings, but these are total live-stock counts across models, not historical cases or D2 overlaps. Public API documentation gives no model-level count of listings with ≥2 dated prices. Hence the number of usable history records for D2’s top pairs is **unknown**; do not treat the 2.86–2.88 million live cars as price histories.
- Publicly described cohort/liquidity history begins with collection on **3 October 2026**; fully observed time-on-market cohorts exclude listings whose publication predates collection or is estimated. The vendor describes collection as daily. As of this audit (8 December 2026), that is only about two months of observation. Existing individual listing histories may include earlier publication dates (estimated), but documented observed price-change depth before collection is not established. [Karoto current coverage and methodology](https://karoto.fr/en/data)
- Export limits: listing search 24 × up to 50 pages per query; feed 200/page via `next_cursor`; feed costs 1 request per 10 listings (20 requests for a full 200-row page); change log costs 1 request per 100 events, up to 1,000 events per page. These limits make full-history enumeration expensive and not available in the free trial.

### Access, price and reuse terms

Karoto advertises a one-time 100-request free trial, but excludes `/listings/feed` and `/listings/events`; the latter are the key bulk/history collection mechanisms. Its current pricing page says pay-as-you-go is €100 per 1,000 requests, Solo €29/month, Business €99/month, and Pro €249/month (ex VAT); the listing feed is Pro-only, and change log is Business/Pro. **The same page’s FAQ states €30 per 1,000 requests for pay-as-you-go**, contradicting its pricing table. Obtain vendor confirmation before budgeting. [Karoto pricing and FAQ](https://karoto.fr/en/data)

Karoto permits display with source attribution but prohibits reselling or redistributing raw data as a database, file or competing API; listings from partner portals remain their publishers’ property. The API requires a key and accepting its terms. Research reuse, retention, local processing, publication of derived results, and use in a CareWise application are not fully answered by the marketing text and require review of the actual terms/vendor permission. The page’s open-data CSV aggregates under the French Open Licence are a separate, limited option, not identified as individual listing histories.

## 4. Task suitability and comparison

| Research task | RWI-GEO-CARMKT V2 | Karoto Data |
|---|---|---|
| Descriptive asking-price reduction analysis | **Potentially strong** if distinct dated snapshots per `ofid` are confirmed; not yet verified. | **Directly supported** by per-listing dated drops, but only short observed collection depth and unknown model-level sample sizes. |
| Regression for reduction magnitude | Possible only after timestamp/order, outcome window and complete-case volume are established. Selection among listings with price cuts must be addressed. | Technically possible with the documented history fields, subject to permitted bulk access and enough examples; no success/outcome target is implied. |
| Predict future price reduction | Requires historical covariates available before the prediction time and future changes, with time-based split. RWI schema date uncertainty currently blocks it. | Future-event monitoring is possible prospectively, but back history is shallow and no long matured cohort is established. Not ready for modeling. |
| Time to first reduction | Requires a reliable start time, interval-censored event times, and right-censoring for listings without drops. RWI may support this if observation date resolves. | API gives event dates and listing duration; prospectively measurable, but a short cohort limits long follow-up and model reliability. |
| Change-point analysis | Needs sufficiently frequent ordered prices per listing. “Daily” platform reference alone is insufficient; verify how many same-`ofid` observations/dates exist. | Dated sequential price changes are described; individual paths may be sparse (only change points, not daily price states), so a change-point algorithm may add little. |

All tasks study **seller asking-price changes**, not transactions, realized discounts, or depreciation of the same vehicle’s market value. Repeated `ofid` observations may track an advertisement; relisting, paused offers, and potentially altered listing contents need explicit checks.

## 5. Strongest realistic contribution for CareWise

If the RWI date ambiguity and access terms are resolved, the most defensible addition is a **descriptive listing price-history evidence panel**: report observed asking-price reductions for comparable make/model, country, age/mileage and time-on-market strata, with sample sizes, observation window, missingness, and whether histories are complete. This is distinct from M4, which is a conditional cross-sectional advertised-price scenario and must not be relabeled vehicle depreciation. It complements M1–M3 by describing price-change behavior in the market rather than estimating a vehicle’s “true” value. It should not initially output a learned probability of discount, sale, accepted offer, or negotiation success.

Start with transparent descriptive estimands (e.g., share of eligible listings with ≥1 observed ask-price reduction, median total reduction among reducers, and time to first observed reduction with right-censoring). Publish results only after data-access permission, date/identity checks, duplicate/relist handling, and a prespecified observation cohort are established. A predictive model is a later, separately approved stage and would require a landmark/time-split design that uses only information available at the prediction origin.

## 6. What is known, unresolved, and next actions

### Verified

- D2's top make/model mix and row counts above, from the local processed Parquet.
- RWI's German AutoScout24 advertised-listing coverage (2019–2024), large observation count, stable listing identifier semantics, research-only signed-agreement access, and public documentation’s stated daily resolution.
- `created_date` means listing creation, not a documented observation/snapshot date; the public variable list does not resolve the daily observation-date field.
- Karoto’s described per-listing history fields, current FR/DE coverage, endpoints/page limits, approximate live-market size, collection start, paid endpoint access and raw-data redistribution restriction.

### Unresolved

1. RWI: actual dated observation field/value format; row grain; number of distinct `ofid`s with repeated dated prices; counts of top D2 pairs and usable change paths; whether listing edits/relistings reuse `ofid`; access eligibility for this CareWise work and any publication/product restrictions.
2. Karoto: exact per-model inventory/history counts; how much pre-collection history exists for each listing; export/event retention and practical enumeration cost; current conflict in pay-as-you-go pricing; written permissions for research, retention, publication of derived measures, or product integration.
3. Make/model normalization: D2 and both vendors may use different spelling, model generations, aliases and trim granularity. D2 row counts cannot be directly equated with either source’s listing counts.

### Efficient follow-up, before any model work

1. Ask RWI (or apply through an eligible scientific institution) for the dated observation variable, delivery/snapshot grain, a small permitted schema/sample, frequency table for D2’s leading make/model pairs, and a count of `ofid`s with at least two chronologically dated nonmissing prices. Ask explicitly about allowed publication and commercial product use.
2. Ask Karoto for filtered counts per D2 top make/model of listings with ≥2 observed prices, collection/history start and retention policy, whether feed gives historical listings or active-only stock, cost to extract those histories, and written data-use terms. Clarify the €30/€100 per-1,000 price discrepancy.
3. Compare only normalized overlapping pairs after source frequencies arrive. For a minimal pilot, preselect a few high-volume models represented in both and report eligible listings/trajectories before calculating any findings.
4. Freeze a target definition before analysis: e.g., “any reduction in seller asking price within 30 days of first actual observation,” distinguish a dated listing-price change from delisting, and keep right-censored listings. Do not call removal a sale or an ask-price reduction an achieved discount.

## Sources

- [RWI-GEO-CARMKT V2 data description (PDF)](https://www.rwi-essen.de/fileadmin/user_upload/RWI/FDZ/FDZ_Datensatzbeschreibung_CARMKT_v2.pdf)
- [RWI-GEO-CARMKT data access and dataset page](https://www.rwi-essen.de/forschung-beratung/weitere/forschungsdatenzentrum-ruhr/datenangebot/rwi-geo-carmkt)
- [RWI-GEO-AS24 public code repository](https://github.com/Forschungsdatenzentrum-Ruhr/RWI-GEO-AS24)
- [Karoto Data API documentation](https://karoto.fr/en/data/documentation)
- [Karoto Data product, coverage, pricing and terms summary](https://karoto.fr/en/data)
- Local D2 and project provenance: `data/processed/d2_cleaned.parquet`, `data/README.md`, `reports/CAREWISE_STAGE_2A_EVALUATION_FOUNDATION.md`.

