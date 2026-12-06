# CarWise Module 1 + Module 3 Integration Handoff

**Audience:** teammate integrating the Module 1 price model with Module 3 comparable listings

**Verified against repository source:** 6 December 2026

**Scope:** interface and decision-support contract; this document does not add an application API or change either model.

## 1. Module responsibilities

| Component | Responsibility | Output meaning |
|---|---|---|
| Module 1 | Predicts advertised asking price from vehicle features using the fitted regression model. | A model-based EUR point prediction and a 90% split-conformal prediction interval. The interval has marginal, not subgroup-specific, coverage guarantees under exchangeability. |
| Module 3 | Retrieves same-family listings, separates fully recorded technical matches from uncertain listings, and summarizes eligible observed prices. | Actual advertised listings and descriptive asking-price statistics, only when evidence and dispersion checks pass. |
| Application decision layer | Presents the two evidence sources with their labels and limitations. | Explanations and optional comparisons to the seller's ask. It must not overwrite either result or silently average the model prediction and comparable median. |

The outputs answer different questions. Module 1 estimates a price from learned relationships in its training data. Module 3 describes the observed prices of eligible listings retrieved for this query. A difference between them is not automatically a model error; it can reflect market, source, condition, data-quality, configuration, or listing differences.

Neither Module 1 nor Module 3 should silently change the other's output. The application may explain a disagreement, but must not apply an arbitrary adjustment or average them by default. Module 3 prices are advertised asking prices, not completed transactions or a guaranteed fair value.

## 2. Module 3 input contract

### Verified callable interface

The production callable is `SimilarListingFinder.query` in `src/similarity/finder.py`:

```python
query(
    self,
    listing,
    k=20,
    strategy="domain",
    weights=None,
    exclude_group_id=None,
    min_feature_coverage=None,
) -> SimilarityResult
```

`listing` is a mapping or a one-row pandas DataFrame. More than one row raises `ValueError`. `k` must be an integer of at least 5. It limits the returned verified rows and exploratory rows separately; the result can therefore contain up to `k` in each set. Price statistics use only the returned verified rows, so changing `k` can change their count and dispersion. Keep `k` consistent across comparable requests; the current default is 20.

The supported named strategies are `"domain"` (default), `"uniform"`, and `"numeric_only"`. `weights` may supply a custom mapping, and `min_feature_coverage` is optional and must be between 1 and 7. Use the defaults unless the application has a separately reviewed reason to override them.

### Vehicle fields

`clean_and_normalize` standardizes the user-facing raw names before retrieval. Supply known values; use `None`, `numpy.nan`, or pandas missing values for unknowns. Do not send empty strings as a substitute for missing values.

| Query field | Type and unit | Retrieval use | Required status |
|---|---|---|---|
| `make` | String | Normalized make family key. Common aliases are canonicalized. | Required for a family lookup. |
| `model` | String | Lowercase, whitespace-normalized model family key. | Required for a family lookup. |
| `reg_year` | Integer year | Derives `vehicle_age = 2026 - reg_year` in the current data snapshot. | Optional if `vehicle_age` is supplied directly; useful for ranking. |
| `vehicle_age` | Numeric years | Numerical ranking feature. | Optional. |
| `mileage_km` | Numeric kilometres | Numerical ranking feature. | Optional. |
| `power_hp` | Numeric horsepower (HP) | Compatibility and ranking. Valid recorded power is strictly `10 < hp < 1000`. | Required for a fully verified match. |
| `fuel` or `fuel_std` | String | Standardized fuel category; known mismatches are excluded. | Required for a fully verified match. |
| `transmission` or `transmission_std` | String | Standardized transmission category; known mismatches are excluded. | Required for a fully verified match. |
| `body_type` or `body_type_std` | String | Standardized body category; known mismatches are excluded. | Required for a fully verified match. |
| `seller_country` | String country code | Uppercased and used as a market-context ranking feature. | Optional. |
| `normalized_listing_group_id` | Same scalar type as pool group ID | May be present on the row, but pass the value explicitly as `exclude_group_id`. | Optional; required to exclude a known existing listing group. |

The normalizer maps common fuel values to `plug_in_hybrid`, `hybrid`, `electric`, `diesel`, `petrol`, `lpg`, `cng`, `hydrogen`, `ethanol`, or `other`; transmissions to `semi_automatic`, `automatic`, `manual`, or `other`; and bodies to `suv_offroad`, `convertible`, `estate`, `sedan`, `coupe_sports`, `commercial_van`, `van_minibus`, `small_hatchback`, or `other`. The query accepts raw localized descriptions and runs them through this normalizer. `other` is unknown technical evidence, not a confirmed match. These labels are rule-based categories, not a vehicle-registry identity check.

