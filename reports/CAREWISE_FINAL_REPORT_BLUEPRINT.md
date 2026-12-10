# CareWise Final Academic Report Blueprint

**Purpose:** report structure and evidence plan only. This file is not the final report. Repository paths below identify source/evidence to consult when drafting. Saved metrics are not newly reproduced results.

## 1. Proposed chapter structure

### 1. Introduction and project scope

**Purpose:** State the decision-support problem, intended users, and limits of the evidence.

**Include:** The project concerns used-car advertised asking prices. Define the six application modules (M1–M6) as the implemented application scope in this blueprint. Explain that M7 is a separate exploratory price-history research extension outside the core application. State that model targets are listing prices, not completed transactions.

**Evidence:** `README.md`; `docs/architecture.md`; `app/utils/navigation.py`.

**Qualification:** M1 is supervised regression; M2 is the project's association-learning contribution. Do not imply that every application module is itself a machine-learning model.

### 2. Data and experimental protocol

#### 2.1 Dataset identity and provenance

**Purpose:** Document the dataset snapshot, fields, and limits of its provenance.

**Include:** D2 source and cleaned-data paths, hashes where recorded, target definition, listing-group proxy, and the fact that grouping does not prove physical-vehicle identity. Explain the distinction between advertised price and sale price.

**Evidence:** `data/README.md`; `reports/data/carewise_dataset_provenance_v1.json`; `reports/experiments/module1-dev-groupcv-seed42-v2/manifest.json`; `reports/experiments/module1-dev-groupcv-seed42-v2/split_manifest.json`; `reports/experiments/module2-market-patterns-dev-v2-20261208T155000Z/run_metadata.json`.

#### 2.2 Preprocessing

**Purpose:** Describe cleaning, error filtering, duplicate-proxy grouping, feature encoding, and M2 transaction discretization.

**Include:** Show before/after counts and missingness. Explain that M2 uses one representative per normalized listing group, with completeness-based choice and deterministic ID tie-breaking. Present M2 bins and missing-attribute omission. Keep M1 feature engineering separate from M2 discretization.

**Figures:** `reports/figures/data_preparation/advertised_price_distribution.png`; `missing_value_overview.png`; `cleaning_impact_and_split_counts.png`.

**Evidence:** `notebooks/data_preparation/01_dataset_audit.ipynb`; `notebooks/data_preparation/02_cleaning_and_preprocessing.ipynb`; `src/data/clean_and_normalize.py`; `src/association_rules/prepare_transactions.py`; final M2 `preparation_audit.json`.

#### 2.3 Partitions and result categories

**Purpose:** Prevent leakage and incorrect labeling of results.

**Include separate definitions for:**

- Historical train/calibration/test evaluation in the saved M1 comparison.
- Stage 2B grouped five-fold **development cross-validation** on v2 frozen development data; no final test partition.
- Stage 2C conformal calibration/evaluation diagnostics.
- The 20261207 fixed-configuration grouped **post-selection resplit sensitivity**.
- M2 support sensitivity on its verified frozen development population.
- M3 sampled retrieval diagnostics on development folds.
- M4–M6 notebook/service examples, which are not predictive evaluations.

**Evidence:** `reports/CAREWISE_STAGE_2B_BENCHMARK_PROTOCOL.md`; `reports/CAREWISE_STAGE_2C_CONFORMAL_REPORT.md`; the corresponding experiment metadata/metrics listed below.

### 3. Machine-learning contribution 1: advertised-price regression (M1)

#### 3.1 Theory and method

Describe supervised learning with log advertised price as the target; compare the baseline and candidate regressors. Explain HistGradientBoosting, feature building, encoders, and conformal interval method at the level supported by source and notebook. Identify HistGBR as the saved selected model and state the selection criterion from the comparison table (lowest historical MAE/RMSE among listed candidates, with the protocol caveat).

**Evidence:** `notebooks/modules/01_price_estimation.ipynb`; `src/models/train_price_models.py`; `src/models/baselines.py`; `src/features/build_features.py`; `src/evaluation/conformal.py`; `models/hgbr_primary.joblib`.

#### 3.2 Historical model comparison

Use only the comparable rows in `results/tables/module1_model_comparison.csv`. Report MAE and RMSE (EUR), log-space metrics, and interval coverage, clearly labeling them as the **saved historical comparison**. Include GroupMedianBaseline, Ridge, DecisionTree, RandomForest, and HistGBR_Primary.

**Experiment identity:** historical saved run summarized in `results/metrics/module1_summary.json`; its original run ID/protocol should be taken from the applicable report/manifest, not invented if absent from the summary. Do not conflate it with the later Stage 2B run IDs.

