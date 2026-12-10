# Historical Technical Implementation Report: Module 2 and Deal Integration

**Review date:** 6 December 2026  
**Scope at that date:** Module 2 Market Patterns, then-numbered Module 4 Deal Intelligence, and their service-layer integration. The report body is retained as a historical record; see the dated architecture update and status addendum below for current numbering and implementation.

> **Architecture update (10 December 2026):** The report body below records the implementation state and numbering used on 6 December. Current application experiences and runtime boundaries are documented in `docs/architecture.md` and `README.md`. The current module roles are M1 price estimation, M2 FP-Growth market patterns (the principal unsupervised contribution), M3 similar listings, M4 conditional price scenarios, M5 deal assessment, M6 negotiation assistance, and optional experimental M8 score-only unusualness. The historical M4 references in the body refer to what is now M5.

## Historical M1–M6 status addendum (8 December 2026)

- **M4:** `DepreciationForecastingService` reuses the saved M1 model under projected age/mileage assumptions. Treat its output as a conditional cross-sectional advertised-price scenario. Available data do not support observed same-vehicle depreciation, a validated future-price forecast, or guaranteed resale value. No future interval is supplied.
- **M5:** `DealIntelligenceService` compares the seller's advertised ask with the M1 advertised-price interval and eligible M3 verified-comparable advertised-price statistics. It preserves disagreement as insufficient evidence. M2 associations are context only. M4 scenarios remain separate from the current asking-price comparison.
- **M6:** `NegotiationIntelligenceService`, `NegotiationExplanationService`, and `NegotiationSessionManager` carry the saved analysis into offer comparisons, buyer constraints, explanations, and session history. They do not predict seller acceptance, reservation prices, completed transaction prices, or negotiation outcomes.
- **Validation boundary at the time:** service tests covered input validation, evidence gating, disagreement, offer state, and explanation behavior. They did not validate buyer utility or predict price/negotiation outcomes. The former mock-only UI statement is historical and no longer describes the current app.
- **Later M8 status:** Configuration A is an optional experimental score-only stage. It uses a fitted compatible artifact, excludes advertised price, applies no serving threshold, and does not produce a flag. See the current architecture document and M8 experiment metadata for implementation evidence.

## 1. Module 2 — Market Patterns

### Purpose and dependencies