Missing technical fields do not become verified. Known technical mismatches are excluded. Candidates with unknown technical fields may appear in `exploratory_neighbors`, separately. Missing or generic make/model family keys return no family candidates and cannot produce a comparable-price estimate.

### Example: feature-only query

```python
from src.similarity.finder import SimilarListingFinder

feature_query = {
    "make": "Volkswagen",
    "model": "Golf",
    "reg_year": 2021,
    "mileage_km": 52_000,
    "power_hp": 150.0,
    "fuel": "Petrol",
    "transmission": "Automatic",
    "body_type": "Hatchback",
    "seller_country": "DE",
}

result = finder.query(
    feature_query,
    k=20,
    exclude_group_id=known_group_id,  # Use None only when the query has no known group.
)
```

This uses only fields supported by the current feature normalizer and finder. The seller's asking price is deliberately absent. The target asking price must not be used in retrieval, ranking, candidate eligibility, or feature generation. For a known existing listing, pass its group identifier separately so it is excluded before candidate eligibility, ranking, and price aggregation. Group IDs are duplicate-group proxies, not guarantees of physical-car identity. For a manually entered vehicle without a known group ID, repost detection is not guaranteed.

## 3. Module 3 output contract

`query` returns a `SimilarityResult` dataclass, not a JSON object. The fields below are present on every result unless marked optional. The DataFrames may be empty. The no-family path has a shorter `evidence` dictionary than the normal retrieval path.

| Field | Actual type | Meaning and application handling |
|---|---|---|
| `neighbors` | `pandas.DataFrame` | Primary fully verified neighbors. Alias of `verified_neighbors`. Use this set for eligible comparable listings only. It can be empty. |
| `verified_neighbors` | `pandas.DataFrame` property | Returns the same DataFrame object as `neighbors`; it is not a second match set. |
| `exploratory_neighbors` | `pandas.DataFrame` | Known-compatible listings with at least one unknown technical field, or listings when required query technical evidence is missing. Display separately; never include their prices in primary statistics. It can be empty. |
| `n_candidates` | `int` | Verified candidates remaining after optional feature-coverage filtering, before top-`k` truncation. Zero when no family is eligible. |
| `n_exploratory_candidates` | `int` | Exploratory candidates remaining after optional feature-coverage filtering, before top-`k` truncation. |
| `price_stats` | `dict` or `None` | Present only when at least five returned verified neighbors have positive prices and relative IQR is within the configured cutoff. If `None`, do not show or invent a market median. |
| `price_estimate_eligible` | `bool` | Whether `price_stats` passed the current evidence and dispersion checks. Use with `status_code`; do not infer eligibility from neighbor count alone. |
| `status_code` | `str` | One of `insufficient`, `limited`, or `moderate`. Drives application language. It is a product evidence status, not a statistical confidence level. |
| `status` | `str` | Human-readable status, e.g. `insufficient evidence`, `limited evidence`, `limited evidence: high price dispersion`, or `moderate evidence`. |
| `reasons` | `tuple[str, ...]` | Structured reason codes. Possible codes include `few_verified`, `few_priced`, `high_price_dispersion`, `query_missing_technical`, and `no_family_candidates`. The tuple can be empty for moderate status. |
| `evidence` | `dict` | Counts and diagnostics. Keys differ on the no-family path; read optional keys with `.get()`. Detailed keys follow this table. |
| `tier` | `str` | Family lookup description, normally `make+model`; missing or generic keys return an unavailable-family description. |
| `strategy` | `str` | The named weight strategy passed to the query. |
| `mean_distance` | `float` | Mean distance among returned verified neighbors, or `NaN` when there are none. Not a probability or confidence score. |
| `relaxation_level` | `str` | Describes whether verified and exploratory results were both found, only verified results were found, or no family candidates existed. It does not mean exploratory matches were relaxed into the primary set. |

### Nested statistics and DataFrame columns

When present, `price_stats` contains:

| Key | Type | Meaning |
|---|---|---|
| `n` | `int` | Number of positive asking prices among returned verified neighbors. |
| `median`, `p25`, `p75`, `min`, `max`, `iqr`, `relative_iqr` | `float` | EUR median, quartiles, minimum, maximum, absolute IQR, and `(p75-p25)/median`. Min/max are outlier-sensitive. The relative-IQR cutoff is an initial development guardrail and has not received independent calibration. |

For the standard pool, each neighbor DataFrame has the pool columns `id`, `normalized_listing_group_id`, `make_clean`, `model_clean`, `version`, `reg_year`, `vehicle_age`, `mileage_km`, `power_hp`, `fuel_std`, `transmission_std`, `body_type_std`, `seller_country`, `source_site`, and `price_eur`, plus `distance`, `feature_coverage`, and `technical_coverage`. The `price_eur` column is the listing's advertised asking price.

