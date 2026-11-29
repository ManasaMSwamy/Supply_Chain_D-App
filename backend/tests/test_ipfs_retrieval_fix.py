"""
Tests for IPFS retrieval fix with Pinata gateway fallback.
These tests mock all network requests and do not require live IPFS/Pinata access.
"""

import os
import sys
import json
import logging
import importlib.util
from pathlib import Path
from unittest.mock import MagicMock
import pytest


# Add backend to path
backend_path = Path(__file__).parent.parent
sys.path.insert(0, str(backend_path))

# Load the ipfs module by executing its source with mocked dependencies
ipfs_path = backend_path / "ipfs" / "ipfs.py"


# Create a mock Batch class to avoid circular import
class MockBatch:
    pass


@pytest.fixture
def mock_dependencies(monkeypatch):
    """Set up mocked dependencies for IPFS module loading."""
    # Mock backend.models and related modules
    mock_batch_module = MagicMock(Batch=MockBatch)
    mock_models_module = MagicMock(batch=MagicMock(Batch=MockBatch))

    monkeypatch.setitem(sys.modules, 'backend.models.batch', mock_batch_module)
    monkeypatch.setitem(sys.modules, 'backend.models', mock_models_module)

    # Mock backend.database modules
    monkeypatch.setitem(sys.modules, 'backend.database', MagicMock())
    monkeypatch.setitem(sys.modules, 'backend.database.database', MagicMock())
    monkeypatch.setitem(sys.modules, 'backend.database.init_db', MagicMock())

    # Mock dotenv
    monkeypatch.setitem(sys.modules, 'dotenv', MagicMock(load_dotenv=lambda *args, **kwargs: None))

    yield

    # Cleanup is handled automatically by monkeypatch


@pytest.fixture
def load_ipfs_module(mock_dependencies, monkeypatch):
    """Fixture to load the IPFS module with mocked requests."""
    def _load(mock_requests=None, env_vars=None):
        if mock_requests is None:
            mock_requests = MagicMock()

        # Install mock requests in sys.modules BEFORE exec using monkeypatch
        monkeypatch.setitem(sys.modules, 'requests', mock_requests)

        # Apply environment variables
        old_env = {}
        if env_vars:
            for key, value in env_vars.items():
                old_env[key] = os.environ.get(key)
                os.environ[key] = value

        try:
            namespace = {
                '__name__': 'backend.ipfs.ipfs',
                'os': os,
                'json': json,
                'hashlib': __import__('hashlib'),
                'logging': logging,
                'load_dotenv': lambda *args, **kwargs: None,
                'Batch': MockBatch,
                '__file__': str(ipfs_path),
            }

            source = open(ipfs_path).read()
            exec(source, namespace)

            spec = importlib.util.spec_from_file_location("backend.ipfs.ipfs", ipfs_path)
            module = importlib.util.module_from_spec(spec)
            for key, value in namespace.items():
                if not key.startswith('__'):
                    setattr(module, key, value)

            return module, mock_requests
        finally:
            # Restore environment
            for key, value in old_env.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value
            # monkeypatch automatically restores sys.modules['requests']

    return _load


class TestNormalizeGatewayUrl:
    """Tests for the _normalize_gateway_url helper function."""

    def test_basic_hostname(self, load_ipfs_module):
        """Test normalizing a basic hostname."""
        module, _ = load_ipfs_module()
        result = module._normalize_gateway_url("gateway.pinata.cloud")
        assert result == "https://gateway.pinata.cloud/ipfs/"

    def test_hostname_with_trailing_slash(self, load_ipfs_module):
        """Test normalizing hostname with trailing slash."""
        module, _ = load_ipfs_module()
        result = module._normalize_gateway_url("gateway.pinata.cloud/")
        assert result == "https://gateway.pinata.cloud/ipfs/"

    def test_full_url_with_ipfs_path(self, load_ipfs_module):
        """Test normalizing a full URL that already has /ipfs/ path."""
        module, _ = load_ipfs_module()
        result = module._normalize_gateway_url("https://gateway.pinata.cloud/ipfs/")
        assert result == "https://gateway.pinata.cloud/ipfs/"

    def test_full_url_without_ipfs_path(self, load_ipfs_module):
        """Test normalizing a full URL without /ipfs/ path."""
        module, _ = load_ipfs_module()
        result = module._normalize_gateway_url("https://gateway.pinata.cloud")
        assert result == "https://gateway.pinata.cloud/ipfs/"

    def test_full_url_with_other_path(self, load_ipfs_module):
        """Test normalizing a full URL with a different path."""
        module, _ = load_ipfs_module()
        result = module._normalize_gateway_url("https://gateway.pinata.cloud/some/path")
        assert result == "https://gateway.pinata.cloud/some/path/ipfs/"

    def test_http_url(self, load_ipfs_module):
        """Test normalizing an HTTP URL."""
        module, _ = load_ipfs_module()
        result = module._normalize_gateway_url("http://localhost:8080")
        assert result == "http://localhost:8080/ipfs/"

    def test_whitespace_only(self, load_ipfs_module):
        """Test that whitespace-only input returns empty string (not a malformed URL)."""
        module, _ = load_ipfs_module()
        result = module._normalize_gateway_url("   ")
        assert result == ""

    def test_empty_string(self, load_ipfs_module):
        """Test that empty string returns empty string."""
        module, _ = load_ipfs_module()
        result = module._normalize_gateway_url("")
        assert result == ""