**Suggested table caption:** “Historical model comparison on the saved grouped train/calibration/test protocol; the historical test partition informed model comparisons and is not an untouched final holdout.”

#### 3.3 Development grouped-CV candidate comparison

Report the completed Stage 2B OOF metrics in a separate table, with run ID, candidate, pooled OOF MAE/RMSE, split role, and no interval-coverage column. Shared protocol: D2 SHA-256 `fac022d61b508c01967ae4661c7030516ea9f05e560eccce1329166f672e5e3f`, 1,191,679 development rows, five grouped folds, seed 42, frozen fold assignment, no final test partition.

| Experiment ID | Candidate | Pooled OOF MAE | Pooled OOF RMSE | Role |
|---|---|---:|---:|---|
| `module1-stage2b-dev-groupcv-seed42-20261208T134801Z` | HistGBR + rowwise TargetEncoder | €3,871.20 | €33,894.82 | Development five-fold grouped CV |
| `module1-stage2b-dev-groupcv-seed42-groupaware-20261208T135643Z` | HistGBR + group-aware TargetEncoder | €3,878.39 | €33,359.75 | Development five-fold grouped CV |
| `module1-stage2b-dev-groupcv-seed42-randomforest-20261208T141519Z` | RandomForest + production preprocessing | €6,022.76 | €38,933.53 | Development five-fold grouped CV |

**Evidence:** each experiment's `manifest.json`, `metrics.json`, `predictions.parquet`, and `run_status.json` under `reports/experiments/<experiment-ID>/`; interpretation in `reports/experiments/module1-stage2b-comparison-groupaware-20261208T135643Z.md`.

**Exclude:** `module1-stage2b-dev-groupcv-seed42-20261208T134204Z` failed JSON serialization; `module1-stage2b-dev-groupcv-seed42-extratrees-20261208T141519Z` was interrupted before an outer fold completed. The ExtraTrees ID is verified from the existing experiment directory and its `run_status.json`; it shares the RandomForest timestamp but is a distinct run directory. Do not present either as successful comparisons.

#### 3.4 Conformal diagnostics and post-selection sensitivity

Present Stage 2C in a distinct subsection as calibration/evaluation diagnostics, not another base-model training comparison. Explicitly state the report's caveat that corrected quantile calculation was not written to the saved model artifact and production coverage needs a frozen calibration role plus untouched group-disjoint evaluation.

Present `reports/results/metrics/module1_resplit_sensitivity_seed_20261207.json` separately: HistGBR fixed configuration, seed 20261207, grouped split train/calibration/test 1,401,845 / 300,989 / 300,718, zero group overlap, MAE €3,750.41, RMSE €19,837.81, interval coverage 89.92%. Label it **post-selection sensitivity**, not independent final test performance.

**Figures/tables:** `results/figures/module1_conformal_and_models.png`; `reports/figures/module_01/actual_vs_predicted.png`; `absolute_error_distribution.png`; `residual_analysis.png`; `conformal_coverage_and_width.png`; `results/tables/module1_segment_evaluation.csv`; Stage 2C subgroup tables.

### 4. Machine-learning contribution 2: association learning (M2)

#### 4.1 Theory and transaction construction

Explain support, confidence, and lift for FP-Growth association rules. Describe the transaction items (price, age, mileage, power bands and categorical attributes), representative selection, and missing-value policy. State why M2 is the contribution satisfying the association-learning paradigm, while M1 remains supervised regression.

**Evidence:** `notebooks/modules/02_market_pattern_discovery.ipynb`; `src/association_rules/prepare_transactions.py`; `src/association_rules/mine_rules.py`; final-run `preparation_audit.json`.

#### 4.2 Final M2 mining run

Identify `module2-market-patterns-dev-v2-20261208T155000Z` as the final documented run. Cite dataset hash, population, exclusions, and settings from its `run_metadata.json`. At support 0.02, global stats record 1,165 frequent itemsets and 1,085 raw rules; the run reports **101 retained global price rules** and **164 retained global non-price rules**. These are global counts. Keep them distinct from within-brand rule counts and the smaller display-capped rule sets in the application UI.

**Suggested caption:** “FP-Growth patterns from the frozen Stage 2A v2 eligible development population; rules are descriptive associations, not causal effects or individual probabilities.”

#### 4.3 M2 support sensitivity on frozen population

Use `module2-market-patterns-dev-v2-sensitivity-20261209T194000Z`, marked `completed`. Metadata records the same dataset, manifest, split, and fold hashes and the same 1,191,679 source rows / 975,463 transactions as final M2.

