"""Service layer joining CarWise price and comparable-listing analysis."""

from __future__ import annotations

import copy
import logging
from pathlib import Path
from typing import Any, Mapping

import joblib
import numpy as np
import pandas as pd

from src.similarity.finder import (
    MAX_VALID_POWER_HP,
    MIN_VALID_POWER_HP,
    SimilarListingFinder,
)
from src.services.market_patterns_service import MarketPatternsService
from src.services.deal_intelligence_service import DealIntelligenceService
from src.services.depreciation_forecasting_service import DepreciationForecastingService


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MODEL_PATH = PROJECT_ROOT / "models" / "hgbr_primary.joblib"
DEFAULT_POOL_PATH = PROJECT_ROOT / "data" / "processed" / "similarity_pool.parquet"
PRICE_INPUT_KEYS = {
    "price_eur", "asking_price_eur", "seller_asking_price_eur", "asking_price", "currency",
}
PRICE_PROVENANCE_UNVERIFIED = "price_currency_market_provenance_unverified"
LOGGER = logging.getLogger(__name__)


class CarWiseService:
    """Load Module 1 and Module 3 assets once and evaluate one vehicle at a time."""

    def __init__(
        self,
        model_path: str | Path = DEFAULT_MODEL_PATH,
        pool_path: str | Path = DEFAULT_POOL_PATH,
        market_patterns_service: MarketPatternsService | None = None,
        model_bundle: Mapping[str, Any] | None = None,
    ) -> None:
        self.model_path = Path(model_path)
        self.pool_path = Path(pool_path)
        self.deal_intelligence_service = DealIntelligenceService()
        self.bundle = dict(model_bundle) if model_bundle is not None else joblib.load(self.model_path)
        required_keys = {"feature_builder", "model", "conformal", "smearing_factor"}
        missing = required_keys - set(self.bundle)
        if missing:
            raise ValueError(f"Module 1 artifact is missing keys: {sorted(missing)}")

        pool = pd.read_parquet(self.pool_path)
        self.finder = SimilarListingFinder(pool)
        self.depreciation_forecasting_service = DepreciationForecastingService(
            model_bundle=self.bundle,
            reference_frame=pool,
        )
        self._market_patterns_error: Exception | None = None
        if market_patterns_service is not None:
            self.market_patterns_service = market_patterns_service
        else:
            try:
                self.market_patterns_service = MarketPatternsService()
            except Exception as exc:
                # Keep the established Modules 1 and 3 service available if saved
                # Module 2 files are unavailable or malformed.
                LOGGER.exception("Module 2 market-pattern service failed to initialize")
                self.market_patterns_service = None
                self._market_patterns_error = exc

    @staticmethod
    def _feature_only_vehicle(vehicle: Mapping[str, Any]) -> dict[str, Any]:
        """Copy the vehicle input, remove target-price fields, and align power validity."""
        features = {key: value for key, value in dict(vehicle).items() if key not in PRICE_INPUT_KEYS}
        if "power_hp" in features:
            hp = pd.to_numeric(pd.Series([features["power_hp"]]), errors="coerce").iloc[0]
            if pd.isna(hp) or not MIN_VALID_POWER_HP < float(hp) < MAX_VALID_POWER_HP:
                features["power_hp"] = None
            else:
                features["power_hp"] = float(hp)
        return features

    def evaluate_vehicle(
        self,
        vehicle: Mapping[str, Any],
        *,
        seller_asking_price_eur: float | None = None,
        exclude_group_id: Any = None,
        k: int = 20,
        depreciation_assumptions: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Return independent Module 1 and Module 3 results for one vehicle.

        The seller's asking price is retained only as separate context in the
        returned mapping. It is never passed to either analytical module.
        """
        if not isinstance(vehicle, Mapping):
            raise TypeError("vehicle must be a mapping of feature names to values")
        features = self._feature_only_vehicle(vehicle)
        regression_result = self.estimate_price(features)
        regression_result["price_comparison_eligible"] = False
        regression_result["price_comparison_reasons"] = (PRICE_PROVENANCE_UNVERIFIED,)
        comparative_result = self.find_comparables(features, k=k, exclude_group_id=exclude_group_id)
        depreciation_result = self.forecast_depreciation(
            features, regression_result["point_prediction_eur"], depreciation_assumptions
        )
        market_patterns_result = self.get_market_patterns(vehicle)
        if seller_asking_price_eur is None:
            deal_intelligence_result = self._missing_ask_deal_result(depreciation_result)
        else:
            deal_intelligence_result = self.assess_deal(
                seller_asking_price_eur, regression_result, comparative_result,
                market_patterns_result, depreciation_result,
            )
        price_evidence_eligibility = {
            "status": "insufficient",
            "module1": False,
            "module3": False,
            "reasons": (PRICE_PROVENANCE_UNVERIFIED,),
        }
        deal_intelligence_result["price_evidence_eligibility"] = copy.deepcopy(price_evidence_eligibility)
        deal_intelligence_result["price_evidence_status"] = "insufficient"
        return {
            "regression_result": regression_result,
            "comparative_result": comparative_result,
            "market_patterns_result": market_patterns_result,
            "depreciation_result": depreciation_result,
            "deal_intelligence_result": deal_intelligence_result,
            "seller_asking_price_eur": seller_asking_price_eur,
            "price_evidence_eligibility": price_evidence_eligibility,
        }

    @staticmethod
    def _missing_ask_deal_result(depreciation_result: Mapping[str, Any]) -> dict[str, Any]:
        reason = "seller_asking_price_missing_or_invalid"
        return {
            "status": "insufficient_evidence",
            "current_deal_assessment": {
                "status": "insufficient_evidence",
                "decision_basis": [],
                "reasons": [reason],
                "price_evidence_status": "insufficient",
            },
            "future_ownership_outlook": dict(depreciation_result),
        }

    def estimate_price(self, vehicle: Mapping[str, Any]) -> dict[str, Any]:
        """Run the established Module 1 model and conformal interval only."""
        return self.estimate_price_from_bundle(vehicle, self.bundle)

    @classmethod
    def estimate_price_from_bundle(cls, vehicle: Mapping[str, Any], bundle: Mapping[str, Any]) -> dict[str, Any]:
        """Predict from the saved Module 1 artifact without loading other modules."""
        features = cls._feature_only_vehicle(vehicle)
        X = bundle["feature_builder"].transform_user_input(features)
        pred_log = np.asarray(bundle["model"].predict(X), dtype=float).reshape(-1)
        if pred_log.size != 1:
            raise ValueError("Module 1 must return exactly one prediction for one vehicle")
        _, _, lo_eur, hi_eur = bundle["conformal"].predict_intervals(pred_log)
        return {
            "point_prediction_eur": float(np.exp(pred_log[0])),
            "point_prediction_kind": "conditional_median",
            "prediction_interval_90_eur": {
                "lower": float(np.asarray(lo_eur).reshape(-1)[0]),
                "upper": float(np.asarray(hi_eur).reshape(-1)[0]),
            },
            "price_comparison_eligible": False,
            "price_comparison_reasons": (PRICE_PROVENANCE_UNVERIFIED,),
        }

    def find_comparables(self, vehicle: Mapping[str, Any], *, k: int = 20, exclude_group_id: Any = None) -> dict[str, Any]:
        """Run Module 3 retrieval independently, preserving eligibility checks."""
        features = self._feature_only_vehicle(vehicle)
        try:
            result = self.finder.query(features, k=k, exclude_group_id=exclude_group_id)
        except Exception as exc:
            LOGGER.exception("Module 3 similarity query failed")
            return {"similarity_result": None, "status_code": "error", "status": f"Module 3 comparison failed: {exc}",
                    "verified_neighbors": pd.DataFrame(), "exploratory_neighbors": pd.DataFrame(),
                    "price_stats": None, "price_estimate_eligible": False,
                    "price_evidence": {"status": "insufficient", "eligible": False,
                                       "reasons": (PRICE_PROVENANCE_UNVERIFIED,)}, "evidence": {},
                    "reasons": ("module3_query_failed",)}
        # Keep M3's non-price retrieval output, but suppress its cross-list
        # prices until the source provides independently verified currency and
        # market provenance. Country alone is not proof of currency.
        safe_result = copy.copy(result)
        redacted_verified = self._redact_listing_prices(result.verified_neighbors)
        safe_result.neighbors = redacted_verified
        # SimilarityResult exposes verified_neighbors as a read-only alias of
        # neighbors. Accept compatible result doubles that store it separately.
        if not hasattr(type(result), "verified_neighbors"):
            safe_result.verified_neighbors = redacted_verified
        safe_result.exploratory_neighbors = self._redact_listing_prices(result.exploratory_neighbors)
        safe_result.price_stats = None
        safe_result.price_estimate_eligible = False
        safe_evidence = dict(result.evidence or {})
        safe_evidence["price_evidence_status"] = "insufficient"
        safe_evidence["price_evidence_reasons"] = (PRICE_PROVENANCE_UNVERIFIED,)
        safe_result.evidence = safe_evidence
        price_evidence = {
            "status": "insufficient",
            "eligible": False,
            "reasons": (PRICE_PROVENANCE_UNVERIFIED,),
        }
        return {"similarity_result": safe_result, "status": result.status, "status_code": result.status_code,
                "verified_neighbors": safe_result.verified_neighbors, "exploratory_neighbors": safe_result.exploratory_neighbors,
                "price_stats": None, "price_estimate_eligible": False,
                "price_evidence": price_evidence, "evidence": safe_evidence, "reasons": result.reasons}

    @staticmethod
    def _redact_listing_prices(frame: pd.DataFrame) -> pd.DataFrame:
        safe = frame.copy(deep=True) if isinstance(frame, pd.DataFrame) else pd.DataFrame()
        if "price_eur" in safe.columns:
            safe["price_eur"] = np.nan
        return safe

    def forecast_depreciation(self, vehicle: Mapping[str, Any], current_price: float,
                              assumptions: Mapping[str, Any] | None = None) -> dict[str, Any]:
        """Run the established conditional, cross-sectional Module 4 scenarios."""
        features = self._feature_only_vehicle(vehicle)
        try:
            return self.depreciation_forecasting_service.forecast(
                features, current_estimated_price_eur=current_price, **dict(assumptions or {})
            )
        except Exception as exc:
            LOGGER.exception("Module 4 depreciation projection failed")
            return {"status": "unavailable", "methodology": "cross_sectional_conditional_projection",
                    "current_estimated_advertised_price_eur": current_price,
                    "assumptions": dict(assumptions or {}) if isinstance(assumptions, Mapping) else {},
                    "forecasts": [], "uncertainty": None,
                    "limitations": ["Depreciation projection was unavailable for this input."], "error": str(exc)}

    def get_market_patterns(self, vehicle: Mapping[str, Any]) -> dict[str, Any]:
        """Retrieve observed listing associations for Module 2."""
        try:
            if self.market_patterns_service is None:
                raise RuntimeError(f"MarketPatternsService initialization failed: {self._market_patterns_error}")
            features = {key: value for key, value in dict(vehicle).items() if key not in PRICE_INPUT_KEYS}
            return self.market_patterns_service.retrieve_patterns(features)
        except Exception as exc:
            LOGGER.exception("Module 2 market-pattern retrieval failed")
            return {"status": "error", "global_price_patterns": [], "global_non_price_patterns": [],
                    "within_brand_price_patterns": [], "within_brand_non_price_patterns": [],
                    "canonical_brand": None, "matched_attributes": [], "omitted_attributes": [], "error": str(exc)}

    def assess_deal(self, asking_price: float | None, regression_result: Mapping[str, Any],
                    comparative_result: Mapping[str, Any], market_patterns_result: Mapping[str, Any],
                    depreciation_result: Mapping[str, Any]) -> dict[str, Any]:
        """Combine completed evidence into Module 5 without altering its decision rules."""
        # M5 can only compare a seller ask with upstream prices whose unit and
        # market provenance is explicitly verified. Current artifacts have no
        # such provenance, so do not pass unsupported price references through.
        safe_regression = dict(regression_result) if isinstance(regression_result, Mapping) else {}
        if safe_regression.get("price_comparison_eligible") is not True:
            safe_regression = {}
        safe_comparative = dict(comparative_result) if isinstance(comparative_result, Mapping) else {}
        if safe_comparative.get("price_estimate_eligible") is not True:
            safe_comparative["price_estimate_eligible"] = False
            safe_comparative["price_stats"] = None
        try:
            result = self.deal_intelligence_service.evaluate_deal(
                seller_asking_price_eur=asking_price, regression_result=safe_regression,
                comparative_result=safe_comparative, market_patterns_result=market_patterns_result,
                depreciation_result=depreciation_result,
            )
            assessment = result.get("current_deal_assessment")
            if isinstance(assessment, dict):
                reasons = list(assessment.get("reasons", ()))
                if PRICE_PROVENANCE_UNVERIFIED not in reasons:
                    reasons.append(PRICE_PROVENANCE_UNVERIFIED)
                assessment["reasons"] = reasons
                assessment["price_evidence_status"] = "insufficient"
            result["price_evidence_status"] = "insufficient"
            result["price_evidence_eligibility"] = {
                "status": "insufficient", "module1": False, "module3": False,
                "reasons": (PRICE_PROVENANCE_UNVERIFIED,),
            }
            return result
        except Exception as exc:
            LOGGER.exception("Module 5 deal evaluation failed")
            return {"status": "insufficient_evidence", "current_deal_assessment": {"status": "insufficient_evidence"},
                    "future_ownership_outlook": depreciation_result, "seller_asking_price_eur": None,
                    "model_comparison": None, "comparable_comparison": None, "market_patterns_context": None,
                    "decision_basis": [], "reasons": ["module5_evaluation_error"], "error": str(exc)}
