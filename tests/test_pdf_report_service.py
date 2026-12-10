from __future__ import annotations

from copy import deepcopy
from io import BytesIO

import pandas as pd
import pytest
from pypdf import PdfReader

from src.services.pdf_report_service import PDFReportService


@pytest.fixture
def carwise_inputs():
    analysis = {
        "seller_asking_price_eur": 28_000.0,
        "regression_result": {
            "point_prediction_eur": 25_500.0,
            "point_prediction_kind": "conditional_median",
            "prediction_interval_90_eur": {"lower": 22_000.0, "upper": 31_000.0},
        },
        "comparative_result": {
            "status": "moderate evidence", "status_code": "moderate", "price_estimate_eligible": True,
            "price_stats": {"n": 5, "median": 25_000.0, "p25": 23_000.0, "p75": 27_000.0},
            "verified_neighbors": pd.DataFrame([
                {"id": "v1", "make_clean": "Volkswagen", "model_clean": "Golf", "version": "1.5 TSI",
                 "reg_year": 2022, "mileage_km": 34_000, "price_eur": 24_800, "distance": 0.08, "source_site": "site-a"},
                {"id": "v2", "make_clean": "Volkswagen", "model_clean": "Golf", "version": "1.5 TSI",
                 "reg_year": 2021, "mileage_km": 41_000, "price_eur": 25_200, "distance": 0.11, "source_site": "site-b"},
            ]),
            "exploratory_neighbors": pd.DataFrame([
                {"make_clean": "Volkswagen", "model_clean": "T-Roc", "reg_year": 2021,
                 "mileage_km": 48_000, "price_eur": 23_500, "distance": 0.22, "source_site": "site-c"},
            ]),
            "evidence": {"verified_returned": 2}, "reasons": [],
        },
        "market_patterns_result": {
            "status": "matched", "canonical_brand": "volkswagen",
            "global_price_patterns": [{
                "antecedents": ["age_band=2-3", "fuel_std=petrol"],
                "consequent": "price_band=20k-30k", "support": 0.12,
                "confidence": 0.72, "lift": 1.5, "metric_scope": "global",
            }],
            "within_brand_price_patterns": [], "global_non_price_patterns": [],
            "within_brand_non_price_patterns": [],
        },
        "depreciation_result": {
            "status": "available", "methodology": "cross_sectional_conditional_projection",
            "current_estimated_advertised_price_eur": 25_500,
            "assumptions": {
                "annual_mileage_km": 15_000, "annual_mileage_is_user_supplied": False,
                "age_support_source": "processed similarity pool 1st–99th percentile",
            },
            "forecasts": [{
                "forecast_horizon_years": 1, "projected_vehicle_age_years": 5,
                "projected_mileage_km": 49_000, "status": "estimated",
                "estimated_future_advertised_price_eur": 23_900,
                "estimated_depreciation_eur": 1_600, "unsupported_reasons": [],
            }],
            "uncertainty": None,
            "limitations": ["Conditional cross-sectional projection; not observed individual depreciation."],
        },
        "deal_intelligence_result": {
            "status": "overpriced", "seller_asking_price_eur": 28_000.0,
            "current_deal_assessment": {"status": "overpriced", "references_disagree": True},
            "model_comparison": {
                "available": True, "point_prediction_eur": 25_500.0,
                "prediction_interval_90_eur": {"lower": 22_000.0, "upper": 31_000.0}, "signal": "within",
            },
            "comparable_comparison": {
                "available": True, "signal": "above", "price_stats": {"n": 5, "median": 25_000.0},
            },
            "decision_basis": ["module1_prediction_interval", "module3_verified_comparables"],
            "reasons": ["module1_module3_conflicting_signals"],
            "future_ownership_outlook": {"status": "available", "limitations": ["No guaranteed resale value."]},
        },
    }
    vehicle = {
        "make": "Volkswagen", "model": "Golf", "reg_year": 2022, "trim": "1.5 TSI Style",
        "mileage_km": 34_000, "fuel": "Petrol", "transmission": "Manual", "seller_country": "DE",
    }
    session = {
        "session_id": "session-123", "status": "active",
        "buyer_constraints": {"max_budget_eur": 27_000, "target_price_eur": 25_000, "region": "DE"},
        "negotiation_report": {
            "negotiation_position": {
                "seller_asking_price_eur": 28_000.0,
                "module1": {"point_prediction_eur": 25_500.0, "signal": "within"},
                "module3": {"available": True, "median_eur": 25_000, "signal": "above"},
                "verdict": {"status": "overpriced", "references_disagree": True},
            },
            "negotiation_arguments": [{
                "type": "lower_priced_verified_listing", "neighbor_id": "v1",
                "observed_asking_price_eur": 24_800,
                "evidence_source": "comparative_result.verified_neighbors",
            }],
            "evidence_limitations": ["Model and comparable signals do not fully agree."],
        },
        "offer_history": [
            {"sequence": 1, "offer_kind": "buyer_initial_offer", "offer_eur": 24_000,
             "evaluation": {"budget_status": "within_budget", "comparable_status": "below_comparable_p25",
                            "module1_interval_status": "within_module1_interval", "explanation": "Buyer opening offer."}},
            {"sequence": 2, "offer_kind": "seller_counteroffer", "offer_eur": 26_500,
             "evaluation": {"budget_status": "within_budget", "comparable_status": "within_comparable_iqr",
                            "module1_interval_status": "within_module1_interval", "explanation": "Seller counteroffer."}},
        ],
        "latest_offer_evaluation": {
            "offer_kind": "seller_counteroffer", "offer_eur": 26_500,
            "budget_status": "within_budget", "comparable_status": "within_comparable_iqr",
            "module1_interval_status": "within_module1_interval",
        },
        "latest_explanation": {
            "suggested_approach": {"recommendation": "Ask whether the seller has flexibility.",
                                   "buyer_affordability": "Within the buyer's stated budget."},
            "evidence_limitations": ["No transaction-price evidence is available."],
        },
    }
    return analysis, vehicle, session


