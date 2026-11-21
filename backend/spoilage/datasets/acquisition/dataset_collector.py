"""Controlled dataset collection and ingestion for PharmaTrack spoilage data.

Implements an end-to-end workflow for importing independently verified
pharmaceutical quality-control datasets. Reuses Phase 12A acquisition
validation and Phase 12B quality-control labeling.

No real observations are fabricated. Synthetic data is never promoted to
REAL_VERIFIED. No patient-identifying information is collected.
"""

import csv
import hashlib
import json
import os
import shutil
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from .acquisition_schema import DATASET_CLASSIFICATIONS
from .source_registry import SourceRegistry
from .provenance_tracker import ProvenanceTracker
from .acquisition_validator import (
    validate_acquisition_record,
    validate_acquisition_dataset,
    REQUIRED_ACQUISITION_COLUMNS,
)
from .quality_labeling import (
    validate_quality_assessment,
    validate_quality_assessment_dataset,
    OUTCOME_CONFIRMED_SPOILAGE,
    OUTCOME_CONFIRMED_NO_SPOILAGE,
    OUTCOME_INCONCLUSIVE,
    OUTCOME_NOT_ASSESSED,
    get_audit_summary,
)

from ..dataset_ingestion import (
    RAW_DIR,
    VALIDATED_DIR,
    SYNTHETIC_DIR,
    QUARANTINE_DIR,
    VALID_CLASSIFICATIONS,
    _ensure_dirs,
    _safe_filename,
    _now_iso,
)
from ..dataset_validator import validate_records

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

