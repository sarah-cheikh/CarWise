"""Split conformal prediction for log-price regression with EUR intervals.

Methodological note:
Standard split conformal prediction guarantees marginal finite-sample coverage
(`>= 1 - alpha`) under exchangeability of calibration and test observations. It does
NOT guarantee subgroup-specific (conditional) coverage across individual segments.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


def _validate_1d_finite(arr: np.ndarray, name: str) -> np.ndarray:
    """Validate that an array is 1D, non-empty, and contains only finite floats."""
    out = np.asarray(arr, dtype=np.float64)
    if out.ndim != 1 or len(out) == 0:
        raise ValueError(f"{name} must be a non-empty 1D array.")
    if not np.all(np.isfinite(out)):
        raise ValueError(f"{name} must contain only finite values.")
    return out


@dataclass
class SplitConformalRegressor:
    """90% split conformal prediction around a fitted log-price point predictor.

    Computes symmetric nonconformity residuals `s_i = |y_cal - pred_cal|` in
    `log_price` space and back-transforms endpoints to EUR, yielding naturally
    multiplicative prediction intervals whose width scales with vehicle value.
    Guarantees marginal coverage under exchangeability, not subgroup coverage.
    """

    alpha: float = 0.10
    q_hat_: float = field(init=False, default=np.nan)
    n_cal_: int = field(init=False, default=0)

    def fit(self, y_log_cal: np.ndarray, pred_log_cal: np.ndarray) -> "SplitConformalRegressor":
        """Calibrate the finite-sample conformal quantile from calibration residuals."""
        # Reset state first so a failed refit cannot leave an old quantile usable.
        self.q_hat_ = np.nan
        self.n_cal_ = 0

        if not np.isfinite(self.alpha) or not 0.0 < self.alpha < 1.0:
            raise ValueError(f"alpha must lie in (0, 1), got {self.alpha}")
        y_arr = _validate_1d_finite(y_log_cal, "y_log_cal")
        p_arr = _validate_1d_finite(pred_log_cal, "pred_log_cal")
        if len(y_arr) != len(p_arr):
            raise ValueError("Calibration targets and predictions must have equal length.")

        scores = np.abs(y_arr - p_arr)
        n = len(scores)
        k = int(np.ceil((n + 1) * (1.0 - self.alpha)))
        # The split-conformal threshold is the k-th order statistic (1-based).
        # If k > n no finite threshold can attain the requested finite-sample
        # coverage, so use an unbounded interval rather than an under-covering one.
        self.q_hat_ = float(np.inf if k > n else np.partition(scores, k - 1)[k - 1])
        self.n_cal_ = n
        return self

    def predict_intervals(
        self, pred_log: np.ndarray
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """Return `(lo_log, hi_log, lo_eur, hi_eur)` for log-space point predictions."""
        if np.isnan(self.q_hat_) or self.q_hat_ < 0.0:
            raise RuntimeError("SplitConformalRegressor must be fitted before predict_intervals().")
        p_arr = _validate_1d_finite(pred_log, "pred_log")
        lo_log = p_arr - self.q_hat_
        hi_log = p_arr + self.q_hat_
        return lo_log, hi_log, np.exp(lo_log), np.exp(hi_log)

    def evaluate(
        self, y_log_test: np.ndarray, pred_log_test: np.ndarray
    ) -> dict[str, float]:
        """Evaluate empirical coverage and EUR/relative interval widths on a test set."""
        y_arr = _validate_1d_finite(y_log_test, "y_log_test")
        p_arr = _validate_1d_finite(pred_log_test, "pred_log_test")
        if len(y_arr) != len(p_arr):
            raise ValueError("Test targets and predictions must have equal length.")
        lo_log, hi_log, lo_eur, hi_eur = self.predict_intervals(p_arr)

        covered = (y_arr >= lo_log) & (y_arr <= hi_log)
        width_eur = hi_eur - lo_eur
        pred_eur = np.exp(p_arr)
        rel_width_pct = (width_eur / np.maximum(pred_eur, 1e-12)) * 100.0

        return {
            "target_coverage": 1.0 - self.alpha,
            "empirical_coverage": float(np.mean(covered)),
            "q_hat_log": float(self.q_hat_),
            "median_width_eur": float(np.median(width_eur)),
            "mean_width_eur": float(np.mean(width_eur)),
            "median_rel_width_pct": float(np.median(rel_width_pct)),
        }
