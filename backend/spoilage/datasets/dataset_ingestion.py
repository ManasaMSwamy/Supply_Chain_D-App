"""Dataset ingestion pipeline for PharmaTrack spoilage prediction.

Handles controlled ingestion of CSV datasets with validation, provenance
tracking, and separation of synthetic vs real-world records.

No synthetic or unverified record is ever treated as REAL_VERIFIED.
"""

import csv
import json
import os
import shutil
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from .dataset_validator import validate_records, classify_dataset

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RAW_DIR = os.path.join(BASE_DIR, "raw")
VALIDATED_DIR = os.path.join(BASE_DIR, "validated")
SYNTHETIC_DIR = os.path.join(BASE_DIR, "synthetic")
QUARANTINE_DIR = os.path.join(BASE_DIR, "quarantine")

VALID_CLASSIFICATIONS = {"REAL_VERIFIED", "SYNTHETIC", "UNVERIFIED", "MISSING"}

# Columns beyond the schema that may be present in source files and are
# preserved as provenance/evidence fields.
ALLOWED_EXTRA_COLUMNS = {
    "generic_name",
    "brand_name",
    "quality_control_report_id",
    "laboratory_assessment_id",
    "verifier_name",
    "verification_method",
    "notes",
}


def _ensure_dirs() -> None:
    for d in (RAW_DIR, VALIDATED_DIR, SYNTHETIC_DIR, QUARANTINE_DIR):
        os.makedirs(d, exist_ok=True)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _dataset_dir(classification: str) -> str:
    return {
        "SYNTHETIC": SYNTHETIC_DIR,
        "REAL_VERIFIED": VALIDATED_DIR,
        "UNVERIFIED": VALIDATED_DIR,
        "MISSING": QUARANTINE_DIR,
    }.get(classification, QUARANTINE_DIR)


def _safe_filename(name: str) -> str:
    safe = "".join(c if c.isalnum() or c in ("-", "_", ".") else "_" for c in name)
    return safe or "dataset"


