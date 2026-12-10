"""Run reproducible global support-sensitivity experiments on frozen development data."""

from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import mlxtend
import numpy as np
import pandas as pd
from mlxtend.frequent_patterns import association_rules, fpgrowth

from src.association_rules.mine_rules import (
    MAX_ITEMSET_LEN,
    MIN_CONFIDENCE,
    MIN_NONPRICE_CONFIDENCE,
    MIN_NONPRICE_LIFT,
    MIN_PRICE_LIFT,
    build_boolean_matrix,
    prune_redundant_rules,
)
from src.association_rules.prepare_transactions import GLOBAL_ITEM_COLS, discretize_transactions, select_group_representatives
from src.evaluation.module1_stage2b_runner import load_frozen_development


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _serialize_rules(rules: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame(index=rules.index)
    for column, source in (("antecedents_str", "antecedents"), ("consequent_str", "consequents")):
        out[column] = rules[source].map(lambda items: " & ".join(sorted(str(item) for item in items)))
    for column in ("support", "confidence", "lift", "leverage", "conviction"):
        if column in rules:
            out[column] = rules[column].astype(float)
    return out.reset_index(drop=True)


def _rule_results(itemsets: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, int]]:
    raw = association_rules(itemsets, metric="confidence", min_threshold=MIN_CONFIDENCE)
    single = raw.loc[raw["consequents"].map(len).eq(1)].copy()
    pruned = prune_redundant_rules(raw)
    price_consequent = pruned["consequents"].map(
        lambda values: len(values) == 1 and next(iter(values)).startswith("price_band=")
    )
    has_price_antecedent = pruned["antecedents"].map(
        lambda values: any(str(item).startswith("price_band=") for item in values)
    )
    qualified_price = pruned.loc[price_consequent & (pruned["lift"] > MIN_PRICE_LIFT)].copy()
    qualified_attributes = pruned.loc[
        (~price_consequent)
        & (~has_price_antecedent)
        & pruned["confidence"].ge(MIN_NONPRICE_CONFIDENCE)
        & pruned["lift"].ge(MIN_NONPRICE_LIFT)
    ].copy()
    stats = {
        "n_generated_rules": int(len(raw)),
        "n_single_consequent_before_redundancy_pruning": int(len(single)),
        "n_redundant_single_consequent_rules_removed": int(len(single) - len(pruned)),
        "n_qualified_price_rules": int(len(qualified_price)),
        "n_qualified_vehicle_attribute_rules": int(len(qualified_attributes)),
    }
    return raw, pd.concat([qualified_price, qualified_attributes], ignore_index=True), stats


