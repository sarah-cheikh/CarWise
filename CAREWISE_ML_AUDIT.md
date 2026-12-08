# CarWise Stage 1 ML Technical Audit

**Audit date:** 2026-12-08
**Repository state inspected:** branch `dev`, HEAD `7edde34` (`feat: add PDF reports and vehicle image retrieval`). The working tree was clean before this report was created.
**Scope:** Read-only review of source, saved data/artifacts, documentation, tests, and the six canonical module notebooks. Notebooks were parsed and validated but not executed. No model was trained, no test suite was run, and no dependency was installed. This file is the only intended repository change.

## I. Executive assessment

CarWise has a reasonably well-separated **advertised-listing price estimate and evidence workflow**, not a transaction-price valuation system. Module 1 uses a fitted HistGradientBoostingRegressor pipeline with a grouped train/calibration/test split and split conformal intervals. Its feature builder excludes target, listing identifiers, timestamps, seller platform, prior ask and price-evaluation fields; fitting and imputation statistics are learned from training rows. Modules 2–3 provide descriptive association patterns and comparable listings. Module 4 is more accurately described as a cross-sectional, conditional future-price scenario projection. Modules 5–6 are deterministic decision and negotiation logic over those outputs, not additional learned models.

The strongest safeguards are the explicit target/leakage exclusions, exact-key group isolation, calibration data kept separate from model fitting, clear caveats about asking prices and marginal coverage, and verified/exploratory separation in comparable evidence. The implementation and notebooks generally state their limitations honestly.

The main constraints on claims are material:

1. **No transaction or vehicle-level depreciation outcome is present.** The target is listing asking price. The project does not establish successful sale price, physical condition, or repeated observations of the same car.
2. **Module 1's headline historical test partition was reused** for candidate comparisons and ablations. The seed `20261207` frozen-configuration resplit is useful sensitivity evidence, but the dataset and model selection history mean it is neither external nor pristine validation.
3. **Marginal interval coverage hides serious subgroup failures.** Historical marginal coverage is near 90%, while high-mileage and expensive vehicle segments are far below target. The resplit shows the same high-mileage issue.
4. **Listing-group IDs are conservative exact-tuple split guards, not verified car identity.** Reposts with changed prices/mileage can cross partitions; distinct fleet cars with identical key fields can be merged for split isolation.
5. **Fresh Module 2 mining is unavailable in the inspected Python environment** because `mlxtend` is not installed. Saved outputs and source can be audited, but the mining pipeline was not rerun.

**Overall judgment:** Keep the current architecture for a clearly labeled prototype. Improve evaluation and data lineage before presenting the reported metrics as production readiness. Do not describe Module 4 as measured individual depreciation, Module 5 as a causal deal judgment, or Module 6 as an ML negotiation recommender.

## II. Repository and architecture inventory

### Canonical notebooks reviewed

All six `notebooks/modules/` notebooks were inspected cell by cell for headings, executable code, recorded outputs, evaluation scope, and limitations. `nbformat` validation passed for each. The two data-preparation notebooks are `notebooks/data_preparation/01_dataset_audit.ipynb` and `02_cleaning_and_preprocessing.ipynb`; the four older D2 notebooks and older D1 notebooks are preserved under `notebooks/archive/`.

| Module | Notebook | Cells | Main method / output reviewed |
|---|---|---:|---|
| 1 | `notebooks/modules/01_price_estimation.ipynb` | 29 | Saved artifact schema, preprocessing/split lineage, candidate model table, residual diagnostics, conformal intervals, frozen-configuration resplit and segment coverage (cells 2–28). |
| 2 | `notebooks/modules/02_market_pattern_discovery.ipynb` | 17 | Transaction construction, binning, FP-Growth configuration, saved itemsets/rules, environment reproducibility check and retrieval service demonstration (cells 2–16). |
| 3 | `notebooks/modules/03_similar_vehicle_analysis.ipynb` | 11 | Query construction, verified and exploratory retrieval, distance/evidence semantics, validation report and limitations (cells 1–10). |
| 4 | `notebooks/modules/04_depreciation_forecasting.ipynb` | 6 | Cross-sectional scenario assumptions, saved model scenarios and explicit lack of future interval/longitudinal label (cells 0–5). |
| 5 | `notebooks/modules/05_deal_intelligence.ipynb` | 11 | Current model/comparable signals, distinct future outlook, descriptive patterns, controlled scenario sweep and limitations (cells 1–10). |
| 6 | `notebooks/modules/06_negotiation_intelligence.ipynb` | 12 | Session event sequence, constraints, evidence-grounded explanation, incomplete-evidence behavior and closure (cells 1–11). |