def _read_pdf(data: bytes) -> str:
    reader = PdfReader(BytesIO(data))
    assert reader.pages
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def test_all_three_reports_are_readable_and_use_existing_results(carwise_inputs):
    analysis, vehicle, session = carwise_inputs
    service = PDFReportService()

    full = service.generate_full_analysis_report(analysis, vehicle, negotiation_session=session)
    buyer = service.generate_buyer_summary_report(analysis, vehicle)
    negotiation = service.generate_negotiation_report(analysis, vehicle, session)

    full_text = _read_pdf(full)
    buyer_text = _read_pdf(buyer)
    negotiation_text = _read_pdf(negotiation)
    assert "1. Price Estimation" in full_text
    assert "2. Vehicle Market Matches" in full_text
    assert "3. Similar Vehicles" in full_text
    assert "4. Price Scenarios" in full_text
    assert "5. Deal Assessment" in full_text
    assert "6. Negotiation Assistant" in full_text
    assert "Module 1" not in full_text and "Module 6" not in full_text
    assert "1st–99th percentile" in full_text
    assert "28,000 EUR" in full_text
    assert "25,500 EUR" in full_text
    assert "Buyer Summary" in buyer_text
    assert "Negotiation Report" in negotiation_text


def test_buyer_report_preserves_conflicting_evidence_and_seller_ask_label(carwise_inputs):
    analysis, vehicle, _ = carwise_inputs
    text = _read_pdf(PDFReportService().generate_buyer_summary_report(analysis, vehicle))

    assert "Seller advertised asking price" in text
    assert "28,000 EUR" in text
    assert "Estimated advertised market price" in text
    assert "25,500 EUR" in text
    assert "different price signals" in text.lower()
    assert "references disagree" in text.lower()


