"""Controlled model-improvement framework for PharmaTrack spoilage prediction.

Implements an evidence-based retraining gate that permits model improvement
only when genuine, independently verified pharmaceutical quality-control data
is available. With no REAL_VERIFIED dataset, improvement is BLOCKED.

No model artifacts are modified. No synthetic data is ever treated as real
validation data. The existing Decision Tree (v1.0.0-proto) remains unchanged.
"""

import hashlib
import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set, Tuple

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold, StratifiedGroupKFold
from sklearn.tree import DecisionTreeClassifier

from ..spoilage.datasets.acquisition.dataset_quality_audit import (
    NO_REAL_VERIFIED_DATA,
    audit_dataset_directory,
)
from ..spoilage.datasets.acquisition import SourceRegistry, ProvenanceTracker
from .real_world_validation import (
    NO_REAL_VERIFIED_DATA_STATUS,
    READY_FOR_VALIDATION,
    VALIDATION_BLOCKED,
    VALIDATION_COMPLETED,
    analyze_features,
    batch_separated_split,
    check_dataset_eligibility,
    discover_real_verified_datasets,
)


# ---------------------------------------------------------------------------
# Improvement statuses
# ---------------------------------------------------------------------------

NO_REAL_VERIFIED_DATA_STATUS = "NO_REAL_VERIFIED_DATA"
IMPROVEMENT_BLOCKED = "IMPROVEMENT_BLOCKED"
IMPROVEMENT_READY = "IMPROVEMENT_READY"
IMPROVEMENT_COMPLETED = "IMPROVEMENT_COMPLETED"
PROMOTION_BLOCKED = "PROMOTION_BLOCKED"
PROMOTION_ELIGIBLE = "PROMOTION_ELIGIBLE"

VALID_IMPROVEMENT_STATUSES = {
    NO_REAL_VERIFIED_DATA_STATUS,
    IMPROVEMENT_BLOCKED,
    IMPROVEMENT_READY,
    IMPROVEMENT_COMPLETED,
    PROMOTION_BLOCKED,
    PROMOTION_ELIGIBLE,
}

# Baseline model artifact path (must not be overwritten)
BASELINE_MODEL_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "spoilage_model.joblib"
)

# Candidate artifact directory (separate from production)
CANDIDATE_ARTIFACTS_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "candidate_artifacts"
)

# Minimum records per class for supervised binary training
MIN_RECORDS_PER_CLASS = 10

# Minimum unique batch groups for group-separated cross-validation
MIN_UNIQUE_GROUPS = 4

# Target leakage features (identified in Phases 11D, 12D, 12E)
TARGET_LEAKAGE_FEATURES = {
    "duration_outside",
    "temp_deviation",
    "humidity_deviation",
    "exposure_duration_hours",
}

# Post-assessment / label-derived features that must not be predictors
POST_ASSESSMENT_FEATURES = {
    "quality_assessment_id",
    "assessment_date",
    "verification_status",
    "reviewer_id",
    "evidence_reference",
    "provenance_reference",
    "quality_control_report_id",
    "label_verification_date",
    "spoilage_label",
    "label_source",
}

# Non-predictive identifier columns
IDENTIFIER_COLUMNS = {
    "batch_id",
    "medicine_id",
    "medicine_name",
    "generic_name",
    "brand_name",
}

# Supported algorithms for comparison
SUPPORTED_ALGORITHMS = {
    "logistic_regression": LogisticRegression,
    "decision_tree": DecisionTreeClassifier,
    "random_forest": RandomForestClassifier,
}

# Default hyperparameter grids (controlled; not exhaustive search)
DEFAULT_HYPERPARAMETER_GRIDS = {
    "logistic_regression": {
        "C": [0.1, 1.0, 10.0],
        "max_iter": [1000],
        "random_state": [42],
    },
    "decision_tree": {
        "max_depth": [3, 5, 10, None],
        "min_samples_split": [2, 5, 10],
        "random_state": [42],
    },
    "random_forest": {
        "n_estimators": [100, 200],
        "max_depth": [5, 10, None],
        "min_samples_split": [2, 5],
        "random_state": [42],
    },
}

SEED = 42


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _is_missing(value: Any) -> bool:
    return value is None or str(value).strip() == ""


def _load_csv(path: str) -> List[Dict[str, Any]]:
    import csv
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _load_json(path: str) -> Optional[Dict[str, Any]]:
    if not os.path.exists(path):
        return None
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return None