REQUIRED_CSV_COLUMNS = [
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


class DatasetCollectionError(Exception):
    """Raised when dataset collection fails validation."""


def _parse_ts(value: Any) -> bool:
    if value in (None, ""):
        return False
    try:
        datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return True
    except ValueError:
        return False


def _dataset_id(dataset_name: str, version: str) -> str:
    raw = f"{dataset_name}:{version}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:16]


def _storage_dir_for_classification(classification: str, verification_passed: bool) -> str:
    """Determine the storage directory for a dataset classification.

    REAL_VERIFIED enters validated/ only when verification has passed.
    SYNTHETIC always enters synthetic/.
    UNVERIFIED and MISSING_LABEL never enter validated/ (go to quarantine).
    """
    if classification == "SYNTHETIC":
        return SYNTHETIC_DIR
    if classification == "REAL_VERIFIED" and verification_passed:
        return VALIDATED_DIR
    return QUARANTINE_DIR


def collect_dataset(
    csv_path: str,
    metadata: Dict[str, Any],
    source_registry: Optional[SourceRegistry] = None,
    provenance_tracker: Optional[ProvenanceTracker] = None,
    overwrite: bool = False,
) -> Dict[str, Any]:
    """Collect and ingest a dataset through the controlled workflow.

    Workflow:
      source selection -> authorization verification -> CSV schema validation
      -> batch/medicine validation -> quality assessment verification
      -> label classification -> provenance recording -> dataset validation
      -> controlled storage

    Invalid datasets are rejected or quarantined; nothing is silently discarded.
    """
    _ensure_dirs()

    result: Dict[str, Any] = {
        "status": "rejected",
        "dataset_id": None,
        "dataset_version": None,
        "classification": None,
        "workflow_step": None,
        "issues": [],
        "summary": {},
    }

    classification = metadata.get("classification", "UNKNOWN")
    if classification not in VALID_CLASSIFICATIONS:
        result["status"] = "rejected"
        result["workflow_step"] = "classification_validation"
        result["issues"].append(f"invalid_classification:{classification}")
        result["summary"] = _empty_summary()
        return result

    dataset_name = metadata.get("dataset_name", "dataset")
    dataset_version = metadata.get("dataset_version", "1.0.0")
    result["dataset_id"] = _dataset_id(dataset_name, dataset_version)
    result["dataset_version"] = dataset_version
    result["classification"] = classification

    # Step 1: Source authorization verification
    result["workflow_step"] = "authorization_verification"
    source_name = metadata.get("source_organization", metadata.get("source", ""))
    source_authorized = False
    if source_registry is not None and source_name:
        auth = source_registry.verify_source_for_acquisition(str(source_name))
        source_authorized = bool(auth.get("cleared"))
        if not source_authorized:
            result["status"] = "rejected"
            result["issues"].append("source_not_authorized")
            result["summary"] = _empty_summary()
            return result
    elif classification == "REAL_VERIFIED":
        # REAL_VERIFIED requires an authorized source
        result["status"] = "rejected"
        result["issues"].append("real_verified_requires_authorized_source")
        result["summary"] = _empty_summary()
        return result

    # Step 2: Load CSV
    result["workflow_step"] = "csv_import"
    if not os.path.exists(csv_path):
        result["status"] = "rejected"
        result["issues"].append("file_not_found")
        result["summary"] = _empty_summary()
        return result

    try:
        with open(csv_path, newline="", encoding="utf-8") as f:
            records = list(csv.DictReader(f))
    except Exception as exc:  # noqa: BLE001
        result["status"] = "error"
        result["issues"].append(f"read_failed:{exc}")
        result["summary"] = _empty_summary()
        return result

    if not records:
        result["status"] = "rejected"
        result["issues"].append("empty_dataset")
        result["summary"] = _empty_summary()
        return result

    result["summary"]["total_records"] = len(records)

    # Step 3: CSV schema validation (required columns present)
    result["workflow_step"] = "schema_validation"
    cols = set(records[0].keys())
    missing_cols = [c for c in REQUIRED_CSV_COLUMNS if c not in cols]
    if missing_cols:
        result["status"] = "rejected"
        result["issues"].extend([f"missing_column:{c}" for c in missing_cols])
        result["summary"] = _empty_summary()
        result["summary"]["total_records"] = len(records)
        return result

    # Step 4: Batch and medicine validation per row
    result["workflow_step"] = "batch_medicine_validation"
    valid_rows: List[Dict[str, Any]] = []
    invalid_rows: List[Dict[str, Any]] = []
    seen_batch_ids: set = set()
    duplicate_count = 0

    for idx, row in enumerate(records):
        row_issues: List[str] = []
        batch_id = row.get("batch_id")
        if not batch_id or not str(batch_id).strip():
            row_issues.append("missing_batch_id")
        elif batch_id in seen_batch_ids:
            row_issues.append("duplicate_batch_id")
            duplicate_count += 1
        seen_batch_ids.add(batch_id)

        medicine_id = row.get("medicine_id")
        medicine_name = row.get("medicine_name")
        if not medicine_id or not str(medicine_id).strip():
            row_issues.append("missing_medicine_id")
        if not medicine_name or not str(medicine_name).strip():
            row_issues.append("missing_medicine_name")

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
        if label not in VALID_LABELS:
            row_issues.append("invalid_label")

        label_source = row.get("label_source")
        if classification == "REAL_VERIFIED" and not label_source:
            row_issues.append("missing_label_source_for_verified")

        if row_issues:
            invalid_rows.append({"row": idx + 2, "record": row, "issues": row_issues})
        else:
            valid_rows.append(row)

    result["summary"]["duplicate_count"] = duplicate_count
    result["summary"]["invalid_records"] = len(invalid_rows)

    # Step 5: Quality assessment verification (Phase 12B)
    result["workflow_step"] = "quality_assessment_verification"
    qa_records: List[Dict[str, Any]] = []
    for row in valid_rows:
        qa_records.append({
            "quality_assessment_id": row.get("quality_assessment_id", ""),
            "batch_id": row.get("batch_id", ""),
            "medicine_id": row.get("medicine_id", ""),
            "medicine_name": row.get("medicine_name", ""),
            "laboratory_or_qc_provider": row.get("laboratory_or_qc_provider", ""),
            "provider_authorization_status": row.get(
                "provider_authorization_status",
                "authorized" if source_authorized else "not_authorized",
            ),
            "assessment_date": row.get("label_verification_date", ""),
            "assessment_method": row.get("verification_method", ""),
            "test_reference": row.get("quality_control_report_id", ""),
            "assessment_result": row.get("spoilage_label", ""),
            "outcome_classification": _map_label_to_outcome(row.get("spoilage_label", "")),
            "verification_status": row.get("verification_status", "verified" if classification == "REAL_VERIFIED" else "pending"),
            "evidence_reference": row.get("quality_control_report_id", ""),
            "reviewer_id": row.get("verifier_name", ""),
            "dataset_source": metadata.get("source", ""),
            "provenance_reference": metadata.get("source_record_reference", ""),
        })

    qa_result = validate_quality_assessment_dataset(
        qa_records,
        metadata={"classification": classification, "dataset_name": dataset_name},
        source_registry=source_registry,
    )
    result["summary"]["quality_assessment_valid"] = qa_result.get("valid", False)
    result["summary"]["qa_records_valid"] = qa_result.get("records_valid", 0)
    result["summary"]["qa_records_invalid"] = qa_result.get("records_invalid", 0)
    result["summary"]["conflicting_outcomes"] = qa_result.get("conflicting_outcomes", 0)
    result["summary"]["duplicate_assessment_ids"] = qa_result.get("duplicate_assessment_ids", 0)
    result["summary"]["synthetic_misclassified_as_real_verified"] = qa_result.get(
        "synthetic_misclassified_as_real_verified", False
    )

    # Reject if synthetic misclassified as REAL_VERIFIED
    if qa_result.get("synthetic_misclassified_as_real_verified"):
        result["status"] = "rejected"
        result["issues"].append("synthetic_data_misclassified_as_real_verified")
        result["summary"] = _build_summary(
            classification, dataset_version, len(records), len(valid_rows),
            len(invalid_rows), 0, 0, 0, 0, duplicate_count, len(invalid_rows),
            "not_recorded", "failed",
        )
        return result

    # Step 6: Label classification validation
    result["workflow_step"] = "label_classification"
    confirmed_spoilage = 0
    confirmed_no_spoilage = 0
    inconclusive = 0
    missing_label = 0

    for row in valid_rows:
        label = row.get("spoilage_label", "")
        label_str = str(label).strip().lower()
        if label_str in {"spoiled", "1", "true"}:
            confirmed_spoilage += 1
        elif label_str in {"not_spoiled", "0", "false"}:
            confirmed_no_spoilage += 1
        elif label_str in {"inconclusive", ""}:
            inconclusive += 1
        else:
            missing_label += 1

    result["summary"]["confirmed_spoilage_count"] = confirmed_spoilage
    result["summary"]["confirmed_no_spoilage_count"] = confirmed_no_spoilage
    result["summary"]["inconclusive_count"] = inconclusive
    result["summary"]["missing_label_count"] = missing_label

    # REAL_VERIFIED requires all confirmed labels backed by evidence
    verification_passed = bool(
        qa_result.get("valid", False)
        and qa_result.get("records_invalid", 0) == 0
        and qa_result.get("conflicting_outcomes", 0) == 0
        and qa_result.get("duplicate_assessment_ids", 0) == 0
        and source_authorized
    )

    if classification == "REAL_VERIFIED" and not verification_passed:
        result["status"] = "rejected"
        result["issues"].append("real_verified_verification_failed")
        qa_extra = {k: result["summary"][k] for k in (
            "quality_assessment_valid", "qa_records_valid", "qa_records_invalid",
            "conflicting_outcomes", "duplicate_assessment_ids",
            "synthetic_misclassified_as_real_verified",
        ) if k in result["summary"]}
        result["summary"] = _build_summary(
            classification, dataset_version, len(records), len(valid_rows),
            len(invalid_rows), confirmed_spoilage, confirmed_no_spoilage,
            inconclusive, missing_label, duplicate_count, len(invalid_rows),
            "not_recorded", "failed",
            **qa_extra,
        )
        return result

    # Step 7: Provenance recording
    result["workflow_step"] = "provenance_recording"
    provenance_status = "not_recorded"
    provenance_record = None
    if provenance_tracker is not None:
        latest_status = "verified" if verification_passed else "pending"
        provenance_record = provenance_tracker.record_provenance(
            dataset_name=dataset_name,
            source_organization=str(metadata.get("source_organization", "")),
            source_category=str(metadata.get("source_category", "laboratory")),
            collection_method=str(metadata.get("collection_method", "file_upload")),
            collection_date=str(metadata.get("collection_date", "")),
            verification_method=str(metadata.get("verification_method", "quality_assessment")),
            label_verification_status=latest_status,
            ingestion_timestamp=_now_iso(),
            dataset_version=dataset_version,
            source_record_reference=str(metadata.get("source_record_reference", "")),
            consent_or_authorization_status=str(metadata.get("consent_or_authorization_status", "")),
            quality_control_report_ids=[
                r.get("quality_assessment_id") for r in qa_records if r.get("quality_assessment_id")
            ],
            notes="Phase 12C controlled dataset ingestion.",
        )
        provenance_status = "recorded"

    result["summary"]["provenance_status"] = provenance_status
    result["summary"]["verification_status"] = "verified" if verification_passed else "pending"

    # Step 8: Dataset validation (reuse existing validator)
    result["workflow_step"] = "dataset_validation"
    base_validation = validate_records(valid_rows, metadata)
    result["summary"]["base_validation_valid"] = base_validation.get("valid", False)

    # Step 9: Controlled storage
    result["workflow_step"] = "controlled_storage"
    target_dir = _storage_dir_for_classification(classification, verification_passed)
    safe_name = _safe_filename(dataset_name)
    target_path = os.path.join(target_dir, f"{safe_name}.csv")

    if os.path.exists(target_path) and not overwrite:
        result["status"] = "rejected"
        result["issues"].append("dataset_exists")
        qa_extra = {k: result["summary"][k] for k in (
            "quality_assessment_valid", "qa_records_valid", "qa_records_invalid",
            "conflicting_outcomes", "duplicate_assessment_ids",
            "synthetic_misclassified_as_real_verified",
        ) if k in result["summary"]}
        result["summary"] = _build_summary(
            classification, dataset_version, len(records), len(valid_rows),
            len(invalid_rows), confirmed_spoilage, confirmed_no_spoilage,
            inconclusive, missing_label, duplicate_count, len(invalid_rows),
            provenance_status, result["summary"]["verification_status"],
            **qa_extra,
        )
        return result

    # Preserve original source file by copying to raw/ first
    raw_path = os.path.join(RAW_DIR, f"{safe_name}_source.csv")
    if not os.path.exists(raw_path):
        shutil.copy2(csv_path, raw_path)

    # Write validated dataset (valid rows only)
    if valid_rows:
        fieldnames = list(records[0].keys())
        with open(target_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            for row in valid_rows:
                writer.writerow(row)

    # Write metadata sidecar
    meta_path = target_path + ".meta.json"
    meta = {
        "dataset_id": result["dataset_id"],
        "dataset_name": dataset_name,
        "dataset_version": dataset_version,
        "source": metadata.get("source"),
        "source_url": metadata.get("source_url"),
        "license": metadata.get("license"),
        "source_organization": metadata.get("source_organization"),
        "collection_date": metadata.get("collection_date"),
        "verification_method": metadata.get("verification_method"),
        "label_verification_status": result["summary"]["verification_status"],
        "classification": classification,
        "has_verified_spoilage_labels": classification == "REAL_VERIFIED" and verification_passed,
        "record_count": len(valid_rows),
        "ingested_at": _now_iso(),
        "source_file": os.path.basename(csv_path),
        "raw_source_file": os.path.basename(raw_path),
        "storage_directory": target_dir,
        "provenance": provenance_record,
        "validation": {
            "valid": base_validation.get("valid"),
            "missing_columns": base_validation.get("missing_columns"),
            "invalid_temperature": base_validation.get("invalid_temperature"),
            "invalid_humidity": base_validation.get("invalid_humidity"),
            "invalid_labels": base_validation.get("invalid_labels"),
            "duplicates": base_validation.get("duplicates"),
        },
        "rejected_rows": len(invalid_rows),
        "summary": result["summary"],
    }
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)

    # Write rejected rows to quarantine if any
    if invalid_rows:
        q_path = os.path.join(QUARANTINE_DIR, f"{safe_name}_rejected.json")
        with open(q_path, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "dataset_name": dataset_name,
                    "dataset_version": dataset_version,
                    "classification": classification,
                    "rejected_at": _now_iso(),
                    "rows": invalid_rows,
                },
                f,
                indent=2,
            )

    result["status"] = "ingested"
    result["path"] = target_path
    result["metadata_path"] = meta_path
    result["raw_source_path"] = raw_path
    result["storage_directory"] = target_dir
    qa_extra = {k: result["summary"][k] for k in (
        "quality_assessment_valid", "qa_records_valid", "qa_records_invalid",
        "conflicting_outcomes", "duplicate_assessment_ids",
        "synthetic_misclassified_as_real_verified",
    ) if k in result["summary"]}
    result["summary"] = _build_summary(
        classification, dataset_version, len(records), len(valid_rows),
        len(invalid_rows), confirmed_spoilage, confirmed_no_spoilage,
        inconclusive, missing_label, duplicate_count, len(invalid_rows),
        provenance_status, result["summary"]["verification_status"],
        **qa_extra,
    )
    return result


