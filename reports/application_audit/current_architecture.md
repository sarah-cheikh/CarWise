# Current CareWise architecture

Source-grounded architecture; diagram does not claim a verified deployment.

## System architecture

```mermaid
flowchart LR
 U[User/browser] --> APP[Streamlit app/app.py]
 APP --> NAV[Navigation and session state]
 NAV --> ROUTER[Page renderer registry]
 ROUTER --> DASH[Dashboard/history]
 DASH --> OVERVIEW[Cached market overview]
 OVERVIEW --> POOL[(similarity_pool.parquet)]
 ROUTER --> MARKET[Market Associations explorer]
 MARKET --> RULES[(Pinned M2 tables and itemsets)]
 ROUTER --> FORM[New Vehicle Analysis form]
 FORM --> PREP[prepare_vehicle_submission]
 PREP --> JOB[Bounded background job manager]
 JOB --> M1[M1 saved HistGB model]
 M1 --> FAN{M1 succeeded}
 FAN --> M2[M2 saved-rule retrieval]
 FAN --> M3[M3 SimilarListingFinder]
 FAN --> M4[M4 conditional scenario]
 M2 --> M5[M5 deal assessment]
 M3 --> M5
 M4 -. separate future context .-> M5
 M1 --> M5
 M5 --> STORE[Session-scoped analysis record]
 M2 --> STORE
 M3 --> STORE
 M4 --> STORE
 STORE --> VIEWS[Overview and result pages]
 VIEWS --> M6[M6 session on page visit]
 M1 --> MODEL[(hgbr_primary.joblib)]
 M3 --> POOL
 M4 --> POOL
 M2 --> RULES
 M8[M8 development only] -. no serving path .-> APP
 M7[M7 exploratory only] -. no user page .-> APP
```

## User workflow

```mermaid
flowchart TD
 D[Dashboard] -->|Analyze vehicle| F[Vehicle form]
 D -->|Explore patterns| A[Market Associations / M2]
 D --> H[Analysis History]
 F --> V{Validate fields}
 V -->|invalid| F
 V -->|valid feature data + EUR ask| P[Queue M1]
 P --> C{M1 complete?}
 C -->|failed| E[Dependent stages fail]
 C -->|success| R[Queue M2, M3, M4 concurrently]
 R --> O[Overview/results update by status]
 O --> WAIT[Wait for M2/M3/M4 completion or failure]
 WAIT --> DEAL[M5 evidence synthesis]
 DEAL --> NEG[Open Negotiation to create M6 session]
 O --> PDF[Optional PDF export]
 O --> H
```

## Page → service → module

| Route (`app/pages`) | Service/data path | Module and main output |
|---|---|---|
| `dashboard.py` | `load_market_overview`, session store | Snapshot charts + recent analyses |
| `new_analysis.py` | `get_vehicle_catalog`, `start_live_analysis_job` | Input validation and staged M1–M5 run |
| `analysis_overview.py` | `summarize_live_analysis`, `PDFReportService` | Synthesis and PDF exports |
| `price_estimation.py` | `CarWiseService.estimate_price_from_bundle` | M1 price estimate/interval |
| `market_patterns.py` | `CarWiseService.get_market_patterns` → `MarketPatternsService.retrieve_patterns` | M2 vehicle-matched rules |
| `similar_vehicles.py` | `CarWiseService.find_comparables` → `SimilarListingFinder.query` | M3 verified/exploratory matches |
| `depreciation_forecast.py` | `DepreciationForecastingService.forecast` | M4 conditional scenarios |
| `deal_intelligence.py` | `DealIntelligenceService.evaluate_deal` | M5 status, evidence basis and reasons |
| `negotiation.py` | `NegotiationSessionManager` → M6 services | Buyer limits, offers and explanation |
| `market_associations.py` | `load_association_results`; saved M2 itemsets | Interactive M2 mining-results exploration |
| `analysis_history.py` | `get_live_analyses` | Session-only search/filter/reopen |

## Current module dependency map (M8 is not integrated)

```mermaid
flowchart LR
 X[Vehicle features] --> M1[M1]
 X --> M2[M2 lookup]
 X --> M3[M3]
 M1 --> M4[M4]
 ASK[Separate seller ask] --> M5[M5]
 M1 --> M5
 M3 --> M5
 M2 -. context only .-> M5
 M4 -. separate future outlook .-> M5
 M1 --> M6[M6]
 M3 --> M6
 M5 --> M6
 M2 -. descriptive context .-> M6
 M4 -. separate outlook .-> M6
 M8[M8: no current serving edge]
```

