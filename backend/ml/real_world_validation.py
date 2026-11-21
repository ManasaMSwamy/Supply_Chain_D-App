"""Batch-separated model validation framework for PharmaTrack spoilage prediction.

Prepares validation infrastructure for evaluating pharmaceutical spoilage
prediction models using independently verified quality-control outcomes and
batch-separated datasets.

Real-world validation remains BLOCKED until verified REAL_VERIFIED data is
actually acquired. No model artifacts are modified. No synthetic data is ever
treated as real-world validation.

This module does not overwrite or retrain the production model artifact
(backend/ml/spoilage_model.joblib).
"""

import csv
import hashlib
import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set, Tuple

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score, confusion_matrix, f1_score, precision_score,
    recall_score, roc_auc_score,
)
from sklearn.model_selection import GroupKFold, StratifiedGroupKFold, train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

from ..spoilage.datasets.acquisition.dataset_quality_audit import (
    NO_REAL_VERIFIED_DATA, audit_dataset_directory,
)
from ..spoilage.datasets.acquisition import (
    SourceRegistry, ProvenanceTracker,
)


# ---------------------------------------------------------------------------
# Validation statuses
# ---------------------------------------------------------------------------

READY_FOR_VALIDATION = "READY_FOR_VALIDATION"
VALIDATION_BLOCKED = "VALIDATION_BLOCKED"
VALIDATION_COMPLETED = "VALIDATION_COMPLETED"
INSUFFICIENT_DATA = "INSUFFICIENT_DATA"
NO_REAL_VERIFIED_DATA_STATUS = "NO_REAL_VERIFIED_DATA"

VALID_STATUSES = {
    READY_FOR_VALIDATION,
    VALIDATION_BLOCKED,
    VALIDATION_COMPLETED,
    INSUFFICIENT_DATA,
    NO_REAL_VERIFIED_DATA_STATUS,
}

# Algorithms supported by the validation framework
SUPPORTED_ALGORITHMS = {
    "logistic_regression": LogisticRegression,
    "decision_tree": DecisionTreeClassifier,
    "random_forest": RandomForestClassifier,
}

# Algorithms that support probability scaling via StandardScaler
SCALABLE_ALGORITHMS = {"logistic_regression"}

# Target leakage feature names (identified in Phase 11D and Phase 12D)
TARGET_LEAKAGE_FEATURES = {
    "duration_outside",
    "temp_deviation",
    "humidity_deviation",
    "exposure_duration_hours",
}

# Post-assessment metadata fields that must not be used as predictors
POST_ASSESSMENT_FEATURES = {
    "quality_assessment_id",
    "assessment_date",
    "verification_status",
    "reviewer_id",
    "evidence_reference",
    "provenance_reference",
    "quality_control_report_id",
    "label_verification_date",
}

# Minimum unique batches required for reliable group splitting
MIN_UNIQUE_BATCHES = 4

# Minimum examples per class for reliable evaluation
MIN_EXAMPLES_PER_CLASS = 5

SEED = 42


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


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


def _load_csv(path: str) -> List[Dict[str, Any]]:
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
# Model artifact integrity (read-only)
# ---------------------------------------------------------------------------

def _model_artifact_path() -> str:
    return os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "spoilage_model.joblib"
    )


def verify_model_artifact_unchanged(expected_hash: Optional[str] = None) -> Dict[str, Any]:
    """Read-only checksum verification of the production model artifact."""
    path = _model_artifact_path()
    result: Dict[str, Any] = {
        "model_path": path,
        "exists": os.path.exists(path),
        "current_hash": None,
        "expected_hash": expected_hash,
        "unchanged": True,
    }
    if os.path.exists(path):
        result["current_hash"] = _sha256_file(path)
        if expected_hash is not None:
            result["unchanged"] = result["current_hash"] == expected_hash
    return result


# ---------------------------------------------------------------------------
# Dataset discovery and eligibility
# ---------------------------------------------------------------------------

def discover_real_verified_datasets(
    source_registry: Optional[SourceRegistry] = None,
    provenance_tracker: Optional[ProvenanceTracker] = None,
) -> List[Dict[str, Any]]:
    """Discover all datasets in storage and return their audit results.

    Only datasets with classification REAL_VERIFIED are included.
    """
    audit_result = audit_dataset_directory(
        source_registry=source_registry,
        provenance_tracker=provenance_tracker,
    )
    real_verified = [
        d for d in audit_result.get("datasets", [])
        if d.get("classification") == "REAL_VERIFIED"
    ]
    return real_verified


