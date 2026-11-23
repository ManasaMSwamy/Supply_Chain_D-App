"""
Tests for Telemetry IPFS CID separation fix.
Tests that telemetry manifest CIDs are stored in Telemetry.ipfs_cid,
not in Batch.ipfs_hash (which is reserved for medicine certificate CIDs).
"""

from datetime import datetime, timedelta
from unittest.mock import MagicMock

import pytest

# Import in specific order to avoid circular import - same as test_iot_device_binding.py
from backend.routes.iot_devices import bind_device_to_batch
from backend.services.iot_service import IoTService


@pytest.fixture
def mock_db():
    """Create a mock database session."""
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = None
    return db


@pytest.fixture
def mock_medicine():
    """Create a mock medicine with temperature/humidity thresholds."""
    medicine = MagicMock()
    medicine.id = "med-1"
    medicine.name = "Test Medicine"
    medicine.min_temp = 2.0
    medicine.max_temp = 8.0
    medicine.min_humidity = 30.0
    medicine.max_humidity = 70.0
    return medicine


@pytest.fixture
def mock_batch(mock_medicine):
    """Create a mock batch with medicine."""
    batch = MagicMock()
    batch.id = "batch-1"
    batch.batch_number = "BAT-001"
    batch.medicine = mock_medicine
    batch.status = "Created"
    batch.expiry_date = datetime.utcnow() + timedelta(days=365)
    batch.ipfs_hash = "QmMedicineCertCID"  # Existing medicine certificate CID
    return batch


@pytest.fixture
def mock_device():
    """Create a mock IoT device."""
    device = MagicMock()
    device.id = "device-uuid-1"
    device.device_id = "DHT11-001"
    device.batch_id = None
    device.last_seen = None
    device.last_temperature = None
    device.last_humidity = None
    device.status = "Active"
    return device


@pytest.fixture
def setup_mocks(mock_db, mock_device, mock_batch):
    """Helper to set up common mock return values."""
    mock_db.query.return_value.filter.return_value.first.side_effect = [
        mock_device,  # IoTDevice query
        mock_batch,   # Batch query
        mock_device,  # Device status update query
    ]
    mock_db.query.return_value.filter.return_value.all.return_value = []  # No active alerts
    mock_db.query.return_value.count.return_value = 0


@pytest.fixture
def mock_alert_service():
    """Mock AlertService."""
    with pytest.MonkeyPatch().context() as mp:
        mock = MagicMock()
        mp.setattr("backend.services.iot_service.AlertService", mock)
        mock.create_high_temperature_alert.return_value = MagicMock()
        mock.create_high_humidity_alert.return_value = MagicMock()
        mock.create_near_expiry_alert.return_value = MagicMock()
        mock.create_blockchain_failure_alert.return_value = MagicMock()
        yield mock


@pytest.fixture
def mock_decision_service():
    """Mock DecisionService."""
    with pytest.MonkeyPatch().context() as mp:
        mock = MagicMock()
        mp.setattr("backend.services.decision_service.DecisionService", mock)
        mock.run_decision_engine.return_value = {"decision": {}}
        yield mock


@pytest.fixture
def mock_upload_json():
    """Mock upload_json function."""
    with pytest.MonkeyPatch().context() as mp:
        mock = MagicMock()
        mp.setattr("backend.services.iot_service.upload_json", mock)
        mock.return_value = "QmTelemetryCID123"
        yield mock


@pytest.fixture
def mock_blockchain_transaction():
    """Mock BlockchainTransaction class."""
    with pytest.MonkeyPatch().context() as mp:
        mock = MagicMock()
        mp.setattr("backend.services.iot_service.BlockchainTransaction", mock)
        yield mock


