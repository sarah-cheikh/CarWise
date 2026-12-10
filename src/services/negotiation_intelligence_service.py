"""Deterministic buyer negotiation guidance from existing CarWise evidence.

This service does not predict transaction prices, seller behavior, or offer
acceptance. It consumes a result from ``CarWiseService.evaluate_vehicle`` and
never invokes Modules 1–5 itself.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any, Literal

import numpy as np
import pandas as pd

from src.data.clean_and_normalize import MISSING_TOKENS, clean_and_normalize


OfferKind = Literal["buyer_initial_offer", "seller_counteroffer", "buyer_revised_offer"]
MIN_COMPARABLES = 5
MAX_ARGUMENT_COMPARABLES = 5

_CONSTRAINT_KEYS = frozenset({"max_budget_eur", "target_price_eur", "initial_offer_eur"})
_FEATURE_COMPARISONS: tuple[tuple[str, str, str, bool], ...] = (
    ("vehicle_age", "vehicle_age", "vehicle_age", True),
    ("mileage_km", "mileage_km", "mileage_km", True),
    ("power_hp", "power_hp", "power_hp", True),
    ("fuel", "fuel_std", "fuel_std", False),
    ("transmission", "transmission_std", "transmission_std", False),
    ("body_type", "body_type_std", "body_type_std", False),
    # Version labels are not canonicalized by the project; compare only normalized
    # text and describe them as recorded labels, not equivalent trim definitions.
    ("version label", "version", "version", False),
)


def _mapping(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _finite_number(value: Any, *, positive: bool = False) -> float | None:
    if _is_missing(value) or isinstance(value, (bool, np.bool_)):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if not math.isfinite(number) or (positive and number <= 0):
        return None
    return number


def _is_missing(value: Any) -> bool:
    """Treat Python, NumPy, and pandas missing scalars uniformly."""
    if value is None or value is pd.NA or value is pd.NaT:
        return True
    try:
        missing = pd.isna(value)
    except (TypeError, ValueError):
        return False
    return bool(missing) if isinstance(missing, (bool, np.bool_)) else False


def _merge_constraints(
    saved: Mapping[str, Any] | None,
    updates: Mapping[str, Any] | None,
) -> dict[str, Any]:
    """Apply a partial update without discarding saved or future constraint keys."""
    merged = dict(_mapping(saved))
    if updates is not None:
        merged.update(dict(_mapping(updates)))
    return merged


def _normalize_vehicle_comparison_features(vehicle: Mapping[str, Any] | None) -> dict[str, Any]:
    """Use CarWise's shared normalizer for the query-side comparison fields."""
    if not isinstance(vehicle, Mapping):
        return {}
    cleaned = clean_and_normalize(
        pd.DataFrame([dict(vehicle)]),
        compute_normalized_groups=False,
        add_flags=False,
    ).iloc[0]
    values = {
        field: cleaned.get(field)
        for _, field, _, _ in _FEATURE_COMPARISONS
    }
    # Version has no shared semantic vocabulary, so normalize only whitespace/case.
    version = values.get("version")
    values["version"] = _normalized_text(version)
    return values


def _clean_json(value: Any) -> Any:
    """Convert pandas/numpy values into JSON-safe Python values."""
    if value is None or value is pd.NA or value is pd.NaT:
        return None
    if isinstance(value, Mapping):
        return {str(k): _clean_json(v) for k, v in value.items()}
    if isinstance(value, set):
        return [_clean_json(v) for v in sorted(value, key=repr)]
    if isinstance(value, (list, tuple)):
        return [_clean_json(v) for v in value]
    if isinstance(value, np.ndarray):
        return [_clean_json(v) for v in value.tolist()]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        number = float(value)
        return number if math.isfinite(number) else None
    if isinstance(value, (np.bool_, bool)):
        return bool(value)
    if isinstance(value, pd.Timestamp):
        return value.isoformat()
    try:
        missing = pd.isna(value)
        if isinstance(missing, (bool, np.bool_)) and missing:
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(value, (str, int)):
        return value
    return str(value)


