"""Read-only retrieval of saved Module 2 association rules."""

from __future__ import annotations

import json
import logging
import re
import unicodedata
from pathlib import Path
from typing import Any, Mapping

import numpy as np
import pandas as pd

from src.association_rules.prepare_transactions import (
    AGE_BINS,
    AGE_LABELS,
    MILEAGE_BINS,
    MILEAGE_LABELS,
    POWER_BINS,
    POWER_LABELS,
)
from src.data.clean_and_normalize import MISSING_TOKENS, clean_and_normalize
from src.data.schema import SNAPSHOT_YEAR


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_M2_RUN_DIR = PROJECT_ROOT / "reports" / "experiments" / "module2-market-patterns-dev-v2-20261208T155000Z"
DEFAULT_TABLES_DIR = DEFAULT_M2_RUN_DIR / "tables"
DEFAULT_AUDIT_PATH = DEFAULT_M2_RUN_DIR / "preparation_audit.json"
RULE_FILES = {
    ("global", "price"): "module2_global_rules_price.csv",
    ("within_brand", "price"): "module2_within_brand_rules_price.csv",
    ("global", "non_price"): "module2_global_rules_nonprice.csv",
    ("within_brand", "non_price"): "module2_within_brand_rules_nonprice.csv",
}
ITEM_PREFIXES = (
    "make_item=", "model_clean=", "age_band=", "mileage_band=", "power_band=",
    "fuel_std=", "transmission_std=", "body_type_std=", "seller_country=", "price_band=",
)
LOGGER = logging.getLogger(__name__)

# The project has no shared country-name normalizer. These cover the retained
# mining countries and common European listing-market aliases.
COUNTRY_ALIASES = {
    "de": "DE", "germany": "DE", "deutschland": "DE",
    "nl": "NL", "netherlands": "NL", "the netherlands": "NL", "nederland": "NL", "holland": "NL",
    "it": "IT", "italy": "IT", "italia": "IT",
    "at": "AT", "austria": "AT", "osterreich": "AT",
    "be": "BE", "belgium": "BE", "belgie": "BE", "belgique": "BE",
    "ch": "CH", "switzerland": "CH", "schweiz": "CH", "suisse": "CH", "svizzera": "CH",
    "es": "ES", "spain": "ES", "espana": "ES",
    "fr": "FR", "france": "FR",
    "dk": "DK", "denmark": "DK", "danmark": "DK",
    "lu": "LU", "luxembourg": "LU", "letzebuerg": "LU",
    "cz": "CZ", "czechia": "CZ", "czech republic": "CZ", "cesko": "CZ",
    "bg": "BG", "bulgaria": "BG", "cy": "CY", "cyprus": "CY",
    "ee": "EE", "estonia": "EE", "fi": "FI", "finland": "FI", "suomi": "FI",
    "gr": "GR", "greece": "GR", "ellada": "GR", "hr": "HR", "croatia": "HR", "hu": "HU", "hungary": "HU",
    "ie": "IE", "ireland": "IE", "is": "IS", "iceland": "IS", "lt": "LT", "lithuania": "LT",
    "lv": "LV", "latvia": "LV", "mt": "MT", "malta": "MT", "no": "NO", "norway": "NO", "norge": "NO",
    "pl": "PL", "poland": "PL", "portugal": "PT", "pt": "PT", "ro": "RO", "romania": "RO",
    "se": "SE", "sweden": "SE", "sverige": "SE", "si": "SI", "slovenia": "SI", "sk": "SK", "slovakia": "SK",
    "gb": "GB", "uk": "GB", "united kingdom": "GB", "great britain": "GB", "england": "GB",
    "rs": "RS", "serbia": "RS", "ua": "UA", "ukraine": "UA", "tr": "TR", "turkey": "TR", "turkiye": "TR",
    "ru": "RU", "russia": "RU", "al": "AL", "albania": "AL", "ba": "BA", "bosnia and herzegovina": "BA",
    "me": "ME", "montenegro": "ME", "mk": "MK", "north macedonia": "MK", "md": "MD", "moldova": "MD",
}


def _country_key(value: object) -> str | None:
    if value is None or pd.isna(value):
        return None
    text = str(value).strip().casefold()
    if text in MISSING_TOKENS:
        return None
    text = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", text)


