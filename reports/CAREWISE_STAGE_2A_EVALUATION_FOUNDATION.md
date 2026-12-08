# CarWise Stage 2A — Evaluation Foundation and Experimental Readiness

**Audit date:** 2026-12-08
**Repository:** branch `dev`, HEAD `7edde34`
**Purpose:** Establish what the checked-in data, code, artifacts, reports, notebooks, and current Python environment support before further ML experiments.

## Executive finding

The repository has solid basic safeguards: price and metadata fields are excluded from Module 1 features, normalization and feature-building statistics are fit on training data, split conformal calibration is separate from estimator fitting, and the current grouped split asserts zero overlap of its generated `normalized_listing_group_id` values. The HistGradientBoostingRegressor remains a reasonable comparison baseline.

The project is **not ready to make a defensible future-market performance claim**. The current date fields cover only a short, single snapshot and their source semantics are undocumented. The raw and processed row counts differ by ten with no recorded reconciliation. The local data’s lineage to the mutable upstream dataset reference cannot be verified from the current public card. Most importantly, the model’s high-cardinality `TargetEncoder` cross-fitting is row-based: training calls do not pass listing groups to the encoder. Since repeated normalized listing groups remain inside the training partition, within-training group leakage through target encodings is a plausible, unquantified risk. This does not show that test groups cross the train/calibration/test boundary; it means that the existing group-overlap assertion does not also establish group-safe encoder folds.

The historical test partition has been used for candidate and ablation comparisons. The later seed `20261207` split is explicitly a post-selection sensitivity run on the same dataset. **No genuinely untouched final test set or independent external validation is present.** Do not use either historical result as a pristine final estimate.

No training, candidate comparison, notebook execution, or test suite run was performed in this Stage 2A audit. No source, data, notebook, dependency, or model artifact was modified.

## 1. Scope and sources inspected

Inspected the implementation under `src/data/`, `src/features/`, `src/models/`, `src/evaluation/`, `src/services/`, relevant tests, configuration, reports and saved metrics; read `CAREWISE_ML_AUDIT.md`, `reports/MODULE1_EXPERIMENT_LOG.md`, `docs/IMPLEMENTATION_NOTES.md`, `data/README.md`, and `README.md`; and reviewed the six module notebooks and both data-preparation notebooks without executing them. Parquet schemas and metadata were read. A prior repository data audit notebook’s recorded outputs were checked for row-level duplicate and timestamp summaries.

An attempted full-file timestamp conversion and group-by scan exceeded a reasonable lightweight-audit time and was stopped. The timestamp facts below therefore combine Parquet metadata with the checked-in notebook’s recorded raw-data scan; no new full-data group-linkage or timestamp aggregation is claimed.

## 2. Data, timestamps, and temporal-evaluation feasibility

### Local data inventory and discrepancies

| File | Observed dimensions | Role / finding |
|---|---:|---|
| `data/raw/train-00000-of-00001 (1).parquet` | 2,003,645 rows × 26 columns; 78,681,600 bytes | Local raw D2 file. |
| `data/processed/d2_cleaned.parquet` | 2,003,635 rows × 33 columns; 129,523,485 bytes | Module 1 training input. |
| `data/processed/module2_transactions.parquet` | 1,639,534 rows | Saved Module 2 transactions. |
| `data/processed/similarity_pool.parquet` | 1,639,534 rows | Saved Module 3 pool and Module 4 support reference. |

The raw-to-processed difference is **10 rows** and **7 additional processed columns**. `data/README.md` explicitly says the difference is not reconciled. The raw snapshot produces 89 feed-error flags while the processed training source produces 83; the six-flag difference is also not explained by a reproducible raw-to-processed manifest. `notebooks/data_preparation/02_cleaning_and_preprocessing.ipynb` shows normalization preserving all 2,003,645 raw rows in its in-memory view and separately validates the 2,003,635-row processed input; it does not write that processed file. The exact upstream transformation that yielded the checked-in processed Parquet therefore remains unestablished.