def run_support_sensitivity(
    root: str | Path = ".",
    run_id: str | None = None,
    supports: tuple[float, ...] = (0.02, 0.03, 0.05),
    sample_size: int = 100_000,
) -> Path:
    """Run a seeded support grid on a reproducible sample of the frozen dev population."""
    root = Path(root).resolve()
    run_id = run_id or datetime.now(timezone.utc).strftime("module2-support-sensitivity-dev-%Y%m%dT%H%M%SZ")
    output = root / "reports" / "experiments" / run_id
    output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    metadata_path = output / "experiment_history.json"
    history: dict[str, Any] = {
        "experiment_set_id": run_id,
        "algorithm": "FP-Growth",
        "status": "running",
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "seeded random sample from frozen Stage 2A v2 eligible development population; held-out partitions excluded",
        "baseline_run_id": "module2-market-patterns-dev-v2-20261208T155000Z",
        "support_settings_to_execute": list(supports),
        "sampling": {"method": "pandas DataFrame.sample without replacement", "random_state": 42,
                     "requested_sample_size": sample_size},
        "shared_parameters": {
            "min_confidence": MIN_CONFIDENCE,
            "max_itemset_len": MAX_ITEMSET_LEN,
            "price_rule_min_lift_strictly_greater_than": MIN_PRICE_LIFT,
            "vehicle_attribute_rule_min_confidence": MIN_NONPRICE_CONFIDENCE,
            "vehicle_attribute_rule_min_lift": MIN_NONPRICE_LIFT,
        },
        "experiments": [],
    }
    metadata_path.write_text(json.dumps(history, indent=2), encoding="utf-8")
    try:
        print("Loading and validating frozen development population…", flush=True)
        frozen = load_frozen_development(root)
        if "is_verified_feed_error" in frozen.frame and frozen.frame["is_verified_feed_error"].any():
            raise ValueError("Frozen development population contains verified feed-error rows")
        representatives = select_group_representatives(frozen.frame)
        transactions, numeric_audit = discretize_transactions(representatives)
        full_population_size = len(transactions)
        if full_population_size != 975_463:
            raise ValueError(f"Unexpected frozen development transaction count: {len(transactions)}")
        if sample_size > 0 and sample_size < len(transactions):
            transactions = transactions.sample(n=sample_size, random_state=42).reset_index(drop=True)
        split_manifest = frozen.split_manifest
        excluded = set(split_manifest["partition_reconstruction"]["excluded_partitions"])
        required = {"historical_calibration_seed42", "historical_test_seed42", "sensitivity_test_seed20261207"}
        if not required.issubset(excluded):
            raise ValueError("Frozen development loader did not exclude all held-out partitions")
        history.update({
            "dataset_sha256": frozen.dataset_sha256,
            "manifest_sha256": frozen.manifest_sha256,
            "split_manifest_sha256": frozen.split_manifest_sha256,
            "excluded_partitions": sorted(excluded),
            "full_development_transactions": int(full_population_size),
            "transactions": int(len(transactions)),
            "sampling": {**history["sampling"], "actual_sample_size": int(len(transactions))},
            "rows_before_representatives": int(len(frozen.frame)),
            "numeric_audit": numeric_audit,
            "mining_source_sha256": {
                "src/association_rules/mine_rules.py": _sha256(root / "src/association_rules/mine_rules.py"),
                "src/association_rules/prepare_transactions.py": _sha256(root / "src/association_rules/prepare_transactions.py"),
                "src/association_rules/run_module2_sensitivity_development.py": _sha256(Path(__file__).resolve()),
            },
            "environment": {"python_package_mlxtend": mlxtend.__version__, "pandas": pd.__version__, "numpy": np.__version__},
        })
        print(f"Prepared a seeded sample of {len(transactions):,} from {full_population_size:,} eligible development transactions; held-out partitions are excluded.", flush=True)
        del frozen, representatives

        item_columns = tuple(column for column in GLOBAL_ITEM_COLS if column != "make_item")
        print("Building the one-hot transaction matrix…", flush=True)
        matrix = build_boolean_matrix(transactions, item_columns)
        print(f"Built matrix with {matrix.shape[0]:,} transactions and {matrix.shape[1]:,} item columns.", flush=True)
        tables = output / "tables"
        tables.mkdir()
        rows: list[dict[str, Any]] = []
        for min_support in supports:
            exp_id = f"support-{int(round(min_support * 100)):02d}pct"
            exp_dir = tables / exp_id
            exp_dir.mkdir()
            started_experiment = time.perf_counter()
            print(f"Running FP-Growth at {min_support:.0%} minimum support…", flush=True)
            frequent = fpgrowth(matrix, min_support=min_support, use_colnames=True, max_len=MAX_ITEMSET_LEN)
            raw_rules, qualified, rule_stats = _rule_results(frequent)
            duration = round(time.perf_counter() - started_experiment, 3)

            itemset_export = pd.DataFrame({
                "itemset": frequent["itemsets"].map(lambda items: " & ".join(sorted(str(item) for item in items))),
                "length": frequent["itemsets"].map(len).astype(int),
                "support": frequent["support"].astype(float),
            }).sort_values(["length", "support"], ascending=[True, False], kind="mergesort")
            raw_export = _serialize_rules(raw_rules)
            qualified_export = _serialize_rules(qualified)
            itemset_export.to_csv(exp_dir / "frequent_itemsets.csv", index=False)
            raw_export.to_csv(exp_dir / "generated_rules.csv", index=False)
            qualified_export.to_csv(exp_dir / "qualified_rules.csv", index=False)

            row = {
                "experiment_id": exp_id,
                "algorithm": "FP-Growth",
                "status": "completed",
                "min_support": float(min_support),
                "min_confidence": float(MIN_CONFIDENCE),
                "min_lift": None,
                "price_rule_min_lift_strictly_greater_than": float(MIN_PRICE_LIFT),
                "vehicle_attribute_rule_min_lift": float(MIN_NONPRICE_LIFT),
                "max_itemset_len": MAX_ITEMSET_LEN,
                "transactions": int(len(transactions)),
                "frequent_itemsets": int(len(frequent)),
                "execution_duration_seconds": duration,
                "frequent_itemsets_path": f"tables/{exp_id}/frequent_itemsets.csv",
                "generated_rules_path": f"tables/{exp_id}/generated_rules.csv",
                "qualified_rules_path": f"tables/{exp_id}/qualified_rules.csv",
                **rule_stats,
                "raw_rule_confidence_median": float(raw_rules["confidence"].median()) if len(raw_rules) else None,
                "raw_rule_lift_median": float(raw_rules["lift"].median()) if len(raw_rules) else None,
                "raw_rule_confidence_p25": float(raw_rules["confidence"].quantile(0.25)) if len(raw_rules) else None,
                "raw_rule_confidence_p75": float(raw_rules["confidence"].quantile(0.75)) if len(raw_rules) else None,
                "raw_rule_lift_p25": float(raw_rules["lift"].quantile(0.25)) if len(raw_rules) else None,
                "raw_rule_lift_p75": float(raw_rules["lift"].quantile(0.75)) if len(raw_rules) else None,
            }
            history["experiments"].append(row)
            rows.append(row)
            history["status"] = "running"
            metadata_path.write_text(json.dumps(history, indent=2), encoding="utf-8")
            print(f"Completed {exp_id}: {len(frequent):,} itemsets and {len(raw_rules):,} generated rules.", flush=True)

        pd.DataFrame(rows).to_csv(output / "experiment_comparison.csv", index=False)
        history.update({"status": "completed", "finished_at_utc": datetime.now(timezone.utc).isoformat(),
                        "total_execution_duration_seconds": round(time.perf_counter() - started, 3)})
        metadata_path.write_text(json.dumps(history, indent=2), encoding="utf-8")
        return output
    except Exception as exc:
        history.update({"status": "failed", "finished_at_utc": datetime.now(timezone.utc).isoformat(),
                        "total_execution_duration_seconds": round(time.perf_counter() - started, 3),
                        "error": f"{type(exc).__name__}: {exc}"})
        metadata_path.write_text(json.dumps(history, indent=2), encoding="utf-8")
        raise


if __name__ == "__main__":
    print(run_support_sensitivity())
