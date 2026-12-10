"""Explainable comparison of a seller's asking price with CarWise evidence."""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

import numpy as np


def _mapping(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _positive_finite(value: Any) -> float | None:
    if isinstance(value, (bool, np.bool_)):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) and number > 0 else None


def _finite_metric(value: Any) -> float | None:
    if isinstance(value, (bool, np.bool_)):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


class DealIntelligenceService:
    """Classify the seller's ask against valid model and comparable references."""

    def evaluate_deal(
        self,
        *,
        seller_asking_price_eur: Any,
        regression_result: Mapping[str, Any] | None,
        comparative_result: Mapping[str, Any] | None,
        market_patterns_result: Mapping[str, Any] | None,
        depreciation_result: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        ask = _positive_finite(seller_asking_price_eur)
        regression = _mapping(regression_result)
        comparative = _mapping(comparative_result)
        patterns = _mapping(market_patterns_result)
        depreciation = _mapping(depreciation_result)
        reasons: list[str] = []

        if ask is None:
            reasons.append("invalid_seller_asking_price")

        point = _positive_finite(regression.get("point_prediction_eur"))
        interval = _mapping(regression.get("prediction_interval_90_eur"))
        lower = _positive_finite(interval.get("lower"))
        upper = _positive_finite(interval.get("upper"))
        interval_valid = lower is not None and upper is not None and lower <= upper
        if not regression:
            reasons.append("module1_unavailable")
        else:
            if point is None:
                reasons.append("module1_invalid_point_prediction")
            if not interval_valid:
                reasons.append("module1_invalid_prediction_interval")

        model_signal = "unavailable"
        model_reference_valid = point is not None and interval_valid
        if ask is not None and model_reference_valid:
            if ask < lower:
                model_signal = "below"
            elif ask > upper:
                model_signal = "above"
            else:
                model_signal = "within"

        model_comparison = {
            "available": bool(model_reference_valid),
            "point_prediction_eur": point,
            "point_prediction_kind": regression.get("point_prediction_kind"),
            "deviation_from_point_eur": ask - point if ask is not None and point is not None else None,
            "prediction_interval_90_eur": {"lower": lower, "upper": upper} if interval_valid else None,
            "signal": model_signal,
        }

        stats = comparative.get("price_stats")
        comp_signal = "unavailable"
        valid_stats: dict[str, float | int] | None = None
        comp_eligible = (
            comparative.get("price_estimate_eligible") is True
            and comparative.get("status_code") == "moderate"
            and isinstance(stats, Mapping)
        )
        if comp_eligible:
            n_value = _finite_metric(stats.get("n"))
            median = _positive_finite(stats.get("median"))
            p25 = _positive_finite(stats.get("p25"))
            p75 = _positive_finite(stats.get("p75"))
            n_valid = n_value is not None and n_value >= 5 and n_value.is_integer()
            stats_valid = (
                n_valid and median is not None and p25 is not None and p75 is not None
                and p25 <= median <= p75
            )
            if stats_valid:
                valid_stats = {"n": int(n_value), "median": median, "p25": p25, "p75": p75}
                if ask is not None:
                    if ask < p25:
                        comp_signal = "below"
                    elif ask > p75:
                        comp_signal = "above"
                    else:
                        comp_signal = "within"
            else:
                reasons.append("module3_invalid_price_stats")
        else:
            if comparative:
                reasons.append("module3_price_reference_ineligible")
            else:
                reasons.append("module3_unavailable")

        comparable_comparison = {
            "available": valid_stats is not None,
            "status_code": comparative.get("status_code"),
            "price_stats": valid_stats,
            "signal": comp_signal,
        }

        signals = [signal for signal in (model_signal, comp_signal) if signal != "unavailable"]
        decision = "insufficient_evidence"
        if not signals:
            reasons.append("no_usable_price_references")
        elif len(set(signals)) > 1:
            reasons.append("module1_module3_conflicting_signals")
        elif signals[0] == "below":
            decision = "underpriced"
        elif signals[0] == "above":
            decision = "overpriced"
        else:
            decision = "within_expected_range"

        market_pattern_context = {
            "status": patterns.get("status", "unavailable"),
            "canonical_brand": patterns.get("canonical_brand"),
            "global_price_patterns": self._valid_patterns(patterns.get("global_price_patterns")),
            "within_brand_price_patterns": self._valid_patterns(patterns.get("within_brand_price_patterns")),
            "metric_scopes": patterns.get("metric_scopes", {}),
            "interpretation": "Descriptive associations; confidence and lift are not individual-vehicle probabilities and do not determine the verdict.",
        }

        current_assessment = {
            "status": decision,
            "seller_asking_price_eur": ask,
            "model_comparison": model_comparison,
            "comparable_comparison": comparable_comparison,
            "market_patterns_context": market_pattern_context,
            "decision_basis": [
                name for name, signal in (("module1_prediction_interval", model_signal), ("module3_verified_comparables", comp_signal))
                if signal != "unavailable"
            ],
            "reasons": list(dict.fromkeys(reasons)),
        }
        future_outlook = {
            "status": depreciation.get("status", "unavailable"),
            "methodology": depreciation.get("methodology"),
            "current_estimated_advertised_price_eur": depreciation.get("current_estimated_advertised_price_eur"),
            "assumptions": depreciation.get("assumptions", {}),
            "forecasts": depreciation.get("forecasts", []),
            "uncertainty": depreciation.get("uncertainty"),
            "limitations": depreciation.get("limitations", [
                "Future ownership outlook is unavailable; no depreciation evidence was supplied."
            ]),
            "interpretation": (
                "Future value projections are a separate ownership-planning perspective. "
                "They do not alter the current asking-price verdict or determine an immediate discount."
            ),
        }

        return {
            "status": decision,
            "current_deal_assessment": current_assessment,
            "future_ownership_outlook": future_outlook,
            "seller_asking_price_eur": ask,
            "model_comparison": model_comparison,
            "comparable_comparison": comparable_comparison,
            "market_patterns_context": market_pattern_context,
            "decision_basis": [
                name for name, signal in (("module1_prediction_interval", model_signal), ("module3_verified_comparables", comp_signal))
                if signal != "unavailable"
            ],
            "reasons": list(dict.fromkeys(reasons)),
        }

    @staticmethod
    def _valid_patterns(value: Any) -> list[dict[str, Any]]:
        if not isinstance(value, (list, tuple)):
            return []
        valid: list[dict[str, Any]] = []
        for rule in value:
            if not isinstance(rule, Mapping):
                continue
            support = _finite_metric(rule.get("support"))
            confidence = _finite_metric(rule.get("confidence"))
            lift = _finite_metric(rule.get("lift"))
            antecedents = rule.get("antecedents")
            consequent = rule.get("consequent")
            scope = rule.get("metric_scope")
            if (
                support is None or not 0 <= support <= 1
                or confidence is None or not 0 <= confidence <= 1
                or lift is None or lift <= 0
                or not isinstance(antecedents, (list, tuple))
                or not isinstance(consequent, str)
                or not isinstance(scope, str)
            ):
                continue
            # Preserve the saved metrics and scope; these are context only.
            valid.append(dict(rule))
        return valid
