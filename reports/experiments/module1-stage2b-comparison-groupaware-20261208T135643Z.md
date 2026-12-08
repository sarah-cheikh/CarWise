# Stage 2B baseline vs group-aware comparison

- Baseline run: `module1-stage2b-dev-groupcv-seed42-20261208T134801Z` (completed)
- Candidate run: `module1-stage2b-dev-groupcv-seed42-groupaware-20261208T135643Z` (completed)
- Matched OOF rows: 1,191,679; all row IDs, fold IDs, and targets match exactly.
- Frozen v2 fold digest: `42c95b558dd0a0a5dd8b9808c607efb382ebb4747ae0c22eb71cf444ef5df2df`

## Candidate configurations

Both runs used the same 9 input features, fold-local `CarWiseFeatureBuilder` settings, low-cardinality `OrdinalEncoder`, and HistGradientBoosting configuration. Only the make/model target encoder differed. The baseline used scikit-learn `TargetEncoder` with continuous target, `smooth="auto"`, inner `cv=5`, and seed 42. The candidate used `GroupAwareTargetEncoder` with 5 group-disjoint inner folds, seed 42, grouping by `normalized_listing_group_id`, and final mapping fit only on the outer-training fold. Both used HGBR `max_iter=300`, `max_leaf_nodes=127`, `min_samples_leaf=30`, `learning_rate=0.08`, and `random_state=42`. Full run-specific configuration is recorded in each run manifest.

## Pooled out-of-fold metrics

| Metric | Baseline | Group-aware | Candidate − baseline | Change |
|---|---:|---:|---:|---:|
| EUR MAE | 3871.202999 | 3878.387942 | +7.184943 | +0.19% |
| EUR RMSE | 33894.815014 | 33359.747489 | -535.067524 | -1.58% |
| Log MAE | 0.111460 | 0.111781 | +0.000321 | +0.29% |
| Log RMSE | 0.163654 | 0.164069 | +0.000416 | +0.25% |
| Log R² | 0.939608 | 0.939301 | -0.000307 | — |

For EUR MAE/RMSE, negative changes indicate lower error. For log R², a positive change is better.

## Per-fold metrics

| Fold | Rows | EUR MAE baseline | Candidate | Δ EUR MAE | EUR RMSE baseline | Candidate | Δ EUR RMSE | Δ log MAE | Δ log RMSE | Δ log R² |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 238,336 | €3,796.95 | €3,779.85 | €-17.10 | €25,584.12 | €25,239.57 | €-344.55 | -0.000411 | -0.000204 | +0.000150 |
| 1 | 238,335 | €3,823.44 | €3,817.05 | €-6.39 | €27,166.99 | €27,696.30 | €+529.31 | +0.000266 | +0.000298 | -0.000220 |
| 2 | 238,336 | €3,911.63 | €3,928.64 | €+17.01 | €36,906.77 | €35,486.22 | €-1,420.55 | +0.000431 | +0.000436 | -0.000320 |
| 3 | 238,336 | €3,988.60 | €3,987.26 | €-1.34 | €40,057.57 | €38,853.06 | €-1,204.51 | +0.000350 | +0.000399 | -0.000297 |
| 4 | 238,336 | €3,835.39 | €3,879.14 | €+43.75 | €37,215.32 | €37,301.60 | €+86.28 | +0.000969 | +0.001151 | -0.000854 |

## Supported subgroup comparisons

All reportable cells from the requested dimensions are shown. Δ columns are candidate minus baseline. Low-support cells remain marked insufficient in the run metrics and are not compared as performance estimates.

