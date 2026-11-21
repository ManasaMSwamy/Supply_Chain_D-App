import pytest
from fastapi import HTTPException

from backend.schemas.schemas import TelemetryCreate


class TestSensorStatusValidation:
    """Focused tests for sensor_status validation in telemetry ingestion."""

    def test_sensor_status_ok_accepted(self):
        payload = TelemetryCreate(
            batch_id="batch-1",
            temperature=5.0,
            humidity=45.0,
            device_id="ESP32-001",
            sensor_status="OK",
        )
        assert payload.sensor_status == "OK"

    def test_sensor_status_error_accepted(self):
        payload = TelemetryCreate(
            batch_id="batch-1",
            temperature=5.0,
            humidity=45.0,
            device_id="ESP32-001",
            sensor_status="ERROR",
        )
        assert payload.sensor_status == "ERROR"

    def test_sensor_status_calibrating_accepted(self):
        payload = TelemetryCreate(
            batch_id="batch-1",
            temperature=5.0,
            humidity=45.0,
            device_id="ESP32-001",
            sensor_status="CALIBRATING",
        )
        assert payload.sensor_status == "CALIBRATING"

    def test_sensor_status_invalid_rejected(self):
        with pytest.raises(ValueError) as exc_info:
            TelemetryCreate(
                batch_id="batch-1",
                temperature=5.0,
                humidity=45.0,
                device_id="ESP32-001",
                sensor_status="BROKEN",
            )
        assert "sensor_status must be one of" in str(exc_info.value)

    def test_sensor_status_case_insensitive(self):
        payload = TelemetryCreate(
            batch_id="batch-1",
            temperature=5.0,
            humidity=45.0,
            device_id="ESP32-001",
            sensor_status="error",
        )
        assert payload.sensor_status == "ERROR"

    def test_sensor_status_defaults_to_ok_when_missing(self):
        payload = TelemetryCreate(
            batch_id="batch-1",
            temperature=5.0,
            humidity=45.0,
            device_id="ESP32-001",
        )
        assert payload.sensor_status == "OK"

    def test_sensor_status_defaults_to_ok_when_none(self):
        payload = TelemetryCreate(
            batch_id="batch-1",
            temperature=5.0,
            humidity=45.0,
            device_id="ESP32-001",
            sensor_status=None,
        )
        assert payload.sensor_status == "OK"
