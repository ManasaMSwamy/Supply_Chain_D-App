# PharmaTrack ML Model Registry & Experiment Tracking

## Directory structure
```
backend/ml/registry/
  models/          - Reference copies of model artifacts (read-only)
  experiments/     - Experiment records (JSON)
  metadata/        - Model registration metadata (JSON)
  registry.py      - Model registry
  experiment_tracker.py - Experiment tracking
  README.md        - This file
```

## Model registration
Each registered model includes:
- model_name, model_version, algorithm
- artifact_path, artifact_checksum_sha256 (SHA-256)
- dataset_version, dataset_provenance, dataset_type (SYNTHETIC / REAL_VERIFIED / UNVERIFIED)
- feature_names, feature_schema_version
- training_config, evaluation_metrics
- training_timestamp, registered_at
- model_status, designation (experimental / production)
- known_limitations, notes

Existing artifacts are never overwritten or modified. Registration is read-only with respect to artifacts.

## Experiment tracking
- dataset_type = SYNTHETIC experiments are marked validation_status = NOT_REAL_WORLD_VALIDATED
- Synthetic results are never classified as production validation
- Experiments can be compared by accuracy, precision, recall, F1, ROC-AUC, provenance

## Baseline model
The existing `backend/ml/spoilage_model.joblib` (Decision Tree, version 1.0.0-proto, synthetic data) is registered as the baseline via `register_baseline_model()`.

## Safety
- No model artifact is overwritten or retrained
- No automatic promotion of models
- Active model version never changed
- Synthetic experiments never treated as real-world validation
