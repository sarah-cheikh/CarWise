"""Run Module 2 mining on the frozen Stage 2A v2 development population only."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import matplotlib.pyplot as plt
import mlxtend
import numpy as np
import pandas as pd
import sklearn

from src.association_rules.mine_rules import (
    MAX_ITEMSET_LEN,
    MIN_BRAND_TRANSACTIONS,
    MIN_CONFIDENCE,
    MIN_MODEL_WITHIN_BRAND_COUNT,
    MIN_MODEL_WITHIN_BRAND_PCT,
    MIN_NONPRICE_CONFIDENCE,
    MIN_NONPRICE_LIFT,
    MIN_PRICE_LIFT,
    PRIMARY_MIN_SUPPORT,
    TOP_NONPRICE_RULES_GLOBAL,
    TOP_NONPRICE_RULES_PER_BRAND,
    WITHIN_BRAND_ITEM_COLS,
    _export_itemsets_table,
    _export_rules_table,
    _format_itemset,
    mine_subset,
    prepare_within_brand_subset,
)
from src.association_rules.prepare_transactions import (
    AGE_BINS,
    AGE_LABELS,
    GLOBAL_ITEM_COLS,
    MILEAGE_BINS,
    MILEAGE_LABELS,
    POWER_BINS,
    POWER_LABELS,
    PRICE_BINS,
    PRICE_LABELS,
    discretize_transactions,
    select_group_representatives,
)
from src.evaluation.module1_stage2b_runner import load_frozen_development


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def _memory_snapshot() -> dict[str, float | None]:
    try:
        import psutil
        vm = psutil.virtual_memory()
        return {"rss_gb": round(psutil.Process().memory_info().rss / 1024**3, 3),
                "available_gb": round(vm.available / 1024**3, 3)}
    except (ImportError, OSError):
        return {"rss_gb": None, "available_gb": None}


def _filter_price_antecedent_rules(rules: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Drop price-to-price rules, which merely restate the outcome binning."""
    if rules.empty:
        return rules.copy(), 0
    mask = ~rules["antecedents"].map(
        lambda items: any(str(item).startswith("price_band=") for item in items)
    )
    return rules.loc[mask].copy().reset_index(drop=True), int((~mask).sum())


def _with_counts(rules: pd.DataFrame, n_transactions: int, scope: str) -> pd.DataFrame:
    out = _export_rules_table(rules, {"scope": scope})
    if out.empty:
        out["support_count"] = pd.Series(dtype="int64")
        out["distinct_listing_groups"] = pd.Series(dtype="int64")
        return out
    out["support_count"] = np.rint(out["support"] * n_transactions).astype("int64")
    # Inputs are deduplicated to one representative per normalized listing group.
    out["distinct_listing_groups"] = out["support_count"]
    out["transactions_in_scope"] = int(n_transactions)
    return out


def _rank_for_display(rules: pd.DataFrame, limit: int) -> pd.DataFrame:
    if rules.empty:
        return rules.copy()
    # Apply minimum evidence first; then use support, confidence, and lift together.
    eligible = rules[
        (rules["support"] >= PRIMARY_MIN_SUPPORT)
        & (rules["confidence"] >= MIN_CONFIDENCE)
        & (rules["lift"] > MIN_PRICE_LIFT)
        & (rules["antecedent_len"] <= 3)
    ]
    return eligible.sort_values(
        ["support_count", "confidence", "lift"], ascending=[False, False, False], kind="mergesort"
    ).head(limit).reset_index(drop=True)


def _rank_nonprice_for_export(rules: pd.DataFrame, limit: int) -> pd.DataFrame:
    if rules.empty:
        return rules.copy()
    eligible = rules[
        (rules["support"] >= PRIMARY_MIN_SUPPORT)
        & (rules["confidence"] >= MIN_NONPRICE_CONFIDENCE)
        & (rules["lift"] >= MIN_NONPRICE_LIFT)
    ]
    return eligible.sort_values(
        ["support_count", "confidence", "lift"], ascending=[False, False, False], kind="mergesort"
    ).head(limit).reset_index(drop=True)


