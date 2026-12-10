# CareWise Report Improvement Audit

Read-only inspection of the current repository, saved experiment outputs, notebooks, tests, and `report_assets`. No experiment, training run, or test suite was run. The M1 error summaries below are post-hoc aggregation of saved out-of-fold prediction rows; the model was not refit. This audit is not a revision of the academic report.

## 1. M1 diagnostic figure provenance

### Finding

The two PNG assets are the direct exports of the recorded execution of `notebooks/modules/01_price_estimation.ipynb`, cell “Actual versus predicted and residual diagnostics” (code cell index 20, execution count 21). The notebook embeds three PNG outputs from that cell. The first embedded PNG is byte-for-byte identical to `reports/figures/module_01/actual_vs_predicted.png`; the second is byte-for-byte identical to `reports/figures/module_01/residual_analysis.png`. Their packaged copies are `report_assets/figures/m1_actual_vs_predicted_existing.png` and `report_assets/figures/m1_residual_analysis_existing.png`.

The exact figure-generation code defines the actual-vs-predicted plot and both residual panels; it defines residual as `actual_eur_viz - pred_eur_viz`. The notebook identifies the evaluation as a reproducibly sampled subset of the **historical held-out test split**, not a development fold and not the full test evaluation. Cell 12 reconstructs the grouped 70/15/15 split with seed 42, checks group disjointness, removes 83 verified feed-error rows, and records filtered test size 300,663. Cell 18 then takes `test_filt.sample(n=min(500, len(test_filt)), random_state=2026)`, scores the loaded saved model, and records `n=500`, MAE €3,559, RMSE €10,443, and sample interval coverage 89.80%. Cell 20 exports the images.

### Exact evidence and what remains unbound

- Notebook instructions, split reconstruction and output: `notebooks/modules/01_price_estimation.ipynb`, particularly cells 0, 12, 14, 17, 18, and 20. The notebook states that the historical test informed model/ablation comparisons, so it is exploratory, not an untouched final evaluation.
- Exported plots: `reports/figures/module_01/actual_vs_predicted.png` and `reports/figures/module_01/residual_analysis.png`.
- Model loaded by the notebook: `models/hgbr_primary.joblib`.
- Full saved historical comparison: `results/tables/module1_model_comparison.csv`; split counts: `results/metrics/module1_summary.json`.

The **partition and evaluation stage are established** by the executed notebook code and outputs. The image bytes in the notebook exactly match the exported files. However, neither image nor the notebook output records a historical experiment ID, execution timestamp, Git commit, or source dataset SHA-256 for that notebook execution. The notebook uses `data/processed/d2_cleaned.parquet`, but its outputs do not cryptographically bind the saved figure to the dataset bytes currently at that path. It also does not save the exact 500 sampled row IDs or prediction vector as a separate artifact. Therefore it is safe to label the figures “historical held-out test visualization sample (n=500; sample seed 2026; split seed 42)” and unsafe to assign an invented run ID or assert that this was a current-branch rerun.

The notebook embeds a 500-row diagnostic summary: MAE €3,559, RMSE €10,443, coverage 89.80%. These are **visualization-subset diagnostics**. Do not substitute them for the full historical test metrics.

## 2. M1 error analysis

### Saved predictions and linkage

The completed Stage 2B rowwise HistGBR run is `module1-stage2b-dev-groupcv-seed42-20261208T134801Z`. Its `run_status.json` is completed; `metrics.json` and `predictions.parquet` are present. The predictions file has 1,191,679 rows and fields `candidate`, `fold`, `source_row_index`, `group_id`, `y_true_log`, `y_pred_log`, `y_true_eur`, and `y_pred_eur`.

