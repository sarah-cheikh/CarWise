"""Small, dependency-light and non-overwriting experiment manifest helpers."""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import platform
import re
import subprocess
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence


SCHEMA_VERSION = "1.0"
SAFE_EXPERIMENT_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")
DEFAULT_PACKAGES = (
    "numpy",
    "pandas",
    "pyarrow",
    "scikit-learn",
    "scipy",
    "joblib",
    "pytest",
    "mlxtend",
)
REQUIRED_MANIFEST_KEYS = {
    "schema_version",
    "experiment_id",
    "module",
    "experiment_date",
    "run_metadata",
    "experiment_config",
}
REQUIRED_RUN_METADATA_KEYS = {
    "captured_at_utc",
    "git_commit",
    "git_dirty",
    "python_version",
    "operating_system",
    "package_versions",
}
REQUIRED_CONFIG_KEYS = {
    "dataset_references",
    "feature_schema",
    "target_definition",
    "split_configuration",
    "group_definition",
    "random_seeds",
    "estimator",
    "training_data_references",
    "calibration_data_references",
    "evaluation_report_references",
    "artifact_paths",
    "known_limitations",
}


def sha256_file(path: str | Path, chunk_size: int = 1024 * 1024) -> str:
    """Compute a file checksum using bounded memory."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(chunk_size), b""):
            digest.update(block)
    return digest.hexdigest()


def dataset_reference(path: str | Path, *, repository_root: str | Path) -> dict[str, Any]:
    """Return a portable checksum reference; never serialize an absolute path."""
    root = Path(repository_root).resolve()
    file_path = Path(path).resolve()
    try:
        relative = file_path.relative_to(root).as_posix()
    except ValueError as exc:
        raise ValueError("dataset paths must be inside the repository root") from exc
    if not file_path.is_file():
        raise FileNotFoundError(file_path)
    return {
        "path": relative,
        "size_bytes": file_path.stat().st_size,
        "sha256": sha256_file(file_path),
    }


def capture_run_metadata(
    repository_root: str | Path,
    *,
    package_names: Sequence[str] = DEFAULT_PACKAGES,
    captured_at_utc: str | None = None,
    source_files: Sequence[str | Path] = (),
    provenance: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Capture runtime/repository metadata and optional source/config provenance."""
    root = Path(repository_root).resolve()
    try:
        commit_result = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=root, check=True, capture_output=True, text=True
        )
        git_commit: str | None = commit_result.stdout.strip() or None
        status_result = subprocess.run(
            ["git", "status", "--porcelain"], cwd=root, check=True, capture_output=True, text=True
        )
        git_dirty: bool | None = bool(status_result.stdout.strip())
    except (OSError, subprocess.CalledProcessError):
        git_commit = None
        git_dirty = None

    versions: dict[str, str | None] = {}
    for package in sorted(set(package_names)):
        try:
            versions[package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            versions[package] = None

    source_hashes: dict[str, str] = {}
    for source_file in source_files:
        path = Path(source_file)
        path = path if path.is_absolute() else root / path
        path = path.resolve()
        try:
            relative = path.relative_to(root).as_posix()
        except ValueError as exc:
            raise ValueError("source files must be inside the repository root") from exc
        if not path.is_file():
            raise FileNotFoundError(path)
        source_hashes[relative] = sha256_file(path)

    result = {
        "captured_at_utc": captured_at_utc or datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "git_commit": git_commit,
        "git_dirty": git_dirty,
        "python_version": platform.python_version() or None,
        "operating_system": platform.system() or None,
        "package_versions": versions,
    }
    if source_hashes:
        result["source_file_sha256"] = source_hashes
    if provenance is not None:
        result["experiment_provenance"] = dict(provenance)
    return result


def validate_experiment_manifest(manifest: Mapping[str, Any]) -> None:
    """Validate required structure and explicit presence of unknown-capable fields."""
    missing = REQUIRED_MANIFEST_KEYS - set(manifest)
    if missing:
        raise ValueError(f"experiment manifest is missing keys: {sorted(missing)}")
    if manifest["schema_version"] != SCHEMA_VERSION:
        raise ValueError(f"unsupported schema_version: {manifest['schema_version']!r}")
    experiment_id = manifest["experiment_id"]
    if not isinstance(experiment_id, str) or not SAFE_EXPERIMENT_ID.fullmatch(experiment_id):
        raise ValueError("experiment_id must be a simple path-safe identifier")
    if not isinstance(manifest["module"], str) or not manifest["module"].strip():
        raise ValueError("module must be a non-empty string")
    experiment_date = manifest["experiment_date"]
    if experiment_date is not None:
        try:
            date.fromisoformat(experiment_date)
        except (TypeError, ValueError) as exc:
            raise ValueError("experiment_date must be an ISO date or null") from exc

    run = manifest["run_metadata"]
    if not isinstance(run, Mapping) or REQUIRED_RUN_METADATA_KEYS - set(run):
        absent = sorted(REQUIRED_RUN_METADATA_KEYS - set(run if isinstance(run, Mapping) else {}))
        raise ValueError(f"run_metadata is missing required fields: {absent}")
    if not isinstance(run["package_versions"], Mapping):
        raise ValueError("run_metadata.package_versions must be an object; unknown versions use null")
    if any(value is not None and not isinstance(value, str) for value in run["package_versions"].values()):
        raise ValueError("run_metadata.package_versions values must be strings or null")
    if run["git_dirty"] not in (True, False, None):
        raise ValueError("run_metadata.git_dirty must be true, false, or null when unknown")

    config = manifest["experiment_config"]
    if not isinstance(config, Mapping) or REQUIRED_CONFIG_KEYS - set(config):
        absent = sorted(REQUIRED_CONFIG_KEYS - set(config if isinstance(config, Mapping) else {}))
        raise ValueError(f"experiment_config is missing required fields: {absent}")
    list_keys = (
        "dataset_references",
        "feature_schema",
        "training_data_references",
        "calibration_data_references",
        "evaluation_report_references",
        "artifact_paths",
        "known_limitations",
    )
    for key in list_keys:
        if not isinstance(config[key], list):
            raise ValueError(f"experiment_config.{key} must be an array")
    if not isinstance(config["random_seeds"], Mapping):
        raise ValueError("experiment_config.random_seeds must be an object")
    for key in ("target_definition", "split_configuration", "group_definition", "estimator"):
        if config[key] is not None and not isinstance(config[key], (str, Mapping)):
            raise ValueError(f"experiment_config.{key} must be a string, object, or null")
    for reference in config["dataset_references"]:
        if not isinstance(reference, Mapping):
            raise ValueError("each dataset reference must be an object")
        required_reference_keys = {"path", "size_bytes", "sha256"}
        if required_reference_keys - set(reference):
            raise ValueError("dataset reference requires path, size_bytes, and sha256")
        if not isinstance(reference["path"], str) or Path(reference["path"]).is_absolute():
            raise ValueError("dataset reference path must be portable and relative")
        if not isinstance(reference["size_bytes"], int) or reference["size_bytes"] < 0:
            raise ValueError("dataset reference size_bytes must be a non-negative integer")
        digest = reference["sha256"]
        if not isinstance(digest, str) or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest.lower()):
            raise ValueError("dataset reference sha256 must be a 64-character hexadecimal digest")


def create_experiment_manifest(
    *,
    experiment_id: str,
    module: str,
    experiment_date: str | None,
    run_metadata: Mapping[str, Any],
    experiment_config: Mapping[str, Any],
) -> dict[str, Any]:
    """Build and validate the stable manifest object; unknowns must be explicit nulls."""
    manifest = {
        "schema_version": SCHEMA_VERSION,
        "experiment_id": experiment_id,
        "module": module,
        "experiment_date": experiment_date,
        "run_metadata": dict(run_metadata),
        "experiment_config": dict(experiment_config),
    }
    validate_experiment_manifest(manifest)
    return manifest


def serialize_experiment_manifest(manifest: Mapping[str, Any]) -> str:
    """Return deterministic JSON for the same manifest value."""
    validate_experiment_manifest(manifest)
    return json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def write_experiment_manifest(manifest: Mapping[str, Any], path: str | Path) -> Path:
    """Create a manifest without replacing an existing experiment record."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("x", encoding="utf-8", newline="\n") as handle:
        handle.write(serialize_experiment_manifest(manifest))
    return target
