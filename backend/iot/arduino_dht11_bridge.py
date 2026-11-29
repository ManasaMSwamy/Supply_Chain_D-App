import json
import os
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
# CONFIGURATION (environment-variable driven)
# ==========================================
# The bridge can target either a local dev backend or a deployed backend
# (e.g. Render). Resolution order for the telemetry endpoint:
#   1. ARDUINO_API_URL  -> full telemetry URL, e.g.
#        https://pharmatrack-backend-b2u8.onrender.com/api/telemetry
#   2. BACKEND_URL      -> base URL; "/api/telemetry" is appended, e.g.
#        http://127.0.0.1:8002
#   3. DEFAULT_API_URL  -> local dev fallback (http://127.0.0.1:8002/api/telemetry)
#
# NOTE: /api/telemetry is a PUBLIC endpoint (no auth required), so the bridge
# does not send an Authorization header.

DEFAULT_API_URL = "http://127.0.0.1:8002/api/telemetry"

SERIAL_PORT = os.getenv("ARDUINO_SERIAL_PORT", "COM6")
BAUD_RATE = int(os.getenv("ARDUINO_SERIAL_BAUD_RATE", "9600"))
DEVICE_ID = os.getenv("ARDUINO_DEVICE_ID", "DHT11-001")
BATCH_ID = os.getenv("ARDUINO_BATCH_ID", "ba7a63d5-516a-4308-9fe5-eaf4ff7c60bd")

# Retry / timeout behaviour (configurable)
REQUEST_TIMEOUT = float(os.getenv("ARDUINO_REQUEST_TIMEOUT", "10"))
MAX_RETRIES = int(os.getenv("ARDUINO_MAX_RETRIES", "3"))
RETRY_BACKOFF = float(os.getenv("ARDUINO_RETRY_BACKOFF", "2"))
# Skip an identical consecutive reading (same device + temperature + humidity).
# DHT11 has coarse resolution and often reports the same value repeatedly; this
# prevents duplicate telemetry rows from flooding the database.
DEDUP_IDENTICAL = os.getenv("ARDUINO_DEDUP_IDENTICAL", "true").lower() not in ("0", "false", "no")


def _resolve_api_url() -> str:
    """Resolve the telemetry endpoint URL from environment variables."""
    explicit = (os.getenv("ARDUINO_API_URL") or "").strip()
    if explicit:
        return explicit if explicit.endswith("/telemetry") else explicit.rstrip("/") + "/api/telemetry"
    base = (os.getenv("BACKEND_URL") or "").strip()
    if base:
        return base.rstrip("/") + "/api/telemetry"
    return DEFAULT_API_URL


API_URL = _resolve_api_url()


def _load_env() -> None:
    """Load the project-root .env (if present) so direct runs pick up config."""
    try:
        from dotenv import load_dotenv
        base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        env_path = os.path.join(base_dir, ".env")
        if os.path.exists(env_path):
            load_dotenv(env_path)
    except Exception:
        pass


def _refresh_config() -> None:
    """Re-read configuration from the environment (after .env is loaded)."""
    global SERIAL_PORT, BAUD_RATE, DEVICE_ID, BATCH_ID, API_URL
    global REQUEST_TIMEOUT, MAX_RETRIES, RETRY_BACKOFF, DEDUP_IDENTICAL
    SERIAL_PORT = os.getenv("ARDUINO_SERIAL_PORT", SERIAL_PORT)
    BAUD_RATE = int(os.getenv("ARDUINO_SERIAL_BAUD_RATE", str(BAUD_RATE)))
    DEVICE_ID = os.getenv("ARDUINO_DEVICE_ID", DEVICE_ID)
    BATCH_ID = os.getenv("ARDUINO_BATCH_ID", BATCH_ID)
    REQUEST_TIMEOUT = float(os.getenv("ARDUINO_REQUEST_TIMEOUT", str(REQUEST_TIMEOUT)))
    MAX_RETRIES = int(os.getenv("ARDUINO_MAX_RETRIES", str(MAX_RETRIES)))
    RETRY_BACKOFF = float(os.getenv("ARDUINO_RETRY_BACKOFF", str(RETRY_BACKOFF)))
    DEDUP_IDENTICAL = os.getenv("ARDUINO_DEDUP_IDENTICAL", "true").lower() not in ("0", "false", "no")
    API_URL = _resolve_api_url()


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
    """POST a single telemetry payload. Returns True on HTTP success."""
    try:
        response = requests.post(API_URL, json=payload, timeout=REQUEST_TIMEOUT)
    except requests.exceptions.Timeout:
        print(f"[bridge] Backend request timed out after {REQUEST_TIMEOUT}s: {API_URL}")
        return False
    except requests.exceptions.ConnectionError as error:
        print(f"[bridge] Cannot connect to backend at {API_URL}: {error}")
        return False
    except Exception as error:  # pragma: no cover - defensive
        print(f"[bridge] Backend request failed: {error}")
        return False

    if getattr(response, "ok", False):
        return True

    status_code = getattr(response, "status_code", "?")
    body = getattr(response, "text", "")
    print(f"[bridge] Backend rejected telemetry (HTTP {status_code}): {str(body)[:200]}")
    return False


