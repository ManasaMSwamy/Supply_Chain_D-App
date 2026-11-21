from datetime import datetime, timezone

def assess_storage(medicine, readings):
    # medicine: dict with min_temp,max_temp,min_humidity,max_humidity
    try:
        mn_t = float(medicine["min_temp"]); mx_t = float(medicine["max_temp"])
        mn_h = float(medicine["min_humidity"]); mx_h = float(medicine["max_humidity"])
    except (KeyError, TypeError, ValueError):
        return {"status": "INSUFFICIENT_DATA", "reason": "missing_or_invalid_limits"}
    if mn_t >= mx_t or mn_h >= mx_h:
        return {"status": "INSUFFICIENT_DATA", "reason": "invalid_limits"}
    if not readings:
        return {"status": "INSUFFICIENT_DATA", "reason": "no_readings"}
    temp_exc = []; hum_exc = []
    for r in readings:
        t = r.get("temperature"); h = r.get("humidity")
        if t is None or h is None:
            continue
        if t < mn_t or t > mx_t:
            temp_exc.append(r)
        if h < mn_h or h > mx_h:
            hum_exc.append(r)
    status = "OK"
    if temp_exc and hum_exc:
        status = "BOTH_EXCURSION"
    elif temp_exc:
        status = "TEMP_EXCURSION"
    elif hum_exc:
        status = "HUMIDITY_EXCURSION"
    return {
        "status": status,
        "limits": {"min_temp":mn_t,"max_temp":mx_t,"min_humidity":mn_h,"max_humidity":mx_h},
        "temp_excursion_count": len(temp_exc),
        "humidity_excursion_count": len(hum_exc),
        "total_readings": len(readings),
    }
