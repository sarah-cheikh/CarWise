# CarWise Stage 2A — Ordered Implementation Plan

This is a forward plan produced by the Stage 2A audit. **No task below was implemented in this stage.** Stage 2A changed documentation only; it did not alter source, notebooks, data, model artifacts, dependencies, Git branch, or Git index.

## Guardrails for every task

- Keep the current HistGradientBoostingRegressor and saved production artifact as the frozen baseline until a separately reviewed release decision.
- Do not use the consumed historical test partition or the seed-20261207 sensitivity split for candidate selection.
- Preserve target and seller-ask exclusions (`price_eur`, `asking_price_eur`, `seller_asking_price_eur`, `previous_price_eur`, `price_evaluation`) in every Module 1 feature path.
- Keep preprocessing fit within each training fold. Make high-cardinality target-encoder folds respect the duplicate-group policy.
- Do not change the six-module architecture. No deep learning and no clustering algorithms. Anomaly flags, if studied, must not automatically delete data.
- Do not install or upgrade packages until an explicit environment plan is approved. Do not overwrite existing reports or artifacts; write each experiment to a new ID directory.

## Task 1 — Reconcile dataset provenance and temporal fields

**Stage / objective:** Prerequisite to all new benchmark claims. Establish which exact source release produced the local raw and processed files, what each timestamp means, what EUR means in this source, and why the row count changes by ten.

**Expected files:** Add a read-only inventory utility such as `scripts/audit_data_provenance.py`, focused tests `tests/test_data_provenance.py`, and a versioned provenance record under `reports/data/` or a per-experiment manifest. Do not modify `data/`, `models/`, existing audit notebooks, or the current processed file. The report should capture source revision/retrieval date, local SHA-256 values, file sizes/schema/counts, raw-to-processed row reconciliation, transformation code/version, currency assumption/conversion evidence, license, date field definitions, parse/missingness counts, and extreme-price rule counts.

**Behavior invariant:** Audit only; keep cleaning rules, filtering, model serving and saved artifact behavior unchanged.

**Tests:** Unit tests for stable manifest serialization, missing files/columns, row-count reconciliation failure, and timestamp parse accounting using small fixtures. No full dataset scan in the unit suite.

**Expected outputs:** Reproducible provenance manifest plus a documented decision: timestamps are valid for a specified event and target time, or they are not suitable for temporal evaluation.

**Dependencies:** None; must precede split design.

**Acceptance criteria:** Raw/processed row delta is explained exactly or explicitly unresolved; source revision is pinned; target currency is traceable or labeled unverified; both timestamps have documented semantics; checksum/schema/counts can be regenerated without mutating source data.

**Risks:** The upstream card currently differs from the local files; source revision may be unavailable. If price is not demonstrably EUR or timestamp semantics remain ambiguous, stop temporal evaluation and retain that limitation.

## Task 2 — Resolve group-aware target-encoder cross-fitting

**Stage / objective:** Verify and eliminate or bound the risk that rows from one normalized listing group occur in both the training and validation folds used by target encoding.

**Expected files:** Candidate-training path in `src/models/baselines.py` and/or `src/models/train_price_models.py`; focused regression coverage in `tests/test_module1_models_and_conformal.py` or a new `tests/test_group_aware_target_encoding.py`; a new experiment report, not the production artifact. Depending on the supported scikit-learn version, either route groups explicitly to the encoder’s CV splitter or implement a tested group-aware out-of-fold encoding stage.

**Behavior invariant:** Do not overwrite or silently change `models/hgbr_primary.joblib` or `CarWiseService` inference. Preserve the frozen current estimator as the baseline; any group-aware encoding is a separate comparison candidate until reviewed.

**Tests:** A synthetic dataset with repeated keys/groups proves that no group appears in both encoder-fold fit and held-out indices; also test missing-group singleton behavior, unseen categories, and fit/transform parity for serving. Include a leakage guard for seller ask and price-derived fields.

**Expected outputs:** Fold membership audit, selected implementation rationale, candidate-only artifact or reproducible recipe, and a baseline-versus-group-aware comparison using a development/validation protocol that does not open final test data.