The model-serving path is `CarWiseService.evaluate_vehicle` → Modules 1–5 results; `NegotiationSessionManager` builds Module 6 sessions over a snapshot and avoids rerunning upstream modules for each offer. `DealIntelligenceService`, negotiation services, PDF reporting, and image-link retrieval are service/rule-based features, not trained predictive models. The Streamlit app exists under `app/` and its entry point renders a static mock-data prototype; it does not call the backend model or services (`app/app.py`, `app/data/mock_data.py`).

### Evidence inspected

- Training and artifacts: `src/models/train_price_models.py`, `src/models/baselines.py`, `src/features/build_features.py`, `src/data/clean_and_normalize.py`, `src/data/splits.py`, `src/data/schema.py`, `src/evaluation/conformal.py`, `src/evaluation/metrics.py`, and `models/hgbr_primary.joblib`.
- Other modules: `src/association_rules/prepare_transactions.py`, `mine_rules.py`, `run_module2.py`; `src/similarity/finder.py`; and services under `src/services/` for Modules 1–6.
- Saved evidence: `reports/MODULE1_EXPERIMENT_LOG.md`, `reports/results/metrics/module1_resplit_sensitivity_seed_20261207.json`, `reports/results/tables/module1_resplit_sensitivity_segments_seed_20261207.csv`, Module 2 preparation/mining JSON and tables, and `reports/results/metrics/similarity_engine_validation.json`.
- Tests were inspected by name and assertion intent, not executed: `tests/test_module1_models_and_conformal.py`, `test_preprocessing_pipeline.py`, `test_module2_association_rules.py`, `test_similarity_engine.py`, and service-specific tests for market patterns, depreciation, deal intelligence and negotiation.

## III. Module-by-module audit

### Module 1 — Price estimation

**Implemented.** `src/models/train_price_models.py` trains GroupMedian, Ridge, DecisionTree, RandomForest and HistGradientBoosting candidates. The persisted production bundle contains a fitted feature builder, sklearn pipeline, conformal object and smearing factor. Direct artifact inspection identified HistGradientBoostingRegressor (`max_iter=300`, `max_leaf_nodes=127`, `min_samples_leaf=30`, `learning_rate=0.08`, `random_state=42`) with three numeric inputs (`vehicle_age`, `mileage_km`, `power_hp`), target-encoded make/model and ordinal encoded fuel/transmission/body/country. The feature builder has native missing-value handling; power and mileage validity and input transformations are shared with serving.

**Leakage and split controls.** `CarWiseFeatureBuilder` rejects `price_eur`, `log_price`, `previous_price_eur`, `price_evaluation`, IDs/group metadata, raw timestamps and other forbidden metadata. `source_site` is excluded in the primary model and appears only as an ablation. Feature encoders/imputation summaries are fit on training data. `grouped_train_cal_test_split` keeps `normalized_listing_group_id` disjoint across 70/15/15 splits; missing group IDs become independent singletons. The seller asking price is stripped from the feature mapping in `CarWiseService` and passed only to the separate decision layer.

**Observed results.** The saved historical report records filtered train/calibration/test sizes 1,402,648 / 300,241 / 300,663. HistGBR historical metrics: log MAE 0.11031, log RMSE 0.16127, log R² 0.94085, EUR median-estimate MAE €3,684.93, EUR RMSE €20,997.15, split-conformal marginal coverage 90.0413%, median interval width €10,922.66. The saved artifact has `alpha=0.10`, `n_cal=300241`, and `q_hat_log=0.2289923`. Treat these as the historical comparison results, not fresh independent validation.

The frozen-config resplit report is appropriately labeled post-selection sensitivity: group overlap 0, EUR MAE €3,750.41, EUR RMSE €19,837.81, log R² 0.9392, and empirical coverage 89.9211%. It reuses the already selected HistGBR configuration and the same dataset.