`evidence` on the normal retrieval path can include `model_family_candidates`, `known_compatible_candidates`, `verified_candidates`, `exploratory_candidates`, `verified_returned`, `exploratory_returned`, `query_missing_technical`, `relative_price_iqr`, `max_relative_price_iqr`, `price_estimate_eligible`, `status_code`, `reasons`, `power_log_step`, `mean_verified_distance`, `median_verified_distance`, `median_abs_age_diff`, and `median_mileage_ratio`. On the no-family path it currently includes only `model_family_candidates`, `status_code`, and `reasons`; treat the rest as optional.

Distances are weighted normalized ranking distances; lower values rank nearer within a family, but they are not calibrated probabilities. `feature_coverage` is the share of query-available ranking dimensions recorded on a candidate. `technical_coverage` is the share of the four technical fields (power, fuel, transmission, body) recorded. Proximity diagnostics describe the returned verified set; they do not independently gate the price estimate.

## 4. Consumption rules for the AI decision layer

- Use `price_stats` only when `price_estimate_eligible` is true and `status_code` is `moderate`. Show the median as a descriptive reference to eligible asking listings, and show `n`, Q1-Q3/IQR, and the evidence status together.
- Never calculate a primary market estimate from `exploratory_neighbors`. They may be presented in a separately labeled supplementary list.
- If `status_code == "insufficient"`, say comparable evidence is insufficient. Do not fabricate a median. The Module 1 model prediction can still be shown and must be identified as a model prediction.
- If `status_code == "limited"`, use cautious language. The current policy suppresses `price_stats` for 3-4 verified neighbors, fewer than five positive verified prices, or excessive/undefined relative IQR.
- Preserve Module 1 and Module 3 outputs independently. Never automatically average or adjust them.
- Do not describe `moderate` as a confidence probability or claim the listings prove mechanical identity.

## 5. Target-price leakage and safe evaluation

Correct processing order:

1. Receive vehicle attributes and the seller's asking price in separate values.
2. Build the feature-only payload for both modules. Do not put `price_eur` in the Module 3 query.
3. Query Module 3 using only vehicle attributes and, when known, `exclude_group_id`.
4. Pass vehicle attributes through the fitted Module 1 feature builder and model; compute the model prediction and conformal interval without the seller's ask.
5. Only after both outputs exist, compare the seller's asking price with the Module 1 prediction and, when eligible, Module 3's descriptive price statistics.
6. In evaluation, keep each held-out target price out of retrieval inputs, ranking, eligibility, and feature generation. Use it only after retrieval to score the result.

```text
Vehicle features
   +--> Module 1 feature builder --> model prediction + interval -------+
   +--> Module 3 feature-only query --> comps + evidence status --------+--> decision layer
Seller asking price -----------------------------------------------------> compare only after outputs
```

The finder currently ignores target price when ranking, but integration code should omit it from the payload entirely. That separation makes the leakage boundary explicit and protects future changes.

## 6. Proposed application result (not an existing API)

The repository does not currently provide a combined result class or Streamlit integration. `app/app.py` is empty. The following is a proposed application-layer mapping, not a claim about fields already returned by either model:

```python
combined = {
    "regression_result": {
        "point_prediction_eur": float(np.exp(pred_log)),
        "point_prediction_kind": "conditional median from exp(log prediction)",
        "prediction_interval_90_eur": {"lower": float(lo_eur), "upper": float(hi_eur)},
        "smearing_factor": float(bundle["smearing_factor"]),
        "model_artifact": "models/hgbr_primary.joblib",
    },
    "comparative_result": {
        "candidate_count": int(result.n_candidates),
        "status_code": result.status_code,
        "reasons": list(result.reasons),
        "price_stats": result.price_stats,  # None means no market estimate.
        "eligible_comparable_listings": result.verified_neighbors,
        "exploratory_listings": result.exploratory_neighbors,
    },
    "decision_context": {
        "seller_asking_price_eur": seller_ask,  # Post-retrieval only.
        "ask_minus_regression_eur": None,       # Compute only after prediction.
        "ask_minus_comparable_median_eur": None, # Only if price_stats exists.
        "warnings": [],
    },
}
```

`point_prediction_eur` above is a proposed label for `exp(pred_log)`, which the repository's metrics interpret as a conditional-median EUR estimate under the log-error interpretation. The stored `smearing_factor` supports the separately interpreted mean-scale value `exp(pred_log) * smearing_factor`; the repository has no inference wrapper that chooses and names the application's canonical point estimate. Choose and label that policy explicitly. `predict_intervals` returns `(lo_log, hi_log, lo_eur, hi_eur)` from the calibrated `SplitConformalRegressor`.

