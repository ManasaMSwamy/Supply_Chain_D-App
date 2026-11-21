"""Lightweight local model registry for PharmaTrack spoilage prediction.

Read-only with respect to existing model artifacts. Never overwrites or
promotes models automatically. All entries are JSON metadata files.

Synthetic-data experiments are clearly marked and never treated as
production validation.
"""

import hashlib
import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODELS_DIR = os.path.join(BASE_DIR, "models")
EXPERIMENTS_DIR = os.path.join(BASE_DIR, "experiments")
METADATA_DIR = os.path.join(BASE_DIR, "metadata")

SYNTHETIC = "SYNTHETIC"
REAL_VERIFIED = "REAL_VERIFIED"
UNVERIFIED = "UNVERIFIED"
NOT_REAL_WORLD_VALIDATED = "NOT_REAL_WORLD_VALIDATED"

STATUS_EXPERIMENTAL = "experimental"
STATUS_PRODUCTION = "production"
STATUS_DEPRECATED = "deprecated"


def _ensure_dirs() -> None:
    for d in (MODELS_DIR, EXPERIMENTS_DIR, METADATA_DIR):
        os.makedirs(d, exist_ok=True)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _safe_name(name: str) -> str:
    safe = "".join(c if c.isalnum() or c in ("-", "_", ".") else "_" for c in name)
    return safe or "model"


def _utc_now() -> str:
    return _now_iso()


class ModelRegistry:
    """Registry for spoilage prediction model artifacts and metadata."""

    def __init__(self, base_dir: Optional[str] = None):
        global BASE_DIR, MODELS_DIR, EXPERIMENTS_DIR, METADATA_DIR
        if base_dir is not None:
            BASE_DIR = base_dir
            MODELS_DIR = os.path.join(BASE_DIR, "models")
            EXPERIMENTS_DIR = os.path.join(BASE_DIR, "experiments")
            METADATA_DIR = os.path.join(BASE_DIR, "metadata")
        _ensure_dirs()

    def compute_checksum(self, artifact_path: str) -> str:
        return _sha256_file(artifact_path)

    def register_model(
        self,
        model_name: str,
        model_version: str,
        algorithm: str,
        artifact_path: str,
        dataset_version: str,
        dataset_provenance: str,
        dataset_type: str,
        feature_names: List[str],
        feature_schema_version: str,
        training_config: Dict[str, Any],
        evaluation_metrics: Dict[str, Any],
        training_timestamp: str,
        model_status: str = STATUS_EXPERIMENTAL,
        designation: str = STATUS_EXPERIMENTAL,
        known_limitations: Optional[List[str]] = None,
        notes: Optional[str] = None,
        overwrite: bool = False,
    ) -> Dict[str, Any]:
        """Register a model artifact and its metadata.

        Returns the registration record. Does not modify the artifact file.
        Raises/returns rejected if the version already exists (unless overwrite).
        """
        _ensure_dirs()

        if not os.path.exists(artifact_path):
            return {
                "status": "rejected",
                "reason": "artifact_not_found",
                "artifact_path": artifact_path,
            }

        if dataset_type not in (SYNTHETIC, REAL_VERIFIED, UNVERIFIED):
            return {
                "status": "rejected",
                "reason": "invalid_dataset_type",
                "valid_types": [SYNTHETIC, REAL_VERIFIED, UNVERIFIED],
            }

        if designation not in (STATUS_EXPERIMENTAL, STATUS_PRODUCTION):
            return {
                "status": "rejected",
                "reason": "invalid_designation",
                "valid_designations": [STATUS_EXPERIMENTAL, STATUS_PRODUCTION],
            }

        checksum = self.compute_checksum(artifact_path)

        metadata_path = os.path.join(METADATA_DIR, f"{model_version}.json")
        if os.path.exists(metadata_path) and not overwrite:
            return {
                "status": "rejected",
                "reason": "model_version_exists",
                "model_version": model_version,
                "metadata_path": metadata_path,
                "message": "Use overwrite=True to replace existing metadata.",
            }

        record: Dict[str, Any] = {
            "model_name": model_name,
            "model_version": model_version,
            "algorithm": algorithm,
            "artifact_path": os.path.abspath(artifact_path),
            "artifact_checksum_sha256": checksum,
            "dataset_version": dataset_version,
            "dataset_provenance": dataset_provenance,
            "dataset_type": dataset_type,
            "feature_names": feature_names,
            "feature_schema_version": feature_schema_version,
            "training_config": training_config,
            "evaluation_metrics": evaluation_metrics,
            "training_timestamp": training_timestamp,
            "registered_at": _utc_now(),
            "model_status": model_status,
            "designation": designation,
            "known_limitations": known_limitations or [],
            "notes": notes,
        }

        with open(metadata_path, "w", encoding="utf-8") as f:
            json.dump(record, f, indent=2)

        # Also copy artifact into models dir under version name (read-only reference)
        artifact_ref_path = os.path.join(MODELS_DIR, f"{model_version}.joblib")
        if not os.path.exists(artifact_ref_path) or overwrite:
            try:
                import shutil

                shutil.copy2(artifact_path, artifact_ref_path)
            except Exception:  # noqa: BLE001 - reference copy is non-critical
                pass

        return {
            "status": "registered",
            "model_version": model_version,
            "metadata_path": metadata_path,
            "artifact_checksum_sha256": checksum,
            "designation": designation,
            "dataset_type": dataset_type,
        }

    def get_model(self, model_version: str) -> Optional[Dict[str, Any]]:
        metadata_path = os.path.join(METADATA_DIR, f"{model_version}.json")
        if not os.path.exists(metadata_path):
            return None
        try:
            with open(metadata_path, encoding="utf-8") as f:
                return json.load(f)
        except Exception:  # noqa: BLE001
            return None

    def list_models(self) -> List[Dict[str, Any]]:
        _ensure_dirs()
        result: List[Dict[str, Any]] = []
        for fn in sorted(os.listdir(METADATA_DIR)):
            if fn.endswith(".json"):
                try:
                    with open(os.path.join(METADATA_DIR, fn), encoding="utf-8") as f:
                        result.append(json.load(f))
                except Exception:  # noqa: BLE001
                    continue
        return result

    def verify_checksum(self, model_version: str) -> Dict[str, Any]:
        record = self.get_model(model_version)
        if not record:
            return {"status": "not_found", "model_version": model_version}
        artifact_path = record.get("artifact_path")
        if not artifact_path or not os.path.exists(artifact_path):
            return {
                "status": "artifact_missing",
                "model_version": model_version,
                "recorded_checksum": record.get("artifact_checksum_sha256"),
            }
        current = self.compute_checksum(artifact_path)
        return {
            "status": "verified" if current == record.get("artifact_checksum_sha256") else "mismatch",
            "model_version": model_version,
            "recorded_checksum": record.get("artifact_checksum_sha256"),
            "current_checksum": current,
        }