**Weakness / risk.** Segment calibration is not adequate for all groups. On the historical split, coverage is 56.13% for mileage >300k km, 72.66% for 200k–300k km, 77.29% for realized asking price ≥€100k, and 76.40% below €10k. On the resplit, >300k km coverage is 56.62% and ≥€100k coverage is 75.41%. Global marginal coverage must not be presented as a per-vehicle guarantee. Constant symmetric log residual width also does not address the observed conditional heteroscedasticity. The very large remaining ask-price tail (processed maximum €11,765,067; 99th percentile €164,900) can dominate euro-scale error metrics; the explicit 83-row feed-error rule does not establish that all extreme values are bad data or that all remaining values are correct.

The dataset split is random by exact listing tuple, not time-based. It therefore estimates performance on a similar pooled listing population, not future-market performance under price/inventory drift. Do not use the notebook’s test sample plots as new evaluation evidence: they are diagnostics from the historical held-out set.

**Verdict: KEEP with evaluation improvements.** Preserve the transparent baseline and current estimator pending proper time-based and external validation. Prioritize subgroup calibration/error reporting, source-time validation and robust error summaries. Before any changed model is promoted, select it without looking at the final holdout and recalibrate on a separate calibration set.

### Module 2 — Market pattern discovery

**Implemented.** `prepare_transactions.py` normalizes rows, excludes 83 flagged feed errors, chooses one representative for each normalized key by non-price completeness and ID tie-break, bins price/age/mileage/power and keeps missing attributes absent. It builds global and within-brand transaction sets. `mine_rules.py` applies FP-Growth and derives confidence/lift/leverage/conviction with configured support and pruning thresholds. `MarketPatternsService` matches saved rules to input vehicle attributes; its output is descriptive context, not an individual price probability. Module 5 explicitly excludes rules from the verdict decision.

**Data/evidence.** The saved audit reports 2,003,635 source rows, 1,639,534 transactions, 364,018 rows collapsed (18.1686%); global price rules include 105 retained rules and non-price rules 188. The rule transaction contains a binned asking-price item, so price-band association strength is an association among listings after the documented representative-selection pipeline, not causal evidence or temporal forecasting.

**Risk / blocker.** `mlxtend` is absent from the inspected Python environment; fresh mining and the Module 2 mining tests were not run. The notebook records this dependency check in cell 8 (zero-based cell 8; execution cell 9). Saved outputs are inspectable but reproducibility in the current environment remains unverified. A further concern to monitor is rule stability: the committed pattern tables represent mining configuration choices on this dataset and no separate time/external stability study was found.

**Verdict: KEEP as descriptive analytics.** Make saved-rule provenance (data version, run date, configuration and package version) visible, and validate pattern stability on a later data snapshot before describing patterns as enduring market behavior. Keep causal and individualized claims out of product text.

### Module 3 — Similar vehicle analysis

**Implemented.** `SimilarListingFinder` restricts candidates to normalized make/model, excludes known technical mismatches, computes weighted distance over available numeric/categorical attributes, and distinguishes complete matching technical “verified” neighbors from less complete exploratory matches. It returns evidence counts, price dispersion and eligibility flags. Input seller price is not used to retrieve neighbors. Module 5 and 6 suppress strategy when comparable evidence is insufficient or conflicting.

**Evidence and weakness.** `reports/results/metrics/similarity_engine_validation.json` records 240 held-out query listings from six vehicle families, with held-out groups excluded from the retrieval pool and query prices withheld from retrieval. It is a useful implementation check, but the six-family cap, curated coverage and within-dataset split do not establish general performance across makes, countries, rare vehicles or time. For strict technical matches it records 224 queries, full technical-compatibility rate, median 195 candidates and 7.5% median relative price-median absolute error; 16 relaxed/missing-technical queries have 21.3% median relative error and 6.25% insufficient share. This measures reference-price proximity for this protocol, not human-perceived similarity or fair-market value. Candidate matching and threshold selection should be tested on broader, independently sampled queries, with confidence intervals by segment and latency/memory at production pool scale.

**Verdict: KEEP with broader validation.** Keep verified and exploratory neighbors separate and show record count, dates, country/platform mix and dispersion wherever comparables inform a conclusion.

### Module 4 — Depreciation forecasting

**Implemented behavior.** `DepreciationForecastingService` reuses the current-price model after projecting age and mileage by user-selected horizon and annual mileage. It checks marginal age/mileage support in the processed pool and returns a scenario conditional on all other fields remaining unchanged. It does not fit a depreciation curve or longitudinal model, return a future conformal interval, or account for inflation, market shifts, maintenance, or physical deterioration.

