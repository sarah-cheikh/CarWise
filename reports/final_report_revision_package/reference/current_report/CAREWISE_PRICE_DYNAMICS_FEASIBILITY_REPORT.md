# CareWise Price Dynamics — Empirical Feasibility Audit

**Audit date:** 9 December 2026  
**Dataset:** Karoto per-listing history sample; Peugeot 208, Germany  
**Run:** `data/experiments/price_dynamics/karoto/20261208T230517Z_e165579f`  
**Purpose:** Verify data integrity and decide which research directions are supportable. This is not model development or a representative market study.

## Decision summary

| Direction | Decision | Scope of decision |
|---|---|---|
| A. Descriptive advertised-price change analysis | **GO, sample-level only** | The run supports a transparent description of these 18 active listings and confirms that dated within-listing asking-price changes can be parsed and checked. Do not generalize the proportions or amounts to European listings. |
| B. Predict future price-reduction classification | **NO-GO on this sample** | The sample is tiny and intentionally balanced by reported lifetime reduction count; follow-up is uneven, six zero-drop listings have one day of observation, and no independent future-horizon evaluation cohort exists. |
| C. Regress future reduction amount | **NO-GO on this sample** | No fixed future horizon or baseline target was collected. Lifetime-to-date reductions are already observed outcomes, not valid future targets at a frozen prediction time. |
| D. Survival analysis of time to first reduction | **CONDITIONAL GO as a prospective research design; NO-GO for population estimation from this run** | Dates and active-listing censoring fields make a future survival cohort plausible. The current outcome-stratified sample cannot estimate an unbiased time-to-first-reduction curve. |

The strongest present contribution is a **descriptive advertised-price-history feasibility audit**. It establishes internally consistent dated price changes in the saved responses. It does not establish market prevalence, future predictive performance, sale price, seller motivation, or actual depreciation.

## Collection and reconciliation

The saved run contains **18 raw history responses**, 18 JSONL records, and 18 rows in the completed normalized output (`processed_20261208T233849Z_614e7b02`). The ID sets agree across all three sources, with 18 unique IDs and no missing or extra records. The raw history payloads also match their JSONL history payloads. There are **35 dated events** in both raw-derived and normalized event tables.

The manifests reconcile as follows: original collection 5 successful requests/5 attempts (four searches and the anchor history); first resume 0/0; final resume 17/17. Totals are **22 successful API requests, 22 attempts, and 18 successful history responses**. The original manifest still records the earlier analysis failure; the final resume manifest records successful normalization. No API calls were made and no key was accessed during this audit.

The offline audit script is [audit_karoto_price_dynamics_sample.py](../scripts/audit_karoto_price_dynamics_sample.py). Its tables, checks and figures are in [price_dynamics_empirical_audit_20261209](price_dynamics_empirical_audit_20261209/). It reads the saved raw responses and completed normalized files only.

## Trajectory validation

| Check | Result |
|---|---|
| Raw / JSONL / normalized histories | 18 / 18 / 18; unique ID sets match exactly |
| JSONL payloads equal raw history payloads | 18 of 18 |
| Dated event rows, raw-derived / normalized | 35 / 35; event values match exactly |
| Histories with at least one dated event | 12; the other 6 have no price-history events |
| Initial ask equals first event's old price | 12 of 12 histories with events |
| Latest ask equals last event's new price | 12 of 12 histories with events |
| Histories with no events: initial ask equals latest ask | 6 of 6 |
| Reported drop count equals dated downward-event count | 18 of 18 |
| Event dates parse and are chronological | All events; dates are calendar-day precision |
| Publication, first-seen and last-seen dates parse and are ordered | 18 of 18 |
| Duplicate event signatures / duplicate event dates | 0 listings / 0 listings |
| Event price values are positive | All 35 events |
| Downward changes / upward changes | 30 / 5; upward changes were retained separately |
| Price continuity between consecutive events | 18 of 18 histories (including histories with no events) |
| Provider duration vs publication-to-last-sighting date span | All 18 differ by exactly one day, consistent with inclusive day counting |

The 30 downward changes sum to **€14,366**. The 5 upward revisions total €654; therefore the aggregate initial-to-latest net reduction is €13,712. Cumulative downward cuts and net change are different quantities when an asking price is later raised. All 18 reported drop counts match the count of dated downward changes.

The provider response does not label each history event as an increase or reduction, and the normalized `event_type` field is blank for all 35 rows. The audit table derives direction from `from_eur` and `to_eur`; this is arithmetic classification, not a provider label. No invalid or non-positive event prices were found.

