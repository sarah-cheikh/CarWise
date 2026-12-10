# M8 Post-Experiment Analysis: Compare the Two Isolation Forest Configurations

Run: `module8-dev-isolation-forest-20261210T110152Z`. Read-only analysis; original experiment outputs, models, thresholds, and design were not changed.

## Identifiers and scope

The candidate holdout has 238,336 unique listing IDs and 195,091 distinct normalized listing groups (43,245 rows above the distinct-group count). Listing-level comparisons use unique `id`. Group-level flags use “flagged if any member listing is flagged”; a shared group need not have the same member listing flagged by both models. The processed source SHA-256 matched the run before a one-to-one join of raw fuel and transmission by listing ID. Fuel is unrecorded for 4,506 candidates and transmission for 1,043.

## Listing-level flag overlap

the intersection percentages divide shared flags by the named configuration’s flagged count; Jaccard is intersection / union.

| Setting | Both | Spec-only | Price-aware-only | Neither | Jaccard | Overlap of spec flags | Overlap of price flags |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0.5% | 67 | 1154 | 1229 | 235886 | 2.73% | 5.49% | 5.17% |
| 1.0% | 194 | 2247 | 2349 | 233546 | 4.05% | 7.95% | 7.63% |
| 2.0% | 842 | 4247 | 4227 | 229020 | 9.04% | 16.55% | 16.61% |

## Group-level flag overlap

| Setting | Both groups | Spec-only groups | Price-only groups | Neither | Jaccard | Overlap of spec groups | Overlap of price groups |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0.5% | 62 | 971 | 847 | 193211 | 3.30% | 6.00% | 6.82% |
| 1.0% | 178 | 1892 | 1880 | 191141 | 4.51% | 8.60% | 8.65% |
| 2.0% | 519 | 3550 | 3831 | 187191 | 6.57% | 12.75% | 11.93% |

## Exclusive-set profiles at 2%

these are descriptive medians and most common recorded categories, not labels of correctness. Prices are in the dataset’s unresolved recorded units.

| Set | N | Age median | Mileage median km | HP median | Price median recorded | Common makes | Common models | Common countries |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Spec-only exclusive | 4247 | 5.000 | 71,428 | 120.000 | 15,760 | ford: 1526; fiat: 671; toyota: 576; volkswagen: 440 | focus: 1167; 500: 595; yaris: 572; tiguan: 325 | IT: 1066; NL: 686; DE: 676; FR: 558 |
| Price-aware exclusive | 4227 | 4.000 | 30,000 | 253.000 | 43,575 | volvo: 630; bmw: 474; porsche: 393; fiat: 339 | Missing: 383; xc60: 230; 992: 148; panda: 129 | IT: 1025; DE: 788; CH: 631; FR: 545 |
| Both | 842 | 9.000 | 135,000 | 110.000 | 10,550 | nissan: 312; ferrari: 120; ford: 76; mini: 68 | juke: 293; Missing: 118; yaris: 28; c3: 28 | IT: 405; FR: 164; AT: 62; DE: 57 |
| Neither | 229020 | 3.000 | 49,500 | 150.000 | 23,900 | volkswagen: 30589; mercedes-benz: 26145; bmw: 17341; ford: 15608 | golf: 3713; tiguan: 3223; t-roc: 3209; Missing: 3104 | DE: 111022; NL: 35174; IT: 26852; AT: 19239 |

The price-aware-exclusive set was newer/lower-mileage/more powerful by median (4 years, 30,000 km, 253 hp; recorded price 43,575) than specification-only-exclusive cases (5 years, 71,428 km, 120 hp; recorded price 15,760). Volvo, BMW, and Porsche were common price-aware-only makes; Ford, Fiat, and Toyota were common specification-only-only makes. Frequent raw fuel/transmission values in price-aware-only listings were Benzin, Diesel, Elektro and Automatik, Schaltgetriebe, Halbautomatik. Specification-only-exclusive listings most often recorded Diesel, Elektro/Benzin, Benzin and manual gearboxes.

At 2%, Ford Focus was the largest specification-only-exclusive model group (1,167/4,247). Volvo XC60 (230/4,227) and Porsche 992 (148/4,227) were frequent named models in the price-aware-exclusive group, which also had many missing/generic model labels. These are associations, not causal explanations. Price-aware flags reflect unusual combinations in the learned feature space; they do not say whether a price is too high or too low.

## Illustrative exclusive listings

