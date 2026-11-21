"""
DHT11 Telemetry Simulator
=========================
Simulates a DHT11 temperature/humidity sensor by POSTing readings to the
existing FastAPI telemetry endpoint.

This is a DEVELOPMENT TOOL only.
All readings are clearly labelled SIMULATED.
No physical hardware is required.

Usage:
    python -m backend.simulators.dht11_simulator

Configuration via environment variables (set in .env or shell):
    DHT11_DEVICE_ID          Device ID used in the telemetry payload.
                             Falls back to ARDUINO_DEVICE_ID, then to "DHT11".
                             MUST match an IoT device registered via
                             POST /api/iot-devices and bound to a batch.
    DHT11_BATCH_ID           UUID of the batch linked to the device.
                             Falls back to ARDUINO_BATCH_ID. The backend
                             will additionally overwrite this with the
                             device's bound batch when the device is bound.
    DHT11_BASE_TEMP          Baseline temperature in °C  (default: 12.0)
    DHT11_BASE_HUMIDITY      Baseline humidity in %      (default: 45.0)
    DHT11_INTERVAL_SECONDS   Seconds between readings    (default: 5)
    DHT11_API_URL            Base URL of FastAPI backend (default: http://127.0.0.1:8002)

Future hardware replacement:
    Replace this script with an ESP32 sketch that POSTs the same JSON payload
    to POST /api/telemetry. No backend or dashboard changes are needed.
"""

import os
import sys
import time
import random
import signal
import datetime
import requests
from dotenv import load_dotenv

from backend.iot.device_resolver import resolve_or_default

# ---------------------------------------------------------------------------
# Load .env from project root (two levels up from this file)
# ---------------------------------------------------------------------------
_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
load_dotenv(os.path.join(_root, ".env"))

# ---------------------------------------------------------------------------
# Configuration — override via environment variables
# ---------------------------------------------------------------------------
# Resolve the live registered device + bound batch from the database so the
# simulator and the hardware bridge always target the same IoT device. Falls
# back to env-driven values (DHT11_DEVICE_ID/ARDUINO_DEVICE_ID) when no
# IoT device is registered yet.
DEVICE_ID, RESOLVED_BATCH_ID = resolve_or_default(
    default_device_id=os.getenv("DHT11_DEVICE_ID") or os.getenv("ARDUINO_DEVICE_ID"),
    default_batch_id=os.getenv("DHT11_BATCH_ID") or os.getenv("ARDUINO_BATCH_ID"),
)
BATCH_ID        = RESOLVED_BATCH_ID or os.getenv("DHT11_BATCH_ID") or os.getenv("ARDUINO_BATCH_ID") or "7decc9a3-4f85-4cb2-af39-d3127943f8aa"
BASE_TEMP       = float(os.getenv("DHT11_BASE_TEMP",       "12.0"))
BASE_HUMIDITY   = float(os.getenv("DHT11_BASE_HUMIDITY",   "45.0"))
INTERVAL        = float(os.getenv("DHT11_INTERVAL_SECONDS","5"))
API_URL         = os.getenv("DHT11_API_URL",           "http://127.0.0.1:8002")

TELEMETRY_ENDPOINT = f"{API_URL}/api/telemetry"

# DHT11 physical measurement ranges
TEMP_MIN,    TEMP_MAX    = 0.0,  50.0   # °C
HUMIDITY_MIN, HUMIDITY_MAX = 20.0, 90.0  # %

# Variation window around baseline
TEMP_VARIATION     = 1.0   # ± °C
HUMIDITY_VARIATION = 5.0   # ± %

_running = True


def _handle_signal(signum, frame):
    global _running
    print("\n[DHT11-SIM] Ctrl+C received — stopping simulator cleanly.")
    _running = False


def _generate_reading() -> tuple[float, float]:
    """Return (temperature, humidity) with small random variation around baseline."""
    temp = BASE_TEMP + random.uniform(-TEMP_VARIATION, TEMP_VARIATION)
    hum  = BASE_HUMIDITY + random.uniform(-HUMIDITY_VARIATION, HUMIDITY_VARIATION)
    # Clamp to DHT11 physical limits
    temp = round(max(TEMP_MIN, min(TEMP_MAX, temp)), 1)
    hum  = round(max(HUMIDITY_MIN, min(HUMIDITY_MAX, hum)), 1)
    return temp, hum


def _post_reading(temperature: float, humidity: float) -> dict:
    """POST a single telemetry reading to FastAPI. Returns the response JSON."""
    payload = {
        "batch_id":    BATCH_ID,
        "temperature": temperature,
        "humidity":    humidity,
        "device_id":   DEVICE_ID,
        # gps fields intentionally omitted — DHT11 has no GPS
    }
    response = requests.post(TELEMETRY_ENDPOINT, json=payload, timeout=10)
    response.raise_for_status()
    return response.json()


def run():
    signal.signal(signal.SIGINT,  _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)

    print("=" * 60)
    print("  DHT11 TELEMETRY SIMULATOR  [SIMULATED — NOT REAL HARDWARE]")
    print("=" * 60)
    print(f"  Device ID  : {DEVICE_ID}")
    print(f"  Batch ID   : {BATCH_ID}")
    print(f"  Endpoint   : {TELEMETRY_ENDPOINT}")
    print(f"  Base Temp  : {BASE_TEMP} °C  (±{TEMP_VARIATION} °C)")
    print(f"  Base Hum   : {BASE_HUMIDITY} %   (±{HUMIDITY_VARIATION} %)")
    print(f"  Interval   : {INTERVAL} s")
    print("  Press Ctrl+C to stop.")
    print("=" * 60)

    reading_count = 0

    while _running:
        temp, hum = _generate_reading()
        ts = datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")

        try:
            result = _post_reading(temp, hum)
            reading_count += 1
            telemetry_id = result.get("telemetry", {}).get("id", "?")
            alerts = result.get("alerts", [])
            alert_str = f"  ⚠ {len(alerts)} alert(s)" if alerts else "  ✓ no alerts"
            print(
                f"[{ts}] #{reading_count:04d}  "
                f"Temp={temp:5.1f}°C  Hum={hum:5.1f}%  "
                f"id={telemetry_id[:8]}…{alert_str}"
            )
        except requests.exceptions.ConnectionError:
            print(f"[{ts}] ERROR: Cannot connect to {TELEMETRY_ENDPOINT}. Is FastAPI running?")
        except requests.exceptions.HTTPError as exc:
            print(f"[{ts}] HTTP {exc.response.status_code}: {exc.response.text[:120]}")
        except Exception as exc:
            print(f"[{ts}] ERROR: {exc}")

        if _running:
            time.sleep(INTERVAL)

    print(f"\n[DHT11-SIM] Stopped after {reading_count} reading(s).")


if __name__ == "__main__":
    run()
