"""Centralized illustrative mock data for all CarWise frontend modules.

All figures, comparables, association rules, forecasts, deal verdicts, and
negotiation timelines in this module are static demonstration data designed
for frontend prototyping. No live ML models or backend services are called.
"""

from __future__ import annotations

from copy import deepcopy
from datetime import date
from typing import Any

DEFAULT_ANALYSIS_ID = "demo_bmw_320d"

DEMO_BANNER_TEXT = (
    "Illustrative Demo Mode — All estimates, intervals, market patterns, comparables, "
    "projections, and negotiation guidance shown here come from static frontend mock data."
)

COLORS: dict[str, str] = {
    "primary_navy": "#14263D",
    "secondary_navy": "#203A56",
    "teal": "#14B8A6",
    "teal_dark": "#0D9488",
    "light_bg": "#F5F7FA",
    "white": "#FFFFFF",
    "main_text": "#172B4D",
    "secondary_text": "#718096",
    "border": "#E2E8F0",
    "warning": "#F59E0B",
    "danger": "#DC6464",
    "success": "#269B76",
}

DASHBOARD_STATS: dict[str, int] = {
    "vehicles_analyzed": 148,
    "saved_analyses": 6,
    "recent_analyses": 6,
}

WORKFLOW_STAGES: list[dict[str, str]] = [
    {
        "step": "1",
        "key": "price_estimation",
        "label": "Price",
        "full_name": "Price Estimation",
        "description": "Review the estimated advertised price and historical 90% range",
    },
    {
        "step": "2",
        "key": "market_patterns",
        "label": "Insights",
        "full_name": "Market Insights",
        "description": "Review listing patterns that may add context",
    },
    {
        "step": "3",
        "key": "similar_vehicles",
        "label": "Similar Cars",
        "full_name": "Similar Vehicles",
        "description": "Compare confirmed listings and listings with missing details",
    },
    {
        "step": "4",
        "key": "depreciation_forecast",
        "label": "Future Value",
        "full_name": "Future Value",
        "description": "Review conditional price projections",
    },
    {
        "step": "5",
        "key": "deal_intelligence",
        "label": "Deal Check",
        "full_name": "Deal Assessment",
        "description": "Compare the asking price with available evidence",
    },
    {
        "step": "6",
        "key": "negotiation",
        "label": "Offers",
        "full_name": "Negotiation Assistant",
        "description": "Explore offers using your budget and available evidence",
    },
]

FORM_OPTIONS: dict[str, Any] = {
    "makes": [
        "BMW",
        "Volkswagen",
        "Audi",
        "Mercedes-Benz",
        "Toyota",
        "Skoda",
        "Volvo",
        "Ford",
        "Peugeot",
        "Porsche",
    ],
    "models_by_make": {
        "BMW": ["320d Touring", "330i Sedan", "X3 xDrive20d", "520d Touring", "118i"],
        "Volkswagen": ["Golf 1.5 eTSI", "Tiguan 2.0 TDI", "Passat Variant", "ID.4 Pro"],
        "Audi": ["A4 Avant 35 TDI", "Q5 40 TDI", "A3 Sportback", "Q3 35 TFSI"],
        "Mercedes-Benz": ["C 220 d", "E 220 d", "GLC 220 d", "A 200"],
        "Toyota": ["Corolla Touring Sports", "RAV4 Hybrid", "Yaris Cross", "Camry"],
        "Skoda": ["Octavia Combi", "Superb Combi", "Kodiaq", "Karoq"],
        "Volvo": ["XC60 B4", "V60 B4", "XC40 Recharge"],
        "Ford": ["Focus Titanium", "Kuga Hybrid", "Puma ST-Line"],
        "Peugeot": ["3008 Allure", "308 SW", "2008 GT"],
        "Porsche": ["Macan S", "Taycan Cross Turismo", "Cayenne"],
    },
    "fuel_types": ["Diesel", "Petrol", "Hybrid", "Plug-in Hybrid", "Electric", "CNG / LPG"],
    "transmissions": ["Automatic", "Manual", "Semi-Automatic"],
    "body_types": [
        "Estate / Wagon",
        "SUV / Crossover",
        "Sedan",
        "Hatchback",
        "Coupe",
        "Convertible",
        "MPV / Van",
    ],
    "drivetrains": ["Not specified", "FWD", "RWD", "AWD / 4x4"],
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
    "currencies": ["EUR", "CHF", "GBP", "PLN"],
}

