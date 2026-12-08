# CareWise Task 3 — Reproducibility and Experiment Manifests

**Audit date:** 2026-12-08

## Environment findings

The implementation environment used Python 3.11.9 on Windows, with numpy 2.3.5, pandas 2.3.3, pyarrow 26.0.1, scikit-learn 1.9.1, scipy 1.16.3 and joblib 1.6.0. `pytest` and `mlxtend` are not installed. No dependency was installed or changed for this work. The repository uses broad lower-bound dependency declarations rather than a tested lockfile; the checked-in notebooks also record Python 3.13 metadata. Thus, this is a recorded working environment, not a fully reproducible environment specification.

The new candidate uses scikit-learn's documented TargetEncoder `fit`/`transform` methods and explicit group folds. Its test was run on the installed scikit-learn 1.9.1. A fresh environment should pin and verify Python 3.11 plus the project's runtime dependencies before model experiments; notebook kernel metadata should be reconciled separately. Module 2's fresh mining workflow remains blocked on missing `mlxtend`; it is unrelated to the Stage 2A utilities.

## Manifest support

`src/evaluation/experiment_manifest.py` supplies:

- Runtime metadata with commit, dirty-state, Python/OS and selected package versions. Missing packages are represented as `null`; host names, environment variables and secrets are excluded.
- Portable, repository-relative dataset references with byte size and streaming SHA-256.
- An explicit schema separating `run_metadata` from `experiment_config`, with required keys for feature schema, target, split/group definitions, seeds, estimator, data references, report/artifact paths and limitations.
- Sorted deterministic JSON serialization and exclusive-create writes so an existing manifest is never silently replaced.

The corrected split manifest and corresponding experiment manifest are at `reports/experiments/module1-dev-groupcv-seed42-v2/`. They refer to the cleaned dataset by checksum and describe a development-only split that excludes the historical calibration/test rows and all groups in the seed-20261207 sensitivity-test partition; no estimator was fitted and no results were produced. A dirty working tree is truthfully recorded. Paths are repository-relative, not machine-specific. The earlier seed-42 manifest overlapped the sensitivity-test rows and is superseded.

## Limits

The helper records experiment configuration but cannot make a package set reproducible by itself. There is no lockfile, pytest is unavailable, and operating system plus package versions do not capture hardware, BLAS, or all transitive build details. The UTC creation time is intentionally run metadata, so two runs differ in that field even when the configuration is the same. Deterministic serialization means stable ordering/format for a given manifest object, not byte-identical manifests from distinct runs.
