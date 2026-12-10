# CarWise

CarWise is a used-car advertised-listing decision-support application. It brings together supervised asking-price estimation, descriptive market-pattern discovery, comparable listings, conditional price scenarios, deal evidence, and negotiation preparation. It helps users inspect the evidence behind a listing; it does not estimate a verified transaction price or guarantee an outcome.

## Application experiences

The Streamlit sidebar has four main experiences, in this order:

1. **Market Insights** — explore saved FP-Growth association rules, including support, confidence, and lift, and inspect vehicle-specific market patterns. These are descriptive co-occurrences, not causal relationships.
2. **Vehicle Evaluation** — evaluate a vehicle with or without a seller asking price. The workflow brings together M1 price estimation, M2 contextual patterns, M3 similar listings, M4 conditional scenarios, and M5 deal assessment when a valid asking price is supplied. M8 may return an optional experimental unusualness score.
3. **Negotiation Assistant** — prepare and review offers using an analysis with a valid EUR seller asking price and available M1/M3 evidence. Session state is scoped to the current browser session.
4. **Price Scenarios** — explore conditional advertised-price scenarios under selected ownership-duration and annual-mileage assumptions.

## Modules and academic positioning

| Module | Method and role | Boundary |
|---|---|---|
| **M1** | Supervised HistGradientBoosting advertised-price estimation with a saved conformal interval | Estimates advertised listing prices, not transaction prices; intervals are not individual guarantees. |
| **M2** | FP-Growth association-pattern discovery; the project's principal unsupervised contribution | Rules describe co-occurrence and do not establish causation or an individual vehicle's price. |
| **M3** | Similar vehicle listing retrieval and descriptive comparable evidence | Similarity is not a probability; price summaries require eligible evidence and compatible price provenance. |
| **M4** | Conditional price scenarios using projected age and mileage | Cross-sectional scenarios, not observed individual depreciation or validated future-price predictions. |
| **M5** | Evidence-based deal assessment using available M1/M3 evidence | Requires a valid seller asking price; no observed deal-outcome validation. |
| **M6** | Negotiation assistance, offer-event tracking, and suggested language | Full sessions require a valid seller asking price. Seller response, acceptance, and negotiation savings have not been validated. |
| **M8** | Experimental Isolation Forest vehicle and listing-context unusualness score (Configuration A, including seller country) | Optional, score-only, excludes advertised price, and has no serving threshold or flag. A higher score means greater unusualness relative to the training reference; it is not a probability or evidence of fraud, overpricing, incorrect details, or a mechanical problem. |

M2 is the principal unsupervised contribution. M8 is an additional experimental unsupervised component. M1 is complementary supervised estimation; M3–M6 support decision intelligence. M7 price-dynamics work is exploratory research and is not part of the application workflow.

## Architecture and technologies

The application is built with Python and Streamlit. UI pages in `app/` use adapters in `app/utils/` to call services in `src/services/`. Shared feature construction, normalization, model evaluation, association-rule mining, and similarity retrieval live under `src/`. The saved M1 model and M8 inference artifact are loaded from `models/`; M2 serving reads a pinned set of saved rule tables rather than mining rules during a user request. Streamlit session state holds evaluation and negotiation workflow state; there is no durable application database.

## Setup

Use **Python 3.11.18** for the serialized model artifacts. The compatible M8 artifact was prepared and validated with the exact dependency versions in `requirements-carwise-constraints.txt`. The general `requirements.txt` retains broad project dependency ranges; install using the constraints file so artifact-related packages match the validated environment.

