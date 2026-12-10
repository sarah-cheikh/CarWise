"""Plain-language helpers: turn backend codes into sentences a car buyer understands."""

from __future__ import annotations

from typing import Any

from app.utils.constants import REASON_LABELS

_ORDERED_REPLACEMENTS: tuple[tuple[str, str], ...] = (
    ("module1 prediction interval", "the model's historical prediction interval"),
    ("module1 point prediction", "the estimated price from the price model"),
    ("module3 price stats", "prices of similar cars"),
    ("module1", "the price model"),
    ("module2", "vehicle market matches"),
    ("module3", "similar cars"),
    ("module4", "price scenarios"),
    ("module5", "deal assessment"),
    ("module6", "negotiation"),
    ("prediction interval", "model prediction interval"),
    ("price reference ineligible", "price reference unavailable"),
    ("comparables", "similar cars"),
    ("comparable", "similar car"),
)


def plain_reason(value: Any) -> str:
    """Return a friendly sentence/phrase for any backend reason or basis code."""
    raw = str(value or "").strip()
    if not raw:
        return "Not available"
    if raw in REASON_LABELS:
        return REASON_LABELS[raw]
    text = raw.replace("_", " ").lower()
    for source, target in _ORDERED_REPLACEMENTS:
        text = text.replace(source, target)
    text = " ".join(text.split())
    return text[:1].upper() + text[1:]


def signal_phrase(value: Any, subject: str) -> str:
    """Describe a below/within/above signal in one short sentence."""
    key = str(value or "unavailable").strip().lower()
    return {
        "below": f"{subject}: the asking price is below the usual range.",
        "within": f"{subject}: the asking price is inside the usual range.",
        "above": f"{subject}: the asking price is above the usual range.",
    }.get(key, f"{subject}: not available for this car.")


def verdict_summary(summary: dict[str, Any]) -> dict[str, str]:
    """Build the headline verdict (tone, title, message) shown on the Overview."""
    status = str(summary.get("deal_status") or "unavailable").strip().lower()
    reasons = summary.get("deal_reasons") or []
    conflict = "module1_module3_conflicting_signals" in reasons
    pct = summary.get("asking_vs_estimate_pct")

    gap = ""
    if isinstance(pct, (int, float)):
        direction = "above" if pct > 0 else "below"
        gap = f" The asking price is about {abs(pct):.0f}% {direction} our estimated price."

    if conflict and status == "insufficient_evidence":
        return {
            "tone": "warning",
            "title": "Mixed signals",
            "message": "The model estimate and eligible comparable listings point in different directions. Review both references before drawing a conclusion." + gap,
        }
    if status == "underpriced":
        return {
            "tone": "success",
            "title": "Below available price references",
            "message": "The asking price is below the available model and comparable-listing references. Check vehicle history and condition; this is not a verified transaction value." + gap,
        }
    if status == "within_expected_range":
        return {
            "tone": "teal",
            "title": "Within available reference ranges",
            "message": "The asking price falls within the available model and comparable-listing references. These are advertised prices, not completed sales." + gap,
        }
    if status == "overpriced":
        return {
            "tone": "danger",
            "title": "Above available price references",
            "message": "The asking price is above the available model and comparable-listing references. Review their coverage and uncertainty before deciding how to proceed." + gap,
        }
    return {
        "tone": "neutral",
        "title": "Not enough evidence for a clear verdict",
        "message": "There is not enough eligible evidence to compare the asking price with confidence." + gap,
    }


import re as _re

_TEXT_RULES: tuple[tuple[str, str], ...] = (
    (r"module\s*1\s+model\s+estimate", "Price estimate"),
    (r"module\s*3\s+verified\s+comparable\s+listings", "Similar cars for sale"),
    (r"module\s*4\s+conditional\s+future\s+ownership\s+projection", "Price Scenarios"),
    (r"module\s*2\s+market\s+(?:context|patterns?)", "Vehicle Market Matches"),
    (r"the\s+conditional\s+projection\s+estimates", "we estimate"),
    (r"a\s+cross-sectional\s+advertised-price\s+projection", "a rough estimate based on today's asking prices of older cars"),
    (r"cross-sectional\s+advertised-price\s+projection", "rough estimate based on today's asking prices of older cars"),
    (r"90%\s+prediction\s+interval", "90% model prediction interval"),
    (r"eligible\s+verified\s+similar\s+listings", "very similar cars"),
    (r"verified\s+comparable\s+listings", "very similar cars"),
    (r"verified\s+similar\s+listings", "very similar cars"),
    (r"comparable\s+listings", "similar cars"),
    (r"conditional\s+future\s+ownership", "future"),
    (r"module\s*1", "price model"),
    (r"module\s*2", "vehicle market matches"),
    (r"module\s*3", "similar cars"),
    (r"module\s*4", "price scenarios"),
    (r"module\s*5", "deal assessment"),
    (r"module\s*6", "negotiation"),
    (r"advertised", "asking"),
)


def simplify_text(value: Any) -> str:
    """Rewrite technical backend sentences (Module 1, 90% prediction interval...) in plain words."""
    text = str(value or "").strip()
    if not text:
        return text
    for pattern, replacement in _TEXT_RULES:
        text = _re.sub(pattern, replacement, text, flags=_re.IGNORECASE)
    return text[:1].upper() + text[1:]