| Minimum support | Transactions | Global items | Frequent itemsets | Raw rules | Retained price rules | Retained non-price rules |
|---:|---:|---:|---:|---:|---:|---:|
| 0.05 | 975,463 | 56 | 290 | 223 | 14 | 34 |
| 0.03 | 975,463 | 56 | 632 | 535 | 46 | 75 |
| 0.02 | 975,463 | 56 | 1,165 | 1,085 | 101 global price | 164 global non-price |

**Fixed settings:** minimum confidence 0.50; maximum itemset length 4; price lift >1.05; non-price confidence ≥0.65 and lift ≥1.25; same global item columns and filtering. State that lower minimum support admits more itemsets/rules in this population; it does not demonstrate predictive accuracy or causal effects.

**Suggested caption:** “M2 sensitivity to minimum support on one verified frozen development transaction population; other mining and filtering parameters held fixed.”

**Artifacts:** `reports/experiments/module2-market-patterns-dev-v2-sensitivity-20261209T194000Z/run_metadata.json`; `metrics/per_support_metrics.json`; `tables/support_sensitivity_comparison.csv`; per-support itemset, price-rule, and non-price-rule CSVs.

**Do not use as final-population sensitivity evidence:** legacy `reports/results/tables/module2_support_sensitivity.csv` and `results/figures/module2/module2_support_sensitivity.png` describe 1,639,534 transactions / 74 items.

**Figures/tables:** `reports/figures/module_02/most_frequent_itemsets.png`; `support_confidence_lift.png`; `top_price_rules_network.png`; `global_price_rule_lift_distribution.png`; `reports/experiments/module2-market-patterns-dev-v2-20261208T155000Z/figures/global_price_patterns.png`; new comparison CSV.

### 5. Application modules M3–M6

Introduce these as implemented decision-support modules, with evidence status separated from M1/M2 model evaluation.

#### 5.1 M3 comparable listing retrieval

Describe same-family candidate restriction, compatibility checks, weighted mixed-feature distance, and verified/exploratory distinction. Report only the 499-query development diagnostic as a retrieval diagnostic; specify there are no relevance labels and the price error is not a relevance metric.

Evidence: `reports/experiments/module3-dev-retrieval-20261208T161500Z/{summary.json,query_diagnostics.csv,run_metadata.json}`; `reports/CAREWISE_M3_SIMILAR_VEHICLE_REPORT.md`; `src/similarity/finder.py`; `reports/figures/module_03/similar_vehicle_comparison.png`.

#### 5.2 M4 conditional price scenarios

Describe age/mileage assumptions applied through saved M1 model and support-based withholding. Label examples as conditional cross-sectional scenarios, not observed depreciation or validated future forecasts.

Evidence: `notebooks/modules/04_depreciation_forecasting.ipynb`; `src/services/depreciation_forecasting_service.py`; `reports/figures/module_04/conditional_price_scenarios.png`.

#### 5.3 M5 deal intelligence

Explain rule-based comparison of asking price with available M1/M3 evidence, M2 context, and a separate future outlook. Notebook scenarios and service tests demonstrate logic, not outcome accuracy.

Evidence: `src/services/deal_intelligence_service.py`; `notebooks/modules/05_deal_intelligence.ipynb`; `tests/test_deal_intelligence_service.py`; `reports/figures/module_05/current_and_future_evidence.png`; `deal_scenario_comparison.png`.

#### 5.4 M6 negotiation intelligence

Explain buyer constraints, offer sequence, structured evidence, and generated explanations over the saved analysis. State no seller acceptance or reservation-price model was evaluated.

Evidence: `src/services/negotiation_intelligence_service.py`; `src/services/negotiation_session_manager.py`; `src/services/negotiation_explanation_service.py`; `notebooks/modules/06_negotiation_intelligence.ipynb`; relevant negotiation tests; `reports/figures/module_06/negotiation_*.png`.

### 6. Application architecture and deployment

Describe the system as an **implemented Streamlit application**. Show how new user input reaches the saved model and how modules M1–M6 provide displayed results. Describe only the source-supported session-based behavior. Report that `CarWiseService` loads `models/hgbr_primary.joblib` and `data/processed/similarity_pool.parquet`, and that M2 loads saved patterns from the pinned final run. Source integration is not proof of successful runtime verification; state runtime status only if the application has actually been run and verified.

**Evidence:** `app/app.py`; `app/pages/new_analysis.py`; `app/utils/backend.py`; `src/services/carwise_service.py`; `app/utils/navigation.py`; `README.md`.

**Figure:** create a report diagram from these files; no claim of screenshot-verified operation unless the app is run and captured separately.

### 7. Limitations, reproducibility, and ethics

