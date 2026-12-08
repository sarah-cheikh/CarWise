"""Formatting helpers for currency, percentages, mileage, and deltas."""

from __future__ import annotations

from typing import Optional

CURRENCY_SYMBOLS: dict[str, str] = {
    "EUR": "€",
    "GBP": "£",
    "CHF": "CHF ",
    "USD": "$",
    "PLN": "zł ",
}


def format_currency(amount: Optional[float], currency: str = "EUR", decimals: int = 0) -> str:
    """Format a monetary amount with its currency symbol."""
    if amount is None:
        return "Not specified"
    symbol = CURRENCY_SYMBOLS.get(currency.upper(), f"{currency.upper()} ")
    sign = "-" if amount < 0 else ""
    abs_val = abs(amount)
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
    return f"{format_currency(low, currency)}–{format_currency(high, currency)}"


def format_delta_currency(
    value: Optional[float],
    reference: Optional[float],
    currency: str = "EUR",
) -> str:
    """Format absolute and percentage difference relative to a reference price."""
    if value is None or reference is None or reference == 0:
        return "—"
    diff = value - reference
    pct = (diff / reference) * 100.0
    sign = "+" if diff > 0 else ("-" if diff < 0 else "")
    abs_diff = format_currency(abs(diff), currency)
    return f"{sign}{abs_diff} ({pct:+.1f}%)"


def format_mileage(km: Optional[int | float]) -> str:
    """Format odometer reading in kilometres."""
    if km is None:
        return "Not specified"
    return f"{int(round(km)):,} km"


def format_power(hp: Optional[int | float]) -> str:
    """Format engine output in horsepower."""
    if hp is None:
        return "Not specified"
    return f"{int(round(hp)):,} hp"


def format_displacement(cc: Optional[int | float]) -> str:
    """Format engine displacement in cubic centimetres."""
    if cc is None:
        return "Not specified"
    return f"{int(round(cc)):,} cc"


def format_percent(value: Optional[float], decimals: int = 1) -> str:
    """Format a 0..1 ratio or percentage cleanly."""
    if value is None:
        return "—"
    return f"{value * 100:.{decimals}f}%"


def format_optional_text(value: Optional[str | int | float], fallback: str = "Not specified") -> str:
    """Return a clean string or fallback when optional input is blank."""
    if value is None:
        return fallback
    if isinstance(value, str) and not value.strip():
        return fallback
    return str(value)