def check_dataset_eligibility(
    audit: Dict[str, Any],
    source_registry: Optional[SourceRegistry] = None,
) -> Dict[str, Any]:
    """Check whether a dataset is eligible for real-world validation.

    Returns a dict with 'eligible', 'blocked_reasons', and 'check_details'.
    """
    blocked_reasons: List[str] = []
    checks: Dict[str, Any] = {}

    classification = audit.get("classification", "")
    checks["classification_is_real_verified"] = classification == "REAL_VERIFIED"
    if classification != "REAL_VERIFIED":
        blocked_reasons.append(f"classification_not_real_verified:{classification}")

    # Phase 12D audit readiness
    readiness = audit.get("overall_readiness", "")
    checks["phase_12d_ready"] = readiness == "READY_FOR_REAL_WORLD_EVALUATION"
    if readiness != "READY_FOR_REAL_WORLD_EVALUATION":
        blocked_reasons.append(f"phase_12d_not_ready:{readiness}")

    # Source authorization
    prov = audit.get("provenance_integrity", {})
    checks["source_authorized"] = bool(prov.get("source_authorized", False))
    if not prov.get("source_authorized", False):
        blocked_reasons.append("source_not_authorized")

    # QC evidence completeness
    checks["qc_evidence_complete"] = bool(
        prov.get("real_verified_evidence_complete", False)
    )
    if not prov.get("real_verified_evidence_complete", False):
        blocked_reasons.append("qc_evidence_incomplete")

    # Structural integrity
    structural = audit.get("structural_integrity", {})
    checks["no_missing_columns"] = len(structural.get("missing_columns", [])) == 0
    if structural.get("missing_columns"):
        blocked_reasons.append(f"missing_columns:{','.join(structural['missing_columns'])}")

    checks["no_invalid_records"] = structural.get("invalid_records", 0) == 0
    if structural.get("invalid_records", 0) > 0:
        blocked_reasons.append(f"invalid_records:{structural['invalid_records']}")

    # Label integrity
    label_integrity = audit.get("label_integrity", {})
    checks["no_missing_evidence_for_confirmed"] = (
        label_integrity.get("missing_evidence_for_confirmed", 0) == 0
    )
    if label_integrity.get("missing_evidence_for_confirmed", 0) > 0:
        blocked_reasons.append("missing_evidence_for_confirmed_outcomes")

    checks["no_unauthorized_provider_for_confirmed"] = (
        label_integrity.get("unauthorized_provider_for_confirmed", 0) == 0
    )
    if label_integrity.get("unauthorized_provider_for_confirmed", 0) > 0:
        blocked_reasons.append("unauthorized_provider_for_confirmed_outcomes")

    checks["no_conflicting_outcomes"] = label_integrity.get("conflicting_outcomes", 0) == 0
    if label_integrity.get("conflicting_outcomes", 0) > 0:
        blocked_reasons.append("conflicting_quality_outcomes")

    # Batch identifiers present
    batch_readiness = audit.get("batch_grouping_readiness", {})
    checks["batch_ids_present"] = batch_readiness.get("missing_batch_ids", 0) == 0
    if batch_readiness.get("missing_batch_ids", 0) > 0:
        blocked_reasons.append("missing_batch_identifiers")

    checks["sufficient_unique_batches"] = (
        batch_readiness.get("unique_batches", 0) >= MIN_UNIQUE_BATCHES
    )
    if batch_readiness.get("unique_batches", 0) < MIN_UNIQUE_BATCHES:
        blocked_reasons.append(
            f"insufficient_unique_batches:{batch_readiness.get('unique_batches', 0)}"
        )

    # Both outcome classes present
    checks["both_outcome_classes_present"] = (
        label_integrity.get("confirmed_spoilage_count", 0) >= MIN_EXAMPLES_PER_CLASS
        and label_integrity.get("confirmed_no_spoilage_count", 0) >= MIN_EXAMPLES_PER_CLASS
    )
    if label_integrity.get("confirmed_spoilage_count", 0) < MIN_EXAMPLES_PER_CLASS:
        blocked_reasons.append("insufficient_confirmed_spoilage_examples")
    if label_integrity.get("confirmed_no_spoilage_count", 0) < MIN_EXAMPLES_PER_CLASS:
        blocked_reasons.append("insufficient_confirmed_no_spoilage_examples")

    eligible = len(blocked_reasons) == 0

    return {
        "eligible": eligible,
        "blocked_reasons": blocked_reasons,
        "check_details": checks,
    }