def _post_with_retry(payload: Dict[str, Any]) -> bool:
    """POST with bounded retries and exponential-ish backoff."""
    for attempt in range(1, MAX_RETRIES + 1):
        if post_to_backend(payload):
            return True
        if attempt < MAX_RETRIES:
            delay = RETRY_BACKOFF * attempt
            print(f"[bridge] Retry {attempt}/{MAX_RETRIES - 1} in {delay:.1f}s...")
            time.sleep(delay)
    return False


# ==========================================
# MAIN SERIAL BRIDGE
# ==========================================

def main():

    _load_env()
    _refresh_config()

    print("SupplyChain D-App - Arduino Bridge")
    print("Serial Port:", SERIAL_PORT)
    print("Baud Rate:", BAUD_RATE)
    print("Backend URL:", API_URL)
    print("Device ID:", DEVICE_ID)
    print("Batch ID:", BATCH_ID)
    print("Retries:", MAX_RETRIES, "Timeout:", REQUEST_TIMEOUT, "s")

    if serial is None:
        print("pyserial is not installed; cannot open serial port. Install with: pip install pyserial")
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
        print(f"Arduino connection failed on {SERIAL_PORT} at {BAUD_RATE} baud: {error}")
        return

    last_sent_signature = None

    while True:

        try:
            line = arduino.readline().decode(
                "utf-8",
                errors="ignore"
            ).strip()

            if not line:
                continue

            reading = parse_arduino_line(line)
            if reading is None:
                print("Ignoring non-JSON or invalid message:", line)
                continue

            sensor_status = str(reading.get("sensor_status") or "").upper()
            if sensor_status != "OK":
                print("Invalid sensor reading. Skipping.")
                continue

            # Map the physical Arduino ID to the registered backend device ID.
            reading_device = reading.get("device_id")
            if reading_device and DEVICE_ID and str(reading_device) != str(DEVICE_ID):
                print(
                    f"[bridge] Arduino reports '{reading_device}'; "
                    f"forwarding under configured device '{DEVICE_ID}'."
                )

            payload = build_backend_payload(reading)

            temperature = payload.get("temperature")
            humidity = payload.get("humidity")
            if temperature is None or humidity is None:
                print("Missing sensor values. Skipping.")
                continue

            # Avoid duplicate telemetry submissions: skip an identical consecutive
            # reading (same device + temperature + humidity).
            signature = (payload.get("device_id"), temperature, humidity)
            if DEDUP_IDENTICAL and signature == last_sent_signature:
                print(f"Duplicate reading skipped (temp={temperature}, hum={humidity}).")
                continue

            print("Sending telemetry:", payload)

            if _post_with_retry(payload):
                last_sent_signature = signature
                print("Telemetry stored successfully.")
            else:
                # Do not record as sent; the next distinct reading will retry.
                print("Telemetry submission failed after retries; will try again on the next reading.")

        except SerialException as error:
            print("Serial communication error:", error)
            break

        except Exception as error:
            print("Unexpected error:", error)
            time.sleep(2)


if __name__ == "__main__":
    main()