`src/evaluation/module1_stage2b_runner.py` loads and normalizes the source at lines 164–165, stores `validation_frame.index` into `source_row_index` at lines 702–706, and writes the predictions parquet at line 801. `src/data/clean_and_normalize.py` begins `clean_and_normalize` with `out = df.copy()` at line 384, retaining the source index. I verified that the current `data/processed/d2_cleaned.parquet` SHA-256 is `fac022d61b508c01967ae4661c7030516ea9f05e560eccce1329166f672e5e3f`, matching the Stage 2B manifest; all 1,191,679 OOF source indexes were unique, in range, and mapped to a source row. This makes retrospective feature/category joins possible for this exact saved run.

The following aggregation uses only the **production rowwise target-encoder candidate's pooled OOF predictions** and the target already stored in that artifact. Actual advertised prices define retrospective bands. Residual is actual minus predicted. This is development cross-validation analysis, not independent test performance.

### OOF error by actual advertised-price band

Source: `reports/experiments/module1-stage2b-dev-groupcv-seed42-20261208T134801Z/predictions.parquet` (`production_rowwise_target_encoder`). Counts sum to 1,191,679.

| Actual advertised-price band | n | MAE (€) | RMSE (€) | Median absolute error (€) | P95 absolute error (€) | Mean residual, actual − predicted (€) |
|---|---:|---:|---:|---:|---:|---:|
| < €10,000 | 104,083 | 1,542.53 | 2,788.44 | 975.49 | 4,812.85 | −1,041.72 |
| €10,000–<€20,000 | 376,182 | 1,662.81 | 2,468.85 | 1,228.88 | 4,479.33 | −359.00 |
| €20,000–<€35,000 | 403,813 | 2,562.15 | 3,553.44 | 1,959.40 | 6,888.31 | 6.14 |
| €35,000–<€60,000 | 217,086 | 4,547.58 | 6,391.75 | 3,463.41 | 12,346.02 | 1,008.26 |
| €60,000–<€100,000 | 63,001 | 8,862.63 | 12,948.39 | 6,457.53 | 25,128.02 | 3,302.38 |
| ≥ €100,000 | 27,514 | 45,321.04 | 220,804.74 | 18,110.16 | 120,236.87 | 22,086.51 |

These figures show increasing absolute error in higher actual-price bands and average underprediction in the upper bands (positive residual). They are retrospective because actual price defines each band; they cannot be used as a prediction-time segment rule. The ≥€100,000 band contains 2.31% of OOF rows and has a particularly large RMSE.

### MAE versus RMSE and the error tail

For the same rowwise OOF run, pooled MAE is €3,871.20 and RMSE is €33,894.82 (RMSE/MAE = 8.76). The first is the mean absolute error; the second squares errors before averaging and is consequently much more affected by rare large residuals. In the saved OOF rows, the largest 0.1% of absolute errors (1,192 rows) contribute 95.53% of total squared error; the largest 1% contribute 98.15%. The maximum absolute residual is about €11.63 million. Thus RMSE is dominated by a very small extreme tail rather than representing a typical error.

The most extreme row is `source_row_index=607725`: source fields record make `PORSCHE`, model `911`, actual advertised price €11,765,067; the OOF prediction is approximately €132,717. This is an observed artifact row, **not a confirmed data error**. It needs listing/currency/source verification before any interpretation. The repository itself notes that currency/provenance is not fully established and M1 predicts advertised asking prices, not completed transactions.

Evaluation roles must remain separate:

| Evidence | Experiment/evaluation role | n | MAE (€) | RMSE (€) | Qualification |
|---|---|---:|---:|---:|---|
| Saved HistGBR comparison, `results/tables/module1_model_comparison.csv` | Historical grouped train/calibration/test evaluation | 300,663 filtered test rows | 3,684.93 | 20,997.15 | Historical test informed comparisons/ablations; not untouched. |
| Rowwise HistGBR OOF, `module1-stage2b-dev-groupcv-seed42-20261208T134801Z/metrics.json` | Five-fold grouped development CV | 1,191,679 OOF rows | 3,871.20 | Frozen development population; no final test. |
| Group-aware HistGBR OOF, `module1-stage2b-dev-groupcv-seed42-groupaware-20261208T135643Z/metrics.json` | Five-fold grouped development CV | 1,191,679 OOF rows | 3,878.39 | Same development protocol; separate candidate. |
| RandomForest OOF, `module1-stage2b-dev-groupcv-seed42-randomforest-20261208T141519Z/metrics.json` | Five-fold grouped development CV | 1,191,679 OOF rows | 6,022.76 | Same development protocol; separate candidate. |

