"""Consistent academic figure styling and export paths for CarWise reports."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from matplotlib.ticker import FuncFormatter


PROJECT_ROOT = Path(__file__).resolve().parents[2]
REPORT_FIGURE_ROOT = PROJECT_ROOT / "reports" / "figures"
REPORT_DPI = 300


def set_report_style() -> None:
    """Apply a restrained, readable Matplotlib style suitable for report figures."""
    import matplotlib as mpl

    mpl.rcParams.update({
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "savefig.facecolor": "white",
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "axes.titlesize": 13,
        "axes.titleweight": "semibold",
        "axes.labelsize": 10,
        "axes.edgecolor": "#687386",
        "axes.linewidth": 0.8,
        "axes.grid": True,
        "grid.color": "#DDE3EA",
        "grid.linewidth": 0.7,
        "grid.alpha": 0.8,
        "xtick.labelsize": 9,
        "ytick.labelsize": 9,
        "legend.frameon": False,
        "figure.figsize": (8.4, 5.2),
        "figure.dpi": 120,
        "savefig.dpi": REPORT_DPI,
    })


def euro_formatter(value: float, _position: int | None = None) -> str:
    """Format an axis tick as whole EUR with thousands separators."""
    return f"€{value:,.0f}"


def apply_euro_axis(ax, axis: Literal["x", "y"] = "y") -> None:
    """Format one Matplotlib axis with whole-EUR labels."""
    formatter = FuncFormatter(euro_formatter)
    (ax.xaxis if axis == "x" else ax.yaxis).set_major_formatter(formatter)


def export_figure(fig, module: int | Literal["data_preparation"], filename: str, *, dpi: int = REPORT_DPI) -> Path:
    """Save a notebook figure under the data-preparation or module figure path.

    The helper creates the destination directory only when a real figure is saved.
    ``filename`` must be a simple PNG filename to prevent path traversal.
    """
    if module == "data_preparation":
        output_dir = REPORT_FIGURE_ROOT / "data_preparation"
    elif isinstance(module, int) and not isinstance(module, bool) and module in range(1, 7):
        output_dir = REPORT_FIGURE_ROOT / f"module_{module:02d}"
    else:
        raise ValueError("module must be an integer from 1 through 6 or 'data_preparation'")
    if Path(filename).name != filename or Path(filename).suffix.lower() != ".png":
        raise ValueError("filename must be a simple .png filename")
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / filename
    fig.savefig(output_path, dpi=dpi, bbox_inches="tight", facecolor="white")
    return output_path
