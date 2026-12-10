# CarWise Project Context

Last updated: 10 December 2026

> **Current application note:** The application now has four experiences: Market Insights, Vehicle Evaluation, Negotiation Assistant, and Price Scenarios. The historical module descriptions below record the development context; for current routing and runtime integration, use [the current architecture](architecture.md). M2 FP-Growth is the principal unsupervised contribution. M8 is an optional experimental score-only stage, not a seventh app experience.

## 1. Project purpose and scope

CarWise is an explainable decision-support system for evaluating **used-car advertised asking prices** using European used-car listing data.

It helps a user understand:
- what a fitted regression model estimates for a vehicle;
- how uncertain that estimate is;
- what technically comparable listings are asking;
- which broader market patterns are relevant;
- how the seller's asking price compares with the available evidence.

### Scope boundaries

CarWise works with advertised asking prices, not verified transaction prices. Do not describe its output as:
- the actual sale price, objective value, or guaranteed fair market value;
- a mechanical-condition diagnosis;
- actual individual-vehicle depreciation or a validated future-price forecast;
- a fraud or seller-reliability detector.

Association rules are descriptive, not causal. Similarity statistics describe retrieved listings, not a calibrated prediction interval.

## 2. Agreed architecture

The analytical modules include M1–M6 plus the optional experimental M8 stage:

| Module | Name | Responsibility | Current status |
|---|---|---|---|
| 1 | Price Intelligence | Regression estimate and 90% split-conformal prediction interval | Implemented |
| 2 | Market Intelligence | FP-Growth association patterns, globally and within brands | Implemented |
| 3 | Similar Vehicle Analysis | Similar-listing retrieval and descriptive asking-price statistics | Implemented; relevance is not independently validated |
| 4 | Depreciation Forecasting | Conditional cross-sectional advertised-price scenarios from projected age and mileage | Implemented; not longitudinal depreciation or validated future-price prediction |
| 5 | Deal Intelligence | Compare today's asking price with M1/M3 evidence; carry M4 separately as ownership context | Implemented in the service layer; user-facing validation remains limited |
| 6 | Negotiation Intelligence | Buyer constraints, offer comparisons, explanations, and session history | Implemented in the service layer; does not predict acceptance or negotiation outcomes |
| 8 | Isolation Forest unusualness | Vehicle and listing-context unusualness score using Configuration A, including seller country and excluding advertised price | Optional experimental inference; score only, no approved threshold or serving flag |

Modules 5 and 6 are separate services in the analysis workflow, not additional trained ML models. They reuse M1–M4 evidence and must not claim to know a completed transaction price or seller response.

Do not confuse analytical modules with application pages or features.

## 3. Module 1: Price Intelligence

### Purpose
Estimate a used vehicle's advertised asking price and provide a 90% split-conformal prediction interval.

### Implementation
Key files:
- `src/models/baselines.py`
- `src/models/train_price_models.py`
- `src/evaluation/conformal.py`
- `src/evaluation/metrics.py`
- `src/data/schema.py`
- `src/data/clean_and_normalize.py`
- `src/data/splits.py`
- `src/features/build_features.py`

Saved artifact:
- `models/hgbr_primary.joblib`

The artifact is a dictionary containing:
- `feature_builder`
- `model`
- `conformal`
- `smearing_factor`

The model predicts log-price. The conditional-median point estimate is `exp(pred_log)`. A mean-scale estimate can be calculated with the smearing factor, but the application must choose one canonical point estimate and label it consistently. Do not silently switch between median- and mean-scale estimates.

The conformal component returns log and EUR interval bounds. The calibration uses absolute residuals in log-price space and a finite-sample quantile with `method="higher"` at alpha 0.10.

### Reported results
- HistGradientBoosting primary model.
- Test EUR MAE: approximately €3,684.93.
- Test EUR RMSE: approximately €20,997.15.
- Test marginal conformal coverage: approximately 90.0413%.
- Median interval width: approximately €10,922.66.
- Mean interval width: approximately €14,275.74.

Coverage is marginal, not guaranteed for every subgroup. Some segments, including missing-mileage and high-mileage vehicles, showed substantial undercoverage. Do not claim subgroup-conditional 90% coverage.

Do not retrain or recalibrate the model just to integrate it. First use the saved artifact and verify the application inference path.

The current application loads the saved M1 bundle through its backend adapter. M8 uses a separately serialized, runtime-compatible artifact through `src/evaluation/module8_inference_artifact.py`; this score-only result is optional and does not determine core evaluation status.

## 4. Module 2: Market Intelligence

### Purpose
Provide contextual market patterns from association rules mined offline using FP-Growth.