M5's current classification uses M1 interval and eligible M3 quartiles. M2 patterns are returned as context; M4 is explicitly separate from the current verdict. M6 snapshots the M1–M5 analysis; it does not rerun those modules or predict seller acceptance. M2's global explorer reads saved mining outputs, not a training job. M8/M7 are not in the current app graph.

## Proposed four-experience structure and module relationships

This is the requested future information architecture, not current navigation or implemented wiring.

```mermaid
flowchart LR
 MI[ A · Market Insights ] --> M2[M2 FP-Growth]
 VE[ B · Vehicle Evaluation ] --> M1[M1 advertised-price estimate]
 VE --> M3[M3 vehicle-similarity retrieval]
 VE --> M5[M5 deal assessment; valid ask required]
 VE -. conditional/non-blocking .-> M8[M8 Configuration A unusualness]
 ASK[Optional separate seller ask] -->|valid ask required| M5
 M3 --> SIM[Vehicle similarity results]
 M1 --> COMPAT{Verified compatible currency and market provenance for this comparison?}
 M3 --> COMPAT
 COMPAT -->|eligible evidence only| M5
 COMPAT -. no compatible price evidence .-> M5
 M2 -. descriptive context only .-> M5
 M8 -. optional comparable investigation after flag .-> M3
 M3 -. prohibited as anomaly-score input .-> M8
 NA[ C · Negotiation Assistant ] --> M6[M6 negotiation intelligence]
 ASK -->|valid original ask required| M6
 M3 --> SIM
 COMPAT -->|eligible evidence only| M6
 M5 -. supplementary context .-> M6
 M2 -. context, not bargaining proof .-> M6
 PS[ D · Price Scenarios ] --> M4[M4 conditional age/mileage scenarios]
 M1 --> M4
 M6 --> HIST[Explicit session and offer history]
```

The M8→M3 path represents optional investigation after a flag. It is one-way: M3 comparable evidence must not alter M8 scores or flags. M8 is optional and non-blocking; failure/unavailability does not stop M1/M3/M5. Configuration A (including `seller_country`) is the application candidate and excludes advertised price/ask; Configuration B is research-only. M8 requires an approved training-only threshold, a packaged fitted serving artifact and inference validation before deployment. M6 is an independent fourth experience. Full M6 requires a valid original seller ask; M1/M3 provide evidence and M5 is supplementary context. M3 similarity remains distinct from price-comparison eligibility: no cross-list price comparisons without verified compatible currency and market provenance, and seller country alone does not prove compatibility. Keep M6 session-scoped, with state loss on session/process loss or restart; generated language remains separate from analytical offer events.

```mermaid
flowchart TD
 START[Choose experience] --> A[Market Insights: explore population rules]
 START --> B[Vehicle Evaluation: enter vehicle facts]
 B --> PRICE[M1 + M3 vehicle analysis; optional M8 if deployable]
 PRICE --> ASK{Seller ask supplied?}
 ASK -->|valid ask| DEAL[M5 assessment using eligible price evidence]
 ASK -->|no| FEATURE[Feature-only results remain available]
 FEATURE --> NEGOPT[Feature-only results; M5 and full M6 unavailable without valid ask]
 DEAL --> NEG[C · Negotiation Assistant]
 START --> NEG
 NEG --> SESSION[Full M6: valid original ask; M1/M3 evidence; M5 supplementary]
 SESSION --> OFFER[Set constraints and evaluate typed offers]
 OFFER --> COPY[Separate editable suggested language]
 SESSION --> RESET[Close, preserve history, or confirmed reset]
 START --> D[Price Scenarios: M4 assumptions and support limits]
 PRICE --> COMPAT{Verified compatible currency and market provenance?}
 COMPAT -->|yes| PRICEOK[M3 price comparisons eligible]
 COMPAT -->|no| PRICEBAD[Insufficient price evidence; retain vehicle similarity]
 PRICEOK --> DEAL
 PRICEBAD --> DEAL
```

## Source references

Entry/registry: `app/app.py::main`, `PAGE_RENDERERS`, `STEP_PAGES`. Navigation: `app/utils/navigation.py::{PAGES,init_session_state,navigate_to}`; `app/components/{sidebar,workflow_navigation}.py`. Async jobs: `app/utils/backend.py::{prepare_vehicle_submission,start_live_analysis_job,poll_live_analysis_job,_run_analysis_job}`. Serving: `get_price_model_bundle`, `get_carwise_service`, `src/services/carwise_service.py::CarWiseService`. Module services: `src/services/market_patterns_service.py`, `depreciation_forecasting_service.py`, `deal_intelligence_service.py`, `negotiation_session_manager.py`, `negotiation_intelligence_service.py`, `negotiation_explanation_service.py`; M3 `src/similarity/finder.py::SimilarListingFinder`.