## Sample results

The sample contains six listings in each reported-drop stratum. By construction, this is an outcome-stratified feasibility sample—not a random sample. All 18 are German Peugeot 208 listings, and all were `for_sale` at last sighting.

| Reported drops | Listings | With ≥1 dated reduction | Dated events (reductions) | Total reductions | Mean / median reductions per listing | Mean / median cumulative reduction % of initial ask | Median provider days on market | Provider fully-observed flag true | For sale at last sighting |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 6 | 0 | 0 (0) | €0 | €0 / €0 | 0% / 0% | 1 | 6 | 6 |
| 1–2 | 6 | 6 | 10 (10) | €7,130 | €1,188.33 / €728 | 6.56% / 3.65% | 39.5 | 5 | 6 |
| 3+ | 6 | 6 | 25 (20) | €7,236 | €1,206 / €1,054.50 | 7.37% / 6.37% | 46.5 | 5 | 6 |

Across all 18 listings, 12 (66.7%) had at least one recorded reduction. Because the sample deliberately contains six listings from each reported-drop stratum, **66.7% is not an estimate of the share of listings that receive reductions**.

Across all 18, including zeros, cumulative downward reductions total **€14,366**, with a per-listing mean of **€798.11** and median of **€573.50**. Mean and median cumulative reductions as a share of each listing's initial ask are **4.64%** and **2.87%**. Among only the 12 reduction-positive listings, the mean/median are **€1,197.17 / €958** and **6.97% / 4.84%**. Percentages are per-listing ratios; they should not be summed.

Reduction counts per listing were: 0 reductions (6), 1 (2), 2 (4), 3 (5), and 5 (1). There were no listings with exactly four reductions. The total is 30 downward events. The five upward revisions occurred in three listings; keeping them separate explains the difference between cumulative cuts and net change.

For the 12 listings with a recorded reduction, time from provider publication date to first recorded reduction was a mean **52.8 days**, median **26.5 days**, range **4–293 days**. Ten had the provider fully-observed flag true; within those ten, the mean/median were **21.5 / 23 days** (range 4–35). The two false-flag records have long publication-age times and incomplete observation histories, so the all-positive timing summary is not a comparable risk-time estimate. Among ten listings with at least two reductions, mean/median interval between reduction dates was **15.1 / 11.5 days**, range **3–40 days** (18 intervals).

Provider days on market ranged from **1 to 319 days** (mean **48.8**, median **35**). This is listing age at the final sighting, not completed time-to-removal: every listing remained `for_sale`, so every record is right-censored for any eventual removal or sale outcome.

### Zero-drop observation adequacy

All six zero-drop listings were published, first seen and last seen on **8 December 2026**, each with **one provider day on market**. All six remained for sale at last sighting. Their provider fully-observed flags are true, but that flag does not make an active listing's future lifetime complete. These six records show only that no reduction had yet been recorded during roughly one day of observation. They are **not adequate negative examples** for a 7-, 14-, or 30-day future-reduction target, nor evidence that the asking price stayed unchanged for the listing's lifetime.

## Missingness, completeness and selection risks

- All histories have core make/model/country/year/mileage, publication, sighting, price, drop-count and status fields in this sample. `same_car_other_removal_id` is null in all 18, so this run cannot resolve cross-listing duplicates through that field.
- Six no-event histories have no event-based mean/median cut, first-cut date or time-to-first-cut; their endpoint arithmetic against events is uncheckable, while initial and latest asks are equal. Eight records have no mean interval (six zero-event records and two with one reduction).
- Sixteen histories carry `days_on_market_fully_observed=true`; two carry false. The false-flag listings are `4zgrw75qerqw` (published 24 January, first seen 2 October, 319 provider days, 2 reported drops) and `qjgyppgg8nb6` (published 10 July, first seen 11 October, 152 days, 3 drops). Both were listed before the collection window described in the prior source documentation and can have unobserved early history. The 2 October first-sighting date is one day earlier than that documented 3 October start; clarify this provider-date boundary before using it as a hard inclusion rule.
- All 18 statuses are `for_sale`; no removed, recently unseen, or probable-sale records occur. Delisting and transaction outcomes cannot be evaluated. Even a provider “probable sale” status would not be a confirmed transaction price.
- The collector targeted six records per reported lifetime-drop group, using selected search pages and a known positive anchor. The frame was active listings at collection, one make/model/country, and inclusion was based on drop-count information. This creates outcome-dependent selection and active-listing/survivorship bias. The balanced group shares and group comparisons are descriptive of this sample only.
- Publication dates are not estimated in these 18 records, but two histories are provider-flagged as not fully observed. A publication date alone does not prove that all price events from publication onward were captured. Price-event timestamps have date—not intraday—precision.
- Karoto prices are advertised asking prices. Reductions do not reveal a transaction price, seller motivation, buyer negotiation, or vehicle depreciation.