def test_reference_image_is_explicitly_labelled_and_source_attributed(carwise_inputs):
    analysis, vehicle, _ = carwise_inputs
    image = {
        "image_url": "https://images.example/golf.jpg",
        "source_url": "https://source.example/listing-page",
        "provider": "CarsXE", "classification": "reference", "retrieval_status": "available",
        "source_metadata": {"mime": "image/jpeg", "license": "cc_attribute"},
    }

    text = _read_pdf(PDFReportService().generate_buyer_summary_report(analysis, vehicle, image_result=image))

    assert "Representative model image" in text
    assert "not the actual listing vehicle" in text
    assert "Image source" in text
    reader = PdfReader(BytesIO(PDFReportService().generate_buyer_summary_report(analysis, vehicle, image_result=image)))
    assert any("https://source.example/listing-page" in str(annotation.get_object())
               for page in reader.pages for annotation in (page.get("/Annots") or []))


def test_negotiation_report_keeps_complete_offer_history_in_sequence(carwise_inputs):
    analysis, vehicle, session = carwise_inputs
    text = _read_pdf(PDFReportService().generate_negotiation_report(analysis, vehicle, session))

    assert "Buyer constraints and preferences" in text
    assert "27,000" in text and "25,000" in text
    assert "buyer_initial_offer" in text
    assert "seller_counteroffer" in text
    assert "24,000 EUR" in text
    assert "26,500 EUR" in text
    assert text.index("buyer_initial_offer") < text.index("seller_counteroffer")
    assert "within_budget" in text
    assert "Ask whether the seller has flexibility." in text


def test_incomplete_analysis_and_empty_history_are_reported_without_inference():
    service = PDFReportService()
    analysis = {"seller_asking_price_eur": 19_000, "regression_result": None}
    vehicle = {"make": "Toyota", "model": "Yaris"}
    session = {"status": "active", "buyer_constraints": {}, "offer_history": []}

    full_text = _read_pdf(service.generate_full_analysis_report(analysis, vehicle))
    negotiation_text = _read_pdf(service.generate_negotiation_report(analysis, vehicle, session))

    assert "No result was supplied for this section" in full_text
    assert "No matching market patterns" not in full_text
    assert "No offer events were recorded" in negotiation_text
    assert "No offer has been submitted" in negotiation_text


def test_pdf_can_be_written_to_caller_path(tmp_path, carwise_inputs):
    analysis, vehicle, _ = carwise_inputs
    output = tmp_path / "nested" / "buyer.pdf"

    result = PDFReportService().generate_buyer_summary_report(analysis, vehicle, output_path=output)

    assert output.read_bytes() == result
    assert result.startswith(b"%PDF-")
    assert result.rstrip().endswith(b"%%EOF")


def test_report_generation_does_not_mutate_analysis_or_negotiation_session(carwise_inputs):
    analysis, vehicle, session = carwise_inputs
    before_patterns = deepcopy(analysis["market_patterns_result"])
    before_deal = deepcopy(analysis["deal_intelligence_result"])
    before_vehicle = deepcopy(vehicle)
    before_history = deepcopy(session["offer_history"])
    before_constraints = deepcopy(session["buyer_constraints"])
    before_neighbors = analysis["comparative_result"]["verified_neighbors"].copy(deep=True)

    service = PDFReportService()
    service.generate_full_analysis_report(analysis, vehicle, negotiation_session=session)
    service.generate_buyer_summary_report(analysis, vehicle)
    service.generate_negotiation_report(analysis, vehicle, session)

    assert analysis["market_patterns_result"] == before_patterns
    assert analysis["deal_intelligence_result"] == before_deal
    assert vehicle == before_vehicle
    assert session["offer_history"] == before_history
    assert session["buyer_constraints"] == before_constraints
    pd.testing.assert_frame_equal(analysis["comparative_result"]["verified_neighbors"], before_neighbors)


@pytest.mark.parametrize(
    "analysis,vehicle,session,error",
    [
        (None, {}, {}, TypeError),
        ({}, None, {}, TypeError),
        ({}, {}, None, TypeError),
    ],
)
def test_report_methods_validate_required_mappings(analysis, vehicle, session, error):
    service = PDFReportService()
    if analysis is None or vehicle is None:
        with pytest.raises(error):
            service.generate_full_analysis_report(analysis, vehicle)
    with pytest.raises(error):
        service.generate_negotiation_report(analysis, vehicle, session)