Module 2 exposes saved association rules as vehicle-relevant market context. It was added after offline FP-Growth mining so requests can retrieve patterns without loading the large transaction table or rerunning mining. The query service is [`MarketPatternsService`](../src/services/market_patterns_service.py#L96). It loads its four CSV tables and the preparation audit once per instance.

| Input | Purpose | Current saved rows |
|---|---|---:|
| `reports/results/tables/module2_global_rules_price.csv` | Global price-band rules | 105 |
| `reports/results/tables/module2_within_brand_rules_price.csv` | Price-band rules within brand | 4,756 |
| `reports/results/tables/module2_global_rules_nonprice.csv` | Global non-price rules | 50 |
| `reports/results/tables/module2_within_brand_rules_nonprice.csv` | Within-brand non-price rules | 320 |
| `reports/results/metrics/module2_preparation_audit.json` | Saved bin, make, country, missing-value and eligibility definitions | — |

Each rules CSV contains `antecedents_str`, `consequent_str`, `antecedent_len`, `antecedent_support`, `consequent_support`, `support`, `confidence`, `lift`, `leverage`, and `conviction`, plus `scope` for global tables or `brand` for within-brand tables. The audit supplies `top_makes_global` and `retained_countries`, which the retrieval service uses instead of recomputing categories from a single query.

The upstream preparation and mining implementation is in [`src/association_rules/prepare_transactions.py`](../src/association_rules/prepare_transactions.py) and [`src/association_rules/mine_rules.py`](../src/association_rules/mine_rules.py). `prepare_transactions_from_df()` runs cleaning, removes verified feed errors, selects a representative per candidate duplicate group, then discretizes. Mining uses a primary minimum support of `0.02`, maximum itemset length `4`, and minimum confidence `0.50`; price rules require lift `> 1.05`. Non-price rules require confidence `>= 0.65`, lift `>= 1.25`, and no price-band antecedent. Exports cap global non-price rules at 50 and within-brand non-price rules at 20 per brand. Within-brand mining requires at least 30,000 transactions per brand; model items are retained only at `max(ceil(1% of brand transactions), 300)` occurrences.

These thresholds describe the saved mining population and output selection. Runtime retrieval reuses those rules; it does not re-estimate supports, confidence, lift, or the category cutoffs.

### Query-time preprocessing and item encoding

`_encode_vehicle()` first selects an allowlist of vehicle features and passes only those fields to the shared `clean_and_normalize()` function. This reuses the established make/model aliases and fuel, transmission, and body-type standardization. Missing and invalid values are omitted from the query item set.

| Feature | Query-time behavior |
|---|---|
| Make | Shared normalization produces `make_clean`. Makes in the audit’s global top-15 list become `make_item=<canonical_make>`; other known makes become `make_item=other_make`. Missing make emits no item. |
| Brand scope | Within-brand tables are filtered by exact normalized `brand == make_clean`. Brand is the table scope, not an antecedent item. |
| Model | Shared normalization produces lowercase, whitespace-normalized `model_clean`. It is emitted as `model_clean=<model>` when available; only rules with that antecedent require that model. Generic within-brand rules can still match without a model item. |
| Age | Shared cleaning computes `vehicle_age = 2026 - reg_year` when `reg_year` is supplied, taking precedence over supplied `vehicle_age`. The reference is `SNAPSHOT_YEAR = 2026` in `src/data/schema.py`. The service then applies the saved right-inclusive age bins: `0-1`, `2-3`, `4-5`, `6-7`, `8+`. Negative or nonfinite ages are omitted. |
| Mileage | Finite values from 0 through 1,000,000 km are eligible for the saved right-inclusive bins: `0-100`, `101-10k`, `10k-30k`, `30k-60k`, `60k-100k`, `100k-150k`, `>150k`. Shared cleaning also masks mileage above 1,000,000 and zero mileage for vehicles with `reg_year <= 2023`. |
| Horsepower | A finite value `> 0` is binned using right-inclusive labels `<=100`, `101-125`, `126-150`, `151-200`, `201-300`, `>300`. Nonpositive or nonfinite values emit no power item. This intentionally follows Module 2’s preprocessing contract, even though `CarWiseService` sanitizes horsepower more narrowly for Modules 1 and 3. |
| Fuel, transmission, body type | Shared category normalization produces `fuel_std`, `transmission_std`, and `body_type_std`. Missing values emit no item; unknown nonmissing values follow the shared normalizer’s `other` category behavior. |
| Country | `clean_and_normalize()` uppercases the input; `_country_key()` folds accents/case and `COUNTRY_ALIASES` maps recognized names/aliases and listed codes to ISO-2. The audit’s retained codes are preserved; recognized codes outside that set become `other_country`. Unrecognized values are omitted. The alias table is finite, not a complete country registry. |
| Price | No price is binned for the query. `price_band` is a rule consequent, not a query feature. |

The audit’s 15 global makes are `volkswagen`, `mercedes-benz`, `bmw`, `ford`, `audi`, `opel`, `peugeot`, `renault`, `skoda`, `fiat`, `hyundai`, `toyota`, `kia`, `citroen`, and `seat`. Its retained countries are `DE`, `NL`, `IT`, `AT`, `BE`, `CH`, `ES`, `FR`, `DK`, `LU`, and `CZ`. Actual saved rules contain only the subset of these categories that occurred in retained rules; this does not change the bucketing list.

### Matching, selection and output

`_parse_antecedents()` parses the saved ` & ` itemset representation. `_match_group()` matches only nonempty antecedents that are a subset of the known encoded query items. Thus every antecedent must be present; a missing query attribute is never treated as a wildcard. For within-brand tables, the candidates are additionally filtered to the canonical brand.

Initialization removes exact duplicates by antecedent/consequent pair, also including brand for within-brand tables. Selection is applied independently to each of four output groups (global price, global non-price, within-brand price, within-brand non-price). The default is at most three per group—up to twelve in total. Within-brand rules containing `model_clean=` sort ahead of generic rules. Remaining candidates sort by `support * lift`, then antecedent count, support, and lift (stable sort). Candidates with the same consequent and Jaccard antecedent similarity `>= 0.60` to an already selected rule are suppressed. Suppression does not create a combined/aggregate rule.

Each returned rule retains its numeric `support`, `confidence`, and `lift` and includes `antecedents`, `consequent`, `metric_scope`, and `matched_attributes`. Scope is labeled `global` or `within_brand:<canonical brand>`; raw metrics are not compared across scopes. “Confidence” is a dataset-level conditional association measure, not the probability that an individual vehicle belongs to the consequent. Rules are descriptive associations, not causal effects.

Successful `retrieve_patterns()` output:

| Field | Type | Meaning |
|---|---|---|
| `status` | `str` | `matched` or `no_match` |
| `global_price_patterns` | `list[rule]` | Selected global price rules |
| `global_non_price_patterns` | `list[rule]` | Selected global non-price rules |
| `within_brand_price_patterns` | `list[rule]` | Selected price rules for the canonical brand |
| `within_brand_non_price_patterns` | `list[rule]` | Selected non-price rules for the canonical brand |
| `canonical_brand` | `str \| None` | Normalized brand, if present |
| `matched_attributes` | `list[str]` | Encoded query item strings |
| `omitted_attributes` | `list[str]` | Missing or unusable normalized fields |
| `metric_scopes` | `dict[str, str \| None]` | Population labels for global and within-brand evidence |

Each successful rule has `antecedents: list[str]`, `consequent: str`, `support: float`, `confidence: float`, `lift: float`, `metric_scope: str`, and `matched_attributes: list[str]`. `CarWiseService` uses a separate error shape (`status="error"`, empty pattern lists, and an `error` string) if Module 2 initialization or retrieval fails.

### Integration and Module 2 tests

`CarWiseService.evaluate_vehicle()` passes the **original vehicle mapping** to `MarketPatternsService.retrieve_patterns()`. The allowlist inside `_encode_vehicle()` excludes asking-price fields. The service returns its result as `market_patterns_result` while keeping it separate from regression and comparative results.

`tests/test_market_patterns_service.py` covers numeric boundaries; missing/invalid attributes; country aliases/codes; make/model normalization and saved buckets; `reg_year` precedence; price-field exclusion; real saved-rule matches and original metrics; all-antecedent matching; within-brand/model-specific selection; duplicate suppression; and loading saved CSVs. `tests/test_carwise_service.py` covers the Module 2 integration and verifies Module 2 errors do not change Module 1 or Module 3 outputs.

## 2. Module 4 — Deal Intelligence

### Responsibility and inputs

[`DealIntelligenceService`](../src/services/deal_intelligence_service.py#L36) compares a seller’s advertised asking price with independent model and comparable-listing references. Its keyword-only `evaluate_deal()` inputs are:

| Input | Expected value |
|---|---|
| `seller_asking_price_eur` | EUR numeric value; only finite positive values are usable |
| `regression_result` | Module 1 mapping or `None` |
| `comparative_result` | Module 3 wrapper mapping or `None` |
| `market_patterns_result` | Module 2 mapping or `None` |

`_mapping()` converts missing/non-mapping module results to an empty mapping. `_positive_finite()` and `_finite_metric()` reject Python `bool` and NumPy `bool_`, invalid conversions, and nonfinite values. The ask must also be positive. Invalid asks produce `insufficient_evidence`, with `seller_asking_price_eur=None` in the Module 4 result.

### Decision pipeline

1. Validate the ask and read the Module 1 result.
2. Module 1 is usable only when its point prediction and both interval bounds are positive and finite and `lower <= upper`. Compare the ask with the interval: below lower is `below`, above upper is `above`, and equality with either bound is `within`. The returned deviation is `ask - point_prediction_eur`; positive means the ask exceeds the point estimate. The point kind is passed through, normally `conditional_median`.
3. Module 3 is usable only when `price_estimate_eligible is True`, `status_code == "moderate"`, and `price_stats` is a mapping with integer `n >= 5`, finite positive `median`, `p25`, and `p75`, and `p25 <= median <= p75`. Compare the ask with p25/p75 using the same strict outside / inclusive within boundaries. Module 4 reads no neighbor rows, so exploratory neighbors cannot enter this comparison.
4. If both usable signals agree, use their shared signal. If only one is usable, classify from it. If they conflict, return `insufficient_evidence` with `module1_module3_conflicting_signals`. If neither is usable, return `insufficient_evidence` with a reason such as `no_usable_price_references`.
5. Copy valid global and within-brand Module 2 price patterns into context. `_valid_patterns()` filters malformed rules and preserves scope and original metrics. Module 2 does not participate in the decision signal calculation. The context explicitly labels confidence/lift as descriptive and non-probabilistic.

| Signal | Verdict |
|---|---|
| `below` | `underpriced` |
| `within` | `within_expected_range` |
| `above` | `overpriced` |
| no usable signals or conflicting signals | `insufficient_evidence` |

“Underpriced” and “overpriced” mean relative to the available references, not guaranteed value or a prediction of a completed sale. Module 1’s 90% conformal interval has marginal coverage, not a guarantee for this vehicle. Module 3 statistics describe observed advertised prices among verified comparables.

### Output schema

| Field | Type | Meaning |
|---|---|---|
| `status` | `str` | One of `underpriced`, `within_expected_range`, `overpriced`, `insufficient_evidence` |
| `seller_asking_price_eur` | `float \| None` | Validated ask or `None` |
| `model_comparison` | `dict` | `available`, `point_prediction_eur`, `point_prediction_kind`, `deviation_from_point_eur`, `prediction_interval_90_eur`, and `signal` |
| `comparable_comparison` | `dict` | `available`, `status_code`, validated `price_stats` (`n`, `median`, `p25`, `p75`) or `None`, and `signal` |
| `market_patterns_context` | `dict` | Module 2 status, brand, global and within-brand price pattern lists, metric scopes, and interpretation note |
| `decision_basis` | `list[str]` | Usable references: `module1_prediction_interval` and/or `module3_verified_comparables` |
| `reasons` | `list[str]` | Deduplicated validation, availability, or disagreement reason codes |

If an unexpected Module 4 exception escapes the service, `CarWiseService` returns a fallback with `status="insufficient_evidence"`, null comparison/context blocks, empty basis, `module4_evaluation_error`, and an `error` string. This exception shape is intentionally smaller than the normal result.

### Module 4 tests and limitations

`tests/test_deal_intelligence_service.py` exercises agreeing Module 1/3 signals, equality at interval/quartile boundaries, Module-1-only and Module-3-only decisions, conflicting signals, no references, invalid asks, Python/NumPy boolean rejection, malformed Module 1 intervals, Module 3 eligibility/statistics validation, exploratory-neighbor exclusion, Module 2 context-only behavior, invalid pattern metrics, and ask-minus-point deviation.

`tests/test_carwise_service.py` verifies that the deal result is added after the existing module outputs and that an unexpected Module 4 error does not crash the combined evaluation. Module 4 validates the four statistics it consumes (`n`, median, p25, p75); it does not revalidate every diagnostic field in Module 3’s larger `price_stats` mapping because those fields are not used in its comparison.

## 3. Data flow and integration

`CarWiseService.evaluate_vehicle()` executes Module 1 first, Module 3 second, Module 2 third, and Module 4 after the three independent results exist. The asking price is supplied through the separate `seller_asking_price_eur` keyword argument.

```mermaid
flowchart TD
    A[Vehicle mapping] --> B[CarWiseService feature-only mapping]
    B --> C[Module 1: feature builder, model, conformal]
    C --> C1[regression_result]
    B --> D[Module 3: SimilarListingFinder.query]
    D --> D1[comparative_result]
    A --> E[Module 2: MarketPatternsService allowlist and saved rules]
    E --> E1[market_patterns_result]
    F[seller_asking_price_eur separate keyword] --> G[Module 4: DealIntelligenceService]
    C1 --> G
    D1 --> G
    E1 --> G
    G --> H[deal_intelligence_result]
    C1 --> I[Combined CarWiseService response]
    D1 --> I
    E1 --> I
    H --> I
    F --> I
```

For Modules 1 and 3, `_feature_only_vehicle()` removes `price_eur`, `asking_price_eur`, and `seller_asking_price_eur` and applies their existing horsepower guard. Module 1’s feature builder also constructs its model columns from its configured feature lists and protects forbidden leakage fields. For Module 2, the original mapping is passed, but `_encode_vehicle()` forwards only recognized feature keys to cleaning and encoding. The ask is not passed to any of these analytical modules; Module 4 receives the scalar only after their results are computed.

Module 3 query exceptions are converted to a structured comparative error (`price_stats=None`, ineligible, empty neighbor frames), allowing the other results to continue. Module 2 initialization and query exceptions are logged and converted to a structured `market_patterns_result` error. Module 4 exceptions are also logged and converted to an insufficient-evidence fallback. The Module 1 prediction calculation itself occurs before these catches; an exception during that calculation still propagates from `evaluate_vehicle()`.

The combined response contains the unchanged `regression_result`, `comparative_result`, and `market_patterns_result` blocks, the additive `deal_intelligence_result`, and top-level `seller_asking_price_eur`. The top-level ask preserves the caller’s original value; Module 4’s copy is validated and may be `None`.

## 4. File change record

Git history and current `git status` were checked. Commit `41f5af0` (“Implement Module 2 market pattern retrieval”) records the Module 2 service files and initial CarWise service/integration files as additions. Current worktree status shows:

| File | Repository evidence | Responsibility |
|---|---|---|
| `src/services/market_patterns_service.py` | Added in `41f5af0`; no current status change | Load saved Module 2 rules and retrieve query-matched patterns |
| `tests/test_market_patterns_service.py` | Added in `41f5af0`; no current status change | Test preprocessing, matching, real saved rules, and result selection |
| `src/services/__init__.py` | Added in `41f5af0`; no current status change | Service-package docstring |
| `src/services/carwise_service.py` | Added in `41f5af0`; currently modified in worktree | Coordinate Module 1, Module 2, Module 3, and now Module 4; isolate Module 2/3/4 errors |
| `tests/test_carwise_service.py` | Added in `41f5af0`; currently modified in worktree | Service integration, leakage boundary, and failure-isolation tests |
| `src/services/deal_intelligence_service.py` | Untracked in current status | Validate evidence and produce the Module 4 verdict/context |
| `tests/test_deal_intelligence_service.py` | Untracked in current status | Unit tests for Module 4 decisions and validation |

The inspected upstream files `src/association_rules/prepare_transactions.py`, `src/association_rules/mine_rules.py`, `src/data/clean_and_normalize.py`, `src/data/schema.py`, `src/features/build_features.py`, and `src/similarity/finder.py` are not listed as changed in the current status. No commit for the current Module 4 service/test files appears in the queried history. This report does not change staging or commit anything.

## 5. Testing and validation evidence

Test files present in the repository cover the behaviors listed above. The following execution outputs are available from the implementation work in this conversation:

| Command | Recorded result | Scope/timing |
|---|---:|---|
| `uv run --offline python -m pytest tests/test_market_patterns_service.py tests/test_carwise_service.py -q` | 28 passed in 3.54s | Run during Module 2 implementation, before the two later Module 4 integration tests were added to `test_carwise_service.py` |
| `uv run --offline python -m pytest tests/test_deal_intelligence_service.py tests/test_carwise_service.py -q` | 54 passed in 3.07s | Run after the NumPy boolean validation fix; covers the Module 4 unit suite and current CarWise service tests, but not `test_market_patterns_service.py` |

No tests were run as part of this documentation task. These are recorded execution results, not inferred from test files. The complete current set of all three focused test files was not rerun as one command in the available execution record.

## 6. Engineering decisions and limitations

- **Saved rules instead of request-time mining:** FP-Growth is computationally expensive and changes category group definitions if run on a one-row input. Loading the saved, audited CSVs makes request-time matching deterministic and avoids training-time work in the serving path.
- **Descriptive patterns:** support, confidence, and lift quantify co-occurrence in the source population. They do not establish causality or the probability of an individual vehicle’s price band. Module 4 therefore carries patterns as context and never uses them to set the verdict.
- **Strict Module 3 eligibility:** Module 3 produces `price_stats` only with at least five positive prices among returned verified neighbors and relative IQR at or below its current cutoff (`0.2300707934983913`). Its status is `moderate` only when verified/priced counts and dispersion gates pass. Module 4 independently requires the eligibility flag, moderate status, and valid decision statistics. Exploratory rows do not contribute.
- **Conflicting references:** Module 1’s model interval and Module 3’s observed comparable IQR have different evidence bases. When their below/within/above signals disagree, Module 4 returns `insufficient_evidence` rather than silently choosing, averaging, or inventing a weighting scheme.
- **No objective value claim:** Module 1 predicts advertised asking prices; Module 3 summarizes observed advertised asking prices. Neither proves a completed transaction price or a vehicle’s objective worth.
- **Retrieval limits:** the default is three rules per scope/type, with near-duplicate suppression. Relevant lower-ranked rules can therefore be omitted. The country name/code alias map is finite; unrecognized values are omitted. `SNAPSHOT_YEAR` is fixed in shared schema code but is not stored in the Module 2 preparation audit, so changing that constant later would require care to preserve compatibility with already-mined rules.
- **Operational boundary:** Module 2, Module 3, and Module 4 failures are isolated at the service layer. A Module 1 prediction exception occurs before those catches and can still fail the overall evaluation.

## 7. Current development status and handover

**Implemented:** saved-rule Module 2 retrieval; independent Module 1/Module 3 evaluation; Module 4 comparison and verdict; and additive composition of their result blocks in `CarWiseService`.

**Integrated:** Module 2 and Module 4 are called by `CarWiseService.evaluate_vehicle()`. Their errors are represented separately, and existing Module 1/Module 3 result blocks remain intact.

**Tested:** focused Module 2/CarWise and Module 4/CarWise commands have recorded passing outputs as detailed above. A single final run spanning both Market Patterns and Deal Intelligence test files is not recorded.

**Still incomplete as of 6 December 2026:** the then-current Git status showed the Deal Intelligence implementation and its test file as untracked, while the service integration and CarWise tests were modified. The context document at that time still described Deal Intelligence as planned. These statements record the earlier handover state and are not a description of the present checkout.

At the time of this report, Negotiation Intelligence was outside its inspection scope. Its current implementation and evidence limits are summarized in the 8 December addendum above.