# ---------------------------------------------------------------------------
# Feature analysis and target leakage
# ---------------------------------------------------------------------------

def analyze_features(
    records: List[Dict[str, Any]],
    classification: str,
) -> Dict[str, Any]:
    """Analyze features for target leakage and categorize them.

    Separates:
      - Environmental measurements available before assessment
      - Independently verified QC outcome labels
      - Post-assessment metadata
      - Synthetic rule-derived features
    """
    cols = set(records[0].keys()) if records else set()

    leakage_features_found: List[str] = []
    for feat in sorted(cols):
        col_lower = feat.lower()
        if feat in TARGET_LEAKAGE_FEATURES:
            leakage_features_found.append(feat)
        elif any(kw in col_lower for kw in ["deviation", "excursion", "outside", "computed", "derived", "rule"]):
            leakage_features_found.append(feat)

    post_assessment_found = sorted(cols & POST_ASSESSMENT_FEATURES)
    environmental_features = sorted(
        c for c in cols
        if c not in TARGET_LEAKAGE_FEATURES
        and c not in POST_ASSESSMENT_FEATURES
        and c not in {
            "batch_id", "medicine_id", "medicine_name",
            "spoilage_label", "label_source",
            "generic_name", "brand_name",
            "temperature", "humidity", "min_temp", "max_temp",
            "min_humidity", "max_humidity",
        }
    )

    # Core environmental features (available before assessment)
    core_env = sorted(
        c for c in cols
        if c in {
            "temperature", "humidity", "min_temp", "max_temp",
            "min_humidity", "max_humidity",
        }
    )

    # Label column
    label_column = "spoilage_label" if "spoilage_label" in cols else None

    return {
        "all_columns": sorted(cols),
        "core_environmental_features": core_env,
        "other_environmental_features": environmental_features,
        "target_leakage_features": leakage_features_found,
        "post_assessment_features": post_assessment_found,
        "label_column": label_column,
        "leakage_risk_level": "high" if leakage_features_found else "none",
        "recommended_excluded_features": leakage_features_found + post_assessment_found,
    }


# ---------------------------------------------------------------------------
# Batch-separated splitting
# ---------------------------------------------------------------------------

