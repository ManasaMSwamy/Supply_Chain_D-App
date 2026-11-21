"""Explainable AI module for the experimental spoilage prediction model.

EXPERIMENTAL TRANSPARENCY ONLY. Explanations describe model behavior on
synthetic rule-derived data and do not constitute proof of actual medicine
spoilage.

This module does not change model predictions and does not modify the
production model artifact (backend/ml/spoilage_model.joblib).
"""

import os
from typing import Any, Dict, List, Optional

import joblib
import numpy as np
import pandas as pd

from .spoilage_predictor import load_model, MODEL_VERSION, predict as _predict

# Features identified in Phase 11D as potential target-leakage sources
LEAKAGE_FEATURES = {"duration_outside", "temp_deviation", "humidity_deviation"}

MODEL_TYPE_MAP = {
    "DecisionTreeClassifier": "Decision Tree",
    "RandomForestClassifier": "Random Forest",
    "LogisticRegression": "Logistic Regression",
}

# Threshold bands used by spoilage_predictor.predict for risk category
LOW_THRESHOLD = 0.33
HIGH_THRESHOLD = 0.66


def _feature_importances(model) -> Optional[List[float]]:
    if hasattr(model, "feature_importances_"):
        return [float(v) for v in model.feature_importances_]
    if hasattr(model, "coef_"):
        coef = model.coef_
        if coef.ndim == 1:
            return [float(abs(v)) for v in coef]
        return [float(abs(v)) for v in coef[0]]
    return None


def _prediction_contributions(model, feature_names: List[str], X_row) -> List[Dict[str, Any]]:
    """Approximate per-feature contribution for a single prediction.

    For tree-based models, this uses feature_importances_ scaled by the
    deviation of each feature value from zero as a simple proxy for
    influence. For linear models, uses coefficient * value.
    This is an approximation, not a mathematically rigorous attribution.
    """
    model_type = type(model).__name__
    contributions = []
    importances = _feature_importances(model)

    for i, name in enumerate(feature_names):
        try:
            value = float(X_row[0, i]) if hasattr(X_row, "shape") else float(X_row[i])
        except (IndexError, TypeError, ValueError):
            value = 0.0
        imp = importances[i] if importances else 0.0

        if model_type in ("DecisionTreeClassifier", "RandomForestClassifier"):
            # Tree models: contribution proxy = importance * normalized magnitude
            contribution = imp * (abs(value) if abs(value) > 0 else 0.0)
            direction = "increases_risk" if (imp > 0 and value > 0) else ("decreases_risk" if imp > 0 and value < 0 else "neutral")
        elif model_type == "LogisticRegression":
            coef = model.coef_[0] if model.coef_.ndim > 1 else model.coef_
            contribution = float(coef[i]) * value
            direction = "increases_risk" if contribution > 0 else ("decreases_risk" if contribution < 0 else "neutral")
        else:
            contribution = imp * abs(value)
            direction = "neutral"

        contributions.append({
            "feature": name,
            "value": round(value, 4),
            "importance": round(float(imp), 6),
            "contribution": round(float(contribution), 6),
            "direction": direction,
            "potential_leakage_feature": name in LEAKAGE_FEATURES,
        })

    contributions.sort(key=lambda x: abs(x["contribution"]), reverse=True)
    return contributions