def ingest_csv(
    csv_path: str,
    metadata: Dict[str, Any],
    overwrite: bool = False,
) -> Dict[str, Any]:
    """Ingest a CSV dataset into the controlled storage structure.

    Args:
        csv_path: Path to the source CSV file.
        metadata: Dataset metadata including required fields and an explicit
            `classification` (REAL_VERIFIED / SYNTHETIC / UNVERIFIED / MISSING).
        overwrite: If False, raise on filename collision to prevent accidental
            overwriting of existing datasets.

    Returns:
        Ingestion summary dictionary.
    """
    _ensure_dirs()

    classification = metadata.get("classification", "UNKNOWN")
    if classification not in VALID_CLASSIFICATIONS:
        return {
            "status": "rejected",
            "reason": f"invalid_classification:{classification}",
            "valid_classifications": sorted(VALID_CLASSIFICATIONS),
        }

    # Load records
    try:
        with open(csv_path, newline="", encoding="utf-8") as f:
            records = list(csv.DictReader(f))
    except FileNotFoundError:
        return {"status": "error", "reason": "file_not_found", "path": csv_path}
    except Exception as exc:  # noqa: BLE001
        return {"status": "error", "reason": f"read_failed:{exc}"}

    if not records:
        return {
            "status": "rejected",
            "reason": "empty_dataset",
            "n_records": 0,
        }

    # Validate using existing validator
    validation = validate_records(records, metadata)
    issues: List[str] = list(validation.get("issues", []))

    # Separate valid and invalid rows
    valid_rows: List[Dict[str, Any]] = []
    invalid_rows: List[Dict[str, Any]] = []
    seen_batch_ids: set = set()

    for idx, row in enumerate(records):
        row_issues: List[str] = []

        batch_id = row.get("batch_id")
        if not batch_id or not str(batch_id).strip():
            row_issues.append("missing_batch_id")
        elif batch_id in seen_batch_ids:
            row_issues.append("duplicate_batch_id")
        seen_batch_ids.add(batch_id)

        for col in [
            "temperature",
            "humidity",
            "min_temp",
            "max_temp",
            "min_humidity",
            "max_humidity",
            "exposure_duration_hours",
        ]:
            try:
                float(row.get(col))
            except (TypeError, ValueError):
                row_issues.append(f"invalid_{col}")

        label = row.get("spoilage_label")
        if label not in {"0", "1", 0, 1, "spoiled", "not_spoiled", True, False}:
            row_issues.append("invalid_label")

        label_source = row.get("label_source")
        if classification == "REAL_VERIFIED" and not label_source:
            row_issues.append("missing_label_source_for_verified")

        if row_issues:
            invalid_rows.append({"row": idx + 2, "record": row, "issues": row_issues})
        else:
            valid_rows.append(row)

    # Determine target directory
    target_dir = _dataset_dir(classification)
    dataset_name = _safe_filename(metadata.get("dataset_name", "dataset"))
    target_path = os.path.join(target_dir, f"{dataset_name}.csv")

    # Prevent accidental overwrite unless explicitly allowed
    if os.path.exists(target_path) and not overwrite:
        return {
            "status": "rejected",
            "reason": "dataset_exists",
            "path": target_path,
            "message": "Use overwrite=True to replace existing dataset.",
        }

    # Build provenance metadata
    provenance_metadata: Dict[str, Any] = {
        "dataset_name": metadata.get("dataset_name"),
        "source": metadata.get("source"),
        "source_url": metadata.get("source_url"),
        "license": metadata.get("license"),
        "record_count": len(valid_rows),
        "classification": classification,
        "has_verified_spoilage_labels": classification == "REAL_VERIFIED",
        "dataset_version": metadata.get("dataset_version", "1.0.0"),
        "source_organization": metadata.get("source_organization"),
        "collection_date": metadata.get("collection_date"),
        "verification_method": metadata.get("verification_method"),
        "label_verification_status": metadata.get("label_verification_status"),
        "ingested_at": _now_iso(),
        "source_type": metadata.get("source_type", "file_upload"),
        "notes": metadata.get("notes"),
        "source_file": os.path.basename(csv_path),
        "validation": {
            "valid": validation.get("valid"),
            "missing_columns": validation.get("missing_columns"),
            "invalid_temperature": validation.get("invalid_temperature"),
            "invalid_humidity": validation.get("invalid_humidity"),
            "invalid_timestamps": validation.get("invalid_timestamps"),
            "invalid_labels": validation.get("invalid_labels"),
            "duplicates": validation.get("duplicates"),
        },
        "rejected_rows": len(invalid_rows),
    }

    # Write dataset
    if valid_rows:
        fieldnames = list(records[0].keys())
        with open(target_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            for row in valid_rows:
                writer.writerow(row)

    # Write metadata sidecar
    meta_path = target_path + ".meta.json"
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(provenance_metadata, f, indent=2)

    # Write quarantine sidecar for invalid rows if any
    if invalid_rows:
        q_path = os.path.join(QUARANTINE_DIR, f"{dataset_name}_rejected.json")
        with open(q_path, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "dataset_name": dataset_name,
                    "classification": classification,
                    "rejected_at": _now_iso(),
                    "rows": invalid_rows,
                },
                f,
                indent=2,
            )

    return {
        "status": "ingested",
        "classification": classification,
        "path": target_path,
        "metadata_path": meta_path,
        "n_records": len(valid_rows),
        "n_rejected": len(invalid_rows),
        "validation": validation,
        "provenance": provenance_metadata,
    }


def list_datasets() -> Dict[str, List[Dict[str, Any]]]:
    """List all ingested datasets by directory."""
    _ensure_dirs()
    result: Dict[str, List[Dict[str, Any]]] = {
        "raw": [],
        "validated": [],
        "synthetic": [],
        "quarantine": [],
    }
    for directory in result.keys():
        d = os.path.join(BASE_DIR, directory)
        for fn in sorted(os.listdir(d)):
            if fn.endswith(".csv"):
                meta_path = os.path.join(d, fn + ".meta.json")
                meta = {}
                if os.path.exists(meta_path):
                    try:
                        with open(meta_path, encoding="utf-8") as f:
                            meta = json.load(f)
                    except Exception:  # noqa: BLE001
                        meta = {}
                result[directory].append(
                    {
                        "file": fn,
                        "path": os.path.join(d, fn),
                        "metadata": meta,
                    }
                )
    return result


def get_dataset_metadata(path: str) -> Optional[Dict[str, Any]]:
    """Return metadata sidecar for a dataset path, if present."""
    meta_path = path + ".meta.json"
    if not os.path.exists(meta_path):
        return None
    try:
        with open(meta_path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return None