**Validity.** The data has listing timestamps and sparse `previous_price_eur`, but the repository does not demonstrate persistent physical-vehicle identity and repeated time-linked prices suitable for observed individual depreciation. The notebook describes the projection and this limitation in cells 0–5. The output is useful as “what this model predicts if future age/mileage are substituted into today’s cross-sectional price model,” not “expected resale value” or realized depreciation.

**Verdict: KEEP only with its current conditional-projection label. INVESTIGATE a true longitudinal target only if repeated dated observations with reliable VIN/vehicle identity and comparable sale outcomes can be lawfully obtained.** Do not train a depreciation model on the existing proxy without relabeling the claim.

### Module 5 — Deal intelligence

**Implemented behavior.** `DealIntelligenceService` checks the seller ask against the Module 1 current-price prediction interval and eligible Module 3 verified comparable quartiles. It returns underpriced / overpriced / within-range only when usable signals agree; conflicting or absent evidence yields insufficient evidence. Module 2 rules are descriptive context only. Module 4’s forecast is separately represented as future ownership outlook and does not change the current verdict.

**Risk.** The verdict is a thresholded agreement rule over two noisy references, not a trained classifier or observed “good deal” outcome. The system has no transaction/sale label or buyer utility outcome to validate deal quality. Tuning statuses against subjective thresholds could create false precision.

**Verdict: KEEP as transparent decision support.** Show the two references and their coverage/support beside any status, and evaluate whether users interpret “overpriced” as a statement about the listing ask rather than transaction value.

### Module 6 — Negotiation intelligence

**Implemented behavior.** `NegotiationIntelligenceService` validates buyer constraints and offers, uses current Module 1/3 evidence for grounded arguments, distinguishes seller ask from buyer targets and budgets, and suppresses recommendations for conflicting/insufficient evidence. `NegotiationSessionManager` stores copied analysis snapshots and sequenced buyer/seller offers; explanations are generated from the report and event history. This is deterministic logic, not learned negotiation behavior.

**Risk.** No negotiation outcomes, agreed prices or user study establish that suggested offer movement improves buyer outcomes. A scripted notebook sequence verifies mechanics only. Negotiation language can imply strategy expertise beyond evidence if the UI does not identify references and constraints clearly.

**Verdict: KEEP as traceable workflow support.** Preserve event provenance and explicit budget boundaries; assess usability and outcomes before claiming better negotiated prices.

## IV. Cross-cutting findings

### Data integrity and label

I inspected Parquet schemas and scanned selected columns in `data/processed/d2_cleaned.parquet` without loading or training a model. It contains 2,003,635 rows and 34 columns; `price_eur` is fully populated and positive, with median €23,790, 99th percentile €164,900, and maximum €11,765,067. `seller_country` has no missing values. Mileage is missing for 3,892 rows (0.194%), power for 157,131 (7.842%), make for 2,244 (0.112%), and model for 31,859 (1.590%). `previous_price_eur` is missing for 1,796,835 rows (89.679%). There are 0 duplicate `id` values, but 340,961 rows share a repeated raw `listing_group_id`; repeated group membership is expected and is not, by itself, evidence of duplicate physical cars. The observed `seller_country` distribution is heavily Europe-weighted (DE 944,441; NL 304,947; IT 245,668; AT 170,753; ES 99,381; BE 89,519; CH 76,967; FR 66,111), limiting inference to this source population.

Processed data has no currency column; schema/artifact names and project documentation describe its price as EUR, but the underlying source conversion/normalization lineage should remain explicit. The current processed file has 2,003,635 rows versus 2,003,645 in the raw file. README/docs say it reproduces the training source, but raw-versus-processed row differences make source versioning/checksums important. I did not scan every categorical value or reconstruct every source transformation, and did not treat all unusual values as invalid.

`assign_listing_groups` uses exact `(make_clean, model_clean, reg_year, mileage_km, price_eur)` tuples and singleton groups when any component is missing. That is useful conservative partitioning but not entity resolution. The report and code correctly state both false merge and missed cross-site repost risks. Leakage risk from identical tuples across splits is controlled; leakage from same physical cars with slightly changed listing information is not proven absent.

### Evaluation, calibration, and reproducibility

