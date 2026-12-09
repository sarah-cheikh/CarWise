# CarWise

CarWise is a used-car **advertised-price** decision-support project. It combines current price estimation, descriptive market patterns, comparable listings, conditional future-price projections, deal assessment, and negotiation support. Outputs are not transaction valuations or guarantees.

## Six-module workflow

**Estimate → Discover → Compare → Forecast → Decide → Negotiate**

1. **Price estimation** — HistGradientBoosting model and current-price conformal interval.
2. **Market pattern discovery** — saved FP-Growth itemsets and association rules; co-occurrence is not causation.
3. **Similar vehicle analysis** — recorded-attribute compatible comparables with verified/exploratory separation.
4. **Conditional price scenarios** — cross-sectional advertised-price projections under explicit age/mileage assumptions; not observed individual depreciation or a validated future-price forecast.
5. **Deal intelligence** — current asking-price comparison against model and comparable-listing evidence, plus a separate future ownership scenario.
6. **Negotiation intelligence** — buyer constraints, offer history, explanations, and reusable sessions over the existing analysis snapshot.

Shared data audit and preprocessing are in `notebooks/data_preparation/`. Academic module notebooks are in `notebooks/modules/` (01–06). See [architecture](docs/architecture.md) and [implementation notes](docs/IMPLEMENTATION_NOTES.md).

## M7 — Price Dynamics Research (Experimental)

M7 is an exploratory research extension, not a seventh implemented CareWise application module.

We investigated whether European used-car listing data could support the analysis of changes in advertised asking prices over time, including descriptive price-reduction analysis and potential future predictive modeling.

The research examined the D3 KTHESAT dataset, whose available price-history fields do not provide reliable dated, repeated observations for individual listings. We also examined a small Karoto sample of 18 German Peugeot 208 listing histories containing 35 dated price events.

The Karoto sample was small, selected from active listings, and outcome-stratified. It is therefore not representative of the wider market and cannot establish the general frequency of price reductions. The D3 dataset also lacks the longitudinal evidence required to establish when individual price changes occurred.

Consequently, the available evidence is insufficient for reliable predictive modeling or broader market conclusions. M7 remains experimental and separate from CareWise's six implemented modules, M1–M6. Its results constitute feasibility research, not a validated price-dynamics model.

## Current data and evaluation boundaries

The checkout uses D2 files under `data/`; D1 and D3 are not present. The target is asking price, not completed sale price. Processed D2 (`data/processed/d2_cleaned.parquet`) is the Module 1 pipeline source. Its 2,003,635 rows, 83 feed-error flags, and filtered seed-42 grouped split (1,402,648 / 300,241 / 300,663) reproduce the saved artifact. The separate raw file currently has 2,003,645 rows and 89 flags.

The historical test partition was reused for candidate and ablation comparisons; report its metrics as historical, not independent final performance. `scripts/evaluate_frozen_primary_resplit.py` evaluates one frozen configuration on a new deterministic grouped split and labels it a **post-selection sensitivity analysis**, not a pristine or external holdout. Existing metrics are preserved.

The Module 4 projection uses cross-sectional price relationships because the data does not provide reliable timestamped repeated prices linked to persistent vehicle identity. It has no future confidence interval and does not model inflation or market shocks. Module 5 keeps the current verdict separate from future outlook; Module 6 does not turn projected future loss into an automatic present-day discount.

## Setup

Use a supported Python environment, then install the declared project dependencies:

```powershell
python -m pip install -r requirements.txt
```

Run the test suite:

```powershell
python -m pytest
```

`mlxtend` is declared for FP-Growth mining. If it is unavailable locally, saved Module 2 artifacts can be inspected, but fresh mining and the associated tests cannot be claimed as executed. Do not substitute saved outputs for a new mining run.

## Service and application boundaries

`CarWiseService` loads and reuses the model, similarity pool, and Module 2 service; it returns Modules 1–5 evidence. `NegotiationSessionManager` reuses that analysis snapshot for Module 6 offers and explanations. A standalone Streamlit prototype is available under `app/` and currently uses mock data only. The backend PDF and reference-image services are documented in [backend reports and images](docs/backend_reports_and_images.md). The intended application journey is documented in [architecture](docs/architecture.md).

## Reports and figures

Report-ready PNG figures use the shared helper in `src/visualization/report_style.py` and 300 DPI exports under:

- `reports/figures/data_preparation/`
- `reports/figures/module_01/` through `module_06/`

Notebook outputs are exploratory/report artifacts. Review their data lineage and caveats before presenting them as independent validation.
