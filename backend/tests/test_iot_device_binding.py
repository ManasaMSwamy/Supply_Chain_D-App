from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException

from backend.routes.iot_devices import bind_device_to_batch
from backend.services.iot_service import IoTService


@pytest.fixture
def mock_db():
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = None
    return db


@pytest.fixture
def manufacturer_user():
    user = MagicMock()
    user.id = "mfr-1"
    user.role = "Manufacturer"
    user.username = "manufacturer1"
    return user


@pytest.fixture
def admin_user():
    user = MagicMock()
    user.id = "admin-1"
    user.role = "Admin"
    user.username = "admin1"
    return user


@pytest.fixture
def other_user():
    user = MagicMock()
    user.id = "other-1"
    user.role = "Distributor"
    user.username = "distributor1"
    return user


@pytest.fixture
def mock_device():
    device = MagicMock()
    device.id = "device-uuid-1"
    device.device_id = "DHT11-001"
    device.device_name = "Sensor 1"
    device.manufacturer_id = "mfr-1"
    device.batch_id = None
    return device


@pytest.fixture
def mock_batch():
    batch = MagicMock()
    batch.id = "batch-1"
    batch.batch_number = "BAT-001"
    batch.manufacturer_id = "mfr-1"
    return batch


class TestBindDeviceToBatch:
    def test_manufacturer_binds_own_device_to_own_batch(
        self, mock_db, manufacturer_user, mock_device, mock_batch
    ):
        mock_db.query.return_value.filter.return_value.first.side_effect = [
            mock_device,
            mock_batch,
        ]

        result = bind_device_to_batch(
            device_id="DHT11-001",
            batch_id="batch-1",
            db=mock_db,
            current_user=manufacturer_user,
        )

        assert result == mock_device
        assert mock_device.batch_id == "batch-1"
        mock_db.commit.assert_called_once()
        mock_db.refresh.assert_called_once_with(mock_device)

    def test_admin_binds_any_device_to_any_batch(
        self, mock_db, admin_user, mock_device, mock_batch
    ):
        mock_device.manufacturer_id = "mfr-2"
        mock_batch.manufacturer_id = "mfr-2"
        mock_db.query.return_value.filter.return_value.first.side_effect = [
            mock_device,
            mock_batch,
        ]

        result = bind_device_to_batch(
            device_id="DHT11-001",
            batch_id="batch-1",
            db=mock_db,
            current_user=admin_user,
        )

        assert result == mock_device
        assert mock_device.batch_id == "batch-1"
        mock_db.commit.assert_called_once()

    def test_manufacturer_cannot_bind_others_device(
        self, mock_db, manufacturer_user, mock_device, mock_batch
    ):
        mock_device.manufacturer_id = "mfr-other"
        mock_db.query.return_value.filter.return_value.first.side_effect = [
            mock_device,
            None,
        ]

        with pytest.raises(HTTPException) as exc_info:
            bind_device_to_batch(
                device_id="DHT11-001",
                batch_id="batch-1",
                db=mock_db,
                current_user=manufacturer_user,
            )

        assert exc_info.value.status_code == 403
        assert "permission" in str(exc_info.value.detail).lower()

    def test_manufacturer_cannot_bind_to_others_batch(
        self, mock_db, manufacturer_user, mock_device, mock_batch
    ):
        mock_batch.manufacturer_id = "mfr-other"
        mock_db.query.return_value.filter.return_value.first.side_effect = [
            mock_device,
            mock_batch,
        ]

        with pytest.raises(HTTPException) as exc_info:
            bind_device_to_batch(
                device_id="DHT11-001",
                batch_id="batch-1",
                db=mock_db,
                current_user=manufacturer_user,
            )

        assert exc_info.value.status_code == 403
        assert "own batches" in str(exc_info.value.detail)

    def test_bind_nonexistent_device_returns_404(
        self, mock_db, manufacturer_user
    ):
        mock_db.query.return_value.filter.return_value.first.return_value = None

        with pytest.raises(HTTPException) as exc_info:
            bind_device_to_batch(
                device_id="DHT11-999",
                batch_id="batch-1",
                db=mock_db,
                current_user=manufacturer_user,
            )

        assert exc_info.value.status_code == 404

    def test_bind_nonexistent_batch_returns_404(
        self, mock_db, manufacturer_user, mock_device
    ):
        mock_db.query.return_value.filter.return_value.first.side_effect = [
            mock_device,
            None,
        ]

        with pytest.raises(HTTPException) as exc_info:
            bind_device_to_batch(
                device_id="DHT11-001",
                batch_id="batch-999",
                db=mock_db,
                current_user=manufacturer_user,
            )

        assert exc_info.value.status_code == 404