Historical versus OOF values are not direct like-for-like results: they come from different evaluation populations/protocols. Stage 2B metrics contain no conformal coverage.

### Vehicle-category analysis

Category-level summaries can be computed from these OOF rows because `source_row_index` maps to the original D2 rows. In a read-only descriptive aggregation using the source's raw `make` labels and requiring at least 5,000 rows per label, `Porsche` (n=13,857) has MAE €12,936 and RMSE €28,433; `Mercedes-Benz` (n=132,504) has MAE €5,405 and RMSE €21,760. These are not normalized/canonical makes: spelling and aliases can split a real category, and the largest observations can dominate RMSE. Do not use these numbers as a fairness comparison or claim that the model is systematically worse for a canonical make without canonicalized grouping, adequate-support rules, and an outlier/data-quality audit.

### Supported report additions

- Add the price-band error table above, labeled “post-hoc pooled OOF development diagnostic, rowwise HistGBR, actual-price bands.”
- A figure of MAE/median absolute error and RMSE by actual price band is supported by these saved rows. Show MAE and RMSE separately (or with a clear scale); do not combine historical test and OOF data.
- A residual-tail visualization is supported by the OOF predictions, but use a log or otherwise explicitly labeled axis so the extreme tail does not obscure central errors. Explain the sensitivity to high-price observations.
- A category-error table is technically supportable through the row-index join, but should wait for normalized categories and verified high-error records; the raw-label examples above are audit diagnostics only.

No new training experiment is needed to make the descriptive OOF table. An untouched external/future evaluation, robust outlier disposition, or a new feature-importance analysis would require separate evidence collection and must not be retrofitted into the current results.

## 3. M2 representative association rules

### Source and population

Use the final retained **global price-rule** output `reports/experiments/module2-market-patterns-dev-v2-20261208T155000Z/tables/module2_global_rules_price.csv`. It contains 101 retained global price rules, with columns for antecedent/consequent, support, confidence, lift, support count, distinct listing groups, and transactions in scope. The run's metadata and preparation audit are `reports/experiments/module2-market-patterns-dev-v2-20261208T155000Z/run_metadata.json` and `preparation_audit.json`; the global scope has 975,463 frozen transactions. Do not mix these rules with within-brand CSVs, global non-price rules, or UI display-capped examples.

Four retained rules suitable for an illustrative report table are:

| Antecedent | Consequent | Support | Confidence | Lift | Support count |
|---|---|---:|---:|---:|---:|
| `transmission_std=manual` | `price_band=10k-20k` | 0.173370 (17.3370%) | 0.554766 (55.4766%) | 1.7497 | 169,116 |
| `age_band=8+` AND `power_band=<=100` AND `transmission_std=manual` | `price_band=<10k` | 0.024553 (2.4553%) | 0.833310 (83.3310%) | 9.0911 | 23,951 |
| `age_band=0-1` AND `power_band=201-300` AND `transmission_std=automatic` | `price_band=35k-60k` | 0.030956 (3.0956%) | 0.667802 (66.7802%) | 3.6950 | 30,196 |
| `age_band=4-5` AND `fuel_std=petrol` AND `transmission_std=manual` | `price_band=10k-20k` | 0.027302 (2.7302%) | 0.777168 (77.7168%) | 2.4511 | 26,632 |

For example, the second rule says that, within this mined transaction population, 83.33% of transactions matching its recorded antecedent also contain the `<€10k` price-band item; the joint itemset occurs in 2.46% of all transactions. Its lift (9.09) compares that observed confidence with the baseline frequency of the consequent. These are descriptive co-occurrence statistics in an advertised-listing population. They neither establish that those vehicle attributes cause price nor predict an individual vehicle's price.