def _plot_top_rules(rules: pd.DataFrame, path: Path) -> None:
    chosen = _rank_for_display(rules, 12).sort_values("support")
    if chosen.empty:
        return
    labels = chosen["antecedents_str"] + " → " + chosen["consequent_str"]
    fig, ax = plt.subplots(figsize=(12, max(4.5, 0.38 * len(chosen))))
    ax.barh(labels, chosen["support"] * 100, color="#3478a4")
    ax.set_xlabel("Support in development transactions (%)")
    ax.set_title("Global market patterns (brand excluded from antecedents)")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def run_module2_development(
    run_id: str | None = None, root: str | Path = "."
) -> Path:
    root = Path(root).resolve()
    run_id = run_id or datetime.now(timezone.utc).strftime(
        "module2-market-patterns-dev-v2-%Y%m%dT%H%M%SZ"
    )
    out_dir = root / "reports" / "experiments" / run_id
    out_dir.mkdir(parents=True, exist_ok=False)
    tables = out_dir / "tables"
    figures = out_dir / "figures"
    tables.mkdir()
    figures.mkdir()
    metadata_path = out_dir / "run_metadata.json"
    start = time.perf_counter()
    metadata: dict[str, Any] = {
        "run_id": run_id, "status": "running", "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "frozen Stage 2A v2 eligible development population; no historical calibration/test or sensitivity-test groups",
        "method": "FP-Growth; association_rules; descriptive associations only",
        "brand_control": {
            "global": "make item excluded; global patterns remain descriptive of the development-market mix, not brand-adjusted",
            "within_brand": "mine separately for each make with at least 30000 deduplicated transactions; make excluded from its item columns",
            "model": "within-brand model item retained only when count >= max(1% of brand rows, 300)",
        },
        "config": {
            "min_support": PRIMARY_MIN_SUPPORT, "max_itemset_len": MAX_ITEMSET_LEN,
            "min_confidence": MIN_CONFIDENCE, "min_price_lift_strictly_greater_than": MIN_PRICE_LIFT,
            "nonprice_min_confidence": MIN_NONPRICE_CONFIDENCE,
            "nonprice_min_lift": MIN_NONPRICE_LIFT,
            "brand_min_transactions": MIN_BRAND_TRANSACTIONS,
            "model_min_count": MIN_MODEL_WITHIN_BRAND_COUNT,
            "model_min_share": MIN_MODEL_WITHIN_BRAND_PCT,
            "display_limit_global_price": 12, "display_limit_per_brand_price": 5,
            "display_rank": "support_count desc, confidence desc, lift desc; antecedent length <= 3",
        },
        "environment": {"python": platform.python_version(), "numpy": np.__version__,
                        "pandas": pd.__version__, "scikit_learn": sklearn.__version__,
                        "mlxtend": mlxtend.__version__, "joblib": joblib.__version__},
        "memory": {"start": _memory_snapshot()},
    }
    metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    try:
        frozen = load_frozen_development(root)
        source = frozen.frame
        if "is_verified_feed_error" in source and source["is_verified_feed_error"].any():
            raise ValueError("Frozen development population contains feed-error rows")
        dedup = select_group_representatives(source)
        del source
        if len(dedup) != dedup["normalized_listing_group_id"].nunique():
            raise AssertionError("Representative selection did not produce one row per group")
        tx, numeric_audit = discretize_transactions(dedup)
        del dedup
        if len(tx) != 975_463:
            raise ValueError(f"Unexpected transaction count after group deduplication: {len(tx)}")

        metadata.update({
            "dataset_path": "data/processed/d2_cleaned.parquet",
            "dataset_sha256": frozen.dataset_sha256,
            "manifest_path": "reports/experiments/module1-dev-groupcv-seed42-v2/manifest.json",
            "manifest_sha256": frozen.manifest_sha256,
            "split_manifest_path": "reports/experiments/module1-dev-groupcv-seed42-v2/split_manifest.json",
            "split_manifest_sha256": frozen.split_manifest_sha256,
            "fold_assignment_sha256": frozen.split_manifest["fold_assignment_sha256"],
            "population_rows_before_group_representatives": len(frozen.frame),
            "population_groups": int(frozen.frame["normalized_listing_group_id"].nunique()),
            "transactions_after_representatives": len(tx),
            "dedup_rows_collapsed": len(frozen.frame) - len(tx),
            "excluded_partitions": frozen.split_manifest["partition_reconstruction"]["excluded_partitions"],
            "preprocessing": {
                "representative_completeness_columns": ["power_hp", "body_type_std", "fuel_std", "transmission_std", "seller_country"],
                "tie_break": "ascending id", "numeric_and_category_audit": numeric_audit,
                "bin_definitions": {
                    "vehicle_age": {"bins": AGE_BINS, "labels": AGE_LABELS, "right": True},
                    "mileage_km": {"bins": MILEAGE_BINS, "labels": MILEAGE_LABELS, "right": True},
                    "power_hp": {"bins": POWER_BINS, "labels": POWER_LABELS, "right": True},
                    "price_eur": {"bins": PRICE_BINS, "labels": PRICE_LABELS, "right": False},
                },
                "global_items": [c for c in GLOBAL_ITEM_COLS if c != "make_item"],
                "within_brand_items": list(WITHIN_BRAND_ITEM_COLS),
                "missing_attributes": "omitted from transactions; no Missing items",
                "transaction_missingness": {
                    col: {"count": int(tx[col].isna().sum()), "pct": round(float(tx[col].isna().mean() * 100), 3)}
                    for col in ["make_item", "price_band", "age_band", "mileage_band", "power_band",
                                "fuel_std", "transmission_std", "body_type_std", "seller_country", "model_clean"]
                },
            },
            "memory": {**metadata["memory"], "after_preparation": _memory_snapshot()},
        })
        metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        del frozen

        global_cols = tuple(col for col in GLOBAL_ITEM_COLS if col != "make_item")
        t0 = time.perf_counter()
        global_itemsets, global_price, global_nonprice, global_stats = mine_subset(
            tx, global_cols, min_support=PRIMARY_MIN_SUPPORT, max_len=MAX_ITEMSET_LEN,
            min_confidence=MIN_CONFIDENCE,
        )
        global_price, n_price_antecedent_rules = _filter_price_antecedent_rules(global_price)
        global_runtime = round(time.perf_counter() - t0, 2)
        global_items_export = _export_itemsets_table(global_itemsets, "global_brand_excluded")
        global_items_export.to_csv(tables / "global_frequent_itemsets.csv", index=False)
        global_price_export = _with_counts(global_price, len(tx), "global_brand_excluded")
        global_nonprice_export = _rank_nonprice_for_export(
            _with_counts(global_nonprice, len(tx), "global_brand_excluded"), TOP_NONPRICE_RULES_GLOBAL
        )
        global_price_export.to_csv(tables / "module2_global_rules_price.csv", index=False)
        global_nonprice_export.to_csv(tables / "module2_global_rules_nonprice.csv", index=False)
        _plot_top_rules(global_price_export, figures / "global_price_patterns.png")

        brand_counts = tx["make_clean"].dropna().value_counts()
        eligible_brands = brand_counts[brand_counts >= MIN_BRAND_TRANSACTIONS].index.tolist()
        brand_itemsets_tables: list[pd.DataFrame] = []
        brand_price_tables: list[pd.DataFrame] = []
        brand_nonprice_tables: list[pd.DataFrame] = []
        brand_stats: list[dict[str, Any]] = []
        selected_brand_tables: list[pd.DataFrame] = []
        mining_started = time.perf_counter()
        for brand in eligible_brands:
            subset, kept_models = prepare_within_brand_subset(tx, str(brand))
            t0 = time.perf_counter()
            itemsets, price_rules, nonprice_rules, stats = mine_subset(
                subset, WITHIN_BRAND_ITEM_COLS, min_support=PRIMARY_MIN_SUPPORT,
                max_len=MAX_ITEMSET_LEN, min_confidence=MIN_CONFIDENCE,
            )
            price_rules, removed = _filter_price_antecedent_rules(price_rules)
            price_export = _with_counts(price_rules, len(subset), f"within_brand:{brand}")
            if not price_export.empty:
                price_export.insert(0, "brand", str(brand))
                brand_price_tables.append(price_export)
                selected_brand_tables.append(_rank_for_display(price_export, 5).assign(brand=str(brand)))
            nonprice_export = _rank_nonprice_for_export(
                _with_counts(nonprice_rules, len(subset), f"within_brand:{brand}"),
                TOP_NONPRICE_RULES_PER_BRAND,
            )
            if not nonprice_export.empty:
                nonprice_export.insert(0, "brand", str(brand))
                brand_nonprice_tables.append(nonprice_export)
            if not itemsets.empty:
                brand_itemsets_tables.append(_export_itemsets_table(itemsets, f"within_brand:{brand}"))
            brand_stats.append({"brand": str(brand), "n_transactions": len(subset),
                                "n_qualifying_models": len(kept_models), "runtime_seconds": round(time.perf_counter()-t0, 2),
                                "removed_price_antecedent_rules": removed, **stats})
            del subset, itemsets, price_rules, nonprice_rules

        pd.concat(brand_itemsets_tables, ignore_index=True).to_csv(tables / "within_brand_frequent_itemsets.csv", index=False)
        all_brand_price = pd.concat(brand_price_tables, ignore_index=True) if brand_price_tables else pd.DataFrame()
        all_brand_nonprice = pd.concat(brand_nonprice_tables, ignore_index=True) if brand_nonprice_tables else pd.DataFrame()
        all_brand_price.to_csv(tables / "module2_within_brand_rules_price.csv", index=False)
        all_brand_nonprice.to_csv(tables / "module2_within_brand_rules_nonprice.csv", index=False)
        preparation_audit = {
            "counts": {"final_transactions": len(tx), "source_development_rows": metadata["population_rows_before_group_representatives"],
                       "rows_collapsed_by_dedup": metadata["dedup_rows_collapsed"]},
            "numeric_validation": numeric_audit,
            "missingness_per_global_attribute": metadata["preprocessing"]["transaction_missingness"],
            "within_brand_eligible_brands": {x["brand"]: x["n_transactions"] for x in brand_stats},
            "bin_definitions": metadata["preprocessing"]["bin_definitions"],
            "dataset_sha256": frozen.dataset_sha256 if "frozen" in locals() else metadata["dataset_sha256"],
        }
        (out_dir / "preparation_audit.json").write_text(
            json.dumps(preparation_audit, indent=2), encoding="utf-8"
        )
        selected_global = _rank_for_display(global_price_export, 12)
        selected_brand = pd.concat(selected_brand_tables, ignore_index=True) if selected_brand_tables else pd.DataFrame()
        selected = pd.concat([selected_global, selected_brand], ignore_index=True, sort=False)
        selected.to_csv(tables / "selected_price_patterns.csv", index=False)

        metadata.update({
            "status": "completed", "finished_at_utc": datetime.now(timezone.utc).isoformat(),
            "runtime_seconds": round(time.perf_counter() - start, 3),
            "mining_runtime_seconds": round(time.perf_counter() - mining_started, 3),
            "global_runtime_seconds": global_runtime, "global_stats": global_stats,
            "global_price_rules_removed_for_price_antecedents": n_price_antecedent_rules,
            "eligible_brands": brand_stats,
            "selected_price_pattern_count": len(selected),
            "global_price_rule_count": len(global_price_export),
            "global_nonprice_rule_count": len(global_nonprice_export),
            "within_brand_price_rule_count": len(all_brand_price),
            "within_brand_nonprice_rule_count": len(all_brand_nonprice),
            "rule_metric_note": "support/confidence/lift are descriptive frequencies within each declared scope; confidence is not individual probability and lift is not causal",
            "memory": {**metadata["memory"], "completed": _memory_snapshot()},
            "source_sha256": {
                "src/association_rules/prepare_transactions.py": _sha256(root / "src/association_rules/prepare_transactions.py"),
                "src/association_rules/mine_rules.py": _sha256(root / "src/association_rules/mine_rules.py"),
                "src/association_rules/run_module2_development.py": _sha256(Path(__file__).resolve()),
            },
        })
        metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        return out_dir
    except Exception as exc:
        metadata.update({"status": "failed", "finished_at_utc": datetime.now(timezone.utc).isoformat(),
                         "runtime_seconds": round(time.perf_counter() - start, 3),
                         "error": f"{type(exc).__name__}: {exc}"})
        metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id")
    parser.add_argument("--root", default=".")
    args = parser.parse_args()
    print(run_module2_development(args.run_id, args.root))