- Existing evaluation is unusually explicit about post-selection reuse. Historical test performance is not an untouched benchmark; the frozen seed resplit remains same-dataset sensitivity evidence.
- The 90% split conformal guarantee is marginal and relies on exchangeability. Observed tail undercoverage means the current constant-width interval is unsuitable as a universal individual guarantee. Monitor future time periods and group coverage, and do not make conditional-coverage claims.
- The model joblib bundle stores model objects and a smearing factor but inspection found no manifest with source-data checksum, training run ID, code commit, Python/sklearn versions, or artifact schema version. A reproducible model release should bind these to the artifact and expose staleness checks.
- The current environment check found `mlxtend` unavailable. I did not run tests, notebooks, fresh mining or training, per the audit-only scope. The source test files cover important guards, but their current pass status is unknown.
- Documentation is inconsistent about the Streamlit status: `app/app.py` is populated and the README calls it a mock-data prototype, while `docs/architecture.md` says it is empty and `docs/IMPLEMENTATION_NOTES.md` says the entry point remains empty. This does not change ML correctness, but should be reconciled before relying on those operational descriptions.

### Integration and claim boundaries

Backend integration keeps seller ask separate from Module 1/3 features; the services handle unavailable modules and suppress unsupported outputs. Module 5 and 6 share evidence and state without refitting the estimator. However, the UI is a static mock prototype and does not currently consume those backend outputs. Any claim that the complete end-user workflow is live would therefore exceed the inspected integration.

## V. Ranked candidate improvements

| Rank | Improvement | Value | Effort / dependency |
|---:|---|---|---|
| 1 | Establish a locked temporal and external evaluation protocol; freeze the final holdout before tuning, and report by year, country, make, price, age and mileage. | Highest: measures future-market drift and reduces optimism from reused splits. | Medium; requires timestamp/market snapshots and discipline around model selection. |
| 2 | Address interval undercoverage in known weak regions; evaluate calibration and width by ex-ante segments, with a new held-out calibration period after method selection. | High: directly improves uncertainty communication. | Medium; needs more calibration data in sparse tails and careful conformal validity analysis. |
| 3 | Add data/artifact lineage manifests: source parquet hashes/version, transformation and split config, code commit, training date, package versions, model schema, metric report references. | High: makes production artifact reproducible and auditable. | Low–medium; no new labels needed. |
| 4 | Broaden similarity benchmarks beyond six curated model families; quantify rank relevance and price-reference behavior, time drift, rare-model failure and service performance. | High for Module 3 and downstream deal/negotiation evidence. | Medium; needs reviewer criteria or broader query sample. |
| 5 | Collect lawful, persistent-identity longitudinal listings and/or transaction outcomes before claiming true depreciation or deal quality. | Potentially highest product value; unlocks correct target definitions. | High / data-dependent; existing data does not establish the needed labels. |
| 6 | Add a repeatable Module 2 environment/release check and rule stability analysis across snapshots. | Medium; improves reproducibility and limits overinterpretation. | Low–medium; `mlxtend` dependency currently absent in this environment. |

## VI. Recommendations by decision

### KEEP

- Module 1 feature leakage exclusions, training-only feature fitting, grouped calibration/test separation and clear median-versus-smearing semantics.
- The current HistGBR as a baseline candidate, not as a production-validated final estimator.
- Module 2 as descriptive co-occurrence only; Module 3 verified/exploratory distinctions; Module 5 explicit insufficient/conflict states; Module 6 snapshot-based event history.
- Module 4’s current conditional-scenario function only when its assumptions and non-longitudinal interpretation are displayed with it.

### IMPROVE

- Add an untouched temporal test and external benchmark; report metrics with uncertainty and by relevant market/vehicle segments.
- Redesign or qualify Module 1 intervals for weak tails only after independent calibration evaluation. Consider calibrated stratification or scale-adaptive conformal approaches as candidates, not guaranteed fixes; compare them without using the final test partition.
- Capture model/data/software provenance with each saved artifact and document the raw-to-processed data/currency lineage.
- Expand Module 3 evaluation and make evidence freshness, source/date mix and comparable coverage visible.
- Align docs with the actual app state and clearly separate static frontend mock content from connected backend behavior.

### REPLACE

