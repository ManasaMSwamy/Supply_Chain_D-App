"""Experiment tracking for PharmaTrack spoilage prediction models.

Tracks experiments using synthetic and real-world data. Synthetic experiments
are explicitly marked and never treated as production validation.
"""

import hashlib
import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from .registry import (
    MODELS_DIR,
    EXPERIMENTS_DIR,
    METADATA_DIR,
    _ensure_dirs,
    _now_iso,
    _sha256_file,
    _safe_name,
)

SYNTHETIC = "SYNTHETIC"
REAL_VERIFIED = "REAL_VERIFIED"
UNVERIFIED = "UNVERIFIED"
NOT_REAL_WORLD_VALIDATED = "NOT_REAL_WORLD_VALIDATED"


class ExperimentTracker:
    """Tracks spoilage prediction experiments and model versions."""

    def __init__(self, base_dir: Optional[str] = None):
        if base_dir is not None:
            global MODELS_DIR, EXPERIMENTS_DIR, METADATA_DIR
            MODELS_DIR = os.path.join(base_dir, "models")
            EXPERIMENTS_DIR = os.path.join(base_dir, "experiments")
            METADATA_DIR = os.path.join(base_dir, "metadata")
        _ensure_dirs()

    def create_experiment(
        self,
        experiment_id: str,
        model_name: str,
        algorithm: str,
        dataset_type: str,
        dataset_version: str,
        dataset_provenance: str,
        feature_names: List[str],
        feature_schema_version: str,
        training_config: Dict[str, Any],
        evaluation_metrics: Dict[str, Any],
        artifact_path: Optional[str] = None,
        training_timestamp: Optional[str] = None,
        model_status: str = "experimental",
        known_limitations: Optional[List[str]] = None,
        notes: Optional[str] = None,
        overwrite: bool = False,
    ) -> Dict[str, Any]:
        """Create an experiment record.

        dataset_type must be one of SYNTHETIC / REAL_VERIFIED / UNVERIFIED.
        Synthetic experiments are marked validation_status = NOT_REAL_WORLD_VALIDATED.
        """
        _ensure_dirs()

        if dataset_type not in (SYNTHETIC, REAL_VERIFIED, UNVERIFIED):
            return {
                "status": "rejected",
                "reason": "invalid_dataset_type",
                "valid_types": [SYNTHETIC, REAL_VERIFIED, UNVERIFIED],
            }

        exp_path = os.path.join(EXPERIMENTS_DIR, f"{experiment_id}.json")
        if os.path.exists(exp_path) and not overwrite:
            return {
                "status": "rejected",
                "reason": "experiment_exists",
                "experiment_id": experiment_id,
            }

        artifact_checksum = None
        artifact_size = None
        if artifact_path and os.path.exists(artifact_path):
            artifact_checksum = _sha256_file(artifact_path)
            artifact_size = os.path.getsize(artifact_path)

        validation_status = (
            NOT_REAL_WORLD_VALIDATED if dataset_type == SYNTHETIC else "PENDING_REAL_WORLD_VALIDATION"
        )

        record: Dict[str, Any] = {
            "experiment_id": experiment_id,
            "model_name": model_name,
            "algorithm": algorithm,
            "dataset_type": dataset_type,
            "dataset_version": dataset_version,
            "dataset_provenance": dataset_provenance,
            "validation_status": validation_status,
            "feature_names": feature_names,
            "feature_schema_version": feature_schema_version,
            "training_config": training_config,
            "evaluation_metrics": evaluation_metrics,
            "artifact_path": os.path.abspath(artifact_path) if artifact_path else None,
            "artifact_checksum_sha256": artifact_checksum,
            "artifact_size_bytes": artifact_size,
            "training_timestamp": training_timestamp or _now_iso(),
            "created_at": _now_iso(),
            "model_status": model_status,
            "known_limitations": known_limitations or [],
            "notes": notes,
            "synthetic_data_only": dataset_type == SYNTHETIC,
        }

        with open(exp_path, "w", encoding="utf-8") as f:
            json.dump(record, f, indent=2)

        return {
            "status": "created",
            "experiment_id": experiment_id,
            "dataset_type": dataset_type,
            "validation_status": validation_status,
            "artifact_checksum_sha256": artifact_checksum,
        }

    def get_experiment(self, experiment_id: str) -> Optional[Dict[str, Any]]:
        exp_path = os.path.join(EXPERIMENTS_DIR, f"{experiment_id}.json")
        if not os.path.exists(exp_path):
            return None
        try:
            with open(exp_path, encoding="utf-8") as f:
                return json.load(f)
        except Exception:  # noqa: BLE001
            return None

    def list_experiments(self) -> List[Dict[str, Any]]:
        _ensure_dirs()
        result: List[Dict[str, Any]] = []
        for fn in sorted(os.listdir(EXPERIMENTS_DIR)):
            if fn.endswith(".json"):
                try:
                    with open(os.path.join(EXPERIMENTS_DIR, fn), encoding="utf-8") as f:
                        result.append(json.load(f))
                except Exception:  # noqa: BLE001
                    continue
        return result

    def compare_experiments(self, experiment_ids: List[str]) -> Dict[str, Any]:
        """Compare experiments by key metrics and provenance."""
        experiments = []
        for eid in experiment_ids:
            exp = self.get_experiment(eid)
            if exp:
                experiments.append(exp)

        metrics_keys = ["accuracy", "precision", "recall", "f1", "roc_auc"]
        comparison: List[Dict[str, Any]] = []
        for exp in experiments:
            em = exp.get("evaluation_metrics", {}) or {}
            comparison.append(
                {
                    "experiment_id": exp.get("experiment_id"),
                    "model_name": exp.get("model_name"),
                    "algorithm": exp.get("algorithm"),
                    "dataset_type": exp.get("dataset_type"),
                    "validation_status": exp.get("validation_status"),
                    "synthetic_data_only": exp.get("synthetic_data_only"),
                    "accuracy": em.get("accuracy"),
                    "precision": em.get("precision"),
                    "recall": em.get("recall"),
                    "f1": em.get("f1"),
                    "roc_auc": em.get("roc_auc"),
                    "feature_schema_version": exp.get("feature_schema_version"),
                    "created_at": exp.get("created_at"),
                    "known_limitations": exp.get("known_limitations", []),
                }
            )

        # Identify best by F1 among experiments only for reporting (not promotion)
        best = None
        for c in comparison:
            if c.get("f1") is not None:
                if best is None or c["f1"] > best["f1"]:
                    best = c

        return {
            "experiments": comparison,
            "count": len(comparison),
            "best_by_f1_reported": best,
            "note": "High synthetic metrics do not indicate production readiness.",
        }

    def get_history(self) -> List[Dict[str, Any]]:
        """Retrieve experiment history ordered by creation time."""
        exps = self.list_experiments()
        exps.sort(key=lambda e: e.get("created_at", ""))
        return exps

    def verify_artifact_integrity(self, experiment_id: str) -> Dict[str, Any]:
        exp = self.get_experiment(experiment_id)
        if not exp:
            return {"status": "not_found", "experiment_id": experiment_id}
        artifact_path = exp.get("artifact_path")
        if not artifact_path or not os.path.exists(artifact_path):
            return {
                "status": "artifact_missing",
                "experiment_id": experiment_id,
                "recorded_checksum": exp.get("artifact_checksum_sha256"),
            }
        current = _sha256_file(artifact_path)
        return {
            "status": "verified" if current == exp.get("artifact_checksum_sha256") else "mismatch",
            "experiment_id": experiment_id,
            "recorded_checksum": exp.get("artifact_checksum_sha256"),
            "current_checksum": current,
        }