The local raw schema labels the target `price_eur`, and the project treats it as EUR. There is no separate currency column and no observed currency-conversion step in the inspected preprocessing path. The EUR assumption is consistent with the column name, but actual source-currency conversion has not been independently verified.

`data/README.md` identifies the upstream source as the KTHESAT European-used-cars dataset. The current [public dataset card](https://huggingface.co/datasets/KTHESAT/european-used-cars-100k-sample) shows a 200K-row viewer and schema that does not include the local `first_seen_at` or `last_verified_at` fields. That differs from the local 2.0M-row, 26-column file. The card is a mutable reference, not a pinned revision or proof of the local file’s lineage. Record the exact source URL/revision, retrieval date, source-file checksum, license, and transformation manifest before treating provenance as reproducible.

### Available date columns and meaning

The local raw Parquet has `first_seen_at`, `last_verified_at`, and `first_registration`; processed data also has `first_registration_date`. The raw fields `first_seen_at` and `last_verified_at` are string-valued; processed versions are timestamp typed. `first_registration` is a vehicle-registration attribute and is **not** a listing timestamp. The preparation audit notebook parses those three raw fields, but its generic parser recognizes only 2,540 `first_registration` values, so that number should not be treated as a full invalid-date count; mixed registration formats and the production parser differ.

Recorded raw scan results in `notebooks/data_preparation/01_dataset_audit.ipynb`, cell 7 (zero-based):

- `first_seen_at`: 2,003,645 valid parses (no nulls or parse failures in this scan); range **2026-09-20 21:49:33 UTC through 2026-10-15 03:12:29 UTC**.
- `last_verified_at`: 1,959,855 valid parses, leaving 43,790 missing values (2.19%); range **2026-10-04 18:20:40 UTC through 2026-10-15 03:12:29 UTC**.
- `first_registration`: only 2,540 values parsed by the notebook’s generic parser; observed range 2016-02-26 through 2025-10-29. This is not a listing-publication date.

The date labels and the notebook’s section title describe collection/verification times, but no source data dictionary or extraction code verifies whether they are original listing publication times, first crawler observation, or another upstream event. The public dataset card currently does not document these fields. There is also no second longitudinal snapshot, timestamped target-price history, or same-vehicle identity trail. Thus a chronological split of this file could at most be an **exploratory split by an unverified observation-time field over about 25 days**. It cannot support a defensible claim about future market performance or historical ask-at-publication prediction. The `last_verified_at` field is even more clearly a verification/collection marker by name and has a shorter coverage window; it should not be substituted as publication time.

### Temporal split proposal

**Decision for current files: do not create or report a temporal benchmark from this snapshot.** First verify timestamp semantics and acquire repeated, versioned snapshots with the price value recorded as of each timestamp. Choose a split horizon matching the intended deployment period and covering meaningful market/seasonal variation; the present 25-day span cannot do that.

For a sufficiently long, provenance-verified future dataset, use chronological blocks sized initially by unique split-group counts, approximately:

| Partition | Initial share | Role |
|---|---:|---|
| Earliest training period | 60% | Fit preprocessing and candidate estimators. |
| Later calibration period | 15% | Fit interval calibration only after the candidate is frozen. |
| Later validation period | 10% | Candidate/model-selection and diagnostic comparison; this partition is consumed by selection. |
| Latest final test period | 15% | One final evaluation after all choices are frozen. |

These are **planning shares, not approved cut dates**. They retain a large training period, a calibration volume comparable to the existing ~300K-row calibration split, an explicit validation partition, and a substantial sealed test. Establish actual date boundaries only after plotting period counts, target availability and unique groups; if any block has too few distinct eligible groups, extend the collection period instead of forcing the boundary. Since model selection on validation can overfit it, the final test remains the only final estimate. Calibration occurring before validation will also expose temporal calibration drift; its coverage must be reported on validation and final test.

For chronology plus group isolation, define the prediction estimand first. If evaluating future **unseen listing groups**, keep every verified group wholly in one partition; groups spanning a cut should be purged from earlier blocks or assigned consistently, and the resulting counts/losses reported. This does not evaluate predicting a later price for the same car. If evaluating same-car future trajectories, reliable persistent vehicle identity and time-stamped repeated targets are prerequisites, which current data does not provide.

If timestamp semantics remain unknown or data collection cannot be extended, the strongest available development alternative is grouped cross-validation confined to a development pool, with all feature fitting inside each fold. Those results remain internal exploratory evidence. Since the historical test partition has already been used, final evaluation still requires genuinely new data or a future snapshot.

## 3. Listing identity, duplicates, and leakage

### What the current grouping protects

`src/data/clean_and_normalize.py::assign_listing_groups` creates `normalized_listing_group_id` from exact `(make_clean, model_clean, reg_year, mileage_km, price_eur)` keys when all keys are present. Incomplete keys get individual singleton IDs. `src/data/splits.py::grouped_train_cal_test_split` uses `GroupShuffleSplit` and `assert_no_group_overlap` verifies these generated IDs do not cross the current train/calibration/test partitions. The saved Module 1 experiment describes 1,639,617 groups before filtering and zero overlap. `notebooks/data_preparation/02_cleaning_and_preprocessing.ipynb`, cell 5 (zero-based), replays the split and invokes the assertions.

The Module 2 saved audit reports that after excluding 83 verified feed errors, representative selection reduces 2,003,552 rows to 1,639,534 transactions: 364,018 rows collapsed (18.1686%). This is direct evidence that many rows share the exact representative-selection key. In the processed Parquet, `listing_group_id` is also repeated (340,961 rows beyond first occurrences in the prior selected-column scan); Module 1 recomputes its normalized key rather than using that field as a model feature. The raw source has no `listing_group_id` column.

The data-preparation notebook reports **0 exact duplicate raw rows and 0 repeated raw listing IDs** (cell 3 output); the IDs therefore distinguish records in this snapshot, but do not identify a physical vehicle across ads or snapshots.

### What remains possible

- Same make/model/year/mileage with changed price gets a different normalized group because price is in the grouping key. Such changed-price reposts may cross splits.
- Same physical car with rounded/updated mileage, altered make/model text, missing values, or an edited price can evade exact-key grouping. `source_site` and unique listing `id` do not supply a persistent vehicle ID.
- Conversely, different fleet/demo cars with identical key values, including price, are merged conservatively into one split group. This can reduce effective independence but does not prove those records are one vehicle.
- The processed Parquet’s `listing_group_id` semantics and its relationship to freshly recomputed `normalized_listing_group_id` are not documented. The group-generation code and resulting training split are clearer than the historical processed field’s provenance.
- No exhaustive scan of approximate cross-listing candidates was run in this stage; the number of cross-split physical-car overlaps cannot be quantified.

### Additional target-encoding leakage risk

`src/models/baselines.py::build_hgbr_pipeline` uses `TargetEncoder(cv=5, random_state=42)` for high-cardinality `make_clean` and `model_clean`. `train_price_models.py::_evaluate_model_suite_entry` calls `model_obj.fit(X_train, y_train)` without passing groups; GroupKFold is used separately for OOF smearing but not for the estimator’s internal target-encoder folds. In the inspected scikit-learn 1.9.1 implementation, `TargetEncoder.fit_transform` cross-fits by the configured CV splitter and accepts group routing only when groups are explicitly routed; this pipeline call does not route groups. Because many normalized groups have multiple rows in training, rows from the same normalized listing group can contribute target values to one another’s encoder folds. This is a **credible within-training target-encoding leakage risk**, distinct from the train/calibration/test group-overlap guard. Its actual metric effect was not measured. It should be resolved or bounded before treating future model comparisons as scientifically clean. Do not infer from this finding that seller asking price is a direct model feature; `price_eur` remains excluded from `X`.

### Group-separation policy for future evaluation

Use available verified persistent entity IDs if acquired. Until then:

1. Preserve the current exact-key grouping only as a documented duplicate-proxy safeguard; never call it physical-car isolation.
2. Add pre-split overlap audits for raw ID, exact normalized key, and candidate near-duplicate links using fields actually available. Manually review a sample and report false-link/missed-link risk. Do not treat city, platform, or a model name alone as vehicle identity.
3. Keep all rows for a confirmed group in one partition. For temporal splits, document how groups spanning boundaries are handled and report purged rows/groups.
4. Make target-encoder cross-fitting group-aware (or otherwise prevent grouped repeats from crossing encoder folds), with a synthetic regression test proving that no group crosses encoder train/validation folds. Confirm the supported scikit-learn API and metadata routing explicitly.
5. Report both row counts and group counts. Row-weighted metrics can overrepresent groups with many repeated listing records.

## 4. Current Module 1 evaluation status

### Verified implementation

- `src/models/train_price_models.py::run_module1` loads `d2_cleaned.parquet`, normalizes it, computes feed-error flags, then makes a 70/15/15 random grouped split using seed 42.
- Candidate estimators are fit on training rows. Calibration predictions are generated on `cal_filt`, and `SplitConformalRegressor(alpha=0.10)` is fit there; each candidate is evaluated on `test_filt`. The same test partition is also used for the saved candidate comparison, source-site and imputation ablations, and filtered/unfiltered sensitivity (`train_price_models.py`, model suite and sensitivity sections). The final test information has therefore been consumed for model selection/comparison.
- `CarWiseFeatureBuilder.fit_transform` is called on training data; calibration/test use `transform`. Its forbidden columns include `price_eur`, `log_price`, `previous_price_eur`, `price_evaluation`, identifiers, timestamps and group metadata (`src/features/build_features.py`, `src/data/schema.py`). `CarWiseService._feature_only_vehicle` removes seller-ask input keys before inference. These protections should remain invariant.
- HistGBR’s target encoder does perform cross-fitting, which is useful, but the current fit path is not group-aware as described above. Ordinary target-encoder cross-fitting alone does not prove group leakage is absent.
- OOF smearing uses `GroupKFold` on training rows, but it does not make the estimator’s separate internal TargetEncoder folds group-aware.

### Evidence classification

| Evidence class | Available evidence | Legitimate use |
|---|---|---|
| Historical benchmark | Seed-42 70/15/15 grouped split; five candidate models and several ablations were compared on the same `test_filt`. | Historical reference only; not a final unbiased estimate after selection. |
| Validation evidence | No distinct saved model-selection validation partition is present in the current Module 1 workflow. Historical test was used for selection. | Existing test results cannot be relabeled as validation after the fact. For exploratory next-stage comparisons, use development-only grouped CV and label as internal evidence. |
| Final test evidence | The historical test partition is consumed. Seed `20261207` evaluates the frozen selected HistGBR on a new random group split of the same dataset, but project documentation correctly labels it post-selection sensitivity, not pristine or external. | Sensitivity to a different split only; not a genuinely untouched final test. |
| External validation | No D1/D3 dataset or independent market source is present in this checkout. | None. |

The historical report’s marginal 90% coverage does not guarantee coverage for mileage, price, country, make/model, missing-feature, or time segments. Historical reported coverage is especially weak for >300k km mileage (56.13%), €100k+ asking-price band (77.29%), and <€10k band (76.40%). The seed-20261207 report continues to show 56.62% coverage above 300k km and 75.41% at €100k+. The intervals are constant-width in log space; these tail results are the reason uncertainty must be reviewed by segment.

## 5. Standard evaluation report for future experiments

Use the same locked test observations and feature schema for every candidate. Select models and features only on training/development/validation data. Calibrate intervals on a separate calibration partition after candidate selection or as a documented candidate-specific protocol. Open the final test only after all choices, thresholds and metrics are frozen. Save per-row predictions and errors with a stable row/group key in a restricted result artifact, plus an aggregate report; never use test outcomes to revise the pipeline.

### Overall metrics

Report the following for the same prediction definition (`exp(pred_log)` is currently the conditional-median EUR estimate):

| Metric | Why report it | Limitation / interpretation |
|---|---|---|
| MAE (EUR) | Typical absolute price error in a buyer-readable scale. | Weights every euro equally; a few very high-priced vehicles can dominate. |
| RMSE (EUR) | Highlights large misses and costly tail errors. | More sensitive than MAE to outliers and data/label anomalies. |
| Median absolute error (EUR) | Robust central absolute error. | Hides tail severity; use beside RMSE/upper quantiles. |
| MAE and RMSE in log-price | Scale-relative multiplicative error perspective across price ranges. | Must state log target and the back-transform interpretation; not euros. |
| R² in log-price | Relative fit against a constant log-price mean baseline. | Can look strong on a concentrated target and does not measure calibration or euro error. |
| Relative error | Report MdAPE plus sMAPE `2 × |prediction − actual| / (|prediction| + |actual|)` (as a percent); also show WAPE `sum(abs error)/sum(actual)` for aggregate scale. | MAPE/MdAPE divide by the actual price and become large/unstable for low-priced cars; do not silently cap or drop them. Report low-price slices separately. sMAPE is bounded from 0% to 200% for positive prices but can be hard to interpret; WAPE emphasizes expensive vehicles. |
| Prediction interval coverage | Report target level, empirical marginal coverage, and an uncertainty interval around the observed coverage. | Marginal coverage does not imply conditional or subgroup coverage. Row-level binomial intervals may be too narrow when rows cluster; use group-aware resampling where possible. |
| Interval width | Report median and mean width in EUR and median relative width. | Narrower is not better without coverage; report jointly with coverage and by segment. |

Retain smearing-corrected conditional-mean metrics separately if the product chooses to report the mean. Do not mix those errors with median predictions or with interval endpoints produced around `exp(pred_log)`.

### Predefined segment report

Before the next experiment, freeze segment bins and produce for every segment: row count, distinct known group count, MAE EUR, RMSE EUR, median absolute error EUR, MdAPE/sMAPE, interval coverage with confidence interval, median and mean interval width EUR, and relative width. For sparse cells show counts and an “insufficient sample” status, not a ranked conclusion.

| Dimension | Suggested frozen slices |
|---|---|
| Country | ISO seller-country code. Combine only in a declared region roll-up; keep individual countries when support permits. |
| Vehicle age | Reuse prepared age bins (0–1, 2–3, 4–5, 6–7, 8+ years) or freeze a documented alternative before test. |
| Mileage | Reuse current bins, including missing, >300k and 200k–300k tails. |
| Asking-price range | Reuse current bands (<€10k, €10k–20k, €20k–35k, €35k–60k, €60k–100k, ≥€100k), explicitly tagged retrospective because price defines the segment. Never feed this feature to the estimator. |
| Make/model | Report common makes and make-model pairs only when the minimum support rule is met; publish “other/rare” count separately, not as a homogeneous performance claim. |
| Missing-feature status | At minimum mileage missing, power missing, either missing, and all primary features present. Missingness is an observable evaluation slice. |
| Time period | Month/quarter or snapshot wave after timestamp meaning and multiple snapshots are verified. No time metric is valid from an unverified timestamp label. |

Use **at least 500 distinct evaluation groups per reported segment** as the initial minimum, and also show rows. At 500 independent Bernoulli outcomes, a 90% coverage estimate has an approximate 95% margin of error of ±2.6 percentage points; dependence and unequal group sizes reduce effective sample size, so 500 is a reporting floor, not a guarantee. Below the floor, report the count and mark metrics exploratory/suppressed; show group-aware confidence intervals for all coverage claims. Avoid testing dozens of tiny make/model slices and reporting only favorable ones.

The current `evaluate_segments` has `min_n=500` but filters rows by row count, omits under-threshold cells, and does not return EUR RMSE or mean interval width. Its feature is a starting point, not the complete standard above. Country, age/year, mileage, price band, fuel, make and platform exist in some form; model, missing-power status and time period need explicit additions. Determine top makes only from training data, as the current code now does.

### Calibration protocol

For each candidate frozen before calibration, use one calibration partition disjoint from fitting and model selection. Report marginal coverage and width on validation and once on final test, plus the predefined ex-ante segments (country, age, mileage, make/model support, missingness, time). Price-band coverage is allowed only as a retrospective diagnostic. Do not state that split conformal guarantees conditional coverage. Include subgroup sample counts and coverage intervals; examine both high- and low-price tails and high mileage, which are already known failure segments. If a calibration method is changed, compare coverage/width on validation and reserve the final test for one frozen report.

## 6. Data provenance and artifact manifest design

Current filtering is deterministic in code: `identify_verified_feed_errors` marks price exactly €999,999 and non-exotic prices above €1,000,000, while exempting recognized exotic/hypercar makes/models. This removes 83 rows from the processed source used for the historical run; it is a rule-based, documented population choice, not a universal outlier definition. Raw data contains extreme values (raw max €123,456,789; prior price max €9,999,999; mileage max 40,000,362 in the preparation notebook). Do not apply generic IQR deletion; preserve source rows and report sensitivity to documented filtering. Some other input-range rules mask invalid horsepower, mileage and old-year zero-mileage in working copies.

No source checksum/version, raw-to-processed transformation output, artifact manifest, or environment lock was found in the audited paths. The joblib artifact stores the feature builder, estimator, conformal object and smearing factor, but artifact contents alone do not identify its exact source file version, code commit, runtime, or training run. This should be fixed for new experiment artifacts without rewriting the existing artifact.

Recommended future manifest: one JSON file per experiment, stored beside—not inside or over—the saved model, e.g. `reports/experiments/<experiment_id>/manifest.json`; point from the artifact filename to that record. Include:

- experiment ID and UTC training timestamp;
- source URI, exact upstream revision/retrieval date, local filename, byte size and SHA-256 for raw and processed data;
- raw-to-processed transformation version, row counts before/after each filter, exact filter rules, target/currency assumption and license reference;
- Git commit and dirty-tree flag;
- Python, OS, NumPy, pandas, PyArrow, SciPy and scikit-learn versions plus lockfile hash;
- feature schema/version and explicit forbidden-input list;
- split ID, ordered date windows if valid, group key/definition, row and group counts, seeds, purges and overlap assertions;
- model class/parameters, encoder CV splitter and group-routing config, calibration alpha/quantile and any smearing procedure;
- metric report/prediction artifact paths, selection history, warnings and claim classification (exploratory/validation/final/external).

Keep immutable manifests/results separate from mutable `models/hgbr_primary.joblib`; never overwrite a prior run’s reports to present a new experiment.

## 7. Environment and reproducibility

The current `python` is **3.11.9**. Observed installed versions are NumPy 2.3.5, pandas 2.3.3, scikit-learn 1.9.1, PyArrow 26.0.1, SciPy 1.16.3, Jupyter 1.1.1 and ipykernel 7.4.0. `pytest` and `mlxtend` are not installed in this interpreter, even though `requirements.txt` declares `pytest>=8.0` and `mlxtend>=0.23`. No dependency installation or dependency-file change was made; tests and fresh FP-Growth mining were not run.

`requirements.txt` contains lower bounds rather than a lock. Module notebooks 01, 02, 03, 05 and 06 record Python 3.13 in notebook metadata; Module 4 and data-preparation notebooks have incomplete version metadata. This differs from the current Python 3.11.9 runtime. Scikit-learn 1.9.1 also documents the configured TargetEncoder `random_state` behavior as deprecated in favor of a supplied CV splitter; exact behavior and warnings may change across the broad `scikit-learn>=1.5` range. A clean reproduction requires a locked supported environment and a documented notebook kernel.

Seeds are explicit in the main grouped split (42), the frozen primary resplit (20261207), and similarity validation scripts (20261206 / 4217). Determinism is helpful but does not replace file checksums, version pins, validation isolation or independent data. Tests exist, including `tests/test_module1_models_and_conformal.py`, `tests/test_preprocessing_pipeline.py`, `tests/test_module2_association_rules.py` and `tests/test_similarity_engine.py`, but they were not run; current interpreter lacks pytest.

## 8. Stage 2A readiness decision and unresolved questions

**Ready for carefully labeled internal experimentation only after the target-encoding fold risk is addressed. Not ready for a clean final performance claim.** Current model and module architecture can remain intact; this audit does not recommend replacing the HistGBR or changing production inference.

Unresolved before a new final evaluation:

1. What source snapshot/revision produced the local 2.0M-row file, and why do its schema/scale differ from the currently linked card?
2. Why are ten rows absent from the processed Parquet and why do raw and processed feed-error counts differ by six?
3. Does `first_seen_at` represent crawler observation, listing publication, or another event, and how is price tied to that timestamp?
4. What is the provenance of processed `listing_group_id`, and can any additional stable listing or vehicle identifier be recovered lawfully?
5. Does group-aware TargetEncoder cross-fitting materially change results? This was not measured. The audit found a mechanism for potential within-training group leakage that should be tested before model comparison.
6. Can the project acquire later snapshots or independent market data to create an untouched final evaluation set?
7. Which Python/scikit-learn version is the supported artifact and notebook environment, and can the complete test suite be installed/reproduced from a lock?

## 9. Evidence references

- `src/data/clean_and_normalize.py::assign_listing_groups`, `clean_and_normalize` — exact tuple grouping, singleton fallback, timestamp parsing and data cleaning.
- `src/data/splits.py::grouped_train_cal_test_split`, `assert_no_group_overlap` — current random grouped split and generated-group assertion.
- `src/models/train_price_models.py::run_module1`, `_evaluate_model_suite_entry` — training-only feature fitting, calibration, candidate/test comparisons and ungrouped estimator `.fit` call.
- `src/models/baselines.py::build_hgbr_pipeline` — target-encoder `cv=5`; `src/features/build_features.py` and `src/data/schema.py` — target/metadata exclusions and feature contract.
- `src/evaluation/conformal.py` — marginal split-conformal quantile and no conditional guarantee; `src/evaluation/metrics.py` — overall and segment metric fields.
- `notebooks/data_preparation/01_dataset_audit.ipynb`, cells 1, 3, 6–8 — raw schema, exact duplicates/IDs, dates, row discrepancy and target caveats.
- `notebooks/data_preparation/02_cleaning_and_preprocessing.ipynb`, cells 1, 4–5 — raw in-memory normalization and reproducible processed-source split assertion.
- `reports/MODULE1_EXPERIMENT_LOG.md`, `reports/results/metrics/module1_resplit_sensitivity_seed_20261207.json`, `reports/results/tables/module1_resplit_sensitivity_segments_seed_20261207.csv` — consumed historical test and post-selection sensitivity evidence.
- `reports/results/metrics/module2_preparation_audit.json` — representative selection and group reduction counts.
- `data/README.md`, `requirements.txt`, `CAREWISE_ML_AUDIT.md` — local provenance claim, declared dependencies and earlier audit context.
- The current public dataset card linked in `data/README.md` was checked on 2026-12-08; it does not document the local timestamp fields or a pinned file revision: [KTHESAT dataset card](https://huggingface.co/datasets/KTHESAT/european-used-cars-100k-sample).