## Research-direction assessment

### A. Descriptive advertised-price changes — GO, bounded to this sample

The audit verifies 35 ordered dated observations, positive prices, continuous old-to-new event chains, endpoint agreement and drop-count agreement. It is legitimate to describe this sample's recorded reductions and increases with clear denominators and censoring notes. It is not legitimate to report the 66.7% reduction share or sample reduction sizes as European market rates. The descriptive tables and plots below are suitable feasibility outputs.

### B. Future reduction classification — NO-GO

There is no frozen prediction landmark or fixed future horizon in the collection. The current grouping is based on reported reductions accumulated by the API response time, which would leak future information if used as a predictor or sample inclusion rule. Six zero-drop records have one day of follow-up, and the sample has only 18 listings. No classifier, accuracy, calibration or subgroup-performance claim is justified.

### C. Future reduction amount regression — NO-GO

The €14,366 total is the sum of already observed downward changes, not a future target measured after a common baseline. There are only 12 reduction-positive histories, with censoring and incomplete observation. Regression on lifetime reductions would mix exposure duration with amount and would not answer a future-horizon decision question.

### D. Time-to-first-reduction survival analysis — CONDITIONAL GO for a prospective cohort; NO-GO for estimation from this sample

The records expose candidate fields for event time and current `for_sale` censoring, so a prospective survival design is plausible. This sample cannot support a population survival curve: group selection is based on reported reduction counts, observation lengths vary sharply, all listings remain active, and two histories have incomplete prior observation. A future study should define entry at first reliable observation, use that as time zero (or use a justified delayed-entry method), censor ongoing listings at last sighting, and recruit an unstratified or probability-sampled cohort with adequate follow-up. Do not treat a removal as a confirmed sale.

## Artifacts

Clean analysis outputs generated without modifying the collection run:

- [Listing-level audit table](price_dynamics_empirical_audit_20261209/listing_audit.csv)
- [Event-level audit table with price-derived direction](price_dynamics_empirical_audit_20261209/event_audit.csv)
- [Reduction-group summary](price_dynamics_empirical_audit_20261209/reduction_group_summary.csv)
- [Normalized-field missingness](price_dynamics_empirical_audit_20261209/normalized_field_missingness.csv)
- [Machine-readable audit checks](price_dynamics_empirical_audit_20261209/audit_checks.json)
- [Cumulative reductions by listing](price_dynamics_empirical_audit_20261209/cumulative_reductions_by_listing.png)
- [Observed days by reduction group](price_dynamics_empirical_audit_20261209/observed_days_by_reduction_group.png)
- [Time to first recorded reduction](price_dynamics_empirical_audit_20261209/time_to_first_reduction.png)
- [Executed feasibility notebook](../notebooks/07_price_dynamics_feasibility.ipynb)

## Verification

- `tests/test_price_dynamics_research.py`: **7 passed**.
- Full repository `pytest -q` could not complete collection because this existing Python environment lacks `mlxtend` (required by `tests/test_module2_association_rules.py`) and `pypdf` (required by `tests/test_pdf_report_service.py`). No dependencies were installed.
- The notebook JSON and code cells parse, and the executed notebook contains no cell errors.

Reproduce the offline audit from the repository root with:

```powershell
& 'C:\Users\Sarah\anaconda3\python.exe' scripts/audit_karoto_price_dynamics_sample.py
```

The script reads only the saved run, refuses unrelated files in its output folder, and makes no network or API calls.

## Recommended next research step

Do not train a model on this sample. First define a prospective, non-outcome-stratified cohort with a clear baseline at the first reliable observation, scheduled follow-up, fixed prediction horizons if prediction is later considered, and explicit censoring/incomplete-history rules. Include enough listings and follow-up to observe both reductions and no-reduction periods. Keep listing-level grouping and a later chronological evaluation cohort. This would address the key gaps without changing M1–M6 or conflating this within-listing advertised-price study with M4's conditional cross-sectional advertised-price scenario.
