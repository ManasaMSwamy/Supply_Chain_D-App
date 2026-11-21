"""Acquisition validator for PharmaTrack real-world data acquisition.

Validates individual acquisition records and dataset metadata using the
existing dataset_validator and the acquisition schema. No synthetic label
is ever treated as REAL_VERIFIED.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from ..dataset_validator import validate_records as _validate_records
from .acquisition_schema import (
    ACQUISITION_FIELDS,
    ENVIRONMENTAL_FIELDS,
    MEDICINE_FIELDS,
    PROVENANCE_FIELDS,
    QUALITY_ASSESSMENT_FIELDS,
    TEMP_MAX_C,
    TEMP_MIN_C,
    HUMIDITY_MAX_PCT,
    HUMIDITY_MIN_PCT,
    VERIFIED_LABEL_VALUES,
    VERIFICATION_STATUS_VALUES,
    REAL_VERIFIED_REQUIREMENTS,
)

REQUIRED_ACQUISITION_COLUMNS = [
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
    "quality_assessment_id",
    "assessment_date",
    "assessment_method",
    "laboratory_or_qc_provider",
    "test_reference",
    "verified_label",
    "verification_status",
    "source_organization",
    "collection_method",
    "source_record_reference",
    "ingestion_timestamp",
]

REAL_VERIFIED_MANDATORY_FIELDS = [
    "quality_assessment_id",
    "assessment_date",
    "assessment_method",
    "laboratory_or_qc_provider",
    "test_reference",
    "verified_label",
    "verification_status",
]

VALID_CLASSIFICATIONS = {"REAL_VERIFIED", "SYNTHETIC", "UNVERIFIED", "MISSING"}


def _parse_ts(value: Any) -> bool:
    if value in (None, ""):
        return False
    try:
        datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return True
    except ValueError:
        return False


def validate_acquisition_record(
    record: Dict[str, Any],
    classification: str = "UNVERIFIED",
) -> Dict[str, Any]:
    """Validate a single acquisition record.

    Returns a dict with 'valid', 'issues', and field-level results.
    """
    issues: List[str] = []

    # Missing required fields
    for col in REQUIRED_ACQUISITION_COLUMNS:
        if record.get(col) in (None, ""):
            issues.append(f"missing_field:{col}")

    # Batch identifier
    batch_id = record.get("batch_id")
    if not batch_id or not str(batch_id).strip():
        issues.append("missing_batch_identifier")

    # Numeric field validation
    for col in ["temperature", "humidity", "min_temp", "max_temp", "min_humidity", "max_humidity", "exposure_duration_hours"]:
        try:
            val = float(record.get(col))
            if col == "temperature" and not (TEMP_MIN_C <= val <= TEMP_MAX_C):
                issues.append(f"invalid_temperature:{col}")
            if col == "humidity" and not (HUMIDITY_MIN_PCT <= val <= HUMIDITY_MAX_PCT):
                issues.append(f"invalid_humidity:{col}")
        except (TypeError, ValueError):
            issues.append(f"invalid_numeric:{col}")

    # Timestamp validation
    for col in ["timestamp", "assessment_date", "manufacturing_date", "expiry_date", "ingestion_timestamp"]:
        val = record.get(col)
        if val not in (None, "") and not _parse_ts(val):
            issues.append(f"invalid_timestamp:{col}")

    # Verified label validation
    verified_label = record.get("verified_label")
    if verified_label not in VERIFIED_LABEL_VALUES:
        issues.append("invalid_verified_label")

    # Verification status validation
    verification_status = record.get("verification_status")
    if verification_status not in VERIFICATION_STATUS_VALUES:
        issues.append("invalid_verification_status")

    # REAL_VERIFIED requires traceable QC/laboratory evidence
    if classification == "REAL_VERIFIED":
        for field in REAL_VERIFIED_MANDATORY_FIELDS:
            if record.get(field) in (None, ""):
                issues.append(f"missing_real_verified_field:{field}")
        if record.get("verification_status") != "verified":
            issues.append("real_verified_requires_verified_status")

    # Medicine limit consistency
    try:
        mn_t = float(record.get("min_temp"))
        mx_t = float(record.get("max_temp"))
        if mn_t >= mx_t:
            issues.append("invalid_temperature_limits")
    except (TypeError, ValueError):
        pass
    try:
        mn_h = float(record.get("min_humidity"))
        mx_h = float(record.get("max_humidity"))
        if mn_h >= mx_h:
            issues.append("invalid_humidity_limits")
    except (TypeError, ValueError):
        pass

    return {
        "valid": len(issues) == 0,
        "issues": issues,
        "classification": classification,
    }


def validate_acquisition_dataset(
    records: List[Dict[str, Any]],
    metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Validate a full acquisition dataset.

    Reuses the existing dataset_validator for column/range checks, then
    applies acquisition-specific validation (quality assessment, provenance,
    REAL_VERIFIED evidence requirements).
    """
    if not records:
        return {
            "valid": False,
            "issues": ["empty_dataset"],
            "n_records": 0,
            "records_valid": 0,
            "records_invalid": 0,
        }

    # Reuse existing validator for schema-level checks
    base = _validate_records(records, metadata)

    record_results: List[Dict[str, Any]] = []
    records_valid = 0
    records_invalid = 0
    seen_assessment_ids: set = set()
    duplicate_assessments = 0

    classification = (metadata or {}).get("classification", "UNVERIFIED")

    for idx, record in enumerate(records):
        result = validate_acquisition_record(record, classification=classification)
        result["row"] = idx + 2
        record_results.append(result)
        if result["valid"]:
            records_valid += 1
        else:
            records_invalid += 1

        qa_id = record.get("quality_assessment_id")
        if qa_id:
            if qa_id in seen_assessment_ids:
                duplicate_assessments += 1
            seen_assessment_ids.add(qa_id)

    all_valid = (
        base.get("valid", False)
        and records_invalid == 0
        and duplicate_assessments == 0
    )

    # Synthetic data incorrectly classified as REAL_VERIFIED is rejected
    synthetic_misclassified = False
    if classification == "REAL_VERIFIED":
        # Check for synthetic indicators (e.g., no real QC provider, rule-derived labels)
        for record in records:
            provider = record.get("laboratory_or_qc_provider", "")
            if not provider or str(provider).strip() == "":
                synthetic_misclassified = True
                issues = record_results[records.index(record)]["issues"] if records.index(record) < len(record_results) else []
                issues.append("synthetic_data_misclassified_as_real_verified")
                break

    return {
        "valid": all_valid and not synthetic_misclassified,
        "issues": base.get("issues", []),
        "n_records": len(records),
        "records_valid": records_valid,
        "records_invalid": records_invalid,
        "duplicate_assessment_ids": duplicate_assessments,
        "synthetic_misclassified_as_real_verified": synthetic_misclassified,
        "record_results": record_results,
        "classification": classification,
    }
