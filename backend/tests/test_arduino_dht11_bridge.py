import json
import sys
from unittest.mock import MagicMock, patch

import pytest

import backend.iot.arduino_dht11_bridge as bridge_module
from backend.iot.arduino_dht11_bridge import (
    parse_arduino_line,
    build_backend_payload,
    post_to_backend,
)


@pytest.fixture(autouse=True)
def _reset_bridge_module_device_id():
    """Ensure tests are independent of the developer/.env ARDUINO_DEVICE_ID value."""
    original = bridge_module.DEVICE_ID
    bridge_module.DEVICE_ID = "DHT11-001"
    try:
        yield
    finally:
        bridge_module.DEVICE_ID = original


@pytest.fixture(autouse=True)
def _reset_bridge_module_batch_id():
    """Ensure tests are independent of the developer/.env ARDUINO_BATCH_ID value."""
    original = bridge_module.BATCH_ID
    bridge_module.BATCH_ID = "7decc9a3-4f85-4cb2-af39-d3127943f8aa"
    try:
        yield
    finally:
        bridge_module.BATCH_ID = original


class TestParseArduinoLine:
    """Tests for Arduino serial JSON parsing."""

    def test_valid_json_parsed(self):
        line = '{"sensor":"DHT11","temperature":30.50,"humidity":57.80}'
        result = parse_arduino_line(line)
        assert result is not None
        assert result["sensor"] == "DHT11"
        assert result["temperature"] == 30.5
        assert result["humidity"] == 57.8

    def test_gps_fix_parsed(self):
        line = '{"device_id":"DHT11-001","temperature":25.0,"humidity":50.0,"sensor_status":"OK","gps_latitude":12.345678,"gps_longitude":77.765432,"gps_status":"FIX"}'
        result = parse_arduino_line(line)
        assert result is not None
        assert result["gps_latitude"] == 12.345678
        assert result["gps_longitude"] == 77.765432
        assert result["gps_status"] == "FIX"

    def test_gps_no_fix_discarded(self):
        line = '{"device_id":"DHT11-001","temperature":25.0,"humidity":50.0,"sensor_status":"OK","gps_latitude":null,"gps_longitude":null,"gps_status":"NO_FIX"}'
        result = parse_arduino_line(line)
        assert result is not None
        assert result.get("gps_latitude") is None
        assert result.get("gps_longitude") is None
        assert result.get("gps_status") != "FIX"

    def test_gps_invalid_coordinates_discarded(self):
        line = '{"device_id":"DHT11-001","temperature":25.0,"humidity":50.0,"sensor_status":"OK","gps_latitude":200.0,"gps_longitude":77.765432,"gps_status":"FIX"}'
        result = parse_arduino_line(line)
        assert result is not None
        assert result.get("gps_latitude") is None
        assert result.get("gps_longitude") is None
        assert result["gps_status"] == "NO_FIX"

    def test_gps_non_numeric_discarded(self):
        line = '{"device_id":"DHT11-001","temperature":25.0,"humidity":50.0,"sensor_status":"OK","gps_latitude":"abc","gps_longitude":"xyz","gps_status":"FIX"}'
        result = parse_arduino_line(line)
        assert result is not None
        assert result.get("gps_latitude") is None
        assert result.get("gps_longitude") is None
        assert result["gps_status"] == "NO_FIX"

    def test_temperature_forwarded_unchanged(self):
        line = '{"sensor":"DHT11","temperature":25.123,"humidity":50.0}'
        result = parse_arduino_line(line)
        assert result["temperature"] == 25.123

    def test_humidity_forwarded_unchanged(self):
        line = '{"sensor":"DHT11","temperature":25.0,"humidity":60.987}'
        result = parse_arduino_line(line)
        assert result["humidity"] == 60.987

    def test_invalid_json_returns_none(self):
        assert parse_arduino_line("not json") is None

    def test_empty_line_returns_none(self):
        assert parse_arduino_line("") is None
        assert parse_arduino_line("   ") is None

    def test_missing_temperature_returns_none(self):
        line = '{"sensor":"DHT11","humidity":50.0}'
        assert parse_arduino_line(line) is None

    def test_missing_humidity_returns_none(self):
        line = '{"sensor":"DHT11","temperature":25.0}'
        assert parse_arduino_line(line) is None

    def test_non_numeric_temperature_returns_none(self):
        line = '{"sensor":"DHT11","temperature":"abc","humidity":50.0}'
        assert parse_arduino_line(line) is None

    def test_non_numeric_humidity_returns_none(self):
        line = '{"sensor":"DHT11","temperature":25.0,"humidity":"xyz"}'
        assert parse_arduino_line(line) is None

    def test_non_object_json_returns_none(self):
        assert parse_arduino_line("[1,2,3]") is None
        assert parse_arduino_line('"string"') is None
        assert parse_arduino_line("123") is None