def register_baseline_model(registry: Optional[ModelRegistry] = None) -> Dict[str, Any]:
    """Register the existing production spoilage model as baseline.

    Reads backend/ml/spoilage_model.joblib and training_report.json without
    modifying them.
    """
    if registry is None:
        registry = ModelRegistry()

    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    ml_dir = os.path.join(base_dir, "ml")
    artifact_path = os.path.join(ml_dir, "spoilage_model.joblib")
    training_report_path = os.path.join(ml_dir, "training_report.json")

    if not os.path.exists(artifact_path):
        return {
            "status": "rejected",
            "reason": "baseline_artifact_not_found",
            "artifact_path": artifact_path,
        }

    checksum = registry.compute_checksum(artifact_path)

    # Load evaluation metrics from Phase 11D if available
    eval_path = os.path.join(ml_dir, "evaluation_results.json")
    evaluation_metrics: Dict[str, Any] = {}
    try:
        with open(eval_path, encoding="utf-8") as f:
            eval_data = json.load(f)
        evaluation_metrics = eval_data.get("results", {}).get("decision_tree", {})
        evaluation_metrics["source"] = "phase_11d_controlled_evaluation"
        evaluation_metrics["synthetic_prototype"] = eval_data.get("synthetic_prototype", True)
    except Exception:  # noqa: BLE001
        evaluation_metrics = {
            "note": "evaluation_results.json not available; metrics unknown",
            "synthetic_prototype": True,
        }

    # Feature names from training_report / predictor
    feature_names = [
        "temperature",
        "humidity",
        "min_temp",
        "max_temp",
        "min_humidity",
        "max_humidity",
        "temp_deviation",
        "humidity_deviation",
        "duration_outside",
        "medicine_type_Biologic",
        "medicine_type_Insulin",
        "medicine_type_Vaccine",
    ]

    training_config = {
        "n_samples": 2000,
        "seed": 42,
        "test_size": 0.25,
        "stratify": True,
        "algorithm": "DecisionTreeClassifier",
        "max_depth": None,
        "synthetic_prototype": True,
    }

    known_limitations = [
        "Trained on synthetic rule-derived data (2,000 samples)",
        "Labels generated by exposure-rule, not real pharmaceutical spoilage outcomes",
        "duration_outside directly determines the synthetic label (target leakage)",
        "No batch_id column; batch-level leakage prevention not possible",
        "Not validated against real-world labelled data",
        "Model version: experimental prototype 1.0.0-proto",
    ]

    return registry.register_model(
        model_name="pharmatrack-spoilage-predictor",
        model_version="1.0.0-proto",
        algorithm="DecisionTreeClassifier",
        artifact_path=artifact_path,
        dataset_version="1.0.0-synthetic",
        dataset_provenance="backend/ml/train_spoilage_model.py (in-memory rule-derived generation)",
        dataset_type=SYNTHETIC,
        feature_names=feature_names,
        feature_schema_version="1.0.0",
        training_config=training_config,
        evaluation_metrics=evaluation_metrics,
        training_timestamp="2026-11-06T00:00:00+00:00",
        model_status=STATUS_EXPERIMENTAL,
        designation=STATUS_EXPERIMENTAL,
        known_limitations=known_limitations,
        notes="Baseline registration. Synthetic data only; NOT real-world validated.",
        overwrite=False,
    )
