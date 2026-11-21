# PharmaTrack Real-World Spoilage Dataset Schema

## Dataset columns (required)
| Column | Type | Description |
|---|---|---|
| batch_id | string | Existing PharmaTrack batch identifier |
| medicine_id | string | Medicine identifier |
| medicine_name | string | Medicine name |
| generic_name | string | Generic name (optional) |
| brand_name | string | Brand name (optional) |
| temperature | float | Temperature reading (Celsius) |
| humidity | float | Humidity reading (percentage) |
| exposure_duration_hours | float | Duration outside permitted limits |
| min_temp | float | Medicine-specific minimum temperature |
| max_temp | float | Medicine-specific maximum temperature |
| min_humidity | float | Medicine-specific minimum humidity |
| max_humidity | float | Medicine-specific maximum humidity |
| spoilage_label | int/string | Verified spoilage outcome label |
| label_source | string | Source of spoilage label |
| label_verification_date | datetime | Verification date of label |

## Dataset metadata (required)
| Field | Description |
|---|---|
| dataset_name | Name of dataset |
| source | Publisher/source name |
| source_url | Download URL |
| license | Usage license |
| record_count | Number of records |
| classification | REAL_VERIFIED / SYNTHETIC / UNVERIFIED / MISSING |
| has_verified_spoilage_labels | boolean |

## Dataset provenance metadata (optional but strongly recommended)
| Field | Description |
|---|---|
| dataset_version | Version of the dataset |
| source_organization | Authorized provider or source organization |
| collection_date | Date data was collected |
| verification_method | Method used to verify spoilage labels (e.g., QC assessment) |
| label_verification_status | Status of label verification |
| ingested_at | ISO-8601 timestamp when dataset was ingested |
| source_type | Where the dataset originated (e.g., file_upload, laboratory_export) |
| notes | Additional provenance notes |

## Classification rules
- REAL_VERIFIED: Pharmaceutical quality-control outcomes with verified spoilage labels
- SYNTHETIC: Experimentally generated data (NOT real observations)
- UNVERIFIED: Data without confirmed labels
- MISSING: No dataset available

## Separation rule
Keep all readings from the same batch in the same split (train/validation/test). Consider chronological separation where timestamps exist.