Key files:
- `src/association_rules/prepare_transactions.py`
- `src/association_rules/mine_rules.py`
- `src/association_rules/run_module2.py`
- `tests/test_module2_association_rules.py`

Prepared transactions:
- `data/processed/module2_transactions.parquet`

Outputs are under `reports/results/`, including global and within-brand itemsets/rules, item frequencies, support sensitivity, and preparation/mining summaries.

### Reported implementation details
- Original cleaned dataset: 2,003,635 rows.
- Verified feed errors excluded: 83.
- Final transactions after candidate-group deduplication: 1,639,534.
- Primary minimum support: 0.02.
- Minimum confidence: 0.50.
- Maximum itemset length: 4.
- Primary global results: 1,387 itemsets, 105 retained price rules, 188 retained non-price rules.
- Within-brand price rules: 4,756 (sum of retained per-brand counts in the checked-in mining summary).

The repository contains four top-level Module 2 test functions. Prior test-run results are historical and were not verified by the repository audit.

### Integration requirements
Module 2 is an offline mining process. **Do not rerun FP-Growth for every user query.**

Build a rule-retrieval component that:
1. loads the saved rule tables;
2. normalizes/encodes the user's vehicle attributes using the exact item encoding from `prepare_transactions.py`;
3. finds rules whose antecedents match the query;
4. ranks and returns a small number of relevant rules in a structured format.

Inspect `prepare_transactions.py` before implementing retrieval. Do not guess category bins or item names.

Rules are contextual associations, not causal explanations, individual price predictions, or prediction intervals. Do not present confidence or lift as the probability that a particular car will sell at a certain price.

## 5. Module 3: Comparative Intelligence

### Purpose
Retrieve technically comparable listings and summarize their observed asking prices when evidence is sufficient.

Key files:
- `src/similarity/finder.py`
- `tests/test_similarity_engine.py`
- `docs/similarity_engine.md`
- `docs/module1_module3_integration_handoff.md`
- `scripts/validate_similarity_engine.py`
- `reports/results/metrics/similarity_engine_validation.json`
- `data/processed/similarity_pool.parquet`

### Interface
The documented query interface is:

```python
SimilarListingFinder.query(
    listing,
    k=20,
    strategy="domain",
    weights=None,
    exclude_group_id=None,
    min_feature_coverage=None,
)
```

The query accepts a mapping or one-row pandas DataFrame. More than one row raises `ValueError`.

Important input fields include:
- `make`, `model` (required for family retrieval);
- `reg_year` or `vehicle_age`;
- `mileage_km`;
- `power_hp`;
- `fuel` / `fuel_std`;
- `transmission` / `transmission_std`;
- `body_type` / `body_type_std`;
- optional `seller_country`.

Unknown technical fields should be represented as `None`/`NaN`, not empty strings. Known technical mismatches are excluded from verified matches. Unknown technical attributes may appear in a separate exploratory set.

The seller's asking price (`price_eur`) must not be included in the retrieval query.

### Outputs and evidence rules
The result is a `SimilarityResult` dataclass, not JSON. It includes verified and exploratory neighbors, counts, status, reason codes, evidence, and possibly `price_stats`.

- Exploratory neighbors must never contribute to primary price statistics.
- Price statistics are available only when at least five returned verified neighbors have positive prices and the configured dispersion check passes.
- Use `price_stats` only when `price_estimate_eligible=True` and `status_code=="moderate"`.
- Statistics include `n`, median, p25, p75, min, max, IQR, and relative IQR.
- `status_code` values such as `insufficient`, `limited`, and `moderate` describe evidence sufficiency, not statistical confidence.
- Similarity distance is a ranking distance, not a probability.
- Candidate group IDs are duplicate-group proxies, not guaranteed physical-car identities.
- The relative-IQR cutoff is an initial development guardrail, not an independently calibrated statistical threshold.

Historical notes report that the Module 3 tests passed using `python -m pytest tests/test_similarity_engine.py -v`, and that plain `pytest` had an import-path issue. These are historical test-run claims and were not verified by the repository audit. Re-run the tests from the repository root when validating the current checkout.

Module 3's strict matching is intended to improve the quality and transparency of comparability evidence. Do not claim it improves price accuracy overall; an inspected development comparison showed a higher MdAE than the older baseline. Independent validation remains outstanding.

## 6. Modules 4–6: scenario, deal, and negotiation services

### Module 4 — Depreciation Forecasting

`src/services/depreciation_forecasting_service.py` reuses the saved Module 1 model after projecting vehicle age and mileage under explicit annual-mileage assumptions. Its output is a conditional cross-sectional advertised-price scenario, not observed depreciation for the same vehicle over time, a guaranteed resale price, or a validated future-price forecast. D2 does not provide reliable persistent vehicle identity with repeated timestamped prices. The service provides no future interval; its marginal age/mileage support check does not guarantee joint feature support. Inflation and market shocks are not modeled.

