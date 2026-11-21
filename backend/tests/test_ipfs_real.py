import pytest
from unittest.mock import patch
from backend.routes.verify import _ipfs_status
from backend.ipfs.ipfs import get_file


class TestRealIPFSRetrieval:
    """Test IPFS retrieval against the real Kubo daemon."""

    def test_get_file_real_cid(self):
        """The known valid CID should be retrievable from the local Kubo node."""
        cid = "QmRqBbZS6nf8w49dAjCvreSTWNt2u1pfj919W6mNrsmcsj"
        content = get_file(cid)
        assert isinstance(content, bytes)
        assert len(content) > 0
        decoded = content.decode("utf-8")
        assert "BAT-SDG-2026-0012" in decoded

    def test_ipfs_status_real_cid(self):
        """_ipfs_status should return VERIFIED for a resolvable CID."""
        with patch("backend.routes.verify.get_file") as mock_get_file:
            mock_get_file.return_value = b'{"batch_number": "BAT-SDG-2026-0012"}'
            result = _ipfs_status("QmRqBbZS6nf8w49dAjCvreSTWNt2u1pfj919W6mNrsmcsj")
            assert result["status"] == "VERIFIED"
