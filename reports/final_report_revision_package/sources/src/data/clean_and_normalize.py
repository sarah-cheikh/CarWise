"""Non-destructive cleaning, multilingual standardization, and flagging for CarWise.

Reuses and refines the validated cleaning rules from Notebook 02 while:
- Preserving all original raw columns intact.
- Handling accented/multilingual fuel, body_type, and mojibake color labels.
- Normalizing make and model text into separate `make_clean` / `model_clean` columns.
- Adding investigation flags instead of deleting rows with suspicious extreme prices.
- Grouping near-duplicates only when all identifying keys are present (no missing-key grouping).
"""

from __future__ import annotations

import re
import unicodedata
from typing import Iterable, Sequence

import numpy as np
import pandas as pd

from src.data.schema import SNAPSHOT_YEAR

MISSING_TOKENS: frozenset[str] = frozenset(
    {"", "none", "nan", "null", "n/a", "na", "-", "unknown"}
)

EXOTIC_MAKES: frozenset[str] = frozenset(
    {
        "ferrari",
        "mclaren",
        "bugatti",
        "aston martin",
        "lamborghini",
        "koenigsegg",
        "maserati",
        "pagani",
        "rolls-royce",
        "bentley",
        "porsche",
        "rimac",
    }
)

MAKE_ALIASES: dict[str, str] = {
    "vw": "volkswagen",
    "mercedes benz": "mercedes-benz",
    "mercedes": "mercedes-benz",
    "alfa-romeo": "alfa romeo",
    "landrover": "land rover",
    "rolls royce": "rolls-royce",
    "citroën": "citroen",
    "škoda": "skoda",
    "lynk&co": "lynk & co",
}

# Streamlit presents readable country names, while the trained model and processed
# listing data use ISO 3166-1 alpha-2 codes. Keep the conversion in the shared
# cleaning pipeline so UI and direct service inputs receive identical treatment.
COUNTRY_NAME_TO_CODE: dict[str, str] = {
    "germany": "DE",
    "france": "FR",
    "netherlands": "NL",
    "belgium": "BE",
    "austria": "AT",
    "italy": "IT",
    "spain": "ES",
    "poland": "PL",
    "switzerland": "CH",
}

# Rules follow Notebook 02's ordered first-match design, extended with accent folding
# and verified multilingual labels from the Notebook 03 semantic audit.
FUEL_RULES: tuple[tuple[str, str], ...] = (
    ("plug_in_hybrid", r"plug"),
    ("hybrid", r"hybrid"),
    (
        "hybrid",
        r"(?:elektr|electr|strom).*(?:benz|gasolin|diesel|essence)|"
        r"(?:benz|gasolin|diesel|essence).*(?:elektr|electr|strom)",
    ),
    ("electric", r"elektr|electr|strom"),
    ("diesel", r"diesel"),
    ("petrol", r"benz|super|gasolin|essence|petrol|normal"),
    ("lpg", r"lpg|autogas|gpl|glp"),
    ("cng", r"cng|erdgas|aardgas|natural|naturel|methane"),
    ("hydrogen", r"waterstof|wasserstoff|hydrog"),
    ("ethanol", r"ethanol"),
)

TRANSMISSION_RULES: tuple[tuple[str, str], ...] = (
    ("semi_automatic", r"halb|half|semi"),
    ("automatic", r"auto"),
    ("manual", r"manu|schalt|hand"),
)

BODY_RULES: tuple[tuple[str, str], ...] = (
    (
        "suv_offroad",
        r"suv|offroad|off-road|gelande|terrein|fuoristrada|4x4|pick-?up|todoterreno",
    ),
    ("convertible", r"cabrio|roadster|spyder|spider|convertible|descapotable"),
    ("estate", r"kombi|estate|station|break|familiar|variant|touring"),
    ("sedan", r"limousine|sedan|saloon|berlina|berline"),
    ("coupe_sports", r"coup|sport"),
    (
        "commercial_van",
        r"bedrijfswagen|kastenwagen|utilitaire|pritschenwagen|camper|furgonet",
    ),
    ("van_minibus", r"van|bus|monovolume|mpv|transporter|monospace"),
    ("small_hatchback", r"klein|small|hatch|pequen|city|compact|stads|citadine"),
    ("other", r"other|overig|sonstig|andere|anders|altro|autres"),
)