Summarize target/provenance, duplicated-listing proxy, evaluation role boundaries, missing relevance/outcome labels, cross-sectional M4 limits, and in-memory session state. Explicitly state M1 test reuse and post-selection resplit caveats. Record that no new runs or tests were performed for this blueprint.

### 8. Separate research extension: M7 Price Dynamics (optional appendix)

Keep M7 outside the core M1–M6 application scope. It may be mentioned briefly as an optional research extension or placed in an appendix. Summarize only feasibility evidence and its small, outcome-stratified active-listing sample. Do not claim population-level prevalence, prediction performance, or completed-sale outcomes.

**Evidence:** `src/research/price_dynamics.py`; `reports/CAREWISE_PRICE_DYNAMICS_DATA_AUDIT.md`; `reports/CAREWISE_PRICE_DYNAMICS_FEASIBILITY_REPORT.md` (untracked); `reports/price_dynamics_empirical_audit_20261209/`; `notebooks/06_price_dynamics_data_audit.ipynb`; `notebooks/07_price_dynamics_feasibility.ipynb`.

## 2. Recommended report tables and figures

| Proposed item | Source | Caption qualification |
|---|---|---|
| Dataset cleaning and split counts | `reports/figures/data_preparation/cleaning_impact_and_split_counts.png` | Identify dataset snapshot, filtered rows, and whether counts are row or group counts. |
| Missingness and price distributions | `reports/figures/data_preparation/missing_value_overview.png`; `advertised_price_distribution.png` | State preprocessing stage and clarify that target is advertised price. |
| Historical M1 algorithm comparison | `results/tables/module1_model_comparison.csv`; `results/figures/module1_conformal_and_models.png` | Historical comparison; test partition reused during selection/ablations, not untouched. |
| M1 development CV candidate table | Three completed Stage 2B `metrics.json` files | Pooled OOF on frozen five-fold grouped development CV; no final test and no conformal coverage. |
| M1 post-selection sensitivity | `reports/results/metrics/module1_resplit_sensitivity_seed_20261207.json` and segment CSV | Fixed configuration, new grouped split, post-selection sensitivity; not pristine independent final test. |
| M1 prediction/residual diagnostics | `reports/figures/module_01/actual_vs_predicted.png`; `absolute_error_distribution.png`; `residual_analysis.png` | State the associated evaluation partition and metric run. |
| M1 interval diagnostics | `reports/figures/module_01/conformal_coverage_and_width.png`; Stage 2C subgroup tables | Historical/Stage 2C scope; coverage not an individual guarantee; saved artifact quantile caveat. |
| M2 support comparison | New sensitivity `tables/support_sensitivity_comparison.csv` | Same verified 975,463-transaction frozen population; only minimum support varies. |
| M2 selected association rules | Final M2 run global and within-brand rule CSVs | Report 101 retained global price and 164 retained global non-price rules separately. Keep both distinct from within-brand rules and smaller UI display-capped sets. |
| M2 rule visualization | `reports/figures/module_02/top_price_rules_network.png`; final-run `global_price_patterns.png` | Association, not causation; no individual probability interpretation. |
| M3 retrieval diagnostic | `reports/experiments/module3-dev-retrieval-20261208T161500Z/summary.json`; `reports/figures/module_03/similar_vehicle_comparison.png` | Development sample diagnostic; no relevance labels. |
| M4 scenario example | `reports/figures/module_04/conditional_price_scenarios.png` | Conditional cross-sectional assumptions, not observed depreciation. |
| M5/M6 worked examples | `reports/figures/module_05/*`; `reports/figures/module_06/*` | Illustrative service/workflow examples; no outcome effectiveness evaluation. |

## 3. Untracked local evidence to preserve for submission

The current checkout reports these untracked files/directories. Preserve the evidence-bearing items if the report will cite them; decide separately whether to include them in the submitted archive or repository. The scratch scripts/reports listed at the end should not be treated as academic evidence without provenance review.

### Core experiment outputs

