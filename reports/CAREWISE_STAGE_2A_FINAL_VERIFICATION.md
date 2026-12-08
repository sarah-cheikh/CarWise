# CareWise Stage 2A — Final Verification and Stage 2B Readiness

**Verification date:** 2026-12-08
**Scope:** verification and correction of the development split manifest only. No model was trained, no notebook was run, and Stage 2B implementation was not started.

## A. Critical findings

The original module1-dev-groupcv-seed42 manifest did **not** exclude the seed-20261207 sensitivity test partition from its development rows. Replaying both recorded grouped splits against the checksummed d2_cleaned.parquet found **210,969 filtered rows** in both the seed-42 training partition and the seed-20261207 sensitivity test partition. That is **70.1551%** of the sensitivity test rows. The overlapping rows represented 172,205 normalized listing groups. The original v1 manifest is preserved in the local working tree for audit history, but it is not valid for future candidate selection and is excluded from the intended commit.

A corrected, separately versioned manifest was generated at reports/experiments/module1-dev-groupcv-seed42-v2/. It starts from the historical seed-42 filtered training rows and removes all groups present in the filtered seed-20261207 sensitivity test partition. It then assigns the remaining **1,191,679 rows and 975,463 groups** to five development folds. The generation script asserts the row counts, verifies no excluded sensitivity groups remain, and asserts the historical calibration and test indexes are absent. No historical or sensitivity test labels, predictions, metrics, or outcomes were used for model selection.

The normalized group is an exact (make, model, registration year, mileage, asking price) tuple proxy. It is not physical-vehicle identity and cannot guarantee that the same physical vehicle listed at a different price is separated across folds. Use the protocol only for duplicate-proxy-disjoint internal development comparisons.

The target price participates in this predefined grouping key and in the existing feed-error filter; it is not an estimator feature. For Stage 2B, fit all feature preprocessing and encoders only on each fold's training rows. The group-aware encoder's validation targets are used only for held-out scoring, never to fit that fold's encoding mappings.

## B. Verification results

| Stage 2A area | Result | Evidence |
|---|---|---|
| Dataset provenance and temporal fields | **Partially verified** | Local files, checksums, schemas, row counts and timestamp parsing are reproducible. Upstream revision, raw-to-processed row lineage, currency conversion and timestamp event semantics remain unverified. |
| Group-aware target encoding | **Verified** | Code inspection and four focused tests confirm fold-training-only target fitting, group-disjoint inner folds, deterministic missing-group singleton treatment, unseen-category fallback, schema consistency and forbidden-column guards. |
| Reproducibility manifests | **Partially verified** | Serialization, schema checks, missing package versions, portable checksums, dirty-state recording and exclusive no-overwrite writing passed focused tests. The environment is not pinned or reproduced in a clean environment. |
| Evaluation splits and metrics | **Verified with corrected v2 manifest** | Seed replay confirmed historical partition counts and exposed the sensitivity-test overlap. The v2 manifest removes those groups; fold assignment is deterministic and group-disjoint. Metric utilities validate inputs and intervals, mark low-support segments and leave existing public metric functions unchanged. |

Use only the corrected v2 manifest for candidate selection.

## C. Remaining limitations

### Blockers

There are no remaining split-isolation blockers for **internal development-only comparisons**, provided Stage 2B uses the v2 manifest and does not use the excluded historical or sensitivity test partitions.

### Limits on conclusions

- The local dataset cannot be tied to an immutable upstream revision; the raw/processed row delta is 10 and the feed-error count delta is 6, both unresolved.
- EUR conversion is not independently verified. The target is an advertised listing price, not a confirmed transaction price.
- Timestamp semantics and timezone are not established; no future-market or longitudinal claims are supported.
- The group proxy does not identify physical vehicles. Different-price listings of the same car may fall into different groups.
- No genuinely untouched final test set or independent future snapshot exists.
- The environment used Python 3.11.9, while several module notebooks record Python 3.13 metadata. pytest is unavailable, and no verified lockfile or clean-environment reproduction exists. No packages were installed.
- The existing scikit-learn target-encoder candidate is standalone and experimental; it has no model-performance evidence and was not promoted into production.

## D. Stage 2B readiness decision

**GO WITH RESTRICTIONS:** Stage 2B may begin with the corrected v2 development-only grouped CV protocol. Candidate training must use only the v2 development rows, fit all preprocessing and encoders within each fold’s training rows, and keep the historical calibration/test and seed-20261207 sensitivity-test groups excluded. No future-market, physical-vehicle-independent, or final-test performance claim is authorized from this data.

## E. Next action

Review and freeze the v2 split manifest, then write the candidate benchmark protocol before fitting any candidate model.

## F. Tests and checks

Focused tests were run in the requested order:

1. Group-aware encoder: **4 passed**, including a test that changes each validation fold's targets and confirms that fold's OOF encodings do not change.
2. Evaluation splits: **1 passed**.
3. Metrics: **4 passed**.
4. Experiment manifests: **3 passed**.
5. Provenance audit helpers: **4 passed**.

Total: **16 tests passed, 0 failed**. git diff --check and git diff --cached --check passed. JSON parsing, final-newline/trailing-whitespace checks, script import and Python compilation passed. No pytest, broad repository test suite, notebook, or model-training run was performed.

## G. Git integrity

- Branch: dev
- HEAD: 7edde346b256d0f7b0eb6b780a4ee7505ec6134b
- The production artifact models/hgbr_primary.joblib has the same Git object hash in the working tree and at HEAD: 4f25299b7a8554e7b39b0a2e29b3e2a7976e1822.
- At verification completion, nothing had been staged or committed; this report records the state before the later authorized publish request.
- The pre-existing CAREWISE_ML_AUDIT.md, reports/CAREWISE_STAGE_2A_EVALUATION_FOUNDATION.md, and reports/CAREWISE_STAGE_2A_IMPLEMENTATION_PLAN.md were preserved.
- Files changed during this verification: scripts/create_evaluation_manifest.py and tests/test_stage2a_evaluation_foundation.py; new v2 manifest.json and split_manifest.json; this verification report. Earlier Stage 2A working-tree changes remain present and unstaged.

No model training, notebook execution, dependency installation, push, or commit occurred.