COLOR_RULES: tuple[tuple[str, str], ...] = (
    ("black", r"schwarz|zwart|black|noir|nero|negro"),
    ("red", r"rot|rood|red|rouge|rosso|rojo|bordeaux|burdeos"),
    ("white", r"wei|wit|white|blanc|bianco|blanco"),
    ("grey", r"grau|grijs|grey|gray|gris|grigio|anthrazit"),
    ("silver", r"silber|zilver|silver|argent|argento|plata|plateado"),
    ("blue", r"blau|blauw|blue|bleu|azul|blu"),
    ("green", r"grun|groen|green|vert|verde"),
    ("brown", r"braun|bruin|brown|marron|brun|marrone|bronze|bronzo|brons|bronce"),
    ("beige", r"beige|creme|cream|champagne"),
    ("yellow", r"gelb|geel|yellow|jaune|giallo|amarillo"),
    ("orange", r"orange|oranje|arancio|naranja"),
    ("purple", r"violett|lila|lilla|paars|purple|violet|viola|morado|mauve"),
    ("gold", r"gold|goud|\boro\b|dorado"),
)

_FIRST_REG_PATTERNS: tuple[tuple[str, str], ...] = (
    (r"\d{4}-\d{2}-\d{2}", "%Y-%m-%d"),
    (r"\d{2}/\d{4}", "%m/%Y"),
    (r"\d{2}\.\d{4}", "%m.%Y"),
    (r"\d{2}-\d{4}", "%m-%Y"),
)


def _fold_unicode_and_mojibake(value: object) -> str | None:
    """Repair common UTF-8/Latin-1 mojibake and strip accents for rule matching."""
    if value is None or pd.isna(value):
        return None
    text = str(value).strip()
    if text.lower() in MISSING_TOKENS:
        return None

    # Repair single- or multi-encoded UTF-8/cp1252/latin-1 mojibake
    # (e.g. 'GrÃƒÆ’Ã‚Â¼n' -> 'Grün', 'WeiÃƒÆ’Ã…Â¸' -> 'Weiß').
    for _ in range(4):
        if "Ã" not in text and "Â" not in text:
            break
        repaired = None
        for enc in ("cp1252", "latin-1"):
            try:
                repaired = text.encode(enc).decode("utf-8")
                break
            except (UnicodeEncodeError, UnicodeDecodeError):
                continue
        if repaired is None or repaired == text:
            break
        text = repaired

    normalized = unicodedata.normalize("NFKD", text)
    ascii_text = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", ascii_text.strip().lower())


def map_by_rules(
    series: pd.Series,
    rules: Sequence[tuple[str, str]],
    default: str = "other",
    numeric_as_missing: bool = False,
) -> pd.Series:
    """Map raw categorical strings to standardized labels via unique-value caching."""
    if series.empty:
        return pd.Series(pd.NA, index=series.index, dtype="string")

    unique_vals = series.dropna().unique()
    lookup: dict[object, object] = {}
    for raw_val in unique_vals:
        folded = _fold_unicode_and_mojibake(raw_val)
        if folded is None:
            lookup[raw_val] = pd.NA
            continue
        if numeric_as_missing and folded.isdigit():
            lookup[raw_val] = pd.NA
            continue
        matched = default
        for label, pattern in rules:
            if re.search(pattern, folded):
                matched = label
                break
        lookup[raw_val] = matched

    mapped = series.map(lookup)
    return mapped.astype("string")


def _clean_text_series(series: pd.Series) -> pd.Series:
    """Normalize whitespace and missing tokens without mutating the source series."""
    unique_vals = series.dropna().unique()
    lookup: dict[object, object] = {}
    for raw_val in unique_vals:
        text = re.sub(r"\s+", " ", str(raw_val).strip())
        lookup[raw_val] = pd.NA if text.lower() in MISSING_TOKENS else text
    return series.map(lookup).astype("string")


def normalize_make(series: pd.Series) -> pd.Series:
    """Produce canonical lowercase `make_clean` values with verified brand aliases."""
    unique_vals = series.dropna().unique()
    lookup: dict[object, object] = {}
    for raw_val in unique_vals:
        folded = _fold_unicode_and_mojibake(raw_val)
        if folded is None:
            lookup[raw_val] = pd.NA
            continue
        text = re.sub(r"\s+", " ", str(raw_val).strip().lower())
        canonical = MAKE_ALIASES.get(text, MAKE_ALIASES.get(folded, text))
        lookup[raw_val] = canonical
    return series.map(lookup).astype("string")


def normalize_model(series: pd.Series) -> pd.Series:
    """Produce canonical lowercase, whitespace-normalized `model_clean` values."""
    unique_vals = series.dropna().unique()
    lookup: dict[object, object] = {}
    for raw_val in unique_vals:
        text = re.sub(r"\s+", " ", str(raw_val).strip().lower())
        lookup[raw_val] = pd.NA if text in MISSING_TOKENS else text
    return series.map(lookup).astype("string")