- `reports/experiments/module1-stage2b-dev-groupcv-seed42-20261208T134204Z/` (failed run; preserve only if documenting failure, not results).
- `reports/experiments/module1-stage2b-dev-groupcv-seed42-20261208T134801Z/`.
- `reports/experiments/module1-stage2b-dev-groupcv-seed42-groupaware-20261208T135643Z/`.
- `reports/experiments/module1-stage2b-dev-groupcv-seed42-randomforest-20261208T141519Z/`.
- `reports/experiments/module1-stage2b-dev-groupcv-seed42-extratrees-20261208T141519Z/` (interrupted; document as incomplete only).
- `reports/experiments/module1-stage2c-conformal-20261208T150226Z/`.
- `reports/experiments/module1-stage2c-conformal-20261208T151200Z/`.
- `reports/experiments/module2-market-patterns-dev-v2-20261208T153200Z/`.
- `reports/experiments/module2-market-patterns-dev-v2-20261208T154000Z/`.
- `reports/experiments/module2-market-patterns-dev-v2-sensitivity-20261209T194000Z/`.
- `reports/experiments/module3-dev-retrieval-20261208T160000Z/` and `...161500Z/`.
- `reports/results/metrics/module1_resplit_sensitivity_seed_20261207.json` and `reports/results/tables/module1_resplit_sensitivity_segments_seed_20261207.csv`.

### Local M7 research evidence (separate appendix only)

- `data/experiments/`.
- `data/raw/d3_price_dynamics.parquet`.
- `reports/price_dynamics_empirical_audit_20261209/`.
- `notebooks/01_data_audit.ipynb`; `notebooks/02_data_cleaning.ipynb`; `notebooks/06_price_dynamics_data_audit.ipynb`; `notebooks/07_price_dynamics_feasibility.ipynb`.
- `reports/CAREWISE_ALTERNATIVE_DATASET_RESEARCH.md`; `reports/CAREWISE_EUROPEAN_DATASET_COMPATIBILITY.md`; `reports/CAREWISE_KAROTO_MODEL_SELECTION.md`; `reports/CAREWISE_PRICE_DYNAMICS_FEASIBILITY_REPORT.md`.
- `scripts/audit_karoto_price_dynamics_sample.py`; `scripts/collect_karoto_price_dynamics.ps1`; `scripts/collect_karoto_m7_expansion.ps1`; `scripts/collect_karoto_m7_repeat_study.ps1`; and matching `scripts/karoto_*_helpers.ps1`.

### Untracked scratch items: preserve only if specifically needed

`_build_nb02.py`, `_diag_primary.py`, `_diag_primary.txt`, `_md_cells.txt`, `_nb02_run.txt`, `_partA.py`, `_partA_report.txt`, `_partB.py`, `_partB_report.txt`, `_partC.py`, `_partC_report.txt`, `_partD.py`, `_partD_report.txt`, `_run_verify4.bat`, `_sched.py`, `_section1_code.py`, `_selftest_parser.py`, `_verify2.py`, `_verify3.py`, `_verify4.py`, `_verify4.txt`, `tests/test_karoto_m7_expansion_selection.ps1`, `tests/test_karoto_m7_repeat_study.ps1`, `tests/test_karoto_resume_selection.ps1`.

## 4. Confirmations needed before drafting the final report

1. **Course framing:** Is M2 association learning to be presented as the main paradigm contribution, with M1 supervised regression as a supporting application component? Do not claim instructor approval without confirmation.
2. **Dataset attribution/licensing:** Confirm the exact upstream dataset source, license, currency assumptions, and whether dataset redistribution is permitted. Existing repository notes identify provenance limitations.
3. **Historical M1 results:** Confirm whether the historical comparison should be reported at all, given the test partition reuse. If included, retain the explicit reused-test qualification.
4. **Stage 2B selection:** Confirm which completed development candidates to show and whether the RandomForest parameters/manifest details have been fully verified. Do not include failed/incomplete candidates as results.
5. **M2 tables:** Decide whether global retained-rule counts or UI display-capped rule counts are the principal table; label both carefully if both appear. Confirm whether legacy-population M2 outputs are excluded entirely.
6. **M7 scope:** Confirm whether M7 belongs in an appendix as feasibility research or should be omitted from the academic submission.
7. **Reproducibility package:** Confirm which untracked artifacts must accompany submission and whether notebooks/figures should be regenerated or can be cited as existing outputs. No regeneration is evidenced by this blueprint.
8. **Application verification:** If claiming a demonstrated deployed workflow, confirm whether the app has been run and screenshots captured in the current environment; source integration alone does not establish runtime success.

## 5. Claims to avoid throughout

- Calling historical M1 test metrics untouched final-test performance.
- Calling Stage 2B grouped CV or 20261207 resplit an external/independent test.
- Claiming conformal coverage for each vehicle or all subgroups.
- Treating M3 post-retrieval price deviation as relevance accuracy.
- Calling M4 outputs observed depreciation or validated future forecasts.
- Calling M5 verdicts transaction valuation or causal recommendations.
- Claiming M6 predicts seller acceptance or realized savings.
- Treating M2 support/confidence/lift as causal effects or personal probabilities.
- Including M7 in the core application scope or generalizing its small sample.
- Claiming current app/test success without an executed verification record.
