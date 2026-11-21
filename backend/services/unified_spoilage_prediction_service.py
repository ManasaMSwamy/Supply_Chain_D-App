from datetime import datetime, timezone
from backend.services.batch_spoilage_prediction import predict_batch
from backend.services.spoilage_alert_simulation import evaluate_alerts

def unified_predict(db, batch_id):
    base = predict_batch(db, batch_id)
    if "error" in base:
        return base
    cold = base.get("cold_chain", {})
    feats = base.get("features", {})
    ml = base.get("ml", {})
    alerts, _ = evaluate_alerts(batch_id, cold, feats, ml)
    return {
        "batch_id": base.get("batch_id"),
        "batch_number": base.get("batch_number"),
        "medicine_name": base.get("medicine_name"),
        "prediction_timestamp": base.get("prediction_time"),
        "storage_assessment": cold,
        "telemetry_summary": feats,
        "experimental_prediction": ml,
        "spoilage_probability": ml.get("risk_score"),
        "risk_classification": ml.get("risk_category"),
        "contributing_factors": ml.get("factors", []),
        "prediction_explanation": ml.get("explanation", "Experimental prototype"),
        "simulated_alert": alerts,
        "model_version": base.get("model_version"),
        "validation_status": "experimental",
        "limitations": base.get("limitations"),
    }