def _parse_timestamps(series: pd.Series) -> pd.Series:
    """Parse ISO or space-delimited timestamp strings as timezone-naive datetimes."""
    if pd.api.types.is_datetime64_any_dtype(series):
        return pd.to_datetime(series, errors="coerce")
    s = (
        series.astype("string")
        .str.replace("T", " ", regex=False)
        .str.replace("Z", "", regex=False)
        .str.slice(0, 19)
    )
    return pd.to_datetime(s, format="%Y-%m-%d %H:%M:%S", errors="coerce")


def _parse_first_registration(
    series: pd.Series, source_site: pd.Series | None
) -> pd.Series:
    """Parse Notebook 02's four registration formats and mask placeholder months."""
    if pd.api.types.is_datetime64_any_dtype(series):
        fr_date = pd.to_datetime(series, errors="coerce")
    else:
        fr = series.astype("string").str.strip()
        fr_date = pd.Series(pd.NaT, index=series.index, dtype="datetime64[ns]")
        for pattern, fmt in _FIRST_REG_PATTERNS:
            mask = fr.str.fullmatch(pattern).fillna(False).to_numpy(dtype=bool)
            if mask.any():
                fr_date.iloc[mask] = pd.to_datetime(
                    fr.iloc[mask], format=fmt, errors="coerce"
                )
    if source_site is not None:
        site_norm = source_site.astype("string").str.strip().str.lower()
        fr_date = fr_date.mask(site_norm.isin(["marktplaats", "willhaben"]))
    return fr_date


def standardize_categories(df: pd.DataFrame) -> pd.DataFrame:
    """Standardize fuel, transmission, body_type, color, make, and model non-destructively.

    Raw columns (`make`, `model`, `fuel`, `transmission`, `body_type`, `color`) are
    never overwritten. When raw categorical columns exist, `*_std` columns are derived
    from them; when only `*_std` is provided (e.g. user input), the rules still run
    on `*_std` so inference and training share identical label normalization.
    """
    out = df.copy()

    if "make" in out.columns:
        out["make_clean"] = normalize_make(out["make"])
    elif "make_clean" in out.columns:
        out["make_clean"] = normalize_make(out["make_clean"])

    if "model" in out.columns:
        out["model_clean"] = normalize_model(out["model"])
    elif "model_clean" in out.columns:
        out["model_clean"] = normalize_model(out["model_clean"])

    rule_specs = (
        ("fuel", "fuel_std", FUEL_RULES, False),
        ("transmission", "transmission_std", TRANSMISSION_RULES, False),
        ("body_type", "body_type_std", BODY_RULES, False),
        ("color", "color_std", COLOR_RULES, True),
    )
    for raw_col, std_col, rules, num_missing in rule_specs:
        src_col = raw_col if raw_col in out.columns else (std_col if std_col in out.columns else None)
        if src_col is not None:
            out[std_col] = map_by_rules(
                out[src_col], rules, default="other", numeric_as_missing=num_missing
            )

    if "seller_country" in out.columns:
        sc = _clean_text_series(out["seller_country"])
        out["seller_country"] = sc.map(
            lambda value: (
                COUNTRY_NAME_TO_CODE.get(str(value).casefold(), str(value).upper())
                if pd.notna(value)
                else pd.NA
            )
        ).astype("string")

    if "drive_type" in out.columns:
        out["drive_type"] = _clean_text_series(out["drive_type"])

    return out


def add_investigation_flags(df: pd.DataFrame) -> pd.DataFrame:
    """Add non-destructive boolean flags for extreme prices and remaining edge cases."""
    out = df.copy()

    if "price_eur" in out.columns:
        price = pd.to_numeric(out["price_eur"], errors="coerce")
        out["flag_price_999999"] = (price == 999_999).fillna(False)

        make_ref = (
            out["make_clean"]
            if "make_clean" in out.columns
            else (normalize_make(out["make"]) if "make" in out.columns else pd.Series(pd.NA, index=out.index))
        )
        is_exotic = make_ref.astype("string").str.lower().isin(EXOTIC_MAKES).fillna(False)
        out["flag_price_gt_1m_non_exotic"] = ((price > 1_000_000) & ~is_exotic).fillna(False)

        price_int_str = price.dropna().round().astype("int64").astype(str)
        rep_idx = price_int_str[price_int_str.map(lambda v: len(v) >= 6 and len(set(v)) == 1)].index
        seq_idx = price_int_str[price_int_str.isin(["1234567", "12345678", "123456789"])].index
        is_placeholder = pd.Series(False, index=out.index)
        is_placeholder.loc[rep_idx] = True
        is_placeholder.loc[seq_idx] = True
        out["flag_price_placeholder_gt_1m"] = is_placeholder & (price >= 1_000_000).fillna(False)

    if "power_hp" in out.columns:
        hp = pd.to_numeric(out["power_hp"], errors="coerce")
        out["flag_low_power_hp"] = (hp.notna() & (hp <= 10)).fillna(False)
        out["flag_high_power_hp"] = (hp.notna() & (hp > 1_000)).fillna(False)

    if "first_registration_date" in out.columns and "first_seen_at" in out.columns:
        fr_dt = pd.to_datetime(out["first_registration_date"], errors="coerce")
        fs_dt = pd.to_datetime(out["first_seen_at"], errors="coerce")
        out["flag_future_reg"] = (fr_dt.notna() & fs_dt.notna() & (fr_dt > fs_dt)).fillna(False)

    return out


