"""Fit and validate the reusable M8 Configuration A artifact.

Only frozen development folds 1 and 2 are used for fitting. Fold 0 is used
strictly for parity checking against the completed M8 experiment.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import joblib
import numpy as np
import pandas as pd
import scipy
import sklearn
from sklearn.ensemble import IsolationForest
from scipy.stats import spearmanr

from src.evaluation.module1_stage2b_runner import load_frozen_development
from src.evaluation.module8_dev_isolation_forest import (
    CONTAMINATIONS,
    EXPERIMENT_COLUMNS,
    MODEL_CONFIGS,
    ROLE_FOLDS,
    SEED,
    _FeatureEncoder,
    _training_score_thresholds,
)
from src.evaluation.module8_inference_artifact import (
    ARTIFACT_VERSION,
    CONFIGURATION_ID,
    RAW_FEATURES,
    score_configuration_a,
    validate_artifact,
)

EXPERIMENT_ID = "module8-dev-isolation-forest-20261210T114859Z"
FOREST_CONFIG = {
    "n_estimators": 200,
    "max_samples": 256,
    "contamination": "auto",
    "bootstrap": False,
    "random_state": SEED,
    "n_jobs": -1,
}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe(value: Any) -> Any:
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value) if np.isfinite(value) else None
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, Path):
        return str(value)
    raise TypeError(type(value).__name__)


def build_artifact(root: str | Path = PROJECT_ROOT, artifact_path: str | Path | None = None,
                   output_dir: str | Path | None = None, *,
                   allow_score_differences: bool = False) -> tuple[Path, Path]:
    root = Path(root).resolve()
    experiment_dir = root / "reports" / "experiments" / EXPERIMENT_ID
    experiment_metadata = json.loads((experiment_dir / "run_metadata.json").read_text(encoding="utf-8"))
    if experiment_metadata.get("status") != "completed":
        raise ValueError("the reference M8 experiment is not marked completed")
    if experiment_metadata.get("seed") != SEED or experiment_metadata.get("fold_roles") != ROLE_FOLDS:
        raise ValueError("reference experiment seed or fold roles differ from the M8 implementation")
    if experiment_metadata.get("model_configurations", {}).get("specification_only") != MODEL_CONFIGS["specification_only"]:
        raise ValueError("reference Configuration A feature policy differs from the current implementation")
    source_hash = experiment_metadata.get("source_sha256", {}).get("src/evaluation/module8_dev_isolation_forest.py")
    if source_hash and _sha256(root / "src/evaluation/module8_dev_isolation_forest.py") != source_hash:
        raise ValueError("M8 experiment implementation differs from the source used by the reference run")

    frozen = load_frozen_development(root)
    for key, actual in (("dataset_sha256", frozen.dataset_sha256),
                        ("manifest_sha256", frozen.manifest_sha256),
                        ("split_manifest_sha256", frozen.split_manifest_sha256),
                        ("fold_assignment_sha256", frozen.split_manifest["fold_assignment_sha256"])):
        if experiment_metadata.get(key) != actual:
            raise ValueError(f"frozen {key} differs from the reference M8 run")
    missing = sorted(set(EXPERIMENT_COLUMNS) - set(frozen.frame.columns))
    if missing:
        raise KeyError(f"frozen development population lacks M8 columns: {missing}")

    assignments = np.asarray(frozen.assignments)
    train = frozen.frame.loc[np.isin(assignments, ROLE_FOLDS["training"]), EXPERIMENT_COLUMNS].copy()
    candidates = frozen.frame.loc[np.isin(assignments, ROLE_FOLDS["candidate_test"]), EXPERIMENT_COLUMNS].copy()
    if len(train) != experiment_metadata["population_rows"]["training"]:
        raise ValueError("reconstructed training row count differs from the reference experiment")
    if len(candidates) != experiment_metadata["population_rows"]["candidate_test"]:
        raise ValueError("reconstructed candidate row count differs from the reference experiment")
    train_groups = set(train.normalized_listing_group_id)
    candidate_groups = set(candidates.normalized_listing_group_id)
    if train_groups & candidate_groups:
        raise AssertionError("training and candidate normalized groups overlap")

    saved_results = pd.read_csv(experiment_dir / "anomaly_results.csv", usecols=[
        "id", "normalized_listing_group_id", "specification_only_anomaly_score",
    ])
    if not np.array_equal(candidates.id.astype(str).to_numpy(), saved_results.id.astype(str).to_numpy()):
        raise ValueError("reconstructed candidate order/identities differ from saved experiment results")
    if not np.array_equal(candidates.normalized_listing_group_id.astype(str).to_numpy(),
                          saved_results.normalized_listing_group_id.astype(str).to_numpy()):
        raise ValueError("reconstructed candidate groups differ from saved experiment results")

    encoder = _FeatureEncoder()
    train_matrix = encoder.fit_transform(train, price_aware=False)
    forest = IsolationForest(**FOREST_CONFIG)
    forest.fit(train_matrix)
    train_scores = -forest.score_samples(train_matrix)
    thresholds = _training_score_thresholds(train_scores)
    del train_matrix, train_scores

    candidate_matrix = encoder.transform(candidates, price_aware=False)
    candidate_scores = -forest.score_samples(candidate_matrix)
    expected_scores = saved_results.specification_only_anomaly_score.to_numpy(dtype=float)
    differences = np.abs(candidate_scores - expected_scores)
    parity = {
        "candidate_rows_compared": int(len(candidate_scores)),
        "max_absolute_difference": float(differences.max(initial=0.0)),
        "mean_absolute_difference": float(differences.mean()) if len(differences) else 0.0,
        "exact_match_count": int(np.equal(candidate_scores, expected_scores).sum()),
        "spearman_rank_correlation": float(spearmanr(candidate_scores, expected_scores).statistic),
        "rtol": 1e-12,
        "atol": 1e-12,
        "passed": bool(np.allclose(candidate_scores, expected_scores, rtol=1e-12, atol=1e-12)),
        "score_differences_allowed_for_runtime_compatibility": bool(allow_score_differences),
        "score_semantics": "negative Isolation Forest score_samples; larger means more unusual; not probabilities",
    }
    if not parity["passed"] and not allow_score_differences:
        raise AssertionError(f"Configuration A candidate-score parity failed: {parity}")

    artifact = {
        "artifact_version": ARTIFACT_VERSION,
        "configuration_id": CONFIGURATION_ID,
        "uses_advertised_price": False,
        "feature_policy": {
            "features": MODEL_CONFIGS["specification_only"],
            "raw_input_schema": list(RAW_FEATURES),
            "description": "vehicle and listing-context unusualness; seller_country included; advertised price excluded",
        },
        "feature_encoder": encoder,
        "isolation_forest": forest,
        "ordered_feature_schema": list(encoder.feature_names),
        "forest_configuration": FOREST_CONFIG,
        "seed": SEED,
        "training_score_thresholds": thresholds,
        "threshold_status": "unapproved_for_serving; metadata only; no inference flag is produced",
        "training_population": {
            "experiment_id": EXPERIMENT_ID,
            "folds": ROLE_FOLDS["training"],
            "rows": int(len(train)),
            "groups": int(train.normalized_listing_group_id.nunique()),
            "dataset_sha256": frozen.dataset_sha256,
            "manifest_sha256": frozen.manifest_sha256,
            "split_manifest_sha256": frozen.split_manifest_sha256,
            "fold_assignment_sha256": frozen.split_manifest["fold_assignment_sha256"],
        },
        "candidate_validation_population": {
            "folds": ROLE_FOLDS["candidate_test"],
            "rows": int(len(candidates)),
            "groups": int(candidates.normalized_listing_group_id.nunique()),
        },
        "experiment_id": EXPERIMENT_ID,
        "dependency_versions": {
            "python": sys.version,
            "platform": platform.platform(),
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "scipy": scipy.__version__,
            "scikit_learn": sklearn.__version__,
            "joblib": joblib.__version__,
        },
    }
    validate_artifact(artifact)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output_dir = Path(output_dir) if output_dir else root / "reports" / "experiments" / f"module8-inference-artifact-{stamp}"
    output_dir.mkdir(parents=True, exist_ok=False)
    artifact_path = Path(artifact_path) if artifact_path else root / "models" / "module8_configuration_a_v1_carwise_sklearn_1_9_1.joblib"
    if artifact_path.exists():
        raise FileExistsError(f"refusing to overwrite existing artifact: {artifact_path}")
    joblib.dump(artifact, artifact_path, compress=3)

    # Exercise deserialization and the public one-vehicle scoring boundary on
    # the saved artifact, then record whole-fold parity evidence.
    from src.evaluation.module8_inference_artifact import load_artifact
    loaded = load_artifact(artifact_path)
    valid_rows = candidates.head(3)
    valid_scores = [score_configuration_a(loaded, row.to_dict()) for _, row in valid_rows.iterrows()]
    if not np.isfinite(valid_scores).all():
        raise AssertionError("representative valid vehicle inputs did not return finite scores")
    base_vehicle = candidates.iloc[0].to_dict()
    optional_missing_vehicle = dict(base_vehicle)
    for column in ("mileage_km", "power_hp", "fuel", "transmission", "body_type", "seller_country"):
        optional_missing_vehicle[column] = None
    optional_missing_score = score_configuration_a(loaded, optional_missing_vehicle)
    unseen_vehicle = dict(base_vehicle)
    unseen_vehicle.update({
        "make": "M8 Unseen Make", "model": "M8 Unseen Model", "fuel": "M8 Unseen Fuel",
        "transmission": "M8 Unseen Transmission", "body_type": "M8 Unseen Body", "seller_country": "ZZ",
    })
    unseen_category_score = score_configuration_a(loaded, unseen_vehicle)
    price_currency_vehicle = dict(base_vehicle)
    price_currency_vehicle.update({"price_eur": 1e12, "asking_price": -1, "currency": "XYZ", "currency_code": "XXX"})
    price_currency_invariant = score_configuration_a(loaded, price_currency_vehicle) == score_configuration_a(loaded, base_vehicle)
    if not price_currency_invariant:
        raise AssertionError("advertised price or currency changed the Configuration A score")
    invalid_input_checks = []
    for name, vehicle in (
        ("malformed_mileage", {"make": "Toyota", "model": "Corolla", "mileage_km": "bad"}),
        ("missing_make", {"model": "Corolla"}),
        ("negative_mileage", {"make": "Toyota", "model": "Corolla", "mileage_km": -1}),
    ):
        try:
            score_configuration_a(loaded, vehicle)
        except (TypeError, ValueError) as exc:
            invalid_input_checks.append({"case": name, "rejected": True, "exception": type(exc).__name__})
        else:
            invalid_input_checks.append({"case": name, "rejected": False, "exception": None})
    if not all(item["rejected"] for item in invalid_input_checks):
        raise AssertionError(f"invalid Configuration A inputs were accepted: {invalid_input_checks}")

    packaged_matrix = loaded["feature_encoder"].transform(candidates, price_aware=False)
    packaged_scores = -loaded["isolation_forest"].score_samples(packaged_matrix)
    del packaged_matrix
    packaged_differences = np.abs(packaged_scores - expected_scores)
    packaged_parity = {
        **parity,
        "max_absolute_difference": float(packaged_differences.max(initial=0.0)),
        "mean_absolute_difference": float(packaged_differences.mean()) if len(packaged_differences) else 0.0,
        "exact_match_count": int(np.equal(packaged_scores, expected_scores).sum()),
        "spearman_rank_correlation": float(spearmanr(packaged_scores, expected_scores).statistic),
        "passed": bool(np.allclose(packaged_scores, expected_scores, rtol=1e-12, atol=1e-12)),
        "validation_method": "full candidate fold scored after artifact serialization and reload",
    }
    if not packaged_parity["passed"] and not allow_score_differences:
        raise AssertionError(f"serialized Configuration A candidate-score parity failed: {packaged_parity}")
    smoke_score = score_configuration_a(loaded, candidates.iloc[0].to_dict())
    if not np.isfinite(smoke_score):
        raise AssertionError("deserialized artifact did not produce a finite smoke-test score")
    sample_rows = candidates.head(32)
    sample_scores = np.asarray([score_configuration_a(loaded, row.to_dict()) for _, row in sample_rows.iterrows()])
    sample_expected = saved_results.specification_only_anomaly_score.iloc[:len(sample_rows)].to_numpy(dtype=float)
    sample_differences = np.abs(sample_scores - sample_expected)
    sample_parity = bool(np.allclose(sample_scores, sample_expected, rtol=1e-12, atol=1e-12))
    if not sample_parity and not allow_score_differences:
        raise AssertionError("public packaged inference path failed candidate score parity")
    sample = sample_rows.reindex(columns=RAW_FEATURES).copy()
    sample["expected_experiment_score"] = sample_expected
    sample.to_csv(output_dir / "candidate_score_parity_sample.csv", index=False)
    parity = packaged_parity
    parity.update({"artifact_smoke_test_score": smoke_score,
                   "public_inference_sample_rows": int(len(sample_rows)),
                   "public_inference_sample_max_absolute_difference": float(sample_differences.max(initial=0.0)),
                   "public_inference_sample_mean_absolute_difference": float(sample_differences.mean()) if len(sample_differences) else 0.0,
                   "public_inference_sample_allclose": sample_parity,
                   "artifact_sha256": _sha256(artifact_path),
                   "artifact_path": str(artifact_path.resolve()),
                   "output_directory": str(output_dir.resolve())})
    (output_dir / "candidate_score_parity.json").write_text(json.dumps(parity, indent=2, default=_safe), encoding="utf-8")
    (output_dir / "runtime_input_validation.json").write_text(json.dumps({
        "artifact_load": "passed",
        "representative_valid_inputs": [{"candidate_id": str(row.id), "score": float(score)}
                                         for (_, row), score in zip(valid_rows.iterrows(), valid_scores)],
        "missing_optional_features": {"passed": bool(np.isfinite(optional_missing_score)), "score": float(optional_missing_score)},
        "unseen_categories": {"passed": bool(np.isfinite(unseen_category_score)), "score": float(unseen_category_score)},
        "price_currency_invariance": {"passed": bool(price_currency_invariant)},
        "invalid_input_checks": invalid_input_checks,
        "feature_schema_count": len(loaded["ordered_feature_schema"]),
        "score_only_output": True,
        "thresholds_or_flags_applied": False,
    }, indent=2, default=_safe), encoding="utf-8")
    (output_dir / "artifact_metadata.json").write_text(json.dumps({
        key: value for key, value in artifact.items() if key not in {"feature_encoder", "isolation_forest"}
    } | {"ordered_feature_schema_count": len(artifact["ordered_feature_schema"]),
         "training_score_thresholds": thresholds}, indent=2, default=_safe), encoding="utf-8")
    return artifact_path.resolve(), output_dir.resolve()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=PROJECT_ROOT)
    parser.add_argument("--artifact", type=Path)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--allow-score-differences", action="store_true",
                        help="save an environment-compatible artifact and report measured score differences instead of requiring exact parity")
    args = parser.parse_args()
    artifact_path, output_dir = build_artifact(
        args.root, args.artifact, args.output_dir,
        allow_score_differences=args.allow_score_differences,
    )
    print(json.dumps({"artifact_path": str(artifact_path), "output_directory": str(output_dir)}, indent=2))


if __name__ == "__main__":
    main()
