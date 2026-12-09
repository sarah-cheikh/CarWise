"""Centralized CSS design system and typography for CarWise."""

from __future__ import annotations

import streamlit as st


def inject_global_styles() -> None:
    """Inject cohesive automotive intelligence SaaS styling for CarWise."""
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

        :root {
            --cw-navy: #14263D;
            --cw-navy-2: #203A56;
            --cw-teal: #14B8A6;
            --cw-teal-dark: #0D9488;
            --cw-teal-soft: #F0FDFA;
            --cw-bg: #F5F7FA;
            --cw-white: #FFFFFF;
            --cw-text: #172B4D;
            --cw-body: #334155;
            --cw-muted: #64748B;
            --cw-border: #E2E8F0;
            --cw-warning: #D97706;
            --cw-danger: #DC2626;
            --cw-success: #197A5B;
        }

        html, body, [class*="css"] {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            color: var(--cw-text);
        }

        .stApp {
            background-color: var(--cw-bg);
        }

        .main .block-container {
            max-width: 1280px;
            padding-top: 1.25rem;
            padding-bottom: 3rem;
            padding-left: 2rem;
            padding-right: 2rem;
        }

        header[data-testid="stHeader"] {
            background: transparent;
        }

        /* Tabular figures for price, mileage, and delta alignment */
        .cw-num, .cw-kpi-value, [data-testid="stMetricValue"] {
            font-variant-numeric: tabular-nums;
        }

        /* Sidebar styling */
        section[data-testid="stSidebar"] {
            background-color: var(--cw-navy);
            border-right: 1px solid #1E3552;
        }

        section[data-testid="stSidebar"] .block-container {
            padding-top: 1.2rem;
            padding-bottom: 1.5rem;
        }

        section[data-testid="stSidebar"] * {
            color: #F8FAFC;
        }

        .cw-sidebar-section-label {
            font-size: 0.69rem;
            font-weight: 700;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            color: #94A3B8 !important;
            margin: 1.15rem 0 0.45rem 0.2rem;
        }

        /* Sidebar nav buttons */
        section[data-testid="stSidebar"] div.stButton > button {
            width: 100%;
            justify-content: flex-start;
            text-align: left;
            background-color: transparent;
            color: #CBD5E1;
            border: 1px solid transparent;
            border-radius: 8px;
            padding: 0.55rem 0.78rem;
            font-size: 0.89rem;
            font-weight: 500;
            margin-bottom: 0.2rem;
            transition: background-color 0.14s ease, color 0.14s ease, border-color 0.14s ease;
        }

        section[data-testid="stSidebar"] div.stButton > button:hover {
            background-color: var(--cw-navy-2);
            color: #FFFFFF;
            border-color: rgba(20, 184, 166, 0.35);
        }

        section[data-testid="stSidebar"] div.stButton > button[kind="primary"] {
            background-color: var(--cw-navy-2);
            color: #FFFFFF;
            border: 1px solid rgba(20, 184, 166, 0.7);
            border-left: 3.5px solid var(--cw-teal);
            font-weight: 600;
        }

        /* Main area buttons */
        .main div.stButton > button[kind="primary"] {
            background-color: var(--cw-navy);
            color: #FFFFFF;
            border: 1px solid var(--cw-navy);
            border-radius: 8px;
            font-weight: 600;
            padding: 0.45rem 0.95rem;
        }

        .main div.stButton > button[kind="primary"]:hover {
            background-color: var(--cw-navy-2);
            border-color: var(--cw-teal);
        }

        .main div.stButton > button[kind="secondary"] {
            background-color: var(--cw-white);
            color: var(--cw-navy);
            border: 1px solid var(--cw-border);
            border-radius: 8px;
            font-weight: 500;
        }

        .main div.stButton > button[kind="secondary"]:hover {
            border-color: var(--cw-teal);
            color: var(--cw-navy);
            background-color: var(--cw-teal-soft);
        }

        .main div.stButton > button {
            min-height: 2.5rem;
            font-size: 0.86rem;
            transition: border-color 0.14s ease, background-color 0.14s ease;
        }

        /* Horizontal top workflow bar shell */
        .cw-wf-bar-label {
            font-size: 0.71rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: var(--cw-muted);
            margin-bottom: 0.35rem;
        }

        /* Surface cards */
        .cw-card {
            background-color: var(--cw-white);
            border: 1px solid var(--cw-border);
            border-radius: 10px;
            padding: 1.05rem 1.2rem;
            box-shadow: 0 1px 2px rgba(20, 38, 61, 0.04);
            margin-bottom: 0.85rem;
        }

        .cw-card-muted {
            background-color: #F8FAFC;
            border: 1px solid var(--cw-border);
            border-radius: 10px;
            padding: 1rem 1.15rem;
            margin-bottom: 0.85rem;
        }

        .cw-card-accent {
            background-color: var(--cw-white);
            border: 1px solid var(--cw-border);
            border-left: 3.5px solid var(--cw-teal);
            border-radius: 10px;
            padding: 1.05rem 1.2rem;
            box-shadow: 0 1px 2px rgba(20, 38, 61, 0.04);
            margin-bottom: 0.85rem;
        }

        .cw-hero {
            background-color: var(--cw-white);
            border: 1px solid var(--cw-border);
            border-top: 3.5px solid var(--cw-navy);
            border-radius: 10px;
            padding: 1.5rem 1.75rem;
            box-shadow: 0 1px 3px rgba(20, 38, 61, 0.04);
            margin-bottom: 1rem;
        }

        .cw-kpi-label {
            font-size: 0.74rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            color: var(--cw-muted);
            margin-bottom: 0.28rem;
        }

        .cw-kpi-value {
            font-size: 1.48rem;
            font-weight: 700;
            color: var(--cw-navy);
            line-height: 1.2;
            margin-bottom: 0.22rem;
        }

        .cw-kpi-sub {
            font-size: 0.81rem;
            color: var(--cw-muted);
            line-height: 1.35;
        }

        .cw-section-title {
            font-size: 1.06rem;
            font-weight: 700;
            color: var(--cw-navy);
            margin: 0.1rem 0 0.15rem 0;
        }

        .cw-section-sub {
            font-size: 0.85rem;
            color: var(--cw-muted);
            margin-bottom: 0.8rem;
            line-height: 1.4;
        }

        /* Status & Verdict Badges */
        .cw-badge {
            display: inline-block;
            padding: 0.22rem 0.62rem;
            border-radius: 999px;
            font-size: 0.76rem;
            font-weight: 600;
            line-height: 1.3;
            white-space: nowrap;
        }
        .cw-badge-success { background: #E6F6F0; color: #197A5B; border: 1px solid #B7E4D3; }
        .cw-badge-teal    { background: #E6FAF7; color: #0F766E; border: 1px solid #99E2D8; }
        .cw-badge-warning { background: #FEF5E7; color: #B45309; border: 1px solid #FCD34D; }
        .cw-badge-danger  { background: #FDECEC; color: #B91C1C; border: 1px solid #F5B7B7; }
        .cw-badge-neutral { background: #EDF2F7; color: #475569; border: 1px solid #CBD5E1; }

        /* Subtle context notice bar */
        .cw-notice-bar {
            background-color: #F8FAFC;
            border: 1px solid var(--cw-border);
            border-left: 3.5px solid var(--cw-teal);
            color: var(--cw-body);
            border-radius: 8px;
            padding: 0.55rem 0.95rem;
            font-size: 0.83rem;
            line-height: 1.45;
            margin-bottom: 0.95rem;
        }

        /* Clean attribute chips */
        .cw-chip {
            display: inline-block;
            padding: 0.2rem 0.58rem;
            border-radius: 6px;
            font-size: 0.78rem;
            font-weight: 500;
            margin: 0.15rem 0.25rem 0.15rem 0;
            background: #F1F5F9;
            color: var(--cw-navy);
            border: 1px solid #E2E8F0;
        }
        .cw-chip-muted {
            background: #F8FAFC;
            color: var(--cw-muted);
            border: 1px dashed #CBD5E1;
        }

        /* Clean Streamlit bordered containers */
        div[data-testid="stVerticalBlockBorderWrapper"] {
            background-color: var(--cw-white);
            border-color: var(--cw-border);
            border-radius: 10px;
        }

        @media (max-width: 850px) {
            .main .block-container {
                padding: 0.9rem 0.85rem 2rem 0.85rem;
            }
            .cw-hero {
                padding: 1.15rem 1.05rem;
            }
            .cw-kpi-value {
                font-size: 1.32rem;
                overflow-wrap: anywhere;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