**Dependencies:** Pin/approve the scikit-learn environment (Task 3 can proceed in parallel only for manifest design; candidate training must wait for this task).

**Acceptance criteria:** Automated test proves group disjointness within every encoder fold; feature schema contains no target/seller ask; run metadata records CV splitter and groups; production artifact remains byte-for-byte untouched.

**Risks:** Group-aware folds may increase memory/time. Changing target encodings can alter model behavior and metrics; do not update the production bundle on the strength of the old test scores.

## Task 3 — Lock a reproducible experiment environment and artifact manifest

**Stage / objective:** Make baseline and future experiments reproducible across notebooks, training scripts and runtime.

**Expected files:** A Python version declaration and lock/constraints file; `requirements.txt` changes only if needed for a clearly supported environment; a manifest serializer such as `src/evaluation/experiment_manifest.py`; tests `tests/test_experiment_manifest.py`; new artifacts under `reports/experiments/<experiment_id>/manifest.json`. Do not modify existing dependency declarations or artifact files before review.

**Behavior invariant:** Environment work must not install into or mutate a user environment without explicit approval; model behavior and the production artifact remain unchanged.

**Tests:** Manifest schema/required-fields tests, deterministic serialization, checksum verification, missing version handling, and artifact-to-report reference consistency.

**Expected outputs:** A locked, documented environment supported by current code; manifest records run ID/date, source checksums, commit/dirty state, Python/OS/package versions, feature schema, split/group definition, seeds, estimator parameters, calibration settings and report paths.

**Dependencies:** Task 1 establishes provenance fields; Tasks 2 and 4 should record their split/feature/metric metadata here.

**Acceptance criteria:** A clean environment can install from the lock and import training/test/notebook dependencies; metadata can be regenerated and validates against a committed schema. `mlxtend` and pytest availability are explicitly checked.

**Risks:** Locking can expose package/platform incompatibilities, especially notebook metadata recorded under Python 3.13 versus the current Python 3.11.9. Resolve and document one supported environment rather than claiming compatibility with untested versions.

## Task 4 — Implement frozen evaluation split manifests and metric reporting

**Stage / objective:** Provide separate, auditable train/calibration/validation/final-test roles and a standard report. Do not fabricate a current temporal split from the 25-day unverified date field.

**Expected files:** New evaluation-only split/manifest code such as `src/evaluation/splits.py` and `scripts/create_evaluation_manifest.py`; extend `src/evaluation/metrics.py` without changing existing return semantics unless explicitly versioned; add `tests/test_evaluation_splits.py` and metric/segment tests. Save immutable split metadata and reports under `reports/experiments/<experiment_id>/`.

**Behavior invariant:** Existing production evaluation and inference remain unchanged until a new version is explicitly selected. Existing final-test data must not be re-opened for tuning.

**Tests:** Split cardinality and group-disjointness; chronological ordering and timestamp cutoff checks when a verified timestamp is available; purge behavior for groups spanning windows; deterministic manifests; metric formulas including positive-price validation; retrospective price segment labeling; small/rare segment suppression; coverage interval and mean/median width calculations.

**Expected outputs:** If a verified long-period snapshot exists, a chronological group-aware split initially targeting 60% train / 15% calibration / 10% validation / 15% latest final test by unique groups, with boundaries set from observed counts. If not, grouped cross-validation over development data only, explicitly marked exploratory, and a statement that final test awaits new data. Standard aggregate and segment reports include row/group counts, EUR MAE/RMSE/median AE, log MAE/RMSE/R², documented relative error, marginal and segment coverage with uncertainty, and mean/median EUR/relative interval widths.

**Dependencies:** Tasks 1–3. For temporal partitions, later timestamped snapshots are a hard dependency.

**Acceptance criteria:** Split report explains dates, sizes, groups, purges, and roles; no group overlaps; validation is the only model-selection set; final-test manifest remains sealed until model/metric choices are frozen; low-support cells are visibly suppressed rather than silently omitted.

**Risks:** Exact groups are only listing-duplicate proxies; group-weighted confidence intervals remain approximate without true physical IDs. A 60/15/10/15 design is a starting allocation, not fixed dates or an entitlement to claim future-market validity.

