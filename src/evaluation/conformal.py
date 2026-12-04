"""Split conformal prediction for log-price regression with EUR intervals."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass
class SplitConformalRegressor:
    """90% split conformal prediction around a fitted log-price point predictor.

    Computes symmetric nonconformity residuals `s_i = |y_cal - pred_cal|` in
    `log_price` space and back-transforms endpoints to EUR, yielding naturally
    multiplicative prediction intervals whose width scales with vehicle value.
    """

    alpha: float = 0.10
    q_hat_: float = field(init=False, default=np.nan)
    n_cal_: int = field(init=False, default=0)

    def fit(self, y_log_cal: np.ndarray, pred_log_cal: np.ndarray) -> "SplitConformalRegressor":
        """Calibrate the finite-sample conformal quantile from calibration residuals."""
        if not 0.0 < self.alpha < 1.0:
            raise ValueError(f"alpha must lie in (0, 1), got {self.alpha}")
        y_arr = np.asarray(y_log_cal, dtype=np.float64)
        p_arr = np.asarray(pred_log_cal, dtype=np.float64)
        if len(y_arr) != len(p_arr) or len(y_arr) == 0:
            raise ValueError("Calibration targets and predictions must be non-empty and equal length.")

        scores = np.abs(y_arr - p_arr)
        n = len(scores)
        q_level = min(1.0, float(np.ceil((n + 1) * (1.0 - self.alpha)) / n))
        self.q_hat_ = float(np.quantile(scores, q_level, method="higher"))
        self.n_cal_ = n
        return self

    def predict_intervals(
        self, pred_log: np.ndarray
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """Return `(lo_log, hi_log, lo_eur, hi_eur)` for log-space point predictions."""
        if np.isnan(self.q_hat_):
            raise RuntimeError("SplitConformalRegressor must be fitted before predict_intervals().")
        p_arr = np.asarray(pred_log, dtype=np.float64)
        lo_log = p_arr - self.q_hat_
        hi_log = p_arr + self.q_hat_
        return lo_log, hi_log, np.exp(lo_log), np.exp(hi_log)

    def evaluate(
        self, y_log_test: np.ndarray, pred_log_test: np.ndarray
    ) -> dict[str, float]:
        """Evaluate empirical coverage and EUR/relative interval widths on a test set."""
        y_arr = np.asarray(y_log_test, dtype=np.float64)
        p_arr = np.asarray(pred_log_test, dtype=np.float64)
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
