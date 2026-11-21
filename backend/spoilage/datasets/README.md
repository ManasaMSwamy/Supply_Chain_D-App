# Dataset Persistence & Ingestion Pipeline

## Directory structure

```
backend/spoilage/datasets/
  raw/            - Staging area for datasets pending review
  validated/      - Validated datasets (REAL_VERIFIED / UNVERIFIED)
  synthetic/      - Synthetic datasets (rule-derived, NOT real observations)
  quarantine/     - Rejected/invalid records and MISSING-classified datasets
  DATASET_SCHEMA.md - Required column and metadata schema
  dataset_loader.py - CSV/JSON ingestion helpers
  dataset_validator.py - Record validation
  dataset_ingestion.py - Controlled ingestion with provenance tracking
  __init__.py - Package exports
```

## Adding a dataset

Use `dataset_ingestion.ingest_csv(csv_path, metadata, overwrite=False)`.

Required metadata fields:
- dataset_name
- source
- source_url
- license
- classification (REAL_VERIFIED / SYNTHETIC / UNVERIFIED / MISSING)

Recommended provenance fields:
- dataset_version
- source_organization
- collection_date
- verification_method
- label_verification_status
- source_type
- notes

## Classification rules

- **REAL_VERIFIED**: Pharmaceutical quality-control outcomes with verified spoilage labels. Requires traceable evidence (e.g., `label_source`, `verification_method`).
- **SYNTHETIC**: Experimentally generated data. NOT real observations. Cannot establish real-world model accuracy.
- **UNVERIFIED**: Data without confirmed labels.
- **MISSING**: No dataset available.

## Safety

- Synthetic and real-world records are stored in separate directories.
- Existing datasets are not overwritten unless `overwrite=True` is explicitly passed.
- No production database records are imported automatically.
- No spoilage labels are fabricated.

## Listing datasets

`dataset_ingestion.list_datasets()` returns all ingested datasets with their metadata sidecars.
