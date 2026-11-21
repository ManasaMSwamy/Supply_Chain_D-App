# PharmaTrack Real-World Data Acquisition Framework

## Purpose
Prepare a structured, auditable framework for acquiring genuine, independently
verified pharmaceutical spoilage and quality-control data. No real data is
acquired automatically in this phase.

## Directory structure
```
backend/spoilage/datasets/acquisition/
  acquisition_schema.py      - Controlled field schema
  source_registry.py         - Authorized data source registry
  provenance_tracker.py      - Provenance and QC evidence tracker
  acquisition_validator.py   - Record/dataset validation
  quality_labeling.py        - Quality-control labeling protocol (Phase 12B)
  __init__.py                - Package exports
  README.md                  - This file
```

## Quality-Control Labeling Protocol (Phase 12B)

`quality_labeling.py` defines a controlled outcome classification for
pharmaceutical quality-control labels:

- `CONFIRMED_SPOILAGE` — independent QC/lab evidence confirms spoilage
- `CONFIRMED_NO_SPOILAGE` — independent QC/lab evidence confirms no spoilage
- `INCONCLUSIVE` — ambiguous, incomplete, or conflicting evidence
- `NOT_ASSESSED` — no valid quality assessment available

Environmental excursions alone never establish a spoilage label.

### Assessment requirements
Validates 14 required metadata fields including batch_id, medicine_id,
laboratory_or_qc_provider, provider_authorization_status, assessment_date,
assessment_method, test_reference, outcome_classification, verification_status,
evidence_reference, reviewer_id, dataset_source, and provenance_reference.

### Evidence requirements
Confirmed outcomes require assessment_result, evidence_reference,
verification_status == "verified", and an authorized provider. Missing evidence
fails validation and cannot pass REAL_VERIFIED.

### Provider authorization
Validated through SourceRegistry.verify_source_for_acquisition(). Unauthorized
providers are rejected. No partner organizations are invented.

### Conflict handling
Duplicate assessment IDs are detected. Conflicting outcomes for the same batch
are resolved as INCONCLUSIVE with audit history preserved. No assessment is
silently overwritten.

### Label provenance
Recorded through ProvenanceTracker for complete auditability.

## Schema
The acquisition schema covers:
- Medicine information (medicine_id, name, batch_id, manufacturer, dates)
- Environmental information (temperature, humidity, timestamp, limits)
- Independent quality assessment (assessment_id, lab provider, verified label)
- Data provenance (source organization, collection method, ingestion timestamp)

## Classification labels
- REAL_VERIFIED: Requires traceable independent QC/laboratory evidence
- SYNTHETIC: Experimentally generated data (NOT real observations)
- UNVERIFIED: Data without confirmed labels
- MISSING: No dataset available

Environmental excursions alone never establish a spoilage label.

## Source registry
`source_registry.json` tracks authorized sources with:
- name, source_category, authorization_status, collection method,
  verification capabilities, date of authorization, usage restrictions.
No partner organizations are invented.

## Provenance tracking
`provenance_registry.json` records dataset source, collection metadata,
QC evidence, and label verification status per dataset.

## Validation
- `validate_acquisition_record()` validates individual records.
- `validate_acquisition_dataset()` validates full datasets, reusing the
  existing `dataset_validator` for schema/range checks.
- REAL_VERIFIED records require all quality-assessment fields and
  `verification_status == verified`.
- Synthetic data incorrectly classified as REAL_VERIFIED is rejected.

## Safety
- No patient-identifying information collected.
- No production data modified.
- No external organizations contacted automatically.
- No verified dataset claimed as acquired.