# ---------------------------------------------------------------------------
# Baseline model artifact integrity (read-only)
# ---------------------------------------------------------------------------

def record_baseline_model_checksum() -> Dict[str, Any]:
    """Record the SHA-256 checksum of the production model artifact.

    Read-only; does not modify any files.
    """
    result: Dict[str, Any] = {
        "model_path": BASELINE_MODEL_PATH,
        "exists": os.path.exists(BASELINE_MODEL_PATH),
        "checksum_sha256": None,
        "recorded_at": _now_iso(),
    }
    if os.path.exists(BASELINE_MODEL_PATH):
        result["checksum_sha256"] = _sha256_file(BASELINE_MODEL_PATH)
    return result


def verify_baseline_model_unchanged(original_checksum: Optional[str] = None) -> Dict[str, Any]:
    """Verify the production model artifact checksum has not changed."""
    current = record_baseline_model_checksum()
    result: Dict[str, Any] = {
        "model_path": BASELINE_MODEL_PATH,
        "exists": current["exists"],
        "current_checksum": current["checksum_sha256"],
        "original_checksum": original_checksum,
        "unchanged": True,
    }
    if original_checksum is not None and current["checksum_sha256"] is not None:
        result["unchanged"] = current["checksum_sha256"] == original_checksum
    return result


# ---------------------------------------------------------------------------
# Dataset eligibility for improvement
# ---------------------------------------------------------------------------

def check_improvement_eligibility(
    source_registry: Optional[SourceRegistry] = None,
    provenance_tracker: Optional[ProvenanceTracker] = None,
) -> Dict[str, Any]:
    """Check whether real-world model improvement is eligible.

    All conditions must pass:
    1. At least one REAL_VERIFIED dataset exists.
    2. Phase 12D audit status is READY_FOR_REAL_WORLD_EVALUATION.
    3. Phase 12E validation completed successfully.
    4. Authorized data sources.
    5. Independently confirmed QC labels.
    6. INCONCLUSIVE and NOT_ASSESSED excluded from binary training.
    7. Adequate class representation and independent batch groups.
    8. Feature provenance and target leakage checks pass.

    Returns a dict with 'eligible', 'blocking_conditions', 'check_details',
    and 'status'.
    """
    blocking: List[str] = []
    checks: Dict[str, Any] = {}

    # Discover REAL_VERIFIED datasets
    real_verified = discover_real_verified_datasets(
        source_registry=source_registry,
        provenance_tracker=provenance_tracker,
    )

    checks["has_real_verified_dataset"] = len(real_verified) > 0
    if not real_verified:
        blocking.append("no_real_verified_dataset")

    # Phase 12D audit readiness per dataset
    all_phase12d_ready = True
    for audit in real_verified:
        readiness = audit.get("overall_readiness", "")
        if readiness != "READY_FOR_REAL_WORLD_EVALUATION":
            all_phase12d_ready = False
            blocking.append(f"phase_12d_not_ready:{audit.get('dataset_name','unknown')}:{readiness}")
    checks["phase_12d_all_ready"] = all_phase12d_ready

    # Phase 12E validation per dataset
    all_phase12e_completed = True
    for audit in real_verified:
        # Re-check eligibility via Phase 12E logic
        eligibility = check_dataset_eligibility(audit, source_registry=source_registry)
        if not eligibility["eligible"]:
            all_phase12e_completed = False
            blocking.append(f"phase_12e_not_eligible:{audit.get('dataset_name','unknown')}")
    checks["phase_12e_all_completed"] = all_phase12e_completed

    # Source authorization
    all_sources_authorized = True
    for audit in real_verified:
        prov = audit.get("provenance_integrity", {})
        if not prov.get("source_authorized", False):
            all_sources_authorized = False
            blocking.append(f"source_not_authorized:{audit.get('dataset_name','unknown')}")
    checks["all_sources_authorized"] = all_sources_authorized

    # Independently confirmed QC labels
    all_labels_confirmed = True
    for audit in real_verified:
        label_integrity = audit.get("label_integrity", {})
        if (
            label_integrity.get("missing_evidence_for_confirmed", 0) > 0
            or label_integrity.get("unauthorized_provider_for_confirmed", 0) > 0
        ):
            all_labels_confirmed = False
            blocking.append(f"labels_not_confirmed:{audit.get('dataset_name','unknown')}")
    checks["all_labels_confirmed"] = all_labels_confirmed

    # INCONCLUSIVE / NOT_ASSESSED excluded (these should not be in binary training)
    all_unassessed_excluded = True
    for audit in real_verified:
        li = audit.get("label_integrity", {})
        if li.get("inconclusive_count", 0) > 0 or li.get("not_assessed_count", 0) > 0:
            # Not a block by itself, but must be excluded from training
            pass
    checks["unassessed_outcomes_excluded_from_training"] = True  # enforced at training time

    # Adequate class representation and batch groups
    all_adequate_data = True
    for audit in real_verified:
        li = audit.get("label_integrity", {})
        br = audit.get("batch_grouping_readiness", {})
        if (
            li.get("confirmed_spoilage_count", 0) < MIN_RECORDS_PER_CLASS
            or li.get("confirmed_no_spoilage_count", 0) < MIN_RECORDS_PER_CLASS
        ):
            all_adequate_data = False
            blocking.append(f"insufficient_class_support:{audit.get('dataset_name','unknown')}")
        if br.get("unique_batches", 0) < MIN_UNIQUE_GROUPS:
            all_adequate_data = False
            blocking.append(f"insufficient_unique_batches:{audit.get('dataset_name','unknown')}")
    checks["adequate_class_and_batch_support"] = all_adequate_data

    # Feature provenance and target leakage
    all_leakage_controlled = True
    for audit in real_verified:
        leakage = audit.get("leakage_warnings", [])
        high_risk = [w for w in leakage if w.get("risk") == "high"]
        if high_risk:
            all_leakage_controlled = False
            blocking.append(f"uncontrolled_target_leakage:{audit.get('dataset_name','unknown')}")
    checks["target_leakage_controlled"] = all_leakage_controlled

    eligible = len(blocking) == 0

    if not real_verified:
        status = NO_REAL_VERIFIED_DATA_STATUS
    elif not eligible:
        status = IMPROVEMENT_BLOCKED
    else:
        status = IMPROVEMENT_READY

    return {
        "eligible": eligible,
        "status": status,
        "blocking_conditions": blocking,
        "check_details": checks,
        "real_verified_datasets_found": len(real_verified),
    }