def _parse_antecedents(value: object) -> tuple[str, ...]:
    """Parse the repository's ` & ` itemset format, preserving delimiters in values."""
    if pd.isna(value) or not str(value).strip():
        return ()
    parts = str(value).split(" & ")
    items: list[str] = []
    for part in parts:
        if any(part.startswith(prefix) for prefix in ITEM_PREFIXES):
            items.append(part)
        elif items:
            items[-1] += " & " + part
        else:
            raise ValueError(f"Unrecognized Module 2 antecedent item: {part!r}")
    return tuple(items)


class MarketPatternsService:
    """Load saved Module 2 rule tables once and retrieve matching patterns."""

    def __init__(
        self,
        tables_dir: str | Path = DEFAULT_TABLES_DIR,
        audit_path: str | Path = DEFAULT_AUDIT_PATH,
        *,
        max_per_group: int = 3,
    ) -> None:
        self.tables_dir = Path(tables_dir)
        self.audit_path = Path(audit_path)
        self.max_per_group = max(1, int(max_per_group))
        with self.audit_path.open(encoding="utf-8") as stream:
            self.audit = json.load(stream)
        numeric = self.audit["numeric_validation"]
        self.top_makes = set(numeric["top_makes_global"])
        self.retained_countries = set(numeric["retained_countries"])
        self.snapshot_year = SNAPSHOT_YEAR
        self.rules: dict[tuple[str, str], pd.DataFrame] = {}
        for key, filename in RULE_FILES.items():
            table = pd.read_csv(self.tables_dir / filename)
            required = {"antecedents_str", "consequent_str", "support", "confidence", "lift"}
            required.add("brand" if key[0] == "within_brand" else "scope")
            missing = required - set(table.columns)
            if missing:
                raise ValueError(f"{filename} is missing required columns: {sorted(missing)}")
            table = table.copy()
            table["_items"] = table["antecedents_str"].map(_parse_antecedents)
            table["_consequent"] = table["consequent_str"].astype(str)
            identity = ["antecedents_str", "consequent_str"]
            if key[0] == "within_brand":
                identity.insert(0, "brand")
            table = table.drop_duplicates(identity, keep="first").reset_index(drop=True)
            self.rules[key] = table

    @staticmethod
    def _finite_number(value: Any) -> float | None:
        number = pd.to_numeric(pd.Series([value]), errors="coerce").iloc[0]
        if pd.isna(number) or not np.isfinite(float(number)):
            return None
        return float(number)

    @staticmethod
    def _cut(value: float | None, bins: tuple[float, ...], labels: tuple[str, ...], *, right: bool = True) -> str | None:
        if value is None:
            return None
        category = pd.cut(pd.Series([value]), bins=bins, labels=labels, right=right).iloc[0]
        return None if pd.isna(category) else str(category)

    def _encode_vehicle(self, vehicle: Mapping[str, Any]) -> tuple[set[str], str | None, list[str]]:
        # Only documented vehicle features reach the shared cleaner; asking/target prices are never read.
        allowed = {
            "make", "make_clean", "model", "model_clean", "reg_year", "vehicle_age",
            "mileage_km", "power_hp", "fuel", "fuel_std", "transmission", "transmission_std",
            "body_type", "body_type_std", "seller_country",
        }
        raw = {k: v for k, v in dict(vehicle).items() if k in allowed}
        clean = clean_and_normalize(pd.DataFrame([raw]), compute_normalized_groups=False, add_flags=False).iloc[0]
        items: set[str] = set()
        omitted: list[str] = []

        def add_item(field: str, column: str, prefix: str | None = None) -> str | None:
            value = clean.get(column)
            if pd.isna(value) or str(value).strip().lower() in MISSING_TOKENS:
                omitted.append(field)
                return None
            text = str(value).strip()
            items.add(f"{prefix or column}={text}")
            return text

        make = add_item("make", "make_clean")
        if make is not None:
            items.discard(f"make_clean={make}")
            items.add(f"make_item={make if make in self.top_makes else 'other_make'}")
        model = add_item("model", "model_clean")

        age_raw = self._finite_number(clean.get("vehicle_age"))
        if age_raw is not None and age_raw < 0:
            age_raw = None
        age = self._cut(age_raw, AGE_BINS, AGE_LABELS)
        if age is None:
            omitted.append("vehicle_age")
        else:
            items.add(f"age_band={age}")

        mileage = self._finite_number(clean.get("mileage_km"))
        if mileage is not None and (mileage < 0 or mileage > 1_000_000):
            mileage = None
        mileage_band = self._cut(mileage, MILEAGE_BINS, MILEAGE_LABELS)
        if mileage_band is None:
            omitted.append("mileage_km")
        else:
            items.add(f"mileage_band={mileage_band}")

        horsepower = self._finite_number(clean.get("power_hp"))
        if horsepower is not None and horsepower <= 0:
            horsepower = None
        power_band = self._cut(horsepower, POWER_BINS, POWER_LABELS)
        if power_band is None:
            omitted.append("power_hp")
        else:
            items.add(f"power_band={power_band}")

        for field, column in (("fuel", "fuel_std"), ("transmission", "transmission_std"), ("body_type", "body_type_std")):
            add_item(field, column)

        country_key = _country_key(clean.get("seller_country"))
        country = COUNTRY_ALIASES.get(country_key) if country_key is not None else None
        if country is None:
            omitted.append("seller_country")
        else:
            items.add(f"seller_country={country if country in self.retained_countries else 'other_country'}")

        return items, make, omitted

    @staticmethod
    def _jaccard(left: tuple[str, ...], right: tuple[str, ...]) -> float:
        a, b = set(left), set(right)
        return len(a & b) / len(a | b) if a or b else 1.0

    def _match_group(
        self,
        rules: pd.DataFrame,
        encoded: set[str],
        *,
        scope: str,
        max_count: int,
        brand: str | None = None,
    ) -> list[dict[str, Any]]:
        if rules.empty:
            return []
        candidates = rules
        if scope == "within_brand":
            if brand is None:
                return []
            candidates = candidates.loc[candidates["brand"].astype(str) == brand]
        candidates = candidates.loc[candidates["_items"].map(lambda antecedents: bool(antecedents) and set(antecedents).issubset(encoded))].copy()
        if candidates.empty:
            return []
        candidates["_antecedent_count"] = candidates["_items"].map(len)
        # Rules already meet the mining support filters. The simple support × lift
        # score rewards both population coverage and association strength.
        candidates["_selection_score"] = candidates["support"] * candidates["lift"]
        candidates["_model_specific"] = candidates["_items"].map(
            lambda antecedents: int(any(item.startswith("model_clean=") for item in antecedents))
        )
        candidates = candidates.sort_values(
            ["_model_specific", "_selection_score", "_antecedent_count", "support", "lift"],
            ascending=[False, False, False, False, False], kind="mergesort",
        )
        selected: list[dict[str, Any]] = []
        for _, row in candidates.iterrows():
            antecedents = tuple(row["_items"])
            if any(
                row["_consequent"] == prior["consequent"]
                and self._jaccard(antecedents, tuple(prior["antecedents"])) >= 0.60
                for prior in selected
            ):
                continue
            selected.append({
                "antecedents": list(antecedents),
                "consequent": str(row["_consequent"]),
                "support": float(row["support"]),
                "confidence": float(row["confidence"]),
                "lift": float(row["lift"]),
                "support_count": int(row.get("support_count", round(float(row["support"]) * float(row.get("transactions_in_scope", 0))))),
                "transactions_in_scope": int(row.get("transactions_in_scope", 0)),
                "metric_scope": "global" if scope == "global" else f"within_brand:{brand}",
                "matched_attributes": list(antecedents),
            })
            if len(selected) >= max_count:
                break
        return selected

    def retrieve_patterns(self, vehicle: Mapping[str, Any], *, max_per_group: int | None = None) -> dict[str, Any]:
        """Return matched saved rules for one original vehicle feature mapping."""
        if not isinstance(vehicle, Mapping):
            raise TypeError("vehicle must be a mapping of feature names to values")
        encoded, brand, omitted = self._encode_vehicle(vehicle)
        limit = self.max_per_group if max_per_group is None else max(1, int(max_per_group))
        results = {
            (scope, kind): self._match_group(self.rules[(scope, kind)], encoded, scope=scope, max_count=limit, brand=brand)
            for scope in ("global", "within_brand")
            for kind in ("price", "non_price")
        }
        matched = any(results.values())
        return {
            "status": "matched" if matched else "no_match",
            "global_price_patterns": results[("global", "price")],
            "global_non_price_patterns": results[("global", "non_price")],
            "within_brand_price_patterns": results[("within_brand", "price")],
            "within_brand_non_price_patterns": results[("within_brand", "non_price")],
            "canonical_brand": brand,
            "matched_attributes": sorted(encoded),
            "omitted_attributes": sorted(set(omitted)),
            "metric_scopes": {"global": "global transactions", "within_brand": f"transactions for brand {brand}" if brand else None},
        }
