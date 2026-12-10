"""Focused tests for frozen-population M2 support sensitivity."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
import json

import pandas as pd
import pytest

from src.association_rules import run_module2_sensitivity as sensitivity
from src.association_rules import prepare_transactions, run_module2
from src.association_rules import mine_rules


def _context(tmp_path):
    source = pd.DataFrame(
        {"normalized_listing_group_id": [1, 2, 3], "is_verified_feed_error": [False] * 3}
    )
    transactions = pd.DataFrame(
        {
            "normalized_listing_group_id": [1, 2, 3],
            "make_clean": ["a", "b", "c"],
            "make_item": ["a", "b", "c"],
        }
    )
    data_path = tmp_path / "data/processed/d2_cleaned.parquet"
    data_path.parent.mkdir(parents=True)
    data_path.write_bytes(b"dataset fixture")
    manifest_path = tmp_path / "reports/experiments/module1-dev-groupcv-seed42-v2/manifest.json"
    split_path = manifest_path.with_name("split_manifest.json")
    manifest_path.parent.mkdir(parents=True)
    manifest_path.write_text("{}", encoding="utf-8")
    split_path.write_text(
        json.dumps({"fold_assignment_sha256": sensitivity.EXPECTED_FOLD_ASSIGNMENT_SHA256,
                    "partition_reconstruction": {"excluded_partitions": ["calibration", "test"]}}),
        encoding="utf-8",
    )
    frozen = SimpleNamespace(
        frame=source,
        dataset_sha256=sensitivity.EXPECTED_DATASET_SHA256,
        manifest_sha256=sensitivity.EXPECTED_MANIFEST_SHA256,
        split_manifest_sha256=sensitivity.EXPECTED_SPLIT_MANIFEST_SHA256,
        split_manifest={
            "fold_assignment_sha256": sensitivity.EXPECTED_FOLD_ASSIGNMENT_SHA256,
            "partition_reconstruction": {"excluded_partitions": ["calibration", "test"]},
        },
    )
    return source, transactions, frozen


def _install_common_mocks(tmp_path, monkeypatch, source, transactions, frozen):
    monkeypatch.setattr(sensitivity, "load_frozen_development", lambda _root: frozen)
    def expected_sha(path):
        name = Path(path).name
        if name == "manifest.json":
            return sensitivity.EXPECTED_MANIFEST_SHA256
        if name == "split_manifest.json":
            return sensitivity.EXPECTED_SPLIT_MANIFEST_SHA256
        return sensitivity.EXPECTED_DATASET_SHA256

    monkeypatch.setattr(sensitivity, "_sha256", expected_sha)
    monkeypatch.setattr(sensitivity, "EXPECTED_POPULATION_ROWS", len(source))
    monkeypatch.setattr(sensitivity, "EXPECTED_TRANSACTIONS", len(transactions))
    monkeypatch.setattr(sensitivity, "select_group_representatives", lambda frame: frame.copy())
    monkeypatch.setattr(
        sensitivity, "discretize_transactions", lambda _frame: (transactions, {"valid": True})
    )


def _empty_mining_result(frame, _columns, *, min_support, max_len, min_confidence):
    return pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), {
        "n_transactions": len(frame),
        "n_unique_items": 0,
        "n_frequent_itemsets": 0,
        "n_raw_rules": 0,
        "n_price_rules_retained": 0,
        "n_nonprice_rules_retained": 0,
    }


def test_sensitivity_reuses_one_population_and_never_calls_legacy_pipeline(tmp_path, monkeypatch):
    source, transactions, frozen = _context(tmp_path)
    _install_common_mocks(tmp_path, monkeypatch, source, transactions, frozen)
    frames, configs = [], []

    def fake_mine(frame, columns, *, min_support, max_len, min_confidence):
        frames.append(frame)
        configs.append((tuple(columns), min_support, max_len, min_confidence))
        return _empty_mining_result(frame, columns, min_support=min_support,
                                    max_len=max_len, min_confidence=min_confidence)

    monkeypatch.setattr(sensitivity, "mine_subset", fake_mine)
    monkeypatch.setattr(sensitivity, "_filter_price_antecedent_rules", lambda rules: (rules, 0))
    monkeypatch.setattr(mine_rules, "run_module2_mining", lambda *_a, **_k: pytest.fail("legacy mining called"), raising=False)
    monkeypatch.setattr(run_module2, "run_module2", lambda *_a, **_k: pytest.fail("legacy runner called"), raising=False)
    monkeypatch.setattr(prepare_transactions, "run_preparation", lambda *_a, **_k: pytest.fail("legacy preparation called"), raising=False)
    read_calls = []
    monkeypatch.setattr(pd, "read_parquet", lambda path, *a, **k: read_calls.append(str(path)))

    out = sensitivity.run_module2_sensitivity("test-sensitivity", tmp_path)

    expected_columns = tuple(c for c in sensitivity.GLOBAL_ITEM_COLS if c != "make_item")
    assert configs == [(expected_columns, 0.05, 4, 0.5),
                       (expected_columns, 0.03, 4, 0.5),
                       (expected_columns, 0.02, 4, 0.5)]
    assert len(frames) == 3 and all(frame is transactions for frame in frames)
    assert all(Path(path).name != "module2_transactions.parquet" for path in read_calls)
    assert out.name == "test-sensitivity"
    metadata = json.loads((out / "run_metadata.json").read_text(encoding="utf-8"))
    assert metadata["expected_provenance"]["split_manifest_sha256"] == sensitivity.EXPECTED_SPLIT_MANIFEST_SHA256
    assert metadata["verified_population"]["transactions_after_representatives"] == len(transactions)
    assert metadata["status"] == "completed"


@pytest.mark.parametrize(
    ("field", "bad_value", "failure_message"),
    [
        ("dataset_sha256", "wrong-dataset", "dataset SHA-256"),
        ("manifest_sha256", "wrong-manifest", "manifest SHA-256"),
        ("fold_assignment_sha256", "wrong-fold", "fold-assignment hash"),
        ("split_manifest_sha256", "wrong-split", "split-manifest SHA-256"),
    ],
)
def test_provenance_mismatches_fail_before_population_construction_and_mining(
    tmp_path, monkeypatch, field, bad_value, failure_message
):
    source, transactions, frozen = _context(tmp_path)
    _install_common_mocks(tmp_path, monkeypatch, source, transactions, frozen)
    if field in {"dataset_sha256", "manifest_sha256", "split_manifest_sha256"}:
        bad_name = {
            "dataset_sha256": "d2_cleaned.parquet",
            "manifest_sha256": "manifest.json",
            "split_manifest_sha256": "split_manifest.json",
        }[field]

        def mismatched_sha(path):
            if Path(path).name == bad_name:
                return bad_value
            if Path(path).name == "manifest.json":
                return sensitivity.EXPECTED_MANIFEST_SHA256
            if Path(path).name == "split_manifest.json":
                return sensitivity.EXPECTED_SPLIT_MANIFEST_SHA256
            return sensitivity.EXPECTED_DATASET_SHA256

        monkeypatch.setattr(sensitivity, "_sha256", mismatched_sha)
    else:
        split_path = tmp_path / "reports/experiments/module1-dev-groupcv-seed42-v2/split_manifest.json"
        split_data = json.loads(split_path.read_text(encoding="utf-8"))
        split_data[field] = bad_value
        split_path.write_text(json.dumps(split_data), encoding="utf-8")
    construction_calls, loader_calls = [], []
    monkeypatch.setattr(
        sensitivity, "load_frozen_development", lambda _root: loader_calls.append(1)
    )
    monkeypatch.setattr(sensitivity, "select_group_representatives", lambda _f: construction_calls.append("select"))
    monkeypatch.setattr(sensitivity, "discretize_transactions", lambda _f: construction_calls.append("discretize"))
    mining_calls = []
    monkeypatch.setattr(sensitivity, "mine_subset", lambda *a, **k: mining_calls.append(1))

    with pytest.raises(ValueError, match=failure_message):
        sensitivity.run_module2_sensitivity("test-provenance-failure", tmp_path)

    assert construction_calls == []
    assert loader_calls == []
    assert mining_calls == []


def test_source_row_count_mismatch_fails_before_representative_selection_and_mining(tmp_path, monkeypatch):
    source, transactions, frozen = _context(tmp_path)
    _install_common_mocks(tmp_path, monkeypatch, source, transactions, frozen)
    monkeypatch.setattr(sensitivity, "EXPECTED_POPULATION_ROWS", len(source) + 1)
    construction_calls, mining_calls = [], []
    monkeypatch.setattr(sensitivity, "select_group_representatives", lambda _f: construction_calls.append(1))
    monkeypatch.setattr(sensitivity, "mine_subset", lambda *a, **k: mining_calls.append(1))

    with pytest.raises(ValueError, match="frozen development rows"):
        sensitivity.run_module2_sensitivity("test-row-failure", tmp_path)

    assert construction_calls == []
    assert mining_calls == []


def test_transaction_count_mismatch_fails_before_mining(tmp_path, monkeypatch):
    source, transactions, frozen = _context(tmp_path)
    _install_common_mocks(tmp_path, monkeypatch, source, transactions, frozen)
    monkeypatch.setattr(sensitivity, "EXPECTED_TRANSACTIONS", len(transactions) + 1)
    mining_calls = []
    monkeypatch.setattr(sensitivity, "mine_subset", lambda *a, **k: mining_calls.append(1))

    with pytest.raises(ValueError, match="transactions after representatives"):
        sensitivity.run_module2_sensitivity("test-transaction-failure", tmp_path)

    assert mining_calls == []