def explain_prediction(features: Dict[str, Any]) -> Dict[str, Any]:
    """Generate an explanation for a single prediction.

    Args:
        features: Raw input features dict (same schema as spoilage_predictor.predict).

    Returns:
        Structured explanation dictionary.
    """
    bundle = load_model()
    model = bundle["model"]
    scaler = bundle["scaler"]
    cols = bundle["features"]
    model_type = type(model).__name__

    # Build feature row using same preprocessing as predictor
    row = {c: 0 for c in cols}
    for k, v in features.items():
        if k in row:
            row[k] = v
    mt = features.get("medicine_type")
    if mt:
        key = f"medicine_type_{mt}"
        if key in row:
            row[key] = 1
    X = pd.DataFrame([[row[c] for c in cols]], columns=cols)
    X_scaled = scaler.transform(X) if scaler is not None else X

    # Get prediction
    prediction_result = _predict(features)

    # Feature importances (global)
    importances = _feature_importances(model)
    global_importance = []
    if importances:
        for i, name in enumerate(cols):
            global_importance.append({
                "feature": name,
                "importance": round(float(importances[i]), 6),
                "potential_leakage_feature": name in LEAKAGE_FEATURES,
            })
        global_importance.sort(key=lambda x: x["importance"], reverse=True)

    # Individual prediction contributions (approximate)
    contributions = _prediction_contributions(model, cols, X_scaled.values)

    # Identify top contributing features
    top_contributors = contributions[:5]

    # Leakage warnings
    leakage_warnings = [
        f"Feature '{f}' is a potential target-leakage feature (directly related to synthetic label rule)."
        for f in LEAKAGE_FEATURES
        if f in cols
    ]

    return {
        "model_version": MODEL_VERSION,
        "model_type": MODEL_TYPE_MAP.get(model_type, model_type),
        "explanation_method": "feature_importance_based_proxy",
        "experimental_model_warning": (
            "This model is trained on synthetic rule-derived data. Explanations "
            "describe model behavior, not proven causal relationships with medicine spoilage."
        ),
        "prediction": prediction_result,
        "top_contributing_features": top_contributors,
        "global_feature_importance": global_importance,
        "individual_explanation_limitations": (
            "Contributions are approximated from feature importances and input "
            "magnitude, not rigorous SHAP values. Do not interpret as causal."
        ),
        "target_leakage_warnings": leakage_warnings,
        "synthetic_data_limitations": [
            "Labels are rule-derived, not real pharmaceutical spoilage outcomes",
            "duration_outside directly determines the synthetic label",
            "temp_deviation and humidity_deviation derive from the same limits",
            "No verified real-world spoilage outcomes available",
        ],
        "storage_limit_assessment_note": (
            "This explanation is separate from medicine-specific storage-limit "
            "assessment. An environmental excursion is not proof of spoilage."
        ),
    }


def explain_batch_prediction(batch_prediction: Dict[str, Any]) -> Dict[str, Any]:
    """Wrap an existing batch prediction result into an explanation.

    Args:
        batch_prediction: Output from backend/services/batch_spoilage_prediction.predict_batch.

    Returns:
        Explanation dictionary including the original prediction.
    """
    # Reconstruct features from batch prediction where possible
    cold_chain = batch_prediction.get("cold_chain", {})
    features = batch_prediction.get("features", {})
    ml = batch_prediction.get("ml", {})

    input_features = {
        "temperature": features.get("latest_temperature", 0),
        "humidity": features.get("latest_humidity", 0),
        "min_temp": cold_chain.get("limits", {}).get("min_temp", 0),
        "max_temp": cold_chain.get("limits", {}).get("max_temp", 0),
        "min_humidity": cold_chain.get("limits", {}).get("min_humidity", 0),
        "max_humidity": cold_chain.get("limits", {}).get("max_humidity", 0),
        "temp_deviation": max(0, cold_chain.get("limits", {}).get("min_temp", 0) - features.get("latest_temperature", 0)) +
                          max(0, features.get("latest_temperature", 0) - cold_chain.get("limits", {}).get("max_temp", 0)),
        "humidity_deviation": max(0, cold_chain.get("limits", {}).get("min_humidity", 0) - features.get("latest_humidity", 0)) +
                              max(0, features.get("latest_humidity", 0) - cold_chain.get("limits", {}).get("max_humidity", 0)),
        "duration_outside": features.get("duration_temp_outside_hours", 0) + features.get("duration_humidity_outside_hours", 0),
    }
    mt = batch_prediction.get("medicine_name", "")
    if mt:
        input_features["medicine_type"] = mt

    explanation = explain_prediction(input_features)
    explanation["batch_id"] = batch_prediction.get("batch_id")
    explanation["batch_number"] = batch_prediction.get("batch_number")
    explanation["medicine_name"] = batch_prediction.get("medicine_name")
    explanation["prediction_timestamp"] = batch_prediction.get("prediction_time")
    return explanation
