import os, json
import joblib
import numpy as np
import pandas as pd

MODEL_PATH = os.path.join(os.path.dirname(__file__), "spoilage_model.joblib")
MODEL_VERSION = "1.0.0-proto"

_bundle = None
def load_model():
    global _bundle
    if _bundle is None:
        _bundle = joblib.load(MODEL_PATH)
    return _bundle

def predict(features: dict):
    b = load_model()
    model = b["model"]; scaler = b["scaler"]; cols = b["features"]
    row = {c: 0 for c in cols}
    for k, v in features.items():
        if k in row:
            row[k] = v
    # medicine_type one-hot
    mt = features.get("medicine_type")
    if mt:
        key = f"medicine_type_{mt}"
        if key in row:
            row[key] = 1
    X = pd.DataFrame([[row[c] for c in cols]], columns=cols)
    if scaler is not None:
        X = scaler.transform(X)
    proba = float(model.predict_proba(X)[0][1])
    label = int(model.predict(X)[0])
    cat = "Low" if proba < 0.33 else ("Medium" if proba < 0.66 else "High")
    return {"risk_score": proba, "risk_category": cat, "prediction": label,
            "model_version": MODEL_VERSION, "experimental": True}


