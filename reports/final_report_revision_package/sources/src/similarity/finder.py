"""Compatibility-first retrieval of advertised vehicle listings.

Comparisons matched on recorded attributes require complete query and candidate
power, fuel, transmission, and body data. Compatible candidates with unknown
fields remain separate exploratory listings and never enter the comparable-
price estimate. Recorded values are not a guarantee of mechanical identity.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from src.data.clean_and_normalize import clean_and_normalize


NUMERIC_FEATURES = ("vehicle_age", "mileage_km", "power_hp")
TECHNICAL_CATEGORICALS = ("fuel_std", "transmission_std", "body_type_std")
TECHNICAL_FEATURES = ("power_hp", *TECHNICAL_CATEGORICALS)
CATEGORICAL_FEATURES = (*TECHNICAL_CATEGORICALS, "seller_country")
ALL_FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES
POWER_REFERENCE_COLUMNS = ("make_clean", "model_clean", "fuel_std", "reg_year")
MIN_VALID_POWER_HP = 10.0
MAX_VALID_POWER_HP = 1000.0
GENERIC_FAMILY_LABELS = frozenset({"andere", "other"})
MIN_VERIFIED_LIMITED = 3
MIN_VERIFIED_PRICE = 5

# Development-only calibration: 90th percentile of relative price IQR over
# 129 verified query sets from the inspected seed-4217 development split.
# It is an initial product guardrail, not a statistically optimal cutoff.
DEFAULT_MAX_RELATIVE_PRICE_IQR = 0.2300707934983913

WEIGHT_STRATEGIES = {
    "uniform": {f: 1.0 for f in ALL_FEATURES},
    "domain": {
        "vehicle_age": 3.0, "mileage_km": 2.0, "power_hp": 1.5,
        "fuel_std": 1.5, "transmission_std": 1.0,
        "body_type_std": 0.5, "seller_country": 0.5,
    },
    "numeric_only": {
        "vehicle_age": 3.0, "mileage_km": 2.0, "power_hp": 1.5,
        "fuel_std": 0.0, "transmission_std": 0.0,
        "body_type_std": 0.0, "seller_country": 0.0,
    },
}

POOL_COLUMNS = [
    "id", "normalized_listing_group_id", "make_clean", "model_clean", "version",
    "reg_year", "vehicle_age", "mileage_km", "power_hp", "fuel_std",
    "transmission_std", "body_type_std", "seller_country", "source_site", "price_eur",
]


@dataclass
class SimilarityResult:
    """Rows matched on recorded attributes are in ``neighbors``; uncertain rows are separate."""

    neighbors: pd.DataFrame
    n_candidates: int
    tier: str
    strategy: str
    price_stats: dict | None = None
    mean_distance: float = float("nan")
    relaxation_level: str = "strict verified"
    status: str = "insufficient evidence"
    evidence: dict = field(default_factory=dict)
    exploratory_neighbors: pd.DataFrame = field(default_factory=pd.DataFrame)
    n_exploratory_candidates: int = 0
    price_estimate_eligible: bool = False
    status_code: str = "insufficient"
    reasons: tuple[str, ...] = ()

    @property
    def verified_neighbors(self) -> pd.DataFrame:
        """Alias that makes the verified/exploratory distinction explicit."""
        return self.neighbors


class SimilarListingFinder:
    """Indexed retrieval with recorded-attribute matches and exploratory rows."""

    def __init__(
        self,
        pool: pd.DataFrame,
        min_candidates: int = 100,
        max_relative_price_iqr: float = DEFAULT_MAX_RELATIVE_PRICE_IQR,
    ):
        # Retain the old argument for call compatibility; broad fallback tiers
        # are intentionally not used.
        del min_candidates
        if not 0 < max_relative_price_iqr < 10:
            raise ValueError("max_relative_price_iqr must be between 0 and 10")
        self.max_relative_price_iqr = float(max_relative_price_iqr)
        required = {"make_clean", "model_clean", *NUMERIC_FEATURES, *TECHNICAL_CATEGORICALS}
        missing = sorted(required - set(pool.columns))
        if missing:
            raise ValueError(f"Similarity pool is missing required columns: {missing}")
        self.pool = pool.reset_index(drop=True)
        if "id" in self.pool.columns:
            self._tiebreak = pd.factorize(self.pool["id"], sort=True)[0].astype(np.int32)
        else:
            self._tiebreak = np.arange(len(self.pool), dtype=np.int32)
        self._num = {
            c: pd.to_numeric(self.pool[c], errors="coerce").to_numpy(dtype=np.float32)
            for c in NUMERIC_FEATURES
        }
        self._range = {}
        for col, arr in self._num.items():
            valid = np.isfinite(arr)
            if col == "power_hp":
                valid &= (arr > MIN_VALID_POWER_HP) & (arr < MAX_VALID_POWER_HP)
            finite = arr[valid]
            spread = float(np.percentile(finite, 99) - np.percentile(finite, 1)) if len(finite) else 1.0
            self._range[col] = max(spread, 1e-6)

        self._cat_levels: dict[str, dict[str, int]] = {}
        self._cat: dict[str, np.ndarray] = {}
        for col in CATEGORICAL_FEATURES:
            values = self.pool[col].astype("string") if col in self.pool else pd.Series(pd.NA, index=self.pool.index, dtype="string")
            if col in TECHNICAL_CATEGORICALS:
                values = values.mask(values.str.lower().eq("other"))
            levels = pd.Index(values.dropna().unique())
            self._cat_levels[col] = {str(v): i for i, v in enumerate(levels)}
            # Current CarWise categories fit safely in signed 16-bit codes.
            # Retain a wider representation if a future pool exceeds that.
            code_dtype = np.int16 if len(levels) <= np.iinfo(np.int16).max else np.int32
            self._cat[col] = values.map(
                lambda v, c=col: self._cat_levels[c].get(str(v), -1) if pd.notna(v) else -1
            ).to_numpy(dtype=code_dtype)

        make = self.pool["make_clean"].astype("string")
        model = self.pool["model_clean"].astype("string")
        keys = pd.DataFrame({"make": make, "model": model})
        self._idx_make_model = {
            key: np.asarray(indices, dtype=np.int32)
            for key, indices in keys.groupby(["make", "model"], sort=False).indices.items()
        }
        groups = self.pool.get("normalized_listing_group_id", pd.Series(pd.NA, index=self.pool.index)).to_numpy()
        if np.issubdtype(groups.dtype, np.integer):
            limits = np.iinfo(np.int32)
            if len(groups) == 0 or (groups.min() >= limits.min and groups.max() <= limits.max):
                groups = groups.astype(np.int32, copy=False)
        self._groups = groups
        self._power_hp = self._num["power_hp"]
        self._power_log_step = self._estimate_power_step()

    def _estimate_power_step(self) -> float:
        """Median adjacent log-power gap within make/model/fuel/year cohorts.

        This retains the prior algorithm. The returned single global value is
        data-composition-sensitive; it is not a per-family engine tolerance.
        """
        cols = [c for c in POWER_REFERENCE_COLUMNS if c in self.pool]
        frame = self.pool[cols + ["power_hp"]].copy()
        if "reg_year" not in frame:
            frame["reg_year"] = 0
        frame["power_hp"] = pd.to_numeric(frame["power_hp"], errors="coerce")
        frame = frame.dropna(subset=[c for c in cols if c != "reg_year"] + ["power_hp"])
        if "fuel_std" in frame:
            frame = frame[frame.fuel_std.astype("string").str.lower() != "other"]
        frame = frame[(frame.power_hp > MIN_VALID_POWER_HP) & (frame.power_hp < MAX_VALID_POWER_HP)]
        if frame.empty:
            return float(np.log1p(0.12))
        frame["_era"] = pd.to_numeric(frame["reg_year"], errors="coerce").fillna(0).astype(int) // 8
        gaps: list[np.ndarray] = []
        for _, values in frame.groupby(["make_clean", "model_clean", "fuel_std", "_era"], sort=False)["power_hp"]:
            levels = np.sort(values.unique())
            if len(levels) > 1:
                gap = np.diff(np.log(levels))
                gaps.append(gap[gap > 0])
        if not gaps:
            return float(np.log1p(0.12))
        return float(np.median(np.concatenate(gaps)))

    @staticmethod
    def _valid_power(value) -> bool:
        hp = pd.to_numeric(value, errors="coerce")
        return bool(pd.notna(hp) and MIN_VALID_POWER_HP < float(hp) < MAX_VALID_POWER_HP)

    @staticmethod
    def standardize_query(query) -> pd.Series:
        df = query.copy() if isinstance(query, pd.DataFrame) else pd.DataFrame([dict(query)])
        if len(df) != 1:
            raise ValueError("A similarity query must contain exactly one listing.")
        q = clean_and_normalize(df, compute_normalized_groups=False, add_flags=False).iloc[0]
        for col in TECHNICAL_CATEGORICALS:
            if str(q.get(col, "")).strip().lower() == "other":
                q[col] = pd.NA
        if not SimilarListingFinder._valid_power(q.get("power_hp")):
            q["power_hp"] = pd.NA
        return q

    def _model_candidates(self, q: pd.Series) -> tuple[np.ndarray, str]:
        make, model = q.get("make_clean"), q.get("model_clean")
        if pd.isna(make) or pd.isna(model):
            return np.empty(0, dtype=np.int32), "make+model unavailable"
        if str(make).strip().lower() in GENERIC_FAMILY_LABELS or str(model).strip().lower() in GENERIC_FAMILY_LABELS:
            return np.empty(0, dtype=np.int32), "generic make+model unavailable"
        return self._idx_make_model.get((str(make), str(model)), np.empty(0, dtype=np.int32)), "make+model"

    def _empty_neighbors(self) -> pd.DataFrame:
        empty = self.pool.iloc[0:0].copy()
        empty.insert(0, "distance", pd.Series(dtype=float))
        empty["feature_coverage"] = pd.Series(dtype=float)
        empty["technical_coverage"] = pd.Series(dtype=float)
        return empty

    def _eligible(self, idx: np.ndarray, q: pd.Series) -> tuple[np.ndarray, np.ndarray]:
        """Exclude known mismatches; mark only complete, matching rows verified."""
        compatible = np.ones(len(idx), dtype=bool)
        query_categories_complete = all(pd.notna(q.get(c)) for c in TECHNICAL_CATEGORICALS)
        category_matches = np.ones(len(idx), dtype=bool)
        for col in TECHNICAL_CATEGORICALS:
            qv = q.get(col)
            rowv = self._cat[col][idx]
            if pd.notna(qv):
                code = self._cat_levels[col].get(str(qv), -1)
                known = rowv >= 0
                compatible &= ~known | (rowv == code)
                category_matches &= known & (rowv == code)
            else:
                category_matches &= False

        qpower = q.get("power_hp")
        query_power_valid = self._valid_power(qpower)
        candidate_power_valid = (
            np.isfinite(self._power_hp[idx])
            & (self._power_hp[idx] > MIN_VALID_POWER_HP)
            & (self._power_hp[idx] < MAX_VALID_POWER_HP)
        )
        power_matches = np.zeros(len(idx), dtype=bool)
        if query_power_valid:
            log_delta = np.abs(np.log(self._power_hp[idx] / float(qpower)))
            power_matches = candidate_power_valid & (log_delta <= self._power_log_step)
            compatible &= ~candidate_power_valid | power_matches

        eligible = idx[compatible]
        verified_mask = (
            category_matches[compatible]
            & power_matches[compatible]
            & query_categories_complete
            & query_power_valid
        )
        return eligible, verified_mask

    def _distance(self, idx: np.ndarray, q: pd.Series, weights: dict[str, float]) -> tuple[np.ndarray, np.ndarray]:
        numerator = np.zeros(len(idx), dtype=np.float64)
        denominator = np.zeros(len(idx), dtype=np.float64)
        observed = np.zeros(len(idx), dtype=np.int16)
        for col in NUMERIC_FEATURES:
            weight = float(weights.get(col, 0.0))
            qv = pd.to_numeric(q.get(col), errors="coerce")
            if pd.isna(qv):
                continue
            vals = self._num[col][idx]
            valid = np.isfinite(vals)
            if col == "power_hp":
                valid &= (vals > MIN_VALID_POWER_HP) & (vals < MAX_VALID_POWER_HP)
            observed += valid
            if weight <= 0:
                continue
            delta = np.minimum(np.abs(vals - float(qv)) / self._range[col], 1.0)
            numerator += np.where(valid, weight * delta, 0.0)
            denominator += np.where(valid, weight, 0.0)
        for col in CATEGORICAL_FEATURES:
            weight = float(weights.get(col, 0.0))
            qv = q.get(col)
            if pd.isna(qv):
                continue
            code = self._cat_levels[col].get(str(qv), -1)
            if code < 0:
                continue
            vals = self._cat[col][idx]
            valid = vals >= 0
            observed += valid
            if weight <= 0:
                continue
            numerator += np.where(valid, weight * (vals != code), 0.0)
            denominator += np.where(valid, weight, 0.0)
        return np.where(denominator > 0, numerator / np.maximum(denominator, 1e-12), 1.0), observed

    def _rank_set(self, idx: np.ndarray, q: pd.Series, weights: dict[str, float], k: int, min_feature_coverage):
        if not len(idx):
            return self._empty_neighbors(), np.empty(0), np.empty(0), np.empty(0)
        distances, observed = self._distance(idx, q, weights)
        available_dims = sum(pd.notna(q.get(col)) for col in (*NUMERIC_FEATURES, *CATEGORICAL_FEATURES))
        coverage = (observed / max(available_dims, 1)).astype(np.float32)
        technical_coverage = np.zeros(len(idx), dtype=np.float32)
        for col in TECHNICAL_CATEGORICALS:
            technical_coverage += self._cat[col][idx] >= 0
        hp = self._power_hp[idx]
        technical_coverage += np.isfinite(hp) & (hp > MIN_VALID_POWER_HP) & (hp < MAX_VALID_POWER_HP)
        technical_coverage /= float(len(TECHNICAL_FEATURES))
        if min_feature_coverage is not None:
            mask = observed >= min_feature_coverage
            idx, distances, coverage, technical_coverage = idx[mask], distances[mask], coverage[mask], technical_coverage[mask]
        if not len(idx):
            return self._empty_neighbors(), idx, distances, coverage
        kk = min(int(k), len(idx))
        order = np.lexsort((self._tiebreak[idx], distances))[:kk]
        neighbors = self.pool.iloc[idx[order]].copy().reset_index(drop=True)
        neighbors.insert(0, "distance", distances[order])
        neighbors["feature_coverage"] = coverage[order]
        neighbors["technical_coverage"] = technical_coverage[order]
        return neighbors, idx, distances, coverage

    def query(
        self,
        listing,
        k: int = 20,
        strategy: str = "domain",
        weights=None,
        exclude_group_id=None,
        min_feature_coverage=None,
    ) -> SimilarityResult:
        if k < MIN_VERIFIED_PRICE:
            raise ValueError(f"k must be at least {MIN_VERIFIED_PRICE} so evidence status is not determined by the requested result size")
        if strategy not in WEIGHT_STRATEGIES and weights is None:
            raise ValueError(f"Unknown weighting strategy: {strategy}")
        if min_feature_coverage is not None and not 1 <= min_feature_coverage <= len(ALL_FEATURES):
            raise ValueError(f"min_feature_coverage must be between 1 and {len(ALL_FEATURES)}")
        effective_weights = weights if weights is not None else WEIGHT_STRATEGIES[strategy]
        q = self.standardize_query(listing)
        family_idx, tier = self._model_candidates(q)
        if exclude_group_id is not None and len(family_idx):
            family_idx = family_idx[self._groups[family_idx] != exclude_group_id]
        if not len(family_idx):
            empty = self._empty_neighbors()
            return SimilarityResult(
                neighbors=empty,
                n_candidates=0,
                tier=tier,
                strategy=strategy,
                price_stats=None,
                mean_distance=float("nan"),
                relaxation_level="no family candidates",
                status="insufficient evidence",
                evidence={"model_family_candidates": 0, "status_code": "insufficient",
                          "reasons": ("no_family_candidates",)},
                exploratory_neighbors=empty.copy(),
                n_exploratory_candidates=0,
                price_estimate_eligible=False,
                status_code="insufficient",
                reasons=("no_family_candidates",),
            )

        eligible, verified_mask = self._eligible(family_idx, q)
        verified_idx = eligible[verified_mask]
        exploratory_idx = eligible[~verified_mask]
        verified_nb, verified_rank_idx, verified_dist, verified_cov = self._rank_set(
            verified_idx, q, effective_weights, k, min_feature_coverage
        )
        exploratory_nb, exploratory_rank_idx, exploratory_dist, _ = self._rank_set(
            exploratory_idx, q, effective_weights, k, min_feature_coverage
        )
        # n_candidates remains the count used for confirmed ranking. Unknown
        # rows are visible only through exploratory_neighbors.
        n_verified_candidates = len(verified_rank_idx)
        n_exploratory_candidates = len(exploratory_rank_idx)
        verified_prices = pd.to_numeric(verified_nb.get("price_eur", pd.Series(dtype=float)), errors="coerce")
        verified_prices = verified_prices[verified_prices > 0].to_numpy(float)
        relative_iqr = None
        price_stats = None
        price_eligible = False
        if len(verified_prices) >= MIN_VERIFIED_PRICE:
            median = float(np.median(verified_prices))
            p25, p75 = (float(v) for v in np.percentile(verified_prices, [25, 75]))
            relative_iqr = float((p75 - p25) / median) if median > 0 else None
            if relative_iqr is not None and relative_iqr <= self.max_relative_price_iqr:
                price_eligible = True
                price_stats = {
                    "n": int(len(verified_prices)), "median": median,
                    "p25": p25, "p75": p75,
                    "min": float(np.min(verified_prices)), "max": float(np.max(verified_prices)),
                    "iqr": float(p75 - p25), "relative_iqr": relative_iqr,
                }

        n_verified_returned = len(verified_nb)
        reasons: list[str] = []
        if n_verified_returned < MIN_VERIFIED_LIMITED:
            status = "insufficient evidence"
            status_code = "insufficient"
            reasons.append("few_verified")
        elif n_verified_returned < MIN_VERIFIED_PRICE:
            status = "limited evidence"
            status_code = "limited"
            reasons.append("few_verified")
        elif len(verified_prices) < MIN_VERIFIED_PRICE:
            status = "limited evidence"
            status_code = "limited"
            reasons.append("few_priced")
        elif relative_iqr is None or relative_iqr > self.max_relative_price_iqr:
            status = "limited evidence: high price dispersion"
            status_code = "limited"
            reasons.append("high_price_dispersion")
        else:
            status = "moderate evidence"
            status_code = "moderate"

        q_missing = [c for c in TECHNICAL_CATEGORICALS if pd.isna(q.get(c))]
        if not self._valid_power(q.get("power_hp")):
            q_missing.append("power_hp")
        if q_missing:
            reasons.append("query_missing_technical")

        query_age = pd.to_numeric(q.get("vehicle_age"), errors="coerce")
        age_diffs = np.array([], dtype=float)
        if pd.notna(query_age) and len(verified_nb):
            neighbor_ages = pd.to_numeric(verified_nb.vehicle_age, errors="coerce").to_numpy(float)
            valid_ages = np.isfinite(neighbor_ages)
            age_diffs = np.abs(neighbor_ages[valid_ages] - float(query_age))
        query_mileage = pd.to_numeric(q.get("mileage_km"), errors="coerce")
        mileage_ratios = np.array([], dtype=float)
        if pd.notna(query_mileage) and float(query_mileage) > 0 and len(verified_nb):
            neighbor_mileage = pd.to_numeric(verified_nb.mileage_km, errors="coerce").to_numpy(float)
            valid_mileage = np.isfinite(neighbor_mileage) & (neighbor_mileage > 0)
            mileage_ratios = neighbor_mileage[valid_mileage] / float(query_mileage)
        evidence = {
            "model_family_candidates": int(len(family_idx)),
            "known_compatible_candidates": int(len(eligible)),
            "verified_candidates": int(len(verified_idx)),
            "exploratory_candidates": int(len(exploratory_idx)),
            "verified_returned": int(n_verified_returned),
            "exploratory_returned": int(len(exploratory_nb)),
            "query_missing_technical": q_missing,
            "relative_price_iqr": relative_iqr,
            "max_relative_price_iqr": float(self.max_relative_price_iqr),
            "price_estimate_eligible": bool(price_eligible),
            "status_code": status_code,
            "reasons": tuple(reasons),
            "power_log_step": float(self._power_log_step),
            "mean_verified_distance": float(np.mean(verified_nb.distance)) if n_verified_returned else None,
            "median_verified_distance": float(np.median(verified_nb.distance)) if n_verified_returned else None,
            "median_abs_age_diff": float(np.median(age_diffs)) if len(age_diffs) else None,
            "median_mileage_ratio": float(np.median(mileage_ratios)) if len(mileage_ratios) else None,
        }
        relaxation_level = "verified and exploratory separated" if n_exploratory_candidates else "verified only"
        mean_distance = float(np.mean(verified_nb.distance)) if n_verified_returned else float("nan")
        return SimilarityResult(
            verified_nb,
            int(n_verified_candidates),
            tier,
            strategy,
            price_stats,
            mean_distance,
            relaxation_level,
            status,
            evidence,
            exploratory_nb,
            int(n_exploratory_candidates),
            price_eligible,
            status_code,
            tuple(reasons),
        )
