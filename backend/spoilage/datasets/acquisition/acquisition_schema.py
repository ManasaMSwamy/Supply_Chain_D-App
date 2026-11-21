"""Acquisition schema for PharmaTrack real-world spoilage data.

Defines controlled fields for acquiring genuine, independently verified
pharmaceutical spoilage and quality-control data. Reuses the existing
dataset schema from DATASET_SCHEMA.md; does not duplicate it.

Patient-identifying information is never collected.
"""

# Core medicine information fields
MEDICINE_FIELDS = [
    "medicine_id",
    "medicine_name",
    "generic_name",
    "dosage_form",
    "batch_id",
    "manufacturer",
    "manufacturing_date",
    "expiry_date",
]

# Core environmental information fields
ENVIRONMENTAL_FIELDS = [
    "temperature",
    "humidity",
    "timestamp",
    "exposure_duration_hours",
    "min_temp",
    "max_temp",
    "min_humidity",
    "max_humidity",
]

# Independent quality assessment fields
QUALITY_ASSESSMENT_FIELDS = [
    "quality_assessment_id",
    "assessment_date",
    "assessment_method",
    "laboratory_or_qc_provider",
    "test_reference",
    "assessment_result",
    "verified_label",
    "verification_status",
]

# Data provenance fields
PROVENANCE_FIELDS = [
    "source_organization",
    "collection_method",
    "source_record_reference",
    "consent_or_authorization_status",
    "ingestion_timestamp",
    "dataset_version",
]

# Combined acquisition record schema (all fields)
ACQUISITION_FIELDS = (
    MEDICINE_FIELDS
    + ENVIRONMENTAL_FIELDS
    + QUALITY_ASSESSMENT_FIELDS
    + PROVENANCE_FIELDS
)

# Controlled classification labels for dataset/source records
DATASET_CLASSIFICATIONS = {
    "REAL_VERIFIED",
    "SYNTHETIC",
    "UNVERIFIED",
    "MISSING",
}

# Controlled verified_label values for individual records
VERIFIED_LABEL_VALUES = {"spoiled", "not_spoiled"}

# Controlled verification_status values
VERIFICATION_STATUS_VALUES = {"verified", "pending", "rejected"}

# A REAL_VERIFIED label requires traceable independent QC/laboratory evidence.
REAL_VERIFIED_REQUIREMENTS = [
    "quality_assessment_id",
    "assessment_date",
    "assessment_method",
    "laboratory_or_qc_provider",
    "test_reference",
    "verified_label",
    "verification_status",
]

# Validation thresholds
TEMP_MIN_C = -50.0
TEMP_MAX_C = 80.0
HUMIDITY_MIN_PCT = 0.0
HUMIDITY_MAX_PCT = 100.0


def acquisition_schema_summary() -> dict:
    """Return a summary of the acquisition schema fields."""
    return {
        "medicine_fields": MEDICINE_FIELDS,
        "environmental_fields": ENVIRONMENTAL_FIELDS,
        "quality_assessment_fields": QUALITY_ASSESSMENT_FIELDS,
        "provenance_fields": PROVENANCE_FIELDS,
        "all_fields": ACQUISITION_FIELDS,
        "dataset_classifications": sorted(DATASET_CLASSIFICATIONS),
        "verified_label_values": sorted(VERIFIED_LABEL_VALUES),
        "verification_status_values": sorted(VERIFICATION_STATUS_VALUES),
        "real_verified_requirements": REAL_VERIFIED_REQUIREMENTS,
    }