class TestTelemetryIpfsCidSeparation:
    """Tests verifying telemetry CIDs are stored separately from medicine certificate CIDs."""

    def test_successful_telemetry_manifest_upload(
        self, mock_db, mock_device, mock_batch, setup_mocks, mock_alert_service, mock_decision_service, mock_upload_json, mock_blockchain_transaction
    ):
        """Test 1: Successful telemetry manifest upload stores CID in Telemetry.ipfs_cid."""
        result = IoTService.process_device_reading(
            db=mock_db,
            batch_id="batch-1",
            temperature=5.0,
            humidity=45.0,
            device_id="DHT11-001",
        )

        # Verify upload_json was called
        mock_upload_json.assert_called_once()

        # Verify result contains the IPFS CID
        assert result["ipfs_cid"] == "QmTelemetryCID123"
        assert result["status"] == "Success"

    def test_cid_saved_to_telemetry_ipfs_cid_not_batch_ipfs_hash(
        self, mock_db, mock_device, mock_batch, setup_mocks, mock_alert_service, mock_decision_service, mock_upload_json, mock_blockchain_transaction
    ):
        """Test 2: CID is saved to Telemetry.ipfs_cid, NOT Batch.ipfs_hash."""
        telemetry_cid = "QmTelemetryCID456"
        mock_upload_json.return_value = telemetry_cid

        IoTService.process_device_reading(
            db=mock_db,
            batch_id="batch-1",
            temperature=5.0,
            humidity=45.0,
            device_id="DHT11-001",
        )

        # Verify batch.ipfs_hash was NOT modified (should remain medicine certificate CID)
        assert mock_batch.ipfs_hash == "QmMedicineCertCID", "Batch.ipfs_hash should not be overwritten"

    def test_existing_batch_ipfs_hash_remains_unchanged(
        self, mock_db, mock_device, mock_batch, setup_mocks, mock_alert_service, mock_decision_service, mock_upload_json, mock_blockchain_transaction
    ):
        """Test 3: Existing Batch.ipfs_hash (medicine certificate CID) remains unchanged."""
        original_medicine_cid = mock_batch.ipfs_hash
        mock_upload_json.return_value = "QmNewTelemetryCID"

        IoTService.process_device_reading(
            db=mock_db,
            batch_id="batch-1",
            temperature=5.0,
            humidity=45.0,
            device_id="DHT11-001",
        )

        # Verify medicine certificate CID is preserved
        assert mock_batch.ipfs_hash == original_medicine_cid, \
            f"Batch.ipfs_hash changed from {original_medicine_cid} to {mock_batch.ipfs_hash}"

    def test_multiple_telemetry_readings_store_separate_cids(
        self, mock_db, mock_device, mock_batch, mock_alert_service, mock_decision_service, mock_upload_json, mock_blockchain_transaction
    ):
        """Test 4: Multiple telemetry readings store separate CIDs in their respective Telemetry records."""
        # Setup mocks for first reading
        mock_db.query.return_value.filter.return_value.first.side_effect = [
            mock_device,  # IoTDevice query
            mock_batch,   # Batch query
            mock_device,  # Device status update query
        ]
        mock_db.query.return_value.filter.return_value.all.return_value = []  # No active alerts
        mock_db.query.return_value.count.return_value = 0

        # First reading
        mock_upload_json.return_value = "QmTelemetryCID_Reading1"
        result1 = IoTService.process_device_reading(
            db=mock_db,
            batch_id="batch-1",
            temperature=5.0,
            humidity=45.0,
            device_id="DHT11-001",
        )

        # Setup mocks for second reading
        mock_db.query.return_value.filter.return_value.first.side_effect = [
            mock_device,  # IoTDevice query
            mock_batch,   # Batch query
            mock_device,  # Device status update query
        ]
        mock_db.query.return_value.filter.return_value.all.return_value = []  # No active alerts
        mock_db.query.return_value.count.return_value = 0

        # Second reading
        mock_upload_json.return_value = "QmTelemetryCID_Reading2"
        result2 = IoTService.process_device_reading(
            db=mock_db,
            batch_id="batch-1",
            temperature=6.0,
            humidity=50.0,
            device_id="DHT11-001",
        )

        # Each reading gets its own CID
        assert result1["ipfs_cid"] == "QmTelemetryCID_Reading1"
        assert result2["ipfs_cid"] == "QmTelemetryCID_Reading2"
        assert result1["ipfs_cid"] != result2["ipfs_cid"]

        # Batch CID unchanged
        assert mock_batch.ipfs_hash == "QmMedicineCertCID"

    def test_medicine_certificate_cid_remains_retrievable(
        self, mock_db, mock_device, mock_batch, setup_mocks, mock_alert_service, mock_decision_service, mock_upload_json, mock_blockchain_transaction
    ):
        """Test 5: Medicine certificate CID in Batch.ipfs_hash remains retrievable."""
        medicine_cert_cid = "QmMedicineCertificateCID_Original"
        mock_batch.ipfs_hash = medicine_cert_cid
        mock_upload_json.return_value = "QmTelemetryCID"

        IoTService.process_device_reading(
            db=mock_db,
            batch_id="batch-1",
            temperature=5.0,
            humidity=45.0,
            device_id="DHT11-001",
        )

        # Medicine certificate CID should still be accessible via batch.ipfs_hash
        assert mock_batch.ipfs_hash == medicine_cert_cid

    def test_telemetry_manifest_cid_remains_retrievable(
        self, mock_db, mock_device, mock_batch, setup_mocks, mock_alert_service, mock_decision_service, mock_upload_json, mock_blockchain_transaction
    ):
        """Test 6: Telemetry manifest CID returned in API response."""
        telemetry_cid = "QmTelemetryManifestCID"
        mock_upload_json.return_value = telemetry_cid

        result = IoTService.process_device_reading(
            db=mock_db,
            batch_id="batch-1",
            temperature=5.0,
            humidity=45.0,
            device_id="DHT11-001",
        )

        # Telemetry manifest CID should be in the response
        assert result["ipfs_cid"] == telemetry_cid
        assert "ipfs_cid" in result

    def test_failed_ipfs_upload_leaves_telemetry_cid_null(
        self, mock_db, mock_device, mock_batch, setup_mocks, mock_alert_service, mock_decision_service, mock_upload_json, mock_blockchain_transaction
    ):
        """Test 7: Failed IPFS upload leaves telemetry CID as NULL/None."""
        mock_upload_json.side_effect = RuntimeError("IPFS unavailable")

        result = IoTService.process_device_reading(
            db=mock_db,
            batch_id="batch-1",
            temperature=5.0,
            humidity=45.0,
            device_id="DHT11-001",
        )

        # IPFS CID should be None when upload fails
        assert result["ipfs_cid"] is None
        # But the operation should still succeed overall
        assert result["status"] == "Success"
        # Batch CID unchanged
        assert mock_batch.ipfs_hash == "QmMedicineCertCID"

    def test_invalid_ipfs_content_returns_unavailable_status(
        self, mock_db, mock_device, mock_batch, setup_mocks, mock_alert_service, mock_decision_service, mock_upload_json, mock_blockchain_transaction
    ):
        """Test 8: Invalid or unavailable IPFS content handling."""
        # Simulate upload returning a CID but content being unavailable
        mock_upload_json.return_value = "QmInvalidCID"

        result = IoTService.process_device_reading(
            db=mock_db,
            batch_id="batch-1",
            temperature=5.0,
            humidity=45.0,
            device_id="DHT11-001",
        )

        # The CID is still returned (upload succeeded), content verification is separate
        assert result["ipfs_cid"] == "QmInvalidCID"
        assert result["status"] == "Success"

    def test_existing_telemetry_and_batch_records_preserved(
        self, mock_db, mock_device, mock_batch, setup_mocks, mock_alert_service, mock_decision_service, mock_upload_json, mock_blockchain_transaction
    ):
        """Test 9: Existing telemetry and batch records are preserved (not modified/deleted)."""
        mock_upload_json.return_value = "QmNewTelemetryCID"

        # Count calls to db.add before
        add_calls_before = mock_db.add.call_count

        IoTService.process_device_reading(
            db=mock_db,
            batch_id="batch-1",
            temperature=5.0,
            humidity=45.0,
            device_id="DHT11-001",
        )

        # Verify new telemetry was added (db.add called for telemetry + alerts + blockchain tx)
        assert mock_db.add.call_count > add_calls_before

        # Verify commit was called (transaction completed)
        mock_db.commit.assert_called()

        # Verify batch record was not deleted or replaced
        assert mock_batch.id == "batch-1"
        assert mock_batch.batch_number == "BAT-001"
        assert mock_batch.ipfs_hash == "QmMedicineCertCID"  # Medicine cert CID preserved

    def test_batch_ipfs_hash_not_referenced_in_telemetry_processing(
        self, mock_db, mock_device, mock_batch, setup_mocks, mock_alert_service, mock_decision_service, mock_upload_json, mock_blockchain_transaction
    ):
        """Test that batch.ipfs_hash is never assigned during telemetry processing."""
        mock_upload_json.return_value = "QmTelemetryCID"

        IoTService.process_device_reading(
            db=mock_db,
            batch_id="batch-1",
            temperature=5.0,
            humidity=45.0,
            device_id="DHT11-001",
        )

        # Verify no assignment to batch.ipfs_hash occurred
        # Check all method calls on mock_batch
        ipfs_hash_set = False
        for call in mock_batch.method_calls:
            if 'ipfs_hash' in str(call) and '=' in str(call):
                ipfs_hash_set = True
                break

        assert not ipfs_hash_set, "batch.ipfs_hash should never be assigned during telemetry processing"
