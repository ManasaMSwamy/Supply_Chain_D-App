"""Acquisition framework for PharmaTrack real-world spoilage data."""

from .acquisition_schema import (
    ACQUISITION_FIELDS,
    DATASET_CLASSIFICATIONS,
    MEDICINE_FIELDS,
    ENVIRONMENTAL_FIELDS,
    QUALITY_ASSESSMENT_FIELDS,
    PROVENANCE_FIELDS,
    REAL_VERIFIED_REQUIREMENTS,
    VERIFIED_LABEL_VALUES,
    VERIFICATION_STATUS_VALUES,
    acquisition_schema_summary,
)
from .source_registry import SourceRegistry, VALID_SOURCE_CATEGORIES, VALID_AUTHORIZATION_STATUS
from .provenance_tracker import ProvenanceTracker
from .acquisition_validator import (
    validate_acquisition_record,
    validate_acquisition_dataset,
    REQUIRED_ACQUISITION_COLUMNS,
    VALID_CLASSIFICATIONS,
)
from .quality_labeling import (
    OUTCOME_CONFIRMED_SPOILAGE,
    OUTCOME_CONFIRMED_NO_SPOILAGE,
    OUTCOME_INCONCLUSIVE,
    OUTCOME_NOT_ASSESSED,
    VALID_OUTCOME_CLASSIFICATIONS,
    REQUIRED_ASSESSMENT_FIELDS,
    EVIDENCE_FIELDS,
    validate_quality_assessment,
    validate_quality_assessment_dataset,
    classify_outcome_from_evidence,
    record_label_provenance,
    get_audit_summary,
)
from .dataset_collector import (
    collect_dataset,
    list_collected_datasets,
    DatasetCollectionError,
    REQUIRED_CSV_COLUMNS,
    REQUIRED_METADATA_FIELDS,
)
from .dataset_quality_audit import (
    audit_dataset,
    audit_dataset_directory,
    audit_model_artifact_unchanged,
    audit_source_datasets_unchanged,
    READY_FOR_REAL_WORLD_EVALUATION,
    CONDITIONALLY_READY,
    NOT_READY,
    NO_REAL_VERIFIED_DATA,
)

__all__ = [
    "ACQUISITION_FIELDS",
    "DATASET_CLASSIFICATIONS",
    "MEDICINE_FIELDS",
    "ENVIRONMENTAL_FIELDS",
    "QUALITY_ASSESSMENT_FIELDS",
    "PROVENANCE_FIELDS",
    "REAL_VERIFIED_REQUIREMENTS",
    "VERIFIED_LABEL_VALUES",
    "VERIFICATION_STATUS_VALUES",
    "REQUIRED_ACQUISITION_COLUMNS",
    "VALID_CLASSIFICATIONS",
    "acquisition_schema_summary",
    "SourceRegistry",
    "VALID_SOURCE_CATEGORIES",
    "VALID_AUTHORIZATION_STATUS",
    "ProvenanceTracker",
    "validate_acquisition_record",
    "validate_acquisition_dataset",
    # Quality-control labeling protocol (Phase 12B)
    "OUTCOME_CONFIRMED_SPOILAGE",
    "OUTCOME_CONFIRMED_NO_SPOILAGE",
    "OUTCOME_INCONCLUSIVE",
    "OUTCOME_NOT_ASSESSED",
    "VALID_OUTCOME_CLASSIFICATIONS",
    "REQUIRED_ASSESSMENT_FIELDS",
    "EVIDENCE_FIELDS",
    "validate_quality_assessment",
    "validate_quality_assessment_dataset",
    "classify_outcome_from_evidence",
    "record_label_provenance",
    "get_audit_summary",
    # Controlled dataset collection (Phase 12C)
    "collect_dataset",
    "list_collected_datasets",
    "DatasetCollectionError",
    "REQUIRED_CSV_COLUMNS",
    "REQUIRED_METADATA_FIELDS",
    # Dataset quality and provenance audit (Phase 12D)
    "audit_dataset",
    "audit_dataset_directory",
    "audit_model_artifact_unchanged",
    "audit_source_datasets_unchanged",
    "READY_FOR_REAL_WORLD_EVALUATION",
    "CONDITIONALLY_READY",
    "NOT_READY",
    "NO_REAL_VERIFIED_DATA",
]