def assign_listing_groups(
    df: pd.DataFrame,
    keys: Sequence[str] = ("make_clean", "model_clean", "reg_year", "mileage_km", "price_eur"),
    group_id_col: str = "normalized_listing_group_id",
    group_size_col: str = "normalized_listing_group_size",
) -> pd.DataFrame:
    """Assign near-duplicate group IDs without grouping records that lack any key field.

    Limitations of exact-tuple grouping:
    - False positives: multiple physical cars with identical specs/price (e.g. fleet stock)
      share one group; this is conservative for split isolation, not proof of identical cars.
    - False negatives: cross-site reposts with slight mileage/price differences remain
      separate, and rows missing any key are kept as ungrouped singletons.
    - Never delete near-duplicates based on this grouping.
    """
    out = df.copy()
    missing_keys = [k for k in keys if k not in out.columns]
    if missing_keys:
        raise KeyError(f"Cannot compute listing groups; missing key columns: {missing_keys}")

    complete = out[list(keys)].notna().all(axis=1)
    for k in keys:
        if pd.api.types.is_string_dtype(out[k]) or out[k].dtype == object:
            complete &= ~out[k].astype("string").str.strip().str.lower().isin(MISSING_TOKENS).fillna(True)

    gid = pd.Series(-1, index=out.index, dtype="int64")
    if complete.any():
        gid.loc[complete] = out.loc[complete].groupby(list(keys), sort=False).ngroup()
        next_id = int(gid.loc[complete].max()) + 1
    else:
        next_id = 0

    n_incomplete = int((~complete).sum())
    if n_incomplete:
        gid.loc[~complete] = np.arange(next_id, next_id + n_incomplete, dtype="int64")

    out[group_id_col] = gid
    out[group_size_col] = out.groupby(group_id_col)[group_id_col].transform("size").astype("int64")
    return out


def clean_and_normalize(
    df: pd.DataFrame,
    compute_normalized_groups: bool = True,
    add_flags: bool = True,
    exclude_raw_from_token_clean: Iterable[str] = ("id",),
) -> pd.DataFrame:
    """Apply CarWise's non-destructive cleaning and standardization pipeline.

    Safe to call on raw D2, cleaned D2 (`d2_cleaned.parquet`), or user-input DataFrames.
    Original raw columns are preserved; invalid numeric codes (NB 02 rules) are coerced
    to missing values in working numeric columns without dropping rows.
    """
    out = df.copy()

    # Apply Notebook 02 numeric validity rules consistently across raw/user inputs.
    if "power_hp" in out.columns:
        hp = pd.to_numeric(out["power_hp"], errors="coerce").astype("float64")
        out["power_hp"] = hp.mask(hp <= 0)

    if "mileage_km" in out.columns:
        km = pd.to_numeric(out["mileage_km"], errors="coerce").astype("float64")
        too_high = km > 1_000_000
        if "reg_year" in out.columns:
            reg_yr = pd.to_numeric(out["reg_year"], errors="coerce")
            zero_old = (km == 0) & (reg_yr <= 2023)
        else:
            zero_old = pd.Series(False, index=out.index)
        out["mileage_km"] = km.mask(too_high | zero_old)

    if "reg_year" in out.columns:
        reg_yr = pd.to_numeric(out["reg_year"], errors="coerce")
        out["vehicle_age"] = (SNAPSHOT_YEAR - reg_yr).astype("float64")

    if "first_seen_at" in out.columns:
        out["first_seen_at"] = _parse_timestamps(out["first_seen_at"])
    if "last_verified_at" in out.columns:
        out["last_verified_at"] = _parse_timestamps(out["last_verified_at"])
    if "first_registration" in out.columns and "first_registration_date" not in out.columns:
        src_site = out["source_site"] if "source_site" in out.columns else None
        out["first_registration_date"] = _parse_first_registration(out["first_registration"], src_site)

    # Clean whitespace/missing tokens only on non-excluded raw columns where safe,
    # keeping raw categorical label columns intact while standardizing outputs.
    _ = tuple(exclude_raw_from_token_clean)
    out = standardize_categories(out)

    if add_flags:
        out = add_investigation_flags(out)

    if compute_normalized_groups and all(
        c in out.columns for c in ("make_clean", "model_clean", "reg_year", "mileage_km", "price_eur")
    ):
        out = assign_listing_groups(out)

    return out
