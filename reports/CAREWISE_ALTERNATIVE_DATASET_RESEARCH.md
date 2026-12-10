# CareWise Alternative Dataset Research: European Longitudinal Asking Prices

**Research date:** 8 December 2026  
**Question:** Is there an immediately downloadable, free European used-car dataset with stable listing IDs and multiple dated asking-price observations per listing?

## Recommendation

**No verified candidate found that meets all requirements.** The best immediately accessible near-match is KTHESAT's [European Used Cars: Sold & Days-on-Market dataset on Hugging Face](https://huggingface.co/datasets/KTHESAT/european-used-cars-sold-days-on-market). Its card advertises 679,148 listing records, Parquet, European markets and a `CC-BY-NC-SA-4.0` license. However, it is one row per listing with lifecycle timestamps and a single prior/current price pair, not a sequence of repeated dated price observations. The viewer reports `price_drop_eur` is zero throughout and its displayed rows show `previous_price_eur == price_eur`. It therefore does **not** currently qualify for longitudinal price-change analysis, despite the card's description.

If the goal can be narrowed to a *single listed-to-delisted interval* and the price fields can be verified against a source revision, this archive could support descriptive listing-duration work and perhaps a before/after asking-price comparison. It cannot support a sequence-based price-change model as currently documented. Do not interpret delisting as a confirmed sale.

