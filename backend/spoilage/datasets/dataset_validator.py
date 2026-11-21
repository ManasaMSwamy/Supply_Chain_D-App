"""Dataset validation for PharmaTrack spoilage prediction.

Real-world validation pipeline. No synthetic labels are treated as real.
"""

import csv
import json
from datetime import datetime
from typing import List, Dict, Any, Optional

REQUIRED_COLUMNS = [
    "batch_id",
    "medicine_id",
    "medicine_name",
    "temperature",
    "humidity",
    "exposure_duration_hours",
    "min_temp",
    "max_temp",
    "min_humidity",
    "max_humidity",
    "spoilage_label",
    "label_source",
    "label_verification_date",
]

VALID_LABELS = {"0", "1", 0, 1, "spoiled", "not_spoiled", True, False}

REQUIRED_METADATA_FIELDS = [
    "dataset_name",
    "source",
    "source_url",
    "license",
    "record_count",
    "classification",
    "has_verified_spoilage_labels",
]


def load_csv(path: str) -> List[Dict[str, Any]]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load_json(path: str) -> List[Dict[str, Any]]:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, list):
        return data
    return data.get("records", data if isinstance(data, list) else [])


def validate_records(
    records: List[Dict[str, Any]],
    metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    issues: List[str] = []
    if not records:
        return {
            "valid": False,
            "issues": ["empty_dataset"],
            "n_records": 0,
            "columns": [],
            "missing_columns": list(REQUIRED_COLUMNS),
        }

    cols = set(records[0].keys())
    missing = [c for c in REQUIRED_COLUMNS if c not in cols]
    if missing:
        issues.extend([f"missing_column:{c}" for c in missing])

    seen_ids = set()
    duplicates = 0
    missing_vals = 0
    invalid_temp = 0
    invalid_hum = 0
    invalid_ts = 0
    invalid_labels = 0
    inconsistent_batch = 0

    for r in records:
        batch_id = r.get("batch_id")
        if batch_id in seen_ids:
            duplicates += 1
        seen_ids.add(batch_id)

        # Missing required values
        for c in REQUIRED_COLUMNS:
            if r.get(c) in (None, ""):
                missing_vals += 1
                break

        # Temperature validation
        try:
            t = float(r.get("temperature"))
            if not (-50.0 <= t <= 80.0):
                invalid_temp += 1
        except (TypeError, ValueError):
            invalid_temp += 1

        # Humidity validation
        try:
            h = float(r.get("humidity"))
            if not (0.0 <= h <= 100.0):
                invalid_hum += 1
        except (TypeError, ValueError):
            invalid_hum += 1

        # Timestamp validation
        ts = r.get("label_verification_date") or r.get("timestamp")
        if ts:
            try:
                datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
            except ValueError:
                invalid_ts += 1

        # Label validation
        label = r.get("spoilage_label")
        if label not in VALID_LABELS:
            invalid_labels += 1

        # Batch ID format check
        if batch_id and not str(batch_id).strip():
            inconsistent_batch += 1

    valid = (
        not missing
        and invalid_labels == 0
        and missing_vals == 0
        and invalid_temp == 0
        and invalid_hum == 0
    )

    return {
        "valid": valid,
        "issues": issues,
        "n_records": len(records),
        "columns": sorted(cols),
        "missing_columns": missing,
        "duplicates": duplicates,
        "missing_values": missing_vals,
        "invalid_temperature": invalid_temp,
        "invalid_humidity": invalid_hum,
        "invalid_timestamps": invalid_ts,
        "invalid_labels": invalid_labels,
        "inconsistent_batch_ids": inconsistent_batch,
    }


def classify_dataset(metadata: Dict[str, Any]) -> str:
    classification = metadata.get("classification", "UNKNOWN")
    allowed = {"REAL_VERIFIED", "SYNTHETIC", "UNVERIFIED", "MISSING"}
    return classification if classification in allowed else "UNKNOWN"