### What exists for Module 1 serving

The trained bundle `models/hgbr_primary.joblib` is a dictionary with keys `feature_builder`, `model`, `conformal`, and `smearing_factor`. `CarWiseFeatureBuilder.transform_user_input(...)` accepts a mapping, a sequence of mappings, or a DataFrame and returns a model-ready DataFrame. The primary builder uses numeric `vehicle_age`, `mileage_km`, `power_hp` and categorical `make_clean`, `model_clean`, `fuel_std`, `transmission_std`, `body_type_std`, `seller_country`, with native missing numeric values. `model.predict(X)` outputs log-price predictions; exponentiate for EUR. `conformal.predict_intervals(pred_log_array)` returns log and EUR lower/upper arrays.

This is a verified low-level bundle interface, not a stable application API. There is no repository helper that loads the bundle, transforms one user query, predicts a point, computes the interval, and returns a typed response. The teammate should wrap those operations in the application layer and add integration tests there; this handoff does not implement that wrapper.

## 7. Integration examples (hypothetical)

All numbers below are illustrative only and are not evaluation results.

### A. Moderate comparable evidence

Suppose Module 1 returns a median asking-price prediction of €24,000 with a 90% conformal interval of €19,100-€30,200. Module 3 returns `status_code="moderate"`, 12 eligible verified asking prices, median €23,500, Q1 €22,000, and Q3 €25,800. The AI can say: “The model predicts about €24,000 (90% prediction interval €19,100-€30,200). Twelve technically verified listings have a median asking price of €23,500, with the middle half from €22,000 to €25,800. These are advertised prices, not completed-sale values.” Preserve both references.

### B. Insufficient comparable evidence

Suppose Module 3 returns `status_code="insufficient"`, `price_stats=None`, and two verified neighbors. The AI should say that there are not enough verified comparable listings to provide a comparable-market price. It may still show Module 1's prediction and interval, clearly attributed to the regression model. Do not compute a median from two listings or from exploratory listings.

### C. Regression and comparable market disagree

Suppose Module 1 predicts €36,000 while eligible comparables have a €27,000 median and a €24,000-€31,000 middle-half range. Present both, say they differ, and avoid averaging them. Possible explanations to investigate include vehicle version/trim differences, market or source mix, condition, normalized-family contamination, and model behavior. The current structured data does not establish which explanation is correct.

## 8. Teammate integration checklist

- [ ] Understand Module 3's function signature and result schema.
- [ ] Use the supported normalized feature names and units.
- [ ] Keep the seller's asking price out of the Module 3 query.
- [ ] Supply `exclude_group_id` when the listing group is known.
- [ ] Use only eligible primary/verified neighbors for market statistics.
- [ ] Keep exploratory listings separate.
- [ ] Respect `status_code` and `reasons`.
- [ ] Handle missing `price_stats` safely.
- [ ] Preserve Module 1 and Module 3 outputs independently.
- [ ] Do not average predictions and comparable medians automatically.
- [ ] Test insufficient-evidence and disagreement cases.
- [ ] Verify the complete application flow, including error and missing-input handling.

## 9. One-page quick reference

| Topic | What the AI model must know |
|---|---|
| Module 1 | Regression-based expected advertised asking price; log output is exponentiated to EUR. The conformal bundle returns a 90% interval. |
| Module 3 | Similarity-based comparable advertised listings and descriptive statistics only when price eligibility passes. |
| Query | Vehicle features only; supported numeric units are years, km, and HP. |
| Target price | Never a retrieval, ranking, filtering, or feature input. Compare only after outputs are produced. |
| Primary statistics | Use `price_stats` only when `price_estimate_eligible` is true and status is `moderate`; count and IQR matter. |
| Exploratory results | Supplementary examples only; keep separate from primary price statistics. |
| Insufficient evidence | No fabricated market estimate. Module 1 prediction can still be shown with its label. |
| Limited evidence | Use cautious language; current policy suppresses the comparable-price stats. |
| Disagreement | Preserve both outputs and explain possible causes; do not automatically average. |
| Self-match | Pass known `normalized_listing_group_id` as `exclude_group_id`; physical repost detection is not guaranteed. |
| Production status | Application API/wiring is absent; independent final Module 3 validation remains outstanding. |

## 10. Source files checked

Verified source: `src/similarity/finder.py`; `src/features/build_features.py`; `src/evaluation/conformal.py`; `src/evaluation/metrics.py`; `src/models/train_price_models.py`; `src/data/clean_and_normalize.py`; `src/data/schema.py`; `docs/similarity_engine.md`; `reports/MODULE1_EXPERIMENT_LOG.md`; `models/hgbr_primary.joblib`; and `app/app.py`.