For each threshold and exclusive direction, the examples below are the highest- and lowest-recorded-price listings, deduplicated across thresholds. This is a deliberately price-spread illustration, not a representative sample. Flags are shown at every threshold. Missing raw attributes are explicit. Scores are anomaly scores, not probabilities.

### Price-aware-only examples

| Listing ID | Selected as exclusive at | Make/model | Age | Mileage km | HP | Fuel | Transmission | Country | Recorded price | Spec score | Price-aware score | S .5% | S 1% | S 2% | P .5% | P 1% | P 2% |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| mc_c4697fcb4680 | 2.0%, lowest price | renault / megane | 10.000 | 226,294.000 | not recorded | Diesel | not recorded | FR | 2,500.000 | 0.339912 | 0.334107 | no | no | no | no | no | yes |
| mc_e7243918fe9d | 1.0%, lowest price | citroen / nemo | 10.000 | 194,559.000 | 75.000 | Diesel | Schaltgetriebe | BE | 2,799.000 | 0.338496 | 0.336465 | no | no | no | no | yes | yes |
| wh_1298034478 | 0.5%, lowest price | graf carello / sonstige | 10.000 | 200.000 | 5.000 | Elektro | Automatik | AT | 2,800.000 | 0.329808 | 0.339874 | no | no | no | yes | yes | yes |
| mc_7b009adcbfa9 | 0.5%, highest price; 1.0%, highest price; 2.0%, highest price | lamborghini / huracán | 5.000 | 668.000 | 818.000 | Hybrid (Benzin/Elektro) | Halbautomatik | IT | 5,500,000.000 | 0.328005 | 0.339207 | no | no | no | yes | yes | yes |

### Specification-only-only examples

| Listing ID | Selected as exclusive at | Make/model | Age | Mileage km | HP | Fuel | Transmission | Country | Recorded price | Spec score | Price-aware score | S .5% | S 1% | S 2% | P .5% | P 1% | P 2% |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| mc_088e0ad02f99 | 2.0%, lowest price | renault / captur | 10.000 | 137,156.000 | not recorded | Benzin | not recorded | FR | 2,500.000 | 0.342612 | 0.330037 | no | no | yes | no | no | no |
| mc_0b8326e3cb28 | 0.5%, lowest price | opel / corsa | 7.000 | 84,806.000 | not recorded | Benzin | not recorded | FR | 2,500.000 | 0.348423 | 0.337586 | yes | yes | yes | no | yes | yes |
| mc_4241b8e1c72a | 1.0%, lowest price | ford / focus | 9.000 | 256,100.000 | 120.000 | Diesel | Schaltgetriebe | DE | 2,880.000 | 0.346865 | 0.327498 | yes | yes | yes | no | no | no |
| mc_d93cfcd12bb4 | 1.0%, highest price; 2.0%, highest price | ferrari / sf90 | 2.000 | 999.000 | 999.000 | Hybrid (Benzin/Elektro) | not recorded | DE | 499,000.000 | 0.344809 | 0.333220 | yes | yes | yes | no | no | no |
| mc_d50f9352917f | 0.5%, highest price | ferrari / sf90 | 1.000 | 526.000 | not recorded | Hybrid (Benzin/Elektro) | not recorded | ES | 696,148.000 | 0.346090 | 0.338051 | yes | yes | yes | no | yes | yes |

## Score changes, price bands, age, mileage

The score vectors have Spearman rank correlation **0.554** and Kendall tau **0.387**. Absolute within-model percentile-rank displacement has median **17.7%**, 90th percentile **45.9%**, and 95th percentile **54.3%**. At a fixed top 2% score ranking (4,767 rows/configuration), 663 entries were shared (Jaccard 7.47%). Adding price therefore substantially reorders observations. Raw score magnitudes are not directly comparable between separately fitted feature spaces.

Spearman association of scores with price and vehicle attributes:

| Feature | N | Spec-only score rho | Price-aware score rho |
| --- | --- | --- | --- |
| Recorded price (log price has same rank) | 238336 | -0.250 | -0.077 |
| Vehicle age | 238336 | 0.143 | 0.042 |
| Mileage | 237890 | 0.153 | 0.034 |
| Horsepower | 219723 | -0.215 | -0.069 |

Log advertised price has the same rank association as raw price because log is monotonic. All 238,336 recorded prices are finite and positive.

2% score medians and flag rates by data-derived quartile of recorded advertised price:

| Band | N | Median spec score | Median price score | Spec flag rate | Price-aware flag rate | Median age | Median km |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Q1 2,500–15,850 | 59592 | 0.3278 | 0.3215 | 4.42% | 2.74% | 7.0 | 101,394 |
| Q2 15,850–23,750 | 59584 | 0.3253 | 0.3190 | 2.26% | 0.81% | 4.0 | 60,000 |
| Q3 23,750–35,900 | 59856 | 0.3237 | 0.3180 | 1.10% | 0.70% | 2.0 | 31,276 |
| Q4 35,900–5,500,000 | 59304 | 0.3232 | 0.3204 | 0.75% | 4.28% | 1.0 | 13,321 |

Price-aware 2% flags were most frequent in the top recorded-price quartile (4.28%) and bottom quartile (2.74%), below 1% in the middle quartiles. Specification-only flags were most frequent in the lowest quartile (4.42%), declining to 0.75% in the highest. The top recorded-price quartile reaches 5,500,000. The price-aware score has only a weak rank association with price (rho −0.077), so it is not simply sorting by asking price. Currency provenance is unresolved; bands are descriptive only.

## M3 evidence in the 100 investigated candidates

The 100 were sampled deterministically from the union of both configurations’ 2% flags (9,316 listing rows). M3 calibration had 137 usable same-country cases among 300 sampled fold-3 queries; the distance cap was 0.120717 and coverage floor 1.0.

| Outcome | N | Observed evidence |
| --- | --- | --- |
| Insufficient evidence | 69 | 55 had zero valid positive-price verified comparables; 14 had only 1–4. Counts: 0: 55; 1: 6; 2: 4; 3: 1; 4: 3. Stored CSV does not retain finder reason codes, so zero-comparable cases cannot be separated into no family match, technical mismatch, or missing/invalid price. |
| Failed calibrated gates | 6 | Each had minimum feature coverage 1.0 but median distance >0.120717; valid comparable counts were 5–14. |
| Evidence gates passed | 25 | At least five finite positive recorded-price comparables and same-country calibrated similarity/coverage requirements passed; currency provenance unresolved. |

All six similarity/coverage gate failures (each exceeded the distance cap):

| Listing ID | Family | Country | Valid comps | Median distance | Min coverage |
| --- | --- | --- | --- | --- | --- |
| wh_1465762101 | ford / focus | AT | 14 | 0.1381 | 1.0 |
| mc_19bc39f442b3 | toyota / yaris | DE | 5 | 0.1630 | 1.0 |
| mc_e928577737ed | citroen / c3 | BE | 12 | 0.1515 | 1.0 |
| mc_c14831a42c02 | hyundai / tucson | FR | 7 | 0.1598 | 1.0 |
| mc_b5cceaaba277 | volkswagen / passat variant | AT | 6 | 0.2473 | 1.0 |
| mc_11e3d02520ec | porsche / cayenne | DE | 7 | 0.1423 | 1.0 |

The 25 successful cases span four seller countries: DE: 10; IT: 9; ES: 3; AT: 3. They cover eight families: fiat / 500: 9; ford / focus: 8; volkswagen / tiguan: 2; toyota / yaris: 2; hyundai / i30: 1; volvo / xc40: 1; peugeot / 208: 1; porsche / 992: 1.

The five original representative cases are not representative of all 100: the selection rule prioritized near-median deviations and then cases with more comparables, and all five pass evidence gates while only 25/100 do. The five span four countries and four families; Ford Focus appears twice.

All M3 price summaries compare recorded asking values within the candidate seller-country pool. Currency provenance/conversion is unresolved; no conversion was attempted. These values do not support cross-market comparisons or overpricing/underpricing conclusions.

## Findings and limits

- The configurations flag largely different listings. Listing-level Jaccard is 2.73%, 4.05%, and 9.04% at 0.5%, 1%, and 2%; at 2%, about 16.5% of either configuration’s flagged listings are shared.
- Price adds information about joint price/specification patterns and materially changes ranking. Price-aware-only cases are newer/lower-mileage/higher-horsepower in the medians; specification-only-exclusive flags skew older/higher-mileage.
- The price-aware-only examples include both an extreme recorded-price Huracán and a low-power Graf Carello; those are unusual feature-price combinations, not judgments about listing correctness.
- M3 had sufficient evidence for 25/100 sampled candidates; the five original representatives overstate evidence availability by design.
- No reviewed labels exist. This analysis does not establish accuracy, precision, recall, probabilities, fraud detection, or validated overpricing detection. Development-only data, proxy groups, and unresolved currency provenance limit interpretation.
