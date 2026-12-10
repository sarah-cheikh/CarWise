"""Shared UI constants, palette, workflow metadata, and canonical form options."""

from __future__ import annotations

from typing import Any

COLORS: dict[str, str] = {
    "primary_navy": "#14263D",
    "secondary_navy": "#203A56",
    "teal": "#14B8A6",
    "teal_dark": "#0D9488",
    "teal_soft": "#F0FDFA",
    "light_bg": "#F5F7FA",
    "white": "#FFFFFF",
    "main_text": "#172B4D",
    "body_text": "#334155",
    "secondary_text": "#64748B",
    "border": "#E2E8F0",
    "grid": "#F1F5F9",
    "warning": "#D97706",
    "warning_bg": "#FEF5E7",
    "danger": "#DC2626",
    "danger_bg": "#FDECEC",
    "success": "#197A5B",
    "success_bg": "#E6F6F0",
}

WORKFLOW_STAGES: list[dict[str, str]] = [
    {
        "step": "1",
        "key": "price_estimation",
        "label": "Price Estimate",
        "full_name": "Price Estimation",
        "description": "Estimated advertised price and historical 90% prediction interval",
    },
    {
        "step": "2",
        "key": "market_patterns",
        "label": "Vehicle Market Matches",
        "full_name": "Vehicle Market Matches",
        "description": "Observed listing co-occurrence patterns (non-causal context)",
    },
    {
        "step": "3",
        "key": "similar_vehicles",
        "label": "Similar Cars",
        "full_name": "Similar Vehicles",
        "description": "Confirmed comparables separated from incomplete listings",
    },
    {
        "step": "4",
        "key": "depreciation_forecast",
        "label": "Price Scenarios",
        "full_name": "Price Scenarios",
        "description": "Conditional cross-sectional scenarios under mileage assumptions",
    },
    {
        "step": "5",
        "key": "deal_intelligence",
        "label": "Deal Assessment",
        "full_name": "Deal Assessment",
        "description": "Asking price assessed against model and comparable evidence",
    },
    {
        "step": "6",
        "key": "negotiation",
        "label": "Negotiation",
        "full_name": "Negotiation Assistant",
        "description": "Evidence-backed talking points, offer evaluation, and history",
    },
]

FORM_OPTIONS: dict[str, Any] = {
    "fuel_types": [
        "Diesel",
        "Petrol",
        "Hybrid",
        "Plug-in Hybrid",
        "Electric",
        "LPG",
        "CNG",
        "Hydrogen",
        "Ethanol",
        "Not specified",
    ],
    "transmissions": [
        "Automatic",
        "Manual",
        "Semi-Automatic",
        "Not specified",
    ],
    "body_types": [
        "Sedan",
        "Estate / Wagon",
        "SUV / Crossover",
        "Hatchback",
        "Coupe",
        "Convertible",
        "MPV / Van",
        "Commercial Van",
        "Not specified",
    ],
    "drivetrains": [
        "Not specified",
        "FWD",
        "RWD",
        "AWD / 4x4",
    ],
    "accident_history": [
        "Not specified",
        "No accidents reported",
        "Minor cosmetic repair",
        "Prior accident repaired",
    ],
    "service_history": [
        "Not specified",
        "Full authorized service history",
        "Partial service history",
        "Independent workshop records",
    ],
    "countries": [
        "Not specified",
        "Germany",
        "France",
        "Netherlands",
        "Belgium",
        "Austria",
        "Italy",
        "Spain",
        "Poland",
        "Switzerland",
    ],
}

REASON_LABELS: dict[str, str] = {
    "module1_unavailable": "Model price estimate was unavailable.",
    "module1_invalid_point_prediction": "Model point estimate was invalid.",
    "module1_invalid_prediction_interval": "Model 90% prediction interval was unavailable.",
    "module3_unavailable": "Similar-listing comparison was unavailable.",
    "module3_price_reference_ineligible": "Not enough confirmed similar listings with valid, consistent prices were available for a comparable-price benchmark.",
    "module3_invalid_price_stats": "Comparable listing price statistics did not pass consistency checks.",
    "module1_module3_conflicting_signals": "The model interval and confirmed similar listings point in different directions.",
    "no_usable_price_references": "Neither a valid model reference nor an eligible comparable benchmark was available.",
    "invalid_seller_asking_price": "A valid positive EUR seller asking price was not provided.",
    "few_verified": "Fewer than 5 listings matched all confirmed technical attributes (power, fuel, transmission, body type).",
    "few_priced": "Fewer than 5 confirmed listings had a valid asking price.",
    "high_price_dispersion": "Confirmed listing prices varied too widely (high dispersion) to form a reliable median benchmark.",
    "query_missing_technical": "One or more core technical attributes (power, fuel, transmission, or body type) were missing from the input.",
    "no_family_candidates": "No listings matched this make and model family in the comparison pool.",
    "projected_age_outside_reference_support": "Projected vehicle age goes beyond the age range observed in the reference dataset.",
    "projected_mileage_outside_reference_support": "Projected mileage goes beyond the central 1st–99th percentile range observed in the reference dataset.",
    "current_features_outside_reference_support": "Current vehicle age or mileage falls outside the reference dataset's support bounds.",
    "model_returned_invalid_projection": "The projection model returned an invalid price for this horizon.",
}
