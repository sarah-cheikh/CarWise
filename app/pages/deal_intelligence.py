"""Page 8 — Deal Intelligence (Module 5)."""

from __future__ import annotations

import html
import streamlit as st

from app.components.metric_cards import render_kpi_card, render_section_header
from app.components.status_badges import render_badge_html, render_demo_banner
from app.components.workflow_navigation import render_workflow_strip
from app.data.mock_data import VERDICT_REFERENCE, compute_custom_mileage_projection
from app.utils.formatting import (
    format_currency,
    format_currency_range,
    format_delta_currency,
)
from app.utils.navigation import get_active_analysis


def render() -> None:
    """Render Module 5 — Deal Intelligence with strictly separated Section A and Section B."""
    analysis = get_active_analysis()
    v = analysis["vehicle"]
    pe = analysis["price_estimation"]
    sim = analysis["similar_vehicles"]
    dep = analysis["depreciation"]
    deal = analysis["deal_intelligence"]
    currency = v.get("currency", "EUR")

    render_demo_banner(
        "Module 5 Demo Data — Current asking-price comparisons use illustrative model and comparable-listing references. "
        "Future cross-sectional advertised-price scenarios are separate and do not establish fair transaction prices."
    )
    render_workflow_strip(show_descriptions=False, key_prefix="m5_wf")
    st.markdown("<div style='height:0.35rem;'></div>", unsafe_allow_html=True)

    # =========================================================================
    # SECTION A — Current Deal Assessment
    # =========================================================================
    st.markdown(
        """
        <div class="cw-card-accent" style="margin-bottom:0.6rem;">
            <div style="font-size:0.75rem;font-weight:700;text-transform:uppercase;letter-spacing:0.05em;color:#0D9488;">
                Section A · Current Deal Assessment
            </div>
            <div style="font-size:1.22rem;font-weight:700;color:#14263D;margin-top:0.15rem;">
                How does today's asking price compare with the available references?
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.container(border=True):
        verdict = deal["verdict"]
        badge_html = render_badge_html(verdict)
        st.markdown(
            f"""
            <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.75rem;margin-bottom:0.85rem;">
                <div>
                    <div style="font-size:0.8rem;color:#718096;font-weight:600;text-transform:uppercase;">Current Deal Verdict</div>
                    <div style="display:flex;align-items:center;gap:0.65rem;margin-top:0.2rem;">
                        <span style="font-size:1.45rem;font-weight:700;color:#14263D;">{html.escape(verdict)}</span>
                        {badge_html}
                    </div>
                </div>
                <div style="text-align:right;">
                    <div style="font-size:0.78rem;color:#718096;">Evidence Quality</div>
                    <div style="font-size:0.95rem;font-weight:600;color:#14263D;">{html.escape(deal['evidence_quality'])}</div>
                </div>
            </div>
            <p style="font-size:0.93rem;color:#334155;line-height:1.55;margin-bottom:0.9rem;">
                {html.escape(deal['summary'])}
            </p>
            """,
            unsafe_allow_html=True,
        )

        m1, m2, m3, m4 = st.columns(4)
        with m1:
            render_kpi_card(
                "Seller Asking Price",
                format_currency(pe["asking_price"], currency),
                format_delta_currency(pe["asking_price"], pe["estimated_price"], currency) + " vs. est.",
            )
        with m2:
            render_kpi_card(
                "Estimated Advertised Price",
                format_currency(pe["estimated_price"], currency),
                f"90% PI: {format_currency_range(pe['interval_low'], pe['interval_high'], currency)}",
                accent=True,
            )
        with m3:
            med_txt = (
                format_currency(sim["comparable_median"], currency)
                if sim["comparable_median"] is not None
                else "Withheld"
            )
            render_kpi_card(
                "Comparable Median",
                med_txt,
                f"{sim['verified_count']} verified comparables",
            )
        with m4:
            render_kpi_card(
                "Comparable Price Range",
                format_currency_range(sim["comparable_min"], sim["comparable_max"], currency),
                "Verified comparable advertised prices",
            )

        render_section_header("Evidence Breakdown", "Structured signals supporting today's assessment")
        b_cols = st.columns(2)
        for idx, item in enumerate(deal["evidence_breakdown"]):
            with b_cols[idx % 2]:
                b_html = render_badge_html(item["status"])
                st.markdown(
                    f"""
                    <div class="cw-card-muted" style="padding:0.85rem 1rem;margin-bottom:0.65rem;">
                        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.3rem;">
                            <span style="font-weight:600;color:#14263D;font-size:0.9rem;">{html.escape(item['signal'])}</span>
                            {b_html}
                        </div>
                        <div style="font-size:0.84rem;color:#475569;">{html.escape(item['detail'])}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

        with st.expander("View all five CarWise verdict definitions"):
            for v_name, v_meta in VERDICT_REFERENCE.items():
                st.markdown(
                    f"{render_badge_html(v_name, v_meta['tone'])} &nbsp; {html.escape(v_meta['meaning'])}",
                    unsafe_allow_html=True,
                )

    st.markdown("<div style='height:0.65rem;'></div>", unsafe_allow_html=True)

    # =========================================================================
    # SECTION B — Future Ownership Outlook (Strictly Separate)
    # =========================================================================
    st.markdown(
        """
        <div class="cw-card" style="border-left:4px solid #203A56;margin-bottom:0.6rem;">
            <div style="font-size:0.75rem;font-weight:700;text-transform:uppercase;letter-spacing:0.05em;color:#203A56;">
                Section B · Future Ownership Outlook (Strictly Separate from Today's Verdict)
            </div>
            <div style="font-size:1.22rem;font-weight:700;color:#14263D;margin-top:0.15rem;">
                How do advertised-price scenarios change under the stated age and mileage assumptions?
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.container(border=True):
        scenario_names = list(dep["scenarios"].keys())
        default_scen = st.session_state.get("cw_selected_scenario", scenario_names[1])
        if default_scen not in scenario_names:
            default_scen = scenario_names[1]

        s_col1, s_col2 = st.columns([1.4, 1.2], vertical_alignment="center")
        with s_col1:
            sel_scen = st.selectbox(
                "Selected ownership scenario",
                options=scenario_names,
                index=scenario_names.index(default_scen),
                key="deal_outlook_scenario",
            )
            st.session_state["cw_selected_scenario"] = sel_scen
        with s_col2:
            mileage_km_yr = int(st.session_state.get("cw_mileage_assumption", dep["scenarios"][sel_scen]["annual_km"]))
            st.markdown(
                f'<div class="cw-card-muted" style="padding:0.65rem 0.9rem;margin-bottom:0;">'
                f'<div style="font-size:0.74rem;color:#718096;text-transform:uppercase;font-weight:600;">Active Mileage Assumption</div>'
                f'<div style="font-size:1rem;font-weight:700;color:#14263D;">{dep["scenarios"][sel_scen]["annual_km"]:,} km/yr scenario '
                f'<span style="font-weight:500;color:#718096;">(custom slider: {mileage_km_yr:,} km/yr)</span></div>'
                f'</div>',
                unsafe_allow_html=True,
            )

        proj_prices = dep["scenarios"][sel_scen]["prices"]
        custom_proj = compute_custom_mileage_projection(dep["current_reference_price"], mileage_km_yr)

        st.markdown(
            f'<p style="font-size:0.92rem;color:#334155;line-height:1.55;margin:0.65rem 0 0.85rem 0;">'
            f'{html.escape(deal["outlook_summary"])}</p>',
            unsafe_allow_html=True,
        )

        f1, f2, f3, f4 = st.columns(4)
        with f1:
            render_kpi_card("Current Reference", format_currency(proj_prices[0], currency), "Year 0 illustrative baseline")
        with f2:
            render_kpi_card("Year 1 Projection", format_currency(proj_prices[1], currency), f"Custom: {format_currency(custom_proj[1], currency)}")
        with f3:
            render_kpi_card("Year 3 Projection", format_currency(proj_prices[3], currency), f"Custom: {format_currency(custom_proj[3], currency)}")
        with f4:
            render_kpi_card("Year 5 Projection", format_currency(proj_prices[5], currency), f"Custom: {format_currency(custom_proj[5], currency)}")

        st.info(
            "**Boundary Note:** These are conditional cross-sectional advertised-price scenarios, not observed "
            "depreciation for this vehicle, validated future prices, or guaranteed resale values. They remain "
            "separate from today's asking-price comparison."
        )
        with st.expander("Important outlook limitations"):
            for lim in dep["assumptions"]:
                st.markdown(f"- {lim}")