- **No existing ML model should be replaced based on this audit alone.** There is no independent external benchmark to support that decision. Avoid replacement with unvalidated model complexity.
- Replace the product claim “depreciation forecast” with the precise “conditional cross-sectional advertised-price scenario” wording wherever the current computation is exposed; only replace the method after appropriate longitudinal outcomes exist.

### INVESTIGATE

- Whether the market has sufficiently stable, identifiable repeated listings or transaction data to support future price/depreciation outcomes and entity resolution.
- Whether local time, country and source composition cause important calibration drift, while treating platform/source fields carefully to avoid a nonportable shortcut.
- Whether Module 3 strict compatibility rules and price dispersion guardrails are well calibrated across low-support and rare vehicles.
- Whether buyers understand interval bounds, “overpriced” status, and negotiation references; evaluate comprehension and user outcome rather than assuming usefulness.

### Suggested roadmap

1. **Before claims or launch:** reconcile docs; add provenance manifest; run the intended tests and dependency checks in the supported locked environment; label the app as mock-data if it remains disconnected.
2. **Next evaluation cycle:** pre-register temporal/external split, freeze the estimator and interval method before final test, and publish segment metrics and counts.
3. **Product evidence cycle:** broaden comparable retrieval review and conduct user comprehension testing on evidence and status language.
4. **Data investment:** pursue transaction/longitudinal identity data before expanding depreciation or “deal quality” claims.

## VII. Evidence index and audit limits

### Key code anchors

- `src/models/train_price_models.py`: grouped split, feature construction, candidate comparison, filtered/unfiltered sensitivity and artifact/report generation (`run_module1`).
- `src/features/build_features.py`: `FORBIDDEN_FEATURE_COLS`, fit/transform, rare-model bucket, train-only imputation, and `transform_target`.
- `src/data/clean_and_normalize.py`: `assign_listing_groups` and `clean_and_normalize`; exact grouping keys and incomplete-key singleton handling.
- `src/data/splits.py`: group singleton handling and train/calibration/test group overlap guard.
- `src/evaluation/conformal.py`: split conformal quantile, finite input checks, marginal-only guarantee.
- `src/evaluation/metrics.py`: median and smearing mean distinction, retrospective target-price segment tag.
- `src/models/baselines.py`: verified feed-error predicate and implemented baseline/estimator choices.
- `src/services/carwise_service.py`: seller-price stripping, model interval and Modules 2–5 integration.
- `src/similarity/finder.py`: make/model candidate pool, technical compatibility, ranking and price-stat eligibility.
- `src/association_rules/prepare_transactions.py` / `mine_rules.py`: representative selection, bins, omitted missingness, FP-Growth and rule thresholds.
- `src/services/depreciation_forecasting_service.py`: projected age/mileage and marginal support checks; `deal_intelligence_service.py`: current signals kept separate from future outlook.
- `src/services/negotiation_intelligence_service.py` / `negotiation_session_manager.py`: evidence/budget logic, state history and offer event handling.

### Saved evaluation references

- `reports/MODULE1_EXPERIMENT_LOG.md`: historical candidate metrics, subgroup coverage and caveats.
- `reports/results/metrics/module1_resplit_sensitivity_seed_20261207.json` and `reports/results/tables/module1_resplit_sensitivity_segments_seed_20261207.csv`: post-selection resplit sensitivity and segment details.
- `reports/results/metrics/module2_preparation_audit.json`, `module2_mining_summary.json`, and `reports/results/tables/module2_*.csv`: saved pattern preparation/mining lineage and results.
- `reports/results/metrics/similarity_engine_validation.json`: held-out retrieval protocol and summary.
- `tests/test_module1_models_and_conformal.py` and `tests/test_preprocessing_pipeline.py`: executable assertions for feed-error handling, model/conformal behavior, split isolation, feature leakage and retrospective segment semantics. Service-specific test files exercise uncertainty and insufficient-evidence behavior.

### Limits of this audit

This was a source/artifact/notebook review, not a new experiment. I did not train, tune, execute any notebook, run tests, regenerate reports, rerun similarity evaluation, or freshly mine Module 2. The selected-column parquet scan covered core numeric fields and country/IDs but is not a full source provenance audit or a comprehensive semantic adjudication of outliers. No transaction outcome, VIN-level identity, user study, independent dataset, or production telemetry was available. The audit therefore identifies supported claims and risks; it does not certify production readiness or assert that unrun tests pass.
