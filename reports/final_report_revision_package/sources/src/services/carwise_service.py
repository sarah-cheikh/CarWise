"""Service layer joining CarWise price and comparable-listing analysis."""

from __future__ import annotations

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
PRICE_INPUT_KEYS = {"price_eur", "asking_price_eur", "seller_asking_price_eur"}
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
        comparative_result = self.find_comparables(features, k=k, exclude_group_id=exclude_group_id)
        depreciation_result = self.forecast_depreciation(
            features, regression_result["point_prediction_eur"], depreciation_assumptions
        )
        market_patterns_result = self.get_market_patterns(vehicle)
        deal_intelligence_result = self.assess_deal(
            seller_asking_price_eur, regression_result, comparative_result,
            market_patterns_result, depreciation_result,
        )
        return {
            "regression_result": regression_result,
            "comparative_result": comparative_result,
            "market_patterns_result": market_patterns_result,
            "depreciation_result": depreciation_result,
            "deal_intelligence_result": deal_intelligence_result,
            "seller_asking_price_eur": seller_asking_price_eur,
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
                    "price_stats": None, "price_estimate_eligible": False, "evidence": {},
                    "reasons": ("module3_query_failed",)}
        return {"similarity_result": result, "status": result.status, "status_code": result.status_code,
                "verified_neighbors": result.verified_neighbors, "exploratory_neighbors": result.exploratory_neighbors,
                "price_stats": result.price_stats, "price_estimate_eligible": result.price_estimate_eligible,
                "evidence": result.evidence, "reasons": result.reasons}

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
            return self.market_patterns_service.retrieve_patterns(vehicle)
        except Exception as exc:
            LOGGER.exception("Module 2 market-pattern retrieval failed")
            return {"status": "error", "global_price_patterns": [], "global_non_price_patterns": [],
                    "within_brand_price_patterns": [], "within_brand_non_price_patterns": [],
                    "canonical_brand": None, "matched_attributes": [], "omitted_attributes": [], "error": str(exc)}

    def assess_deal(self, asking_price: float | None, regression_result: Mapping[str, Any],
                    comparative_result: Mapping[str, Any], market_patterns_result: Mapping[str, Any],
                    depreciation_result: Mapping[str, Any]) -> dict[str, Any]:
        """Combine completed evidence into Module 5 without altering its decision rules."""
        try:
            return self.deal_intelligence_service.evaluate_deal(
                seller_asking_price_eur=asking_price, regression_result=regression_result,
                comparative_result=comparative_result, market_patterns_result=market_patterns_result,
                depreciation_result=depreciation_result,
            )
        except Exception as exc:
            LOGGER.exception("Module 5 deal evaluation failed")
            return {"status": "insufficient_evidence", "current_deal_assessment": {"status": "insufficient_evidence"},
                    "future_ownership_outlook": depreciation_result, "seller_asking_price_eur": None,
                    "model_comparison": None, "comparable_comparison": None, "market_patterns_context": None,
                    "decision_basis": [], "reasons": ["module5_evaluation_error"], "error": str(exc)}
