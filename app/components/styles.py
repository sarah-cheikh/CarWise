"""Centralized CSS design system and typography for CarWise."""

from __future__ import annotations

import streamlit as st


def inject_global_styles() -> None:
    """Inject cohesive SaaS styling matching the CarWise palette."""
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

        :root {
            --cw-navy: #14263D;
            --cw-navy-2: #203A56;
            --cw-teal: #14B8A6;
            --cw-teal-dark: #0D9488;
            --cw-bg: #F5F7FA;
            --cw-white: #FFFFFF;
            --cw-text: #172B4D;
            --cw-muted: #718096;
            --cw-border: #E2E8F0;
            --cw-warning: #F59E0B;
            --cw-danger: #DC6464;
            --cw-success: #269B76;
        }

        html, body, [class*="css"] {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            color: var(--cw-text);
        }

        /* Main workspace background & generous spacing */
        .stApp {
            background-color: var(--cw-bg);
        }

        .main .block-container {
            max-width: 1280px;
            padding-top: 1.5rem;
            padding-bottom: 3rem;
            padding-left: 2.2rem;
            padding-right: 2.2rem;
        }

        /* Hide default Streamlit header chrome clutter cleanly while keeping mobile toggle */
        header[data-testid="stHeader"] {
            background: transparent;
        }

        /* Sidebar styling */
        section[data-testid="stSidebar"] {
            background-color: var(--cw-navy);
            border-right: 1px solid #1E3552;
        }

        section[data-testid="stSidebar"] .block-container {
            padding-top: 1.25rem;
            padding-bottom: 1.5rem;
        }

        section[data-testid="stSidebar"] * {
            color: #F8FAFC;
        }

        .cw-sidebar-section-label {
            font-size: 0.70rem;
            font-weight: 700;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            color: #94A3B8 !important;
            margin: 1.1rem 0 0.45rem 0.25rem;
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
            padding: 0.52rem 0.75rem;
            font-size: 0.89rem;
            font-weight: 500;
            margin-bottom: 0.15rem;
            transition: background-color 0.15s ease, color 0.15s ease, border-color 0.15s ease;
        }

        section[data-testid="stSidebar"] div.stButton > button:hover {
            background-color: var(--cw-navy-2);
            color: #FFFFFF;
            border-color: rgba(20, 184, 166, 0.35);
        }

        section[data-testid="stSidebar"] div.stButton > button[kind="primary"] {
            background-color: var(--cw-navy-2);
            color: #FFFFFF;
            border: 1px solid rgba(20, 184, 166, 0.75);
            border-left: 4px solid var(--cw-teal);
            font-weight: 600;
        }

        /* Main area buttons */
        .main div.stButton > button[kind="primary"] {
            background-color: var(--cw-navy);
            color: #FFFFFF;
            border: 1px solid var(--cw-navy);
            border-radius: 8px;
            font-weight: 600;
            padding: 0.5rem 1.05rem;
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
            background-color: #F0FDFA;
        }

        .main div.stButton > button {
            min-height: 2.65rem;
            transition: transform 0.12s ease, box-shadow 0.12s ease;
        }
        .main div.stButton > button:hover {
            box-shadow: 0 2px 7px rgba(20, 38, 61, 0.09);
        }

        /* Surface cards */
        .cw-card {
            background-color: var(--cw-white);
            border: 1px solid var(--cw-border);
            border-radius: 12px;
            padding: 1.25rem 1.35rem;
            box-shadow: 0 1px 3px rgba(20, 38, 61, 0.05);
            margin-bottom: 1rem;
        }

        .cw-card-muted {
            background-color: #F8FAFC;
            border: 1px solid var(--cw-border);
            border-radius: 12px;
            padding: 1.15rem 1.25rem;
            margin-bottom: 1rem;
        }

        .cw-card-accent {
            background-color: var(--cw-white);
            border: 1px solid var(--cw-border);
            border-left: 4px solid var(--cw-teal);
            border-radius: 12px;
            padding: 1.25rem 1.35rem;
            box-shadow: 0 1px 3px rgba(20, 38, 61, 0.05);
            margin-bottom: 1rem;
        }

        .cw-hero {
            background-color: var(--cw-white);
            border: 1px solid var(--cw-border);
            border-top: 4px solid var(--cw-navy);
            border-radius: 14px;
            padding: 1.75rem 2rem;
            box-shadow: 0 2px 8px rgba(20, 38, 61, 0.05);
            margin-bottom: 1.25rem;
        }

        .cw-kpi-label {
            font-size: 0.78rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            color: var(--cw-muted);
            margin-bottom: 0.35rem;
        }

        .cw-kpi-value {
            font-size: 1.65rem;
            font-weight: 700;
            color: var(--cw-navy);
            line-height: 1.2;
            margin-bottom: 0.25rem;
        }

        .cw-kpi-sub {
            font-size: 0.83rem;
            color: var(--cw-muted);
        }

        .cw-section-title {
            font-size: 1.12rem;
            font-weight: 700;
            color: var(--cw-navy);
            margin: 0.25rem 0 0.2rem 0;
        }

        .cw-section-sub {
            font-size: 0.88rem;
            color: var(--cw-muted);
            margin-bottom: 0.9rem;
        }

        /* Status & Verdict Badges */
        .cw-badge {
            display: inline-block;
            padding: 0.24rem 0.65rem;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 600;
            line-height: 1.3;
            white-space: nowrap;
        }
        .cw-badge-success { background: #E6F6F0; color: #197A5B; border: 1px solid #B7E4D3; }
        .cw-badge-teal    { background: #E6FAF7; color: #0F766E; border: 1px solid #99E2D8; }
        .cw-badge-warning { background: #FEF5E7; color: #B45309; border: 1px solid #FCD34D; }
        .cw-badge-danger  { background: #FDECEC; color: #B91C1C; border: 1px solid #F5B7B7; }
        .cw-badge-neutral { background: #EDF2F7; color: #4A5568; border: 1px solid #CBD5E1; }

        /* Demo banner */
        .cw-demo-banner {
            background-color: #F0FDFA;
            border: 1px solid #99E2D8;
            border-left: 4px solid var(--cw-teal);
            color: #134E4A;
            border-radius: 8px;
            padding: 0.62rem 1rem;
            font-size: 0.84rem;
            font-weight: 500;
            margin-bottom: 1.15rem;
        }

        /* Workflow step pills */
        .cw-step-box {
            background-color: var(--cw-white);
            border: 1px solid var(--cw-border);
            border-radius: 10px;
            padding: 0.7rem 0.75rem;
            text-align: center;
        }
        .cw-step-box-active {
            background-color: #F0FDFA;
            border: 1.5px solid var(--cw-teal);
            border-radius: 10px;
            padding: 0.7rem 0.75rem;
            text-align: center;
        }

        /* Clean Streamlit containers with border=True */
        div[data-testid="stVerticalBlockBorderWrapper"] {
            background-color: var(--cw-white);
            border-color: var(--cw-border);
            border-radius: 12px;
        }

        @media (max-width: 850px) {
            .main .block-container {
                padding: 1rem 0.85rem 2rem 0.85rem;
            }
            /* Leave Streamlit's own responsive column sizing intact. Custom
               flex wrapping here misaligned controls and their click targets. */
            .cw-hero {
                padding: 1.25rem 1.1rem;
            }
            .cw-kpi-value {
                font-size: 1.4rem;
                overflow-wrap: anywhere;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