**Recommended table:** include the four columns above, captioned “Representative retained global FP-Growth price association rules from the final frozen development transaction population; support, confidence, and lift are descriptive and non-causal.” Keep within-brand results in a separately labeled table if used.

## 4. M3–M6 functional evidence

### Automated test coverage exists; pass status is unverified here

The following test files define behavior-level tests, but test definitions are not proof of passing execution. I did not run tests in this audit. No dated JUnit/pytest log or test-run report for these M3–M6 tests was located. `.pytest_cache/v/cache/lastfailed` currently contains entries for `tests/test_market_patterns_service.py::test_saved_global_rule_matches_real_vehicle` and `tests/test_pdf_report_service.py`; the cache has no reliable run timestamp and is not used here to claim current failures or pass counts.

| Module | Existing test coverage (test definitions) | Test-data/coverage qualification |
|---|---|---|
| M3 similarity retrieval | `tests/test_similarity_engine.py` (e.g., `test_no_price_estimate_with_fewer_than_five_verified_neighbors`, `test_own_group_is_excluded_from_both_result_sets`, `test_deterministic_verified_and_exploratory_order`); integration shape in `tests/test_carwise_service.py` | Similarity unit tests build small synthetic pools. `test_carwise_service.py` monkeypatches the model loader, parquet read, and finder; it is not a full production-data run. |
| M4 conditional scenarios | `tests/test_depreciation_forecasting_service.py` (`test_forecasts_project_age_and_mileage_and_report_assumptions`, `test_forecasts_mark_age_and_mileage_extrapolation_as_unsupported`, input-validation tests) | Uses fake builder/model and a generated reference DataFrame; verifies service logic, not the deployed model's predictive accuracy. |
| M5 deal intelligence | `tests/test_deal_intelligence_service.py` (`test_conflicting_module_signals_return_insufficient_with_reason`, `test_future_projection_is_separate_and_cannot_change_current_deal_verdict`, evidence eligibility and boundary tests) | Tests synthetic analysis objects and rule outcomes; no deal outcomes/transactions are observed. |
| M6 negotiation | `tests/test_negotiation_session_manager.py`, `tests/test_negotiation_intelligence_service.py`, `tests/test_negotiation_explanation_service.py`; e.g., `test_complete_offer_sequence_has_correct_typed_references_movements_and_order`, `test_closed_session_rejects_offers_and_constraint_updates`, explanation limitation tests | Tests constructed state/offers and synthetic evidence. No seller acceptance, realized savings, or market negotiation data. |
| UI integration for modules | `tests/test_streamlit_live_pages.py::test_all_live_analysis_pages_render_without_mock_data` and module-specific page tests | Uses monkeypatched/fake Streamlit components and services; it is not evidence that the application was launched successfully in a real runtime. |

### Captured notebook executions are examples, not test-suite results

The module notebooks contain execution counts and saved cell outputs. They show recorded functional calls, but their execution date/commit is not identified in the notebook metadata and their input roles vary:

- **M3:** `notebooks/modules/03_similar_vehicle_analysis.ipynb` loads `data/processed/similarity_pool.parquet`, selects a deterministic Volkswagen Golf query from the data, and calls `SimilarListingFinder`. Captured output reports “moderate evidence,” 34 verified candidates and 174 exploratory candidates (with a 20-row display limit). This is a genuine saved service example from the listing pool; it does not validate relevance because there are no relevance labels. The separate `reports/experiments/module3-dev-retrieval-20261208T161500Z/summary.json` and `query_diagnostics.csv` are sampled retrieval diagnostics, not user studies.
- **M4:** `notebooks/modules/04_depreciation_forecasting.ipynb` records calls to `DepreciationForecastingService` with the saved HistGBR bundle and processed similarity pool. The Volkswagen Golf inputs and annual-mileage values (8,000/15,000/25,000 km) are hypothetical. The notebook records uncertainty as `None`; it documents conditional cross-sectional advertised-price scenarios, not observed depreciation or future-prediction validation.
- **M5:** `notebooks/modules/05_deal_intelligence.ipynb` records a `CarWiseService`/deal-service example for a hypothetical Volkswagen Golf (2022, 23,900 km, ask €27,000), plus a controlled asking-price sweep over a fixed analysis snapshot. This demonstrates rule evaluation and evidence separation, not deal outcomes.
- **M6:** `notebooks/modules/06_negotiation_intelligence.ipynb` records session-manager/intelligence/explanation calls and event history. The five buyer/seller events are explicitly constructed as percentages of the scenario asking price; a budget is then changed. This tests/illustrates sequence and state behavior in one scenario, not seller response or negotiation effectiveness.

