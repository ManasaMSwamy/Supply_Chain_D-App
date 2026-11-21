from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException

from backend.routes.medicines import create_medicine
from backend.routes.batches import create_batch, handle_batch_transfer


@pytest.fixture
def mock_db():
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = None
    return db


@pytest.fixture
def mock_current_user():
    user = MagicMock()
    user.id = "user-1"
    user.role = "Manufacturer"
    user.username = "manufacturer1"
    return user


@pytest.fixture
def mock_medicine():
    med = MagicMock()
    med.id = "med-1"
    med.name = "Test Med"
    med.code = "TEST-001"
    med.approval_status = "Approved"
    return med


@pytest.fixture
def mock_manufacturer():
    mfr = MagicMock()
    mfr.id = "mfr-1"
    mfr.role = "Manufacturer"
    return mfr


@pytest.fixture
def mock_owner():
    owner = MagicMock()
    owner.id = "user-1"
    return owner


@pytest.fixture
def mock_batch():
    batch = MagicMock()
    batch.id = "batch-1"
    batch.batch_number = "BAT-001"
    batch.medicine_id = "med-1"
    batch.manufacturer_id = "mfr-1"
    batch.current_owner_id = "user-1"
    batch.quantity = 100
    batch.manufacture_date = datetime(2026, 1, 1)
    batch.expiry_date = datetime(2027, 1, 1)
    batch.status = "Created"
    batch.qr_code_hash = "qr-hash"
    batch.ipfs_hash = "QmHash"
    batch.smart_contract_address = "0xa03D5CDE96748453c07a784E7F95481238f98B5e"
    batch.medicine = MagicMock()
    batch.medicine.code = "TEST-001"
    return batch


def test_register_medicine_blockchain_success(mock_db, mock_current_user, mock_manufacturer, mock_medicine):
    mock_db.query.return_value.filter.return_value.first.side_effect = [
        None,
        None,
        mock_manufacturer,
        mock_owner,
    ]

    receipt = {
        "tx_hash": "0xabc123",
        "block_number": 10,
        "block_hash": "0xdef456",
        "gas_used": 50000,
        "from_address": "0xManufacturer",
        "to_address": "0xContract",
        "status": "success",
    }

    with patch("backend.blockchain.blockchain.register_medicine", return_value=receipt), \
         patch("backend.routes.medicines.BlockchainTransaction") as mock_bc_tx:
        medicine_in = MagicMock()
        medicine_in.name = "Test"
        medicine_in.code = "TEST"
        medicine_in.description = "Desc"
        medicine_in.min_temp = 2.0
        medicine_in.max_temp = 8.0
        medicine_in.min_humidity = 30.0
        medicine_in.max_humidity = 70.0
        medicine_in.generic_name = "Gen"
        medicine_in.brand_name = "Brand"
        medicine_in.manufacturer_name = "Mfr"
        medicine_in.license_number = "LIC"
        medicine_in.dosage_form = "Tab"
        medicine_in.strength = "500mg"
        medicine_in.shelf_life = "24M"
        medicine_in.image_data = "data"
        medicine_in.packaging_image = None
        medicine_in.license_image = None
        medicine_in.composition = None

        result = create_medicine(medicine_in=medicine_in, db=mock_db, current_user=mock_current_user)

    mock_bc_tx.assert_called_once()
    bc_tx_kwargs = mock_bc_tx.call_args[1]
    assert bc_tx_kwargs["tx_hash"] == "0xabc123"
    assert bc_tx_kwargs["block_number"] == 10
    assert bc_tx_kwargs["block_hash"] == "0xdef456"
    assert bc_tx_kwargs["from_address"] == "0xManufacturer"
    assert bc_tx_kwargs["to_address"] == "0xContract"
    assert bc_tx_kwargs["action"] == "RegisterMedicine"


def test_register_medicine_blockchain_failure(mock_db, mock_current_user, mock_manufacturer, mock_medicine):
    mock_db.query.return_value.filter.return_value.first.side_effect = [
        None,
        None,
        mock_manufacturer,
        mock_owner,
    ]

    with patch("backend.blockchain.blockchain.register_medicine", side_effect=RuntimeError("Chain down")):
        medicine_in = MagicMock()
        medicine_in.name = "Test"
        medicine_in.code = "TEST"
        medicine_in.description = "Desc"
        medicine_in.min_temp = 2.0
        medicine_in.max_temp = 8.0
        medicine_in.min_humidity = 30.0
        medicine_in.max_humidity = 70.0
        medicine_in.generic_name = "Gen"
        medicine_in.brand_name = "Brand"
        medicine_in.manufacturer_name = "Mfr"
        medicine_in.license_number = "LIC"
        medicine_in.dosage_form = "Tab"
        medicine_in.strength = "500mg"
        medicine_in.shelf_life = "24M"
        medicine_in.image_data = "data"
        medicine_in.packaging_image = None
        medicine_in.license_image = None
        medicine_in.composition = None

        result = create_medicine(medicine_in=medicine_in, db=mock_db, current_user=mock_current_user)

    # The DB row is authoritative: the API must return the saved medicine (201)
    # and not falsely 500. This mirrors /api/batches behaviour and lets the admin
    # approve the medicine once the chain is back.
    assert result is not None
    assert result.name == "Test"
    assert result.code == "TEST"
    assert result.approval_status == "Pending"


