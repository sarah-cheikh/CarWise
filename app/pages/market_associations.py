"""Interactive explorer for the frozen, audited Module 2 FP-Growth run."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from mlxtend.frequent_patterns import association_rules

from app.utils.backend import get_active_live_analysis
from app.utils.navigation import navigate_to
from src.association_rules.mine_rules import prune_redundant_rules
from src.services.market_patterns_service import DEFAULT_M2_RUN_DIR, RULE_FILES

RUN_DIR = DEFAULT_M2_RUN_DIR
ITEMSET_FILES = {
    "global": "global_frequent_itemsets.csv",
    "within_brand": "within_brand_frequent_itemsets.csv",
}

_FIELD_LABELS = {
    "age_band": "Vehicle age", "mileage_band": "Mileage", "power_band": "Power",
    "fuel_std": "Fuel", "transmission_std": "Transmission", "body_type_std": "Body type",
    "seller_country": "Seller country", "price_band": "Price segment", "model_clean": "Model",
    "make_item": "Manufacturer",
}
_VALUE_LABELS = {
    "automatic": "Automatic", "manual": "Manual", "semi_automatic": "Semi-automatic",
    "petrol": "Petrol", "diesel": "Diesel", "hybrid": "Hybrid", "plug_in_hybrid": "Plug-in hybrid",
    "electric": "Electric", "lpg": "LPG", "cng": "CNG", "other_make": "Other manufacturers",
    "other_country": "Other countries", "suv_offroad": "SUV / off-road", "small_car": "Small car",
    "compact": "Compact", "estate": "Estate", "coupe": "Coupe", "sedan": "Sedan",
}
_COUNTRIES = {"DE": "Germany", "NL": "Netherlands", "IT": "Italy", "AT": "Austria", "BE": "Belgium",
             "CH": "Switzerland", "ES": "Spain", "FR": "France", "DK": "Denmark", "LU": "Luxembourg", "CZ": "Czechia"}
PROJECT_ROOT = Path(__file__).resolve().parents[2]
LEGACY_SUMMARY_PATH = PROJECT_ROOT / "reports" / "results" / "metrics" / "module2_mining_summary.json"
LEGACY_SENSITIVITY_PATH = PROJECT_ROOT / "reports" / "results" / "tables" / "module2_support_sensitivity.csv"
SENSITIVITY_HISTORY_GLOB = "module2-support-sensitivity-dev-*/experiment_history.json"


@st.cache_data(show_spinner="Loading the audited association results…")
def load_association_results(run_dir: str | Path = RUN_DIR) -> dict[str, Any]:
    """Load only the frozen development run used by the vehicle-pattern service."""
    root = Path(run_dir)
    metadata = json.loads((root / "run_metadata.json").read_text(encoding="utf-8"))
    audit = json.loads((root / "preparation_audit.json").read_text(encoding="utf-8"))
    if metadata.get("status") != "completed" or "historical_test_seed42" not in metadata.get("excluded_partitions", []):
        raise ValueError("The configured association run is not a completed development-only run.")

    rules: dict[str, pd.DataFrame] = {}
    for (scope, kind), filename in RULE_FILES.items():
        frame = pd.read_csv(root / "tables" / filename)
        frame["rule_type"] = "Price segment" if kind == "price" else "Vehicle attributes"
        if scope == "global":
            frame["brand"] = pd.NA
        rules[f"{scope}_{kind}"] = frame

    itemsets: dict[str, pd.DataFrame] = {
        key: pd.read_csv(root / "tables" / filename)
        for key, filename in ITEMSET_FILES.items()
    }
    return {"metadata": metadata, "audit": audit, "rules": rules, "itemsets": itemsets}


def _friendly_item(item: object) -> str:
    raw = str(item or "").strip()
    if "=" not in raw:
        return raw.replace("_", " ").strip().title()
    field, value = raw.split("=", 1)
    label = _FIELD_LABELS.get(field, field.replace("_", " ").title())
    value_label = _VALUE_LABELS.get(value, value)
    if field == "age_band":
        value_label = f"{value_label} years"
    elif field == "mileage_band":
        value_label = value_label.replace("k", ",000") + " km" if "k" in value_label else f"{value_label} km"
    elif field == "power_band":
        value_label = f"{value_label} hp"
    elif field == "seller_country":
        value_label = _COUNTRIES.get(value, value)
    elif field == "price_band":
        value_label = {
            "<10k": "Under €10,000", "10k-20k": "€10,000–€20,000", "20k-35k": "€20,000–€35,000",
            "35k-60k": "€35,000–€60,000", "60k-100k": "€60,000–€100,000", ">=100k": "€100,000 or more",
        }.get(value, value)
    else:
        value_label = str(value_label).replace("_", " ").strip().title()
    return f"{label}: {value_label}"


def _friendly_itemset(value: object) -> str:
    items = str(value or "").split(" & ")
    return " + ".join(_friendly_item(item) for item in items if item)


def _rule_explanation(row: pd.Series) -> str:
    antecedent = _friendly_itemset(row["antecedents_str"])
    consequent = _friendly_item(row["consequent_str"])
    scope_n = int(row.get("transactions_in_scope", 0) or 0)
    count = int(row.get("support_count", round(float(row["support"]) * scope_n)))
    return (
        f"Among listing groups with {antecedent}, {float(row['confidence']):.0%} also had {consequent}. "
        f"This combination appeared in {float(row['support']):.1%} of the {scope_n:,} groups ({count:,} groups). "
        f"The consequent was {float(row['lift']):.2f}× as common in this group as overall."
    )


def _rule_mask(rules: pd.DataFrame, *, fuel: list[str], transmission: list[str], price: list[str]) -> pd.Series:
    items = rules["antecedents_str"].fillna("") + " & " + rules["consequent_str"].fillna("")
    mask = pd.Series(True, index=rules.index)
    for field, selected in (("fuel_std", fuel), ("transmission_std", transmission), ("price_band", price)):
        if selected:
            field_items = items.str.split(" & ").map(set)
            mask &= field_items.map(lambda values: bool(values.intersection({f"{field}={value}" for value in selected})))
    return mask


def _prepare_itemsets(frame: pd.DataFrame, n_transactions: int, min_support: float,
                      lengths: list[int], search: str) -> pd.DataFrame:
    out = frame.copy()
    out["support"] = pd.to_numeric(out["support"], errors="coerce")
    out["length"] = pd.to_numeric(out["length"], errors="coerce").fillna(0).astype(int)
    out = out.loc[out["support"].ge(min_support) & out["length"].isin(lengths)].copy()
    if search.strip():
        query = search.casefold().strip()
        labels = out["itemset"].map(_friendly_itemset).str.casefold()
        out = out.loc[labels.str.contains(query, regex=False)].copy()
    out["support_count"] = np.rint(out["support"] * n_transactions).astype("int64")
    out["Combination"] = out["itemset"].map(_friendly_itemset)
    out["Listings"] = out["support_count"].map(lambda n: f"{n:,}")
    out["Support"] = out["support"].map(lambda x: f"{x:.1%}")
    return out.sort_values(["support_count", "length"], ascending=[False, False], kind="mergesort")


def _network_figure(rules: pd.DataFrame) -> go.Figure:
    """Render a deterministic bipartite rule graph: antecedent combinations to consequents."""
    chosen = rules.head(12)
    antecedents = list(dict.fromkeys(chosen["antecedents_str"].tolist()))
    consequents = list(dict.fromkeys(chosen["consequent_str"].tolist()))
    left_y = {item: (len(antecedents) - i - 1) for i, item in enumerate(antecedents)}
    right_y = {item: (len(consequents) - i - 1) for i, item in enumerate(consequents)}
    fig = go.Figure()
    edge_x: list[float | None] = []
    edge_y: list[float | None] = []
    for _, row in chosen.iterrows():
        source, target = row["antecedents_str"], row["consequent_str"]
        edge_x.extend([0, 1, None])
        edge_y.extend([left_y[source], right_y[target], None])
    if edge_x:
        fig.add_trace(go.Scatter(x=edge_x, y=edge_y, mode="lines", line={"color": "rgba(20, 125, 120, .24)", "width": 1.5},
                                 hoverinfo="skip", showlegend=False))
    for x, values, y_map, color in (
        (0, antecedents, left_y, "#203A56"), (1, consequents, right_y, "#147D78"),
    ):
        fig.add_trace(go.Scatter(
            x=[x] * len(values), y=[y_map[value] for value in values], mode="markers+text",
            text=[_friendly_itemset(value) for value in values], textposition="middle left" if x == 0 else "middle right",
            marker={"size": 16, "color": color}, customdata=values,
            hovertemplate="%{text}<extra></extra>", showlegend=False,
        ))
    fig.update_layout(height=max(350, 45 * max(len(antecedents), len(consequents))),
                      margin={"l": 180, "r": 180, "t": 22, "b": 25},
                      xaxis={"visible": False, "range": [-0.32, 1.32]}, yaxis={"visible": False},
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font={"family": "Inter, Segoe UI, Arial, sans-serif", "color": "#172B4D"})
    return fig


def _rules_from_itemsets(itemsets: pd.DataFrame, min_confidence: float) -> pd.DataFrame:
    """Recreate rule metrics from a complete saved frequent-itemset artifact."""
    if itemsets.empty:
        return pd.DataFrame(columns=["antecedents_str", "consequent_str", "support", "confidence", "lift"])
    prepared = itemsets.copy()
    prepared["itemsets"] = prepared["itemset"].fillna("").map(
        lambda text: frozenset(item for item in str(text).split(" & ") if item)
    )
    raw = association_rules(prepared[["itemsets", "support"]], metric="confidence", min_threshold=min_confidence)
    raw["antecedents_str"] = raw["antecedents"].map(lambda items: " & ".join(sorted(items)))
    raw["consequent_str"] = raw["consequents"].map(lambda items: " & ".join(sorted(items)))
    raw["rule_type"] = raw["consequent_str"].str.startswith("price_band=").map(
        {True: "Price segment", False: "Vehicle attributes"}
    )
    return raw


def _experiment_history(data: dict[str, Any]) -> tuple[pd.DataFrame, dict[str, pd.DataFrame], dict[str, pd.DataFrame]]:
    """Combine lineage-verified baseline and genuine legacy support-sweep records."""
    metadata = data["metadata"]
    baseline_id = str(metadata["run_id"])
    baseline_rules = _rules_from_itemsets(data["itemsets"]["global"], float(metadata["config"]["min_confidence"]))
    expected_baseline_rules = int(metadata["global_stats"]["n_raw_rules"])
    if len(baseline_rules) != expected_baseline_rules:
        raise ValueError(f"Saved development itemsets reproduce {len(baseline_rules)} rules, expected {expected_baseline_rules}.")
    baseline_row = {
        "experiment_id": baseline_id, "algorithm": "FP-Growth", "min_support": float(metadata["config"]["min_support"]),
        "min_confidence": float(metadata["config"]["min_confidence"]), "min_lift": "Price >1.05; attributes ≥1.25",
        "transactions": int(metadata["transactions_after_representatives"]),
        "frequent_itemsets": int(metadata["global_stats"]["n_frequent_itemsets"]),
        "generated_rules": expected_baseline_rules, "duration_seconds": float(metadata["global_runtime_seconds"]),
        "status": "Completed · selected · lineage verified", "cohort": "Frozen development population",
        "eligible_for_selection": True,
    }
    rows = [baseline_row]
    rule_sets = {baseline_id: baseline_rules}
    itemset_sets = {baseline_id: data["itemsets"]["global"].copy()}

    if LEGACY_SUMMARY_PATH.exists() and LEGACY_SENSITIVITY_PATH.exists():
        summary = json.loads(LEGACY_SUMMARY_PATH.read_text(encoding="utf-8"))
        sensitivity = pd.read_csv(LEGACY_SENSITIVITY_PATH)
        saved_itemsets = pd.read_csv(PROJECT_ROOT / "reports" / "results" / "tables" / "module2_global_itemsets.csv")
        for record in summary.get("global_support_sensitivity", []):
            if record.get("scope") != "global":
                continue
            support = float(record["min_support"])
            # The legacy artifact has no run ID; disclose that in the visible label.
            experiment_id = f"ID not recorded · support {support:.0%}"
            saved_row = sensitivity.loc[np.isclose(sensitivity["min_support"], support)]
            if saved_row.empty:
                continue
            row = saved_row.iloc[0]
            selected_itemsets = saved_itemsets.loc[pd.to_numeric(saved_itemsets["support"], errors="coerce").ge(support)].copy()
            generated_rules = _rules_from_itemsets(selected_itemsets, float(record["min_confidence"]))
            if len(selected_itemsets) != int(record["n_frequent_itemsets"]) or len(generated_rules) != int(record["n_raw_rules"]):
                raise ValueError(f"Legacy artifact reconstruction did not match saved counts for support {support:.0%}.")
            rows.append({
                "experiment_id": experiment_id, "algorithm": "FP-Growth", "min_support": support,
                "min_confidence": float(record["min_confidence"]), "min_lift": "Price >1.05; attributes ≥1.25",
                "transactions": int(record["n_transactions"]), "frequent_itemsets": int(record["n_frequent_itemsets"]),
                "generated_rules": int(record["n_raw_rules"]), "duration_seconds": float(row["runtime_sec"]),
                "status": "Completed · legacy · lineage unverified; excluded from selection",
                "cohort": "Pre-split full population (not comparable to frozen development run)", "eligible_for_selection": False,
            })
            rule_sets[experiment_id] = generated_rules
            itemset_sets[experiment_id] = selected_itemsets

    for history_path in sorted((PROJECT_ROOT / "reports" / "experiments").glob(SENSITIVITY_HISTORY_GLOB)):
        try:
            history = json.loads(history_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if history.get("status") != "completed":
            continue
        for record in history.get("experiments", []):
            if record.get("status") != "completed":
                continue
            exp_id = f"{history.get('experiment_set_id', history_path.parent.name)}:{record['experiment_id']}"
            saved_itemsets = pd.read_csv(history_path.parent / record["frequent_itemsets_path"])
            generated_rules = _rules_from_itemsets(saved_itemsets, float(record["min_confidence"]))
            expected_count = int(record["n_generated_rules"])
            if len(generated_rules) != expected_count:
                raise ValueError(f"Saved sensitivity itemsets reproduce {len(generated_rules)} rules, expected {expected_count} for {exp_id}.")
            sample_n = int(record["transactions"])
            cohort = f"Frozen development sample ({sample_n:,} transactions)" if sample_n < int(history.get("full_development_transactions", sample_n)) else "Frozen development population"
            lift_label = (
                f"Price >{record['price_rule_min_lift_strictly_greater_than']:.2f}; "
                f"attributes ≥{record['vehicle_attribute_rule_min_lift']:.2f}"
            )
            rows.append({
                "experiment_id": exp_id, "algorithm": record.get("algorithm", "FP-Growth"),
                "min_support": float(record["min_support"]), "min_confidence": float(record["min_confidence"]),
                "min_lift": lift_label, "transactions": sample_n,
                "frequent_itemsets": int(record["frequent_itemsets"]), "generated_rules": expected_count,
                "duration_seconds": float(record["execution_duration_seconds"]), "status": "Completed · new development experiment",
                "cohort": cohort, "eligible_for_selection": False,
            })
            rule_sets[exp_id] = generated_rules
            itemset_sets[exp_id] = saved_itemsets

    experiments = pd.DataFrame(rows).sort_values(["eligible_for_selection", "min_support"], ascending=[False, False], kind="mergesort")
    return experiments.reset_index(drop=True), rule_sets, itemset_sets


def _redundancy_summary(rules: pd.DataFrame) -> tuple[int, int]:
    if rules.empty:
        return 0, 0
    single_count = int(rules["consequents"].map(len).eq(1).sum())
    pruned_count = len(prune_redundant_rules(rules))
    return max(0, single_count - pruned_count), single_count


def _filter_experiment_rules(rules: pd.DataFrame, confidence_floor: float, search: str) -> pd.DataFrame:
    filtered = rules.loc[rules["confidence"].ge(confidence_floor)].copy()
    if search.strip():
        query = search.casefold().strip()
        labels = (filtered["antecedents_str"] + " & " + filtered["consequent_str"]).map(
            lambda value: " ".join(_friendly_item(item) for item in value.split(" & "))
        ).str.casefold()
        filtered = filtered.loc[labels.str.contains(query, regex=False)].copy()
    return filtered


def _incomplete_experiment_attempts() -> list[dict[str, Any]]:
    attempts: list[dict[str, Any]] = []
    for history_path in sorted((PROJECT_ROOT / "reports" / "experiments").glob(SENSITIVITY_HISTORY_GLOB)):
        try:
            history = json.loads(history_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if history.get("status") == "completed":
            continue
        for row in history.get("experiments", []):
            attempts.append({"experiment_set_id": history.get("experiment_set_id", history_path.parent.name), **row})
    return attempts


def _render_experiments_section(data: dict[str, Any]) -> None:
    st.divider()
    st.header("Experiments & Model Selection")
    try:
        experiments, rule_sets, itemset_sets = _experiment_history(data)
    except Exception as exc:
        st.error(f"Experiment artifacts could not be verified: {exc}")
        st.info("The audited Market Associations rule explorer remains available below.")
        return

    selected = experiments.loc[experiments["eligible_for_selection"]].iloc[0]
    selected_rules = rule_sets[selected["experiment_id"]]
    median_confidence = float(selected_rules["confidence"].median()) if not selected_rules.empty else float("nan")
    median_lift = float(selected_rules["lift"].median()) if not selected_rules.empty else float("nan")
    redundant_removed, single_rules = _redundancy_summary(selected_rules)

    st.subheader("Selected Configuration")
    st.success(
        f"{selected['experiment_id']} · {selected['min_support']:.0%} minimum support · "
        f"{selected['min_confidence']:.0%} minimum confidence · frozen development population"
    )
    m1, m2, m3, m4, m5, m6 = st.columns(6)
    m1.metric("Minimum support", f"{selected['min_support']:.0%}")
    m2.metric("Minimum confidence", f"{selected['min_confidence']:.0%}")
    m3.metric("Frequent itemsets", f"{int(selected['frequent_itemsets']):,}")
    m4.metric("Generated rules", f"{int(selected['generated_rules']):,}")
    m5.metric("Median confidence · raw rules", f"{median_confidence:.1%}")
    m6.metric("Median lift · raw rules", f"{median_lift:.2f}×")
    st.caption(
        f"Redundancy pruning removes {redundant_removed:,} dominated rules from {single_rules:,} single-consequent candidates "
        "when recomputed with the repository's saved itemsets and pruning method. Rule coverage was not measured and is not shown."
    )
    st.markdown(
        "The pinned configuration was selected for the application using the recorded 2% minimum-evidence floor, "
        "minimum confidence 0.50, maximum itemset length 4, and rule-quality gates (price lift >1.05; vehicle-attribute "
        "confidence ≥0.65 and lift ≥1.25). Redundant subset rules are pruned. Displayed price patterns are ranked by "
        "support count, confidence, and lift, with antecedent length limited to three. The report does not record a formal "
        "hyperparameter-optimization objective, so this is the documented selected configuration, not a claim that it is "
        "universally optimal or that the largest rule count is best."
    )

    st.subheader("Experimental methodology")
    verified_new_count = int(experiments["status"].eq("Completed · new development experiment").sum())
    methodology = (
        f"The repository records three genuine global FP-Growth support-sensitivity runs at 2%, 3%, and 5% support, "
        "all using 0.50 minimum confidence and maximum itemset length 4. Those archived runs used 1,639,534 transactions, "
        "but their per-run IDs and split lineage are not documented; they are shown as historical exploration and excluded from selecting "
        "the current model. The current 2% run uses the frozen development-only population of 975,463 listing groups. "
    )
    if verified_new_count:
        methodology += f"{verified_new_count} newly completed development-only sensitivity experiment(s) are also included. "
    methodology += "Saved itemset artifacts are checked against each run's recorded generated-rule count."
    st.markdown(methodology)
    st.markdown(
        "**Support** is the minimum share of transactions containing an item combination. **Confidence** is the minimum "
        "share of antecedent transactions that also contain the consequent. **Lift** compares that consequent frequency "
        "with its overall frequency; the mining code applies separate price and vehicle-attribute lift gates. Higher support "
        "usually yields fewer itemsets. Confidence and lift distributions below use generated rules reconstructed from the "
        "saved frequent-itemset outputs and verified against each recorded rule count. Historical runs are not used for "
        "current model selection because their data lineage cannot be verified."
    )

    table = experiments[["experiment_id", "min_support", "min_confidence", "min_lift", "transactions",
                        "frequent_itemsets", "generated_rules", "duration_seconds", "status"]].copy()
    table = table.rename(columns={"experiment_id": "Experiment ID / configuration", "min_support": "Min support",
                                  "min_confidence": "Min confidence", "min_lift": "Min lift",
                                  "transactions": "Transactions", "frequent_itemsets": "Frequent itemsets",
                                  "generated_rules": "Rules", "duration_seconds": "Duration (s)"})
    table["Min support"] = table["Min support"].map(lambda value: f"{value:.0%}")
    table["Min confidence"] = table["Min confidence"].map(lambda value: f"{value:.0%}")
    table["Duration (s)"] = table["Duration (s)"].map(lambda value: f"{value:.2f}")
    st.dataframe(table, use_container_width=True, hide_index=True)
    st.warning(
        "The 2%, 3%, and 5% historical rows are genuine completed runs, but use an older 1,639,534-transaction population "
        "with no verified split manifest. Their sensitivity pattern is informative as history only; their counts and rule "
        "quality are excluded from the selected development-only configuration."
    )
    incomplete = _incomplete_experiment_attempts()
    if incomplete:
        with st.expander("Incomplete development-only experiment attempts"):
            st.caption("These attempts were stopped before producing a completed FP-Growth result. They are recorded for transparency and are not included in the comparison charts or model selection.")
            st.dataframe(pd.DataFrame(incomplete), use_container_width=True, hide_index=True)

    st.markdown("**Configuration comparison**")
    comparable = experiments.loc[~experiments["eligible_for_selection"]].copy().sort_values("min_support")
    if comparable.empty:
        st.info("Only one completed, lineage-verified configuration is available; no support-sensitivity comparison is recorded.")
    else:
        chart_data = comparable.copy()
        left, right = st.columns(2)
        with left:
            st.markdown("Frequent itemsets by minimum support · historical sweep")
            fig = px.line(chart_data, x="min_support", y="frequent_itemsets", color="cohort", line_group="cohort", markers=True, text="frequent_itemsets",
                          labels={"min_support": "Minimum support", "frequent_itemsets": "Frequent itemsets"},
                          color_discrete_sequence=["#147D78"])
            fig.update_traces(textposition="top center", hovertemplate="Support %{x:.0%}<br>Itemsets %{y:,}<extra></extra>")
            fig.update_layout(xaxis_tickformat=".0%", showlegend=False, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
        with right:
            st.markdown("Generated rules by minimum support · historical sweep")
            fig = px.line(chart_data, x="min_support", y="generated_rules", color="cohort", line_group="cohort", markers=True, text="generated_rules",
                          labels={"min_support": "Minimum support", "generated_rules": "Generated rules"},
                          color_discrete_sequence=["#203A56"])
            fig.update_traces(textposition="top center", hovertemplate="Support %{x:.0%}<br>Rules %{y:,}<extra></extra>")
            fig.update_layout(xaxis_tickformat=".0%", showlegend=False, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
        distributions = []
        for exp_id in comparable["experiment_id"]:
            rules = rule_sets[exp_id]
            experiment_row = comparable.loc[comparable["experiment_id"] == exp_id].iloc[0]
            label = f"{experiment_row['cohort']} · {experiment_row['min_support']:.0%}"
            distributions.append(rules.assign(Configuration=label))
        distribution_frame = pd.concat(distributions, ignore_index=True)
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("Confidence distribution · historical sweep")
            fig = px.box(distribution_frame, x="Configuration", y="confidence", points=False,
                         labels={"confidence": "Confidence", "Configuration": "Experiment"},
                         color_discrete_sequence=["#147D78"])
            fig.update_layout(yaxis_tickformat=".0%", showlegend=False, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
        with c2:
            st.markdown("Lift distribution · historical sweep")
            fig = px.box(distribution_frame, x="Configuration", y="lift", points=False,
                         labels={"lift": "Lift (×)", "Configuration": "Experiment"},
                         color_discrete_sequence=["#D39236"])
            fig.update_layout(showlegend=False, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

    st.subheader("Inspect an experiment")
    experiment_options = experiments["experiment_id"].tolist()
    chosen_id = st.selectbox("Saved run to inspect", experiment_options, index=experiment_options.index(selected["experiment_id"]), key="assoc_experiment_detail")
    chosen_meta = experiments.loc[experiments["experiment_id"] == chosen_id].iloc[0]
    rule_frame = rule_sets[chosen_id].copy()
    itemset_frame = itemset_sets[chosen_id].copy()
    selected_same = chosen_id == selected["experiment_id"]
    if not selected_same:
        st.caption("Comparison against selected development configuration: "
                   f"{int(chosen_meta['frequent_itemsets']) - int(selected['frequent_itemsets']):+,} frequent itemsets and "
                   f"{int(chosen_meta['generated_rules']) - int(selected['generated_rules']):+,} generated rules; "
                   "transaction populations differ, so absolute-count differences are descriptive only.")
    filter_col, search_col = st.columns([1, 2])
    with filter_col:
        confidence_floor = st.slider("Rule confidence at least", 0.50, 1.00, 0.50, 0.05, format="%.0f%%", key="assoc_experiment_conf")
    with search_col:
        rule_search = st.text_input("Search experiment rules", placeholder="e.g., Diesel, Manual, €20,000", key="assoc_experiment_search")
    rule_frame = _filter_experiment_rules(rule_frame, confidence_floor, rule_search)
    display_rules = rule_frame.copy()
    display_rules["If"] = display_rules["antecedents_str"].map(_friendly_itemset)
    display_rules["Then"] = display_rules["consequent_str"].map(_friendly_itemset)
    display_rules["Support"] = display_rules["support"].map(lambda value: f"{value:.1%}")
    display_rules["Confidence"] = display_rules["confidence"].map(lambda value: f"{value:.1%}")
    display_rules["Lift"] = display_rules["lift"].map(lambda value: f"{value:.2f}×")
    tab_rules, tab_itemsets = st.tabs(["Rules", "Frequent itemsets"])
    with tab_rules:
        st.caption(f"Showing {len(display_rules):,} of {len(rule_sets[chosen_id]):,} generated rules from this experiment.")
        st.dataframe(display_rules[["If", "Then", "Support", "Confidence", "Lift"]], use_container_width=True, hide_index=True)
    with tab_itemsets:
        itemset_view = _prepare_itemsets(itemset_frame, int(chosen_meta["transactions"]),
                                         float(chosen_meta["min_support"]), [1, 2, 3, 4], "")
        st.caption(f"Showing {len(itemset_view):,} frequent itemsets from this experiment.")
        st.dataframe(itemset_view[["Combination", "length", "Listings", "Support"]].rename(columns={"length": "Items"}),
                     use_container_width=True, hide_index=True)


def render() -> None:
    st.markdown("<div class='cw-eyebrow'>MARKET INTELLIGENCE · SAVED ASSOCIATIONS</div>", unsafe_allow_html=True)
    st.write(
        "Explore characteristics that appeared together in the application’s saved listing groups. "
        "These are descriptive patterns, not causes or predictions for an individual car."
    )
    active = get_active_live_analysis(st.session_state)
    c_match, c_method = st.columns([1.5, 1])
    with c_match:
        match_label = "Open Vehicle Market Matches" if active else "Set up Vehicle Market Matches"
        if st.button(match_label, key="market_insights_vehicle_patterns"):
            navigate_to("market_patterns")
            return
    with c_method:
        if st.button("Research & Methodology", key="market_associations_methodology"):
            navigate_to("research_methodology")
            return
    if not active:
        st.caption("Vehicle-specific matches are available after you start or reopen a vehicle analysis.")

    try:
        data = load_association_results()
    except Exception as exc:
        st.error(f"The saved market association results could not be loaded: {exc}")
        return
    metadata = data["metadata"]
    config = metadata["config"]
    brands = [row["brand"] for row in metadata.get("eligible_brands", [])]

    with st.container(border=True):
        st.markdown("**Choose the market scope and pattern type**")
        st.caption("The controls below filter saved rules and itemsets. They do not run or retrain FP-Growth.")

    scope_col, brand_col, kind_col = st.columns([1.1, 1.2, 1.0])
    with scope_col:
        scope_choice = st.selectbox("Mining scope", ["Overall market mix", "Within one manufacturer"], key="assoc_scope")
    within_brand = scope_choice == "Within one manufacturer"
    with brand_col:
        chosen_brand = st.selectbox("Manufacturer", brands, disabled=not within_brand, key="assoc_brand")
    with kind_col:
        rule_kind = st.selectbox("Association type", ["All rules", "Price segment", "Vehicle attributes"], key="assoc_kind")

    brand_record = next((row for row in metadata.get("eligible_brands", []) if row["brand"] == chosen_brand), {})
    if within_brand:
        n_transactions = int(brand_record.get("n_transactions", 0))
        n_itemsets = int(brand_record.get("n_frequent_itemsets", 0))
        n_generated = int(brand_record.get("n_raw_rules", 0))
        scope_label = f"{chosen_brand.replace('-', ' ').title()} listings"
        itemsets = data["itemsets"]["within_brand"].loc[
            data["itemsets"]["within_brand"]["scope"] == f"within_brand:{chosen_brand}"
        ].copy()
        price_rules = data["rules"]["within_brand_price"].loc[data["rules"]["within_brand_price"]["brand"] == chosen_brand]
        nonprice_rules = data["rules"]["within_brand_non_price"].loc[data["rules"]["within_brand_non_price"]["brand"] == chosen_brand]
    else:
        global_stats = metadata["global_stats"]
        n_transactions = int(metadata["transactions_after_representatives"])
        n_itemsets = int(global_stats["n_frequent_itemsets"])
        n_generated = int(global_stats["n_raw_rules"])
        scope_label = "Overall market mix (manufacturer excluded from mined items)"
        itemsets = data["itemsets"]["global"].copy()
        price_rules = data["rules"]["global_price"]
        nonprice_rules = data["rules"]["global_non_price"]

    rules = pd.concat([price_rules, nonprice_rules], ignore_index=True)
    if rule_kind != "All rules":
        rules = rules.loc[rules["rule_type"] == rule_kind].copy()

    price_values = sorted({str(item).split("=", 1)[1] for item in rules["consequent_str"].dropna()
                           if str(item).startswith("price_band=")})
    fuel_values = sorted({str(item).split("=", 1)[1] for text in rules["antecedents_str"].fillna("") + " & " + rules["consequent_str"].fillna("")
                          for item in text.split(" & ") if item.startswith("fuel_std=")})
    transmission_values = sorted({str(item).split("=", 1)[1] for text in rules["antecedents_str"].fillna("") + " & " + rules["consequent_str"].fillna("")
                                  for item in text.split(" & ") if item.startswith("transmission_std=")})

    t1, t2, t3 = st.columns(3)
    with t1:
        minimum_support = st.slider("Minimum support", 0.02, 0.50, 0.02, 0.005, format="%.1f%%", key="assoc_min_support")
    with t2:
        minimum_confidence = st.slider("Minimum confidence", 0.50, 1.00, float(config["min_confidence"]), 0.01,
                                       format="%.0f%%", key="assoc_min_confidence")
    with t3:
        minimum_lift = st.slider("Minimum lift", 1.00, 10.00, 1.05, 0.05, format="%.2f×", key="assoc_min_lift")

    f1, f2, f3 = st.columns(3)
    with f1:
        selected_fuel = st.multiselect("Fuel", fuel_values, format_func=lambda value: _friendly_item(f"fuel_std={value}"), key="assoc_fuel")
    with f2:
        selected_transmission = st.multiselect("Transmission", transmission_values,
                                               format_func=lambda value: _friendly_item(f"transmission_std={value}"), key="assoc_transmission")
    with f3:
        selected_price = st.multiselect("Price segment", price_values,
                                        format_func=lambda value: _friendly_item(f"price_band={value}"), key="assoc_price")

    candidate_count = len(rules)
    rules = rules.loc[
        pd.to_numeric(rules["support"], errors="coerce").ge(minimum_support)
        & pd.to_numeric(rules["confidence"], errors="coerce").ge(minimum_confidence)
        & pd.to_numeric(rules["lift"], errors="coerce").ge(minimum_lift)
    ].copy()
    if selected_fuel or selected_transmission or selected_price:
        rules = rules.loc[_rule_mask(rules, fuel=selected_fuel, transmission=selected_transmission, price=selected_price)].copy()

    sort_by = st.selectbox("Sort rules by", ["Lift", "Confidence", "Support"], key="assoc_sort")
    sort_column = {"Lift": "lift", "Confidence": "confidence", "Support": "support"}[sort_by]
    rules = rules.sort_values([sort_column, "support", "confidence", "lift"], ascending=False, kind="mergesort").reset_index(drop=True)

    k1, k2, k3, k4, k5, k6 = st.columns(6)
    k1.metric("Listing groups analyzed", f"{n_transactions:,}")
    k2.metric("Frequent itemsets", f"{n_itemsets:,}")
    k3.metric("Rules generated", f"{n_generated:,}")
    k4.metric("Rules passing current filters", f"{len(rules):,}", f"of {candidate_count:,} saved rules in this view")
    k5.metric("Minimum support", f"{minimum_support:.1%}")
    k6.metric("Minimum confidence", f"{minimum_confidence:.0%}")
    st.caption(
        f"Scope: {scope_label}. Interactive controls filter the saved run; they do not rerun FP-Growth. "
        f"The discovery floor is {float(config['min_support']):.0%} support, maximum itemset length "
        f"{int(config['max_itemset_len'])}, and {float(config['min_confidence']):.0%} confidence. "
        f"Price rules also require lift > {float(config['min_price_lift_strictly_greater_than']):.2f}; "
        f"vehicle-attribute rules require confidence ≥ {float(config['nonprice_min_confidence']):.0%} and lift ≥ {float(config['nonprice_min_lift']):.2f}."
    )

    st.subheader("Association rule explorer")
    st.caption("Each row is an observed rule from the audited FP-Growth run. Associations describe listing co-occurrence; they do not predict a particular vehicle's price.")
    if rules.empty:
        st.info("No saved rules meet these filters. Lower the thresholds or clear a feature filter; results cannot go below the run's 2% support floor.")
    else:
        chart_col, network_col = st.columns([1.15, 1])
        with chart_col:
            st.markdown("**Strongest lift among the filtered rules**")
            top = rules.head(12).copy()
            top["rule_label"] = top.apply(lambda row: f"{_friendly_itemset(row['antecedents_str'])} → {_friendly_item(row['consequent_str'])}", axis=1)
            fig = px.bar(top.sort_values("lift"), x="lift", y="rule_label", orientation="h",
                         color_discrete_sequence=["#147D78"], labels={"lift": "Lift (×)", "rule_label": "If → then"},
                         hover_data={"support": ":.1%", "confidence": ":.1%", "support_count": ":,", "rule_label": True})
            fig.update_layout(showlegend=False, yaxis_title="", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                              font={"family": "Inter, Segoe UI, Arial, sans-serif", "color": "#172B4D"})
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
        with network_col:
            st.markdown("**Rule network**")
            st.caption("Left: full antecedent combination · Right: consequent. Edges are saved rules.")
            st.plotly_chart(_network_figure(rules), use_container_width=True, config={"displayModeBar": False})

        st.markdown("**Support and confidence across the filtered rules**")
        scatter = rules.copy()
        scatter["rule_label"] = scatter.apply(lambda row: f"{_friendly_itemset(row['antecedents_str'])} → {_friendly_item(row['consequent_str'])}", axis=1)
        scatter["support_count"] = pd.to_numeric(scatter["support_count"], errors="coerce")
        fig = px.scatter(scatter, x="support", y="confidence", color="lift", size="support_count", size_max=22,
                         hover_name="rule_label", hover_data={"support": ":.1%", "confidence": ":.1%", "lift": ":.2f", "support_count": ":,"},
                         color_continuous_scale=["#A7DAD3", "#147D78"], labels={"support": "Support", "confidence": "Confidence", "lift": "Lift (×)"})
        fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                          font={"family": "Inter, Segoe UI, Arial, sans-serif", "color": "#172B4D"})
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

        display_rules = rules.copy()
        display_rules["If"] = display_rules["antecedents_str"].map(_friendly_itemset)
        display_rules["Then"] = display_rules["consequent_str"].map(_friendly_item)
        display_rules["Listings"] = pd.to_numeric(display_rules["support_count"], errors="coerce").fillna(0).astype(int).map(lambda n: f"{n:,}")
        display_rules["Support"] = display_rules["support"].map(lambda x: f"{x:.1%}")
        display_rules["Confidence"] = display_rules["confidence"].map(lambda x: f"{x:.1%}")
        display_rules["Lift"] = display_rules["lift"].map(lambda x: f"{x:.2f}×")
        display_rules["Explanation"] = display_rules.apply(_rule_explanation, axis=1)
        st.dataframe(display_rules[["If", "Then", "Listings", "Support", "Confidence", "Lift", "Explanation"]],
                     use_container_width=True, hide_index=True)

    st.subheader("Frequent itemsets")
    st.caption("An itemset is a combination found together in at least the run's minimum-support share of listing groups. It has no direction; association rules add an IF → THEN direction.")
    i1, i2, i3 = st.columns([1.2, 1.6, 1.0])
    with i1:
        lengths = st.multiselect("Itemset size", [1, 2, 3, 4], default=[2, 3, 4], key="assoc_itemset_lengths")
    with i2:
        search = st.text_input("Find an item or category", placeholder="e.g., Diesel, SUV, €20,000", key="assoc_itemset_search")
    with i3:
        itemset_sort = st.selectbox("Sort itemsets by", ["Listings", "Support", "Size"], key="assoc_itemset_sort")
    filtered_itemsets = _prepare_itemsets(itemsets, n_transactions, minimum_support, lengths, search)
    sort_item_column = {"Listings": "support_count", "Support": "support", "Size": "length"}[itemset_sort]
    filtered_itemsets = filtered_itemsets.sort_values(sort_item_column, ascending=False, kind="mergesort")
    itemset_limit = st.selectbox("Rows to show", [100, 250, 500, "All"], index=1, key="assoc_itemset_limit")
    st.caption(f"{len(filtered_itemsets):,} itemsets match the filters at the selected support threshold.")
    if filtered_itemsets.empty:
        st.info("No frequent itemsets match these filters. Clear the search or lower support to the run's 2% floor.")
    else:
        chart_data = filtered_itemsets.head(15).sort_values("support_count")
        fig = px.bar(chart_data, x="support_count", y="Combination", orientation="h", color_discrete_sequence=["#203A56"],
                     labels={"support_count": "Listing groups", "Combination": "Item combination"})
        fig.update_layout(showlegend=False, yaxis_title="", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                          font={"family": "Inter, Segoe UI, Arial, sans-serif", "color": "#172B4D"})
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
        limit = len(filtered_itemsets) if itemset_limit == "All" else int(itemset_limit)
        st.dataframe(filtered_itemsets[["Combination", "length", "Listings", "Support"]].head(limit).rename(columns={"length": "Items"}),
                     use_container_width=True, hide_index=True)

    with st.expander("How to interpret the results"):
        st.markdown(
            "- **Support:** share of listing groups that contain every item in the full rule. For example, 5% support means the combination appeared in 5 out of every 100 groups in the selected scope.\n"
            "- **Confidence:** among groups containing the IF characteristics, the share that also contain the THEN characteristic. It is a dataset frequency, not an individual vehicle probability.\n"
            "- **Lift:** how many times more often the THEN characteristic appears among groups containing IF than in the full scope. A lift of 1 means no difference; greater than 1 means more frequent co-occurrence.\n"
            "- **Frequent itemset:** an unordered group of characteristics that appears together often enough to meet minimum support.\n"
            "- **Association rule:** a directional summary of a frequent combination. Direction helps describe the pattern; it does not mean one characteristic causes another."
        )
        st.caption(
            f"Discovery run {metadata['run_id']} used {metadata['dataset_sha256'][:12]}… from the frozen development population. "
            "Historical calibration, historical test, and sensitivity-test partitions were excluded. Global patterns omit manufacturer as an item and still reflect the market's brand mix."
        )

    with st.expander("How listing groups become transactions"):
        st.markdown(
            "Each transaction represents one retained listing group, not a verified physical car. The preparation step removed verified feed errors and selected the most complete row from each candidate duplicate group. "
            "Global transactions contain vehicle age (0–1, 2–3, 4–5, 6–7, 8+ years), mileage (0–100, 101–10k, 10k–30k, 30k–60k, 60k–100k, 100k–150k, >150k km), horsepower (≤100, 101–125, 126–150, 151–200, 201–300, >300 hp), fuel, transmission, body type, seller country, and an advertised-price segment.\n\n"
            "Manufacturer is excluded from the overall-market items to limit brand dominance. Within-manufacturer runs include only common model families and use thresholds set in the discovery run. Missing characteristics are omitted from a transaction rather than treated as a category. All prices are advertised EUR prices, not completed sales."
        )
