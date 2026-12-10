"""In-memory negotiation sessions over one immutable CarWise assessment snapshot."""

from __future__ import annotations

import copy
import math
import uuid
from collections.abc import Mapping
from dataclasses import fields, is_dataclass
from typing import Any

import numpy as np
import pandas as pd

from src.services.negotiation_explanation_service import NegotiationExplanationService
from src.services.negotiation_intelligence_service import NegotiationIntelligenceService, OfferKind


_OFFER_KINDS = ("buyer_initial_offer", "seller_counteroffer", "buyer_revised_offer")
_NUMERIC_CONSTRAINTS = {"max_budget_eur", "target_price_eur", "initial_offer_eur"}


def _copy_snapshot(value: Any) -> Any:
    """Copy containers, dataclasses, and object cells in pandas frames recursively."""
    if isinstance(value, pd.DataFrame):
        result = value.copy(deep=True)
        for row in range(result.shape[0]):
            for column in range(result.shape[1]):
                if result.dtypes.iloc[column] == object:
                    result.iat[row, column] = _copy_snapshot(result.iat[row, column])
        return result
    if isinstance(value, pd.Series):
        result = value.copy(deep=True)
        if result.dtype == object:
            for index in range(len(result)):
                result.iat[index] = _copy_snapshot(result.iat[index])
        return result
    if isinstance(value, Mapping):
        return {copy.deepcopy(key): _copy_snapshot(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_copy_snapshot(item) for item in value]
    if isinstance(value, tuple):
        return tuple(_copy_snapshot(item) for item in value)
    if isinstance(value, set):
        return {_copy_snapshot(item) for item in value}
    if isinstance(value, np.ndarray):
        if value.dtype == object:
            result = value.copy()
            for index in np.ndindex(result.shape):
                result[index] = _copy_snapshot(result[index])
            return result
        return value.copy()
    if is_dataclass(value) and not isinstance(value, type):
        clone = copy.copy(value)
        for field in fields(value):
            try:
                setattr(clone, field.name, _copy_snapshot(getattr(value, field.name)))
            except (AttributeError, TypeError):
                # Frozen dataclasses are handled by deepcopy, which already
                # isolates ordinary fields; CarWise's similarity result is mutable.
                return copy.deepcopy(value)
        return clone
    return copy.deepcopy(value)


def _positive_finite(value: Any, label: str) -> float:
    if isinstance(value, (bool, np.bool_)):
        raise ValueError(f"{label} must be a finite positive EUR amount")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{label} must be a finite positive EUR amount") from exc
    if not math.isfinite(number) or number <= 0:
        raise ValueError(f"{label} must be a finite positive EUR amount")
    return number


class NegotiationSessionManager:
    """Coordinate negotiation without rerunning the Modules 1–5 analysis snapshot."""

    def __init__(
        self,
        negotiation_service: NegotiationIntelligenceService | None = None,
        explanation_service: NegotiationExplanationService | None = None,
    ) -> None:
        self.negotiation_service = negotiation_service or NegotiationIntelligenceService()
        self.explanation_service = explanation_service or NegotiationExplanationService()
        self._sessions: dict[str, dict[str, Any]] = {}

    def create_session(
        self,
        analysis: Mapping[str, Any],
        *,
        vehicle_features: Mapping[str, Any],
        seller_asking_price_eur: Any,
        buyer_constraints: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Start a session from a complete CarWiseService result and its original ask."""
        if not isinstance(analysis, Mapping):
            raise TypeError("analysis must be a mapping returned by CarWiseService.evaluate_vehicle")
        if not isinstance(vehicle_features, Mapping):
            raise TypeError("vehicle_features must be a feature mapping")
        required = {"regression_result", "comparative_result", "market_patterns_result", "deal_intelligence_result", "seller_asking_price_eur"}
        missing = required - set(analysis)
        if missing:
            raise ValueError(f"analysis is missing CarWise result fields: {sorted(missing)}")
        for key in required - {"seller_asking_price_eur"}:
            if not isinstance(analysis.get(key), Mapping):
                raise ValueError(f"analysis field {key} must be a mapping")
        asking = _positive_finite(seller_asking_price_eur, "seller_asking_price_eur")
        analysis_ask = _positive_finite(analysis.get("seller_asking_price_eur"), "analysis seller_asking_price_eur")
        if not math.isclose(asking, analysis_ask, rel_tol=0.0, abs_tol=0.01):
            raise ValueError("seller asking price differs from the analysis; create a fresh CarWise analysis")
        if buyer_constraints is not None and not isinstance(buyer_constraints, Mapping):
            raise TypeError("buyer_constraints must be a mapping")
        constraints = self._validated_constraints(buyer_constraints or {})
        snapshot = _copy_snapshot(analysis)
        features = _copy_snapshot(vehicle_features)
        report = self.negotiation_service.build_report(
            _copy_snapshot(snapshot), vehicle_features=_copy_snapshot(features), buyer_constraints=_copy_snapshot(constraints),
        )
        explanation = self.explanation_service.explain(
            _copy_snapshot(report), buyer_constraints=_copy_snapshot(constraints),
        )
        session_id = str(uuid.uuid4())
        state = {
            "session_id": session_id,
            "status": "active",
            "original_analysis": snapshot,
            "original_vehicle_features": features,
            "original_seller_asking_price_eur": asking,
            "buyer_constraints": constraints,
            "negotiation_report": report,
            "latest_offer_evaluation": None,
            "latest_explanation": explanation,
            "offer_history": [],
        }
        self._sessions[session_id] = state
        return _copy_snapshot(state)

    def get_session(self, session_id: str) -> dict[str, Any]:
        """Return the complete session state as a defensive copy."""
        return _copy_snapshot(self._get(session_id))

    def update_buyer_constraints(self, session_id: str, updates: Mapping[str, Any]) -> dict[str, Any]:
        """Apply partial buyer constraints and refresh Module 5 outputs only."""
        state = self._active(session_id)
        if not isinstance(updates, Mapping):
            raise TypeError("updates must be a mapping")
        merged = dict(state["buyer_constraints"])
        merged.update(_copy_snapshot(dict(updates)))
        validated = self._validated_constraints(merged)
        report = self.negotiation_service.build_report(
            _copy_snapshot(state["original_analysis"]),
            vehicle_features=_copy_snapshot(state["original_vehicle_features"]),
            buyer_constraints=_copy_snapshot(validated),
        )
        latest_event = self._latest_event(state)
        latest = latest_event["evaluation"] if latest_event is not None else None
        if latest_event is not None and latest is not None:
            latest = self.negotiation_service.evaluate_offer(
                latest_event["offer_eur"], analysis=_copy_snapshot(report), buyer_constraints=_copy_snapshot(validated),
                offer_kind=latest_event["offer_kind"],
                previous_buyer_offer_eur=self._prior_amount(state, {"buyer_initial_offer", "buyer_revised_offer"}, before_sequence=latest_event["sequence"]),
                previous_seller_counteroffer_eur=self._prior_amount(state, {"seller_counteroffer"}, before_sequence=latest_event["sequence"]),
            )
            report["counteroffer_evaluation"] = _copy_snapshot(latest)
        explanation = self.explanation_service.explain(
            _copy_snapshot(report), buyer_constraints=_copy_snapshot(validated),
            offer_evaluation=_copy_snapshot(latest),
        )
        state.update(buyer_constraints=validated, negotiation_report=report, latest_offer_evaluation=latest, latest_explanation=explanation)
        return _copy_snapshot(state)

    def submit_offer(self, session_id: str, offer_eur: Any, offer_kind: OfferKind) -> dict[str, Any]:
        """Evaluate and record one explicitly typed offer using saved evidence."""
        state = self._active(session_id)
        if not isinstance(offer_kind, str) or offer_kind not in _OFFER_KINDS:
            raise ValueError("offer_kind must be buyer_initial_offer, seller_counteroffer, or buyer_revised_offer")
        amount = _positive_finite(offer_eur, "offer_eur")
        previous_buyer = self._prior_amount(state, {"buyer_initial_offer", "buyer_revised_offer"})
        previous_seller = self._prior_amount(state, {"seller_counteroffer"})
        evaluation = self.negotiation_service.evaluate_offer(
            amount, analysis=_copy_snapshot(state["negotiation_report"]),
            buyer_constraints=_copy_snapshot(state["buyer_constraints"]),
            offer_kind=offer_kind, previous_buyer_offer_eur=previous_buyer,
            previous_seller_counteroffer_eur=previous_seller,
        )
        explanation = self.explanation_service.explain(
            _copy_snapshot(state["negotiation_report"]),
            buyer_constraints=_copy_snapshot(state["buyer_constraints"]), offer_evaluation=_copy_snapshot(evaluation),
        )
        sequence = len(state["offer_history"]) + 1
        event = {
            "event_id": str(uuid.uuid4()), "sequence": sequence, "offer_eur": amount,
            "offer_kind": offer_kind, "evaluation": evaluation,
            "movement": _copy_snapshot(evaluation.get("movement", {})),
            "buyer_constraints": _copy_snapshot(state["buyer_constraints"]),
            "explanation": explanation,
        }
        report = _copy_snapshot(state["negotiation_report"])
        report["counteroffer_evaluation"] = _copy_snapshot(evaluation)
        history = [*_copy_snapshot(state["offer_history"]), event]
        state.update(offer_history=history, negotiation_report=report,
                     latest_offer_evaluation=evaluation, latest_explanation=explanation)
        return _copy_snapshot(state)

    def close_session(self, session_id: str) -> dict[str, Any]:
        """Close an active session; closed sessions cannot be updated or offered into."""
        state = self._get(session_id)
        state["status"] = "closed"
        return _copy_snapshot(state)

    def reset_session(self, session_id: str, *, confirmed: bool = False) -> dict[str, Any]:
        """Delete one session and its events after explicit caller confirmation."""
        if confirmed is not True:
            raise ValueError("confirmed=True is required to reset a negotiation session")
        self._get(session_id)
        del self._sessions[session_id]
        return {"session_id": session_id, "status": "reset", "offer_history": []}

    def _get(self, session_id: str) -> dict[str, Any]:
        try:
            return self._sessions[session_id]
        except KeyError as exc:
            raise KeyError(f"unknown negotiation session: {session_id}") from exc

    def _active(self, session_id: str) -> dict[str, Any]:
        state = self._get(session_id)
        if state["status"] != "active":
            raise ValueError("session is closed")
        return state

    @staticmethod
    def _validated_constraints(values: Mapping[str, Any]) -> dict[str, Any]:
        result = _copy_snapshot(dict(values))
        for key in _NUMERIC_CONSTRAINTS:
            value = result.get(key)
            if value is not None:
                result[key] = _positive_finite(value, key)
        return result

    @staticmethod
    def _prior_amount(
        state: Mapping[str, Any], kinds: set[str], before_sequence: int | None = None,
    ) -> float | None:
        for event in reversed(state["offer_history"]):
            if before_sequence is not None and event["sequence"] >= before_sequence:
                continue
            if event["offer_kind"] in kinds:
                return event["offer_eur"]
        return None

    @classmethod
    def _latest_event(cls, state: Mapping[str, Any]) -> dict[str, Any] | None:
        if not state["offer_history"]:
            return None
        return state["offer_history"][-1]
