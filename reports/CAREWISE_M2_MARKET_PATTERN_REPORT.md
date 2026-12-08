# CareWise M2: Market Pattern Discovery

## Population and lineage

Mining used only the eligible development population reconstructed and checksum-validated against the frozen Stage 2A v2 manifest. Source data: `data/processed/d2_cleaned.parquet` (SHA-256 `fac022d61b508c01967ae4661c7030516ea9f05e560eccce1329166f672e5e3f`). The frozen v2 population contains **1,191,679 rows / 975,463 normalized listing groups**. Historical calibration, historical test, and seed-20261207 sensitivity-test groups were excluded by the manifest. The discovery run did not use those partitions or their labels.

The existing preparation logic removed verified feed-error rows, then kept one representative per `normalized_listing_group_id` using completeness across horsepower, body type, fuel, transmission, and seller country, with ascending `id` tie-breaking. It collapsed **216,216 rows**, producing **975,463 transactions**, one per group. These groups are exact-spec/price duplicate proxies, not verified physical vehicles.

Transactions are advertised EUR listings, not transaction prices. Missing attributes are omitted from itemsets; they are not represented as a “Missing” item. Transaction missingness after representative selection:

| Attribute | Missing | Rate |
|---|---:|---:|
| Make item | 1,325 | 0.136% |
| Model | 18,909 | 1.938% |
| Vehicle age | 0 | 0.000% |
| Mileage | 2,345 | 0.240% |
| Horsepower | 66,868 | 6.855% |
| Fuel | 17,511 | 1.795% |
| Transmission | 4,292 | 0.440% |
| Body type | 298,044 | 30.554% |
| Seller country | 0 | 0.000% |

## Discretization and brand handling

The existing Module 2 preparation code and its 2026 snapshot-year age calculation were reused:

| Field | Bins / categories |
|---|---|
| Vehicle age (years) | 0–1, 2–3, 4–5, 6–7, 8+ |
| Mileage (km) | 0–100, 101–10k, 10k–30k, 30k–60k, 60k–100k, 100k–150k, >150k |
| Horsepower | ≤100, 101–125, 126–150, 151–200, 201–300, >300 |
| Asking price (EUR) | <10k, 10k–20k, 20k–35k, 35k–60k, 60k–100k, ≥100k |

The exact bin boundaries and open/closed edges are recorded in the experiment metadata and implemented by `prepare_transactions.py`. Invalid numeric values are omitted; this run found no invalid age, mileage, horsepower, or price values.

To limit brand dominance, the global mining pass excluded make as an item and is described only as a market-mix association, not a brand-adjusted result. Separate within-brand mining was performed for makes with at least 30,000 deduplicated transactions: Volkswagen, Mercedes-Benz, BMW, Ford, Audi, Opel, Peugeot, Renault, Skoda, and Fiat. Make is absent from those item columns; model items are retained only above `max(1% of brand transactions, 300)` to avoid sparse model rules. Within-brand results control for make, but not for other confounders or the underlying market composition.

## Mining and selection

FP-Growth used a **2% minimum support**, maximum itemset length **4**, and minimum confidence **0.50**. Price rules require lift >1.05 and a price-band consequent; rules with price in the antecedent are removed. Non-price rules require confidence ≥0.65 and lift ≥1.25, with no price antecedent or consequent. The existing subset-based redundancy pruning was reused.

For display selection, rules are filtered by minimum support/confidence/lift, limited to antecedents of at most three items, and ranked by support count, then confidence, then lift. The selected set contains 12 global price patterns and up to five per eligible brand (62 total). Lift alone does not determine the selection. Confidence and lift describe associations within the listed scope; confidence is not an individual vehicle probability and lift is not causal.

The run found **1,165 global frequent itemsets**, **101 retained global price rules**, and **164 metric-qualified global non-price rules** (50 exported for display). Across ten brand scopes it found **17,809 frequent itemsets**, **2,578 retained price rules**, and exported 200 non-price rules (up to 20 per brand). The result directory contains full retained price-rule tables, capped non-price tables, itemsets, selected patterns, metadata, a preparation audit, and a global price-pattern chart.

## Example observed patterns

Support counts represent transactions/listing groups in the relevant mining scope. Plain-language descriptions summarize association only.

| Scope | Antecedent → price-band consequent | Support | Confidence | Lift | Count | Interpretation and limitation |
|---|---|---:|---:|---:|---:|---|
| Global, make excluded | Manual transmission → €10k–€20k | 17.337% | 0.555 | 1.750 | 169,116 | Manual listings were more represented in this band than the band’s market-wide baseline; this global pattern still reflects the combined brand mix. |
| Global, make excluded | 101–125 hp and manual → €10k–€20k | 7.234% | 0.625 | 1.972 | 70,564 | This combination had a stronger association than manual alone, but it does not estimate an individual vehicle’s price. |
| Global, make excluded | Age 0–1 and petrol → €20k–€35k | 5.469% | 0.512 | 1.536 | 53,344 | This configuration was associated with the €20k–€35k band across the mixed market; it is not brand-adjusted. |
| Volkswagen | Age 0–1 and automatic → €35k–€60k | 12.211% | 0.533 | 2.750 | 15,617 | Within Volkswagen listings, this combination associated with the €35k–€60k band; condition and trim are unobserved here. |
| Ford | 101–125 hp and manual → €10k–€20k | 15.114% | 0.583 | 1.450 | 10,765 | The same configuration’s association is observed within Ford; its support is relative to Ford transactions, so compare metrics only within scope. |

These are representative high-support, interpretable examples from saved rules, not causal effects or predictions. The non-price rules and other selected price patterns are in the experiment tables.

## Runtime, tests, and limitations

The completed run took **68.3 seconds** total, of which **11.6 seconds** were mining. Available memory was about **17.1 GB** at start; process RSS was **1.34 GB** after preparation and **0.35 GB** at completion. Peak RSS was not sampled. The environment used Python 3.11.18, mlxtend 0.25.0, pandas 3.1.1, and NumPy 2.4.6. The run emitted pandas deprecation warnings from the existing rule sorting code but completed successfully.

Focused tests: **36 passed** across Module 2 association-rule preparation/mining, MarketPatternsService, and CarWiseService integration; eight pandas deprecation warnings were emitted. Tests cover boundaries, invalid/missing values, metric calculations, minimum support, brand/model filtering, determinism, price-to-price rule removal, and service integration.

The global results remain affected by market and brand mix even though make was removed from mined items. Within-brand mining reduces this particular dominance but cannot adjust for trim, condition, seller behavior, listing site, or time. Sparse or missing body-type data limits body-type patterns. The findings describe the frozen development population, not an independent test population or future market. No causal claims are warranted.

## Integration status

The existing `MarketPatternsService` is now pointed at this completed v2 development run; `CarWiseService` continues to use its existing M2 service entry point and result structure. The default path is pinned to this run ID for reproducibility; publishing a later M2 run requires deliberately updating that configured path. Backend retrieval is ready for first-version interface integration, with the scope caveats above shown alongside patterns.

Experiment outputs: `reports/experiments/module2-market-patterns-dev-v2-20261208T155000Z/`.
