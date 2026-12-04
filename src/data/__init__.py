"""Data loading, schema contracts, normalization, and grouped splitting for CarWise."""

from src.data.clean_and_normalize import (
    add_investigation_flags,
    assign_listing_groups,
    clean_and_normalize,
    normalize_make,
    normalize_model,
    standardize_categories,
)
from src.data.schema import (
    CLEANED_D2_COLUMNS,
    CORE_CATEGORICAL_FEATURES,
    CORE_NUMERIC_FEATURES,
    IDENTIFIER_COLS,
    LEAKAGE_COLS,
    METADATA_COLS,
    RAW_D2_COLUMNS,
    SEPARATE_EVAL_COLS,
    TARGET_COL,
    TIMESTAMP_COLS,
    resolve_d2_cleaned_path,
    resolve_d2_raw_path,
    validate_d2_schema,
)
from src.data.splits import assert_no_group_overlap, grouped_train_cal_test_split

__all__ = [
    "CLEANED_D2_COLUMNS",
    "CORE_CATEGORICAL_FEATURES",
    "CORE_NUMERIC_FEATURES",
    "IDENTIFIER_COLS",
    "LEAKAGE_COLS",
    "METADATA_COLS",
    "RAW_D2_COLUMNS",
    "SEPARATE_EVAL_COLS",
    "TARGET_COL",
    "TIMESTAMP_COLS",
    "add_investigation_flags",
    "assert_no_group_overlap",
    "assign_listing_groups",
    "clean_and_normalize",
    "grouped_train_cal_test_split",
    "normalize_make",
    "normalize_model",
    "resolve_d2_cleaned_path",
    "resolve_d2_raw_path",
    "standardize_categories",
    "validate_d2_schema",
]