Windows PowerShell, from the repository root:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt -c requirements-carwise-constraints.txt
git lfs install
git lfs pull
```

The constraints capture the versions recorded when the compatible M8 artifact was built. They do not make arbitrary Python versions compatible: use Python 3.11.18. Revalidate serialized model loading before changing these constraints or the Python runtime. The application can run without the optional M8 artifact, but it will show M8 as unavailable.

## Runtime artifacts

The application expects these repository files:

- `models/hgbr_primary.joblib` — fitted M1 bundle.
- `data/processed/similarity_pool.parquet` — M3 retrieval pool and related vehicle context.
- `reports/experiments/module2-market-patterns-dev-v2-20261208T155000Z/tables/` — saved M2 rule and itemset tables.
- `reports/experiments/module2-market-patterns-dev-v2-20261208T155000Z/preparation_audit.json` — M2 preparation metadata.
- `models/module8_configuration_a_v1_carwise_sklearn_1_9_1.joblib` — optional compatible M8 Configuration A artifact. The older `module8_configuration_a_v1.joblib` is not the application runtime artifact.

Large approved parquet files are stored with Git LFS. After cloning, run `git lfs pull`; Git LFS pointer text is not usable data. Other data files support training, evaluation, or exploratory research and are not needed for the ordinary app workflow. Locally available D1 and D3 research files vary by checkout and are not application runtime inputs; their presence does not imply that they are tracked or redistributed with the project.

## Run CareWise

```powershell
python -m streamlit run app/app.py
```

Optional representative-image metadata uses the CarImages service. Set `CARIMAGES_API_KEY` in the process environment or in a local `.env` file (copy `.env.example`; never commit a real credential). The app loads `.env` when `python-dotenv` is installed. Optional cache settings are `CARIMAGES_CACHE_TTL_SECONDS` (default 3,600) and `CARIMAGES_CACHE_DIR`. Image lookup is not required for analysis.

Vehicle Evaluation accepts vehicle characteristics without an asking price. M5 and the full M6 negotiation workflow require a valid EUR asking price. Currency provenance is unresolved; seller country alone does not establish price compatibility. If compatible market/currency evidence is unavailable, price-based comparable, deal, or negotiation evidence must be treated as insufficient rather than inferred through an undocumented conversion.

## Tests

Run focused tests or the full discovered suite from the repository root:

```powershell
python -m pytest tests/test_module8_inference_artifact.py tests/test_module8_optional_integration.py
python -m pytest
```

The first command focuses on M8 artifact input behavior and optional backend integration. A focused pass is not evidence that the full project suite passes. Some research tests require optional datasets or environment-specific tools; report skips and missing dependencies with exact counts.

## Data provenance and scientific limitations

CareWise works with advertised listing prices. The principal D2 AutoScout24 working data is a listing dataset; advertised prices are not verified sale prices. Dataset lineage, preprocessing decisions, frozen experiment populations, and limitations are documented in `data/README.md`, `docs/`, and the experiment metadata. D1/D3/M7 research inputs are separate from the application runtime; local copies may be ignored or untracked and should not be assumed available from a clean clone.

Additional boundaries:

- M1's estimate and interval do not establish a transaction value or guarantee coverage for an individual vehicle.
- M2 association rules are descriptive and do not show cause and effect.
- M3 vehicle similarity and price-comparison eligibility are separate. Price quartiles/comparisons require verified compatible price and market provenance; the project has not established currency conversion provenance.
- M4 scenarios are conditional cross-sectional estimates, not future resale predictions.
- M5 has no observed deal-outcome validation. M6 has no observed seller-response, acceptance, or savings validation; suggested offers are not proven optimal or likely to be accepted.
- M8 has no ground-truth anomaly labels and no approved threshold. Its score is not an anomaly probability, fraud detector, or overpricing assessment.
- The project does not establish causal effects, actual savings, or negotiation outcomes.

## Screenshots

Final presentation screenshots have not yet been added. Suggested captures:

- `[Placeholder: Market Insights rule exploration]`
- `[Placeholder: Vehicle Evaluation overview]`
- `[Placeholder: Negotiation Assistant session]`
- `[Placeholder: Price Scenarios controls and chart]`

## Further documentation

- [Current architecture](docs/architecture.md)
- [Implementation notes](docs/IMPLEMENTATION_NOTES.md)
- [Backend reports and vehicle images](docs/backend_reports_and_images.md)
- [Data notes](data/README.md)
