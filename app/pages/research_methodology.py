"""Technical transparency for the saved, audited Module 2 artifacts."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app.components.metric_cards import render_section_header
from app.pages.market_associations import load_association_results, _render_experiments_section


def render() -> None:
    st.markdown(
        '<div class="cw-info-panel">This page describes the artifacts and experiments that are present in this checkout. '
        'CareWise reads the selected saved Module 2 rule tables; it does not execute FP-Growth or retrain a model from this interface.</div>',
        unsafe_allow_html=True,
    )
    try:
        data = load_association_results()
    except Exception as exc:
        st.error(f"Saved Market Associations artifacts could not be verified: {exc}")
        return

    metadata = data["metadata"]
    audit = data["audit"]
    counts = audit.get("counts", {})
    config = metadata.get("config", {})

    with st.container(border=True):
        render_section_header("Selected saved run", "The application serves the completed development-only artifact identified below.")
        st.markdown(f"**Run ID:** `{metadata.get('run_id', 'Unavailable')}`  \n**Status:** {metadata.get('status', 'Unavailable')}  \n**Dataset SHA-256:** `{str(metadata.get('dataset_sha256', ''))[:16]}…`")
        metric_cols = st.columns(3)
        metric_cols[0].metric("Source development rows", f"{int(counts.get('source_development_rows', 0)):,}")
        metric_cols[1].metric("Rows collapsed by grouping", f"{int(counts.get('rows_collapsed_by_dedup', 0)):,}")
        metric_cols[2].metric("Final M2 transactions", f"{int(counts.get('final_transactions', metadata.get('transactions_after_representatives', 0))):,}")
        excluded = metadata.get("excluded_partitions", [])
        st.markdown("**Excluded partitions:** " + (", ".join(f"`{item}`" for item in excluded) if excluded else "None recorded"))

    with st.container(border=True):
        render_section_header("Saved mining configuration", "These are metadata for the saved run, not controls that start a new experiment.")
        params = pd.DataFrame([
            {"Parameter": label, "Saved value": config.get(key, "Not recorded")}
            for key, label in (
                ("min_support", "Minimum support"),
                ("min_confidence", "Minimum confidence"),
                ("max_itemset_len", "Maximum itemset length"),
                ("min_price_lift_strictly_greater_than", "Price-rule minimum lift (strict)"),
                ("nonprice_min_confidence", "Vehicle-attribute minimum confidence"),
                ("nonprice_min_lift", "Vehicle-attribute minimum lift"),
                ("brand_min_transactions", "Within-brand minimum transactions"),
                ("model_min_count", "Within-brand model minimum count"),
            )
        ])
        st.dataframe(params, use_container_width=True, hide_index=True)

    with st.expander("Preparation audit and encoded attribute coverage"):
        st.caption("Counts and missingness below come from the preparation audit bundled with this selected run.")
        missingness = audit.get("missingness_per_global_attribute", {})
        if missingness:
            rows = [
                {"Encoded attribute": key.replace("_", " ").title(), "Missing transactions": f"{int(value.get('count', 0)):,}", "Missing share": f"{float(value.get('pct', 0)):.2f}%"}
                for key, value in missingness.items()
            ]
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
        bins = audit.get("bin_definitions", {})
        if bins:
            st.markdown("**Saved numeric bins**")
            for attribute, definition in bins.items():
                labels = definition.get("labels", [])
                st.markdown(f"- **{attribute.replace('_', ' ').title()}:** " + ", ".join(str(label) for label in labels))
        st.caption("Artifact validation checks the completed run metadata and reconstructs saved rule counts from saved itemsets. It is not a claim of independent external validation or reproducibility from raw source data.")

    _render_experiments_section(data)

    with st.expander("Serving and scientific boundaries"):
        st.markdown(
            "- The Market Associations page filters saved rule outputs; those controls do not rerun FP-Growth.\n"
            "- Support is the share of transactions containing all items; confidence is the share of antecedent transactions containing the consequent; lift compares consequent prevalence within the antecedent group with prevalence in the selected scope.\n"
            "- The rule direction is descriptive and does not imply causation, a mechanism, individual prediction or future outcome.\n"
            "- The application uses the saved Module 2 run and preparation audit included in this checkout. Older or lineage-unverified experiments are historical comparisons only, as marked in the artifact metadata and experiment view.\n"
            "- The app's vehicle-level estimate is a separate supervised output, and the saved associations do not change an individual price estimate."
        )
