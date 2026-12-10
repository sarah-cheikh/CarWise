# Backend PDF Reports and Vehicle Image Metadata

The backend-only `VehicleImageService` and `PDFReportService` do not import Streamlit or alter the analysis modules. They consume the result mapping returned by `CarWiseService.evaluate_vehicle()` and, for negotiation reporting, the session mapping returned by `NegotiationSessionManager`.

## Services and inputs

- `src/services/vehicle_image_service.py` retrieves representative model-image URLs and source metadata from CarsXE. It does not fetch image bytes.
- `src/services/pdf_report_service.py` generates full analysis, buyer summary, and negotiation PDFs from existing result mappings. It does not run models, recompute predictions, or mutate those mappings.
- `CarWiseService.evaluate_vehicle()` supplies `regression_result`, `comparative_result`, `market_patterns_result`, `depreciation_result`, `deal_intelligence_result`, and `seller_asking_price_eur` (Modules 1–5).
- `NegotiationSessionManager.create_session()` supplies a session with `buyer_constraints`, `negotiation_report`, `latest_offer_evaluation`, `latest_explanation`, and ordered `offer_history` (Module 6).
- Vehicle identity/specifications are passed as the same feature mapping used for the CarWise evaluation.

## CarImages configuration and use

The implemented provider is CarImages (`carimagesapi.com`), not CarsXE. Copy `.env.example` to a local `.env` and set `CARIMAGES_API_KEY`, or configure that variable through the deployment environment/secret manager. `app/app.py` attempts to load `.env` through `python-dotenv` when available; the service itself reads process environment variables. For deployment, setting environment variables directly is the reliable option. Never place a real key in source control. `CARIMAGES_CACHE_TTL_SECONDS` controls successful metadata cache duration (default: 3,600 seconds; `0` disables caching). `CARIMAGES_CACHE_DIR` optionally selects the cache directory; otherwise metadata is cached below the current user's cache directory. Cache files contain no credential and are ignored by Git when stored in a repository `.cache/` directory.

```python
from src.services.vehicle_image_service import VehicleImageService

vehicle = {"make": "Volkswagen", "model": "Golf", "reg_year": 2022, "trim": "1.5 TSI"}
image_result = VehicleImageService().get_reference_image(vehicle)
```

The result is a dictionary with `image_url`, `thumbnail_url`, `source_url`/`context_url`, `provider`, `classification`, normalized `vehicle` identity, `retrieval_status`, `failure_reason`, `source_metadata`, and retrieval time. CarsXE images always use classification `reference`. Missing keys, missing vehicle identity, empty responses, and request failures return a predictable placeholder result without exposing the API key. HTTP failures are not cached. Cache entries are keyed by make, model, year, and trim, expire after the configured duration, and are discarded if expired or malformed.

CarImages returns a redirect to a temporary image URL; the service resolves reference-image metadata and does not download image bytes. The service does not currently call the CarsXE API.

**Reference images are not photographs of the assessed listing vehicle.** The service returns links and source metadata only; it does not download, embed, or redistribute images. The PDF includes an explicit representative-image label and source links when metadata is supplied. Verify applicable image rights before use or redistribution.

## PDF report generation

`PDFReportService` returns PDF bytes from each method and can also write them to a caller-provided path. It formats the values supplied by the existing services; it does not infer missing results.

```python
from src.services.pdf_report_service import PDFReportService

reports = PDFReportService()
full_pdf = reports.generate_full_analysis_report(
    analysis_snapshot, vehicle_features,
    negotiation_session=session_state, image_result=image_result,
    output_path="output/carwise_full_report.pdf",
)
buyer_pdf = reports.generate_buyer_summary_report(
    analysis_snapshot, vehicle_features, image_result=image_result,
)
negotiation_pdf = reports.generate_negotiation_report(
    analysis_snapshot, vehicle_features, session_state, image_result=image_result,
)
```

- **Full analysis:** Modules 1–5 and optional Module 6 session details, plus vehicle, asking price, evidence gaps, and interpretation limits. If no session is supplied, Module 6 is clearly marked as omitted.
- **Buyer summary:** price estimate/interval when present, current market positioning, comparable listings, Module 5 evidence, risks, and the separate Module 4 future outlook.
- **Negotiation:** buyer-defined constraints, saved Module 6 assessment and explanation, affordability fields, recommendations/rationale, and the complete offer history in sequence order. No offer events are fabricated.

PDFs use A4 pages, CarWise navy/teal styling, headers, page numbers, and generation dates. Asking prices are labeled as seller-advertised prices; estimates and intervals appear only when supplied. Comparables remain listing references; association is not described as causation; future projections remain conditional cross-sectional estimates, not guaranteed resale values. Missing or incomplete module results are identified. Conflicting signals and source metadata are preserved in the report content.

## Future API/frontend integration

A future API handler can call `VehicleImageService` explicitly, pass its metadata to one of the PDF methods, and return the PDF bytes as a download response. These interfaces do not depend on Streamlit, and the PDF service does not make external image requests. A frontend should label reference images as representative, preserve attribution links, and avoid implying that they show the exact vehicle or its condition.