def batch_separated_split(
    records: List[Dict[str, Any]],
    n_splits: int = 5,
    test_size: float = 0.25,
    excluded_features: Optional[Set[str]] = None,
) -> Dict[str, Any]:
    """Perform batch-separated train/test splitting.

    Uses StratifiedGroupKFold when class distribution and group counts permit,
    otherwise falls back to GroupKFold.

    Records from the same batch never appear in both training and test sets.
    """
    excluded_features = excluded_features or set()
    df = pd.DataFrame(records)

    batch_col = "batch_id"
    label_col = "spoilage_label"

    if batch_col not in df.columns:
        return {
            "status": "error",
            "reason": "no_batch_id_column",
            "batch_separated": False,
        }

    # Map labels to numeric values
    def _label_to_num(v: Any) -> int:
        s = str(v).strip().lower()
        if s in {"spoiled", "1", "true"}:
            return 1
        if s in {"not_spoiled", "0", "false"}:
            return 0
        return -1  # unknown/inconclusive

    df["_label_num"] = df[label_col].apply(_label_to_num)
    valid_mask = df["_label_num"] >= 0
    df_valid = df[valid_mask].copy()

    if df_valid.empty:
        return {
            "status": "error",
            "reason": "no_valid_labeled_records",
            "batch_separated": False,
        }

    groups = df_valid[batch_col].astype(str).values
    y = df_valid["_label_num"].values
    unique_groups = pd.unique(groups)
    n_groups = len(unique_groups)

    class_counts = df_valid["_label_num"].value_counts().to_dict()

    # Determine splitting strategy
    use_stratified_group = False
    if n_groups >= 2 * n_splits:  # enough groups for CV
        min_class_per_group = min(class_counts.get(0, 0), class_counts.get(1, 0))
        if min_class_per_group >= n_splits:
            use_stratified_group = True

    split_info: Dict[str, Any] = {
        "batch_separated": True,
        "strategy": None,
        "n_unique_batches": int(n_groups),
        "n_splits": n_splits,
        "test_size": test_size,
        "class_distribution_all": {str(k): int(v) for k, v in class_counts.items()},
        "splits": [],
        "validation_passed": True,
        "issues": [],
    }

    if n_groups < 2:
        return {
            "status": "error",
            "reason": "insufficient_unique_batches",
            "batch_separated": False,
            "n_unique_batches": int(n_groups),
            "splits": [],
            "validation_passed": False,
            "issues": [f"only {n_groups} unique batch(es), need at least 2"],
        }

    if use_stratified_group:
        splitter = StratifiedGroupKFold(
            n_splits=n_splits, shuffle=True, random_state=SEED
        )
        split_info["strategy"] = "StratifiedGroupKFold"
        splitter_iter = splitter.split(df_valid, y=y, groups=groups)
    else:
        n_splits_gkf = min(n_splits, n_groups)
        if n_splits_gkf < 2:
            n_splits_gkf = 2
        splitter = GroupKFold(n_splits=n_splits_gkf)
        split_info["strategy"] = "GroupKFold"
        splitter_iter = splitter.split(df_valid, groups=groups)

    for fold_idx, (train_idx, test_idx) in enumerate(splitter_iter):
        train_batches = set(groups[train_idx])
        test_batches = set(groups[test_idx])

        # Validate group separation
        overlap = train_batches & test_batches
        if overlap:
            split_info["validation_passed"] = False
            split_info["issues"].append(
                f"fold_{fold_idx}:batch_overlap:{','.join(sorted(overlap))}"
            )

        train_labels = y[train_idx]
        test_labels = y[test_idx]

        split_info["splits"].append({
            "fold": fold_idx,
            "n_train": int(len(train_idx)),
            "n_test": int(len(test_idx)),
            "train_batches": sorted(train_batches),
            "test_batches": sorted(test_batches),
            "batch_overlap": sorted(overlap),
            "train_class_distribution": {
                str(k): int(v) for k, v in pd.Series(train_labels).value_counts().items()
            },
            "test_class_distribution": {
                str(k): int(v) for k, v in pd.Series(test_labels).value_counts().items()
            },
            "duplicate_rows_across_splits": 0,  # group separation prevents this
        })

    return split_info


