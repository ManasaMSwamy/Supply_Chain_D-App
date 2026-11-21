"""Controlled evaluation of experimental spoilage prediction models.

SYNTHETIC DATA ONLY. Labels are rule-derived and do not represent real
pharmaceutical spoilage outcomes. Results must not be claimed as real-world
model accuracy.

This module does not overwrite or retrain the production model artifact
(backend/ml/spoilage_model.joblib).
"""

import json
import os
import warnings
from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.metrics import (accuracy_score, confusion_matrix, f1_score,
                             precision_score, recall_score, roc_auc_score)
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier

SEED = 42
N = 2000
MED_TYPES = ["Vaccine", "Insulin", "Antibiotic", "Biologic"]
FEATURE_COLS = [
    "temperature", "humidity", "min_temp", "max_temp", "min_humidity",
    "max_humidity", "temp_deviation", "humidity_deviation", "duration_outside",
    "medicine_type_Insulin", "medicine_type_Antibiotic", "medicine_type_Biologic",
]

warnings.filterwarnings("ignore")


def generate_synthetic_dataset(n_samples: int = N) -> pd.DataFrame:
    """Regenerate the same synthetic prototype dataset used in training.

    Labels are rule-derived:
      label = 1 if duration_outside > 3 or temp_deviation > 4 or
              humidity_deviation > 10 else 0
    """
    np.random.seed(SEED)
    rows = []
    for _ in range(n_samples):
        mt = np.random.choice(MED_TYPES)
        min_t = {"Vaccine": 2, "Insulin": 2, "Antibiotic": 15, "Biologic": 2}[mt]
        max_t = {"Vaccine": 8, "Insulin": 8, "Antibiotic": 25, "Biologic": 8}[mt]
        min_h = 30.0
        max_h = 60.0
        temp = float(np.random.normal((min_t + max_t) / 2, 3))
        hum = float(np.random.normal(45, 8))
        t_dev = max(0, min_t - temp) + max(0, temp - max_t)
        h_dev = max(0, min_h - hum) + max(0, hum - max_h)
        dur = float(np.random.exponential(2)) if (t_dev > 0 or h_dev > 0) else 0.0
        rows.append(dict(
            medicine_type=mt, temperature=temp, humidity=hum,
            min_temp=min_t, max_temp=max_t, min_humidity=min_h,
            max_humidity=max_h, temp_deviation=t_dev,
            humidity_deviation=h_dev, duration_outside=dur,
        ))
    df = pd.DataFrame(rows)
    df["label"] = ((df["duration_outside"] > 3) | (df["temp_deviation"] > 4) |
                   (df["humidity_deviation"] > 10)).astype(int)
    df = pd.get_dummies(df, columns=["medicine_type"], drop_first=True)
    for col in FEATURE_COLS:
        if col not in df.columns:
            df[col] = 0
    return df[FEATURE_COLS + ["label"]]


def _metrics(y_true, y_pred, y_proba) -> Dict[str, Any]:
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    return {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "precision": float(precision_score(y_true, y_pred, zero_division=0)),
        "recall": float(recall_score(y_true, y_pred, zero_division=0)),
        "f1": float(f1_score(y_true, y_pred, zero_division=0)),
        "roc_auc": float(roc_auc_score(y_true, y_proba)),
        "confusion_matrix": {
            "tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp),
        },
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


def evaluate_model(name: str, model, Xtr, ytr, Xte, yte, scale: bool = False) -> Dict[str, Any]:
    if scale:
        scaler = StandardScaler()
        Xtr_s = scaler.fit_transform(Xtr)
        Xte_s = scaler.transform(Xte)
        model.fit(Xtr_s, ytr)
        pred = model.predict(Xte_s)
        proba = model.predict_proba(Xte_s)[:, 1]
    else:
        model.fit(Xtr, ytr)
        pred = model.predict(Xte)
        proba = model.predict_proba(Xte)[:, 1]
    metrics = _metrics(yte, pred, proba)
    metrics["n_train"] = int(len(ytr))
    metrics["n_test"] = int(len(yte))
    metrics["scale"] = scale
    return metrics


def run_evaluation() -> Dict[str, Any]:
    df = generate_synthetic_dataset(N)
    X = df[FEATURE_COLS]
    y = df["label"]

    # Batch-level leakage check: synthetic data has no batch_id column, so
    # group-based splitting is impossible. This limitation is reported.
    has_batch_id = "batch_id" in df.columns
    batch_leakage_prevented = False
    leakage_note = (
        "No batch_id column exists in the synthetic dataset, so batch-level "
        "group splitting cannot be applied. Random stratified split is used "
        "instead; records from the same logical batch cannot be isolated."
    )

    Xtr, Xte, ytr, yte = train_test_split(
        X, y, test_size=0.25, random_state=SEED, stratify=y
    )

    # Duplicate detection across splits
    tr_keys = set(map(tuple, Xtr.values))
    te_keys = set(map(tuple, Xte.values))
    duplicate_rows_across_splits = len(tr_keys & te_keys)

    models = {
        "logistic_regression": (LogisticRegression(max_iter=1000, random_state=SEED), True),
        "decision_tree": (DecisionTreeClassifier(random_state=SEED), False),
        "random_forest": (RandomForestClassifier(n_estimators=200, random_state=SEED), False),
    }

    results = {}
    for name, (model, scale) in models.items():
        results[name] = evaluate_model(name, model, Xtr, ytr, Xte, yte, scale=scale)

    # Reproducibility check: rerun with same seed
    Xtr2, Xte2, ytr2, yte2 = train_test_split(
        X, y, test_size=0.25, random_state=SEED, stratify=y
    )
    reproducible = (
        Xtr.equals(Xtr2) and Xte.equals(Xte2) and ytr.equals(ytr2) and yte.equals(yte2)
    )

    # Best by F1 (selection NOT based on test set for production; reported only)
    best_name = max(results, key=lambda n: results[n]["f1"])

    class_distribution = {
        "class_0": int((y == 0).sum()),
        "class_1": int((y == 1).sum()),
        "total": int(len(y)),
    }

    # Target leakage analysis
    leakage_flags = []
    if not has_batch_id:
        leakage_flags.append("No batch_id: batch-level leakage prevention not possible")
    # duration_outside is a direct component of the label rule -> strong leakage
    leakage_flags.append(
        "duration_outside is a direct input to the rule-derived label; "
        "models can trivially learn the label from this feature"
    )
    leakage_flags.append(
        "temp_deviation and humidity_deviation are derived from the same "
        "limits used to generate labels -> target leakage"
    )

    report = {
        "synthetic_prototype": True,
        "n_samples": N,
        "class_distribution": class_distribution,
        "split_method": "stratified random train/test (test_size=0.25)",
        "seed": SEED,
        "has_batch_id": has_batch_id,
        "batch_level_leakage_prevented": batch_leakage_prevented,
        "leakage_note": leakage_note,
        "duplicate_rows_across_splits": int(duplicate_rows_across_splits),
        "reproducible_with_same_seed": bool(reproducible),
        "results": results,
        "best_experimental_model_by_f1": best_name,
        "leakage_flags": leakage_flags,
        "limitations": [
            "Labels are rule-derived, not real pharmaceutical spoilage outcomes",
            "duration_outside directly determines the label -> target leakage",
            "No batch_id column -> batch-level leakage prevention not possible",
            "Perfect scores likely reflect rule memorization, not real-world performance",
            "Real-world validation requires verified spoilage labels",
        ],
    }
    return report


if __name__ == "__main__":
    report = run_evaluation()
    print(json.dumps(report, indent=2))