MARKET_PATTERNS_DATA: dict[str, Any] = {
    "frequent_itemsets": [
        {
            "itemset": "Diesel + Automatic + Estate / Wagon",
            "support": 0.184,
            "listing_count": 368400,
            "category": "Body & Powertrain",
        },
        {
            "itemset": "Age 3–5 yrs + Mileage 40k–80k km + Mid-Upper Tier (€25k–€35k)",
            "support": 0.142,
            "listing_count": 284500,
            "category": "Age & Price Band",
        },
        {
            "itemset": "Full Service History + 1 Previous Owner + Low-Variance Band",
            "support": 0.119,
            "listing_count": 238100,
            "category": "Provenance",
        },
        {
            "itemset": "Premium German Make + Automatic + Power 170–220 hp",
            "support": 0.108,
            "listing_count": 216300,
            "category": "Segment Spec",
        },
        {
            "itemset": "Hybrid + Automatic + Urban Hatchback/Estate",
            "support": 0.087,
            "listing_count": 174200,
            "category": "Electrification",
        },
        {
            "itemset": "High Mileage (>160k km) + Age 7+ yrs + Entry Price (<€12k)",
            "support": 0.095,
            "listing_count": 190100,
            "category": "Lifecycle Tier",
        },
        {
            "itemset": "AWD + SUV / Crossover + Power >200 hp",
            "support": 0.074,
            "listing_count": 148200,
            "category": "Drivetrain",
        },
        {
            "itemset": "Germany Seller + Diesel + Full Service History",
            "support": 0.068,
            "listing_count": 136100,
            "category": "Regional Supply",
        },
    ],
    "association_rules": [
        {
            "rule_id": "R-01",
            "antecedent": "Premium Make + Automatic + Age 3–4 yrs",
            "consequent": "Advertised Tier: €28k–€36k",
            "support": 0.082,
            "confidence": 0.78,
            "lift": 2.46,
            "category": "Price Tier",
            "note": "Strong descriptive co-occurrence in mid-age executive fleet listings.",
        },
        {
            "rule_id": "R-02",
            "antecedent": "Diesel + Estate / Wagon + Power 170–220 hp",
            "consequent": "Automatic Transmission",
            "support": 0.112,
            "confidence": 0.89,
            "lift": 2.18,
            "category": "Drivetrain & Trim",
            "note": "Higher-output diesel estates predominantly appear with automatic gearboxes.",
        },
        {
            "rule_id": "R-03",
            "antecedent": "Full Service History + No Accidents + 1 Owner",
            "consequent": "Tighter Asking-Price Dispersion",
            "support": 0.094,
            "confidence": 0.74,
            "lift": 1.94,
            "category": "Listing Quality",
            "note": "Documented provenance co-occurs with narrower advertised price spreads.",
        },
        {
            "rule_id": "R-04",
            "antecedent": "SUV / Crossover + Power >200 hp + Age <4 yrs",
            "consequent": "AWD / 4x4 Drivetrain",
            "support": 0.071,
            "confidence": 0.84,
            "lift": 2.35,
            "category": "Drivetrain & Trim",
            "note": "Higher-power late-model crossovers frequently list all-wheel drive.",
        },
        {
            "rule_id": "R-05",
            "antecedent": "Hybrid + Compact / Estate + Age 2–5 yrs",
            "consequent": "Automatic Transmission",
            "support": 0.086,
            "confidence": 0.96,
            "lift": 2.11,
            "category": "Powertrain",
            "note": "Hybrid listings almost universally pair with automatic/e-CVT transmissions.",
        },
        {
            "rule_id": "R-06",
            "antecedent": "Mileage 40k–70k km + Age 3–4 yrs + Germany",
            "consequent": "Ex-Lease / Fleet Profile Co-occurrence",
            "support": 0.065,
            "confidence": 0.71,
            "lift": 1.88,
            "category": "Regional Supply",
            "note": "Consistent with 36-to-48-month corporate lease return cycles.",
        },
        {
            "rule_id": "R-07",
            "antecedent": "Mileage >160k km + Age 7+ yrs",
            "consequent": "Advertised Tier: <€14k",
            "support": 0.091,
            "confidence": 0.81,
            "lift": 2.04,
            "category": "Price Tier",
            "note": "Older high-mileage listings cluster heavily in the sub-€14k bracket.",
        },
        {
            "rule_id": "R-08",
            "antecedent": "Manual + Petrol + Power <120 hp",
            "consequent": "Advertised Tier: €10k–€18k",
            "support": 0.079,
            "confidence": 0.76,
            "lift": 1.79,
            "category": "Price Tier",
            "note": "Entry powertrain configurations commonly co-occur in compact value tiers.",
        },
        {
            "rule_id": "R-09",
            "antecedent": "Estate / Wagon + Diesel + Germany",
            "consequent": "Mileage 50k–120k km",
            "support": 0.069,
            "confidence": 0.68,
            "lift": 1.62,
            "category": "Regional Supply",
            "note": "Long-distance touring estates show higher typical mid-life odometer bands.",
        },
        {
            "rule_id": "R-10",
            "antecedent": "Electric + Age <3 yrs + Power >220 hp",
            "consequent": "Advertised Tier: >€35k",
            "support": 0.048,
            "confidence": 0.79,
            "lift": 2.29,
            "category": "Powertrain",
            "note": "Recent higher-output EVs cluster in upper advertised price segments.",
        },
        {
            "rule_id": "R-11",
            "antecedent": "1 Previous Owner + Age 3–5 yrs",
            "consequent": "Full Service History Listed",
            "support": 0.088,
            "confidence": 0.72,
            "lift": 1.71,
            "category": "Listing Quality",
            "note": "Single-owner listings frequently include complete maintenance documentation.",
        },
        {
            "rule_id": "R-12",
            "antecedent": "Age >9 yrs + Premium Make",
            "consequent": "High Price Variance Segment",
            "support": 0.052,
            "confidence": 0.66,
            "lift": 1.83,
            "category": "Price Tier",
            "note": "Older premium vehicles exhibit wide advertised dispersion by condition.",
        },
        {
            "rule_id": "R-13",
            "antecedent": "Plug-in Hybrid + Estate / SUV",
            "consequent": "Power >200 hp",
            "support": 0.044,
            "confidence": 0.85,
            "lift": 2.15,
            "category": "Powertrain",
            "note": "Combined ICE + electric outputs typically exceed 200 hp in PHEV listings.",
        },
        {
            "rule_id": "R-14",
            "antecedent": "Missing Service History + Prior Accident",
            "consequent": "Lower Asking-Price Quintile",
            "support": 0.036,
            "confidence": 0.69,
            "lift": 1.92,
            "category": "Listing Quality",
            "note": "Incomplete history and disclosed repairs co-occur with lower asking tiers.",
        },
    ],
    "network_edges": [
        ("Diesel", "Estate / Wagon", 0.184, 2.05),
        ("Diesel", "Automatic", 0.221, 1.78),
        ("Estate / Wagon", "Automatic", 0.195, 1.91),
        ("Automatic", "Tier €28k–€36k", 0.142, 2.12),
        ("Premium Make", "Tier €28k–€36k", 0.108, 2.46),
        ("Premium Make", "Automatic", 0.245, 1.88),
        ("1 Owner", "Full Service History", 0.119, 1.94),
        ("Full Service History", "Tier €28k–€36k", 0.094, 1.76),
        ("Germany", "Diesel", 0.162, 1.62),
        ("Germany", "Full Service History", 0.088, 1.71),
        ("Power 170–220 hp", "Automatic", 0.135, 2.18),
        ("Power 170–220 hp", "Premium Make", 0.108, 2.04),
    ],
}

ACTUAL_VS_PREDICTED_DEMO: list[dict[str, Any]] = [
    {"actual": 11800, "predicted": 12450, "segment": "Compact Petrol"},
    {"actual": 13500, "predicted": 13100, "segment": "Compact Petrol"},
    {"actual": 14900, "predicted": 15600, "segment": "Compact Petrol"},
    {"actual": 16200, "predicted": 15800, "segment": "Compact Hybrid"},
    {"actual": 17800, "predicted": 18400, "segment": "Compact Hybrid"},
    {"actual": 18500, "predicted": 17900, "segment": "Diesel Hatchback"},
    {"actual": 19900, "predicted": 20450, "segment": "Compact Estate"},
    {"actual": 21200, "predicted": 21800, "segment": "Compact Hybrid"},
    {"actual": 22400, "predicted": 22150, "segment": "Compact Hybrid"},
    {"actual": 23600, "predicted": 24100, "segment": "Mid-size Estate"},
    {"actual": 24800, "predicted": 24200, "segment": "Mid-size Estate"},
    {"actual": 25900, "predicted": 26700, "segment": "Mid-size SUV"},
    {"actual": 26500, "predicted": 27100, "segment": "Mid-size Estate"},
    {"actual": 27400, "predicted": 28300, "segment": "Executive Estate"},
    {"actual": 28900, "predicted": 29400, "segment": "Executive Estate"},
    {"actual": 29800, "predicted": 30200, "segment": "Executive Estate"},
    {"actual": 30500, "predicted": 30900, "segment": "Executive Estate"},
    {"actual": 31800, "predicted": 31100, "segment": "Executive Sedan"},
    {"actual": 33200, "predicted": 32500, "segment": "Mid-size SUV"},
    {"actual": 34500, "predicted": 35400, "segment": "Mid-size SUV"},
    {"actual": 36200, "predicted": 35100, "segment": "Premium SUV"},
    {"actual": 37900, "predicted": 38700, "segment": "Premium SUV"},
    {"actual": 39400, "predicted": 38200, "segment": "Premium Estate"},
    {"actual": 41800, "predicted": 40500, "segment": "Premium SUV"},
    {"actual": 43500, "predicted": 44800, "segment": "Premium SUV"},
    {"actual": 46200, "predicted": 45100, "segment": "Executive EV"},
    {"actual": 49500, "predicted": 51200, "segment": "Premium SUV"},
    {"actual": 52800, "predicted": 50900, "segment": "Executive EV"},
    {"actual": 56400, "predicted": 54600, "segment": "Luxury SUV"},
    {"actual": 61500, "predicted": 63200, "segment": "Luxury SUV"},
]

VERDICT_REFERENCE: dict[str, dict[str, str]] = {
    "Underpriced": {
        "tone": "success",
        "meaning": "In this mock example, the seller ask is below the model's advertised-price estimate and comparable advertised-price median; this is not objective value or a transaction-price claim.",
    },
    "Fairly priced": {
        "tone": "teal",
        "meaning": "In this mock example, the seller ask is near the model estimate and comparable advertised listings; this does not establish a fair transaction price.",
    },
    "Overpriced": {
        "tone": "danger",
        "meaning": "In this mock example, the seller ask is above the model estimate and comparable advertised listings; this is not objective value or a transaction-price claim.",
    },
    "Conflicting evidence": {
        "tone": "warning",
        "meaning": "Model estimate and comparable listings point in different directions or show wide dispersion.",
    },
    "Insufficient evidence": {
        "tone": "neutral",
        "meaning": "Too few verified comparable listings exist to support a confident market-based verdict.",
    },
}


