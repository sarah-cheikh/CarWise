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
    ) -> None:
        self.model_path = Path(model_path)
        self.pool_path = Path(pool_path)
        self.deal_intelligence_service = DealIntelligenceService()
        self.bundle = joblib.load(self.model_path)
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
        feature_vehicle = self._feature_only_vehicle(vehicle)

        feature_builder = self.bundle["feature_builder"]
        model = self.bundle["model"]
        conformal = self.bundle["conformal"]

        X = feature_builder.transform_user_input(feature_vehicle)
        pred_log = np.asarray(model.predict(X), dtype=float).reshape(-1)
        if pred_log.size != 1:
            raise ValueError("Module 1 must return exactly one prediction for one vehicle")
        _, _, lo_eur, hi_eur = conformal.predict_intervals(pred_log)

        regression_result = {
            "point_prediction_eur": float(np.exp(pred_log[0])),
            "point_prediction_kind": "conditional_median",
            "prediction_interval_90_eur": {
                "lower": float(np.asarray(lo_eur).reshape(-1)[0]),
                "upper": float(np.asarray(hi_eur).reshape(-1)[0]),
            },
        }

        try:
            similarity_result = self.finder.query(
                feature_vehicle,
                k=k,
                exclude_group_id=exclude_group_id,
            )
        except Exception as exc:
            LOGGER.exception("Module 3 similarity query failed")
            comparative_result = {
                "similarity_result": None,
                "status_code": "error",
                "status": f"Module 3 comparison failed: {exc}",
                "verified_neighbors": pd.DataFrame(),
                "exploratory_neighbors": pd.DataFrame(),
                "price_stats": None,
                "price_estimate_eligible": False,
                "evidence": {},
                "reasons": ("module3_query_failed",),
            }
        else:
            comparative_result = {
                "similarity_result": similarity_result,
                "status": similarity_result.status,
                "status_code": similarity_result.status_code,
                "verified_neighbors": similarity_result.verified_neighbors,
                "exploratory_neighbors": similarity_result.exploratory_neighbors,
                "price_stats": similarity_result.price_stats,
                "price_estimate_eligible": similarity_result.price_estimate_eligible,
                "evidence": similarity_result.evidence,
                "reasons": similarity_result.reasons,
            }

        try:
            assumptions = dict(depreciation_assumptions or {})
            depreciation_result = self.depreciation_forecasting_service.forecast(
                feature_vehicle,
                current_estimated_price_eur=regression_result["point_prediction_eur"],
                **assumptions,
            )
        except Exception as exc:
            LOGGER.exception("Module 4 depreciation projection failed")
            depreciation_result = {
                "status": "unavailable",
                "methodology": "cross_sectional_conditional_projection",
                "current_estimated_advertised_price_eur": regression_result["point_prediction_eur"],
                "assumptions": dict(depreciation_assumptions or {}) if isinstance(depreciation_assumptions, Mapping) else {},
                "forecasts": [],
                "uncertainty": None,
                "limitations": ["Depreciation projection was unavailable for this input."],
                "error": str(exc),
            }

        try:
            if self.market_patterns_service is None:
                raise RuntimeError(f"MarketPatternsService initialization failed: {self._market_patterns_error}")
            market_patterns_result = self.market_patterns_service.retrieve_patterns(vehicle)
        except Exception as exc:
            LOGGER.exception("Module 2 market-pattern retrieval failed")
            market_patterns_result = {
                "status": "error",
                "global_price_patterns": [],
                "global_non_price_patterns": [],
                "within_brand_price_patterns": [],
                "within_brand_non_price_patterns": [],
                "canonical_brand": None,
                "matched_attributes": [],
                "omitted_attributes": [],
                "error": str(exc),
            }

        try:
            deal_intelligence_result = self.deal_intelligence_service.evaluate_deal(
                seller_asking_price_eur=seller_asking_price_eur,
                regression_result=regression_result,
                comparative_result=comparative_result,
                market_patterns_result=market_patterns_result,
                depreciation_result=depreciation_result,
            )
        except Exception as exc:
            LOGGER.exception("Module 5 deal evaluation failed")
            deal_intelligence_result = {
                "status": "insufficient_evidence",
                "current_deal_assessment": {"status": "insufficient_evidence"},
                "future_ownership_outlook": depreciation_result,
                "seller_asking_price_eur": None,
                "model_comparison": None,
                "comparable_comparison": None,
                "market_patterns_context": None,
                "decision_basis": [],
                "reasons": ["module5_evaluation_error"],
                "error": str(exc),
            }

        return {
            "regression_result": regression_result,
            "comparative_result": comparative_result,
            "market_patterns_result": market_patterns_result,
            "depreciation_result": depreciation_result,
            "deal_intelligence_result": deal_intelligence_result,
            "seller_asking_price_eur": seller_asking_price_eur,
        }
