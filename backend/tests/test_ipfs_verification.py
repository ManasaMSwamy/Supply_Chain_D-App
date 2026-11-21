from unittest.mock import MagicMock, patch
import pytest

from backend.routes.verify import _ipfs_status


def test_ipfs_status_no_cid():
    result = _ipfs_status(None)
    assert result["status"] == "UNAVAILABLE"
    assert "No IPFS reference" in result["detail"]
    assert result["cid"] is None


def test_ipfs_status_empty_cid():
    result = _ipfs_status("")
    assert result["status"] == "UNAVAILABLE"
    assert result["cid"] is None


def test_ipfs_status_valid_cid():
    with patch("backend.routes.verify.get_file") as mock_get_file:
        mock_get_file.return_value = b'{"test": "content"}'
        result = _ipfs_status("QmRqBbZS6nf8w49dAjCvreSTWNt2u1pfj919W6mNrsmcsj")
        assert result["status"] == "VERIFIED"
        assert "resolved successfully" in result["detail"]
        assert result["cid"] == "QmRqBbZS6nf8w49dAjCvreSTWNt2u1pfj919W6mNrsmcsj"


def test_ipfs_status_invalid_cid():
    with patch("backend.routes.verify.get_file") as mock_get_file:
        mock_get_file.side_effect = FileNotFoundError("CID not found")
        result = _ipfs_status("QmInvalidCID")
        assert result["status"] == "UNAVAILABLE"
        assert "verification unavailable" in result["detail"]
        assert result["cid"] == "QmInvalidCID"


def test_ipfs_status_timeout():
    with patch("backend.routes.verify.get_file") as mock_get_file:
        mock_get_file.side_effect = TimeoutError("Request timed out")
        result = _ipfs_status("QmTimeoutCID")
        assert result["status"] == "UNAVAILABLE"
        assert result["cid"] == "QmTimeoutCID"


def test_ipfs_status_connection_error():
    with patch("backend.routes.verify.get_file") as mock_get_file:
        mock_get_file.side_effect = ConnectionError("Connection refused")
        result = _ipfs_status("QmConnectionError")
        assert result["status"] == "UNAVAILABLE"
        assert result["cid"] == "QmConnectionError"
