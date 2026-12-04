"""Evaluation metrics, Duan smearing, and conformal prediction helpers for CarWise."""

from src.evaluation.conformal import SplitConformalRegressor
from src.evaluation.metrics import (
    compute_regression_metrics,
    estimate_oof_smearing_factor,
    evaluate_segments,
)

__all__ = [
    "SplitConformalRegressor",
    "compute_regression_metrics",
    "estimate_oof_smearing_factor",
    "evaluate_segments",
]
