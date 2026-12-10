"""Generate the report's updated M8 and architecture figures from repository evidence."""

from __future__ import annotations

import csv
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
import numpy as np


ROOT = Path(__file__).resolve().parents[2]
FIGURES = Path(__file__).resolve().parent / "figures"
M8_RUN = ROOT / "reports/experiments/module8-dev-isolation-forest-20261210T110152Z"

NAVY = "#17365D"
BLUE = "#3D76A8"
TEAL = "#168C8C"
GOLD = "#E6A23C"
RED = "#C95E55"
INK = "#263442"
PALE = "#F3F6F9"
GREY = "#667788"


def style() -> None:
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 10,
            "axes.titlesize": 11,
            "axes.labelsize": 9,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "axes.edgecolor": "#B9C3CD",
            "axes.labelcolor": INK,
            "text.color": INK,
            "xtick.color": GREY,
            "ytick.color": GREY,
        }
    )


def box(ax, xy, wh, title, detail="", face=PALE, edge=BLUE, title_color=NAVY, lw=1.4):
    x, y = xy
    w, h = wh
    shape = FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.012,rounding_size=0.018",
        linewidth=lw, edgecolor=edge, facecolor=face,
    )
    ax.add_patch(shape)
    ax.text(x + w / 2, y + h * 0.65, title, ha="center", va="center", weight="bold", color=title_color, fontsize=9)
    if detail:
        ax.text(x + w / 2, y + h * 0.31, detail, ha="center", va="center", color=INK, fontsize=7.3, linespacing=1.15)
    return shape


def arrow(ax, start, end, label="", color=BLUE, dashed=False, rad=0.0, lw=1.5):
    patch = FancyArrowPatch(
        start, end, arrowstyle="-|>", mutation_scale=11, linewidth=lw,
        color=color, linestyle="--" if dashed else "-",
        connectionstyle=f"arc3,rad={rad}", shrinkA=3, shrinkB=3,
    )
    ax.add_patch(patch)
    if label:
        mx, my = (start[0] + end[0]) / 2, (start[1] + end[1]) / 2
        ax.text(mx, my + 0.018, label, ha="center", va="bottom", fontsize=7, color=color, bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.88, "pad": 1})


def save_m8_figure() -> None:
    rows = list(csv.DictReader((M8_RUN / "sensitivity_analysis.csv").open(encoding="utf-8", newline="")))
    settings = [0.5, 1.0, 2.0]
    configs = ["specification_only", "price_aware"]
    colors = [BLUE, GOLD]
    rates = {
        config: [
            100 * float(next(r["candidate_flagged_rate"] for r in rows if r["configuration"] == config and float(r["contamination"]) == level / 100))
            for level in settings
        ]
        for config in configs
    }
    counts = {
        config: [
            int(next(r["candidate_flagged_count"] for r in rows if r["configuration"] == config and float(r["contamination"]) == level / 100))
            for level in settings
        ]
        for config in configs
    }
    outcomes = [
        ("Evidence gates passed\n(currency unresolved)", 25, TEAL),
        ("Failed similarity /\ncoverage gate", 6, GOLD),
        ("Insufficient comparable\nevidence", 69, RED),
    ]

    fig, (left, right) = plt.subplots(1, 2, figsize=(10.4, 4.3), gridspec_kw={"width_ratios": [1.15, 1]})
    x = np.arange(len(settings))
    width = 0.34
    for i, (config, color) in enumerate(zip(configs, colors)):
        offset = (i - 0.5) * width
        bars = left.bar(x + offset, rates[config], width, color=color, label="Vehicle features + price" if config == "price_aware" else "Vehicle / listing context, no price")
        for bar, count in zip(bars, counts[config]):
            left.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.045, f"{bar.get_height():.2f}%\n({count:,})", ha="center", va="bottom", fontsize=7.2, color=INK)
    left.set_title("Candidate flag rate changes with training-score cutoff", loc="left", weight="bold", color=NAVY)
    left.set_xlabel("Contamination setting used for sensitivity analysis")
    left.set_ylabel("Candidate listings flagged (%)")
    left.set_xticks(x, [f"{v:g}%" for v in settings])
    left.set_ylim(0, 2.8)
    left.grid(axis="y", color="#E3E8ED", linewidth=0.7)
    left.set_axisbelow(True)
    left.legend(frameon=False, fontsize=7.2, loc="upper left")
    left.text(0.01, -0.26, "N = 238,336 candidates per configuration; thresholds came from training scores.", transform=left.transAxes, fontsize=7.2, color=GREY)

    ypos = np.arange(len(outcomes))
    vals = [o[1] for o in outcomes]
    bars = right.barh(ypos, vals, color=[o[2] for o in outcomes], height=0.58)
    for bar, (_, val, _) in zip(bars, outcomes):
        right.text(val + 1.2, bar.get_y() + bar.get_height() / 2, f"{val}/100", va="center", fontsize=9, weight="bold", color=INK)
    right.set_yticks(ypos, [o[0] for o in outcomes], fontsize=8)
    right.invert_yaxis()
    right.set_xlim(0, 83)
    right.set_xlabel("Sampled flagged candidates")
    right.set_title("Comparable-evidence outcome for 100 investigations", loc="left", weight="bold", color=NAVY)
    right.grid(axis="x", color="#E3E8ED", linewidth=0.7)
    right.set_axisbelow(True)
    right.text(0.0, -0.26, "Development investigation only; currency provenance remains unresolved.", transform=right.transAxes, fontsize=7.2, color=GREY)
    fig.suptitle("M8 Isolation Forest: threshold sensitivity and evidence availability", x=0.02, y=1.03, ha="left", fontsize=13, weight="bold", color=NAVY)
    fig.tight_layout()
    fig.savefig(FIGURES / "m8_sensitivity_and_evidence.png", dpi=300, bbox_inches="tight")
    fig.savefig(FIGURES / "m8_sensitivity_and_evidence.pdf", bbox_inches="tight")
    plt.close(fig)


