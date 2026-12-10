# CareWise Application Architecture

This document describes the current Streamlit application and service wiring. It supersedes older six-module and pre-frontend architecture notes elsewhere in the repository; those files should be read as historical records.

## Four main experiences

```mermaid
flowchart TD
  User --> MI[Market Insights]
  User --> VE[Vehicle Evaluation]
  User --> NA[Negotiation Assistant]
  User --> PS[Price Scenarios]

  MI --> M2[M2 saved FP-Growth patterns]
  VE --> M1[M1 supervised estimate]
  VE --> M2
  VE --> M3[M3 similar listings]
  VE --> M4[M4 conditional scenarios]
  VE --> M5[M5 deal assessment]
  VE -. optional, non-blocking .-> M8[M8 experimental score only]
  NA --> M6[M6 negotiation session]
  NA -. evidence .-> M1
  NA -. evidence .-> M3
  NA -. supplementary .-> M5
  PS --> M4
```

The sidebar order is Market Insights, Vehicle Evaluation, Negotiation Assistant, and Price Scenarios. Vehicle Evaluation includes Dashboard/overview, new analysis, history/reopening, and contextual analysis destinations. M8 has no separate page or navigation entry. M7 is exploratory research and is not connected to application navigation.

## Application and service flow

`app/app.py` initializes Streamlit state, draws the sidebar and contextual navigation, and dispatches to existing page renderers. Pages call adapters in `app/utils/backend.py`; analytical services live under `src/services/` and evaluation utilities under `src/evaluation/`.

```mermaid
flowchart LR
  Form[New Analysis form] --> Backend[app/utils/backend.py]
  Backend --> M1[M1 price bundle]
  Backend --> M2[M2 saved rule tables]
  Backend --> M3[M3 similarity pool]
  Backend --> M4[M4 scenarios]
  Backend --> M5[M5 deal assessment]
  Backend -. independent optional stage .-> M8[M8 Configuration A artifact]
  Backend --> Snapshot[Session-scoped evaluation snapshot]
  Snapshot --> Overview[Vehicle Evaluation overview]
  Snapshot --> History[Analysis History]
  Snapshot --> Negotiation[M6 Negotiation Assistant]
  Snapshot --> Scenarios[Price Scenarios]
```

The analysis adapter submits core stages and M8 as separate work. M8 status is stored separately from core module status so an unavailable or failed M8 score does not make the M1–M6 evaluation partial or failed. The current M8 artifact path is `models/module8_configuration_a_v1_carwise_sklearn_1_9_1.joblib`; loading uses the fitted preprocessing and forest and returns a continuous score only. It does not use asking price or currency and applies no threshold or flag.

## Runtime artifacts

- `models/hgbr_primary.joblib` — fitted M1 model bundle.
- `data/processed/similarity_pool.parquet` — M3 reference listings and related vehicle context.
- `reports/experiments/module2-market-patterns-dev-v2-20261208T155000Z/tables/` — pinned M2 tables used by Market Insights and evaluation.
- `reports/experiments/module2-market-patterns-dev-v2-20261208T155000Z/preparation_audit.json` — M2 preparation evidence.
- `models/module8_configuration_a_v1_carwise_sklearn_1_9_1.joblib` — optional M8 artifact; app remains usable when unavailable.

The data files are stored through Git LFS where configured. A fresh checkout must retrieve LFS objects rather than use pointer files. D1/D3 research inputs and M7 outputs are not runtime dependencies and may not be present in a clean clone.

## Evidence and input boundaries

- M1 estimates advertised asking prices, not transaction prices. Its interval is not an individual guarantee.
- M2 FP-Growth rules describe association/co-occurrence, not causality. M2 is the principal unsupervised contribution.
- M3 similarity and price-comparison eligibility are distinct. Do not produce cross-listing price summaries unless compatible currency and market provenance are verified; seller country alone does not prove currency compatibility.
- M4 is conditional cross-sectional price scenario analysis, not validated future depreciation.
- M5 requires a valid seller asking price and has no observed deal-outcome validation.
- Full M6 negotiation sessions require a valid seller asking price. M6 can use M1/M3 evidence with M5 as supplementary context; generated language is distinct from analytical evidence. Seller response, offer acceptance, and savings have not been validated.
- M8 Configuration A includes seller country, excludes advertised price, and reports vehicle/listing-context unusualness relative to the fitted reference. It has no approved serving threshold or ground-truth anomaly labels.
- Currency provenance is unresolved. If price compatibility is unavailable, show insufficient price evidence while retaining valid non-price vehicle information. No currency conversion is implemented or assumed.

## Session behavior

Evaluation and negotiation state are held in Streamlit session state, not a durable database. Closing/resetting or losing session state affects the available local history; the app does not promise durable history across browser sessions or process restarts. The backend preserves snapshot schema compatibility for existing records.
