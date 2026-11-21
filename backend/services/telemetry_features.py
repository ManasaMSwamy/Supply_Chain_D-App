from datetime import datetime, timezone

def _parse(ts):
    if isinstance(ts, datetime):
        return ts
    if isinstance(ts, str):
        try:
            return datetime.fromisoformat(ts.replace("Z","+00:00"))
        except ValueError:
            return None
    return None

def extract_features(readings, limits, now=None):
    if now is None:
        now = datetime.now(timezone.utc)
    valid = []
    for r in readings or []:
        t = r.get("temperature"); h = r.get("humidity"); ts = _parse(r.get("timestamp"))
        if t is None or h is None or ts is None:
            continue
        try:
            t = float(t); h = float(h)
        except (TypeError, ValueError):
            continue
        valid.append({"temperature":t,"humidity":h,"timestamp":ts})
    if not valid:
        return {"status":"INSUFFICIENT_DATA","reason":"no_valid_readings"}
    valid.sort(key=lambda x: x["timestamp"])
    temps = [r["temperature"] for r in valid]; hums = [r["humidity"] for r in valid]
    mn_t=limits["min_temp"]; mx_t=limits["max_temp"]; mn_h=limits["min_humidity"]; mx_h=limits["max_humidity"]
    temp_out=[]; hum_out=[]; longest=0; cur=0
    for i,r in enumerate(valid):
        t_out = r["temperature"]<mn_t or r["temperature"]>mx_t
        h_out = r["humidity"]<mn_h or r["humidity"]>mx_h
        if t_out: temp_out.append(r)
        if h_out: hum_out.append(r)
        if t_out or h_out:
            cur += 1; longest = max(longest, cur)
        else:
            cur = 0
    # duration outside using actual intervals
    dur_temp = 0.0; dur_hum = 0.0
    for i in range(len(valid)-1):
        dt = (valid[i+1]["timestamp"]-valid[i]["timestamp"]).total_seconds()/3600.0
        if valid[i]["temperature"]<mn_t or valid[i]["temperature"]>mx_t:
            dur_temp += dt
        if valid[i]["humidity"]<mn_h or valid[i]["humidity"]>mx_h:
            dur_hum += dt
    last = valid[-1]["timestamp"]
    stale = (now - last).total_seconds() > 3600*6 if last.tzinfo else (now.replace(tzinfo=None)-last).total_seconds() > 3600*6
    return {
        "status":"OK",
        "n_readings": len(valid),
        "latest_temperature": valid[-1]["temperature"],
        "latest_humidity": valid[-1]["humidity"],
        "avg_temperature": sum(temps)/len(temps),
        "avg_humidity": sum(hums)/len(hums),
        "min_temperature": min(temps),
        "max_temperature": max(temps),
        "min_humidity": min(hums),
        "max_humidity": max(hums),
        "temp_excursion_count": len(temp_out),
        "humidity_excursion_count": len(hum_out),
        "duration_temp_outside_hours": round(dur_temp,4),
        "duration_humidity_outside_hours": round(dur_hum,4),
        "longest_continuous_excursion": longest,
        "stale": stale,
    }
