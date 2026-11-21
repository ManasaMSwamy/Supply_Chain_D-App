from datetime import datetime, timezone
from backend.models.models import Batch, Telemetry, Medicine
from backend.services.storage_assessment import assess_storage
from backend.services.telemetry_features import extract_features
from backend.ml.spoilage_predictor import predict as ml_predict, MODEL_VERSION

def predict_batch(db, batch_id):
    batch = db.query(Batch).filter(Batch.id == batch_id).first()
    if not batch:
        return {"error": "batch_not_found", "batch_id": batch_id}
    med = batch.medicine
    if med is None:
        return {"error": "medicine_not_found", "batch_id": batch_id}
    limits = {
        "min_temp": med.min_temp, "max_temp": med.max_temp,
        "min_humidity": med.min_humidity, "max_humidity": med.max_humidity,
    }
    telem = db.query(Telemetry).filter(Telemetry.batch_id == batch_id).order_by(Telemetry.timestamp.desc()).limit(1000).all()
    telem = list(reversed(telem))
    readings = [{"temperature": t.temperature, "humidity": t.humidity,
                 "timestamp": t.timestamp.isoformat() if t.timestamp else None} for t in telem]
    cold = assess_storage(limits, readings)
    if cold["status"] == "INSUFFICIENT_DATA":
        return {
            "batch_id": batch.id, "batch_number": getattr(batch, "batch_number", None),
            "medicine_name": med.name, "cold_chain": cold,
            "ml": {"risk_category": "INSUFFICIENT_DATA", "reason": cold.get("reason")},
            "model_version": MODEL_VERSION, "prediction_time": datetime.now(timezone.utc).isoformat(),
            "limitations": "Experimental prototype; insufficient telemetry or limits.",
        }
    feats = extract_features(readings, limits)
    if feats.get("status") == "INSUFFICIENT_DATA":
        return {
            "batch_id": batch.id, "batch_number": getattr(batch, "batch_number", None),
            "medicine_name": med.name, "cold_chain": cold, "features": feats,
            "ml": {"risk_category": "INSUFFICIENT_DATA", "reason": feats.get("reason")},
            "model_version": MODEL_VERSION, "prediction_time": datetime.now(timezone.utc).isoformat(),
            "limitations": "Experimental prototype; insufficient telemetry.",
        }
    # Compatible inputs only (model trained on single-reading deviation/duration)
    ml_input = {
        "medicine_type": "Antibiotic",  # placeholder; model expects medicine_type category
        "temperature": feats["latest_temperature"],
        "humidity": feats["latest_humidity"],
        "min_temp": limits["min_temp"], "max_temp": limits["max_temp"],
        "min_humidity": limits["min_humidity"], "max_humidity": limits["max_humidity"],
        "temp_deviation": max(0, limits["min_temp"]-feats["latest_temperature"]) + max(0, feats["latest_temperature"]-limits["max_temp"]),
        "humidity_deviation": max(0, limits["min_humidity"]-feats["latest_humidity"]) + max(0, feats["latest_humidity"]-limits["max_humidity"]),
        "duration_outside": feats["duration_temp_outside_hours"] + feats["duration_humidity_outside_hours"],
    }
    ml = ml_predict(ml_input)
    return {
        "batch_id": batch.id, "batch_number": getattr(batch, "batch_number", None),
        "medicine_name": med.name,
        "cold_chain": cold,
        "features": feats,
        "ml": ml,
        "model_version": MODEL_VERSION,
        "prediction_time": datetime.now(timezone.utc).isoformat(),
        "limitations": "Experimental prototype; synthetic training data; not clinically validated.",
    }