def _empty_summary() -> Dict[str, Any]:
    return {
        "dataset_id": None,
        "dataset_version": None,
        "source_classification": None,
        "total_records": 0,
        "valid_records": 0,
        "invalid_records": 0,
        "confirmed_spoilage_count": 0,
        "confirmed_no_spoilage_count": 0,
        "inconclusive_count": 0,
        "missing_label_count": 0,
        "duplicate_count": 0,
        "rejected_record_count": 0,
        "provenance_status": "not_recorded",
        "verification_status": "failed",
    }


def _build_summary(
    classification: str,
    dataset_version: str,
    total_records: int,
    valid_records: int,
    invalid_records: int,
    confirmed_spoilage: int,
    confirmed_no_spoilage: int,
    inconclusive: int,
    missing_label: int,
    duplicate_count: int,
    rejected_record_count: int,
    provenance_status: str,
    verification_status: str,
    **extra: Any,
) -> Dict[str, Any]:
    base = {
        "dataset_id": None,
        "dataset_version": dataset_version,
        "source_classification": classification,
        "total_records": total_records,
        "valid_records": valid_records,
        "invalid_records": invalid_records,
        "confirmed_spoilage_count": confirmed_spoilage,
        "confirmed_no_spoilage_count": confirmed_no_spoilage,
        "inconclusive_count": inconclusive,
        "missing_label_count": missing_label,
        "duplicate_count": duplicate_count,
        "rejected_record_count": rejected_record_count,
        "provenance_status": provenance_status,
        "verification_status": verification_status,
    }
    base.update(extra)
    return base


def _map_label_to_outcome(label: Any) -> str:
    """Map a raw spoilage label to a quality outcome classification.

    Environmental assumptions are never used; this only maps explicit labels.
    """
    label_str = str(label).strip().lower()
    if label_str in {"spoiled", "1", "true"}:
        return OUTCOME_CONFIRMED_SPOILAGE
    if label_str in {"not_spoiled", "0", "false"}:
        return OUTCOME_CONFIRMED_NO_SPOILAGE
    if label_str in {"inconclusive", ""}:
        return OUTCOME_INCONCLUSIVE
    return OUTCOME_NOT_ASSESSED


def list_collected_datasets() -> Dict[str, List[Dict[str, Any]]]:
    """List collected datasets across all storage directories."""
    _ensure_dirs()
    result: Dict[str, List[Dict[str, Any]]] = {
        "raw": [],
        "validated": [],
        "synthetic": [],
        "quarantine": [],
    }
    for directory in result.keys():
        d = os.path.join(os.path.dirname(RAW_DIR), directory)
        for fn in sorted(os.listdir(d)):
            if fn.endswith(".csv") and not fn.endswith("_source.csv"):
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
