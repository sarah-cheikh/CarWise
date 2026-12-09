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

The Streamlit application is in `app/`; the reusable analysis and reporting services are in `src/services/`. Data preparation and module notebooks are retained under `notebooks/`. See [architecture](docs/architecture.md), [implementation notes](docs/IMPLEMENTATION_NOTES.md), and [backend reports and images](docs/backend_reports_and_images.md).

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

## Setup and run the Streamlit app

Use Python 3.11 from the repository root (`python --version` should report 3.11.x). On Windows PowerShell, create and activate an isolated environment, then install the declared dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m streamlit run app/app.py
```

For another operating system, activate `.venv` using that platform's command and run the same `pip install` and Streamlit commands.

The live analysis workflow requires these repository artifacts:

- `models/hgbr_primary.joblib` — saved Module 1 model bundle.
- `data/processed/similarity_pool.parquet` — Module 3 retrieval pool.
- `reports/experiments/module2-market-patterns-dev-v2-20261208T155000Z/tables/` and `preparation_audit.json` — saved Module 2 pattern tables and metadata.

Parquet files use Git LFS. After cloning, install Git LFS and run `git lfs pull`; a small text pointer is not the dataset. The processed D2 source file is used by research and evaluation workflows and is not loaded by the live Streamlit analysis service.

The application keeps successful analyses in the current Streamlit session; it does not persist them to a database. PDF downloads are generated by `PDFReportService` from the saved result. `VehicleImageService` is available as a backend service but is not required for the main analysis workflow.

Run the complete test suite after installing requirements:

```powershell
python -m pytest
```

`mlxtend` is required for fresh Module 2 FP-Growth mining. Serving reads the committed Module 2 tables; that does not replace the dependency when running mining code or its tests.

## Environment variables

The core price analysis, comparable retrieval, market patterns, deal assessment, depreciation scenarios, negotiation workflow, and PDF export need no API key. Optional reference-image metadata uses CarsXE:

- `CARSXE_API_KEY` — optional CarsXE credential.
- `CARSXE_CACHE_TTL_SECONDS` — successful metadata cache duration; defaults to 86,400 seconds.
- `CARSXE_CACHE_DIR` — optional local cache directory.

See `.env.example`. The service reads process environment variables and does not load `.env` files or `st.secrets` itself. Set the values in the shell or deployment process environment. If using Streamlit secrets, deployment configuration must expose them as environment variables. Never commit real credentials.

## Current application boundaries and limitations

`CarWiseService` loads the saved Module 1 model, Module 3 similarity pool, and saved Module 2 patterns. `NegotiationSessionManager` consumes the analysis snapshot for Module 6. Asking price is passed separately from model features. The current Streamlit form does not pass a listing-group ID to exclude an exact source listing from retrieval; when a submitted vehicle is itself in the pool, it can appear among its own comparables. Country names supplied by the form also do not match the pool's ISO country codes, reducing similarity feature coverage. Comparable-price statistics are produced from verified neighbors, but they have not received independent external verification. These limitations must be disclosed and should not be hidden by the UI.

The model estimates advertised listing prices, not transaction prices. Its 90% interval describes historical marginal coverage and is not an individual guarantee. Module 4 scenarios are conditional cross-sectional projections, not observed depreciation or validated future prices. Market patterns show associations, not causal effects. The negotiation service does not estimate seller reservation prices or acceptance probabilities.

## Reports and figures

Report-ready PNG figures use the shared helper in `src/visualization/report_style.py` and 300 DPI exports under:

- `reports/figures/data_preparation/`
- `reports/figures/module_01/` through `module_06/`

Notebook outputs are exploratory/report artifacts. Review their data lineage and caveats before presenting them as independent validation.
