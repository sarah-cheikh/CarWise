"""Formatting helpers for currency, percentages, mileage, deltas, and backend status labels."""

from __future__ import annotations

import math
from typing import Any, Optional

CURRENCY_SYMBOLS: dict[str, str] = {
    "EUR": "€",
    "GBP": "£",
    "CHF": "CHF ",
    "USD": "$",
    "PLN": "zł ",
}

STATUS_LABELS: dict[str, str] = {
    "underpriced": "Below Market Range",
    "within_expected_range": "Within Expected Range",
    "overpriced": "Above Market Range",
    "insufficient_evidence": "Insufficient Evidence",
    "moderate": "Moderate Evidence",
    "limited": "Limited Evidence",
    "insufficient": "Insufficient Evidence",
    "matched": "Patterns Matched",
    "no_match": "No Patterns Matched",
    "available": "Available",
    "partially_supported": "Partially Supported",
    "unsupported_extrapolation": "Outside Dataset Support",
    "unavailable": "Unavailable",
    "error": "Unavailable",
    "estimated": "Supported",
}


def format_currency(amount: Optional[float], currency: str = "EUR", decimals: int = 0) -> str:
    """Format a monetary amount with its currency symbol."""
    if amount is None:
        return "Not specified"
    try:
        num = float(amount)
    except (TypeError, ValueError, OverflowError):
        return "Not specified"
    if not math.isfinite(num):
        return "Not specified"
    symbol = CURRENCY_SYMBOLS.get(currency.upper(), f"{currency.upper()} ")
    sign = "-" if num < 0 else ""
    abs_val = abs(num)
    formatted = f"{abs_val:,.{decimals}f}"
    if symbol.endswith(" "):
        return f"{sign}{symbol}{formatted}"
    return f"{sign}{symbol}{formatted}"


def format_currency_range(
    low: Optional[float],
    high: Optional[float],
    currency: str = "EUR",
) -> str:
    """Format an interval [low, high] using an en-dash."""
    if low is None or high is None:
        return "Unavailable"
    return f"{format_currency(low, currency)} – {format_currency(high, currency)}"


def format_delta_currency(
    value: Optional[float],
    reference: Optional[float],
    currency: str = "EUR",
) -> str:
    """Format absolute and percentage difference relative to a reference price."""
    if value is None or reference is None or reference == 0:
        return "—"
    try:
        val_f = float(value)
        ref_f = float(reference)
    except (TypeError, ValueError, OverflowError):
        return "—"
    if not (math.isfinite(val_f) and math.isfinite(ref_f)) or ref_f == 0:
        return "—"
    diff = val_f - ref_f
    pct = (diff / ref_f) * 100.0
    sign = "+" if diff > 0 else ("-" if diff < 0 else "")
    abs_diff = format_currency(abs(diff), currency)
    return f"{sign}{abs_diff} ({pct:+.1f}%)"


def format_mileage(km: Optional[int | float]) -> str:
    """Format odometer reading in kilometres."""
    if km is None:
        return "Not specified"
    try:
        num = float(km)
    except (TypeError, ValueError, OverflowError):
        return "Not specified"
    if not math.isfinite(num):
        return "Not specified"
    return f"{int(round(num)):,} km"


def format_power(hp: Optional[int | float]) -> str:
    """Format engine output in horsepower."""
    if hp is None:
        return "Not specified"
    try:
        num = float(hp)
    except (TypeError, ValueError, OverflowError):
        return "Not specified"
    if not math.isfinite(num) or num <= 0:
        return "Not specified"
    return f"{int(round(num)):,} hp"


def format_displacement(cc: Optional[int | float]) -> str:
    """Format engine displacement in cubic centimetres."""
    if cc is None:
        return "Not specified"
    try:
        num = float(cc)
    except (TypeError, ValueError, OverflowError):
        return "Not specified"
    if not math.isfinite(num) or num <= 0:
        return "Not specified"
    return f"{int(round(num)):,} cc"


def format_percent(value: Optional[float], decimals: int = 1) -> str:
    """Format a 0..1 ratio cleanly."""
    if value is None:
        return "—"
    try:
        num = float(value)
    except (TypeError, ValueError, OverflowError):
        return "—"
    if not math.isfinite(num):
        return "—"
    return f"{num * 100:.{decimals}f}%"


def format_optional_text(value: Optional[str | int | float], fallback: str = "Not specified") -> str:
    """Return a clean string or fallback when optional input is blank."""
    if value is None:
        return fallback
    if isinstance(value, float) and not math.isfinite(value):
        return fallback
    text = str(value).strip()
    if not text or text.casefold() in {"none", "nan", "<na>", "n/a", "na"}:
        return fallback
    return text


def format_status_label(value: Any, fallback: str = "Unavailable") -> str:
    """Translate raw backend status codes into user-friendly product labels."""
    if value is None:
        return fallback
    raw = str(value).strip()
    if not raw:
        return fallback
    key = raw.casefold().replace(" ", "_")
    if key in STATUS_LABELS:
        return STATUS_LABELS[key]
    for source, target in {
        "module1": "estimated price",
        "module2": "vehicle market matches",
        "module3": "similar listing",
        "module4": "price scenarios",
        "module5": "deal assessment",
        "module6": "negotiation guidance",
        "prediction_interval": "estimated price range",
    }.items():
        key = key.replace(source, target)
    return key.replace("_", " ").strip().capitalize()