| Dimension | Segment | Rows | Groups | Baseline MAE | Candidate MAE | Δ MAE | Δ MAE % | Baseline RMSE | Candidate RMSE | Δ RMSE | Δ log MAE | Δ log RMSE | Δ log R² |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| actual_price_range | 10k-20k | 376,182 | 310,636 | €1,662.81 | €1,667.44 | €+4.63 | +0.3% | €2,468.85 | €2,478.01 | €+9.16 | +0.00028 | +0.00034 | -0.00276 |
| actual_price_range | 20k-35k | 403,813 | 324,570 | €2,562.15 | €2,570.20 | €+8.05 | +0.3% | €3,553.44 | €3,565.21 | €+11.77 | +0.00027 | +0.00033 | -0.00356 |
| actual_price_range | 35k-60k | 217,086 | 175,549 | €4,547.58 | €4,547.13 | €-0.45 | -0.0% | €6,391.75 | €6,411.35 | €+19.60 | +0.00009 | +0.00028 | -0.00359 |
| actual_price_range | 60k-100k | 63,001 | 52,110 | €8,862.63 | €8,927.30 | €+64.67 | +0.7% | €12,948.39 | €12,955.41 | €+7.03 | +0.00090 | +0.00094 | -0.01828 |
| actual_price_range | <10k | 104,083 | 89,413 | €1,542.53 | €1,551.14 | €+8.61 | +0.6% | €2,788.44 | €2,833.99 | €+45.55 | +0.00085 | +0.00090 | -0.00765 |
| actual_price_range | >=100k | 27,514 | 23,185 | €45,321.04 | €45,273.60 | €-47.44 | -0.1% | €220,804.74 | €217,234.69 | €-3,570.04 | +0.00005 | -0.00005 | +0.00014 |
| country | AT | 101,660 | 73,671 | €3,625.64 | €3,629.79 | €+4.15 | +0.1% | €11,245.54 | €11,309.15 | €+63.61 | +0.00020 | +0.00028 | -0.00024 |
| country | BE | 53,157 | 47,696 | €3,295.56 | €3,303.92 | €+8.36 | +0.3% | €12,073.29 | €12,057.27 | €-16.02 | +0.00024 | +0.00031 | -0.00023 |
| country | CH | 45,995 | 43,381 | €6,768.46 | €6,775.29 | €+6.83 | +0.1% | €57,914.22 | €58,087.55 | €+173.33 | +0.00014 | +0.00032 | -0.00033 |
| country | DE | 561,213 | 462,709 | €3,664.65 | €3,670.23 | €+5.57 | +0.2% | €31,660.00 | €30,570.98 | €-1,089.01 | +0.00032 | +0.00041 | -0.00032 |
| country | DK | 949 | 949 | €8,386.10 | €8,543.02 | €+156.92 | +1.9% | €49,472.14 | €49,106.43 | €-365.71 | +0.00025 | -0.00097 | +0.00032 |
| country | ES | 59,324 | 40,710 | €4,040.59 | €4,061.19 | €+20.60 | +0.5% | €67,164.20 | €66,320.38 | €-843.82 | +0.00051 | +0.00036 | -0.00031 |
| country | FR | 39,209 | 35,006 | €5,439.57 | €5,474.92 | €+35.35 | +0.6% | €48,667.13 | €49,332.50 | €+665.37 | +0.00067 | +0.00137 | -0.00090 |
| country | IT | 145,668 | 128,093 | €3,200.61 | €3,200.05 | €-0.56 | -0.0% | €35,192.30 | €35,204.39 | €+12.09 | +0.00005 | -0.00006 | +0.00005 |
| country | NL | 181,977 | 148,795 | €3,878.64 | €3,889.41 | €+10.77 | +0.3% | €13,640.68 | €13,298.98 | €-341.70 | +0.00056 | +0.00077 | -0.00059 |
| mileage | 100k-150k | 175,955 | 149,304 | €2,339.43 | €2,344.09 | €+4.65 | +0.2% | €5,113.39 | €5,114.93 | €+1.54 | +0.00034 | +0.00041 | -0.00049 |
| mileage | 101-10k | 145,621 | 115,097 | €7,856.96 | €7,881.77 | €+24.82 | +0.3% | €69,611.27 | €69,030.93 | €-580.34 | +0.00048 | +0.00081 | -0.00065 |
| mileage | 10k-30k | 192,450 | 162,699 | €4,342.10 | €4,354.75 | €+12.65 | +0.3% | €18,886.14 | €18,748.67 | €-137.47 | +0.00016 | +0.00027 | -0.00022 |
| mileage | 150k-200k | 73,174 | 64,439 | €2,270.70 | €2,271.72 | €+1.03 | +0.0% | €3,977.66 | €3,983.90 | €+6.24 | +0.00010 | +0.00033 | -0.00045 |
| mileage | 200k-300k | 29,237 | 25,994 | €2,341.37 | €2,344.27 | €+2.90 | +0.1% | €4,247.27 | €4,264.49 | €+17.22 | +0.00068 | +0.00068 | -0.00106 |
| mileage | 30k-60k | 202,781 | 171,409 | €3,172.26 | €3,183.27 | €+11.01 | +0.3% | €7,535.61 | €7,582.47 | €+46.86 | +0.00034 | +0.00037 | -0.00034 |
| mileage | 60k-100k | 244,028 | 205,172 | €2,613.83 | €2,618.07 | €+4.24 | +0.2% | €5,139.44 | €5,128.36 | €-11.08 | +0.00032 | +0.00034 | -0.00035 |
| mileage | <=100 | 121,478 | 74,722 | €5,266.19 | €5,251.66 | €-14.53 | -0.3% | €59,437.09 | €57,277.33 | €-2,159.77 | +0.00038 | +0.00050 | -0.00054 |
| mileage | >300k | 4,610 | 4,282 | €4,240.22 | €4,289.36 | €+49.13 | +1.2% | €19,317.96 | €19,415.76 | €+97.80 | +0.00165 | +0.00013 | -0.00021 |
| mileage | __MISSING__ | 2,345 | 2,345 | €19,964.14 | €19,881.68 | €-82.47 | -0.4% | €244,047.11 | €244,314.73 | €+267.62 | -0.00137 | -0.00005 | +0.00009 |
| missing_primary_feature | all_present | 695,217 | 601,181 | €3,446.30 | €3,455.53 | €+9.23 | +0.3% | €30,875.22 | €30,373.13 | €-502.10 | +0.00029 | +0.00032 | -0.00023 |
| missing_primary_feature | one_or_more_missing | 496,462 | 451,851 | €4,466.21 | €4,470.54 | €+4.33 | +0.1% | €37,719.17 | €37,140.58 | €-578.60 | +0.00037 | +0.00055 | -0.00042 |
| vehicle_age | 0-1 | 341,212 | 253,045 | €4,663.00 | €4,678.63 | €+15.62 | +0.3% | €25,995.01 | €26,098.86 | €+103.86 | +0.00041 | +0.00059 | -0.00059 |
| vehicle_age | 2-3 | 251,141 | 211,172 | €4,250.44 | €4,259.86 | €+9.42 | +0.2% | €37,573.40 | €36,938.57 | €-634.83 | +0.00017 | +0.00017 | -0.00016 |
| vehicle_age | 4-5 | 225,408 | 189,466 | €3,508.06 | €3,515.74 | €+7.69 | +0.2% | €33,040.37 | €32,934.29 | €-106.08 | +0.00020 | +0.00041 | -0.00045 |
| vehicle_age | 6-7 | 166,002 | 141,282 | €3,243.60 | €3,229.89 | €-13.71 | -0.4% | €47,452.77 | €45,774.86 | €-1,677.91 | +0.00039 | +0.00050 | -0.00056 |
| vehicle_age | 8+ | 207,916 | 180,498 | €3,008.49 | €3,015.26 | €+6.77 | +0.2% | €28,092.17 | €27,634.29 | €-457.88 | +0.00044 | +0.00042 | -0.00045 |