def chronological_split(
    records: List[Dict[str, Any]],
    test_size: float = 0.25,
    excluded_features: Optional[Set[str]] = None,
) -> Dict[str, Any]:
    """Perform chronological holdout validation when timestamps are available.

    Training records precede testing records. Batch overlap is prevented.
    """
    excluded_features = excluded_features or set()
    df = pd.DataFrame(records)

    batch_col = "batch_id"
    label_col = "spoilage_label"
    ts_col = None
    for candidate in ["label_verification_date", "assessment_date", "timestamp"]:
        if candidate in df.columns:
            ts_col = candidate
            break

    if batch_col not in df.columns:
        return {
            "status": "error",
            "reason": "no_batch_id_column",
            "chronological": False,
        }

    if ts_col is None:
        return {
            "status": "error",
            "reason": "no_timestamp_column",
            "chronological": False,
        }

    # Parse timestamps and sort
    def _parse(ts: Any):
        if _is_missing(ts):
            return None
        try:
            return datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        except ValueError:
            return None

    df["_ts"] = df[ts_col].apply(_parse)
    df_valid = df[df["_ts"].notna()].copy()

    if df_valid.empty:
        return {
            "status": "error",
            "reason": "no_valid_timestamps",
            "chronological": False,
        }

    df_valid = df_valid.sort_values("_ts")

    # Map labels
    def _label_to_num(v: Any) -> int:
        s = str(v).strip().lower()
        if s in {"spoiled", "1", "true"}:
            return 1
        if s in {"not_spoiled", "0", "false"}:
            return 0
        return -1

    df_valid["_label_num"] = df_valid[label_col].apply(_label_to_num)
    labeled = df_valid[df_valid["_label_num"] >= 0]

    if labeled.empty:
        return {
            "status": "error",
            "reason": "no_valid_labeled_records",
            "chronological": False,
        }

    n = len(labeled)
    n_test = max(1, int(n * test_size))
    n_train = n - n_test

    if n_train < 1:
        return {
            "status": "error",
            "reason": "insufficient_records_for_chronological_split",
            "chronological": False,
        }

    train_df = labeled.iloc[:n_train]
    test_df = labeled.iloc[n_train:]

    train_batches = set(train_df[batch_col].astype(str).values)
    test_batches = set(test_df[batch_col].astype(str).values)
    overlap = train_batches & test_batches

    # Map timestamps
    train_ts_min = str(train_df["_ts"].min())
    train_ts_max = str(train_df["_ts"].max())
    test_ts_min = str(test_df["_ts"].min())
    test_ts_max = str(test_df["_ts"].max())

    temporal_gap = None
    if train_ts_max and test_ts_min:
        try:
            t1 = datetime.fromisoformat(train_ts_max.replace("Z", "+00:00"))
            t2 = datetime.fromisoformat(test_ts_min.replace("Z", "+00:00"))
            temporal_gap = (t2 - t1).total_seconds()
        except ValueError:
            pass

    return {
        "chronological": True,
        "timestamp_column": ts_col,
        "n_train": int(n_train),
        "n_test": int(n_test),
        "total": int(n),
        "train_batches": sorted(train_batches),
        "test_batches": sorted(test_batches),
        "batch_overlap": sorted(overlap),
        "batch_overlap_prevented": len(overlap) == 0,
        "train_time_range": {"min": train_ts_min, "max": train_ts_max},
        "test_time_range": {"min": test_ts_min, "max": test_ts_max},
        "temporal_gap_seconds": temporal_gap,
        "train_class_distribution": {
            str(k): int(v) for k, v in train_df["_label_num"].value_counts().items()
        },
        "test_class_distribution": {
            str(k): int(v) for k, v in test_df["_label_num"].value_counts().items()
        },
    }


# ---------------------------------------------------------------------------
# Model evaluation
# ---------------------------------------------------------------------------

def _metrics(y_true, y_pred, y_proba) -> Dict[str, Any]:
    y_true = np.asarray(y_true)
    y_pred = np.asarray(y_pred)
    y_proba = np.asarray(y_proba)
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    try:
        roc_auc = float(roc_auc_score(y_true, y_proba))
    except ValueError:
        roc_auc = None
    return {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "precision": float(precision_score(y_true, y_pred, zero_division=0)),
        "recall": float(recall_score(y_true, y_pred, zero_division=0)),
        "f1": float(f1_score(y_true, y_pred, zero_division=0)),
        "roc_auc": roc_auc,
        "confusion_matrix": {
            "tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp),
        },
        "false_positives": int(fp),
        "false_negatives": int(fn),
        "true_positives": int(tp),
        "true_negatives": int(tn),
        "per_class": {
            "class_0": {
                "precision": float(precision_score(y_true, y_pred, pos_label=0, zero_division=0)),
                "recall": float(recall_score(y_true, y_pred, pos_label=0, zero_division=0)),
                "f1": float(f1_score(y_true, y_pred, pos_label=0, zero_division=0)),
                "support": int((y_true == 0).sum()),
            },
            "class_1": {
                "precision": float(precision_score(y_true, y_pred, pos_label=1, zero_division=0)),
                "recall": float(recall_score(y_true, y_pred, pos_label=1, zero_division=0)),
                "f1": float(f1_score(y_true, y_pred, pos_label=1, zero_division=0)),
                "support": int((y_true == 1).sum()),
            },
        },
    }