class TestIoTServiceDeviceBatchResolution:
    def _make_query_side_effect(self, device, batch):
        calls = [device, batch, device]
        def side_effect(*args, **kwargs):
            if calls:
                return calls.pop(0)
            return None
        return side_effect

    def test_process_reading_uses_bound_batch_id(self, mock_db):
        device = MagicMock()
        device.device_id = "DHT11-001"
        device.batch_id = "bound-batch-1"
        device.last_seen = None
        device.last_temperature = None
        device.last_humidity = None
        device.status = "Active"

        batch = MagicMock()
        batch.id = "bound-batch-1"
        batch.batch_number = "BAT-BOUND"
        batch.medicine = None
        batch.status = "Created"
        batch.expiry_date = datetime.utcnow() + timedelta(days=365)

        mock_db.query.return_value.filter.return_value.first.side_effect = self._make_query_side_effect(device, batch)

        with patch(
            "backend.services.iot_service.AlertService"
        ) as mock_alert_service, patch(
            "backend.services.decision_service.DecisionService"
        ) as mock_decision_service, patch(
            "backend.services.iot_service.upload_json", return_value="QmCID"
        ) as mock_upload, patch(
            "backend.services.iot_service.BlockchainTransaction"
        ) as mock_bc_tx:
            mock_alert_service.create_high_temperature_alert.return_value = MagicMock()
            mock_alert_service.create_high_humidity_alert.return_value = MagicMock()
            mock_alert_service.create_near_expiry_alert.return_value = MagicMock()
            mock_alert_service.create_blockchain_failure_alert.return_value = MagicMock()
            mock_decision_service.run_decision_engine.return_value = {
                "decision": {}
            }

            result = IoTService.process_device_reading(
                db=mock_db,
                batch_id="wrong-batch",
                temperature=5.0,
                humidity=45.0,
                device_id="DHT11-001",
            )

        assert result["telemetry"]["batch_id"] == "bound-batch-1"
        mock_db.add.assert_called()
        mock_db.commit.assert_called()

    def test_process_reading_falls_back_to_provided_batch_id(self, mock_db):
        device = MagicMock()
        device.device_id = "DHT11-001"
        device.batch_id = None
        device.last_seen = None
        device.last_temperature = None
        device.last_humidity = None
        device.status = "Active"

        batch = MagicMock()
        batch.id = "provided-batch-1"
        batch.batch_number = "BAT-PROV"
        batch.medicine = None
        batch.status = "Created"
        batch.expiry_date = datetime.utcnow() + timedelta(days=365)

        mock_db.query.return_value.filter.return_value.first.side_effect = self._make_query_side_effect(device, batch)

        with patch(
            "backend.services.iot_service.AlertService"
        ) as mock_alert_service, patch(
            "backend.services.decision_service.DecisionService"
        ) as mock_decision_service, patch(
            "backend.services.iot_service.upload_json", return_value="QmCID"
        ) as mock_upload, patch(
            "backend.services.iot_service.BlockchainTransaction"
        ) as mock_bc_tx:
            mock_alert_service.create_high_temperature_alert.return_value = MagicMock()
            mock_alert_service.create_high_humidity_alert.return_value = MagicMock()
            mock_alert_service.create_near_expiry_alert.return_value = MagicMock()
            mock_alert_service.create_blockchain_failure_alert.return_value = MagicMock()
            mock_decision_service.run_decision_engine.return_value = {
                "decision": {}
            }

            result = IoTService.process_device_reading(
                db=mock_db,
                batch_id="provided-batch-1",
                temperature=5.0,
                humidity=45.0,
                device_id="DHT11-001",
            )

        assert result["telemetry"]["batch_id"] == "provided-batch-1"
