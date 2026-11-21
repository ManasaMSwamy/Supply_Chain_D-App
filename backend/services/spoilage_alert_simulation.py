from datetime import datetime, timezone

def evaluate_alerts(batch_id, cold_chain, features, ml, seen=None):
    seen = set(seen or [])
    now = datetime.now(timezone.utc).isoformat()
    proposed = []
    def add(atype, severity, reason, evidence):
        key = (batch_id, atype, reason)
        if key in seen:
            return
        seen.add(key)
        proposed.append({"alert_id": f"{batch_id}-{atype}-{len(proposed)+1}", "batch_id": batch_id, "type": atype, "severity": severity,
                         "reason": reason, "timestamp": now, "evidence": evidence,
                         "experimental": "ML" in atype})
    if cold_chain.get("temp_excursion_count", 0) > 0:
        add("TEMPERATURE_EXCURSION", "High", "Temperature outside permitted range.",
            {"count": cold_chain["temp_excursion_count"]})
    if cold_chain.get("humidity_excursion_count", 0) > 0:
        add("HUMIDITY_EXCURSION", "Medium", "Humidity outside permitted range.",
            {"count": cold_chain["humidity_excursion_count"]})
    if features and (features.get("duration_temp_outside_hours",0) > 2 or features.get("duration_humidity_outside_hours",0) > 2):
        add("PROLONGED_EXPOSURE", "High", "Prolonged exposure outside limits.",
            {"dur_temp": features.get("duration_temp_outside_hours"),
             "dur_hum": features.get("duration_humidity_outside_hours")})
    if ml and ml.get("risk_category") == "High":
        add("EXPERIMENTAL_ML_HIGH_RISK", "Medium",
            "Experimental ML estimate indicates high risk (not confirmed spoilage).",
            {"risk_score": ml.get("risk_score"), "model_version": ml.get("model_version")})
    if cold_chain.get("status") == "INSUFFICIENT_DATA" or (features and features.get("status") == "INSUFFICIENT_DATA"):
        add("INSUFFICIENT_TELEMETRY", "Low", "Insufficient telemetry for reliable assessment.",
            {"reason": cold_chain.get("reason") or (features or {}).get("reason")})
    return proposed, sorted(seen)

