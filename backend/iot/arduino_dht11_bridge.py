import json
import time
from typing import Any, Dict, Optional

import requests

try:
    import serial  # type: ignore
    from serial import SerialException  # type: ignore
except Exception:  # pragma: no cover - allow import in environments without pyserial
    serial = None  # type: ignore

    class SerialException(Exception):
        pass

# ==========================================
# CONFIGURATION
# ==========================================

SERIAL_PORT = "COM6"
BAUD_RATE = 9600

API_URL = "http://127.0.0.1:8002/api/telemetry"

DEVICE_ID = "DHT11-001"

BATCH_ID = "ba7a63d5-516a-4308-9fe5-eaf4ff7c60bd"


# ==========================================
# PARSING / PAYLOAD HELPERS (testable API)
# ==========================================

def _to_float(value: Any) -> Optional[float]:
    try:
        if isinstance(value, bool):
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def _valid_gps(lat: Optional[float], lon: Optional[float]) -> bool:
    if lat is None or lon is None:
        return False
    return -90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0


def parse_arduino_line(line: str) -> Optional[Dict[str, Any]]:
    if not isinstance(line, str):
        return None
    line = line.strip()
    if not line:
        return None
    try:
        data = json.loads(line)
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict):
        return None

    temperature = _to_float(data.get("temperature"))
    humidity = _to_float(data.get("humidity"))
    if temperature is None or humidity is None:
        return None

    result: Dict[str, Any] = dict(data)
    result["temperature"] = temperature
    result["humidity"] = humidity

    gps_status = str(result.get("gps_status") or "").upper()
    lat = _to_float(result.get("gps_latitude"))
    lon = _to_float(result.get("gps_longitude"))
    if gps_status == "FIX" and _valid_gps(lat, lon):
        result["gps_latitude"] = lat
        result["gps_longitude"] = lon
        result["gps_status"] = "FIX"
    else:
        # Discard invalid/non-numeric/out-of-range GPS; preserve original presence of lat/lon keys
        if "gps_latitude" in result:
            result["gps_latitude"] = None
        if "gps_longitude" in result:
            result["gps_longitude"] = None
        if "gps_status" in result and str(result.get("gps_status") or "").upper() == "FIX":
            # Explicit FIX with invalid coordinates -> mark as not fixed
            result["gps_status"] = "NO_FIX"

    return result


def build_backend_payload(reading: Dict[str, Any]) -> Dict[str, Any]:
    payload: Dict[str, Any] = {
        "device_id": DEVICE_ID,
        "batch_id": BATCH_ID,
        "temperature": reading.get("temperature"),
        "humidity": reading.get("humidity"),
        "sensor_status": "OK",
    }
    if (
        str(reading.get("gps_status") or "").upper() == "FIX"
        and reading.get("gps_latitude") is not None
        and reading.get("gps_longitude") is not None
    ):
        payload["gps_latitude"] = reading.get("gps_latitude")
        payload["gps_longitude"] = reading.get("gps_longitude")
    return payload


def post_to_backend(payload: Dict[str, Any]) -> bool:
    try:
        response = requests.post(API_URL, json=payload, timeout=10)
    except Exception:
        return False
    try:
        return bool(getattr(response, "ok", False))
    except Exception:
        return False


# ==========================================
# MAIN SERIAL BRIDGE
# ==========================================

def main():

    print("SupplyChain D-App - Arduino Bridge")
    print("Serial Port:", SERIAL_PORT)
    print("Backend URL:", API_URL)

    if serial is None:
        print("pyserial is not installed; cannot open serial port.")
        return

    try:
        arduino = serial.Serial(
            SERIAL_PORT,
            BAUD_RATE,
            timeout=2
        )

        time.sleep(2)
        print("Arduino connected successfully.")

    except SerialException as error:
        print("Arduino connection failed:", error)
        return

    while True:

        try:
            line = arduino.readline().decode(
                "utf-8",
                errors="ignore"
            ).strip()

            if not line:
                continue

            try:
                data = json.loads(line)
            except json.JSONDecodeError:
                print("Ignoring non-JSON message:", line)
                continue

            if data.get("device_id") != DEVICE_ID:
                continue

            if data.get("sensor_status") != "OK":
                print("Invalid sensor reading. Skipping.")
                continue

            temperature = data.get("temperature")
            humidity = data.get("humidity")

            if temperature is None or humidity is None:
                print("Missing sensor values. Skipping.")
                continue

            payload = {
                "device_id": DEVICE_ID,
                "batch_id": BATCH_ID,
                "temperature": float(temperature),
                "humidity": float(humidity),
                "sensor_status": "OK"
            }

            print("Sending telemetry:", payload)

            response = requests.post(
                API_URL,
                json=payload,
                timeout=10
            )

            print("HTTP Status:", response.status_code)

            if response.ok:
                print("Telemetry stored successfully.")
            else:
                print("Backend rejected telemetry:", response.text)

        except requests.RequestException as error:
            print("Backend connection error:", error)
            time.sleep(2)

        except SerialException as error:
            print("Serial communication error:", error)
            break

        except Exception as error:
            print("Unexpected error:", error)
            time.sleep(2)


if __name__ == "__main__":
    main()