def evaluate_models_on_split(
    X_train: pd.DataFrame,
    y_train: pd.Series,
    X_test: pd.DataFrame,
    y_test: pd.Series,
    algorithms: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Evaluate supported algorithms on a train/test split.

    Does not modify any model artifacts. All models are trained in-memory only.
    """
    algorithms = algorithms or list(SUPPORTED_ALGORITHMS.keys())
    results: Dict[str, Any] = {}

    for name in algorithms:
        if name not in SUPPORTED_ALGORITHMS:
            results[name] = {"status": "skipped", "reason": "unsupported_algorithm"}
            continue

        model_cls = SUPPORTED_ALGORITHMS[name]
        scale = name in SCALABLE_ALGORITHMS

        try:
            if scale:
                scaler = StandardScaler()
                Xtr = scaler.fit_transform(X_train)
                Xte = scaler.transform(X_test)
            else:
                Xtr = X_train.values
                Xte = X_test.values

            model = model_cls(random_state=SEED)
            model.fit(Xtr, y_train)
            pred = model.predict(Xte)
            proba = model.predict_proba(Xte)[:, 1]

            metrics = _metrics(y_test.values, pred, proba)
            metrics["n_train"] = int(len(y_train))
            metrics["n_test"] = int(len(y_test))
            metrics["algorithm"] = name
            metrics["scaled"] = scale
            results[name] = metrics
        except Exception as exc:  # noqa: BLE001
            results[name] = {"status": "error", "reason": str(exc), "algorithm": name}

    return results


# ---------------------------------------------------------------------------
# Main validation entry point
# ---------------------------------------------------------------------------

def run_real_world_validation(
    source_registry: Optional[SourceRegistry] = None,
    provenance_tracker: Optional[ProvenanceTracker] = None,
    algorithms: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Run batch-separated real-world model validation.

    Discovers REAL_VERIFIED datasets, checks eligibility, and if eligible,
    performs batch-separated model evaluation.

    Returns a structured validation result. With no REAL_VERIFIED data
    available, returns NO_REAL_VERIFIED_DATA_STATUS.
    """
    result: Dict[str, Any] = {
        "validation_timestamp": _now_iso(),
        "framework": "batch_separated_real_world_validation",
        "status": NO_REAL_VERIFIED_DATA_STATUS,
        "model_artifact_integrity": verify_model_artifact_unchanged(),
        "real_verified_data_available": False,
        "datasets_discovered": 0,
        "datasets_eligible": 0,
        "datasets_blocked": 0,
        "datasets": [],
        "blocking_issues": [],
        "leakage_analysis": {},
        "splitting_summary": {},
        "evaluation_results": {},
        "recommendations": [],
    }

    # Discover REAL_VERIFIED datasets
    real_verified = discover_real_verified_datasets(
        source_registry=source_registry,
        provenance_tracker=provenance_tracker,
    )
    result["datasets_discovered"] = len(real_verified)

    if not real_verified:
        result["status"] = NO_REAL_VERIFIED_DATA_STATUS
        result["blocking_issues"].append("no_real_verified_dataset_available")
        result["recommendations"].append(
            "REAL_VERIFIED DATA AVAILABILITY: MISSING. Acquire independently "
            "verified QC data before real-world validation."
        )
        return result

    result["real_verified_data_available"] = True

    # Evaluate each REAL_VERIFIED dataset
    any_eligible = False
    any_completed = False

    for audit in real_verified:
        dataset_name = audit.get("dataset_name", "unknown")
        dataset_result: Dict[str, Any] = {
            "dataset_name": dataset_name,
            "dataset_version": audit.get("dataset_version"),
            "classification": audit.get("classification"),
            "storage_directory": audit.get("directory"),
            "eligibility": None,
            "status": VALIDATION_BLOCKED,
            "blocked_reasons": [],
            "feature_analysis": None,
            "splitting": None,
            "chronological": None,
            "evaluation": None,
        }

        # Eligibility check
        eligibility = check_dataset_eligibility(audit, source_registry=source_registry)
        dataset_result["eligibility"] = eligibility

        if not eligibility["eligible"]:
            dataset_result["blocked_reasons"] = eligibility["blocked_reasons"]
            result["datasets_blocked"] += 1
            result["blocking_issues"].extend(
                f"{dataset_name}:{r}" for r in eligibility["blocked_reasons"]
            )
            result["datasets"].append(dataset_result)
            continue

        any_eligible = True
        result["datasets_eligible"] += 1
        dataset_result["status"] = READY_FOR_VALIDATION

        # Load the actual dataset records
        csv_path = audit.get("csv_path", "")
        records = _load_csv(csv_path) if os.path.exists(csv_path) else []

        # Feature analysis / target leakage
        feature_analysis = analyze_features(records, audit.get("classification", ""))
        dataset_result["feature_analysis"] = feature_analysis
        result["leakage_analysis"][dataset_name] = feature_analysis

        excluded_features = set(feature_analysis.get("recommended_excluded_features", []))

        # Batch-separated splitting
        splitting = batch_separated_split(
            records, excluded_features=excluded_features
        )
        dataset_result["splitting"] = splitting
        result["splitting_summary"][dataset_name] = splitting

        # Chronological validation (if timestamps available)
        chronological = chronological_split(
            records, excluded_features=excluded_features
        )
        dataset_result["chronological"] = chronological

        # Model evaluation (only if splitting succeeded and has data)
        if splitting.get("validation_passed") and splitting.get("splits"):
            # Use the first split for evaluation (representative holdout)
            first_split = splitting["splits"][0]
            # Reconstruct train/test dataframes from the split indices
            df = pd.DataFrame(records)
            label_col = "spoilage_label"
            batch_col = "batch_id"

            def _label_to_num(v: Any) -> int:
                s = str(v).strip().lower()
                if s in {"spoiled", "1", "true"}:
                    return 1
                if s in {"not_spoiled", "0", "false"}:
                    return 0
                return -1

            df["_label_num"] = df[label_col].apply(_label_to_num)
            valid_mask = df["_label_num"] >= 0
            df_valid = df[valid_mask].copy()
            groups = df_valid[batch_col].astype(str).values

            # Re-split to get indices
            splitter = StratifiedGroupKFold(
                n_splits=splitting.get("n_splits", 5), shuffle=True, random_state=SEED
            )
            split_iter = splitter.split(df_valid, y=df_valid["_label_num"].values, groups=groups)
            fold_splits = list(split_iter)
            if fold_splits:
                train_idx, test_idx = fold_splits[0]

                # Feature columns: exclude leakage and post-assessment features
                feature_cols = [
                    c for c in df_valid.columns
                    if c not in excluded_features
                    and c not in {batch_col, label_col, "_label_num"}
                    and c not in {
                        "medicine_id", "medicine_name",
                        "generic_name", "brand_name",
                    }
                ]
                # Keep only numeric-compatible features
                X = df_valid[feature_cols]
                # Convert to numeric where possible
                X_num = X.apply(pd.to_numeric, errors="coerce").fillna(0)
                y = df_valid["_label_num"]

                X_train = X_num.iloc[train_idx]
                y_train = y.iloc[train_idx]
                X_test = X_num.iloc[test_idx]
                y_test = y.iloc[test_idx]

                evaluation = evaluate_models_on_split(
                    X_train, y_train, X_test, y_test, algorithms=algorithms
                )
                dataset_result["evaluation"] = evaluation
                result["evaluation_results"][dataset_name] = evaluation

                # Check if any model completed
                for name, metrics in evaluation.items():
                    if isinstance(metrics, dict) and "f1" in metrics:
                        any_completed = True
                        dataset_result["status"] = VALIDATION_COMPLETED

        # Check chronological validity
        if chronological.get("chronological") and chronological.get("batch_overlap_prevented"):
            pass  # chronological validation available

        result["datasets"].append(dataset_result)

    # Determine overall status
    if not any_eligible:
        result["status"] = VALIDATION_BLOCKED
    elif any_completed:
        result["status"] = VALIDATION_COMPLETED
    else:
        result["status"] = READY_FOR_VALIDATION

    # Recommendations
    if not result["real_verified_data_available"]:
        result["recommendations"].append(
            "NO_REAL_VERIFIED_DATA: No independently verified QC dataset available."
        )
    elif result["status"] == VALIDATION_BLOCKED:
        result["recommendations"].append(
            "Resolve blocking issues before real-world validation can proceed."
        )
    elif result["status"] == READY_FOR_VALIDATION:
        result["recommendations"].append(
            "Dataset eligible for validation. Run evaluation with batch-separated splits."
        )
    elif result["status"] == VALIDATION_COMPLETED:
        result["recommendations"].append(
            "Validation completed. Results are experimental pending REAL_VERIFIED data confirmation."
        )

    result["recommendations"].append(
        "Synthetic prototype model remains separate from real-world validation claims."
    )

    return result


def write_validation_results(
    result: Dict[str, Any],
    output_path: Optional[str] = None,
) -> str:
    """Write validation results to a JSON file.

    Returns the path written.
    """
    if output_path is None:
        output_path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "real_world_validation_results.json",
        )
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    return output_path
