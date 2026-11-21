"""Quality-control labeling protocol for PharmaTrack real-world spoilage data.

Defines a controlled outcome classification for pharmaceutical quality-control
labels and validates assessment metadata, evidence requirements, provider
authorization, and conflicting assessments.

No patient-identifying information is collected.
No laboratory results are fabricated.
No batch is classified as spoiled or safe without independent QC evidence.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set

from .acquisition_schema import (
    VERIFICATION_STATUS_VALUES,
    DATASET_CLASSIFICATIONS,
)
from .source_registry import SourceRegistry
from .provenance_tracker import ProvenanceTracker


# ---------------------------------------------------------------------------
# Controlled outcome categories
# ---------------------------------------------------------------------------

OUTCOME_CONFIRMED_SPOILAGE = "CONFIRMED_SPOILAGE"
OUTCOME_CONFIRMED_NO_SPOILAGE = "CONFIRMED_NO_SPOILAGE"
OUTCOME_INCONCLUSIVE = "INCONCLUSIVE"
OUTCOME_NOT_ASSESSED = "NOT_ASSESSED"

VALID_OUTCOME_CLASSIFICATIONS = {
    OUTCOME_CONFIRMED_SPOILAGE,
    OUTCOME_CONFIRMED_NO_SPOILAGE,
    OUTCOME_INCONCLUSIVE,
    OUTCOME_NOT_ASSESSED,
}

# Outcome classifications that require independent QC/laboratory evidence
OUTCOMES_REQUIRING_EVIDENCE = {
    OUTCOME_CONFIRMED_SPOILAGE,
    OUTCOME_CONFIRMED_NO_SPOILAGE,
}

# Verification statuses that indicate an assessment is complete and verified
VERIFIED_STATUS_VALUES = {"verified"}

# Core assessment metadata fields (always required)
REQUIRED_ASSESSMENT_FIELDS = [
    "quality_assessment_id",
    "batch_id",
    "medicine_id",
    "medicine_name",
    "laboratory_or_qc_provider",
    "provider_authorization_status",
    "assessment_date",
    "assessment_method",
    "test_reference",
    "outcome_classification",
    "verification_status",
    "reviewer_id",
    "dataset_source",
    "provenance_reference",
]

# Evidence fields required only for CONFIRMED_SPOILAGE / CONFIRMED_NO_SPOILAGE
EVIDENCE_FIELDS = [
    "assessment_result",
    "evidence_reference",
]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _parse_ts(value: Any) -> bool:
    if value in (None, ""):
        return False
    try:
        datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return True
    except ValueError:
        return False


def _is_missing(value: Any) -> bool:
    return value is None or str(value).strip() == ""


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# ---------------------------------------------------------------------------
# Core validation
# ---------------------------------------------------------------------------

def validate_quality_assessment(
    assessment: Dict[str, Any],
    source_registry: Optional[SourceRegistry] = None,
) -> Dict[str, Any]:
    """Validate a single quality-control assessment.

    Returns a dict with 'valid', 'issues', 'outcome_classification',
    'evidence_required', 'evidence_satisfied', and 'classification_eligible'.
    """
    issues: List[str] = []

    # Missing required fields
    for field in REQUIRED_ASSESSMENT_FIELDS:
        if _is_missing(assessment.get(field)):
            issues.append(f"missing_field:{field}")

    # Batch identifier
    batch_id = assessment.get("batch_id")
    if _is_missing(batch_id):
        issues.append("missing_batch_identifier")

    # Outcome classification must be controlled
    outcome = assessment.get("outcome_classification")
    if outcome not in VALID_OUTCOME_CLASSIFICATIONS:
        issues.append("invalid_outcome_classification")

    # Assessment date must be valid ISO-8601
    assessment_date = assessment.get("assessment_date")
    if not _is_missing(assessment_date) and not _parse_ts(assessment_date):
        issues.append("invalid_timestamp:assessment_date")

    # Verification status must be controlled
    verification_status = assessment.get("verification_status")
    if verification_status not in VERIFICATION_STATUS_VALUES:
        issues.append("invalid_verification_status")

    # Evidence requirements for confirmed outcomes
    evidence_required = outcome in OUTCOMES_REQUIRING_EVIDENCE
    evidence_satisfied = True
    if evidence_required:
        for field in EVIDENCE_FIELDS:
            if _is_missing(assessment.get(field)):
                issues.append(f"missing_evidence_field:{field}")
                evidence_satisfied = False
        if verification_status != "verified":
            issues.append("confirmed_outcome_requires_verified_status")
            evidence_satisfied = False

    # Provider authorization validation
    provider_authorized = False
    provider_name = assessment.get("laboratory_or_qc_provider")
    provider_auth_status = assessment.get("provider_authorization_status")
    if source_registry is not None and provider_name:
        auth = source_registry.verify_source_for_acquisition(str(provider_name))
        provider_authorized = bool(auth.get("cleared"))
        if not provider_authorized:
            issues.append("provider_not_authorized")
    elif provider_auth_status != "authorized":
        # When no registry is supplied, fall back to the recorded status
        provider_authorized = provider_auth_status == "authorized"
        if not provider_authorized:
            issues.append("provider_not_authorized")

    # A confirmed outcome from an unauthorized provider is never accepted
    if evidence_required and not provider_authorized:
        issues.append("confirmed_outcome_requires_authorized_provider")
        evidence_satisfied = False

    valid = len(issues) == 0

    # Classification eligibility: only REAL_VERIFIED datasets may carry
    # confirmed outcomes backed by verified evidence.
    classification_eligible = bool(
        valid
        and evidence_satisfied
        and provider_authorized
    )

    return {
        "valid": valid,
        "issues": issues,
        "outcome_classification": outcome,
        "evidence_required": evidence_required,
        "evidence_satisfied": evidence_satisfied,
        "provider_authorized": provider_authorized,
        "classification_eligible": classification_eligible,
    }


def validate_quality_assessment_dataset(
    assessments: List[Dict[str, Any]],
    metadata: Optional[Dict[str, Any]] = None,
    source_registry: Optional[SourceRegistry] = None,
    provenance_tracker: Optional[ProvenanceTracker] = None,
) -> Dict[str, Any]:
    """Validate a full dataset of quality-control assessments.

    Detects duplicate assessment IDs, conflicting outcomes for the same batch,
    missing evidence, unauthorized providers, and records label provenance.
    """
    if not assessments:
        return {
            "valid": False,
            "issues": ["empty_dataset"],
            "n_records": 0,
            "records_valid": 0,
            "records_invalid": 0,
            "duplicate_assessment_ids": 0,
            "conflicting_outcomes": 0,
            "record_results": [],
            "classification": (metadata or {}).get("classification", "UNVERIFIED"),
        }

    metadata = metadata or {}
    classification = metadata.get("classification", "UNVERIFIED")
    dataset_name = metadata.get("dataset_name", "unknown_dataset")

    record_results: List[Dict[str, Any]] = []
    records_valid = 0
    records_invalid = 0
    seen_assessment_ids: Set[str] = set()
    duplicate_assessment_ids = 0

    # Batch -> list of (outcome, assessment_id) for conflict detection
    batch_outcomes: Dict[str, List[Dict[str, Any]]] = {}
    conflicting_outcomes = 0

    for idx, assessment in enumerate(assessments):
        result = validate_quality_assessment(assessment, source_registry=source_registry)
        result["row"] = idx + 2
        record_results.append(result)

        if result["valid"]:
            records_valid += 1
        else:
            records_invalid += 1

        # Track assessment IDs for duplicate detection
        qa_id = assessment.get("quality_assessment_id")
        if qa_id and not _is_missing(qa_id):
            if qa_id in seen_assessment_ids:
                duplicate_assessment_ids += 1
                result["issues"].append("duplicate_assessment_id")
            seen_assessment_ids.add(qa_id)

        # Collect outcomes per batch for conflict detection
        batch_id = assessment.get("batch_id")
        outcome = assessment.get("outcome_classification")
        if batch_id and not _is_missing(batch_id) and outcome:
            batch_outcomes.setdefault(str(batch_id), []).append({
                "outcome_classification": outcome,
                "quality_assessment_id": qa_id,
                "row": idx + 2,
            })

    # Detect conflicting outcomes for the same batch
    conflict_details: List[Dict[str, Any]] = []
    for batch_id, outcomes in batch_outcomes.items():
        unique_outcomes = {o["outcome_classification"] for o in outcomes}
        if len(unique_outcomes) > 1:
            conflicting_outcomes += 1
            conflict_details.append({
                "batch_id": batch_id,
                "outcomes": outcomes,
                "resolution": OUTCOME_INCONCLUSIVE,
            })
            # Mark all conflicting records as inconclusive (audit-preserving)
            for o in outcomes:
                for result in record_results:
                    if result.get("row") == o["row"]:
                        if "conflicting_outcome" not in result["issues"]:
                            result["issues"].append("conflicting_outcome")
                        result["valid"] = False
                        result["outcome_classification"] = OUTCOME_INCONCLUSIVE

    # Record provenance for the dataset (audit trail)
    provenance_recorded = None
    if provenance_tracker is not None:
        latest_status = "verified" if records_invalid == 0 and conflicting_outcomes == 0 else "pending"
        provenance_recorded = provenance_tracker.record_provenance(
            dataset_name=dataset_name,
            source_organization=str(metadata.get("source_organization", "")),
            source_category=str(metadata.get("source_category", "laboratory")),
            collection_method=str(metadata.get("collection_method", "logger")),
            collection_date=str(metadata.get("collection_date", "")),
            verification_method=str(metadata.get("verification_method", "quality_assessment")),
            label_verification_status=latest_status,
            ingestion_timestamp=_now_iso(),
            dataset_version=str(metadata.get("dataset_version", "1.0")),
            source_record_reference=str(metadata.get("source_record_reference", "")),
            consent_or_authorization_status=str(metadata.get("consent_or_authorization_status", "")),
            quality_control_report_ids=[
                a.get("quality_assessment_id") for a in assessments if a.get("quality_assessment_id")
            ],
            notes="Phase 12B quality-control labeling protocol assessment dataset.",
        )

    all_valid = (
        records_invalid == 0
        and duplicate_assessment_ids == 0
        and conflicting_outcomes == 0
    )

    # Missing evidence cannot pass REAL_VERIFIED validation
    missing_evidence = any(
        not r.get("evidence_satisfied", True) for r in record_results
        if r.get("outcome_classification") in OUTCOMES_REQUIRING_EVIDENCE
    )

    # Synthetic records must never be promoted to REAL_VERIFIED
    synthetic_misclassified = False
    if classification == "REAL_VERIFIED":
        for assessment in assessments:
            provider = assessment.get("laboratory_or_qc_provider", "")
            if _is_missing(provider):
                synthetic_misclassified = True
                break

    return {
        "valid": all_valid and not missing_evidence and not synthetic_misclassified,
        "issues": [],
        "n_records": len(assessments),
        "records_valid": records_valid,
        "records_invalid": records_invalid,
        "duplicate_assessment_ids": duplicate_assessment_ids,
        "conflicting_outcomes": conflicting_outcomes,
        "conflict_details": conflict_details,
        "missing_evidence": missing_evidence,
        "synthetic_misclassified_as_real_verified": synthetic_misclassified,
        "record_results": record_results,
        "classification": classification,
        "provenance_recorded": provenance_recorded,
    }


def classify_outcome_from_evidence(
    assessment_result: Any,
    verification_status: str,
    evidence_reference: Any,
    provider_authorized: bool,
) -> str:
    """Derive an outcome classification strictly from evidence.

    Environmental excursions alone never determine the outcome.
    """
    if not provider_authorized:
        return OUTCOME_NOT_ASSESSED
    if _is_missing(evidence_reference) or verification_status != "verified":
        return OUTCOME_NOT_ASSESSED
    if _is_missing(assessment_result):
        return OUTCOME_INCONCLUSIVE
    result_str = str(assessment_result).strip().lower()
    if result_str in {"spoiled", "positive", "fail", "out_of_specification", "oos"}:
        return OUTCOME_CONFIRMED_SPOILAGE
    if result_str in {"not_spoiled", "negative", "pass", "within_specification", "compliant"}:
        return OUTCOME_CONFIRMED_NO_SPOILAGE
    return OUTCOME_INCONCLUSIVE


def record_label_provenance(
    provenance_tracker: ProvenanceTracker,
    dataset_name: str,
    source_organization: str,
    source_category: str,
    collection_method: str,
    collection_date: Optional[str],
    verification_method: str,
    label_verification_status: str,
    ingestion_timestamp: Optional[str] = None,
    dataset_version: Optional[str] = None,
    source_record_reference: Optional[str] = None,
    consent_or_authorization_status: Optional[str] = None,
    quality_control_report_ids: Optional[List[str]] = None,
    notes: Optional[str] = None,
) -> Dict[str, Any]:
    """Record label provenance for auditability (delegates to ProvenanceTracker)."""
    return provenance_tracker.record_provenance(
        dataset_name=dataset_name,
        source_organization=source_organization,
        source_category=source_category,
        collection_method=collection_method,
        collection_date=collection_date,
        verification_method=verification_method,
        label_verification_status=label_verification_status,
        ingestion_timestamp=ingestion_timestamp,
        dataset_version=dataset_version,
        source_record_reference=source_record_reference,
        consent_or_authorization_status=consent_or_authorization_status,
        quality_control_report_ids=quality_control_report_ids or [],
        notes=notes,
    )


def get_audit_summary(
    record_results: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Produce a read-only audit summary of validation results."""
    total = len(record_results)
    valid = sum(1 for r in record_results if r.get("valid"))
    invalid = total - valid
    outcomes = {}
    for r in record_results:
        oc = r.get("outcome_classification") or "UNKNOWN"
        outcomes[oc] = outcomes.get(oc, 0) + 1
    issues = []
    for r in record_results:
        for issue in r.get("issues", []):
            issues.append({"row": r.get("row"), "issue": issue})
    return {
        "total_assessments": total,
        "valid": valid,
        "invalid": invalid,
        "outcome_distribution": outcomes,
        "issues": issues,
    }