class TestBuildBackendPayload:
    """Tests for backend payload construction."""

    def test_device_id_is_correct(self):
        reading = {"sensor": "DHT11", "temperature": 30.5, "humidity": 57.8}
        payload = build_backend_payload(reading)
        assert payload["device_id"] == "DHT11-001"

    def test_batch_id_is_correct(self):
        reading = {"sensor": "DHT11", "temperature": 30.5, "humidity": 57.8}
        payload = build_backend_payload(reading)
        assert payload["batch_id"] == "7decc9a3-4f85-4cb2-af39-d3127943f8aa"

    def test_temperature_forwarded(self):
        reading = {"sensor": "DHT11", "temperature": 30.5, "humidity": 57.8}
        payload = build_backend_payload(reading)
        assert payload["temperature"] == 30.5

    def test_humidity_forwarded(self):
        reading = {"sensor": "DHT11", "temperature": 30.5, "humidity": 57.8}
        payload = build_backend_payload(reading)
        assert payload["humidity"] == 57.8

    def test_sensor_status_is_ok(self):
        reading = {"sensor": "DHT11", "temperature": 30.5, "humidity": 57.8}
        payload = build_backend_payload(reading)
        assert payload["sensor_status"] == "OK"

    def test_gps_included_when_fix_present(self):
        reading = {
            "sensor": "DHT11",
            "temperature": 30.5,
            "humidity": 57.8,
            "gps_latitude": 12.345678,
            "gps_longitude": 77.765432,
            "gps_status": "FIX",
        }
        payload = build_backend_payload(reading)
        assert payload["gps_latitude"] == 12.345678
        assert payload["gps_longitude"] == 77.765432

    def test_gps_excluded_when_no_fix(self):
        reading = {
            "sensor": "DHT11",
            "temperature": 30.5,
            "humidity": 57.8,
            "gps_latitude": None,
            "gps_longitude": None,
            "gps_status": "NO_FIX",
        }
        payload = build_backend_payload(reading)
        assert "gps_latitude" not in payload
        assert "gps_longitude" not in payload


class TestPostToBackend:
    """Tests for HTTP POST to backend."""

    def test_successful_post(self):
        mock_response = MagicMock()
        mock_response.ok = True
        mock_response.status_code = 201

        with patch("backend.iot.arduino_dht11_bridge.requests.post", return_value=mock_response) as mock_post:
            payload = {
                "device_id": "DHT11-001",
                "batch_id": "7decc9a3-4f85-4cb2-af39-d3127943f8aa",
                "temperature": 30.5,
                "humidity": 57.8,
                "sensor_status": "OK",
            }
            result = post_to_backend(payload)
            assert result is True
            mock_post.assert_called_once()
            call_args = mock_post.call_args
            assert call_args.args[0] == "http://127.0.0.1:8002/api/telemetry"
            assert call_args.kwargs["json"] == payload

    def test_backend_failure_returns_false(self):
        mock_response = MagicMock()
        mock_response.ok = False
        mock_response.status_code = 500
        mock_response.text = "Internal Server Error"

        with patch("backend.iot.arduino_dht11_bridge.requests.post", return_value=mock_response):
            payload = {
                "device_id": "DHT11-001",
                "batch_id": "7decc9a3-4f85-4cb2-af39-d3127943f8aa",
                "temperature": 30.5,
                "humidity": 57.8,
                "sensor_status": "OK",
            }
            result = post_to_backend(payload)
            assert result is False

    def test_connection_error_returns_false(self):
        import requests
        with patch("backend.iot.arduino_dht11_bridge.requests.post", side_effect=requests.exceptions.ConnectionError("Connection refused")):
            payload = {
                "device_id": "DHT11-001",
                "batch_id": "7decc9a3-4f85-4cb2-af39-d3127943f8aa",
                "temperature": 30.5,
                "humidity": 57.8,
                "sensor_status": "OK",
            }
            result = post_to_backend(payload)
            assert result is False