def _display_eur(value: float | None) -> str | None:
    """Whole-euro display string; numeric values remain unrounded elsewhere."""
    return None if value is None else f"€{value:,.0f}"


def _frame_records(value: Any) -> list[dict[str, Any]]:
    if isinstance(value, pd.DataFrame):
        return [_clean_json(row) for row in value.to_dict(orient="records")]
    if isinstance(value, (list, tuple)):
        return [dict(_clean_json(row)) for row in value if isinstance(row, Mapping)]
    return []


def _normalized_category(value: Any) -> str | None:
    if _is_missing(value):
        return None
    text = str(value).strip().casefold()
    return None if not text or text in MISSING_TOKENS or text == "other" else text


def _normalized_text(value: Any) -> str | None:
    if _is_missing(value):
        return None
    text = " ".join(str(value).split()).casefold()
    return None if not text or text in MISSING_TOKENS else text


class NegotiationIntelligenceService:
    """Build explainable negotiation references from a CarWise analysis result."""

    def build_report(
        self,
        analysis: Mapping[str, Any],
        *,
        vehicle_features: Mapping[str, Any] | None = None,
        buyer_constraints: Mapping[str, Any] | None = None,
        offer_eur: Any = None,
        offer_kind: OfferKind | None = None,
        previous_buyer_offer_eur: Any = None,
        previous_seller_counteroffer_eur: Any = None,
    ) -> dict[str, Any]:
        """Return a JSON-safe report without rerunning any upstream analysis.

        ``vehicle_features`` should be the same feature-only mapping supplied to
        CarWiseService. Offers and buyer constraints are consumed only here.
        """
        if not isinstance(analysis, Mapping):
            raise TypeError("analysis must be a mapping returned by CarWiseService")
        if offer_kind is not None and offer_kind not in (
            "buyer_initial_offer", "seller_counteroffer", "buyer_revised_offer",
        ):
            raise ValueError("offer_kind must be buyer_initial_offer, seller_counteroffer, or buyer_revised_offer")
        if offer_eur is not None and offer_kind is None:
            raise ValueError("offer_kind is required when offer_eur is provided")

        analysis = _mapping(analysis)
        buyer = _merge_constraints(analysis.get("buyer_constraints"), buyer_constraints)
        regression = _mapping(analysis.get("regression_result"))
        comparative = _mapping(analysis.get("comparative_result"))
        deal = _mapping(analysis.get("deal_intelligence_result"))
        price_eligibility = _mapping(analysis.get("price_evidence_eligibility"))
        patterns = _mapping(analysis.get("market_patterns_result"))
        depreciation = _mapping(analysis.get("depreciation_result"))
        if not depreciation:
            depreciation = _mapping(deal.get("future_ownership_outlook"))

        raw_top_level_ask = analysis.get("seller_asking_price_eur")
        raw_deal_ask = deal.get("seller_asking_price_eur")
        top_level_ask = _finite_number(raw_top_level_ask, positive=True)
        deal_ask = _finite_number(raw_deal_ask, positive=True)
        if top_level_ask is not None:
            asking, asking_status = top_level_ask, "valid"
        elif "seller_asking_price_eur" in analysis and not _is_missing(raw_top_level_ask):
            asking, asking_status = None, "invalid"
        elif deal_ask is not None:
            asking, asking_status = deal_ask, "valid"
        elif not _is_missing(raw_deal_ask):
            asking, asking_status = None, "invalid"
        else:
            asking, asking_status = None, "missing"
        ask_conflict = (
            top_level_ask is not None and deal_ask is not None
            and not math.isclose(top_level_ask, deal_ask, rel_tol=0.0, abs_tol=0.01)
        )
        module1_price_eligible = (
            price_eligibility.get("module1") is True
            if "module1" in price_eligibility else True
        )
        point = _finite_number(regression.get("point_prediction_eur"), positive=True)
        interval = _mapping(regression.get("prediction_interval_90_eur"))
        lower = _finite_number(interval.get("lower"), positive=True)
        upper = _finite_number(interval.get("upper"), positive=True)
        model_valid = (
            module1_price_eligible
            and point is not None and lower is not None and upper is not None
            and lower <= point <= upper
        )
        if not model_valid:
            point = lower = upper = None

        stats = _mapping(comparative.get("price_stats"))
        n = _finite_number(stats.get("n"))
        median = _finite_number(stats.get("median"), positive=True)
        p25 = _finite_number(stats.get("p25"), positive=True)
        p75 = _finite_number(stats.get("p75"), positive=True)
        raw_verified = comparative.get("verified_neighbors")
        verified = _frame_records(raw_verified)
        actual_priced_neighbor_count = sum(
            _finite_number(row.get("price_eur"), positive=True) is not None
            for row in verified
        )
        neighbor_count_consistent = (
            isinstance(raw_verified, (pd.DataFrame, list, tuple))
            and n is not None
            and n.is_integer()
            and n == actual_priced_neighbor_count
            and actual_priced_neighbor_count >= MIN_COMPARABLES
        )
        stats_valid = (
            neighbor_count_consistent and median is not None and p25 is not None and p75 is not None
            and p25 <= median <= p75
        )
        module3_price_eligible = (
            price_eligibility.get("module3") is True
            if "module3" in price_eligibility else True
        )
        comparable_eligible = (
            module3_price_eligible
            and comparative.get("price_estimate_eligible") is True
            and comparative.get("status_code") == "moderate"
            and stats_valid
        )
        if not comparable_eligible:
            n = median = p25 = p75 = None

        # A non-overlap is a transparent disagreement signal, not a statistical
        # hypothesis test: the model PI and listing IQR have different meanings.
        ranges_disjoint = bool(
            model_valid and comparable_eligible and (upper < p25 or p75 < lower)
        )
        module5_reasons = deal.get("reasons", ())
        if not isinstance(module5_reasons, (list, tuple, set)):
            module5_reasons = ()
        module5_conflict = "module1_module3_conflicting_signals" in module5_reasons
        disagreement = ranges_disjoint or module5_conflict

        evidence_reasons: list[str] = []
        if price_eligibility and (
            price_eligibility.get("module1") is not True
            or price_eligibility.get("module3") is not True
        ):
            evidence_reasons.extend(
                str(reason) for reason in price_eligibility.get("reasons", ())
                if isinstance(reason, str)
            )
        if not asking:
            evidence_reasons.append("seller_asking_price_missing_or_invalid")
        if not model_valid:
            evidence_reasons.append("module1_prediction_or_interval_unavailable_or_invalid")
        if not comparable_eligible:
            evidence_reasons.append("module3_comparable_price_evidence_ineligible")
        if ranges_disjoint:
            evidence_reasons.append("module1_interval_and_module3_iqr_do_not_overlap")
        if module5_conflict:
            evidence_reasons.append("module4_reports_conflicting_price_signals")
        if ask_conflict:
            evidence_reasons.append("seller_asking_price_mismatch_between_service_and_module4")

        buyer_budget = _finite_number(buyer.get("max_budget_eur"), positive=True)
        buyer_target = _finite_number(buyer.get("target_price_eur"), positive=True)
        buyer_initial = _finite_number(buyer.get("initial_offer_eur"), positive=True)
        buyer_warnings: list[str] = []
        if buyer.get("max_budget_eur") is not None and buyer_budget is None:
            buyer_warnings.append("invalid_max_budget_ignored")
        if buyer.get("target_price_eur") is not None and buyer_target is None:
            buyer_warnings.append("invalid_buyer_target_ignored")
        if buyer.get("initial_offer_eur") is not None and buyer_initial is None:
            buyer_warnings.append("invalid_initial_offer_ignored")
        if buyer_budget is not None and buyer_target is not None and buyer_target > buyer_budget:
            buyer_warnings.append("buyer_target_exceeds_hard_budget")
        if buyer_budget is not None and buyer_initial is not None and buyer_initial > buyer_budget:
            buyer_warnings.append("initial_offer_exceeds_hard_budget")

        strategy_eligible = comparable_eligible and not disagreement and not ask_conflict
        if strategy_eligible:
            opening = p25
            target = median
            evidence_ceiling = p75
            comparable_range = {"lower_eur": p25, "upper_eur": p75}
            strategy_status = "comparable_references_available"
        else:
            opening = target = evidence_ceiling = None
            comparable_range = None
            strategy_status = "references_conflict" if disagreement else "insufficient_evidence"

        normalized_vehicle_features = _normalize_vehicle_comparison_features(vehicle_features)
        argument_neighbors = verified
        if not module3_price_eligible:
            argument_neighbors = [dict(row, price_eur=None) for row in verified]
        arguments = self._build_arguments(
            asking=asking,
            verified_neighbors=argument_neighbors,
            normalized_vehicle_features=(
                normalized_vehicle_features if vehicle_features is not None else None
            ),
            patterns=patterns,
        )
        forecast_rows = depreciation.get("forecasts", ())
        if isinstance(forecast_rows, (list, tuple)) and any(
            isinstance(row, Mapping) and row.get("status") == "estimated" for row in forecast_rows
        ):
            arguments.append({
                "type": "future_ownership_outlook",
                "statement": (
                    "A conditional future advertised-price projection is available under the stated mileage assumptions. "
                    "It describes a separate ownership-planning scenario and does not establish an immediate discount or resale value."
                ),
                "evidence_source": "Module 4 conditional projection",
            })
        exploratory_count = len(_frame_records(comparative.get("exploratory_neighbors")))
        if vehicle_features is None:
            evidence_reasons.append("vehicle_features_not_supplied_for_argument_comparison")

        buyer_constraint_snapshot = {
            key: _clean_json(value)
            for key, value in buyer.items()
            if key not in _CONSTRAINT_KEYS and key != "warnings"
        }
        buyer_constraint_snapshot.update({
            "max_budget_eur": buyer_budget,
            "target_price_eur": buyer_target,
            "initial_offer_eur": buyer_initial,
            "budget_is_buyer_defined_not_market_valuation": True,
            "warnings": buyer_warnings,
        })

        result: dict[str, Any] = {
            "status": "ready" if strategy_eligible else strategy_status,
            "negotiation_position": {
                "seller_asking_price_eur": asking,
                "seller_asking_price_display": _display_eur(asking),
                "seller_asking_price_input_status": asking_status,
                "module1": {
                    "available": model_valid,
                    "point_prediction_eur": point,
                    "point_prediction_kind": regression.get("point_prediction_kind"),
                    "prediction_interval_90_eur": (
                        {"lower_eur": lower, "upper_eur": upper} if model_valid else None
                    ),
                    "interpretation": "Model reference for advertised asking prices; not a transaction-price or negotiation guarantee.",
                },
                "module3": {
                    "available": comparable_eligible,
                    "status_code": comparative.get("status_code"),
                    "verified_priced_neighbor_count": actual_priced_neighbor_count,
                    "verified_neighbor_count": len(verified),
                    "exploratory_neighbor_count": exploratory_count,
                    "median_eur": median,
                    "p25_eur": p25,
                    "p75_eur": p75,
                    "relative_iqr": _finite_number(stats.get("relative_iqr")),
                    "interpretation": "Descriptive statistics of retrieved verified advertised prices only; exploratory listings are excluded.",
                },
                "evidence_quality": {
                    "module3_status": comparative.get("status_code", "unavailable"),
                    "module3_reasons": _clean_json(comparative.get("reasons", ())),
                    "module3_evidence": _clean_json(comparative.get("evidence", {})),
                    "price_statistics_eligible": comparable_eligible,
                    "strategy_eligible": strategy_eligible,
                    "seller_asking_price_consistent_across_service_outputs": not ask_conflict,
                },
                "module5": {
                    "verdict": _clean_json(deal.get("status", "unavailable")),
                    "decision_basis": _clean_json(deal.get("decision_basis", [])),
                    "reasons": _clean_json(module5_reasons),
                },
                # Retained for callers created before the six-module renumbering.
                "module4": {
                    "verdict": _clean_json(deal.get("status", "unavailable")),
                    "decision_basis": _clean_json(deal.get("decision_basis", [])),
                    "reasons": _clean_json(module5_reasons),
                },
                "future_ownership_outlook": _clean_json(deal.get("future_ownership_outlook", depreciation)),
                "references_disagree": disagreement,
                "disagreement_details": {
                    "model_interval_and_comparable_iqr_disjoint": ranges_disjoint,
                    "module5_conflict_reason": module5_conflict,
                    "module4_conflict_reason": module5_conflict,
                    "interpretation": "Disjoint ranges are a descriptive warning only; Module 1 intervals and Module 3 listing quartiles have different statistical meanings.",
                },
            },
            "price_references": {
                "module1_prediction_interval_90_eur": (
                    {"lower": lower, "upper": upper} if model_valid else None
                ),
                "module3_comparable_iqr_eur": comparable_range if comparable_eligible else None,
                "module1_provenance": "CarWiseService.regression_result from the saved Module 1 model and conformal calibration.",
                "module3_provenance": "CarWiseService.comparative_result.price_stats from returned verified neighbors only.",
                "references_are_not_averaged": True,
            },
            "offer_strategy": {
                "status": strategy_status,
                "opening_reference_eur": opening,
                "opening_reference_display": _display_eur(opening),
                "opening_reference_source": "Module 3 verified comparable P25; observed asking-price quartile, not a learned discount.",
                "target_reference_eur": target,
                "target_reference_display": _display_eur(target),
                "target_reference_source": "Module 3 verified comparable median; not an estimate of an accepted transaction price.",
                "comparable_evidence_range_eur": comparable_range,
                "evidence_ceiling_eur": evidence_ceiling,
                "evidence_ceiling_display": _display_eur(evidence_ceiling),
                "evidence_ceiling_definition": "Module 3 verified comparable P75; descriptive upper quartile of advertised prices, not a maximum fair value or seller reservation price.",
                "automatic_comparable_recommendations_suppressed": not strategy_eligible,
            },
            "buyer_constraints": buyer_constraint_snapshot,
            "negotiation_arguments": arguments,
            "evidence_limitations": list(dict.fromkeys(evidence_reasons + buyer_warnings + [
                "Dataset prices are advertised listing prices, not completed transactions.",
                "CarWise does not estimate seller acceptance probability or reservation price.",
                "Retrieved listings may differ on unmodeled version, equipment, condition, age, or current availability.",
                "Association rules are descriptive population patterns, not causal or individual-vehicle evidence.",
                "Conditional future advertised-price projections are not guaranteed resale values and do not determine an immediate discount.",
            ])),
            "counteroffer_evaluation": None,
        }
        if offer_eur is not None or offer_kind is not None:
            result["counteroffer_evaluation"] = self.evaluate_offer(
                offer_eur,
                analysis=result["negotiation_position"],
                buyer_constraints=result["buyer_constraints"],
                offer_kind=offer_kind,
                previous_buyer_offer_eur=previous_buyer_offer_eur,
                previous_seller_counteroffer_eur=previous_seller_counteroffer_eur,
            )
        return _clean_json(result)

    def evaluate_offer(
        self,
        offer_eur: Any,
        *,
        analysis: Mapping[str, Any],
        buyer_constraints: Mapping[str, Any] | None = None,
        offer_kind: OfferKind | None = None,
        previous_buyer_offer_eur: Any = None,
        previous_seller_counteroffer_eur: Any = None,
    ) -> dict[str, Any]:
        """Compare an arbitrary offer with evidence and buyer constraints only."""
        if offer_kind not in (
            "buyer_initial_offer", "seller_counteroffer", "buyer_revised_offer",
        ):
            raise ValueError("offer_kind is required and must be buyer_initial_offer, seller_counteroffer, or buyer_revised_offer")
        offer = _finite_number(offer_eur, positive=True)
        supplied_analysis = _mapping(analysis)
        if "negotiation_position" in supplied_analysis:
            position = _mapping(supplied_analysis.get("negotiation_position"))
            buyer = _merge_constraints(supplied_analysis.get("buyer_constraints"), buyer_constraints)
        elif "regression_result" in supplied_analysis or "comparative_result" in supplied_analysis:
            report = self.build_report(supplied_analysis, buyer_constraints=buyer_constraints)
            position = _mapping(report.get("negotiation_position"))
            buyer = _mapping(report.get("buyer_constraints"))
        else:
            position = supplied_analysis
            buyer = _mapping(buyer_constraints)
        budget = _finite_number(buyer.get("max_budget_eur"), positive=True)
        target = _finite_number(buyer.get("target_price_eur"), positive=True)
        initial = _finite_number(buyer.get("initial_offer_eur"), positive=True)
        buyer_warnings: list[str] = []
        for key, value in (("max_budget_eur", budget), ("target_price_eur", target), ("initial_offer_eur", initial)):
            if buyer.get(key) is not None and value is None:
                buyer_warnings.append(f"invalid_{key}_ignored")
        if budget is not None and target is not None and target > budget:
            buyer_warnings.append("buyer_target_exceeds_hard_budget")
        if budget is not None and initial is not None and initial > budget:
            buyer_warnings.append("initial_offer_exceeds_hard_budget")
        buyer_snapshot = {
            key: _clean_json(value)
            for key, value in buyer.items()
            if key not in _CONSTRAINT_KEYS and key != "warnings"
        }
        buyer_snapshot.update({
            "max_budget_eur": budget,
            "target_price_eur": target,
            "initial_offer_eur": initial,
            "budget_is_buyer_defined_not_market_valuation": True,
            "warnings": buyer_warnings,
        })
        module1 = _mapping(position.get("module1"))
        interval = _mapping(module1.get("prediction_interval_90_eur"))
        lower = _finite_number(interval.get("lower_eur"), positive=True)
        upper = _finite_number(interval.get("upper_eur"), positive=True)
        module3 = _mapping(position.get("module3"))
        q25 = _finite_number(module3.get("p25_eur"), positive=True)
        q75 = _finite_number(module3.get("p75_eur"), positive=True)
        comps_ok = module3.get("available") is True and q25 is not None and q75 is not None
        model_ok = module1.get("available") is True and lower is not None and upper is not None

        if offer is None:
            return {
                "offer_kind": offer_kind,
                "offer_eur": None,
                "status": "invalid_offer",
                "buyer_constraints": buyer_snapshot,
                "budget_status": "not_evaluated",
                "comparable_status": "not_evaluated",
                "module1_interval_status": "not_evaluated",
                "buyer_target_status": "not_evaluated",
                "initial_offer_status": "not_evaluated",
                "movement": {
                    "from_original_seller_asking_price": self._movement(
                        None, position.get("seller_asking_price_eur"),
                        supplied=position.get("seller_asking_price_input_status") != "missing",
                        percentage=True,
                        reference_status=position.get("seller_asking_price_input_status"),
                    ),
                    "from_previous_buyer_offer": self._movement(None, previous_buyer_offer_eur, supplied=previous_buyer_offer_eur is not None),
                    "from_previous_seller_counteroffer": self._movement(None, previous_seller_counteroffer_eur, supplied=previous_seller_counteroffer_eur is not None),
                },
                "explanation": "Enter a finite positive EUR amount to evaluate this offer.",
                "acceptance_recommendation": None,
            }

        budget_status = (
            "within_budget" if offer <= budget else "above_budget"
        ) if budget is not None else "budget_not_provided"
        comparable_status = "unavailable"
        if comps_ok:
            comparable_status = "within_comparable_iqr" if q25 <= offer <= q75 else (
                "below_comparable_p25" if offer < q25 else "above_comparable_p75"
            )
        model_status = "unavailable"
        if model_ok:
            model_status = "within_module1_interval" if lower <= offer <= upper else (
                "below_module1_interval" if offer < lower else "above_module1_interval"
            )
        target_status = self._relative_status(offer, target)
        initial_status = self._relative_status(offer, initial)
        movement = {
            "from_original_seller_asking_price": self._movement(
                offer,
                position.get("seller_asking_price_eur"),
                supplied=position.get("seller_asking_price_input_status") != "missing",
                percentage=True,
                reference_status=position.get("seller_asking_price_input_status"),
            ),
            "from_previous_buyer_offer": self._movement(
                offer, previous_buyer_offer_eur, supplied=previous_buyer_offer_eur is not None,
            ),
            "from_previous_seller_counteroffer": self._movement(
                offer, previous_seller_counteroffer_eur,
                supplied=previous_seller_counteroffer_eur is not None,
            ),
        }

        notes: list[str] = []
        if budget_status == "above_budget":
            notes.append("Offer exceeds the buyer's stated hard budget.")
        elif budget_status == "within_budget":
            notes.append("Offer is within the buyer's stated budget; this does not establish market value.")
        if comparable_status == "unavailable":
            notes.append("Eligible verified comparable quartiles are unavailable.")
        elif comparable_status == "above_comparable_p75":
            notes.append("Offer is above the retrieved verified comparable asking-price P75.")
        elif comparable_status == "below_comparable_p25":
            notes.append("Offer is below the retrieved verified comparable asking-price P25.")
        else:
            notes.append("Offer is within the retrieved verified comparable asking-price interquartile range.")
        if model_status == "unavailable":
            notes.append("Module 1 prediction interval is unavailable.")
        else:
            notes.append(f"Offer is {model_status.replace('_', ' ')}; that interval is not a negotiation guarantee.")
        if target is not None:
            notes.append(f"Offer is {target_status.replace('_', ' ')} relative to the buyer's own target.")
        if initial is not None:
            notes.append(f"Offer is {initial_status.replace('_', ' ')} relative to the buyer's initial offer.")
        ask_move = movement["from_original_seller_asking_price"]
        if ask_move["status"] == "available":
            notes.append(f"Offer is {ask_move['direction']} the original seller asking price by {_display_eur(abs(ask_move['difference_eur']))}.")
        elif ask_move["status"] == "invalid_reference":
            notes.append("The original seller asking price was invalid, so offer movement from it cannot be calculated.")
        return {
            "offer_kind": offer_kind,
            "offer_eur": offer,
            "offer_display": _display_eur(offer),
            "status": "evaluated",
            "buyer_constraints": buyer_snapshot,
            "budget_status": budget_status,
            "comparable_status": comparable_status,
            "module1_interval_status": model_status,
            "buyer_target_status": target_status,
            "initial_offer_status": initial_status,
            "movement": movement,
            "explanation": notes,
            "acceptance_recommendation": None,
            "seller_behavior_prediction": None,
        }

    @staticmethod
    def _movement(
        current_offer: float | None,
        reference_value: Any,
        *,
        supplied: bool,
        percentage: bool = False,
        reference_status: str | None = None,
    ) -> dict[str, Any]:
        reference = _finite_number(reference_value, positive=True)
        if current_offer is None:
            status = "invalid_offer"
        elif not supplied:
            status = "not_provided"
        elif reference_status == "invalid":
            status = "invalid_reference"
        elif reference is None:
            status = "invalid_reference"
        else:
            status = "available"
        difference = current_offer - reference if status == "available" else None
        return {
            "status": status,
            "reference_amount_eur": reference if status == "available" else None,
            "difference_eur": difference,
            "percentage_difference_pct": (difference / reference * 100.0) if percentage and difference is not None and reference else None,
            "direction": (
                "higher" if difference > 0 else "lower" if difference < 0 else "same"
            ) if difference is not None else None,
        }

    @staticmethod
    def _relative_status(value: float, reference: float | None) -> str:
        if reference is None:
            return "unavailable"
        if value < reference:
            return "below_buyer_reference"
        if value > reference:
            return "above_buyer_reference"
        return "at_buyer_reference"

    @staticmethod
    def _build_arguments(
        *,
        asking: float | None,
        verified_neighbors: list[dict[str, Any]],
        normalized_vehicle_features: Mapping[str, Any] | None,
        patterns: Mapping[str, Any],
    ) -> list[dict[str, Any]]:
        arguments: list[dict[str, Any]] = []
        # build_report normalizes the original query with CarWise's shared
        # pipeline before this method is called. Keep that contract explicit.
        has_vehicle_context = isinstance(normalized_vehicle_features, Mapping)
        query_features = dict(normalized_vehicle_features) if has_vehicle_context else {}
        priced = []
        for row in verified_neighbors:
            price = _finite_number(row.get("price_eur"), positive=True)
            if price is not None:
                priced.append((row, price))
        priced.sort(key=lambda item: (_finite_number(item[0].get("distance")) or 0.0, item[1]))

        if asking is not None:
            lower = [(row, price) for row, price in priced if price < asking]
            for row, price in lower[:MAX_ARGUMENT_COMPARABLES]:
                differences: list[dict[str, Any]] = []
                unavailable: list[dict[str, str]] = []
                for label, query_field, neighbor_field, numeric in _FEATURE_COMPARISONS:
                    query_value = query_features.get(query_field)
                    neighbor_value = row.get(neighbor_field)
                    if _is_missing(query_value):
                        unavailable.append({"attribute": label, "reason": "query_value_missing"})
                        continue
                    if numeric:
                        q_num = _finite_number(query_value)
                        n_num = _finite_number(neighbor_value)
                        if q_num is None or n_num is None:
                            unavailable.append({"attribute": label, "reason": "value_missing_or_invalid"})
                            continue
                        same = q_num == n_num
                    else:
                        normalizer = _normalized_text if label == "version label" else _normalized_category
                        q_cat, n_cat = normalizer(query_value), normalizer(neighbor_value)
                        if q_cat is None or n_cat is None:
                            unavailable.append({"attribute": label, "reason": "value_missing_or_not_comparable"})
                            continue
                        same = q_cat == n_cat
                    if not same:
                        differences.append({
                            "attribute": label,
                            "query_value": _clean_json(query_value),
                            "neighbor_value": _clean_json(neighbor_value),
                            "comparison_status": "observed_difference",
                        })
                arguments.append({
                    "type": "lower_priced_verified_listing",
                    "neighbor_id": _clean_json(row.get("id")),
                    "source_site": _clean_json(row.get("source_site")),
                    "observed_asking_price_eur": price,
                    "below_seller_ask_by_eur": asking - price,
                    "distance": _finite_number(row.get("distance")),
                    "observed_feature_differences": differences,
                    "uncompared_features": unavailable,
                    "statement": "A retrieved verified comparable listing is advertised below the seller's asking price; differences and listing freshness should be checked.",
                    "evidence_source": "Module 3 verified_neighbors",
                })

        if asking is not None and not priced:
            arguments.append({
                "type": "no_priced_verified_examples",
                "statement": "No priced verified neighbor is available to support a lower-priced comparable argument.",
                "evidence_source": "Module 3 verified_neighbors",
            })

        pattern_rows: list[Any] = []
        for key in ("global_price_patterns", "within_brand_price_patterns", "global_non_price_patterns", "within_brand_non_price_patterns"):
            values = patterns.get(key)
            if isinstance(values, (list, tuple)):
                pattern_rows.extend(values)
        seen: set[tuple[Any, ...]] = set()
        for rule in pattern_rows:
            if not isinstance(rule, Mapping):
                continue
            identity = (tuple(rule.get("antecedents", ())), rule.get("consequent"), rule.get("metric_scope"))
            if identity in seen:
                continue
            seen.add(identity)
            arguments.append({
                "type": "descriptive_market_pattern",
                "pattern": _clean_json(dict(rule)),
                "statement": "Descriptive association in the mined listing data; not causal evidence, an individual price estimate, or a negotiation discount.",
                "evidence_source": "Module 2 saved association rules",
            })

        if has_vehicle_context:
            missing = []
            for label, query_field, _, numeric in _FEATURE_COMPARISONS:
                value = query_features.get(query_field)
                if (
                    _finite_number(value) is None if numeric
                    else (_normalized_text(value) is None if label == "version label" else _normalized_category(value) is None)
                ):
                    missing.append(label)
            if missing:
                arguments.append({
                    "type": "missing_vehicle_information",
                    "missing_attributes": missing,
                    "statement": "Some vehicle attributes are missing, limiting the strength of comparisons; no mechanical condition is inferred.",
                    "evidence_source": "buyer-supplied vehicle features",
                })
        else:
            arguments.append({
                "type": "vehicle_feature_context_unavailable",
                "statement": "The original vehicle feature mapping was not supplied, so attribute-level differences cannot be explained.",
                "evidence_source": "Module 5 input contract",
            })
        return arguments