def test_create_batch_blockchain_success(mock_db, mock_current_user, mock_medicine, mock_manufacturer, mock_owner, mock_batch):
    mock_db.query.return_value.filter.return_value.first.side_effect = [
        mock_medicine,
        mock_manufacturer,
        mock_owner,
        None,
    ]

    receipt = {
        "tx_hash": "0xstore123",
        "block_number": 20,
        "block_hash": "0xstore456",
        "gas_used": 120000,
        "from_address": "0xManufacturer",
        "to_address": "0xContract",
        "status": "success",
    }

    with patch("backend.blockchain.blockchain.store_batch", return_value=receipt), \
         patch("backend.routes.batches.Batch") as mock_batch_model, \
         patch("backend.routes.batches.BlockchainTransaction") as mock_bc_tx:
        mock_batch_model.return_value = mock_batch

        batch_in = MagicMock()
        batch_in.medicine_id = "med-1"
        batch_in.manufacturer_id = "mfr-1"
        batch_in.current_owner_id = "owner-1"
        batch_in.quantity = 100
        batch_in.manufacture_date = datetime(2026, 1, 1)
        batch_in.expiry_date = datetime(2027, 1, 1)
        batch_in.ipfs_hash = "QmHash"
        batch_in.smart_contract_address = "0xa03D5CDE96748453c07a784E7F95481238f98B5e"

        result = create_batch(batch_in=batch_in, db=mock_db, current_user=mock_current_user)

    assert result == mock_batch
    mock_bc_tx.assert_called_once()
    bc_tx_kwargs = mock_bc_tx.call_args[1]
    assert bc_tx_kwargs["tx_hash"] == "0xstore123"
    assert bc_tx_kwargs["block_number"] == 20
    assert bc_tx_kwargs["block_hash"] == "0xstore456"
    assert bc_tx_kwargs["from_address"] == "0xManufacturer"
    assert bc_tx_kwargs["to_address"] == "0xContract"


def test_create_batch_blockchain_failure(mock_db, mock_current_user, mock_medicine, mock_manufacturer, mock_owner, mock_batch):
    mock_db.query.return_value.filter.return_value.first.side_effect = [
        mock_medicine,
        mock_manufacturer,
        mock_owner,
        None,
    ]

    with patch("backend.blockchain.blockchain.store_batch", side_effect=RuntimeError("Chain down")), \
         patch("backend.routes.batches.Batch") as mock_batch_model:
        mock_batch_model.return_value = mock_batch

        batch_in = MagicMock()
        batch_in.medicine_id = "med-1"
        batch_in.manufacturer_id = "mfr-1"
        batch_in.current_owner_id = "owner-1"
        batch_in.quantity = 100
        batch_in.manufacture_date = datetime(2026, 1, 1)
        batch_in.expiry_date = datetime(2027, 1, 1)
        batch_in.ipfs_hash = "QmHash"
        batch_in.smart_contract_address = "0xa03D5CDE96748453c07a784E7F95481238f98B5e"

        result = create_batch(batch_in=batch_in, db=mock_db, current_user=mock_current_user)

    assert result == mock_batch
    assert result.blockchain_registration_status == "FAILED"
    assert result.blockchain_tx_hash is None


def test_transfer_ownership_blockchain_success(mock_db, mock_current_user, mock_batch):
    recipient = MagicMock()
    recipient.id = "recipient-1"
    recipient.username = "distributor1"
    recipient.role = "Distributor"

    receipt = {
        "tx_hash": "0xtransfer123",
        "block_number": 30,
        "block_hash": "0xtransfer456",
        "gas_used": 80000,
        "from_address": "0xOwner",
        "to_address": "0xRecipient",
        "status": "success",
    }

    with patch("backend.blockchain.blockchain.transfer_ownership", return_value=receipt), \
         patch("backend.blockchain.blockchain.connect_to_ganache", return_value=MagicMock()), \
         patch("backend.blockchain.wallet.resolve_blockchain_address", return_value="0xRecipient"), \
         patch("backend.routes.batches.BlockchainTransaction") as mock_bc_tx:
        mock_db.query.return_value.filter.return_value.first.side_effect = [
            mock_batch,
            recipient,
        ]

        batch_in = MagicMock()
        batch_in.batch_id = "batch-1"
        batch_in.to_user_id = "recipient-1"

        result = handle_batch_transfer(batch_in=batch_in, db=mock_db, current_user=mock_current_user)

    assert result["message"] == "Batch transferred successfully"
    assert result["batch"]["current_owner_id"] == "recipient-1"
    assert result["batch"]["status"] == "InTransit"
    mock_bc_tx.assert_called_once()
    bc_tx_kwargs = mock_bc_tx.call_args[1]
    assert bc_tx_kwargs["tx_hash"] == "0xtransfer123"
    assert bc_tx_kwargs["block_number"] == 30
    assert bc_tx_kwargs["block_hash"] == "0xtransfer456"
    assert bc_tx_kwargs["from_address"] == "0xOwner"
    assert bc_tx_kwargs["to_address"] == "0xRecipient"


def test_transfer_ownership_blockchain_failure(mock_db, mock_current_user, mock_batch):
    recipient = MagicMock()
    recipient.id = "recipient-1"
    recipient.username = "distributor1"
    recipient.role = "Distributor"

    with patch("backend.blockchain.blockchain.transfer_ownership", side_effect=RuntimeError("Chain down")), \
         patch("backend.blockchain.blockchain.connect_to_ganache", return_value=MagicMock()), \
         patch("backend.blockchain.wallet.resolve_blockchain_address", return_value="0xRecipient"):
        mock_db.query.return_value.filter.return_value.first.side_effect = [
            mock_batch,
            recipient,
        ]

        batch_in = MagicMock()
        batch_in.batch_id = "batch-1"
        batch_in.to_user_id = "recipient-1"

        with pytest.raises(HTTPException) as exc_info:
            handle_batch_transfer(batch_in=batch_in, db=mock_db, current_user=mock_current_user)

    assert exc_info.value.status_code == 500
    assert "Blockchain transfer failed" in str(exc_info.value.detail)
    mock_db.rollback.assert_called_once()