def _build_depreciation_scenarios(ref_price: int) -> dict[str, Any]:
    """Generate coherent 0-to-5-year conditional cross-sectional mock trajectories."""
    years = [0, 1, 2, 3, 4, 5]
    # Calibrated around €30,500 reference vehicle so numbers remain clean & realistic
    low_factors = [1.0, 0.9246, 0.8557, 0.7918, 0.7344, 0.6820]
    typ_factors = [1.0, 0.8951, 0.8016, 0.7197, 0.6475, 0.5852]
    high_factors = [1.0, 0.8492, 0.7246, 0.6213, 0.5344, 0.4623]

    return {
        "years": years,
        "current_reference_price": ref_price,
        "scenarios": {
            "Low annual mileage (8,000 km/yr)": {
                "annual_km": 8000,
                "prices": [int(round(ref_price * f / 50.0) * 50) for f in low_factors],
                "retention_pct": [round(f * 100, 1) for f in low_factors],
            },
            "Typical annual mileage (15,000 km/yr)": {
                "annual_km": 15000,
                "prices": [int(round(ref_price * f / 50.0) * 50) for f in typ_factors],
                "retention_pct": [round(f * 100, 1) for f in typ_factors],
            },
            "High annual mileage (25,000 km/yr)": {
                "annual_km": 25000,
                "prices": [int(round(ref_price * f / 50.0) * 50) for f in high_factors],
                "retention_pct": [round(f * 100, 1) for f in high_factors],
            },
        },
        "support_status": "Supported within 3–8 year / 30k–160k km cross-sectional market band",
        "assumptions": [
            "Conditional cross-sectional projection derived from comparable market listings by age and mileage.",
            "Does not represent longitudinal tracking of the same physical vehicle over time.",
            "No future confidence interval is displayed because cross-sectional uncertainty cannot predict macro shocks.",
            "Inflation, interest rates, tax policy changes, and supply shocks are not modelled.",
            "Projected figures are illustrative advertised market prices, not guaranteed trade-in or resale values.",
        ],
    }


def compute_custom_mileage_projection(ref_price: int, annual_km: int) -> list[int]:
    """Compute a smooth frontend-only illustrative trajectory for a user-selected annual mileage."""
    # Interpolate annual retention rate smoothly between 5,000 km/yr and 35,000 km/yr
    clamped_km = max(5000, min(35000, annual_km))
    # Annual retention drops slightly as annual mileage increases
    base_annual_retention = 0.928 - ((clamped_km - 5000) / 30000.0) * 0.088
    prices = [ref_price]
    for yr in range(1, 6):
        # Slightly diminishing marginal percentage drop in later years
        factor = (base_annual_retention ** yr) * (1.0 + 0.004 * yr * (yr - 1))
        prices.append(int(round(ref_price * factor / 50.0) * 50))
    return prices


def _make_segment_distribution(center_price: int, spread: float = 0.14) -> list[int]:
    """Deterministic illustrative segment price distribution centered near estimated price."""
    offsets = [
        -0.28, -0.24, -0.21, -0.19, -0.17, -0.16, -0.14, -0.13, -0.12, -0.11,
        -0.10, -0.09, -0.08, -0.08, -0.07, -0.06, -0.06, -0.05, -0.05, -0.04,
        -0.04, -0.03, -0.03, -0.02, -0.02, -0.01, -0.01, 0.00, 0.00, 0.01,
        0.01, 0.02, 0.02, 0.03, 0.03, 0.04, 0.04, 0.05, 0.05, 0.06,
        0.07, 0.08, 0.09, 0.10, 0.11, 0.12, 0.14, 0.16, 0.19, 0.23,
    ]
    scale = spread / 0.14
    return [int(round(center_price * (1.0 + o * scale) / 100.0) * 100) for o in offsets]


