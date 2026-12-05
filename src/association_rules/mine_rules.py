"""Module 2 FP-Growth mining, rule pruning, and evaluation for CarWise."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Sequence

import numpy as np
import pandas as pd
from mlxtend.frequent_patterns import association_rules, fpgrowth

from src.association_rules.prepare_transactions import (
    GLOBAL_ITEM_COLS,
    MIN_BRAND_TRANSACTIONS,
    MIN_MODEL_WITHIN_BRAND_COUNT,
    MIN_MODEL_WITHIN_BRAND_PCT,
    WITHIN_BRAND_ITEM_COLS,
)

SUPPORT_GRID: tuple[float, ...] = (0.05, 0.03, 0.02)
PRIMARY_MIN_SUPPORT: float = 0.02
MAX_ITEMSET_LEN: int = 4
MIN_CONFIDENCE: float = 0.50
MIN_PRICE_LIFT: float = 1.05
MIN_NONPRICE_CONFIDENCE: float = 0.65
MIN_NONPRICE_LIFT: float = 1.25
TOP_NONPRICE_RULES_GLOBAL: int = 50
TOP_NONPRICE_RULES_PER_BRAND: int = 20


def build_boolean_matrix(df: pd.DataFrame, item_cols: Sequence[str]) -> pd.DataFrame:
    """One-hot encode discrete transaction columns into a boolean DataFrame.

    Missing values (`NaN`/`pd.NA`) are omitted (`dummy_na=False`) so they never
    become items.
    """
    sub = df[list(item_cols)].copy()
    for col in item_cols:
        if isinstance(sub[col].dtype, pd.CategoricalDtype):
            sub[col] = sub[col].cat.remove_unused_categories()
    ohe = pd.get_dummies(sub, prefix=list(item_cols), prefix_sep="=", dummy_na=False, dtype=bool)
    return ohe


def _format_itemset(items: frozenset[str] | set[str]) -> str:
    return " & ".join(sorted(str(x) for x in items))


def prune_redundant_rules(rules_df: pd.DataFrame) -> pd.DataFrame:
    """Remove rules `(A U {x} -> C)` dominated by a subset rule `(A -> C)`."""
    if rules_df.empty:
        return rules_df.copy()

    # Keep only single-consequent rules for clear interpretability.
    single = rules_df[rules_df["consequents"].map(len) == 1].copy()
    if single.empty:
        return single

    by_consequent: dict[frozenset[str], list[tuple[frozenset[str], float, float]]] = {}
    for _, row in single.iterrows():
        c = frozenset(row["consequents"])
        a = frozenset(row["antecedents"])
        by_consequent.setdefault(c, []).append((a, float(row["confidence"]), float(row["lift"])))

    keep_mask = []
    for _, row in single.iterrows():
        c = frozenset(row["consequents"])
        a = frozenset(row["antecedents"])
        conf = float(row["confidence"])
        lift = float(row["lift"])
        dominated = False
        for a_sub, conf_sub, lift_sub in by_consequent[c]:
            if a_sub < a and conf_sub >= conf - 1e-12 and lift_sub >= lift - 1e-12:
                dominated = True
                break
        keep_mask.append(not dominated)

    return single.loc[keep_mask].reset_index(drop=True)


def mine_subset(
    df: pd.DataFrame,
    item_cols: Sequence[str],
    min_support: float = PRIMARY_MIN_SUPPORT,
    max_len: int = MAX_ITEMSET_LEN,
    min_confidence: float = MIN_CONFIDENCE,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, int]]:
    """Run FP-Growth and extract pruned price-oriented and non-price rules."""
    ohe = build_boolean_matrix(df, item_cols)
    itemsets = fpgrowth(ohe, min_support=min_support, use_colnames=True, max_len=max_len)
    if itemsets.empty:
        empty = pd.DataFrame()
        return itemsets, empty, empty, {
            "n_transactions": int(len(df)),
            "n_unique_items": int(ohe.shape[1]),
            "n_frequent_itemsets": 0,
            "n_raw_rules": 0,
            "n_price_rules_retained": 0,
            "n_nonprice_rules_retained": 0,
        }

    raw_rules = association_rules(itemsets, metric="confidence", min_threshold=min_confidence)
    n_raw = int(len(raw_rules))
    if raw_rules.empty:
        empty = pd.DataFrame()
        return itemsets, empty, empty, {
            "n_transactions": int(len(df)),
            "n_unique_items": int(ohe.shape[1]),
            "n_frequent_itemsets": int(len(itemsets)),
            "n_raw_rules": 0,
            "n_price_rules_retained": 0,
            "n_nonprice_rules_retained": 0,
        }

    pruned = prune_redundant_rules(raw_rules)
    is_price_cons = pruned["consequents"].map(
        lambda s: len(s) == 1 and next(iter(s)).startswith("price_band=")
    )
    has_price_ant = pruned["antecedents"].map(
        lambda s: any(str(x).startswith("price_band=") for x in s)
    )

    price_rules = pruned[is_price_cons & (pruned["lift"] > MIN_PRICE_LIFT)].copy()
    nonprice_rules = pruned[
        (~is_price_cons)
        & (~has_price_ant)
        & (pruned["confidence"] >= MIN_NONPRICE_CONFIDENCE)
        & (pruned["lift"] >= MIN_NONPRICE_LIFT)
    ].copy()

    for frame in (price_rules, nonprice_rules):
        if not frame.empty:
            frame["antecedents_str"] = frame["antecedents"].map(_format_itemset)
            frame["consequent_str"] = frame["consequents"].map(_format_itemset)
            frame["antecedent_len"] = frame["antecedents"].map(len).astype(int)
            frame.sort_values(
                by=["lift", "confidence", "support"],
                ascending=[False, False, False],
                inplace=True,
            )
            frame.reset_index(drop=True, inplace=True)

    stats = {
        "n_transactions": int(len(df)),
        "n_unique_items": int(ohe.shape[1]),
        "n_frequent_itemsets": int(len(itemsets)),
        "n_raw_rules": n_raw,
        "n_price_rules_retained": int(len(price_rules)),
        "n_nonprice_rules_retained": int(len(nonprice_rules)),
    }
    return itemsets, price_rules, nonprice_rules, stats


def _export_rules_table(df_rules: pd.DataFrame, extra_cols: dict[str, Any] | None = None) -> pd.DataFrame:
    if df_rules.empty:
        return pd.DataFrame(
            columns=[
                *(list(extra_cols.keys()) if extra_cols else []),
                "antecedents_str",
                "consequent_str",
                "antecedent_len",
                "antecedent_support",
                "consequent_support",
                "support",
                "confidence",
                "lift",
                "leverage",
                "conviction",
            ]
        )
    cols = [
        "antecedents_str",
        "consequent_str",
        "antecedent_len",
        "antecedent support",
        "consequent support",
        "support",
        "confidence",
        "lift",
        "leverage",
        "conviction",
    ]
    out = df_rules[cols].rename(
        columns={
            "antecedent support": "antecedent_support",
            "consequent support": "consequent_support",
        }
    )
    if extra_cols:
        for idx, (k, v) in enumerate(extra_cols.items()):
            out.insert(idx, k, v)
    return out


def _export_itemsets_table(itemsets: pd.DataFrame, scope: str) -> pd.DataFrame:
    if itemsets.empty:
        return pd.DataFrame(columns=["scope", "itemset", "length", "support"])
    out = pd.DataFrame(
        {
            "scope": scope,
            "itemset": itemsets["itemsets"].map(_format_itemset),
            "length": itemsets["itemsets"].map(len).astype(int),
            "support": itemsets["support"].astype(float),
        }
    )
    return out.sort_values(by=["length", "support"], ascending=[True, False]).reset_index(drop=True)


def prepare_within_brand_subset(
    tx_df: pd.DataFrame,
    brand: str,
    min_model_pct: float = MIN_MODEL_WITHIN_BRAND_PCT,
    min_model_count: int = MIN_MODEL_WITHIN_BRAND_COUNT,
) -> tuple[pd.DataFrame, list[str]]:
    """Filter transactions for one brand and mask rare models below threshold."""
    sub = tx_df.loc[tx_df["make_clean"] == brand].copy()
    n_brand = len(sub)
    if n_brand == 0:
        return sub, []

    min_req = max(int(np.ceil(min_model_pct * n_brand)), int(min_model_count))
    model_counts = sub["model_clean"].dropna().value_counts()
    keep_models = model_counts[model_counts >= min_req].index.tolist()
    sub["model_clean"] = sub["model_clean"].where(sub["model_clean"].isin(keep_models), pd.NA)
    return sub, [str(m) for m in keep_models]


def run_module2_mining(output_root: str | Path = ".") -> dict[str, Any]:
    """Execute global and within-brand FP-Growth experiments and save results."""
    root = Path(output_root)
    tx_path = root / "data" / "processed" / "module2_transactions.parquet"
    tables_dir = root / "reports" / "results" / "tables"
    metrics_dir = root / "reports" / "results" / "metrics"
    tables_dir.mkdir(parents=True, exist_ok=True)
    metrics_dir.mkdir(parents=True, exist_ok=True)

    tx_df = pd.read_parquet(tx_path)
    n_tx = len(tx_df)

    # A. Global market patterns + support sensitivity
    sensitivity_rows = []
    primary_global_itemsets = pd.DataFrame()
    primary_global_price = pd.DataFrame()
    primary_global_nonprice = pd.DataFrame()
    primary_global_stats: dict[str, int] = {}

    for min_sup in SUPPORT_GRID:
        t0 = time.perf_counter()
        itemsets, price_r, nonprice_r, stats = mine_subset(
            tx_df,
            GLOBAL_ITEM_COLS,
            min_support=min_sup,
            max_len=MAX_ITEMSET_LEN,
            min_confidence=MIN_CONFIDENCE,
        )
        elapsed = round(time.perf_counter() - t0, 2)
        sensitivity_rows.append(
            {
                "scope": "global",
                "min_support": min_sup,
                "min_confidence": MIN_CONFIDENCE,
                "max_len": MAX_ITEMSET_LEN,
                "runtime_sec": elapsed,
                **stats,
            }
        )
        if abs(min_sup - PRIMARY_MIN_SUPPORT) < 1e-9:
            primary_global_itemsets = itemsets
            primary_global_price = price_r
            primary_global_nonprice = nonprice_r.head(TOP_NONPRICE_RULES_GLOBAL).copy()
            primary_global_stats = stats

    _export_itemsets_table(primary_global_itemsets, "global").to_csv(
        tables_dir / "module2_global_itemsets.csv", index=False
    )
    _export_rules_table(primary_global_price, {"scope": "global"}).to_csv(
        tables_dir / "module2_global_rules_price.csv", index=False
    )
    _export_rules_table(primary_global_nonprice, {"scope": "global"}).to_csv(
        tables_dir / "module2_global_rules_nonprice.csv", index=False
    )

    # B. Within-brand patterns for major brands (n >= 30,000)
    brand_counts = tx_df["make_clean"].dropna().value_counts()
    major_brands = [
        str(b) for b, cnt in brand_counts[brand_counts >= MIN_BRAND_TRANSACTIONS].items()
    ]

    brand_summary_rows = []
    brand_price_tables = []
    brand_nonprice_tables = []

    for brand in major_brands:
        sub_df, kept_models = prepare_within_brand_subset(tx_df, brand)
        t0 = time.perf_counter()
        _, b_price, b_nonprice, b_stats = mine_subset(
            sub_df,
            WITHIN_BRAND_ITEM_COLS,
            min_support=PRIMARY_MIN_SUPPORT,
            max_len=MAX_ITEMSET_LEN,
            min_confidence=MIN_CONFIDENCE,
        )
        elapsed = round(time.perf_counter() - t0, 2)
        brand_summary_rows.append(
            {
                "brand": brand,
                "n_transactions": int(len(sub_df)),
                "share_of_total_pct": round(float(len(sub_df) / max(n_tx, 1) * 100.0), 2),
                "n_qualifying_models": int(len(kept_models)),
                "min_support": PRIMARY_MIN_SUPPORT,
                "runtime_sec": elapsed,
                **b_stats,
            }
        )
        if not b_price.empty:
            brand_price_tables.append(_export_rules_table(b_price, {"brand": brand}))
        if not b_nonprice.empty:
            brand_nonprice_tables.append(
                _export_rules_table(b_nonprice.head(TOP_NONPRICE_RULES_PER_BRAND), {"brand": brand})
            )

    pd.DataFrame(sensitivity_rows).to_csv(tables_dir / "module2_support_sensitivity.csv", index=False)
    pd.DataFrame(brand_summary_rows).to_csv(tables_dir / "module2_within_brand_summary.csv", index=False)

    if brand_price_tables:
        pd.concat(brand_price_tables, ignore_index=True).to_csv(
            tables_dir / "module2_within_brand_rules_price.csv", index=False
        )
    else:
        _export_rules_table(pd.DataFrame(), {"brand": []}).to_csv(
            tables_dir / "module2_within_brand_rules_price.csv", index=False
        )

    if brand_nonprice_tables:
        pd.concat(brand_nonprice_tables, ignore_index=True).to_csv(
            tables_dir / "module2_within_brand_rules_nonprice.csv", index=False
        )
    else:
        _export_rules_table(pd.DataFrame(), {"brand": []}).to_csv(
            tables_dir / "module2_within_brand_rules_nonprice.csv", index=False
        )

    summary = {
        "n_transactions": int(n_tx),
        "config": {
            "support_grid": list(SUPPORT_GRID),
            "primary_min_support": PRIMARY_MIN_SUPPORT,
            "max_itemset_len": MAX_ITEMSET_LEN,
            "min_confidence": MIN_CONFIDENCE,
            "min_price_lift": MIN_PRICE_LIFT,
            "min_nonprice_confidence": MIN_NONPRICE_CONFIDENCE,
            "min_nonprice_lift": MIN_NONPRICE_LIFT,
            "min_brand_transactions": MIN_BRAND_TRANSACTIONS,
            "min_model_within_brand_pct": MIN_MODEL_WITHIN_BRAND_PCT,
            "min_model_within_brand_count": MIN_MODEL_WITHIN_BRAND_COUNT,
        },
        "global_support_sensitivity": sensitivity_rows,
        "global_primary_stats": primary_global_stats,
        "within_brand_summary": brand_summary_rows,
        "top_global_price_rules": _export_rules_table(primary_global_price.head(15)).to_dict(orient="records"),
    }
    with open(metrics_dir / "module2_mining_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    return summary
