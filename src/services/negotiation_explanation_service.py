"""Deterministic buyer-facing explanations for Module 5 reports."""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any, TypedDict


class Explanation(TypedDict):
    """Structured content suitable for rendering in a future UI."""

    overall_assessment: dict[str, Any]
    price_evidence: list[dict[str, Any]]
    negotiation_arguments: list[dict[str, Any]]
    suggested_approach: dict[str, Any]
    suggested_message: str
    evidence_limitations: list[str]
    technical_explanation: str
    future_ownership_outlook: dict[str, Any]


def _map(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _money(value: Any) -> str | None:
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if number <= 0 or number != number or number in (float("inf"), float("-inf")):
        return None
    return f"€{number:,.0f}"


class NegotiationExplanationService:
    """Translate existing report fields into plain language without new verdict logic."""

    def explain(
        self,
        report: Mapping[str, Any],
        *,
        buyer_constraints: Mapping[str, Any] | None = None,
        offer_evaluation: Mapping[str, Any] | None = None,
    ) -> Explanation:
        if not isinstance(report, Mapping):
            raise TypeError("report must be a mapping returned by NegotiationIntelligenceService")

        pos = _map(report.get("negotiation_position"))
        model = _map(pos.get("module1"))
        comp = _map(pos.get("module3"))
        verdict = _map(pos.get("module5", pos.get("module4")))
        future = _map(pos.get("future_ownership_outlook"))
        constraints = _map(buyer_constraints) if buyer_constraints is not None else _map(report.get("buyer_constraints"))
        evaluation = _map(offer_evaluation)
        decision = verdict.get("verdict", "unavailable")
        ask = _money(pos.get("seller_asking_price_eur"))
        model_available = model.get("available") is True
        comp_available = comp.get("available") is True
        has_price_evidence = model_available or comp_available
        disagreement = pos.get("references_disagree") is True

        if disagreement:
            overall = "The model estimate and comparable listings do not fully agree, so the price evidence is mixed."
        elif decision == "overpriced":
            if model_available and comp_available:
                overall = "The asking price is above the available model and comparable-listing references."
            elif model_available:
                overall = "The asking price is above the available model reference; comparable-price statistics are unavailable."
            elif comp_available:
                overall = "The asking price is above the available comparable-listing reference; the model estimate is unavailable."
            else:
                overall = "There is not enough reliable price evidence to assess the asking price confidently."
        elif decision == "underpriced":
            if model_available and comp_available:
                overall = "The asking price is below the available model and comparable-listing references."
            elif model_available:
                overall = "The asking price is below the available model reference; comparable-price statistics are unavailable."
            elif comp_available:
                overall = "The asking price is below the available comparable-listing reference; the model estimate is unavailable."
            else:
                overall = "There is not enough reliable price evidence to assess the asking price confidently."
        elif decision == "within_expected_range":
            if model_available and comp_available:
                overall = "The asking price is broadly supported by the available model and comparable-listing evidence."
            elif model_available:
                overall = "The available model reference supports the asking price; comparable-price statistics are unavailable."
            elif comp_available:
                overall = "The available comparable listings support the asking price; the model estimate is unavailable."
            else:
                overall = "There is not enough reliable price evidence to assess the asking price confidently."
        else:
            overall = "There is not enough reliable evidence to assess the asking price confidently."
        if not model.get("available") and not comp.get("available"):
            overall = "We could not find enough reliable price evidence to assess the asking price confidently."

        evidence: list[dict[str, Any]] = []
        if model.get("available"):
            interval = _map(model.get("prediction_interval_90_eur"))
            point_text, lo, hi = map(_money, (model.get("point_prediction_eur"), interval.get("lower_eur"), interval.get("upper_eur")))
            detail = f"The model estimate is {point_text}." if point_text else "A model estimate is available."
            if lo and hi:
                detail += f" Its 90% prediction interval is {lo} to {hi}; this describes uncertainty and is not a guaranteed price range."
            else:
                detail += " A reliable prediction interval is unavailable."
            evidence.append({"source": "Module 1 model estimate", "available": True, "statement": detail,
                             "values": {"point_prediction_eur": model.get("point_prediction_eur"), "prediction_interval_90_eur": dict(interval)}})
        else:
            evidence.append({"source": "Module 1 model estimate", "available": False, "statement": "A reliable model estimate or prediction interval is unavailable.", "values": None})

        if comp.get("available"):
            median, p25, p75 = (_money(comp.get(k)) for k in ("median_eur", "p25_eur", "p75_eur"))
            count = comp.get("verified_priced_neighbor_count", 0)
            detail = f"We found {count} eligible verified similar listings."
            if median:
                detail += f" Their typical advertised price (the median) is {median}."
            if p25 and p75:
                detail += f" The middle half of those advertised prices runs from {p25} to {p75}."
            asking = pos.get("seller_asking_price_eur")
            try:
                asking_value, lower_value, upper_value = float(asking), float(comp.get("p25_eur")), float(comp.get("p75_eur"))
            except (TypeError, ValueError, OverflowError):
                asking_value = lower_value = upper_value = None
            if any(value is not None and not math.isfinite(value) for value in (asking_value, lower_value, upper_value)):
                asking_value = lower_value = upper_value = None
            if (
                asking_value is not None and asking_value > 0
                and lower_value is not None and lower_value > 0
                and upper_value is not None and upper_value > 0
                and lower_value <= upper_value
            ):
                if asking_value < lower_value:
                    asking_position = "below_comparable_middle_half"
                    detail += " The seller asking price is below this middle range."
                elif asking_value > upper_value:
                    asking_position = "above_comparable_middle_half"
                    detail += " The seller asking price is above this middle range."
                else:
                    asking_position = "within_comparable_middle_half"
                    detail += " The seller asking price is within this middle range."
            else:
                asking_position = "unavailable"
                detail += " The asking-price position could not be calculated from the available values."
            detail += " These are asking prices, not completed sale prices."
            evidence.append({"source": "Module 3 verified comparable listings", "available": True, "statement": detail,
                             "asking_price_position": asking_position,
                             "values": {k: comp.get(k) for k in ("verified_priced_neighbor_count", "median_eur", "p25_eur", "p75_eur")}})
        else:
            count = comp.get("verified_priced_neighbor_count", 0)
            evidence.append({"source": "Module 3 verified comparable listings", "available": False,
                             "statement": f"Reliable comparable-price statistics are unavailable ({count} verified priced listings were eligible).", "values": None})

        forecasts = future.get("forecasts", ())
        supported_forecasts = [
            row for row in forecasts
            if isinstance(row, Mapping)
            and row.get("status") == "estimated"
            and _money(row.get("estimated_future_advertised_price_eur"))
        ] if isinstance(forecasts, (list, tuple)) else []
        if supported_forecasts:
            first, last = supported_forecasts[0], supported_forecasts[-1]
            future_statement = (
                f"The conditional projection estimates { _money(first.get('estimated_future_advertised_price_eur')) } "
                f"after {first.get('forecast_horizon_years')} year(s) and "
                f"{ _money(last.get('estimated_future_advertised_price_eur')) } after "
                f"{last.get('forecast_horizon_years')} year(s) under the stated mileage assumption. "
                "This is a cross-sectional advertised-price projection, not a guaranteed resale value."
            )
            future_available = True
        else:
            future_statement = "A supported future advertised-price projection is unavailable for the supplied inputs."
            future_available = False
        evidence.append({
            "source": "Module 4 conditional future ownership projection",
            "available": future_available,
            "statement": future_statement,
            "values": {"methodology": future.get("methodology"), "forecasts": supported_forecasts} if future_available else None,
        })
        if disagreement:
            evidence.append({"source": "Evidence comparison", "available": True,
                             "statement": "The available price references conflict; they should be considered separately rather than averaged.",
                             "values": pos.get("disagreement_details")})

        arguments = []
        for index, arg in enumerate(report.get("negotiation_arguments", ()) if isinstance(report.get("negotiation_arguments"), (list, tuple)) else ()):
            if not isinstance(arg, Mapping):
                continue
            kind = arg.get("type")
            if kind == "lower_priced_verified_listing":
                statement = "A verified similar listing is advertised below the seller asking price. Check its recorded differences and availability before relying on it."
                strength = "supporting"
            elif kind == "no_priced_verified_examples":
                statement = "There are no priced verified examples to support a lower-price comparison."
                strength = "limited"
            elif kind == "descriptive_market_pattern":
                statement = "A descriptive pattern appears in the broader listings data; it does not establish a cause or an individual vehicle’s value."
                strength = "context_only"
            else:
                statement = str(arg.get("statement", "This evidence has a stated limitation."))
                strength = "limited"
            arguments.append({"statement": statement, "supporting_evidence": dict(arg), "relevance": "May help explain the price discussion, subject to the listed limitations.", "strength": strength,
                              "source": arg.get("evidence_source", f"negotiation_arguments[{index}]")})

        target = _money(constraints.get("target_price_eur"))
        budget = _money(constraints.get("max_budget_eur"))
        if evaluation:
            status = evaluation.get("status")
            if status == "invalid_offer":
                approach = "The submitted offer could not be evaluated because it is not a valid positive amount."
            elif status == "evaluated":
                comparable_status = evaluation.get("comparable_status")
                model_status = evaluation.get("module1_interval_status")
                below_reference = comparable_status == "below_comparable_p25" or model_status == "below_module1_interval"
                above_all_available = (
                    (not comp_available or comparable_status == "above_comparable_p75")
                    and (not model_available or model_status == "above_module1_interval")
                    and has_price_evidence
                )
                within_reference = comparable_status == "within_comparable_iqr" or model_status == "within_module1_interval"
                if below_reference:
                    approach = "This offer is below at least one available price reference; that evidence can inform a discussion, but it does not predict acceptance."
                elif above_all_available:
                    references = []
                    if comp_available:
                        references.append("verified comparable range")
                    if model_available:
                        references.append("model interval")
                    approach = f"This offer is above the available {' and '.join(references)}; the evidence does not support it as a lower-price argument."
                elif within_reference:
                    approach = "This offer falls within an available price reference. That comparison does not establish a fair transaction price or predict acceptance."
                else:
                    approach = "The offer evidence is mixed or incomplete; use the figures as discussion points without treating them as a guaranteed outcome."
            else:
                approach = "Use the available evidence and buyer constraints to decide whether to make or revise an offer."
        elif not model.get("available") and not comp.get("available"):
            approach = "There is insufficient evidence to recommend a particular reduction. Ask an open question if you want to explore flexibility."
        elif disagreement:
            approach = "The evidence is mixed, so there is not enough support to recommend a particular reduction. You can ask whether the seller is open to discussion."
        elif decision == "overpriced" and has_price_evidence:
            approach = "The available evidence supports discussing a lower price, but it does not determine an accepted offer amount."
        elif decision == "within_expected_range" and has_price_evidence:
            approach = "The asking price is broadly supported; any negotiation can be a modest discussion rather than a claim that the price is clearly too high."
        elif decision == "underpriced" and has_price_evidence:
            approach = "The evidence does not support arguing that the asking price is too high."
        else:
            approach = "There is insufficient evidence to recommend a particular reduction. Ask an open question if you want to explore flexibility."
        affordability = ""
        if budget and ask:
            affordability = f"The asking price is {'within' if float(pos.get('seller_asking_price_eur')) <= float(constraints.get('max_budget_eur')) else 'above'} your stated budget; budget is personal affordability, not market valuation."
        elif target:
            affordability = f"Your stated target is {target}; it reflects your preference and is separate from the market evidence."
        if target and affordability:
            affordability += f" Your target price is {target}."

        offer = _money(evaluation.get("offer_eur"))
        if offer:
            if evaluation.get("offer_kind") == "seller_counteroffer":
                message = f"Hello, thank you for your counteroffer of {offer}. I will consider it against my budget and the available price evidence."
            else:
                message = f"Hello, thank you for the information. Based on the available CarWise price evidence, I would like to discuss an offer of {offer}. Would you be open to talking about it?"
        elif decision == "overpriced" and not disagreement and has_price_evidence:
            source = "model estimate and similar advertised listings" if model_available and comp_available else (
                "model estimate" if model_available else "similar advertised listings"
            )
            message = f"Hello, thank you for the information. The available {source} suggest the asking price may be high. Would you be open to discussing the price?"
        elif decision in ("within_expected_range", "underpriced") and has_price_evidence:
            message = "Hello, thank you for the information. The available price evidence broadly supports the asking price. Would you be open to discussing any flexibility?"
        else:
            message = "Hello, thank you for the information. I’m still reviewing the available price evidence. Would you be open to discussing the asking price?"
        limitations = list(report.get("evidence_limitations", ())) if isinstance(report.get("evidence_limitations"), (list, tuple)) else []
        if disagreement and "The model estimate and comparable listing statistics do not fully agree." not in limitations:
            limitations.append("The model estimate and comparable listing statistics do not fully agree.")
        position_summary = f"The Module 5 current-deal verdict is {decision}."
        basis = verdict.get("decision_basis", [])
        technical = (f"{position_summary} Decision basis: {', '.join(map(str, basis)) or 'none recorded'}. "
                     f"Module 1 estimate: {model.get('point_prediction_eur') if model.get('available') else 'unavailable'} EUR; "
                     f"90% interval: {model.get('prediction_interval_90_eur') if model.get('available') else 'unavailable'}. "
                     f"Module 3 verified priced count: {comp.get('verified_priced_neighbor_count', 0)}; median/P25/P75: "
                     f"{comp.get('median_eur')}/{comp.get('p25_eur')}/{comp.get('p75_eur')} EUR when eligible. "
                     "Association patterns, when present, are descriptive and not causal. Advertised prices are not transaction prices. "
                     "Module 4 future projections are separate ownership-planning evidence and do not determine an immediate discount.")
        if evaluation:
            technical += f" Offer evaluation: {evaluation.get('status')}; comparable status {evaluation.get('comparable_status')}; Module 1 interval status {evaluation.get('module1_interval_status')}."

        return {
            "overall_assessment": {"statement": overall, "verdict": decision, "seller_asking_price_eur": pos.get("seller_asking_price_eur"), "references_disagree": disagreement},
            "price_evidence": evidence,
            "negotiation_arguments": arguments,
            "suggested_approach": {"recommendation": approach, "buyer_affordability": affordability, "buyer_target_price_eur": constraints.get("target_price_eur"), "maximum_budget_eur": constraints.get("max_budget_eur"), "suggested_offer_eur": evaluation.get("offer_eur")},
            "suggested_message": message,
            "evidence_limitations": limitations,
            "technical_explanation": technical,
            "future_ownership_outlook": {
                "available": future_available,
                "methodology": future.get("methodology"),
                "assumptions": future.get("assumptions", {}),
                "forecasts": supported_forecasts,
                "uncertainty": future.get("uncertainty"),
                "limitations": future.get("limitations", []),
                "interpretation": future.get("interpretation", "Future projections do not alter the current deal verdict."),
            },
        }