### Make/model highlights

384 make/model cells met the support threshold in both runs. Most increased MAE:

| Segment | Rows | Baseline MAE | Candidate MAE | Δ MAE | Δ % |
|---|---:|---:|---:|---:|---:|
| audi / q7 | 1,268 | €6,398.21 | €6,768.62 | €+370.42 | +5.8% |
| renault / kangoo | 2,230 | €2,530.24 | €2,896.94 | €+366.69 | +14.5% |
| mercedes-benz / amg gt | 1,163 | €24,384.07 | €24,747.62 | €+363.54 | +1.5% |
| peugeot / Missing | 1,136 | €3,394.99 | €3,684.34 | €+289.36 | +8.5% |
| mercedes-benz / rare_model | 2,220 | €22,428.09 | €22,693.11 | €+265.02 | +1.2% |
| jeep / grand cherokee | 826 | €6,343.74 | €6,608.39 | €+264.64 | +4.2% |
| audi / sq5 | 912 | €5,174.62 | €5,408.27 | €+233.65 | +4.5% |
| bmw / i5 | 775 | €5,742.30 | €5,952.78 | €+210.48 | +3.7% |
| alfa romeo / giulia | 783 | €7,032.25 | €7,235.23 | €+202.98 | +2.9% |
| bmw / ix | 822 | €6,826.88 | €7,018.64 | €+191.77 | +2.8% |

Largest reductions in MAE:

| Segment | Rows | Baseline MAE | Candidate MAE | Δ MAE | Δ % |
|---|---:|---:|---:|---:|---:|
| lamborghini / urus | 718 | €33,481.37 | €32,564.83 | €-916.53 | -2.7% |
| mercedes-benz / g 63 amg | 1,110 | €26,571.43 | €26,223.64 | €-347.79 | -1.3% |
| mercedes-benz / e 53 amg | 624 | €8,521.68 | €8,232.73 | €-288.95 | -3.4% |
| volvo / ex30 | 772 | €4,701.90 | €4,413.61 | €-288.29 | -6.1% |
| maserati / levante | 762 | €6,299.52 | €6,072.55 | €-226.97 | -3.6% |
| porsche / 992 | 1,943 | €21,354.11 | €21,133.32 | €-220.80 | -1.0% |
| porsche / 911 | 1,037 | €34,500.06 | €34,286.67 | €-213.39 | -0.6% |
| bmw / 120 | 2,602 | €3,922.51 | €3,716.73 | €-205.77 | -5.2% |
| bmw / x4 | 1,504 | €4,293.58 | €4,098.52 | €-195.06 | -4.5% |
| honda / cr-v | 720 | €3,655.65 | €3,464.60 | €-191.05 | -5.2% |

## Runtime and status

- Baseline wall time through evaluation: 310.5s (5.17 min); GroupAwareTargetEncoder: 402.0s (6.70 min), about 1.29× baseline. Serialization time is excluded.
- Peak memory was not measurable from the host process monitor.
- Both runs completed all five folds. Candidate predictions contain one OOF prediction for each of the 1,191,679 eligible rows.

## Interpretation and limitations

The candidate changes only the high-cardinality target encoder. The comparison is paired by source row ID and uses the same fold IDs and targets. These are development-only results on the frozen snapshot, not an untouched final-test or future-market estimate. EUR provenance is an upstream dataset assumption. No conformal interval coverage is evaluated. Subgroup cells below the stated support threshold are descriptive counts only.