Source pages/services: `src/similarity/finder.py`; `src/services/depreciation_forecasting_service.py`; `src/services/deal_intelligence_service.py`; `src/services/negotiation_session_manager.py`; `src/services/negotiation_intelligence_service.py`; `src/services/negotiation_explanation_service.py`; application pages `app/pages/similar_vehicles.py`, `depreciation_forecast.py`, `deal_intelligence.py`, and `negotiation.py`.

## Missing evidence and limitations

1. No historical M1 experiment ID, execution date, commit, or input dataset SHA is embedded alongside the historical test diagnostic images. The notebook code and byte-identical saved outputs establish the test-subset methodology and their export source, but not an immutable run manifest.
2. The historical diagnostic sample's 500 prediction rows/IDs are not saved as a standalone table. Its summary metrics are saved in notebook output, but exact row-level errors cannot be recovered from that summary alone.
3. Stage 2B OOF predictions are available for descriptive error analysis, but the target's actual-price bands and post-hoc category groupings are not untouched evaluation. Extremely high values dominate RMSE and require record/currency review before substantive outlier claims.
4. OOF prediction artifacts contain target/prediction and source index, not vehicle features. Feature-level analysis requires joining the manifest-matched D2 source by the preserved row index; the exact join was verified here. Raw category spellings can split aliases.
5. M2 rules are descriptive, and the four examples are a selected subset of 101 retained global price rules. They do not establish causal price effects or individualized forecasts.
6. Tests exist for M3–M6, but this audit does not have a trustworthy current test execution log. Notebook execution outputs are not substitutes for automated suite results.
7. M3 has no relevance labels. M4 has no longitudinal vehicle-level price target and returns no uncertainty interval. M5/M6 have no observed deal/seller outcomes.

## What can be added now vs. what needs new evidence

**Supported now from existing artifacts:**

- Label the M1 plots as an executed notebook's historical held-out visualization subset (n=500; test partition; seed-42 split; sample seed 2026), with the caveat that the outputs lack a historical run ID and source hash.
- Report the price-band OOF error table and a clearly labeled OOF error-tail visualization, keeping them separate from historical test values and from the 20261207 post-selection resplit.
- Add the four-rule global M2 table with metric definitions and non-causal language.
- Describe M3–M6 service/test design and captured examples as functional implementation evidence, not evaluated user/business effectiveness. Cite test files as coverage definitions and say pass status has not been verified from a current run record.

**Requires further evidence before stronger claims:**

- To claim current automated test success, execute the relevant focused tests and archive the command, environment, date, and complete result log/JUnit report.
- To interpret high-error listings/categories, audit extreme records against source listings and confirm currency/unit/data validity; canonicalize make/model categories and document minimum-support policy.
- To claim independent M1 generalization, define and preserve an untouched group-disjoint or future-snapshot test set before selection. The current historical test and post-selection sensitivity do not provide that evidence.
- To report a validated feature-importance analysis, generate it with a documented protocol and save its data/output; no such current artifact was found.
- To evaluate M3 relevance or M4 future depreciation, collect labeled retrieval relevance or timestamped vehicle-level price histories, respectively. M5/M6 outcome claims require observed deal/seller-response data.
