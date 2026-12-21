"""
Module 1 - Data Loading and Validation Utilities.

This module reads:
1. Sample or user-uploaded workloads from a CSV file.
2. Editable pricing assumptions and default scoring weights from config/pricing.json.

All later modules (scoring, cost calculation, UI, charts, and reports) will
reuse these helper functions instead of hard-coding paths or values.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Tuple, Union

import pandas as pd

# Project root folder (parent of the src/ folder)
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_WORKLOADS_PATH = PROJECT_ROOT / "data" / "sample_workloads.csv"
DEFAULT_PRICING_PATH = PROJECT_ROOT / "config" / "pricing.json"

# Columns that every workload CSV must contain
REQUIRED_WORKLOAD_COLUMNS: List[str] = [
    "workload_id",
    "workload_name",
    "organization_type",
    "avg_load_vcpu",
    "peak_load_vcpu",
    "storage_gb",
    "monthly_egress_gb",
    "data_classification",
    "regulatory_constraints",
    "traffic_pattern",
    "monthly_budget_usd",
    "max_latency_ms",
    "expected_lifetime_months",
    "data_residency_required",
    "shared_community_need",
]

# Allowed categorical values for dropdowns and validation
VALID_DATA_CLASSIFICATIONS = ["Public", "Internal", "Confidential", "Restricted"]
VALID_TRAFFIC_PATTERNS = ["Steady", "Variable", "Bursty", "Spiky", "Seasonal"]
VALID_YES_NO = ["Yes", "No"]

# Top-level sections required in config/pricing.json
REQUIRED_PRICING_SECTIONS: List[str] = [
    "metadata",
    "public_cloud",
    "private_cloud",
    "hybrid_cloud",
    "community_cloud",
    "default_scoring_weights",
]


def load_pricing_config(
    config_path: Union[str, Path] = DEFAULT_PRICING_PATH,
) -> Dict[str, Any]:
    """Load and validate the editable pricing configuration from JSON."""
    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"Pricing config not found: {path}")

    with path.open("r", encoding="utf-8") as file:
        config = json.load(file)

    missing_sections = [
        section for section in REQUIRED_PRICING_SECTIONS if section not in config
    ]
    if missing_sections:
        raise ValueError(
            f"pricing.json is missing required sections: {', '.join(missing_sections)}"
        )

    # Confirm default scoring weights add up to 100%
    weights = config["default_scoring_weights"]
    total_weight = sum(weights.values())
    if abs(total_weight - 100) > 0.01:
        raise ValueError(
            f"default_scoring_weights must sum to 100, got {total_weight}"
        )

    return config


def validate_workloads_df(df: pd.DataFrame) -> Tuple[bool, List[str]]:
    """
    Check that a workload DataFrame has all required columns and sensible values.

    Returns:
        (is_valid, list_of_error_messages)
    """
    errors: List[str] = []

    if df.empty:
        return False, ["The workloads file contains no rows."]

    # 1. Check required columns exist
    missing_cols = [
        col for col in REQUIRED_WORKLOAD_COLUMNS if col not in df.columns
    ]
    if missing_cols:
        errors.append(f"Missing required columns: {', '.join(missing_cols)}")
        return False, errors

    # 2. Check numeric rules row by row
    for idx, row in df.iterrows():
        label = row.get("workload_id", f"Row {idx + 1}")

        avg_load = float(row["avg_load_vcpu"])
        peak_load = float(row["peak_load_vcpu"])
        if avg_load <= 0:
            errors.append(f"{label}: avg_load_vcpu must be greater than 0.")
        if peak_load < avg_load:
            errors.append(f"{label}: peak_load_vcpu must be >= avg_load_vcpu.")
        if float(row["storage_gb"]) < 0:
            errors.append(f"{label}: storage_gb cannot be negative.")
        if float(row["monthly_egress_gb"]) < 0:
            errors.append(f"{label}: monthly_egress_gb cannot be negative.")
        if float(row["monthly_budget_usd"]) <= 0:
            errors.append(f"{label}: monthly_budget_usd must be greater than 0.")
        if float(row["max_latency_ms"]) <= 0:
            errors.append(f"{label}: max_latency_ms must be greater than 0.")
        if float(row["expected_lifetime_months"]) <= 0:
            errors.append(f"{label}: expected_lifetime_months must be greater than 0.")

        # 3. Check allowed category values
        data_class = str(row["data_classification"]).strip()
        if data_class not in VALID_DATA_CLASSIFICATIONS:
            errors.append(
                f"{label}: invalid data_classification '{data_class}'. "
                f"Expected one of {VALID_DATA_CLASSIFICATIONS}."
            )

        traffic = str(row["traffic_pattern"]).strip()
        if traffic not in VALID_TRAFFIC_PATTERNS:
            errors.append(
                f"{label}: invalid traffic_pattern '{traffic}'. "
                f"Expected one of {VALID_TRAFFIC_PATTERNS}."
            )

    return len(errors) == 0, errors


def load_workloads_csv(
    csv_path_or_buffer: Union[str, Path, Any] = DEFAULT_WORKLOADS_PATH,
) -> pd.DataFrame:
    """
    Load workloads from a CSV file path or an uploaded file-like buffer.

    Raises ValueError if validation fails.
    """
    if isinstance(csv_path_or_buffer, (str, Path)):
        path = Path(csv_path_or_buffer)
        if not path.exists():
            raise FileNotFoundError(f"Workloads CSV not found: {path}")
        df = pd.read_csv(path)
    else:
        df = pd.read_csv(csv_path_or_buffer)

    # Keep blank regulatory constraints readable as "None" instead of NaN
    if "regulatory_constraints" in df.columns:
        df["regulatory_constraints"] = df["regulatory_constraints"].fillna("None")
    if "notes" in df.columns:
        df["notes"] = df["notes"].fillna("")

    is_valid, errors = validate_workloads_df(df)
    if not is_valid:
        raise ValueError("Workload validation failed:\n- " + "\n- ".join(errors))

    return df


if __name__ == "__main__":
    # Quick command-line self-test for Module 1
    print("=== Module 1 Self-Test ===")
    pricing = load_pricing_config()
    print(f"[OK] Loaded pricing.json (Currency: {pricing['metadata']['currency']})")
    print(
        f"[OK] Default scoring weights total: "
        f"{sum(pricing['default_scoring_weights'].values())}%"
    )

    workloads = load_workloads_csv()
    print(f"[OK] Loaded {len(workloads)} valid sample workloads from CSV:")
    print(
        workloads[
            [
                "workload_id",
                "workload_name",
                "avg_load_vcpu",
                "peak_load_vcpu",
                "data_classification",
                "regulatory_constraints",
                "traffic_pattern",
                "monthly_budget_usd",
            ]
        ].to_string(index=False)
    )
    print("\nModule 1 data check passed successfully!")