def get_mock_analyses_catalog() -> dict[str, dict[str, Any]]:
    """Return the coherent catalog of mock vehicle analyses keyed by analysis ID."""
    bmw_320d_verified = [
        {"vehicle": "2022 BMW 320d Touring M Sport", "year": 2022, "mileage_km": 51800, "fuel": "Diesel", "transmission": "Automatic", "price": 29900, "similarity": 0.96, "country": "Germany", "tier": "Verified", "highlight": "1 owner · Full service"},
        {"vehicle": "2022 BMW 320d Touring Advantage", "year": 2022, "mileage_km": 56400, "fuel": "Diesel", "transmission": "Automatic", "price": 28950, "similarity": 0.95, "country": "Germany", "tier": "Verified", "highlight": "No accidents"},
        {"vehicle": "2022 BMW 320d Touring Luxury", "year": 2022, "mileage_km": 48900, "fuel": "Diesel", "transmission": "Automatic", "price": 31400, "similarity": 0.94, "country": "Germany", "tier": "Verified", "highlight": "Authorized dealer"},
        {"vehicle": "2022 BMW 320d Touring M Sport", "year": 2022, "mileage_km": 61200, "fuel": "Diesel", "transmission": "Automatic", "price": 28400, "similarity": 0.93, "country": "Netherlands", "tier": "Verified", "highlight": "1 owner"},
        {"vehicle": "2022 BMW 320d Touring Business", "year": 2022, "mileage_km": 53100, "fuel": "Diesel", "transmission": "Automatic", "price": 30200, "similarity": 0.93, "country": "Germany", "tier": "Verified", "highlight": "Full service"},
        {"vehicle": "2022 BMW 320d Touring M Sport", "year": 2022, "mileage_km": 44600, "fuel": "Diesel", "transmission": "Automatic", "price": 32900, "similarity": 0.91, "country": "Austria", "tier": "Verified", "highlight": "Panoramic roof"},
        {"vehicle": "2021 BMW 320d Touring M Sport", "year": 2021, "mileage_km": 58900, "fuel": "Diesel", "transmission": "Automatic", "price": 27600, "similarity": 0.90, "country": "Germany", "tier": "Verified", "highlight": "1 owner"},
        {"vehicle": "2022 BMW 320d Touring xDrive", "year": 2022, "mileage_km": 59400, "fuel": "Diesel", "transmission": "Automatic", "price": 31900, "similarity": 0.89, "country": "Germany", "tier": "Verified", "highlight": "AWD variant"},
        {"vehicle": "2022 BMW 320d Touring Sport", "year": 2022, "mileage_km": 64700, "fuel": "Diesel", "transmission": "Automatic", "price": 26900, "similarity": 0.88, "country": "Belgium", "tier": "Verified", "highlight": "Fleet return"},
        {"vehicle": "2022 BMW 320d Touring M Sport", "year": 2022, "mileage_km": 39800, "fuel": "Diesel", "transmission": "Automatic", "price": 34800, "similarity": 0.87, "country": "Germany", "tier": "Verified", "highlight": "Low mileage"},
    ]
    bmw_320d_exploratory = [
        {"vehicle": "2021 BMW 320d Sedan M Sport", "year": 2021, "mileage_km": 52000, "fuel": "Diesel", "transmission": "Automatic", "price": 27800, "similarity": 0.82, "country": "Germany", "tier": "Exploratory", "highlight": "Sedan body type"},
        {"vehicle": "2022 BMW 318d Touring Business", "year": 2022, "mileage_km": 49500, "fuel": "Diesel", "transmission": "Automatic", "price": 26400, "similarity": 0.81, "country": "Germany", "tier": "Exploratory", "highlight": "Lower output (150 hp)"},
        {"vehicle": "2023 BMW 320d Touring Facelift", "year": 2023, "mileage_km": 47200, "fuel": "Diesel", "transmission": "Automatic", "price": 35600, "similarity": 0.79, "country": "Germany", "tier": "Exploratory", "highlight": "Newer LCI model"},
        {"vehicle": "2021 Audi A4 Avant 35 TDI S line", "year": 2021, "mileage_km": 55800, "fuel": "Diesel", "transmission": "Automatic", "price": 28700, "similarity": 0.77, "country": "Germany", "tier": "Exploratory", "highlight": "Cross-brand peer"},
        {"vehicle": "2022 Mercedes-Benz C 220 d T-Modell", "year": 2022, "mileage_km": 57100, "fuel": "Diesel", "transmission": "Automatic", "price": 33400, "similarity": 0.76, "country": "Germany", "tier": "Exploratory", "highlight": "Cross-brand peer"},
    ]

    catalog: dict[str, dict[str, Any]] = {
        "demo_bmw_320d": {
            "id": "demo_bmw_320d",
            "analysis_date": "2026-12-06",
            "source_label": "Preloaded Benchmark Example",
            "vehicle": {
                "make": "BMW",
                "model": "320d Touring",
                "year": 2022,
                "mileage_km": 54200,
                "fuel": "Diesel",
                "transmission": "Automatic",
                "power_hp": 190,
                "displacement_cc": 1995,
                "body_type": "Estate / Wagon",
                "drivetrain": "RWD",
                "doors": 5,
                "seats": 5,
                "previous_owners": 1,
                "accident_history": "No accidents reported",
                "service_history": "Full authorized service history",
                "country": "Germany",
                "asking_price": 27000,
                "currency": "EUR",
            },
            "price_estimation": {
                "estimated_price": 30500,
                "interval_low": 24258,
                "interval_high": 38349,
                "confidence_level": "90%",
                "asking_price": 27000,
                "segment_prices": _make_segment_distribution(30500),
                "interval_explanation": (
                    "The 90% conformal prediction interval (€24,258–€38,349) indicates the expected "
                    "spread of advertised asking prices for listings with similar observable specifications. "
                    "It reflects listing-price dispersion rather than a guarantee of completed sale price."
                ),
            },
            "market_patterns": {
                "rules_discovered": 14,
                "frequent_itemsets_count": 8,
                "relevant_highlight": "Diesel + Automatic + Estate / Wagon (89% confidence, 2.18x lift)",
            },
            "similar_vehicles": {
                "verified_count": 18,
                "exploratory_count": 5,
                "comparable_median": 29950,
                "comparable_min": 25400,
                "comparable_max": 34800,
                "insufficient_evidence": False,
                "verified_listings": bmw_320d_verified,
                "exploratory_listings": bmw_320d_exploratory,
            },
            "depreciation": _build_depreciation_scenarios(30500),
            "deal_intelligence": {
                "verdict": "Underpriced",
                "evidence_quality": "Strong (18 verified comparables)",
                "summary": (
                    "At €27,000, the seller's asking price is €3,500 (-11.5%) below the estimated "
                    "advertised market price (€30,500) and €2,950 (-9.8%) below the comparable median (€29,950). "
                    "The listing sits comfortably inside the lower half of the 90% prediction interval."
                ),
                "evidence_breakdown": [
                    {"signal": "Price Estimation Alignment", "status": "Favorable", "detail": "Asking price is 11.5% below the €30,500 illustrative point estimate."},
                    {"signal": "Conformal Interval Position", "status": "Inside Lower Half", "detail": "Sits €2,742 above the €24,258 lower bound and €11,349 below upper bound."},
                    {"signal": "Comparable Market Median", "status": "Favorable", "detail": "Below the €29,950 median across 18 verified comparable listings (€25,400–€34,800)."},
                    {"signal": "Evidence Coverage Quality", "status": "Strong", "detail": "Exact make, model, year, fuel, and transmission match with documented history."},
                ],
                "outlook_summary": (
                    "Under the typical 15,000 km/yr cross-sectional scenario, comparable vehicles three years older "
                    "with ~45,000 km higher mileage cluster around €21,950 (-28.0% vs. current €30,500 reference). "
                    "This is an illustrative cross-sectional advertised-price scenario for ownership planning, not observed depreciation for this vehicle; it does not change today's asking-price comparison."
                ),
            },
            "negotiation": {
                "default_max_budget": 28500,
                "default_target_price": 25800,
                "initial_offers": [
                    {
                        "id": "off-1",
                        "timestamp": "2026-12-05 10:15",
                        "type": "Seller asking price",
                        "author": "Seller",
                        "amount": 27000,
                        "evaluation": "Below Market",
                        "note": "Initial advertised listing price on marketplace.",
                    },
                    {
                        "id": "off-2",
                        "timestamp": "2026-12-05 14:40",
                        "type": "Buyer initial offer",
                        "author": "Buyer",
                        "amount": 25200,
                        "evaluation": "Aggressive Opening",
                        "note": "Anchored near lowest verified comparable (€25,400) pending inspection.",
                    },
                    {
                        "id": "off-3",
                        "timestamp": "2026-12-06 09:30",
                        "type": "Seller counteroffer",
                        "author": "Seller",
                        "amount": 26400,
                        "evaluation": "Below Mock References",
                        "note": "Seller conceded €600; includes recent brake service invoice.",
                    },
                    {
                        "id": "off-4",
                        "timestamp": "2026-12-06 16:05",
                        "type": "Buyer revised offer",
                        "author": "Buyer",
                        "amount": 25900,
                        "evaluation": "Target Zone",
                        "note": "Close to preferred target (€25,800) with fast financing readiness.",
                    },
                ],
                "strengths": [
                    "In this mock example, the ask is €3,500 below the €30,500 model estimated advertised price.",
                    "The simulated offer history includes a seller counteroffer; it does not establish future flexibility.",
                    "18 mock comparable listings have a median advertised price around €29,950; this is not a fair-value ceiling.",
                ],
                "weaknesses": [
                    "The mock listing evidence does not show whether another buyer is interested or whether an offer will be accepted.",
                    "Verify documented maintenance intervals and tire/brake wear in person before closing.",
                ],
                "suggested_message": (
                    "Hello,\n\nThank you for sharing the service records and counteroffer of €26,400 for the 2022 BMW 320d Touring. "
                    "Having reviewed comparable listings in the €25,400–€31,500 range and factored in upcoming routine maintenance, "
                    "I am ready to move forward immediately at €25,900 with a quick inspection and direct bank transfer.\n\n"
                    "Please let me know if €25,900 works for a closing this week.\nBest regards"
                ),
            },
        },
        "demo_vw_golf": {
            "id": "demo_vw_golf",
            "analysis_date": "2026-12-04",
            "source_label": "Saved Demo Analysis",
            "vehicle": {
                "make": "Volkswagen",
                "model": "Golf 1.5 eTSI",
                "year": 2021,
                "mileage_km": 41500,
                "fuel": "Hybrid",
                "transmission": "Automatic",
                "power_hp": 150,
                "displacement_cc": 1498,
                "body_type": "Hatchback",
                "drivetrain": "FWD",
                "doors": 5,
                "seats": 5,
                "previous_owners": 1,
                "accident_history": "No accidents reported",
                "service_history": "Full authorized service history",
                "country": "Germany",
                "asking_price": 22400,
                "currency": "EUR",
            },
            "price_estimation": {
                "estimated_price": 22150,
                "interval_low": 17900,
                "interval_high": 27400,
                "confidence_level": "90%",
                "asking_price": 22400,
                "segment_prices": _make_segment_distribution(22150, spread=0.12),
                "interval_explanation": (
                    "The 90% conformal interval (€17,900–€27,400) captures expected advertised dispersion for "
                    "similar mild-hybrid Golf hatchbacks."
                ),
            },
            "market_patterns": {
                "rules_discovered": 14,
                "frequent_itemsets_count": 8,
                "relevant_highlight": "Hybrid + Compact + Age 2–5 yrs → Automatic (96% confidence)",
            },
            "similar_vehicles": {
                "verified_count": 22,
                "exploratory_count": 7,
                "comparable_median": 22300,
                "comparable_min": 19500,
                "comparable_max": 25200,
                "insufficient_evidence": False,
                "verified_listings": [
                    {"vehicle": "2021 VW Golf 1.5 eTSI Style", "year": 2021, "mileage_km": 39200, "fuel": "Hybrid", "transmission": "Automatic", "price": 22500, "similarity": 0.97, "country": "Germany", "tier": "Verified", "highlight": "1 owner"},
                    {"vehicle": "2021 VW Golf 1.5 eTSI Life", "year": 2021, "mileage_km": 44100, "fuel": "Hybrid", "transmission": "Automatic", "price": 21800, "similarity": 0.95, "country": "Germany", "tier": "Verified", "highlight": "Full service"},
                    {"vehicle": "2021 VW Golf 1.5 eTSI R-Line", "year": 2021, "mileage_km": 37400, "fuel": "Hybrid", "transmission": "Automatic", "price": 23600, "similarity": 0.93, "country": "Austria", "tier": "Verified", "highlight": "Sport trim"},
                    {"vehicle": "2021 VW Golf 1.5 eTSI Style", "year": 2021, "mileage_km": 48900, "fuel": "Hybrid", "transmission": "Automatic", "price": 20900, "similarity": 0.92, "country": "Netherlands", "tier": "Verified", "highlight": "No accidents"},
                    {"vehicle": "2022 VW Golf 1.5 eTSI Life", "year": 2022, "mileage_km": 34500, "fuel": "Hybrid", "transmission": "Automatic", "price": 24100, "similarity": 0.89, "country": "Germany", "tier": "Verified", "highlight": "Newer year"},
                ],
                "exploratory_listings": [
                    {"vehicle": "2021 Skoda Octavia 1.5 e-TEC", "year": 2021, "mileage_km": 43000, "fuel": "Hybrid", "transmission": "Automatic", "price": 21400, "similarity": 0.80, "country": "Germany", "tier": "Exploratory", "highlight": "Sibling platform"},
                    {"vehicle": "2021 Audi A3 35 TFSI MHEV", "year": 2021, "mileage_km": 42200, "fuel": "Hybrid", "transmission": "Automatic", "price": 24800, "similarity": 0.78, "country": "Germany", "tier": "Exploratory", "highlight": "Premium peer"},
                ],
            },
            "depreciation": _build_depreciation_scenarios(22150),
            "deal_intelligence": {
                "verdict": "Fairly priced",
                "evidence_quality": "Strong (22 verified comparables)",
                "summary": (
                    "The €22,400 asking price sits within €250 (+1.1%) of the €22,150 model estimated advertised price "
                    "and €100 of the €22,300 comparable advertised-price median in this mock example."
                ),
                "evidence_breakdown": [
                    {"signal": "Model Reference Comparison", "status": "Aligned", "detail": "Only +1.1% above the €22,150 illustrative model estimated advertised price."},
                    {"signal": "Conformal Interval Position", "status": "Centered", "detail": "Positioned near the midpoint of €17,900–€27,400."},
                    {"signal": "Comparable Listing Median", "status": "Aligned", "detail": "Near the €22,300 median across 22 mock comparable advertised listings."},
                    {"signal": "Evidence Coverage Quality", "status": "Strong", "detail": "High listing density in the German compact hybrid segment."},
                ],
                "outlook_summary": (
                    "An illustrative 15,000 km/yr cross-sectional scenario shows ~28% lower advertised prices after 3 years. "
                    "This is not observed depreciation for this vehicle and does not change today's asking-price comparison."
                ),
            },
            "negotiation": {
                "default_max_budget": 22500,
                "default_target_price": 21200,
                "initial_offers": [
                    {"id": "off-1", "timestamp": "2026-12-03 11:00", "type": "Seller asking price", "author": "Seller", "amount": 22400, "evaluation": "Market Fair", "note": "Standard dealer asking price."},
                    {"id": "off-2", "timestamp": "2026-12-04 09:20", "type": "Buyer initial offer", "author": "Buyer", "amount": 21100, "evaluation": "Buyer-entered offer", "note": "Illustrative offer entry; no dealer margin or acceptance outcome is known."},
                ],
                "strengths": [
                    "Plenty of comparable Golf eTSI inventory (22 verified matches) gives you credible alternatives.",
                    "Asking price sits within your €22,500 budget ceiling.",
                ],
                "weaknesses": [
                    "The available mock advertised-price references do not predict whether the seller will accept a lower offer.",
                ],
                "suggested_message": (
                    "Hello,\n\nI am very interested in the 2021 VW Golf 1.5 eTSI listed at €22,400. "
                    "Given comparable listings around €21,500–€22,500, I would like to propose €21,400 including registration prep.\n\nBest regards"
                ),
            },
        },
        "demo_audi_q5": {
            "id": "demo_audi_q5",
            "analysis_date": "2026-12-02",
            "source_label": "Saved Demo Analysis",
            "vehicle": {
                "make": "Audi",
                "model": "Q5 40 TDI",
                "year": 2020,
                "mileage_km": 78400,
                "fuel": "Diesel",
                "transmission": "Automatic",
                "power_hp": 204,
                "displacement_cc": 1968,
                "body_type": "SUV / Crossover",
                "drivetrain": "AWD / 4x4",
                "doors": 5,
                "seats": 5,
                "previous_owners": 2,
                "accident_history": "Minor cosmetic repair",
                "service_history": "Full authorized service history",
                "country": "Germany",
                "asking_price": 38900,
                "currency": "EUR",
            },
            "price_estimation": {
                "estimated_price": 33400,
                "interval_low": 26900,
                "interval_high": 41450,
                "confidence_level": "90%",
                "asking_price": 38900,
                "segment_prices": _make_segment_distribution(33400, spread=0.15),
                "interval_explanation": (
                    "While €38,900 remains below the €41,450 upper bound, it sits €5,500 above the €33,400 point estimate."
                ),
            },
            "market_patterns": {
                "rules_discovered": 14,
                "frequent_itemsets_count": 8,
                "relevant_highlight": "SUV / Crossover + Power >200 hp → AWD / 4x4 (84% confidence)",
            },
            "similar_vehicles": {
                "verified_count": 15,
                "exploratory_count": 4,
                "comparable_median": 33800,
                "comparable_min": 29900,
                "comparable_max": 37400,
                "insufficient_evidence": False,
                "verified_listings": [
                    {"vehicle": "2020 Audi Q5 40 TDI quattro S line", "year": 2020, "mileage_km": 74500, "fuel": "Diesel", "transmission": "Automatic", "price": 34200, "similarity": 0.96, "country": "Germany", "tier": "Verified", "highlight": "1 owner"},
                    {"vehicle": "2020 Audi Q5 40 TDI quattro Sport", "year": 2020, "mileage_km": 81200, "fuel": "Diesel", "transmission": "Automatic", "price": 32900, "similarity": 0.94, "country": "Germany", "tier": "Verified", "highlight": "No accidents"},
                    {"vehicle": "2020 Audi Q5 40 TDI quattro", "year": 2020, "mileage_km": 69800, "fuel": "Diesel", "transmission": "Automatic", "price": 35400, "similarity": 0.92, "country": "Austria", "tier": "Verified", "highlight": "Full service"},
                    {"vehicle": "2020 Audi Q5 40 TDI quattro", "year": 2020, "mileage_km": 86400, "fuel": "Diesel", "transmission": "Automatic", "price": 31200, "similarity": 0.91, "country": "Belgium", "tier": "Verified", "highlight": "Fleet return"},
                ],
                "exploratory_listings": [
                    {"vehicle": "2020 BMW X3 xDrive20d M Sport", "year": 2020, "mileage_km": 76000, "fuel": "Diesel", "transmission": "Automatic", "price": 34600, "similarity": 0.79, "country": "Germany", "tier": "Exploratory", "highlight": "Cross-brand peer"},
                ],
            },
            "depreciation": _build_depreciation_scenarios(33400),
            "deal_intelligence": {
                "verdict": "Overpriced",
                "evidence_quality": "Strong (15 verified comparables)",
                "summary": (
                    "The €38,900 asking price exceeds the €33,400 model estimated advertised price by €5,500 (+16.5%) and sits "
                    "above the highest verified comparable listing (€37,400)."
                ),
                "evidence_breakdown": [
                    {"signal": "Model Reference Comparison", "status": "Unfavorable", "detail": "Asking price is +16.5% above the €33,400 model estimated advertised price."},
                    {"signal": "Conformal Interval Position", "status": "Upper Quartile", "detail": "Near the upper range of the €26,900–€41,450 prediction band."},
                    {"signal": "Comparable Listing Median", "status": "Unfavorable", "detail": "€5,100 above the €33,800 median and above the highest mock comparable advertised price (€37,400)."},
                    {"signal": "Provenance Note", "status": "Caution", "detail": "Two previous owners and minor cosmetic repair listed."},
                ],
                "outlook_summary": (
                    "An illustrative conditional cross-sectional advertised-price scenario after 3 years at 15,000 km/yr is ~€24,050. "
                    "It is not an observed future price for this vehicle and remains separate from today's asking-price comparison."
                ),
            },
            "negotiation": {
                "default_max_budget": 35000,
                "default_target_price": 33000,
                "initial_offers": [
                    {"id": "off-1", "timestamp": "2026-12-01 16:00", "type": "Seller asking price", "author": "Seller", "amount": 38900, "evaluation": "Overpriced", "note": "Above entire verified comparable range."},
                    {"id": "off-2", "timestamp": "2026-12-02 10:15", "type": "Buyer initial offer", "author": "Buyer", "amount": 33200, "evaluation": "Market Grounded", "note": "Anchored to comparable median (€33,800) minus cosmetic repair history."},
                ],
                "strengths": [
                    "15 verified comparables sit between €29,900 and €37,400 — strong evidence to anchor below €34,500.",
                    "Minor cosmetic repair history further weakens the seller's premium pricing.",
                ],
                "weaknesses": [
                    "The mock ask is €5,500 above the model's advertised-price estimate; this comparison alone does not determine whether to buy or walk away.",
                ],
                "suggested_message": (
                    "Hello,\n\nI inspected the listing for the 2020 Audi Q5 40 TDI. Comparable 2020 models with similar mileage "
                    "are currently advertised around €32,500–€35,000. Factoring in the two-owner history and minor repair, "
                    "my offer is €33,200.\n\nBest regards"
                ),
            },
        },
        "demo_mercedes_c220d": {
            "id": "demo_mercedes_c220d",
            "analysis_date": "2026-11-30",
            "source_label": "Saved Demo Analysis",
            "vehicle": {
                "make": "Mercedes-Benz",
                "model": "C 220 d",
                "year": 2021,
                "mileage_km": 62000,
                "fuel": "Diesel",
                "transmission": "Automatic",
                "power_hp": 194,
                "displacement_cc": 1950,
                "body_type": "Sedan",
                "drivetrain": "RWD",
                "doors": 4,
                "seats": 5,
                "previous_owners": 1,
                "accident_history": "No accidents reported",
                "service_history": "Partial service history",
                "country": "France",
                "asking_price": 31200,
                "currency": "EUR",
            },
            "price_estimation": {
                "estimated_price": 28400,
                "interval_low": 22500,
                "interval_high": 35800,
                "confidence_level": "90%",
                "asking_price": 31200,
                "segment_prices": _make_segment_distribution(29500, spread=0.16),
                "interval_explanation": (
                    "Point estimate (€28,400) suggests slight overpricing, whereas local comparables show higher dispersion."
                ),
            },
            "market_patterns": {
                "rules_discovered": 14,
                "frequent_itemsets_count": 8,
                "relevant_highlight": "Premium Make + Automatic + Age 3–4 yrs → €28k–€36k",
            },
            "similar_vehicles": {
                "verified_count": 9,
                "exploratory_count": 6,
                "comparable_median": 32400,
                "comparable_min": 27100,
                "comparable_max": 36200,
                "insufficient_evidence": False,
                "verified_listings": [
                    {"vehicle": "2021 Mercedes-Benz C 220 d AMG Line", "year": 2021, "mileage_km": 58400, "fuel": "Diesel", "transmission": "Automatic", "price": 32900, "similarity": 0.94, "country": "France", "tier": "Verified", "highlight": "AMG Line trim"},
                    {"vehicle": "2021 Mercedes-Benz C 220 d Avantgarde", "year": 2021, "mileage_km": 66000, "fuel": "Diesel", "transmission": "Automatic", "price": 28900, "similarity": 0.92, "country": "Germany", "tier": "Verified", "highlight": "Base trim"},
                    {"vehicle": "2021 Mercedes-Benz C 220 d AMG Line", "year": 2021, "mileage_km": 54000, "fuel": "Diesel", "transmission": "Automatic", "price": 33800, "similarity": 0.90, "country": "France", "tier": "Verified", "highlight": "Regional premium"},
                ],
                "exploratory_listings": [
                    {"vehicle": "2021 BMW 320d Sedan M Sport", "year": 2021, "mileage_km": 60500, "fuel": "Diesel", "transmission": "Automatic", "price": 29400, "similarity": 0.78, "country": "Germany", "tier": "Exploratory", "highlight": "Cross-brand peer"},
                ],
            },
            "depreciation": _build_depreciation_scenarios(28400),
            "deal_intelligence": {
                "verdict": "Conflicting evidence",
                "evidence_quality": "Moderate (9 verified comparables, high spread)",
                "summary": (
                    "The model estimate (€28,400) flags the €31,200 asking price as +9.9% high, while verified comparables "
                    "in France cluster higher (median €32,400). Trim differences (AMG Line vs. Avantgarde) explain the split."
                ),
                "evidence_breakdown": [
                    {"signal": "Price Estimation Alignment", "status": "Caution", "detail": "Asking price is €2,800 (+9.9%) above the €28,400 model estimate."},
                    {"signal": "Comparable Market Median", "status": "Favorable", "detail": "Asking price is €1,200 below the €32,400 comparable median."},
                    {"signal": "Conformal Interval Position", "status": "Inside Interval", "detail": "Comfortably within €22,500–€35,800."},
                    {"signal": "Signal Conflict", "status": "Divergent", "detail": "Regional French trim premiums diverge from pan-European baseline."},
                ],
                "outlook_summary": (
                    "Cross-sectional projections show typical 3-year value around €20,450 under 15,000 km/yr. "
                    "Confirm exact AMG trim & equipment options before deciding which benchmark carries more weight."
                ),
            },
            "negotiation": {
                "default_max_budget": 31000,
                "default_target_price": 29200,
                "initial_offers": [
                    {"id": "off-1", "timestamp": "2026-11-30 12:00", "type": "Seller asking price", "author": "Seller", "amount": 31200, "evaluation": "Mixed Signals", "note": "Below local median but above model estimate."},
                ],
                "strengths": ["Partial service history and pan-European baseline support negotiating under €30,000."],
                "weaknesses": ["Seller may cite higher local French AMG Line comparables near €32,400."],
                "suggested_message": (
                    "Hello,\n\nI am interested in the C 220 d listed at €31,200. Given the partial service documentation "
                    "and broader European pricing benchmarks, would you consider €29,500 subject to service verification?\n\nBest regards"
                ),
            },
        },
        "demo_porsche_taycan": {
            "id": "demo_porsche_taycan",
            "analysis_date": "2026-11-28",
            "source_label": "Saved Demo Analysis",
            "vehicle": {
                "make": "Porsche",
                "model": "Taycan Cross Turismo",
                "year": 2023,
                "mileage_km": 18500,
                "fuel": "Electric",
                "transmission": "Automatic",
                "power_hp": 476,
                "displacement_cc": None,
                "body_type": "Estate / Wagon",
                "drivetrain": "AWD / 4x4",
                "doors": 5,
                "seats": 4,
                "previous_owners": 1,
                "accident_history": "No accidents reported",
                "service_history": "Full authorized service history",
                "country": "Switzerland",
                "asking_price": 89500,
                "currency": "EUR",
            },
            "price_estimation": {
                "estimated_price": 91200,
                "interval_low": 68400,
                "interval_high": 121600,
                "confidence_level": "90%",
                "asking_price": 89500,
                "segment_prices": _make_segment_distribution(91200, spread=0.22),
                "interval_explanation": (
                    "High-value luxury EV segments exhibit wide prediction intervals (€68,400–€121,600) due to heavy option-pack variance."
                ),
            },
            "market_patterns": {
                "rules_discovered": 14,
                "frequent_itemsets_count": 8,
                "relevant_highlight": "Electric + Age <3 yrs + Power >220 hp → Tier >€35k",
            },
            "similar_vehicles": {
                "verified_count": 2,
                "exploratory_count": 3,
                "comparable_median": None,
                "comparable_min": 84000,
                "comparable_max": 98500,
                "insufficient_evidence": True,
                "verified_listings": [
                    {"vehicle": "2023 Porsche Taycan 4 Cross Turismo", "year": 2023, "mileage_km": 21000, "fuel": "Electric", "transmission": "Automatic", "price": 88900, "similarity": 0.91, "country": "Germany", "tier": "Verified", "highlight": "Only 2 verified matches"},
                    {"vehicle": "2023 Porsche Taycan 4S Cross Turismo", "year": 2023, "mileage_km": 15200, "fuel": "Electric", "transmission": "Automatic", "price": 98500, "similarity": 0.87, "country": "Switzerland", "tier": "Verified", "highlight": "Higher trim"},
                ],
                "exploratory_listings": [
                    {"vehicle": "2022 Porsche Taycan 4 Cross Turismo", "year": 2022, "mileage_km": 29500, "fuel": "Electric", "transmission": "Automatic", "price": 81500, "similarity": 0.79, "country": "Germany", "tier": "Exploratory", "highlight": "Older year"},
                    {"vehicle": "2023 Audi RS e-tron GT", "year": 2023, "mileage_km": 17000, "fuel": "Electric", "transmission": "Automatic", "price": 94200, "similarity": 0.74, "country": "Germany", "tier": "Exploratory", "highlight": "Platform peer"},
                ],
            },
            "depreciation": _build_depreciation_scenarios(91200),
            "deal_intelligence": {
                "verdict": "Insufficient evidence",
                "evidence_quality": "Limited (Only 2 verified comparables)",
                "summary": (
                    "Fewer than 5 verified comparable listings match this exact luxury EV specification. "
                    "A confident market-based deal verdict is withheld until option-level inspection is completed."
                ),
                "evidence_breakdown": [
                    {"signal": "Comparable Coverage", "status": "Insufficient", "detail": "Only 2 verified matches found; minimum 5 recommended for median benchmark."},
                    {"signal": "Conformal Interval Width", "status": "Wide (€53,200)", "detail": "Option packages strongly drive upper-segment asking prices."},
                    {"signal": "Asking vs. Model Estimate", "status": "Informational", "detail": "€89,500 vs. €91,200 estimate (-1.9%), not decisive without option breakdown."},
                ],
                "outlook_summary": (
                    "High-tier EVs show steeper cross-sectional price gradients across early ownership years; "
                    "interpret 3–5 year projections cautiously due to sparse sample support."
                ),
            },
            "negotiation": {
                "default_max_budget": 90000,
                "default_target_price": 84500,
                "initial_offers": [
                    {"id": "off-1", "timestamp": "2026-11-28 15:10", "type": "Seller asking price", "author": "Seller", "amount": 89500, "evaluation": "Sparse Comparables", "note": "Requires build-sheet verification."},
                ],
                "strengths": ["Your €90,000 budget covers asking price if option list matches 4S/Performance Battery Plus."],
                "weaknesses": ["Sparse verified comparables make market anchoring less conclusive."],
                "suggested_message": (
                    "Hello,\n\nCould you please share the full factory option list and battery health report for the 2023 Taycan Cross Turismo? "
                    "Once verified, I would be open to discussing an offer around €85,500.\n\nBest regards"
                ),
            },
        },
        "demo_toyota_corolla": {
            "id": "demo_toyota_corolla",
            "analysis_date": "2026-11-25",
            "source_label": "Saved Demo Analysis",
            "vehicle": {
                "make": "Toyota",
                "model": "Corolla Touring Sports",
                "year": 2022,
                "mileage_km": 38400,
                "fuel": "Hybrid",
                "transmission": "Automatic",
                "power_hp": 122,
                "displacement_cc": 1798,
                "body_type": "Estate / Wagon",
                "drivetrain": "FWD",
                "doors": 5,
                "seats": 5,
                "previous_owners": 1,
                "accident_history": "No accidents reported",
                "service_history": "Full authorized service history",
                "country": "Netherlands",
                "asking_price": 21900,
                "currency": "EUR",
            },
            "price_estimation": {
                "estimated_price": 23800,
                "interval_low": 19300,
                "interval_high": 29200,
                "confidence_level": "90%",
                "asking_price": 21900,
                "segment_prices": _make_segment_distribution(23800, spread=0.11),
                "interval_explanation": (
                    "High-demand hybrid estates show tight conformal intervals (€19,300–€29,200) and strong price stability."
                ),
            },
            "market_patterns": {
                "rules_discovered": 14,
                "frequent_itemsets_count": 8,
                "relevant_highlight": "Hybrid + Compact / Estate → Automatic (96% confidence)",
            },
            "similar_vehicles": {
                "verified_count": 21,
                "exploratory_count": 5,
                "comparable_median": 23650,
                "comparable_min": 21200,
                "comparable_max": 26100,
                "insufficient_evidence": False,
                "verified_listings": [
                    {"vehicle": "2022 Toyota Corolla TS 1.8 Hybrid Active", "year": 2022, "mileage_km": 39100, "fuel": "Hybrid", "transmission": "Automatic", "price": 23500, "similarity": 0.97, "country": "Netherlands", "tier": "Verified", "highlight": "1 owner"},
                    {"vehicle": "2022 Toyota Corolla TS 1.8 Hybrid Business", "year": 2022, "mileage_km": 42000, "fuel": "Hybrid", "transmission": "Automatic", "price": 22900, "similarity": 0.95, "country": "Belgium", "tier": "Verified", "highlight": "Full service"},
                    {"vehicle": "2022 Toyota Corolla TS 1.8 Hybrid Executive", "year": 2022, "mileage_km": 33800, "fuel": "Hybrid", "transmission": "Automatic", "price": 24900, "similarity": 0.93, "country": "Netherlands", "tier": "Verified", "highlight": "Top trim"},
                ],
                "exploratory_listings": [
                    {"vehicle": "2021 Toyota Corolla TS 1.8 Hybrid", "year": 2021, "mileage_km": 45000, "fuel": "Hybrid", "transmission": "Automatic", "price": 21400, "similarity": 0.82, "country": "Germany", "tier": "Exploratory", "highlight": "Prior model year"},
                ],
            },
            "depreciation": _build_depreciation_scenarios(23800),
            "deal_intelligence": {
                "verdict": "Underpriced",
                "evidence_quality": "Strong (21 verified comparables)",
                "summary": (
                    "In this mock example, the €21,900 ask is €1,900 (-8.0%) below the €23,800 model estimated advertised price "
                    "and €1,750 below the €23,650 comparable advertised-price median. This does not establish objective value."
                ),
                "evidence_breakdown": [
                    {"signal": "Model Reference Comparison", "status": "Favorable", "detail": "€1,900 below the €23,800 illustrative model estimated advertised price."},
                    {"signal": "Comparable Listing Median", "status": "Favorable", "detail": "Below the €23,650 median among 21 mock hybrid-estate advertised listings (€21,200–€26,100)."},
                ],
                "outlook_summary": (
                    "Hybrid estates tend to retain value steadily in the 3-to-5 year cross-sectional window (~€17,150 at Year 3, 15,000 km/yr)."
                ),
            },
            "negotiation": {
                "default_max_budget": 22500,
                "default_target_price": 21000,
                "initial_offers": [
                    {"id": "off-1", "timestamp": "2026-11-25 09:40", "type": "Seller asking price", "author": "Seller", "amount": 21900, "evaluation": "Below Market", "note": "Attractively priced relative to Dutch comparables."},
                ],
                "strengths": ["Asking price is already near the bottom of the verified comparable band (€21,200)."],
                "weaknesses": ["Popular hybrid estates sell quickly when priced below median; avoid overly low bids."],
                "suggested_message": (
                    "Hello,\n\nI would like to schedule a viewing for your 2022 Corolla Touring Sports. "
                    "If the hybrid battery check is clean, I am ready to proceed around €21,300.\n\nBest regards"
                ),
            },
        },
    }

    return catalog