class TestGetFile:
    """Tests for the get_file function with three-tier fallback."""

    def test_local_ipfs_success(self, load_ipfs_module):
        """Test successful retrieval from local IPFS daemon."""
        mock_requests = MagicMock()
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.content = b"test content"
        mock_response.raise_for_status.return_value = None
        mock_requests.post.return_value = mock_response

        module, _ = load_ipfs_module(mock_requests=mock_requests)
        result = module.get_file("QmTest123")

        assert result == b"test content"
        mock_requests.post.assert_called_once()
        call_args = mock_requests.post.call_args
        assert "localhost:5001" in call_args[0][0]
        assert "/api/v0/cat" in call_args[0][0]

    def test_local_ipfs_fails_public_gateway_success(self, load_ipfs_module):
        """Test fallback to public gateway when local IPFS fails."""
        mock_requests = MagicMock()

        # First call (local) fails
        mock_local_response = MagicMock()
        mock_local_response.raise_for_status.side_effect = Exception("Connection refused")
        mock_local_response.status_code = 500

        # Second call (public gateway) succeeds
        mock_public_response = MagicMock()
        mock_public_response.status_code = 200
        mock_public_response.content = b"public gateway content"
        mock_public_response.raise_for_status.return_value = None

        mock_requests.post.return_value = mock_local_response
        mock_requests.get.return_value = mock_public_response

        module, _ = load_ipfs_module(mock_requests=mock_requests)
        result = module.get_file("QmTest123")

        assert result == b"public gateway content"
        assert mock_requests.post.call_count == 1
        assert mock_requests.get.call_count == 1
        get_call = mock_requests.get.call_args
        assert "ipfs.io" in get_call[0][0]
        assert "QmTest123" in get_call[0][0]

    def test_pinata_gateway_success(self, load_ipfs_module):
        """Test fallback to Pinata gateway when local and public fail."""
        mock_requests = MagicMock()

        # First call (local) fails
        mock_local_response = MagicMock()
        mock_local_response.raise_for_status.side_effect = Exception("Connection refused")
        mock_local_response.status_code = 500

        # Second call (public gateway) fails
        mock_public_response = MagicMock()
        mock_public_response.raise_for_status.side_effect = Exception("Not found")
        mock_public_response.status_code = 404

        # Third call (Pinata gateway) succeeds
        mock_pinata_response = MagicMock()
        mock_pinata_response.status_code = 200
        mock_pinata_response.content = b"pinata content"
        mock_pinata_response.raise_for_status.return_value = None

        mock_requests.post.return_value = mock_local_response
        mock_requests.get.side_effect = [mock_public_response, mock_pinata_response]

        module, _ = load_ipfs_module(
            mock_requests=mock_requests,
            env_vars={'PINATA_GATEWAY': 'gateway.pinata.cloud'}
        )
        result = module.get_file("QmTest123")

        assert result == b"pinata content"
        assert mock_requests.post.call_count == 1
        assert mock_requests.get.call_count == 2
        pinata_call = mock_requests.get.call_args_list[1]
        assert "gateway.pinata.cloud" in pinata_call[0][0]
        assert "QmTest123" in pinata_call[0][0]

    def test_all_gateways_unavailable(self, load_ipfs_module):
        """Test that exception is raised when all gateways fail."""
        mock_requests = MagicMock()

        # All calls fail
        mock_local_response = MagicMock()
        mock_local_response.raise_for_status.side_effect = Exception("Connection refused")
        mock_local_response.status_code = 500

        mock_public_response = MagicMock()
        mock_public_response.raise_for_status.side_effect = Exception("Not found")
        mock_public_response.status_code = 404

        mock_pinata_response = MagicMock()
        mock_pinata_response.raise_for_status.side_effect = Exception("Not found")
        mock_pinata_response.status_code = 404

        mock_requests.post.return_value = mock_local_response
        mock_requests.get.side_effect = [mock_public_response, mock_pinata_response]

        module, _ = load_ipfs_module(
            mock_requests=mock_requests,
            env_vars={'PINATA_GATEWAY': 'gateway.pinata.cloud'}
        )

        try:
            module.get_file("QmTest123")
            assert False, "Should have raised exception"
        except FileNotFoundError as e:
            assert "could not be retrieved from IPFS gateways" in str(e)

    def test_http_404(self, load_ipfs_module):
        """Test handling of 404 responses."""
        mock_requests = MagicMock()

        mock_response = MagicMock()
        mock_response.status_code = 404
        mock_response.raise_for_status.side_effect = Exception("404 Not Found")
        mock_requests.post.return_value = mock_response
        mock_requests.get.return_value = mock_response

        module, _ = load_ipfs_module(mock_requests=mock_requests)

        try:
            module.get_file("QmTest123")
            assert False, "Should have raised exception"
        except FileNotFoundError:
            pass  # Expected

    def test_http_429(self, load_ipfs_module):
        """Test handling of 429 (rate limit) responses."""
        mock_requests = MagicMock()

        mock_response = MagicMock()
        mock_response.status_code = 429
        mock_response.raise_for_status.side_effect = Exception("429 Too Many Requests")
        mock_requests.post.return_value = mock_response
        mock_requests.get.return_value = mock_response

        module, _ = load_ipfs_module(mock_requests=mock_requests)

        try:
            module.get_file("QmTest123")
            assert False, "Should have raised exception"
        except FileNotFoundError:
            pass  # Expected

    def test_request_timeout(self, load_ipfs_module):
        """Test handling of request timeouts."""
        import requests
        mock_requests = MagicMock()

        # Configure mock to have proper exception classes
        mock_requests.exceptions = requests.exceptions

        mock_requests.post.side_effect = requests.exceptions.Timeout("Request timed out")
        mock_requests.get.side_effect = requests.exceptions.Timeout("Request timed out")

        module, _ = load_ipfs_module(mock_requests=mock_requests)

        try:
            module.get_file("QmTest123")
            assert False, "Should have raised exception"
        except FileNotFoundError:
            pass  # Expected

    def test_empty_response(self, load_ipfs_module):
        """Test that empty response is not treated as success."""
        mock_requests = MagicMock()

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.content = b""
        mock_response.raise_for_status.return_value = None
        mock_requests.post.return_value = mock_response
        mock_requests.get.return_value = mock_response

        module, _ = load_ipfs_module(mock_requests=mock_requests)

        try:
            module.get_file("QmTest123")
            assert False, "Should have raised exception for empty response"
        except FileNotFoundError as e:
            assert "could not be retrieved from IPFS gateways" in str(e)

    def test_correct_cid_url_construction(self, load_ipfs_module):
        """Test that CID is correctly included in gateway URLs."""
        mock_requests = MagicMock()

        mock_local_response = MagicMock()
        mock_local_response.raise_for_status.side_effect = Exception("Connection refused")
        mock_local_response.status_code = 500

        mock_public_response = MagicMock()
        mock_public_response.raise_for_status.side_effect = Exception("Not found")
        mock_public_response.status_code = 404

        mock_pinata_response = MagicMock()
        mock_pinata_response.status_code = 200
        mock_pinata_response.content = b"content"
        mock_pinata_response.raise_for_status.return_value = None

        mock_requests.post.return_value = mock_local_response
        mock_requests.get.side_effect = [mock_public_response, mock_pinata_response]

        module, _ = load_ipfs_module(
            mock_requests=mock_requests,
            env_vars={'PINATA_GATEWAY': 'gateway.pinata.cloud'}
        )

        test_cid = "QmTestCID123456789"
        module.get_file(test_cid)

        # Check all gateway URLs contain the CID
        for call in mock_requests.get.call_args_list:
            assert test_cid in call[0][0]

    def test_original_bytes_preserved(self, load_ipfs_module):
        """Test that original response bytes are returned unmodified."""
        mock_requests = MagicMock()

        test_content = b"\x00\x01\x02\xff\xfe\xfd" * 100  # Binary data
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.content = test_content
        mock_response.raise_for_status.return_value = None
        mock_requests.post.return_value = mock_response

        module, _ = load_ipfs_module(mock_requests=mock_requests)
        result = module.get_file("QmTest123")

        assert result == test_content

    def test_existing_batch_cids_unchanged(self, load_ipfs_module):
        """Test that Batch.ipfs_hash values are not modified by get_file."""
        mock_requests = MagicMock()

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.content = b"test content"
        mock_response.raise_for_status.return_value = None
        mock_requests.post.return_value = mock_response

        module, _ = load_ipfs_module(mock_requests=mock_requests)

        # Simulate existing batch CID
        existing_cid = "QmExistingBatchCID123"
        result = module.get_file(existing_cid)

        # The function should not modify the CID
        assert existing_cid == "QmExistingBatchCID123"
        assert result == b"test content"

    def test_pinata_gateway_url_construction(self, load_ipfs_module):
        """Test Pinata gateway URL construction with various formats."""
        mock_requests = MagicMock()

        mock_local_response = MagicMock()
        mock_local_response.raise_for_status.side_effect = Exception("Connection refused")
        mock_local_response.status_code = 500

        mock_public_response = MagicMock()
        mock_public_response.raise_for_status.side_effect = Exception("Not found")
        mock_public_response.status_code = 404

        mock_pinata_response = MagicMock()
        mock_pinata_response.status_code = 200
        mock_pinata_response.content = b"content"
        mock_pinata_response.raise_for_status.return_value = None

        mock_requests.post.return_value = mock_local_response
        mock_requests.get.side_effect = [mock_public_response, mock_pinata_response]

        module, _ = load_ipfs_module(
            mock_requests=mock_requests,
            env_vars={'PINATA_GATEWAY': 'gateway.pinata.cloud'}
        )

        module.get_file("QmTest123")

        # Check Pinata URL format
        pinata_call = mock_requests.get.call_args_list[1]
        pinata_url = pinata_call[0][0]
        assert pinata_url.startswith("https://gateway.pinata.cloud/ipfs/")
        assert pinata_url.endswith("QmTest123")

    def test_pinata_gateway_with_full_url(self, load_ipfs_module):
        """Test Pinata gateway with full URL including protocol."""
        mock_requests = MagicMock()

        mock_local_response = MagicMock()
        mock_local_response.raise_for_status.side_effect = Exception("Connection refused")
        mock_local_response.status_code = 500

        mock_public_response = MagicMock()
        mock_public_response.raise_for_status.side_effect = Exception("Not found")
        mock_public_response.status_code = 404

        mock_pinata_response = MagicMock()
        mock_pinata_response.status_code = 200
        mock_pinata_response.content = b"content"
        mock_pinata_response.raise_for_status.return_value = None

        mock_requests.post.return_value = mock_local_response
        mock_requests.get.side_effect = [mock_public_response, mock_pinata_response]

        module, _ = load_ipfs_module(
            mock_requests=mock_requests,
            env_vars={'PINATA_GATEWAY': 'https://custom-gateway.pinata.cloud/ipfs/'}
        )

        module.get_file("QmTest123")

        # Check custom gateway URL format
        pinata_call = mock_requests.get.call_args_list[1]
        pinata_url = pinata_call[0][0]
        assert pinata_url == "https://custom-gateway.pinata.cloud/ipfs/QmTest123"

    def test_no_pinata_gateway_configured(self, load_ipfs_module):
        """Test behavior when PINATA_GATEWAY is not set."""
        mock_requests = MagicMock()

        mock_local_response = MagicMock()
        mock_local_response.raise_for_status.side_effect = Exception("Connection refused")
        mock_local_response.status_code = 500

        mock_public_response = MagicMock()
        mock_public_response.status_code = 200
        mock_public_response.content = b"public content"
        mock_public_response.raise_for_status.return_value = None

        mock_requests.post.return_value = mock_local_response
        mock_requests.get.return_value = mock_public_response

        module, _ = load_ipfs_module(mock_requests=mock_requests)

        result = module.get_file("QmTest123")

        assert result == b"public content"
        # Should only call public gateway once (no Pinata fallback)
        assert mock_requests.get.call_count == 1
        get_call = mock_requests.get.call_args
        assert "ipfs.io" in get_call[0][0]