## Task 5 — Stage 2B: frozen baseline replay and conventional model/feature comparisons

**Stage / objective:** Compare the frozen HistGBR baseline with existing tabular baselines and narrowly specified feature candidates using the approved evaluation foundation. Do not replace the baseline or change the six-module architecture.

**Expected files:** Candidate-only training/evaluation scripts under `scripts/` or `src/models/`; tests for fit/transform leakage invariants and metric report schema; new report tables/plots and manifest under a unique `reports/experiments/<experiment_id>/`. Existing model artifacts and historical results remain unchanged.

**Behavior invariant:** The production `models/hgbr_primary.joblib` and Module 1 service contract remain unchanged; seller asking price, prior price and price-derived fields never enter features; no hyperparameter search sees final test.

**Tests:** Reproducible split/feature contract; group-aware encoder fold test; metric calculations; validation-only model selection; artifact round-trip on a small fixture; test partition read barrier or equivalent guard.

**Expected outputs:** Candidate comparison on the same development/validation rows, full segment report and selection rationale. If no independent/temporal data exists, conclusions are restricted to internal grouped-CV comparisons.

**Dependencies:** Tasks 1–4 and group-aware encoding resolution in Task 2.

**Acceptance criteria:** Baseline reproduced in the locked environment or any difference explained; candidate selected without final-test metrics; data, group, feature and package versions recorded; new artifacts are separate from production.

**Risks:** Historical results are not expected to reproduce across unpinned package versions. Expanded features can encode availability/source artifacts; each requires an ablation and leakage review.

## Task 6 — Stage 2C: uncertainty experiments

**Stage / objective:** Evaluate alternatives to current symmetric log-residual split conformal intervals, prioritizing known high-mileage, high-price and low-price undercoverage.

**Expected files:** Candidate calibration code in `src/evaluation/` or a separate experimental module; tests for finite inputs, calibration/test separation, coverage/width accounting and segment report; new manifests and output tables/figures under a new experiment ID.

**Behavior invariant:** Keep current production interval unchanged until evaluation and approval. Never claim marginal conformal validity as conditional coverage. Do not use test labels to choose subgroup rules or interval scale.

**Tests:** Synthetic and fixed-seed calibration tests; subgroup counts and confidence intervals; interval monotonicity/finite endpoints; repeated-seed stability. Evaluate methods on validation, then one frozen method on final test.

**Expected outputs:** Paired coverage-versus-width results overall and by frozen ex-ante segments, plus retrospective price bands clearly marked. Report failures and uncertainty, not just average width.

**Dependencies:** Tasks 1–5 and new untouched final data for any final claim.

**Acceptance criteria:** A method is retained only if it improves the declared coverage/width objective on validation and passes frozen final evaluation without unacceptable subgroup degradation.

**Risks:** Conditional/stratified calibration can produce small cells and unstable intervals; distribution shift breaks exchangeability assumptions. A nominal 90% target is not evidence of each segment’s 90% coverage.

## Task 7 — Stage 2D: Module 2 and 3 experimental improvements

**Stage / objective:** Test pattern stability and comparable retrieval quality without changing the module architecture or turning descriptive outputs into causal/predictive claims.

**Expected files:** Module-specific evaluation scripts in `scripts/`, tests under `tests/test_module2_association_rules.py` and `tests/test_similarity_engine.py`, versioned snapshots/configuration and new reports under `reports/experiments/<experiment_id>/`. Pin/install `mlxtend` only through the approved environment task.

**Behavior invariant:** Module 2 associations remain descriptive; Module 3 price evidence remains separated from exploratory neighbors; Module 5/6 evidence gates remain unchanged unless a later approved integration task is authorized.

**Tests:** Rule reproducibility and stability across time/snapshot, support sensitivity and missingness; retrieval held-out groups, price withheld from retrieval, expanded make/model/country coverage, rare/insufficient evidence states, latency and deterministic tie-breaking.

**Expected outputs:** Rule drift/stability report and a broader similarity benchmark with family/segment counts, compatibility, retrieval relevance or reviewed quality criteria, price-reference errors and performance measurements.