### Module 5 — Deal Intelligence

`src/services/deal_intelligence_service.py` compares the seller's asking price separately with the Module 1 model interval and eligible Module 3 verified-comparable advertised-price statistics. It preserves conflicting signals as insufficient evidence. Module 2 patterns are descriptive context only. Module 4 output is carried separately as future ownership context and does not change today's comparison. Labels such as `underpriced` and `overpriced` mean only relative to available advertised-price references; they do not establish a fair transaction price or objective value.

### Module 6 — Negotiation Intelligence

`src/services/negotiation_intelligence_service.py`, `src/services/negotiation_explanation_service.py`, and `src/services/negotiation_session_manager.py` reuse the analysis snapshot. Offers are compared with available M1/M3 asking-price references and buyer-defined constraints; sessions preserve typed offer events and explanations. M2 rules can appear as descriptive context. The services do not estimate seller reservation prices, accepted transaction prices, acceptance probability, or negotiation success. M4 scenarios remain separate and do not become an automatic offer discount.

## 7. Integration principles and data flow

`CarWiseService.evaluate_vehicle()` currently coordinates Modules 1–5. `NegotiationSessionManager` starts Module 6 from that saved analysis result. Analytical outputs remain separate; the seller ask is passed to Module 5 only after M1/M2/M3/M4 results exist.

For a vehicle evaluation:
1. Receive vehicle attributes and seller asking price as separate inputs.
2. Normalize the vehicle attributes consistently.
3. Pass feature-only vehicle information to Module 1 and Module 3.
4. Do not pass the seller's asking price into either prediction or similarity retrieval.
5. Collect Module 1's estimate and conformal interval independently from Module 3's comparable listings and eligible statistics.
6. Only after those outputs exist, compare the seller's asking price against them.
7. Module 2 rule retrieval uses saved rules and feature allowlisting; it does not run during mining at request time.

For evaluation experiments, the held-out target price must never enter retrieval, ranking, eligibility checks, or model features. It may only be used afterward to score the outputs.

Keep responsibilities separate:
- analytical modules perform their own analysis;
- service functions coordinate module calls;
- Module 4 supplies conditional cross-sectional advertised-price scenarios;
- Module 5 compares current asking-price evidence;
- Module 6 manages offer discussions over the saved analysis;
- the application/UI displays the results.

### Current integration status

The Streamlit application under `app/` is connected to backend analysis services. It supports four main experiences and session-scoped evaluations. This is a project application rather than a production deployment: evaluation history is not durable across browser sessions or application restarts, and several modules retain the validation limitations documented above.

A possible service structure is:

```text
src/services/
    price_service.py
    comparison_service.py
    carwise_service.py
```

This is a proposal, not a statement that these files already exist.

## 8. Current integration roadmap

1. **Independent production validation:** complete only with a genuinely untouched population and correctly frozen calibration/test roles.
2. **M3 relevance validation:** acquire defensible relevance judgments; current retrieval diagnostics are not relevance labels.
3. **M4 data feasibility:** obtain provenance-verified longitudinal listings linked to persistent vehicle identities before making actual depreciation or future-price accuracy claims.
4. **M5/M6 presentation review:** keep advertised-price evidence, uncertainty, disagreement, buyer constraints, and outcome limitations visible.
5. **Frontend integration:** connect the mock-only Streamlit prototype to stable backend contracts only after a separate implementation plan.

Do not start by building the UI. Stabilize the service contracts and outputs first.

## 9. Instructions for AI coding agents

- Treat the repository's current code and tests as the source of truth for implementation details.
- Treat this document as the record of agreed project scope and architecture.
- If code and this document disagree, report the discrepancy. Do not silently assume either is correct.
- Start with read-only inspection unless explicitly asked to edit.
- Before editing, list the exact files to be changed and explain why.
- Do not modify, retrain, or recalibrate existing models just to make integration easier.
- Do not rewrite working modules or change their public interfaces without a demonstrated need and explicit approval.
- Do not invent schemas, bins, column names, paths, metrics, or test results. Inspect the source.
- Do not add dependencies unless necessary; explain the reason first.
- Preserve reproducibility and existing tests.
- Keep changes small and incremental. Run focused tests after each change.
- Never pass the seller's asking price into Module 1 prediction features or Module 3 retrieval.
- Clearly distinguish implemented functionality from proposed functionality.
- Report changed files, commands/tests run, results, and remaining issues after implementation.
