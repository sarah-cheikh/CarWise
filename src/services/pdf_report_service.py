"""Generate read-only, report-ready PDF documents from CarWise service results."""

from __future__ import annotations

import html
import json
import math
from collections.abc import Mapping, Sequence
from dataclasses import asdict, is_dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import numpy as np
import pandas as pd
import reportlab
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


NAVY = colors.HexColor("#14263D")
TEAL = colors.HexColor("#14B8A6")
PALE = colors.HexColor("#F3F6F9")
MUTED = colors.HexColor("#5B6878")
BORDER = colors.HexColor("#DCE3EA")
PAGE_SIZE = A4
_MISSING = object()
_FONT_REGULAR = "CarWiseVera"
_FONT_BOLD = "CarWiseVera-Bold"


def _register_fonts() -> None:
    font_dir = Path(reportlab.__file__).resolve().parent / "fonts"
    if _FONT_REGULAR not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(_FONT_REGULAR, str(font_dir / "Vera.ttf")))
    if _FONT_BOLD not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(_FONT_BOLD, str(font_dir / "VeraBd.ttf")))


def _mapping(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _is_missing(value: Any) -> bool:
    if value is None or value is pd.NA or value is pd.NaT:
        return True
    if isinstance(value, (float, np.floating)):
        return not math.isfinite(float(value))
    return False


def _display(value: Any) -> str:
    """Turn service output into a stable printable representation."""
    if _is_missing(value):
        return "Not available"
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, np.generic):
        return _display(value.item())
    if isinstance(value, pd.DataFrame):
        return f"{len(value)} rows"
    if isinstance(value, pd.Series):
        return json.dumps(value.to_dict(), ensure_ascii=False, default=str)
    if is_dataclass(value) and not isinstance(value, type):
        return _display(asdict(value))
    if isinstance(value, Mapping):
        return json.dumps(value, ensure_ascii=False, default=str, allow_nan=False)
    if isinstance(value, (list, tuple, set, np.ndarray)):
        values = list(value)
        if isinstance(value, set):
            values.sort(key=str)
        values = [_reader_text(item) if isinstance(item, str) else item for item in values]
        return json.dumps(values, ensure_ascii=False, default=str, allow_nan=False)
    if isinstance(value, str):
        return _reader_text(value)
    return str(value)


def _reader_text(value: str) -> str:
    """Translate internal evidence keys when they appear in report content."""
    replacements = {
        "module1_module3_conflicting_signals": "The estimate and confirmed listings give different price signals",
        "module1_prediction_interval": "estimated price range",
        "module3_verified_comparables": "confirmed similar listings",
        "module3_price_reference_ineligible": "not enough confirmed listings with valid prices",
        "module1": "estimated price",
        "module2": "vehicle market matches",
        "module3": "similar listings",
        "module4": "price scenarios",
        "module5": "deal assessment",
        "module6": "negotiation guidance",
        "fuel_std=": "Fuel: ",
        "transmission_std=": "Transmission: ",
        "body_type_std=": "Body type: ",
        "seller_country=": "Seller country: ",
        "price_band=": "Price range: ",
    }
    text = value
    for source, target in replacements.items():
        text = text.replace(source, target)
    if text == value:
        return value
    return text.replace("_", " ")


def _amount(value: Any, currency: str = "EUR") -> str:
    if _is_missing(value):
        return "Not available"
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return _display(value)
    if not math.isfinite(number):
        return "Not available"
    return f"{number:,.2f} {currency}" if not number.is_integer() else f"{number:,.0f} {currency}"


def _is_number(value: Any) -> bool:
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError, OverflowError):
        return False