**Dependencies:** Tasks 1 and 3; a later snapshot is strongly preferred for stability. For fresh mining, `mlxtend` must be available from the approved environment.

**Acceptance criteria:** Evaluation protocol freezes query families and metrics before run; training/reference groups do not contain held-out query groups; query price is not passed to retrieval; generated rule outputs have a manifest and are not silently substituted for saved production tables.

**Risks:** Six curated vehicle families do not represent the market. Without user-reviewed relevance criteria, a distance metric score is not proof of perceived vehicle similarity.

## Task 8 — Stage 2E: optional anomaly-detection feasibility

**Stage / objective:** Assess whether anomaly scores can help flag suspicious listings for review. This is not automatic data cleaning and does not alter training populations in this stage.

**Expected files:** A feasibility analysis in `reports/experiments/<experiment_id>/`, a separate experimental script if approved, and tests that guarantee flags do not delete rows or enter predictive features. No clustering method is permitted. The Stage 2E feasibility decision is recorded in `reports/experiments/CAREWISE_STAGE_2E_ANOMALY_FEASIBILITY.md`; it recommends no detector until an actual review owner, workflow, and useful follow-up action are established.

**Behavior invariant:** Existing feed-error rules and training records stay unchanged. Anomaly candidates are review flags only; legitimate exotic vehicles must remain protected.

**Tests:** Synthetic known feed-error and legitimate-exotic cases; no row dropped by the scoring path; feature leakage; subgroup false-positive review.

**Expected outputs:** Precision/recall or reviewer agreement only if a defensible labeled review sample exists; otherwise a documented feasibility/no-go decision. Any unsupervised scores remain unvalidated indicators.

**Dependencies:** Tasks 1 and 3; human-reviewed label sample for supervised assessment.

**Acceptance criteria:** No clustering, no automatic exclusion, transparent flag reasons and separate sensitivity results; no production integration without explicit approval and independent evidence.

**Risks:** Rare but valid luxury cars, specialty trims and unusual mileage can be mislabeled. An anomaly score does not establish a feed error.

## Task 9 — Final integration and release review

**Stage / objective:** Integrate only approved candidate outcomes into the existing six-module interfaces and prepare a reproducible release record.

**Expected files:** Only after a separate approval: selected service/model artifact, integration tests, manifest and final evaluation report. Update the existing module/report docs as needed; do not redesign the architecture.

**Behavior invariant:** Keep the six modules, service contracts, seller-ask separation, evidence eligibility gates, and negotiated-offer state semantics. No artifact replacement until the release review passes.

**Tests:** Full targeted and integration suite in the locked environment, data/schema checksum verification, model artifact load and prediction contract, feature leakage tests, calibration checks and UI/backend boundary checks.

**Expected outputs:** One approved artifact with matching manifest, final test report, known limitations, and documented rollback to the frozen baseline.

**Dependencies:** All applicable prior tasks, successful independent evaluation and explicit release approval.

**Acceptance criteria:** No unexplained test or data discrepancy, all declared checks pass, final test has remained sealed until release evaluation, and claims match evidence.

**Risks:** A model metric improvement may not improve buyer utility or negotiation outcomes; keep decision-support language qualified and monitor performance after release.

## Recommended order and gates

1. Resolve data/timestamp provenance (Task 1).
2. Resolve target-encoder group leakage risk (Task 2) and lock the environment (Task 3).
3. Create split and metric contracts (Task 4); stop if no valid date history exists and do not label random CV as temporal.
4. Run Stage 2B comparisons only on development/validation data (Task 5); preserve final-test secrecy.
5. Continue with Stage 2C and Stage 2D under their own frozen protocols (Tasks 6–7).
6. Consider optional anomaly flags (Task 8) only with careful false-positive review.
7. Integrate and release only after independent final evaluation (Task 9).

**Next action:** Resolve the source revision/row discrepancy and obtain timestamp semantics; in parallel, prepare a small targeted test for group-aware TargetEncoder folds. Do not start candidate training until both evaluation data roles and the encoder leakage policy are settled.