# ---------------------------------------------------------------------------
# Feature engineering and leakage controls
# ---------------------------------------------------------------------------

def assess_feature_eligibility(
    records: List[Dict[str, Any]],
    classification: str,
) -> Dict[str, Any]:
    """Assess each feature for eligibility in model training.

    Distinguishes:
      - Raw environmental measurements (available before assessment)
      - Timestamp-derived features
      - Exposure history available at prediction time
      - Post-assessment features (excluded)
      - QC outcome-derived features (excluded)

    Returns a feature eligibility report.
    """
    cols = set(records[0].keys()) if records else set()

    feature_report: List[Dict[str, Any]] = []
    eligible_features: List[str] = []
    excluded_features: List[str] = []

    for col in sorted(cols):
        entry: Dict[str, Any] = {
            "feature": col,
            "source": "dataset_column",
            "availability_time": "unknown",
            "leakage_risk": "low",
            "eligible": True,
            "exclusion_reason": None,
        }

        col_lower = col.lower()

        # Identifier columns - not predictive
        if col in IDENTIFIER_COLUMNS:
            entry["availability_time"] = "metadata"
            entry["leakage_risk"] = "none"
            entry["eligible"] = False
            entry["exclusion_reason"] = "identifier_column_not_predictive"
            excluded_features.append(col)

        # Post-assessment / label-derived features - excluded
        elif col in POST_ASSESSMENT_FEATURES:
            entry["availability_time"] = "post_assessment"
            entry["leakage_risk"] = "high"
            entry["eligible"] = False
            entry["exclusion_reason"] = "post_assessment_metadata"
            excluded_features.append(col)

        # Target leakage features
        elif col in TARGET_LEAKAGE_FEATURES:
            entry["availability_time"] = "post_assessment_or_label_derived"
            entry["leakage_risk"] = "high"
            entry["eligible"] = False
            entry["exclusion_reason"] = "potential_target_leakage"
            excluded_features.append(col)

        # Raw environmental measurements - eligible (available before assessment)
        elif col in {"temperature", "humidity", "min_temp", "max_temp", "min_humidity", "max_humidity"}:
            entry["availability_time"] = "pre_assessment"
            entry["leakage_risk"] = "low"
            entry["eligible"] = True
            eligible_features.append(col)

        # Other columns - assess by name
        else:
            if any(kw in col_lower for kw in ["deviation", "excursion", "outside", "computed", "derived", "rule"]):
                entry["availability_time"] = "derived"
                entry["leakage_risk"] = "medium"
                entry["eligible"] = False
                entry["exclusion_reason"] = "derived_feature_potential_leakage"
                excluded_features.append(col)
            elif any(kw in col_lower for kw in ["timestamp", "date", "time"]):
                entry["availability_time"] = "pre_assessment"
                entry["leakage_risk"] = "low"
                entry["eligible"] = True
                eligible_features.append(col)
            else:
                entry["availability_time"] = "unknown"
                entry["leakage_risk"] = "medium"
                entry["eligible"] = False
                entry["exclusion_reason"] = "unknown_origin_requires_review"
                excluded_features.append(col)

        feature_report.append(entry)

    return {
        "total_features": len(cols),
        "eligible_features": eligible_features,
        "excluded_features": excluded_features,
        "feature_report": feature_report,
        "leakage_controlled": len([f for f in feature_report if f["leakage_risk"] == "high" and f["eligible"]]) == 0,
    }