def build_mock_analysis_from_submission(
    analysis_id: str,
    vehicle_input: dict[str, Any],
) -> dict[str, Any]:
    """Create a coherent mock analysis from user-entered form data using static demo templates.

    This function NEVER calls any ML model or backend service; it pairs the user's
    entered specifications with the canonical predefined mock analysis values.
    """
    catalog = get_mock_analyses_catalog()
    template = deepcopy(catalog[DEFAULT_ANALYSIS_ID])

    asking_price = int(vehicle_input["asking_price"])
    currency = vehicle_input.get("currency", "EUR")

    # Select a coherent predefined mock estimate profile relative to entered asking price
    # while keeping the canonical €30,500 template if close to the demo listing.
    if 24000 <= asking_price <= 31000 and vehicle_input.get("make") == "BMW":
        est_price = 30500
        interval_low = 24258
        interval_high = 38349
        comp_median = 29950
        comp_min, comp_max = 25400, 34800
    else:
        # Predefined illustrative ratio mapping (purely static mock demo logic)
        est_price = max(5000, int(round(asking_price * 1.08 / 100.0) * 100))
        interval_low = int(round(est_price * 0.795))
        interval_high = int(round(est_price * 1.257))
        comp_median = int(round(est_price * 0.982 / 50.0) * 50)
        comp_min = int(round(comp_median * 0.85 / 100.0) * 100)
        comp_max = int(round(comp_median * 1.16 / 100.0) * 100)

    diff_pct = ((asking_price - est_price) / est_price) * 100.0
    if diff_pct <= -6.0:
        verdict = "Underpriced"
    elif diff_pct >= 6.0:
        verdict = "Overpriced"
    else:
        verdict = "Fairly priced"

    make = vehicle_input["make"]
    model = vehicle_input["model"]
    year = int(vehicle_input["year"])
    fuel = vehicle_input["fuel"]
    transmission = vehicle_input["transmission"]
    mileage_km = int(vehicle_input["mileage_km"])
    country = vehicle_input.get("country") or "Germany"

    template["id"] = analysis_id
    template["analysis_date"] = date.today().isoformat()
    template["source_label"] = "Custom Form Submission (Demo Mock Data)"
    template["vehicle"] = deepcopy(vehicle_input)
    template["price_estimation"].update(
        {
            "estimated_price": est_price,
            "interval_low": interval_low,
            "interval_high": interval_high,
            "asking_price": asking_price,
            "segment_prices": _make_segment_distribution(est_price),
            "interval_explanation": (
                f"Illustrative 90% conformal prediction interval ({currency} {interval_low:,}–{interval_high:,}) "
                f"for listings matching {year} {make} {model} ({fuel}, {transmission})."
            ),
        }
    )

    # Adapt mock comparable table labels cleanly to match user's entered make/model
    verified = []
    for idx, row in enumerate(template["similar_vehicles"]["verified_listings"][:6]):
        r = deepcopy(row)
        r["vehicle"] = f"{year if idx != 4 else max(2010, year - 1)} {make} {model}"
        r["year"] = year if idx != 4 else max(2010, year - 1)
        r["fuel"] = fuel
        r["transmission"] = transmission
        r["country"] = country if idx < 4 else row["country"]
        r["mileage_km"] = max(5000, mileage_km + (idx - 2) * 4200)
        r["price"] = int(round(comp_median * (0.94 + idx * 0.025) / 50.0) * 50)
        verified.append(r)

    template["similar_vehicles"].update(
        {
            "verified_count": 14,
            "exploratory_count": 4,
            "comparable_median": comp_median,
            "comparable_min": comp_min,
            "comparable_max": comp_max,
            "insufficient_evidence": False,
            "verified_listings": verified,
        }
    )
    template["depreciation"] = _build_depreciation_scenarios(est_price)
    template["deal_intelligence"].update(
        {
            "verdict": verdict,
            "evidence_quality": "Strong (14 illustrative verified comparables)",
            "summary": (
                f"Illustrative demo assessment for {year} {make} {model}: asking price ({asking_price:,} {currency}) "
                f"is {diff_pct:+.1f}% vs. the illustrative model estimated advertised price ({est_price:,} {currency}) "
                f"and compared against a mock comparable median of {comp_median:,} {currency}."
            ),
            "evidence_breakdown": [
                {"signal": "Price Estimation Alignment", "status": verdict, "detail": f"Asking price is {diff_pct:+.1f}% relative to illustrative estimate."},
                {"signal": "Conformal Interval Position", "status": "Inside Interval", "detail": f"Between {interval_low:,} and {interval_high:,} {currency}."},
                {"signal": "Comparable Market Median", "status": "Demo Reference", "detail": f"14 mock verified comparables centered at {comp_median:,} {currency}."},
            ],
        }
    )
    template["negotiation"].update(
        {
            "default_max_budget": int(round(asking_price * 1.05 / 100.0) * 100),
            "default_target_price": int(round(min(asking_price, est_price) * 0.94 / 100.0) * 100),
            "initial_offers": [
                {
                    "id": "off-1",
                    "timestamp": f"{date.today().isoformat()} 09:00",
                    "type": "Seller asking price",
                    "author": "Seller",
                    "amount": asking_price,
                    "evaluation": verdict,
                    "note": "Submitted listing asking price.",
                },
                {
                    "id": "off-2",
                    "timestamp": f"{date.today().isoformat()} 10:30",
                    "type": "Buyer initial offer",
                    "author": "Buyer",
                    "amount": int(round(asking_price * 0.93 / 100.0) * 100),
                    "evaluation": "Opening Anchor",
                    "note": "Illustrative opening offer grounded in comparable range.",
                },
            ],
            "suggested_message": (
                f"Hello,\n\nI am interested in your {year} {make} {model} ({mileage_km:,} km) listed at {asking_price:,} {currency}. "
                f"Based on comparable listings around {comp_median:,} {currency}, I would like to open discussions at "
                f"{int(round(asking_price * 0.94 / 100.0) * 100):,} {currency} pending inspection.\n\nBest regards"
            ),
        }
    )
    return template
