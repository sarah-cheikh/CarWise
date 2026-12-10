"""Centralized CSS design system and typography for CarWise."""

from __future__ import annotations

import streamlit as st


def inject_global_styles() -> None:
    """Inject larger, cleaner automotive-SaaS styling for CarWise."""
    st.markdown(
        """
        <style>
        :root {
            --cw-text-xs: 0.875rem;
            --cw-text-sm: 0.9375rem;
            --cw-text-base: 1rem;
            --cw-text-lg: 1.125rem;
            --cw-heading-sm: 1.25rem;
            --cw-heading-md: 1.5rem;
            --cw-heading-lg: 2.25rem;
            --cw-navy: #14263D;
            --cw-navy-2: #203A56;
            --cw-teal: #14B8A6;
            --cw-teal-dark: #0D9488;
            --cw-teal-soft: #F0FDFA;
            --cw-bg: #F3F6FA;
            --cw-white: #FFFFFF;
            --cw-text: #172B4D;
            --cw-body: #334155;
            --cw-muted: #5B6B80;
            --cw-border: #E2E8F0;
            --cw-warning: #D97706;
            --cw-danger: #DC2626;
            --cw-success: #197A5B;
        }

        /* Bigger base size: every rem-based size in the app scales with it */
        html { font-size: 16px; }

        html, body, [class*="css"] {
            font-family: Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            color: var(--cw-text);
        }

        .stApp {
            background-color: #F6F8FB;
        }

        .main .block-container {
            max-width: 1320px;
            padding-top: 0.7rem;
            padding-bottom: 2.5rem;
            padding-left: 2rem;
            padding-right: 2rem;
        }

        header[data-testid="stHeader"] { background: transparent; }

        .cw-num, .cw-kpi-value, [data-testid="stMetricValue"] {
            font-variant-numeric: tabular-nums;
        }

        /* ---------- Streamlit widgets ---------- */
        div[data-testid="stWidgetLabel"] p {
            font-size: var(--cw-text-base);
            font-weight: 600;
            color: var(--cw-navy);
        }
        input, textarea, div[data-baseweb="select"] > div {
            font-size: 1.05rem !important;
        }
        [data-testid="stMarkdownContainer"] p,
        [data-testid="stText"] { font-size: var(--cw-text-base); line-height: 1.55; }
        button[role="tab"] { font-size: var(--cw-text-base); font-weight: 600; }
        [data-testid="stMetricValue"] { font-size: 1.6rem; }
        [data-testid="stMetricLabel"] p { font-size: var(--cw-text-sm); }
        [data-testid="stCaptionContainer"] { font-size: var(--cw-text-xs); line-height: 1.5; }
        [data-testid="stImage"] img { border-radius: 12px; }
        [data-testid="stDataFrame"] { font-size: var(--cw-text-sm); }

        h1 { font-size: var(--cw-heading-lg) !important; line-height: 1.16 !important; }
        h2 { font-size: var(--cw-heading-md) !important; line-height: 1.25 !important; }
        h3 { font-size: var(--cw-heading-sm) !important; line-height: 1.3 !important; }

        /* ---------- Sidebar ---------- */
        section[data-testid="stSidebar"] {
            background-color: var(--cw-navy);
            border-right: 1px solid #1E3552;
        }
        section[data-testid="stSidebar"] .block-container {
            padding-top: 1.2rem;
            padding-bottom: 1.5rem;
        }
        section[data-testid="stSidebar"] * { color: #F8FAFC; }
        .cw-brand svg { width: 100%; max-width: 220px; height: auto; display: block; }
        .cw-app-brand { margin: 0.05rem 0 0.8rem; width: fit-content; max-width: 100%; }
        .cw-app-brand svg { display: block; width: min(264px, 100%); height: auto; }
        .cw-app-brand-name { color: var(--cw-navy); font-size: 1.4rem; font-weight: 750; margin-bottom: 0.7rem; }

        .cw-sidebar-section-label {
            font-size: 0.78rem;
            font-weight: 700;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            color: #94A3B8 !important;
            margin: 1.15rem 0 0.45rem 0.2rem;
        }

        section[data-testid="stSidebar"] div.stButton > button {
            width: 100%;
            justify-content: flex-start;
            text-align: left;
            background-color: transparent;
            color: #CBD5E1;
            border: 1px solid transparent;
            border-radius: 10px;
            padding: 0.6rem 0.8rem;
            font-size: var(--cw-text-sm);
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
            border-left: 4px solid var(--cw-teal);
            font-weight: 600;
        }

        /* ---------- Main buttons ---------- */
        .main div.stButton > button {
            min-height: 2.8rem;
            font-size: var(--cw-text-base);
            border-radius: 10px;
            transition: border-color 0.14s ease, background-color 0.14s ease;
        }
        .main div.stButton > button[kind="primary"] {
            background-color: var(--cw-navy);
            color: #FFFFFF;
            border: 1px solid var(--cw-navy);
            font-weight: 600;
            padding: 0.5rem 1rem;
        }
        .main div.stButton > button[kind="primary"]:hover {
            background-color: var(--cw-navy-2);
            border-color: var(--cw-teal);
        }
        .main div.stButton > button[kind="secondary"] {
            background-color: var(--cw-white);
            color: var(--cw-navy);
            border: 1px solid var(--cw-border);
            font-weight: 500;
        }
        .main div.stButton > button[kind="secondary"]:hover {
            border-color: var(--cw-teal);
            background-color: var(--cw-teal-soft);
        }

        .cw-wf-bar-label {
            font-size: 0.78rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: var(--cw-muted);
            margin-bottom: 0.35rem;
        }

        /* ---------- Cards ---------- */
        .cw-card, .cw-card-accent {
            background-color: var(--cw-white);
            border: 1px solid var(--cw-border);
            border-radius: 10px;
            padding: 1rem 1.1rem;
            box-shadow: 0 1px 4px rgba(20, 38, 61, 0.04);
            margin-bottom: 0.75rem;
        }
        .cw-card-accent { border-left: 5px solid var(--cw-teal); }
        .cw-card-muted {
            background-color: #F8FAFC;
            border: 1px solid var(--cw-border);
            border-radius: 10px;
            padding: 1.05rem 1.2rem;
            margin-bottom: 0.9rem;
        }
        .cw-hero {
            background: #FFFFFF;
            border: 1px solid var(--cw-border);
            border-top: 4px solid var(--cw-navy);
            border-radius: 10px;
            padding: 1.5rem 1.6rem;
            box-shadow: 0 3px 10px rgba(20, 38, 61, 0.045);
            margin-bottom: 1rem;
        }

        .cw-kpi-label {
            font-size: var(--cw-text-sm);
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            color: var(--cw-muted);
            margin-bottom: 0.3rem;
        }
        .cw-kpi-value {
            font-size: 1.55rem;
            font-weight: 800;
            color: var(--cw-navy);
            line-height: 1.2;
            margin-bottom: 0.25rem;
            overflow-wrap: anywhere;
        }
        .cw-kpi-sub {
            font-size: var(--cw-text-sm);
            color: var(--cw-muted);
            line-height: 1.4;
        }

        .cw-section-title {
            font-size: var(--cw-heading-sm);
            font-weight: 700;
            color: var(--cw-navy);
            margin: 0.1rem 0 0.2rem 0;
        }
        .cw-section-sub {
            font-size: var(--cw-text-sm);
            color: var(--cw-muted);
            margin-bottom: 0.85rem;
            line-height: 1.45;
        }

        .cw-market-kicker {
            margin: 1.2rem 0 0.25rem 0;
            color: var(--cw-teal-dark);
            font-size: var(--cw-text-xs);
            font-weight: 700;
            letter-spacing: 0.11em;
        }

        /* ---------- Badges ---------- */
        .cw-badge {
            display: inline-block;
            padding: 0.25rem 0.7rem;
            border-radius: 999px;
            font-size: var(--cw-text-xs);
            font-weight: 600;
            line-height: 1.3;
            white-space: nowrap;
        }
        .cw-badge-success { background: #E6F6F0; color: #197A5B; border: 1px solid #B7E4D3; }
        .cw-badge-teal    { background: #E6FAF7; color: #0F766E; border: 1px solid #99E2D8; }
        .cw-badge-warning { background: #FEF5E7; color: #B45309; border: 1px solid #FCD34D; }
        .cw-badge-danger  { background: #FDECEC; color: #B91C1C; border: 1px solid #F5B7B7; }
        .cw-badge-neutral { background: #EDF2F7; color: #475569; border: 1px solid #CBD5E1; }

        .cw-notice-bar {
            background-color: #F8FAFC;
            border: 1px solid var(--cw-border);
            border-left: 4px solid var(--cw-teal);
            color: var(--cw-body);
            border-radius: 10px;
            padding: 0.65rem 1rem;
            font-size: var(--cw-text-sm);
            line-height: 1.45;
            margin-bottom: 0.95rem;
        }

        /* ---------- Chips ---------- */
        .cw-chip {
            display: inline-block;
            padding: 0.25rem 0.65rem;
            border-radius: 8px;
            font-size: var(--cw-text-sm);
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
        .cw-chip-row { display: flex; flex-wrap: wrap; gap: 0.4rem; margin-top: 0.5rem; }
        .cw-spec-chip {
            display: inline-block;
            padding: 0.3rem 0.75rem;
            border-radius: 999px;
            font-size: var(--cw-text-sm);
            font-weight: 500;
            background: #EEF3F8;
            color: var(--cw-navy);
            border: 1px solid #DCE5EE;
        }

        /* ---------- Vehicle bar / hero ---------- */
        .cw-bar-title { font-size: 1.5rem; font-weight: 800; color: var(--cw-navy); line-height: 1.2; }
        .cw-bar-price-box {
            background: #F8FAFC;
            border: 1px solid var(--cw-border);
            border-radius: 12px;
            padding: 0.8rem 1rem;
            text-align: right;
        }
        .cw-bar-price-label { font-size: 0.78rem; font-weight: 600; text-transform: uppercase; color: var(--cw-muted); letter-spacing: 0.04em; }
        .cw-bar-price { font-size: 1.7rem; font-weight: 800; color: var(--cw-navy); line-height: 1.2; }
        .cw-hero-title { font-size: 2rem; font-weight: 800; color: var(--cw-navy); line-height: 1.15; }
        .cw-photo-caption { font-size: 0.85rem; color: var(--cw-muted); text-align: center; line-height: 1.4; margin-top: 0.2rem; }
        .cw-photo-placeholder {
            height: 120px; display: flex; align-items: center; justify-content: center;
            background: #EEF3F8; border-radius: 12px; color: var(--cw-muted); font-weight: 600;
        }

        /* ---------- Verdict ---------- */
        .cw-verdict {
            border-radius: 14px;
            padding: 1.1rem 1.3rem;
            margin-top: 1rem;
            border: 1px solid var(--cw-border);
            border-left: 6px solid var(--cw-muted);
            background: #F8FAFC;
        }
        .cw-verdict-label { font-size: 0.78rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em; color: var(--cw-muted); }
        .cw-verdict-title { font-size: 1.6rem; font-weight: 800; color: var(--cw-navy); margin: 0.15rem 0 0.3rem 0; line-height: 1.2; }
        .cw-verdict-text { font-size: 1rem; color: var(--cw-body); line-height: 1.5; }
        .cw-verdict-success { border-left-color: #197A5B; background: #F0FAF6; }
        .cw-verdict-teal    { border-left-color: #0D9488; background: #F0FDFA; }
        .cw-verdict-warning { border-left-color: #D97706; background: #FFF8EC; }
        .cw-verdict-danger  { border-left-color: #DC2626; background: #FEF3F3; }
        .cw-verdict-neutral { border-left-color: #64748B; background: #F8FAFC; }

        div[data-testid="stVerticalBlockBorderWrapper"] {
            background-color: var(--cw-white);
            border-color: var(--cw-border);
            border-radius: 10px;
            box-shadow: 0 1px 6px rgba(20, 38, 61, 0.03);
        }

        /* ---------- Shared page shell ---------- */
        .cw-page-heading { margin: 0.1rem 0 1.05rem 0; }
        .cw-page-heading h1 { font-size: var(--cw-heading-lg); font-weight: 750; color: var(--cw-navy); margin: 0; line-height: 1.16; }
        .cw-page-heading p { color: var(--cw-muted); font-size: var(--cw-text-base); margin: 0.3rem 0 0 0; line-height: 1.5; }
        .cw-page-context { color: var(--cw-teal-dark); font-size: var(--cw-text-xs); font-weight: 750; letter-spacing: 0.08em; text-transform: uppercase; margin: 0 0 0.3rem 0; }
        .cw-context-nav-label, .cw-eyebrow { color: var(--cw-teal-dark); font-size: 0.82rem; font-weight: 750; letter-spacing: 0.08em; text-transform: uppercase; margin: 0.25rem 0 0.45rem 0; }
        .cw-landing-intro { max-width: 850px; margin: 0.5rem 0 1.5rem 0; }
        .cw-landing-intro h2 { color: var(--cw-navy); font-size: 2.25rem; line-height: 1.16; margin: 0.35rem 0 0.65rem 0; font-weight: 750; }
        .cw-landing-intro p { max-width: 720px; color: var(--cw-muted); font-size: 1.05rem; line-height: 1.55; }
        .cw-entry-mark { font-size: 0.73rem; letter-spacing: 0.08em; font-weight: 750; margin-bottom: 0.7rem; }
        .cw-entry-evaluation { color: var(--cw-teal-dark); }
        .cw-entry-market { color: var(--cw-navy-2); }
        .cw-info-panel { background: #F0F7F7; border: 1px solid #D7E9E8; border-left: 4px solid var(--cw-teal-dark); color: var(--cw-body); border-radius: 8px; padding: 0.85rem 1rem; line-height: 1.5; margin: 0.25rem 0 1rem 0; }
        .cw-sidebar-context { display: flex; flex-direction: column; gap: 0.35rem; background: #203A56; border: 1px solid #2C4A6B; border-radius: 8px; padding: 0.8rem; color: #CBD5E1; font-size: var(--cw-text-xs); }
        .cw-sidebar-context strong { color: #FFFFFF; font-size: var(--cw-text-sm); line-height: 1.3; }
        .cw-sidebar-context-label { color: #94A3B8; text-transform: uppercase; letter-spacing: 0.05em; font-size: 0.75rem; font-weight: 700; }
        .cw-sidebar-scope { margin-top: 1rem; border-top: 1px solid #2C4A6B; padding-top: 0.75rem; font-size: 0.82rem; color: #CBD5E1; line-height: 1.5; }

        @media (max-width: 1100px) {
            .main .block-container { padding-left: 1.15rem; padding-right: 1.15rem; }
            .cw-page-heading h1 { font-size: 1.9rem; }
            .cw-landing-intro h2 { font-size: 1.9rem; }
        }

        @media (max-width: 850px) {
            html { font-size: 16px; }
            .main .block-container { padding: 0.9rem 0.85rem 2rem 0.85rem; }
            .cw-hero { padding: 1.15rem 1.05rem; }
            .cw-kpi-value { font-size: 1.4rem; }
            .cw-hero-title { font-size: 1.6rem; }
            .cw-app-brand svg { width: min(220px, 100%); }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