The technically strongest candidate is [RWI-GEO-CARMKT V2](https://github.com/Forschungsdatenzentrum-Ruhr/RWI-GEO-AS24), Germany, Jan 2019–Dec 2024, with 30,820,104 observations. It is not an immediate public download: access requires a signed data-use agreement and is restricted to researchers at scientific institutions for non-commercial research. Its repeated-observation structure looks promising, but the precise observation-date field still needs confirmation before it can establish an ordered listing-price panel. Thus it fails the user's open-access constraint and is not a ready-to-use recommendation.

## Candidate comparison

| Candidate | Country / period / scale | Repeated dated prices and relevant fields | Access and license | Fit to task |
|---|---|---|---|---|
| [KTHESAT European Used Cars: Sold & Days-on-Market](https://huggingface.co/datasets/KTHESAT/european-used-cars-sold-days-on-market) | Europe; the card describes a 679,148-row archive, with a newer Dec 4–8, 2026 weekly release of 157,657 deduplicated delistings. The older public archive describes removal dates from 20 Sep–12 Oct 2026. The card's top-level split currently displays 679k rows, so the exact file/version to download should be pinned. | One record per listing (`id`/`listing_id`); `price_eur` or `last_price_eur`, `previous_price_eur`, `price_drop_eur`, `first_seen_at`, `delisted_at`, `days_on_market`/`observed_days_on_market`, vehicle attributes. These are a pair of scalar price fields plus lifecycle times, not multiple price/time events. Current viewer reports `price_drop_eur` min=max=0 and sample rows have equal prior/current prices. | Public Hugging Face Parquet access; card lists `CC-BY-NC-SA-4.0`. No institutional application is shown. Non-commercial/share-alike terms apply; review dataset terms and provenance before reuse or redistribution. | **Closest, but fails the repeated-observation requirement.** Could be reconsidered for descriptive duration/one-pair price work only after version, field semantics, and nonzero reductions are verified. It does not establish a predictive target now. |
| [RWI-GEO-CARMKT V2](https://github.com/Forschungsdatenzentrum-Ruhr/RWI-GEO-AS24) | Germany, Jan 2019–Dec 2024; 30,820,104 observations reported by the V2 data description. | AutoScout24 listing observations with price and listing-related fields; the repository describes listing-level temporal analysis, and project research previously found stable `ofid` identifiers across observations. However, the date column to order observations must be resolved from the V2 codebook/source data; `created_date` is listing creation date and must not be mistaken for each snapshot's observation date. | CSV and Parquet; signed data-use agreement required; only researchers at scientific institutions, non-commercial use. | **Potentially the best research panel if access is eligible and the observation date is confirmed.** Not public self-serve / immediate access under the requested constraint. |
| [KTHESAT European Used Car Market 2M Listings](https://huggingface.co/datasets/KTHESAT/european-used-car-market-2m-listings) | Germany, France, Netherlands, Belgium, Austria, Switzerland, Spain, Italy, Poland; Oct 2026 snapshot; 2,003,645 records, 78.7 MB on the dataset page. | One current listing row per vehicle record; includes `id`, `price_eur`, `previous_price_eur`, `first_seen_at`, `last_verified_at`. No repeated dated price observations. | Direct Hugging Face Parquet; page lists `CC-BY-NC-SA-4.0`. | **Excluded:** a snapshot with a single previous/current scalar pair is not a repeated price panel. |
| [TheCarAPI European classifieds archive](https://thecarapi.com/docs/theparking) | Documentation describes a 9.8M listing coverage snapshot dated 18 Aug 2026 across 39 European countries; Germany and France are included. | The live classifieds query is current inventory. Archive endpoint records last asking price, `last_seen_at`, `removed_at`, and `days_listed`; documentation does not promise repeated price events per listing. No detail endpoint. | API contract and `classifieds` scope/key required; free/public bulk download was not established. | **Not a qualifying immediately downloadable dataset.** Could provide delisted cohort data, not verified repeated price trajectories. |
| [Apify AutoScout24 scraper](https://apify.com/epicscrapers/autoscout24-scraper) | Germany, France and other European AutoScout24 markets; prospective observations depend on collection dates. No fixed historical row count or unique-listing total. | Product page claims each listing can include a price history; scheduled monitoring can record changes going forward. This is a scraping service/workflow, not a released historical dataset. | Metered actor/paid collection; not a free historical archive. Marketplace terms and permitted research use need separate review. | **Not eligible** for the user's free public historical-dataset criterion. Could be considered only as prospective data collection after legal/terms review. |

## Evidence and checks

### KTHESAT delisted archive

The Hugging Face card is directly accessible and identifies Parquet, 679k records and a `CC-BY-NC-SA-4.0` license. It reports fields for listing ID, country, make/model, final/current asking price, previous price, price-drop amount, first-seen time and delisting time. The current viewer summary reports `price_drop_eur` has min and max of zero; displayed sample rows likewise have identical previous/current asking prices. This aligns with CareWise's existing local D3 audit: 679,148 rows, 679,148 unique IDs, `price_drop_eur` identically zero, and all 451,120 non-null previous-price values equal to current `price_eur`. That local evidence is not a fresh download and is not proof that the live Hugging Face revision is byte-identical, but it is a strong warning against trusting the field labels.

The card has a version ambiguity: the historical split/viewer shows 679k rows and dates in Sep–Oct 2026, while the card also advertises a newer 157,657-row Dec 4–8 weekly file. Pin the exact file/revision and confirm its rows, unique IDs, nonzero drop count and price arithmetic before any study. Delisted means removed from the source market; without a disposition field or independent sale evidence, it does not mean sold.

### RWI-GEO-CARMKT V2

The RWI repository states V2 covers German AutoScout24 listings from Jan 2019 through Dec 2024, is available in CSV/Parquet, and reports the research-only agreement restrictions. The V2 documentation reports 30,820,104 observations. Existing CareWise compatibility research found that `ofid` appears to identify the listing across rows, suggesting multiple records can be joined. The observation timestamp is the critical unresolved point: `created_date` means listing creation, not a daily observation. Before using this panel, identify the actual row-observation date in the V2 data dictionary and verify that `(ofid, observation_date)` is unique/orderable and that repeated records' prices vary as expected. Public documentation alone is insufficient to claim a validated chronological panel.

## Feasibility under the stated criteria

1. **Descriptive price changes:** None of the immediately downloadable candidates is verified to provide valid repeated dated asking prices. KTHESAT's pair could only support a restricted two-point summary if individual price changes exist; in both the published card preview and CareWise's audited local D3, observed price drops are all zero.
2. **Price-change prediction:** No-go with the accessible files reviewed. A supervised future-change target needs a valid baseline observation, a fixed forecast horizon, follow-up price observations and an at-risk set. One previous/current pair without a date for the prior ask does not establish that design.
3. **Time to first reduction / change points:** No-go. These require dated sequences (and, for time-to-event analysis, censoring information). Lifecycle entry/removal dates do not substitute for price timestamps.
4. **Listing duration:** KTHESAT and TheCarAPI advertise first/last or first/delisted times, but they measure observed presence in a collection and removal, not confirmed sale time. Source timing and censoring semantics must be validated before even making a time-to-removal claim.

## Best candidate and next step

**Single best candidate for technical suitability:** RWI-GEO-CARMKT V2, conditional on institutional eligibility, signed access, and confirmation of the true observation-date field. It has the strongest reported scale, temporal span, stable listing identifier and listing observation structure. **Single best candidate that is immediately public to inspect:** KTHESAT's Hugging Face delisted archive, but it does not meet the required repeated-dated-price criterion and should not be selected as a longitudinal price-dynamics training dataset on current evidence.

Recommended next step: do not train. First make an eligibility decision for RWI access and request/consult the V2 codebook to settle observation-date semantics. In parallel, if the user still wishes to assess KTHESAT, inspect only the pinned Parquet metadata and a bounded sample (no full data download) to establish the live revision's unique listing count, nonzero `price_drop_eur` rate, price-pair arithmetic, timestamp span, and license/provenance. Proceed only if those checks demonstrate genuine dated price changes; otherwise stop this source path rather than expanding methods around unusable labels.

## Limits of this search

This is a documentation/repository-metadata audit, not a full census of every European data portal. No large dataset was downloaded, no paid API was called, and no API trial was consumed. Counts, columns and license terms above are source-published claims unless specifically identified as corroborated by the existing CareWise D3 audit. “Free to view/download” does not automatically establish unrestricted redistribution or commercial use.

## Sources

- [KTHESAT European delisted dataset card](https://huggingface.co/datasets/KTHESAT/european-used-cars-sold-days-on-market)
- [KTHESAT European active listings dataset card](https://huggingface.co/datasets/KTHESAT/european-used-car-market-2m-listings)
- [RWI-GEO-CARMKT repository and access requirements](https://github.com/Forschungsdatenzentrum-Ruhr/RWI-GEO-AS24)
- [TheCarAPI European classifieds documentation](https://thecarapi.com/docs/theparking)
- [Apify AutoScout24 scraper product page](https://apify.com/epicscrapers/autoscout24-scraper)
- [CareWise D3 data feasibility audit](CAREWISE_PRICE_DYNAMICS_DATA_AUDIT.md)
- [CareWise data inventory and provenance notes](../data/README.md)
