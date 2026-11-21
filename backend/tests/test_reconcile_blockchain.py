import json
import os
import sys
from io import StringIO
from unittest.mock import MagicMock, patch

import pytest

from backend.tools.reconcile_blockchain import (
    BatchReconciliationResult,
    STATUS_MATCH,
    STATUS_MISMATCH,
    STATUS_NOT_FOUND,
    STATUS_ERROR,
    reconcile_batch,
    run_reconciliation,
    _write_csv,
    _write_json,
    main,
)


@pytest.fixture
def mock_db_batch():
    batch = MagicMock()
    batch.id = "batch-123"
    batch.batch_number = "BAT-001"
    batch.quantity = 100
    batch.qr_code_hash = "QR123"
    batch.ipfs_hash = "QmHash"
    batch.smart_contract_address = "0xa03D5CDE96748453c07a784E7F95481238f98B5e"
    return batch


@pytest.fixture
def mock_w3():
    w3 = MagicMock()
    w3.is_connected.return_value = True
    w3.to_checksum_address.side_effect = lambda x: x
    w3.eth.get_code.return_value = b"0x1234"
    return w3


@pytest.fixture
def mock_contract(mock_w3):
    contract = MagicMock()
    contract.address = "0xa03D5CDE96748453c07a784E7F95481238f98B5e"
    contract.functions.getBatch.return_value.call.return_value = (
        "batch-123",
        "BAT-001",
        "MED-001",
        100,
        "QR123",
        "0xOwner",
        "QmHash",
        True,
    )
    contract.functions.verifyBatch.return_value.call.return_value = True
    return contract


def test_reconcile_batch_match(mock_db_batch, mock_w3, mock_contract):
    mock_db = MagicMock()
    result = reconcile_batch(mock_db, mock_w3, mock_contract, mock_db_batch)
    assert result.status == STATUS_MATCH
    assert result.db_quantity == 100
    assert result.blockchain_quantity == 100
    assert result.error is None


def test_reconcile_batch_mismatch_quantity(mock_db_batch, mock_w3, mock_contract):
    mock_db = MagicMock()
    mock_db_batch.quantity = 200
    result = reconcile_batch(mock_db, mock_w3, mock_contract, mock_db_batch)
    assert result.status == STATUS_MISMATCH
    assert "quantity" in result.error


def test_reconcile_batch_missing_contract_address(mock_db_batch, mock_w3, mock_contract):
    mock_db = MagicMock()
    mock_db_batch.smart_contract_address = None
    result = reconcile_batch(mock_db, mock_w3, mock_contract, mock_db_batch)
    assert result.status == STATUS_NOT_FOUND
    assert "smart_contract_address" in result.error


def test_reconcile_batch_blockchain_connection_error(mock_db_batch, mock_w3, mock_contract):
    mock_db = MagicMock()
    mock_contract.functions.getBatch.return_value.call.side_effect = Exception("RPC error")
    result = reconcile_batch(mock_db, mock_w3, mock_contract, mock_db_batch)
    assert result.status == STATUS_ERROR
    assert "RPC error" in result.error


def test_run_reconciliation_batch_id_filter(mock_db_batch, mock_w3, mock_contract):
    mock_db = MagicMock()
    mock_query = MagicMock()
    mock_query.filter.return_value = mock_query
    mock_query.all.return_value = [mock_db_batch]
    mock_db.query.return_value = mock_query

    results = run_reconciliation(mock_db, mock_w3, mock_contract, batch_id="batch-123")
    assert len(results) == 1
    assert results[0].batch_id == "batch-123"


def test_run_reconciliation_no_filter(mock_db_batch, mock_w3, mock_contract):
    mock_db = MagicMock()
    mock_query = MagicMock()
    mock_query.all.return_value = [mock_db_batch, mock_db_batch]
    mock_db.query.return_value = mock_query

    results = run_reconciliation(mock_db, mock_w3, mock_contract)
    assert len(results) == 2


def test_write_csv(tmp_path):
    results = [
        BatchReconciliationResult(
            batch_id="b1",
            batch_number="B1",
            status=STATUS_MATCH,
            db_quantity=10,
            blockchain_quantity=10,
        )
    ]
    csv_path = str(tmp_path / "report.csv")
    _write_csv(results, csv_path)
    with open(csv_path, "r", encoding="utf-8") as f:
        content = f.read()
    assert "b1" in content
    assert "MATCH" in content


def test_write_json(tmp_path):
    results = [
        BatchReconciliationResult(
            batch_id="b1",
            batch_number="B1",
            status=STATUS_MATCH,
            db_quantity=10,
            blockchain_quantity=10,
        )
    ]
    json_path = str(tmp_path / "report.json")
    _write_json(results, json_path)
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    assert len(data) == 1
    assert data[0]["batch_id"] == "b1"
    assert data[0]["status"] == STATUS_MATCH


def test_main_csv_output(tmp_path, mock_w3, mock_contract, mock_db_batch, monkeypatch):
    csv_path = str(tmp_path / "report.csv")
    monkeypatch.setenv("CONTRACT_ADDRESS", "0xa03D5CDE96748453c07a784E7F95481238f98B5e")
    monkeypatch.setenv("GANACHE_RPC", "http://127.0.0.1:8545")

    mock_db = MagicMock()
    mock_query = MagicMock()
    mock_query.all.return_value = [mock_db_batch]
    mock_db.query.return_value = mock_query

    with patch("backend.tools.reconcile_blockchain.SessionLocal", return_value=mock_db), \
         patch("backend.tools.reconcile_blockchain.Web3", return_value=mock_w3), \
         patch("backend.tools.reconcile_blockchain.load_contract", return_value=mock_contract), \
         patch("backend.tools.reconcile_blockchain.SQLALCHEMY_AVAILABLE", True), \
         patch("backend.tools.reconcile_blockchain.WEB3_AVAILABLE", True), \
         patch("sys.argv", ["reconcile_blockchain", "--csv", csv_path]):
        rc = main()

    assert os.path.exists(csv_path)
    assert rc == 0


