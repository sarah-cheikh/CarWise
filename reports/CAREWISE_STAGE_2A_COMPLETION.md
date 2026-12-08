# CareWise Stage 2A — Completion Report

**Date:** 2026-12-08
**Scope:** evaluation foundation Tasks 1–4 and final verification only. No Stage 2B model training, candidate comparison, production changes, or package installation.

## Delivered

1. **Data provenance:** added a bounded-memory inventory/audit script, versioned JSON, and provenance report. Four local Parquet files are recorded with schema, counts, byte size and SHA-256. The ten-row raw/processed delta and six-count feed-error delta remain explicitly unresolved. EUR conversion and the exact upstream snapshot/license linkage are unverified. Timestamp parsing is recorded without assigning unsupported event meanings.
2. **Group-aware encoding:** added a standalone, deterministic group-disjoint target-encoding candidate with training-only OOF mappings, inference transform, unseen-category handling, missing-group singleton policy and forbidden leakage columns. Existing model code, inference and artifact remain untouched.
3. **Reproducibility:** added validated experiment manifests, portable checksum references, run metadata, deterministic serialization and no-overwrite writing. The environment and missing dependencies are recorded; no lockfile was created because a fully verified lock could not be justified without changing/installing packages.
4. **Evaluation:** added development-only group CV assignments/manifests and standardized overall/segment metrics. Final verification found the original seed-42 manifest overlapped 210,969 rows with the seed-20261207 sensitivity-test partition. A separately versioned v2 manifest removes those groups; the original v1 manifest remains only as an untracked local audit artifact and must not be used. No final test set is claimed.

## Data and evaluation conclusions

The raw file contains 2,003,645 rows; `d2_cleaned.parquet` contains 2,003,635. The six-row difference in the documented feed-error counts and the ten-row population difference lack a row-level lineage record. The field is named `price_eur`, but local evidence does not establish currency conversion or completed transaction prices. `first_seen_at` and `last_verified_at` have undocumented semantics; `first_registration` is a vehicle attribute. The snapshot does not support a defensible future-market test, future unseen-listing claim, same-vehicle price tracking or longitudinal depreciation benchmark.

The corrected five-fold v2 development manifest contains 1,191,679 rows and 975,463 proxy groups. It starts from the historical seed-42 training subset and removes every group in the seed-20261207 sensitivity-test partition; historical calibration and test rows remain excluded. Its normalized listing group is an exact tuple proxy that includes asking price; it is not a physical vehicle ID and cannot keep the same car listed at different prices together. Use these folds only for internal development comparisons under that definition.

## Validation performed

- Focused `unittest` suite: 16 synthetic tests cover checksums/serialization, missing files/columns, timestamp parsing and reconciliation, fold isolation, validation-target exclusion, the row-wise leakage regression fixture, missing groups, unseen categories, manifest validation/no-overwrite, forbidden test-role splits, metric validation/intervals, low-support segments and time-semantics gating.
- `compileall` completed for the new/changed Python modules and tests; `git diff --check` and `git diff --cached --check` passed.
- Provenance inventory and development split manifests were generated without fitting models, calculating candidate metrics, or executing notebooks.
- `pytest` was not run because it is not installed; no packages were installed.

## Readiness decision

| Task | Status | Evidence and remaining limit |
|---|---|---|
| 1. Provenance and temporal fields | **Complete as an audit; source lineage remains unresolved.** | Inventory and limitations are reproducible. The unresolved evidence means no temporal benchmark is authorized. |
| 2. Group-aware encoding | **Complete as a tested experimental component.** | Synthetic isolation tests pass. No baseline/candidate model comparison or production promotion was performed. |
| 3. Reproducibility | **Partially complete.** | Manifest utility and runtime record exist; no dependency lock or clean-environment reproducibility test. |
| 4. Evaluation infrastructure | **Complete for development-only grouped CV.** | Corrected v2 excludes historical calibration/test rows and all sensitivity-test groups; no untouched final test or future-market evaluation exists. |

**Stage 2B readiness: GO WITH RESTRICTIONS.** Use only the corrected v2 manifest and fit preprocessing/encoders inside each fold's training rows. The exact upstream snapshot and lineage remain unresolved, the local environment has no tested dependency lock or clean-environment reproduction, and the group key is only a duplicate proxy. Keep findings to internal development evidence; the current data supports no temporal evaluation claim and no genuinely untouched final test set exists.