def _safe_url(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    value = value.strip()
    parsed = urlparse(value)
    if parsed.scheme in {"http", "https"} and parsed.netloc:
        return value
    return None


class PDFReportService:
    """Create three PDF report types without rerunning or mutating analysis.

    The methods accept the mapping returned by ``CarWiseService.evaluate_vehicle``.
    Negotiation reports additionally accept a state mapping returned by
    ``NegotiationSessionManager``. Optional image metadata comes from
    ``VehicleImageService.get_reference_image``. Image bytes are never fetched
    or embedded because the source license must be verified before reuse.
    """

    def __init__(self, *, author: str = "CarWise") -> None:
        _register_fonts()
        self.author = author
        self.styles = self._make_styles()

    def generate_full_analysis_report(
        self,
        analysis_snapshot: Mapping[str, Any],
        vehicle_features: Mapping[str, Any],
        *,
        negotiation_session: Mapping[str, Any] | None = None,
        image_result: Mapping[str, Any] | None = None,
        output_path: str | Path | None = None,
    ) -> bytes:
        """Create a comprehensive report from available analysis and negotiation results."""
        analysis, vehicle = self._validate_inputs(analysis_snapshot, vehicle_features)
        session = _mapping(negotiation_session)
        story = self._start_report("Full CarWise Analysis Report", analysis, vehicle, image_result)
        self._add_seller_price(story, analysis)
        self._add_module1(story, analysis)
        self._add_module2(story, analysis)
        self._add_module3(story, analysis)
        self._add_module4(story, analysis)
        self._add_module5(story, analysis)
        self._add_module6(story, session)
        self._add_scientific_notes(story, analysis, session)
        return self._render(story, "Full CarWise analysis from existing service results", output_path)

    def generate_buyer_summary_report(
        self,
        analysis_snapshot: Mapping[str, Any],
        vehicle_features: Mapping[str, Any],
        *,
        image_result: Mapping[str, Any] | None = None,
        output_path: str | Path | None = None,
    ) -> bytes:
        """Create a concise, evidence-led report for a prospective buyer."""
        analysis, vehicle = self._validate_inputs(analysis_snapshot, vehicle_features)
        story = self._start_report("Buyer Summary", analysis, vehicle, image_result)
        self._add_seller_price(story, analysis)
        self._section(story, "Market positioning")
        deal = _mapping(analysis.get("deal_intelligence_result"))
        model = _mapping(deal.get("model_comparison"))
        comparable = _mapping(deal.get("comparable_comparison"))
        self._add_pairs(story, [
            ("Existing deal verdict", deal.get("status", _MISSING)),
            ("Model reference signal", model.get("signal", _MISSING)),
            ("Model estimate", _amount(model.get("point_prediction_eur"))),
            ("Comparable reference signal", comparable.get("signal", _MISSING)),
            ("Comparable price statistics", comparable.get("price_stats", _MISSING)),
        ])
        self._section(story, "Comparable listings")
        comparative = _mapping(analysis.get("comparative_result"))
        self._add_comparables(story, comparative)
        self._section(story, "Deal verdict and supporting evidence")
        if deal:
            self._render_mapping(story, deal, max_depth=3)
        else:
            self._missing(story)
        self._section(story, "Future ownership outlook")
        self._add_future_outlook(story, analysis)
        self._section(story, "Risks, evidence gaps, and limitations")
        self._add_limitations(story, analysis)
        return self._render(story, "Buyer summary from existing CarWise analysis results", output_path)

    def generate_negotiation_report(
        self,
        analysis_snapshot: Mapping[str, Any],
        vehicle_features: Mapping[str, Any],
        negotiation_session: Mapping[str, Any],
        *,
        image_result: Mapping[str, Any] | None = None,
        output_path: str | Path | None = None,
    ) -> bytes:
        """Create a report from an actual negotiation session and its event history."""
        analysis, vehicle = self._validate_inputs(analysis_snapshot, vehicle_features)
        session = _mapping(negotiation_session)
        if not isinstance(negotiation_session, Mapping):
            raise TypeError("negotiation_session must be a mapping returned by NegotiationSessionManager")
        story = self._start_report("Negotiation Report", analysis, vehicle, image_result)
        self._add_seller_price(story, analysis)
        self._section(story, "Buyer constraints and preferences")
        constraints = _mapping(session.get("buyer_constraints"))
        self._render_mapping(story, constraints) if constraints else self._missing(story)
        self._section(story, "Market evidence and initial assessment")
        report = _mapping(session.get("negotiation_report"))
        position = _mapping(report.get("negotiation_position"))
        self._render_mapping(story, position) if position else self._missing(story)
        self._section(story, "Complete offer and counteroffer history")
        history = session.get("offer_history")
        self._add_offer_history(story, history)
        self._section(story, "Latest affordability and offer assessment")
        latest = _mapping(session.get("latest_offer_evaluation"))
        if latest:
            self._render_mapping(story, latest)
        else:
            self._paragraph(story, "No offer has been submitted in this negotiation session.", "Body")
            if constraints.get("max_budget_eur") is not None:
                self._add_pairs(story, [("Buyer-stated maximum budget", _amount(constraints["max_budget_eur"]))])
        self._section(story, "Recommendations and rationale")
        explanation = _mapping(session.get("latest_explanation"))
        recommendations = explanation.get("suggested_approach")
        if recommendations:
            self._render_value(story, "Suggested approach", recommendations)
        arguments = report.get("negotiation_arguments")
        if arguments:
            self._render_value(story, "Supporting negotiation evidence", arguments)
        if not recommendations and not arguments:
            self._missing(story)
        if explanation.get("evidence_limitations"):
            self._section(story, "Evidence limitations")
            self._render_value(story, "Limitations", explanation["evidence_limitations"])
        return self._render(story, "Negotiation report from saved analysis and actual session events", output_path)

    @staticmethod
    def _validate_inputs(
        analysis_snapshot: Mapping[str, Any], vehicle_features: Mapping[str, Any]
    ) -> tuple[Mapping[str, Any], Mapping[str, Any]]:
        if not isinstance(analysis_snapshot, Mapping):
            raise TypeError("analysis_snapshot must be a mapping returned by CarWiseService.evaluate_vehicle")
        if not isinstance(vehicle_features, Mapping):
            raise TypeError("vehicle_features must be a mapping")
        return analysis_snapshot, vehicle_features

    def _make_styles(self) -> dict[str, ParagraphStyle]:
        base = getSampleStyleSheet()
        return {
            "Title": ParagraphStyle(
                "CarWiseTitle", parent=base["Title"], fontName=_FONT_BOLD,
                fontSize=23, leading=28, textColor=NAVY, spaceAfter=7,
            ),
            "Subtitle": ParagraphStyle(
                "CarWiseSubtitle", parent=base["Normal"], fontName=_FONT_REGULAR, fontSize=9.5,
                leading=14, textColor=MUTED, spaceAfter=9,
            ),
            "Section": ParagraphStyle(
                "CarWiseSection", parent=base["Heading2"], fontName=_FONT_BOLD,
                fontSize=13, leading=17, textColor=NAVY, spaceBefore=12, spaceAfter=6,
                keepWithNext=True,
            ),
            "Subsection": ParagraphStyle(
                "CarWiseSubsection", parent=base["Heading3"], fontName=_FONT_BOLD,
                fontSize=10, leading=13, textColor=NAVY, spaceBefore=8, spaceAfter=4,
                keepWithNext=True,
            ),
            "Body": ParagraphStyle(
                "CarWiseBody", parent=base["BodyText"], fontName=_FONT_REGULAR, fontSize=8.7, leading=12,
                textColor=colors.HexColor("#243448"), spaceAfter=4,
            ),
            "Small": ParagraphStyle(
                "CarWiseSmall", parent=base["BodyText"], fontName=_FONT_REGULAR, fontSize=7.5, leading=10,
                textColor=MUTED, spaceAfter=3,
            ),
            "TableHead": ParagraphStyle(
                "CarWiseTableHead", parent=base["BodyText"], fontName=_FONT_BOLD,
                fontSize=7.5, leading=9, textColor=colors.white,
            ),
            "TableCell": ParagraphStyle(
                "CarWiseTableCell", parent=base["BodyText"], fontName=_FONT_REGULAR, fontSize=7.4,
                leading=9.3, textColor=colors.HexColor("#243448"), wordWrap="CJK",
            ),
            "Label": ParagraphStyle(
                "CarWiseLabel", parent=base["BodyText"], fontName=_FONT_BOLD,
                fontSize=8, leading=10, textColor=NAVY,
            ),
        }

    def _start_report(
        self,
        title: str,
        analysis: Mapping[str, Any],
        vehicle: Mapping[str, Any],
        image_result: Mapping[str, Any] | None,
    ) -> list[Any]:
        story: list[Any] = [
            Paragraph(html.escape(title), self.styles["Title"]),
            Paragraph(
                "Prepared from existing CarWise service results. This document reports advertised-price evidence, not verified transaction prices.",
                self.styles["Subtitle"],
            ),
            HRFlowable(width="100%", thickness=2, color=TEAL, spaceAfter=9),
        ]
        self._section(story, "Vehicle and listing")
        identity = self._vehicle_pairs(vehicle)
        self._add_pairs(story, identity)
        self._add_image_attribution(story, image_result)
        return story

    @staticmethod
    def _vehicle_pairs(vehicle: Mapping[str, Any]) -> list[tuple[str, Any]]:
        fields = (
            ("Make", "make"), ("Model", "model"), ("Year", "reg_year"),
            ("Trim / version", "trim"), ("Fuel", "fuel"),
            ("Transmission", "transmission"), ("Mileage (km)", "mileage_km"),
            ("Power (hp)", "power_hp"), ("Body type", "body_type"),
            ("Seller country", "seller_country"),
        )
        pairs = []
        for label, key in fields:
            value = vehicle.get(key, _MISSING)
            if value is _MISSING and key == "reg_year":
                value = vehicle.get("year", _MISSING)
            if value is not _MISSING and not _is_missing(value):
                if key == "mileage_km":
                    value = f"{int(value):,} km"
                elif key == "power_hp":
                    value = f"{value} hp"
                pairs.append((label, value))
        return pairs

    def _add_image_attribution(self, story: list[Any], image_result: Mapping[str, Any] | None) -> None:
        image = _mapping(image_result)
        image_url = _safe_url(image.get("image_url"))
        source_url = _safe_url(image.get("source_url") or image.get("context_url"))
        classification = image.get("classification")
        if image.get("retrieval_status") == "available" and image_url:
            if classification == "reference":
                label = "Representative model image — not the actual listing vehicle."
            elif classification == "listing":
                label = "Listing image supplied by the caller; not verified by CarWise."
            else:
                label = "Image classification not specified by the source."
            links = [f'<link href="{html.escape(url, quote=True)}" color="#0D9488">{caption}</link>'
                     for url, caption in ((image_url, "View image"), (source_url, "Image source")) if url]
            suffix = " · ".join(links)
            self._paragraph(story, label + (f" Source: {suffix}." if suffix else ""), "Small", markup=True)
            metadata = _mapping(image.get("source_metadata"))
            if metadata:
                self._paragraph(story, f"Source metadata: {_display(metadata)}", "Small")
        else:
            self._paragraph(story, "Representative model image unavailable; no image has been assumed.", "Small")

    def _add_seller_price(self, story: list[Any], analysis: Mapping[str, Any]) -> None:
        self._section(story, "Seller asking price and estimated price")
        regression = _mapping(analysis.get("regression_result"))
        deal = _mapping(analysis.get("deal_intelligence_result"))
        ask = analysis.get("seller_asking_price_eur", deal.get("seller_asking_price_eur", _MISSING))
        interval = _mapping(regression.get("prediction_interval_90_eur"))
        pairs = [
            ("Seller advertised asking price", _amount(ask)),
            ("Estimated advertised market price", _amount(regression.get("point_prediction_eur", _MISSING))),
            ("Estimated price range (90% historical coverage)", self._interval(interval)),
        ]
        self._add_pairs(story, pairs)

    @staticmethod
    def _interval(interval: Mapping[str, Any]) -> str:
        lower, upper = interval.get("lower", _MISSING), interval.get("upper", _MISSING)
        if lower is _MISSING or upper is _MISSING or _is_missing(lower) or _is_missing(upper):
            return "Not available"
        return f"{_amount(lower)} - {_amount(upper)}"

    def _add_module1(self, story: list[Any], analysis: Mapping[str, Any]) -> None:
        self._section(story, "1. Price Estimation")
        result = _mapping(analysis.get("regression_result"))
        if not result:
            self._missing(story)
            return
        interval = _mapping(result.get("prediction_interval_90_eur"))
        self._add_pairs(story, [
            ("Estimated advertised price", _amount(result.get("point_prediction_eur", _MISSING))),
            ("Estimated price range", self._interval(interval)),
        ])
        self._paragraph(story, "An estimate of advertised listing prices is not a completed-sale price or a guarantee of value.", "Small")

    def _add_module2(self, story: list[Any], analysis: Mapping[str, Any]) -> None:
        self._section(story, "2. Vehicle Market Matches")
        result = _mapping(analysis.get("market_patterns_result"))
        if not result:
            self._missing(story)
            return
        self._add_pairs(story, [("Availability", result.get("status", _MISSING))])
        groups = (
            ("Price patterns across listings", "global_price_patterns"),
            ("Price patterns for this make", "within_brand_price_patterns"),
            ("Details often listed together", "global_non_price_patterns"),
            ("Details often listed together for this make", "within_brand_non_price_patterns"),
        )
        any_patterns = False
        for heading, key in groups:
            patterns = result.get(key)
            if not isinstance(patterns, (list, tuple)) or not patterns:
                continue
            any_patterns = True
            self._subsection(story, heading)
            rows = [["When listings include", "They also often include", "Share of listings", "Share with these details", "Compared with average", "Listing group"]]
            for item in patterns:
                row = _mapping(item)
                rows.append([
                    _display(row.get("antecedents", row.get("antecedents_str", "Not available"))),
                    _display(row.get("consequent", row.get("consequent_str", "Not available"))),
                    f"{float(row['support']) * 100:.1f}%" if _is_number(row.get("support")) else "Not available",
                    f"{float(row['confidence']) * 100:.0f}%" if _is_number(row.get("confidence")) else "Not available",
                    f"{float(row['lift']):.2f}× as often" if _is_number(row.get("lift")) else "Not available",
                    _display(row.get("metric_scope", row.get("scope", "Not available"))),
                ])
            self._table(story, rows, [47 * mm, 38 * mm, 20 * mm, 22 * mm, 15 * mm, 28 * mm])
        if not any_patterns:
            self._paragraph(story, "No matching market patterns were supplied.", "Body")
        self._paragraph(story, "Association describes co-occurrence and does not establish causation or an individual vehicle's price.", "Small")

    def _add_module3(self, story: list[Any], analysis: Mapping[str, Any]) -> None:
        self._section(story, "3. Similar Vehicles")
        result = _mapping(analysis.get("comparative_result"))
        if not result:
            self._missing(story)
            return
        price_stats = _mapping(result.get("price_stats"))
        self._add_pairs(story, [
            ("Evidence status", result.get("status", _MISSING)),
            ("Confirmed listings with valid prices", price_stats.get("n", "Not available")),
            ("Middle half of confirmed listing prices", f"{_amount(price_stats['p25'])} - {_amount(price_stats['p75'])}" if _is_number(price_stats.get("p25")) and _is_number(price_stats.get("p75")) else "Not available"),
        ])
        self._add_comparables(story, result)
        self._paragraph(story, "Comparables are listings matched on recorded attributes; they are not necessarily identical vehicles or completed transactions.", "Small")

    def _add_comparables(self, story: list[Any], result: Mapping[str, Any]) -> None:
        for label, key in (("Confirmed similar listings", "verified_neighbors"), ("Other listings to review", "exploratory_neighbors")):
            rows = self._records(result.get(key))
            if not rows:
                continue
            self._subsection(story, label)
            columns = [
                ("Vehicle", ("make_clean", "make", "model_clean", "model", "version")),
                ("Year", ("reg_year", "year")),
                ("Mileage", ("mileage_km",)),
                ("Advertised price", ("price_eur", "asking_price_eur")),
                ("Distance (lower is closer)", ("distance",)),
                ("Details recorded", ("feature_coverage",)),
                ("Technical details recorded", ("technical_coverage",)),
            ]
            keys = [label for label, fields in columns if any(any(field in row for field in fields) for row in rows)]
            fields_by_label = dict(columns)
            table_rows = [keys]
            for row in rows:
                values = []
                for label_key in keys:
                    possible = fields_by_label[label_key]
                    value = next((row[field] for field in possible if field in row and not _is_missing(row[field])), _MISSING)
                    if label_key == "Vehicle" and value is not _MISSING and any(k in row for k in ("model_clean", "model")):
                        model = next((row[k] for k in ("model_clean", "model") if k in row), "")
                        value = f"{value} {model}".strip()
                    elif label_key == "Advertised price" and value is not _MISSING:
                        value = _amount(value)
                    elif label_key in {"Details recorded", "Technical details recorded"} and _is_number(value):
                        value = f"{float(value) * 100:.0f}%"
                    elif label_key == "Distance (lower is closer)" and _is_number(value):
                        value = f"{float(value):.3f}"
                    elif label_key == "Mileage" and _is_number(value):
                        value = f"{float(value):,.0f} km"
                    values.append("Not available" if value is _MISSING else _display(value))
                table_rows.append(values)
            widths = [150 * mm / max(1, len(keys))] * len(keys)
            if len(keys) == 7:
                widths = [44 * mm, 14 * mm, 22 * mm, 27 * mm, 22 * mm, 20 * mm, 21 * mm]
            self._table(story, table_rows, widths)

    @staticmethod
    def _records(value: Any) -> list[dict[str, Any]]:
        if isinstance(value, pd.DataFrame):
            return value.to_dict(orient="records")
        if isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
            return [dict(row) for row in value if isinstance(row, Mapping)]
        return []

    def _add_module4(self, story: list[Any], analysis: Mapping[str, Any]) -> None:
        self._section(story, "4. Price Scenarios")
        result = _mapping(analysis.get("depreciation_result"))
        if not result:
            self._missing(story)
            return
        self._render_mapping(story, result, max_depth=2, skip={"forecasts", "methodology"})
        forecasts = result.get("forecasts")
        if isinstance(forecasts, (list, tuple)) and forecasts:
            self._subsection(story, "Conditional advertised-price projections")
            fields = (
                ("Horizon", "forecast_horizon_years"),
                ("Status", "status"),
                ("Vehicle age", "projected_vehicle_age_years"),
                ("Projected mileage (km)", "projected_mileage_km"),
                ("Estimated future advertised price", "estimated_future_advertised_price_eur"),
                ("Unsupported reasons", "unsupported_reasons"),
            )
            rows = [[label for label, _ in fields]]
            for raw in forecasts:
                row = _mapping(raw)
                values = []
                for _, key in fields:
                    value = row.get(key, _MISSING)
                    if key == "estimated_future_advertised_price_eur" and _is_number(value):
                        value = _amount(value)
                    elif key == "projected_mileage_km" and _is_number(value):
                        value = f"{float(value):,.0f} km"
                    elif key == "unsupported_reasons" and isinstance(value, (list, tuple)):
                        value = "; ".join(map(str, value)) if value else "None"
                    values.append(_display(value))
                rows.append(values)
            self._table(story, rows, [17 * mm, 22 * mm, 22 * mm, 24 * mm, 42 * mm, 43 * mm])
        elif forecasts is not None:
            self._paragraph(story, "No forecast rows were produced.", "Body")
        self._paragraph(story, "These are conditional cross-sectional projections, not observed depreciation of this individual vehicle or guaranteed future resale prices. No future interval is implied.", "Small")

    def _add_module5(self, story: list[Any], analysis: Mapping[str, Any]) -> None:
        self._section(story, "5. Deal Assessment")
        result = _mapping(analysis.get("deal_intelligence_result"))
        if result:
            self._render_mapping(story, result, max_depth=3)
        else:
            self._missing(story)

    def _add_module6(self, story: list[Any], session: Mapping[str, Any]) -> None:
        self._section(story, "6. Negotiation Assistant")
        if not session:
            self._paragraph(story, "No negotiation session was supplied; no offer events or buyer limits are inferred.", "Body")
            return
        self._add_pairs(story, [("Session status", session.get("status", _MISSING))])
        constraints = _mapping(session.get("buyer_constraints"))
        if constraints:
            self._subsection(story, "Buyer constraints")
            self._render_mapping(story, constraints)
        report = _mapping(session.get("negotiation_report"))
        if report:
            self._subsection(story, "Negotiation assessment and evidence")
            self._render_mapping(story, report, max_depth=2)
        self._subsection(story, "Offer history")
        self._add_offer_history(story, session.get("offer_history"))
        explanation = _mapping(session.get("latest_explanation"))
        if explanation:
            self._subsection(story, "Latest explanation")
            self._render_mapping(story, explanation, max_depth=2)

    def _add_offer_history(self, story: list[Any], history: Any) -> None:
        if not isinstance(history, (list, tuple)) or not history:
            self._paragraph(story, "No offer events were recorded in this session.", "Body")
            return
        entries = [dict(event) for event in history if isinstance(event, Mapping)]
        if all(isinstance(item.get("sequence"), (int, float, np.number)) for item in entries):
            entries.sort(key=lambda item: item["sequence"])
        rows = [["Offer", "Offer type", "Amount", "Budget check", "Comparable evidence", "Estimated range"]]
        for index, event in enumerate(entries, start=1):
            evaluation = _mapping(event.get("evaluation"))
            rows.append([
                _display(event.get("sequence", index)),
                _display(event.get("offer_kind", "Not available")),
                _amount(event.get("offer_eur", _MISSING)),
                _display(evaluation.get("budget_status", "Not evaluated")),
                _display(evaluation.get("comparable_status", "Not evaluated")),
                _display(evaluation.get("module1_interval_status", "Not evaluated")),
            ])
        self._table(story, rows, [16 * mm, 35 * mm, 27 * mm, 28 * mm, 31 * mm, 33 * mm])
        for index, event in enumerate(entries, start=1):
            evaluation = _mapping(event.get("evaluation"))
            details = []
            explanation = evaluation.get("explanation")
            if explanation:
                details.append(f"Evaluation: {_display(explanation)}")
            rationale = _mapping(event.get("explanation"))
            suggestion = _mapping(rationale.get("suggested_approach"))
            if suggestion:
                details.append(f"Rationale: {_display(suggestion)}")
            if details:
                self._paragraph(story, f"Offer {index}: " + " - ".join(details), "Small")

    def _add_future_outlook(self, story: list[Any], analysis: Mapping[str, Any]) -> None:
        future = _mapping(analysis.get("depreciation_result"))
        if not future:
            future = _mapping(_mapping(analysis.get("deal_intelligence_result")).get("future_ownership_outlook"))
        if future:
            self._render_mapping(story, future, max_depth=3)
        else:
            self._missing(story)
        self._paragraph(story, "Future outlook is a separate ownership-planning reference; it does not alter today's deal verdict.", "Small")

    def _add_limitations(self, story: list[Any], analysis: Mapping[str, Any]) -> None:
        limitations: list[str] = []
        depreciation = _mapping(analysis.get("depreciation_result"))
        deal = _mapping(analysis.get("deal_intelligence_result"))
        for value in (depreciation.get("limitations"), deal.get("reasons")):
            if isinstance(value, (list, tuple)):
                limitations.extend(_display(item) for item in value if not _is_missing(item))
        if not _mapping(analysis.get("regression_result")):
            limitations.append("Estimated price or range was not supplied.")
        if not _mapping(analysis.get("comparative_result")):
            limitations.append("Similar-vehicle evidence was not supplied.")
        if not _mapping(analysis.get("market_patterns_result")):
            limitations.append("Market insights were not supplied.")
        if not depreciation:
            limitations.append("Future-value scenarios were not supplied.")
        if not deal:
            limitations.append("Deal assessment was not supplied.")
        if not limitations:
            self._paragraph(story, "No additional limitation strings were supplied by the analysis services. Core interpretation limits still apply: advertised prices are not transactions; association is not causation; conditional projections are not guarantees.", "Body")
            return
        self._bullet_list(story, limitations)
        self._paragraph(story, "Advertised prices are not completed transactions. Association does not establish causation. Missing evidence has not been filled with assumptions.", "Small")

    def _add_scientific_notes(self, story: list[Any], analysis: Mapping[str, Any], session: Mapping[str, Any]) -> None:
        self._section(story, "Interpretation and limitations")
        self._add_limitations(story, analysis)
        if not session:
            self._paragraph(story, "No negotiation session was supplied for this report; offer details are omitted.", "Small")

    def _render_mapping(
        self,
        story: list[Any],
        value: Mapping[str, Any],
        *,
        max_depth: int = 1,
        depth: int = 0,
        skip: set[str] | None = None,
    ) -> None:
        skipped = skip or set()
        pairs = []
        for key, item in value.items():
            if key in skipped or item is None or (isinstance(item, (list, tuple, dict)) and not item):
                continue
            if isinstance(item, Mapping) and depth < max_depth:
                self._subsection(story, self._label(key))
                self._render_mapping(story, item, max_depth=max_depth, depth=depth + 1)
            elif isinstance(item, (list, tuple)) and item and isinstance(item[0], Mapping):
                self._render_value(story, self._label(key), item)
            else:
                printable = _amount(item) if str(key).endswith("_eur") else item
                pairs.append((self._label(key), printable))
        if pairs:
            self._add_pairs(story, pairs)

    def _render_value(self, story: list[Any], label: str, value: Any) -> None:
        if isinstance(value, Mapping):
            self._subsection(story, label)
            self._render_mapping(story, value, max_depth=1)
        elif isinstance(value, (list, tuple)):
            self._subsection(story, label)
            mappings = [item for item in value if isinstance(item, Mapping)]
            if mappings:
                for index, item in enumerate(mappings, start=1):
                    self._subsection(story, f"Evidence {index}")
                    self._render_mapping(story, item, max_depth=1)
            else:
                self._bullet_list(story, [_display(item) for item in value])
        else:
            self._add_pairs(story, [(label, value)])

    def _add_pairs(self, story: list[Any], pairs: Sequence[tuple[str, Any]]) -> None:
        rows = []
        for label, value in pairs:
            if value is _MISSING:
                display = "Not available in the supplied results"
            else:
                display = _display(value)
            rows.append([Paragraph(html.escape(str(label)), self.styles["Label"]), self._para_cell(display)])
        if not rows:
            return
        table = Table(rows, colWidths=[65 * mm, 109 * mm], hAlign="LEFT")
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, -1), PALE),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("BOX", (0, 0), (-1, -1), 0.4, BORDER),
            ("INNERGRID", (0, 0), (-1, -1), 0.25, BORDER),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        story.extend([table, Spacer(1, 4)])

    def _table(self, story: list[Any], rows: Sequence[Sequence[Any]], widths: Sequence[float]) -> None:
        if not rows:
            return
        formatted = []
        for row_index, row in enumerate(rows):
            style = "TableHead" if row_index == 0 else "TableCell"
            formatted.append([self._para_cell(item, style) for item in row])
        table = Table(formatted, colWidths=list(widths), repeatRows=1, hAlign="LEFT")
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), NAVY),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, PALE]),
            ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        story.extend([table, Spacer(1, 5)])

    def _para_cell(self, value: Any, style: str = "TableCell") -> Paragraph:
        return Paragraph(html.escape(_display(value)).replace("\n", "<br/>"), self.styles[style])

    def _bullet_list(self, story: list[Any], items: Sequence[str]) -> None:
        if not items:
            self._missing(story)
            return
        for item in items:
            self._paragraph(story, f"- {item}", "Body")

    def _paragraph(self, story: list[Any], text: str, style: str = "Body", *, markup: bool = False) -> None:
        content = text if markup else html.escape(str(text)).replace("\n", "<br/>")
        story.append(Paragraph(content, self.styles[style]))

    def _missing(self, story: list[Any]) -> None:
        self._paragraph(story, "No result was supplied for this section. No value has been inferred.", "Body")

    def _section(self, story: list[Any], title: str) -> None:
        story.append(Paragraph(html.escape(title), self.styles["Section"]))

    def _subsection(self, story: list[Any], title: str) -> None:
        story.append(Paragraph(html.escape(title), self.styles["Subsection"]))

    @staticmethod
    def _label(key: Any) -> str:
        label = str(key).replace("_", " ").strip()
        for source, target in {
            "module1": "estimated price",
            "module2": "market insights",
            "module3": "similar listings",
            "module4": "future value",
            "module5": "deal assessment",
            "module6": "negotiation assistant",
            "prediction interval": "estimated price range",
            "verified neighbors": "confirmed similar listings",
            "exploratory neighbors": "listings with unknown details",
        }.items():
            label = label.replace(source, target)
        return label.capitalize()

    def _render(self, story: list[Any], subject: str, output_path: str | Path | None) -> bytes:
        from io import BytesIO

        buffer = BytesIO()
        document = SimpleDocTemplate(
            buffer,
            pagesize=PAGE_SIZE,
            rightMargin=18 * mm,
            leftMargin=18 * mm,
            topMargin=23 * mm,
            bottomMargin=18 * mm,
            title=subject,
            author=self.author,
            subject=subject,
        )
        generated = datetime.now(timezone.utc).date().isoformat()

        def decorate(canvas: Any, doc: Any) -> None:
            canvas.saveState()
            width, height = PAGE_SIZE
            canvas.setFillColor(NAVY)
            canvas.rect(0, height - 12 * mm, width, 12 * mm, fill=1, stroke=0)
            canvas.setFillColor(colors.white)
            canvas.setFont(_FONT_BOLD, 8.5)
            canvas.drawString(18 * mm, height - 7.7 * mm, "CARWISE  /  DECISION SUPPORT")
            canvas.setStrokeColor(TEAL)
            canvas.setLineWidth(1.2)
            canvas.line(18 * mm, 13 * mm, width - 18 * mm, 13 * mm)
            canvas.setFillColor(MUTED)
            canvas.setFont(_FONT_REGULAR, 7.5)
            canvas.drawString(18 * mm, 8 * mm, f"Generated {generated} - Advertised-price analysis")
            canvas.drawRightString(width - 18 * mm, 8 * mm, f"Page {doc.page}")
            canvas.restoreState()

        document.build(story, onFirstPage=decorate, onLaterPages=decorate)
        pdf_bytes = buffer.getvalue()
        if output_path is not None:
            target = Path(output_path)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(pdf_bytes)
        return pdf_bytes