def test_main_json_output(tmp_path, mock_w3, mock_contract, mock_db_batch, monkeypatch):
    json_path = str(tmp_path / "report.json")
    monkeypatch.setenv("CONTRACT_ADDRESS", "0xa03D5CDE96748453c07a784E7F95481238f98B5e")
    monkeypatch.setenv("GANACHE_RPC", "http://127.0.0.1:8545")

    mock_db = MagicMock()
    mock_query = MagicMock()
    mock_query.all.return_value = [mock_db_batch]
    mock_db.query.return_value = mock_query

    with patch("backend.tools.reconcile_blockchain.SessionLocal", return_value=mock_db), \
         patch("backend.tools.reconcile_blockchain.Web3", return_value=mock_w3), \
         patch("backend.tools.reconcile_blockchain.load_contract", return_value=mock_contract), \
         patch("backend.tools.reconcile_blockchain.SQLALCHEMY_AVAILABLE", True), \
         patch("backend.tools.reconcile_blockchain.WEB3_AVAILABLE", True), \
         patch("sys.argv", ["reconcile_blockchain", "--json", json_path]):
        rc = main()

    assert os.path.exists(json_path)
    assert rc == 0


def test_main_no_blockchain_transaction(mock_w3, mock_contract, mock_db_batch, monkeypatch):
    monkeypatch.setenv("CONTRACT_ADDRESS", "0xa03D5CDE96748453c07a784E7F95481238f98B5e")
    monkeypatch.setenv("GANACHE_RPC", "http://127.0.0.1:8545")

    mock_db = MagicMock()
    mock_query = MagicMock()
    mock_query.all.return_value = [mock_db_batch]
    mock_db.query.return_value = mock_query

    with patch("backend.tools.reconcile_blockchain.SessionLocal", return_value=mock_db), \
         patch("backend.tools.reconcile_blockchain.Web3", return_value=mock_w3), \
         patch("backend.tools.reconcile_blockchain.load_contract", return_value=mock_contract), \
         patch("backend.tools.reconcile_blockchain.SQLALCHEMY_AVAILABLE", True), \
         patch("backend.tools.reconcile_blockchain.WEB3_AVAILABLE", True), \
         patch("sys.argv", ["reconcile_blockchain"]):
        main()

    mock_w3.eth.send_transaction.assert_not_called()
    mock_db.add.assert_not_called()
    mock_db.commit.assert_not_called()


def test_main_batch_id_filter(mock_w3, mock_contract, mock_db_batch, monkeypatch):
    monkeypatch.setenv("CONTRACT_ADDRESS", "0xa03D5CDE96748453c07a784E7F95481238f98B5e")
    monkeypatch.setenv("GANACHE_RPC", "http://127.0.0.1:8545")

    mock_db = MagicMock()
    mock_query = MagicMock()
    mock_query.filter.return_value = mock_query
    mock_query.all.return_value = [mock_db_batch]
    mock_db.query.return_value = mock_query

    with patch("backend.tools.reconcile_blockchain.SessionLocal", return_value=mock_db), \
         patch("backend.tools.reconcile_blockchain.Web3", return_value=mock_w3), \
         patch("backend.tools.reconcile_blockchain.load_contract", return_value=mock_contract), \
         patch("backend.tools.reconcile_blockchain.SQLALCHEMY_AVAILABLE", True), \
         patch("backend.tools.reconcile_blockchain.WEB3_AVAILABLE", True), \
         patch("sys.argv", ["reconcile_blockchain", "--batch-id", "batch-123"]):
        rc = main()

    mock_db.query.assert_called()
    assert rc == 0


def test_main_contract_unavailable(monkeypatch):
    monkeypatch.setenv("CONTRACT_ADDRESS", "0xa03D5CDE96748453c07a784E7F95481238f98B5e")
    monkeypatch.setenv("GANACHE_RPC", "http://127.0.0.1:8545")

    mock_w3 = MagicMock()
    mock_w3.is_connected.return_value = True
    mock_w3.eth.get_code.return_value = b""

    with patch("backend.tools.reconcile_blockchain.SessionLocal", return_value=MagicMock()), \
         patch("backend.tools.reconcile_blockchain.Web3", return_value=mock_w3), \
         patch("backend.tools.reconcile_blockchain.SQLALCHEMY_AVAILABLE", True), \
         patch("backend.tools.reconcile_blockchain.WEB3_AVAILABLE", True), \
         patch("sys.argv", ["reconcile_blockchain"]):
        rc = main()

    assert rc == 1


def test_main_web3_unavailable(monkeypatch):
    monkeypatch.setenv("CONTRACT_ADDRESS", "0xa03D5CDE96748453c07a784E7F95481238f98B5e")

    with patch("backend.tools.reconcile_blockchain.SQLALCHEMY_AVAILABLE", True), \
         patch("backend.tools.reconcile_blockchain.WEB3_AVAILABLE", False), \
         patch("sys.argv", ["reconcile_blockchain"]):
        rc = main()

    assert rc == 1