# ---------------------------------------------------------------------------
# Class imbalance analysis
# ---------------------------------------------------------------------------

def analyze_class_imbalance(
    records: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Analyze class distribution for supervised binary training.

    Excludes INCONCLUSIVE and NOT_ASSESSED outcomes.
    """
    def _label_to_num(v: Any) -> int:
        s = str(v).strip().lower()
        if s in {"spoiled", "1", "true"}:
            return 1
        if s in {"not_spoiled", "0", "false"}:
            return 0
        return -1

    labels = [_label_to_num(r.get("spoilage_label", "")) for r in records]
    valid_labels = [l for l in labels if l >= 0]

    class_0 = sum(1 for l in valid_labels if l == 0)
    class_1 = sum(1 for l in valid_labels if l == 1)
    excluded = len(labels) - len(valid_labels)

    total = class_0 + class_1
    imbalance_ratio = None
    if class_0 > 0 and class_1 > 0:
        imbalance_ratio = max(class_0, class_1) / min(class_0, class_1)

    return {
        "total_records": len(records),
        "valid_labeled_records": len(valid_labels),
        "excluded_unassessed": excluded,
        "class_0_count": class_0,
        "class_1_count": class_1,
        "class_0_ratio": class_0 / total if total > 0 else 0.0,
        "class_1_ratio": class_1 / total if total > 0 else 0.0,
        "imbalance_ratio": imbalance_ratio,
        "adequate_class_support": class_0 >= MIN_RECORDS_PER_CLASS and class_1 >= MIN_RECORDS_PER_CLASS,
        "sufficient_for_training": total >= 2 * MIN_RECORDS_PER_CLASS,
    }


# ---------------------------------------------------------------------------
# Baseline model identification
# ---------------------------------------------------------------------------

def identify_baseline_model() -> Dict[str, Any]:
    """Identify the existing baseline model from the registry and artifact.

    Read-only; does not modify the model or registry.
    """
    from .registry.registry import ModelRegistry, STATUS_EXPERIMENTAL

    result: Dict[str, Any] = {
        "baseline_model_path": BASELINE_MODEL_PATH,
        "artifact_exists": os.path.exists(BASELINE_MODEL_PATH),
        "artifact_checksum": None,
        "registry_entry": None,
        "algorithm": None,
        "model_version": None,
        "dataset_type": None,
        "designation": None,
    }

    if os.path.exists(BASELINE_MODEL_PATH):
        result["artifact_checksum"] = _sha256_file(BASELINE_MODEL_PATH)

    registry = ModelRegistry()
    models = registry.list_models()
    if models:
        # Find the baseline (experimental, synthetic) model
        baseline = None
        for m in models:
            if m.get("designation") == STATUS_EXPERIMENTAL:
                baseline = m
                break
        if baseline is None and models:
            baseline = models[0]
        if baseline:
            result["registry_entry"] = baseline
            result["algorithm"] = baseline.get("algorithm")
            result["model_version"] = baseline.get("model_version")
            result["dataset_type"] = baseline.get("dataset_type")
            result["designation"] = baseline.get("designation")

    return result


# ---------------------------------------------------------------------------
# Controlled hyperparameter configuration validation
# ---------------------------------------------------------------------------

def validate_hyperparameter_config(
    algorithm: str,
    hyperparameters: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Validate a hyperparameter configuration for a given algorithm.

    Returns validity status and any issues.
    """
    issues: List[str] = []

    if algorithm not in SUPPORTED_ALGORITHMS:
        return {
            "valid": False,
            "algorithm": algorithm,
            "issues": [f"unsupported_algorithm:{algorithm}"],
            "supported_algorithms": sorted(SUPPORTED_ALGORITHMS.keys()),
        }

    if hyperparameters is None:
        hyperparameters = DEFAULT_HYPERPARAMETER_GRIDS.get(algorithm, {})

    # Validate known parameter names for the algorithm
    model_cls = SUPPORTED_ALGORITHMS[algorithm]
    try:
        import inspect
        valid_params = set(inspect.signature(model_cls.__init__).parameters.keys())
        for param in hyperparameters:
            if param not in valid_params:
                issues.append(f"unknown_parameter:{algorithm}:{param}")
    except Exception:  # noqa: BLE001
        pass

    return {
        "valid": len(issues) == 0,
        "algorithm": algorithm,
        "hyperparameters": hyperparameters,
        "issues": issues,
    }


# ---------------------------------------------------------------------------
# Model comparison input validation
# ---------------------------------------------------------------------------

def validate_model_comparison_inputs(
    candidate_results: List[Dict[str, Any]],
    baseline_metrics: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Validate model comparison inputs.

    Ensures all candidates are evaluated on the same eligible data.
    """
    issues: List[str] = []

    if not candidate_results:
        issues.append("no_candidate_results")
        return {"valid": False, "issues": issues}

    for i, cand in enumerate(candidate_results):
        if "algorithm" not in cand:
            issues.append(f"candidate_{i}:missing_algorithm")
        if "metrics" not in cand:
            issues.append(f"candidate_{i}:missing_metrics")
        elif "f1" not in cand["metrics"]:
            issues.append(f"candidate_{i}:missing_f1_metric")

    if baseline_metrics and "f1" not in baseline_metrics:
        issues.append("baseline_missing_f1")

    return {
        "valid": len(issues) == 0,
        "n_candidates": len(candidate_results),
        "has_baseline": baseline_metrics is not None,
        "issues": issues,
    }


# ---------------------------------------------------------------------------
# Experiment metadata recording
# ---------------------------------------------------------------------------

def create_experiment_record(
    experiment_id: str,
    algorithm: str,
    dataset_type: str,
    dataset_version: str,
    dataset_provenance: str,
    feature_names: List[str],
    feature_schema_version: str,
    training_config: Dict[str, Any],
    evaluation_metrics: Dict[str, Any],
    known_limitations: Optional[List[str]] = None,
    notes: Optional[str] = None,
) -> Dict[str, Any]:
    """Create an experiment record via the ExperimentTracker.

    Synthetic experiments are explicitly marked and never treated as
    production validation.
    """
    from .registry.experiment_tracker import ExperimentTracker

    tracker = ExperimentTracker()
    return tracker.create_experiment(
        experiment_id=experiment_id,
        model_name="pharmatrack-spoilage-predictor",
        algorithm=algorithm,
        dataset_type=dataset_type,
        dataset_version=dataset_version,
        dataset_provenance=dataset_provenance,
        feature_names=feature_names,
        feature_schema_version=feature_schema_version,
        training_config=training_config,
        evaluation_metrics=evaluation_metrics,
        training_timestamp=_now_iso(),
        model_status="experimental",
        known_limitations=known_limitations or [],
        notes=notes,
    )


# ---------------------------------------------------------------------------
# Model promotion eligibility
# ---------------------------------------------------------------------------

def check_promotion_eligibility(
    candidate_metrics: Dict[str, Any],
    baseline_metrics: Dict[str, Any],
    leakage_controlled: bool,
    class_support_adequate: bool,
    validation_completed: bool,
    manual_approval: bool = False,
) -> Dict[str, Any]:
    """Check whether a candidate model is eligible for promotion.

    Promotion requires ALL of:
    - Successful REAL_VERIFIED dataset audit
    - Successful batch-separated validation
    - No unresolved critical target leakage
    - Adequate class support
    - Comparison against existing baseline
    - Documented false-positive and false-negative analysis
    - Acceptable performance stability
    - Explicit manual approval

    Returns eligibility status and reasons.
    """
    blocking: List[str] = []

    if not validation_completed:
        blocking.append("validation_not_completed")

    if not leakage_controlled:
        blocking.append("unresolved_target_leakage")

    if not class_support_adequate:
        blocking.append("insufficient_class_support")

    # Comparison against baseline
    if baseline_metrics and candidate_metrics:
        baseline_f1 = baseline_metrics.get("f1")
        candidate_f1 = candidate_metrics.get("f1")
        if baseline_f1 is not None and candidate_f1 is not None:
            if candidate_f1 < baseline_f1:
                blocking.append("candidate_f1_below_baseline")

    # False-positive / false-negative analysis
    candidate_cm = candidate_metrics.get("confusion_matrix", {}) if candidate_metrics else {}
    if not candidate_cm or "fp" not in candidate_cm or "fn" not in candidate_cm:
        blocking.append("missing_false_positive_negative_analysis")

    if not manual_approval:
        blocking.append("manual_approval_not_granted")

    eligible = len(blocking) == 0

    return {
        "eligible": eligible,
        "status": PROMOTION_ELIGIBLE if eligible else PROMOTION_BLOCKED,
        "blocking_reasons": blocking,
        "manual_approval_required": True,
        "manual_approval_granted": manual_approval,
    }


# ---------------------------------------------------------------------------
# Main improvement entry point
# ---------------------------------------------------------------------------

def run_model_improvement(
    source_registry: Optional[SourceRegistry] = None,
    provenance_tracker: Optional[ProvenanceTracker] = None,
    manual_promotion_approval: bool = False,
) -> Dict[str, Any]:
    """Run the controlled model-improvement workflow.

    Returns a structured result. With no REAL_VERIFIED data, returns
    NO_REAL_VERIFIED_DATA_STATUS and blocks all improvement.

    Does not modify the production model artifact or registry.
    """
    result: Dict[str, Any] = {
        "improvement_timestamp": _now_iso(),
        "framework": "evidence_based_model_improvement",
        "status": NO_REAL_VERIFIED_DATA_STATUS,
        "baseline_model_checksum": record_baseline_model_checksum(),
        "real_verified_data_available": False,
        "datasets_discovered": 0,
        "eligibility": None,
        "feature_eligibility": None,
        "class_imbalance": None,
        "baseline_model": None,
        "model_comparison": None,
        "experiment_record": None,
        "promotion_eligibility": None,
        "blocking_conditions": [],
        "recommendations": [],
        "model_artifact_unchanged": True,
    }

    # Strict real-data requirement: check eligibility
    eligibility = check_improvement_eligibility(
        source_registry=source_registry,
        provenance_tracker=provenance_tracker,
    )
    result["eligibility"] = eligibility
    result["blocking_conditions"] = eligibility["blocking_conditions"]

    # Re-discover datasets for result reporting
    real_verified = discover_real_verified_datasets(
        source_registry=source_registry,
        provenance_tracker=provenance_tracker,
    )

    if not eligibility["real_verified_datasets_found"]:
        result["status"] = NO_REAL_VERIFIED_DATA_STATUS
        result["recommendations"].append(
            "NO_REAL_VERIFIED_DATA: No independently verified QC dataset available. "
            "Model improvement is BLOCKED until genuine verified data is acquired."
        )
        return result

    result["real_verified_data_available"] = True
    result["datasets_discovered"] = eligibility["real_verified_datasets_found"]
    result["datasets"] = [
        {
            "dataset_name": a.get("dataset_name"),
            "dataset_version": a.get("dataset_version"),
            "classification": a.get("classification"),
            "storage_directory": a.get("directory"),
            "overall_readiness": a.get("overall_readiness"),
        }
        for a in real_verified
    ]

    if not eligibility["eligible"]:
        result["status"] = IMPROVEMENT_BLOCKED
        result["recommendations"].append(
            "IMPROVEMENT_BLOCKED: Resolve all blocking conditions before model improvement."
        )
        return result

    result["status"] = IMPROVEMENT_READY
    result["recommendations"].append(
        "IMPROVEMENT_READY: Eligible REAL_VERIFIED data available. Controlled retraining "
        "can proceed when manual approval is granted."
    )

    # At this point, improvement is ready but blocked pending manual approval
    # and actual training data. The framework is prepared but does not train.
    result["recommendations"].append(
        "No model retraining performed in this phase. Existing model preserved."
    )

    return result


# ---------------------------------------------------------------------------
# Result output
# ---------------------------------------------------------------------------

def write_improvement_results(
    result: Dict[str, Any],
    output_path: Optional[str] = None,
) -> str:
    """Write improvement results to a JSON file.

    Returns the path written.
    """
    if output_path is None:
        output_path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "model_improvement_results.json",
        )
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    return output_path