def save_modules() -> None:
    fig, ax = plt.subplots(figsize=(10.5, 5.9))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    box(ax, (0.04, 0.72), (0.27, 0.17), "M1 · Price estimation", "Advertised-price point estimate", face="#EAF1F8", edge=BLUE)
    box(ax, (0.365, 0.72), (0.27, 0.17), "M2 · Market patterns", "FP-Growth associations; context", face="#E5F4F1", edge=TEAL, title_color="#126A68")
    box(ax, (0.69, 0.72), (0.27, 0.17), "M3 · Similar listings", "Feature retrieval; price eligibility gates", face="#EAF1F8", edge=BLUE)
    box(ax, (0.04, 0.39), (0.27, 0.17), "M4 · Price scenarios", "Conditional M1 projections", face="#F4F1E8", edge=GOLD, title_color="#8B651E")
    box(ax, (0.365, 0.39), (0.27, 0.17), "M5 · Deal assessment", "Deterministic current-listing evidence", face="#F4F1E8", edge=GOLD, title_color="#8B651E")
    box(ax, (0.69, 0.39), (0.27, 0.17), "M6 · Negotiation support", "M1 / eligible M3 anchors; M5 context", face="#F4F1E8", edge=GOLD, title_color="#8B651E")
    box(ax, (0.69, 0.08), (0.27, 0.17), "M8 · Unusualness score", "Optional, score-only; no threshold / flag", face="#FBEDEA", edge=RED, title_color="#9A403C")
    arrow(ax, (0.18, 0.72), (0.43, 0.56), "M1 evidence", rad=0.0)
    arrow(ax, (0.50, 0.72), (0.50, 0.56), "descriptive context", color=TEAL)
    arrow(ax, (0.82, 0.72), (0.57, 0.56), "eligible M3 evidence", rad=0.0)
    arrow(ax, (0.18, 0.72), (0.18, 0.56), "scenario input", color=GOLD)
    arrow(ax, (0.635, 0.475), (0.69, 0.475), "supplementary", color=GOLD)
    ax.plot([0.96, 0.985, 0.985, 0.82], [0.16, 0.16, 0.92, 0.89], color=RED, linewidth=1.5, linestyle="--")
    arrow(ax, (0.985, 0.92), (0.82, 0.89), "M8 candidates examined with M3", color=RED, dashed=True)
    ax.text(0.50, 0.965, "Evidence roles across CareWise modules", ha="center", va="center", fontsize=14, weight="bold", color=NAVY)
    ax.text(0.50, 0.015, "M5 is not a price prediction. The dashed M3–M8 link records a separate development investigation, not an application dependency.", ha="center", fontsize=8, color=GREY)
    fig.savefig(FIGURES / "fig5_1.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def save_current_architecture() -> None:
    fig, ax = plt.subplots(figsize=(10.5, 6.2))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    box(ax, (0.035, 0.43), (0.17, 0.22), "User", "Vehicle submission\nand analysis request", face="#F5F7F9", edge=GREY)
    box(ax, (0.25, 0.43), (0.20, 0.22), "Streamlit application", "Pages and presentation\nAnalysis Overview", face="#EAF1F8", edge=BLUE)
    box(ax, (0.50, 0.43), (0.20, 0.22), "Backend", "Input preparation\nand stage orchestration", face="#EAF1F8", edge=BLUE)
    box(ax, (0.77, 0.72), (0.20, 0.17), "M1 · M2 · M3", "Core model, rules, retrieval", face="#E5F4F1", edge=TEAL, title_color="#126A68")
    box(ax, (0.77, 0.46), (0.20, 0.17), "M4 · M5 · M6", "Scenarios and decision support", face="#F4F1E8", edge=GOLD, title_color="#8B651E")
    box(ax, (0.50, 0.12), (0.20, 0.19), "Optional M8", "Packaged Configuration A\nprice excluded; score only", face="#FBEDEA", edge=RED, title_color="#9A403C")
    box(ax, (0.75, 0.12), (0.22, 0.19), "Saved assets / state", "Models · M2 rules · M3 data\nM6 session · PDF service", face="#F5F7F9", edge=GREY)
    arrow(ax, (0.205, 0.54), (0.25, 0.54))
    arrow(ax, (0.45, 0.54), (0.50, 0.54))
    arrow(ax, (0.70, 0.57), (0.77, 0.80), "core stages", rad=-0.03)
    arrow(ax, (0.70, 0.53), (0.77, 0.545), "support stages")
    arrow(ax, (0.60, 0.43), (0.60, 0.31), "independent optional stage", color=RED)
    arrow(ax, (0.70, 0.45), (0.75, 0.31), "read / write", color=GREY)
    ax.text(0.50, 0.97, "Current CareWise application architecture", ha="center", fontsize=14, weight="bold", color=NAVY)
    ax.text(0.60, 0.055, "No threshold or anomaly flag; M8 failure does not gate core analysis.", ha="center", fontsize=7.5, color=RED)
    fig.savefig(FIGURES / "fig6_1.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def save_proposed_ia() -> None:
    fig, ax = plt.subplots(figsize=(10.5, 5.5))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.text(0.5, 0.96, "Proposed CareWise four-experience information architecture", ha="center", fontsize=13, weight="bold", color=NAVY)
    ax.text(0.5, 0.90, "Redesign proposal · distinct from current implemented navigation", ha="center", fontsize=8.5, color=GREY)
    boxes = [
        (0.035, "Market Insights", "M2 · FP-Growth\nGlobal and within-brand patterns", "#E5F4F1", TEAL, "#126A68"),
        (0.28, "Vehicle Evaluation", "M1 · M3 · M5\nOptional experimental M8 score", "#EAF1F8", BLUE, NAVY),
        (0.525, "Negotiation Assistant", "M6 · M1 / eligible M3\nM5 as supplementary context", "#F4F1E8", GOLD, "#8B651E"),
        (0.77, "Price Scenarios", "M4 · conditional M1\nAge / mileage scenarios", "#F4F1E8", GOLD, "#8B651E"),
    ]
    for x, title, detail, face, edge, title_color in boxes:
        box(ax, (x, 0.45), (0.195, 0.28), title, detail, face=face, edge=edge, title_color=title_color)
    box(ax, (0.31, 0.18), (0.18, 0.13), "Dashboard", "Utility area", face="#F5F7F9", edge=GREY)
    box(ax, (0.53, 0.18), (0.22, 0.13), "Analysis History", "Utility area", face="#F5F7F9", edge=GREY)
    ax.text(0.377, 0.385, "M8 remains optional and non-blocking; no cutoff or flag is selected.", ha="center", fontsize=7.5, color=RED)
    ax.text(0.5, 0.07, "Feature similarity does not by itself authorize price comparison; provenance and compatibility gates still apply.", ha="center", fontsize=8, color=GREY)
    fig.savefig(FIGURES / "fig6_2_four_experiences.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    FIGURES.mkdir(parents=True, exist_ok=True)
    style()
    save_m8_figure()
    save_modules()
    save_current_architecture()
    save_proposed_ia()
    print("Generated four PNG report figures in", FIGURES)
