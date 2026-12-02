"""
Tests for IPFS upload functions (upload_json, upload_report, upload_file).
These tests mock all network requests and do not require live IPFS/Pinata access.
"""

import os
import sys
import json
import logging
import importlib.util
import requests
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


@pytest.fixture
def load_ipfs_module(mock_dependencies):
    """Fixture to load the IPFS module with mocked requests."""
    def _load(mock_requests=None, env_vars=None):
        if mock_requests is None:
            mock_requests = MagicMock()

        # Install mock requests in sys.modules BEFORE exec
        sys.modules['requests'] = mock_requests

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
            # Restore real requests
            if 'requests' in sys.modules:
                del sys.modules['requests']

    return _load


class TestUploadJson:
    """Tests for the upload_json function."""

    def test_upload_json_local_ipfs_success(self, load_ipfs_module):
        """Test successful JSON upload to local IPFS daemon."""
        mock_requests = MagicMock()
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"Hash": "QmTestJSON123"}
        mock_requests.post.return_value = mock_response

        module, _ = load_ipfs_module(mock_requests=mock_requests)
        result = module.upload_json({"key": "value", "number": 42})

        assert result == "QmTestJSON123"
        mock_requests.post.assert_called_once()
        call_args = mock_requests.post.call_args
        assert "localhost:5001" in call_args[0][0]
        assert "/api/v0/add" in call_args[0][0]

    def test_upload_json_local_fails_pinata_success(self, load_ipfs_module):
        """Test fallback to Pinata when local IPFS fails."""
        mock_requests = MagicMock()

        # Local fails
        mock_local_response = MagicMock()
        mock_local_response.raise_for_status.side_effect = Exception("Connection refused")
        mock_local_response.status_code = 500

        # Pinata succeeds
        mock_pinata_response = MagicMock()
        mock_pinata_response.status_code = 200
        mock_pinata_response.json.return_value = {"IpfsHash": "QmPinataJSON456"}

        mock_requests.post.side_effect = [mock_local_response, mock_pinata_response]

        module, _ = load_ipfs_module(
            mock_requests=mock_requests,
            env_vars={'PINATA_API_KEY': 'test_key', 'PINATA_SECRET_API_KEY': 'test_secret'}
        )
        result = module.upload_json({"test": "data"})

        assert result == "QmPinataJSON456"
        assert mock_requests.post.call_count == 2

        # Check Pinata call
        pinata_call = mock_requests.post.call_args_list[1]
        assert "api.pinata.cloud" in pinata_call[0][0]
        assert pinata_call[1]['json'] == {"pinataContent": {"test": "data"}}
        assert pinata_call[1]['headers']['pinata_api_key'] == 'test_key'

    def test_upload_json_both_fail(self, load_ipfs_module):
        """Test error when both local and Pinata fail."""
        mock_requests = MagicMock()

        mock_local_response = MagicMock()
        mock_local_response.raise_for_status.side_effect = Exception("Connection refused")
        mock_local_response.status_code = 500

        mock_pinata_response = MagicMock()
        mock_pinata_response.raise_for_status.side_effect = Exception("Pinata error")
        mock_pinata_response.status_code = 500

        mock_requests.post.side_effect = [mock_local_response, mock_pinata_response]

        module, _ = load_ipfs_module(
            mock_requests=mock_requests,
            env_vars={'PINATA_API_KEY': 'test_key', 'PINATA_SECRET_API_KEY': 'test_secret'}
        )

        try:
            module.upload_json({"test": "data"})
            assert False, "Should have raised RuntimeError"
        except RuntimeError as e:
            assert "IPFS is unavailable" in str(e)

    def test_upload_json_no_pinata_credentials(self, load_ipfs_module):
        """Test error when local fails and no Pinata credentials."""
        mock_requests = MagicMock()

        mock_local_response = MagicMock()
        mock_local_response.raise_for_status.side_effect = Exception("Connection refused")
        mock_local_response.status_code = 500
        mock_requests.post.return_value = mock_local_response

        module, _ = load_ipfs_module(mock_requests=mock_requests)

        try:
            module.upload_json({"test": "data"})
            assert False, "Should have raised RuntimeError"
        except RuntimeError as e:
            assert "IPFS is unavailable" in str(e)

    def test_upload_json_sorts_keys(self, load_ipfs_module):
        """Test that JSON keys are sorted for deterministic CID."""
        mock_requests = MagicMock()
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"Hash": "QmSortedKeys"}
        mock_requests.post.return_value = mock_response

        module, _ = load_ipfs_module(mock_requests=mock_requests)

        # Keys in non-alphabetical order
        module.upload_json({"zebra": 1, "apple": 2, "banana": 3})

        # Verify the call was made with sorted keys
        call_args = mock_requests.post.call_args
        import json as json_module
        sent_data = call_args[1]['files']['file']
        parsed = json_module.loads(sent_data.decode('utf-8'))
        keys = list(parsed.keys())
        assert keys == sorted(keys)  # Should be alphabetically sorted

    def test_upload_json_pinata_200_logs_status(self, load_ipfs_module, caplog):
        caplog.set_level(logging.INFO, logger="ipfs_service")
        mock_requests = MagicMock()
        mock_local_response = MagicMock()
        mock_local_response.status_code = 500
        mock_pinata_response = MagicMock()
        mock_pinata_response.status_code = 200
        mock_pinata_response.json.return_value = {"IpfsHash": "QmPinataJSON456"}
        mock_requests.post.side_effect = [mock_local_response, mock_pinata_response]

        module, _ = load_ipfs_module(
            mock_requests=mock_requests,
            env_vars={'PINATA_API_KEY': 'key', 'PINATA_SECRET_API_KEY': 'secret'}
        )
        result = module.upload_json({"test": "data"})
        assert result == "QmPinataJSON456"
        assert any("Pinata JSON upload HTTP status: 200" in r.getMessage() for r in caplog.records)
        assert any("Successfully uploaded JSON to Pinata" in r.getMessage() for r in caplog.records)

    def test_upload_json_pinata_401_logs_status_and_body(self, load_ipfs_module, caplog):
        caplog.set_level(logging.INFO, logger="ipfs_service")
        mock_requests = MagicMock()
        mock_local_response = MagicMock()
        mock_local_response.status_code = 500
        mock_pinata_response = MagicMock()
        mock_pinata_response.status_code = 401
        mock_pinata_response.text = '{"error": "invalid API key"}'
        mock_requests.post.side_effect = [mock_local_response, mock_pinata_response]

        module, _ = load_ipfs_module(
            mock_requests=mock_requests,
            env_vars={'PINATA_API_KEY': 'key', 'PINATA_SECRET_API_KEY': 'secret'}
        )
        try:
            module.upload_json({"test": "data"})
            assert False, "Should have raised RuntimeError"
        except RuntimeError:
            pass
        assert any("Pinata JSON upload HTTP status: 401" in r.getMessage() for r in caplog.records)
        assert any("invalid API key" in r.getMessage() for r in caplog.records)

    def test_upload_json_pinata_403_logs_status_and_body(self, load_ipfs_module, caplog):
        caplog.set_level(logging.INFO, logger="ipfs_service")
        mock_requests = MagicMock()
        mock_local_response = MagicMock()
        mock_local_response.status_code = 500
        mock_pinata_response = MagicMock()
        mock_pinata_response.status_code = 403
        mock_pinata_response.text = '{"error": "forbidden"}'
        mock_requests.post.side_effect = [mock_local_response, mock_pinata_response]

        module, _ = load_ipfs_module(
            mock_requests=mock_requests,
            env_vars={'PINATA_API_KEY': 'key', 'PINATA_SECRET_API_KEY': 'secret'}
        )
        try:
            module.upload_json({"test": "data"})
            assert False, "Should have raised RuntimeError"
        except RuntimeError:
            pass
        assert any("Pinata JSON upload HTTP status: 403" in r.getMessage() for r in caplog.records)

    def test_upload_json_pinata_429_logs_status_and_body(self, load_ipfs_module, caplog):
        caplog.set_level(logging.INFO, logger="ipfs_service")
        mock_requests = MagicMock()
        mock_local_response = MagicMock()
        mock_local_response.status_code = 500
        mock_pinata_response = MagicMock()
        mock_pinata_response.status_code = 429
        mock_pinata_response.text = '{"error": "rate limited"}'
        mock_requests.post.side_effect = [mock_local_response, mock_pinata_response]

        module, _ = load_ipfs_module(
            mock_requests=mock_requests,
            env_vars={'PINATA_API_KEY': 'key', 'PINATA_SECRET_API_KEY': 'secret'}
        )
        try:
            module.upload_json({"test": "data"})
            assert False, "Should have raised RuntimeError"
        except RuntimeError:
            pass
        assert any("Pinata JSON upload HTTP status: 429" in r.getMessage() for r in caplog.records)

    def test_upload_json_pinata_timeout_logs_exception_class(self, load_ipfs_module, caplog):
        caplog.set_level(logging.INFO, logger="ipfs_service")
        mock_requests = MagicMock()
        mock_local_response = MagicMock()
        mock_local_response.status_code = 500
        mock_requests.post.side_effect = [
            mock_local_response,
            requests.exceptions.Timeout("connection timed out"),
        ]

        module, _ = load_ipfs_module(
            mock_requests=mock_requests,
            env_vars={'PINATA_API_KEY': 'key', 'PINATA_SECRET_API_KEY': 'secret'}
        )
        try:
            module.upload_json({"test": "data"})
            assert False, "Should have raised RuntimeError"
        except RuntimeError:
            pass
        assert any(
            "Pinata JSON upload request error: Timeout" in r.getMessage()
            for r in caplog.records
        )

    def test_upload_json_pinata_missing_credentials_skipped(self, load_ipfs_module, caplog):
        caplog.set_level(logging.INFO, logger="ipfs_service")
        mock_requests = MagicMock()
        mock_local_response = MagicMock()
        mock_local_response.status_code = 500
        mock_requests.post.return_value = mock_local_response

        module, _ = load_ipfs_module(mock_requests=mock_requests)
        try:
            module.upload_json({"test": "data"})
            assert False, "Should have raised RuntimeError"
        except RuntimeError:
            pass
        # Pinata block skipped: only the local call was made
        assert mock_requests.post.call_count == 1
        assert any("Pinata API key configured: False" in r.getMessage() for r in caplog.records)
        assert any("Pinata secret API key configured: False" in r.getMessage() for r in caplog.records)


class TestUploadReport:
    """Tests for the upload_report function."""

    def test_upload_report_local_ipfs_success(self, load_ipfs_module):
        """Test successful report upload to local IPFS daemon."""
        mock_requests = MagicMock()
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"Hash": "QmTestReport123"}
        mock_requests.post.return_value = mock_response

        module, _ = load_ipfs_module(mock_requests=mock_requests)
        result = module.upload_report(b"report content", "test-report.pdf")

        assert result == "QmTestReport123"
        mock_requests.post.assert_called_once()
        call_args = mock_requests.post.call_args
        assert "localhost:5001" in call_args[0][0]
        assert "/api/v0/add" in call_args[0][0]
        # Check file upload format
        files = call_args[1]['files']
        assert files['file'][0] == "test-report.pdf"
        assert files['file'][1] == b"report content"

    def test_upload_report_local_fails_pinata_success(self, load_ipfs_module):
        """Test fallback to Pinata when local IPFS fails."""
        mock_requests = MagicMock()

        # Local fails
        mock_local_response = MagicMock()
        mock_local_response.raise_for_status.side_effect = Exception("Connection refused")
        mock_local_response.status_code = 500

        # Pinata succeeds
        mock_pinata_response = MagicMock()
        mock_pinata_response.status_code = 200
        mock_pinata_response.json.return_value = {"IpfsHash": "QmPinataReport789"}

        mock_requests.post.side_effect = [mock_local_response, mock_pinata_response]

        module, _ = load_ipfs_module(
            mock_requests=mock_requests,
            env_vars={'PINATA_API_KEY': 'test_key', 'PINATA_SECRET_API_KEY': 'test_secret'}
        )
        result = module.upload_report(b"content", "report.pdf")

        assert result == "QmPinataReport789"
        assert mock_requests.post.call_count == 2

        # Check Pinata call
        pinata_call = mock_requests.post.call_args_list[1]
        assert "api.pinata.cloud" in pinata_call[0][0]
        assert pinata_call[0][0].endswith("/pinning/pinFileToIPFS")
        files = pinata_call[1]['files']
        assert files['file'][0] == "report.pdf"
        assert files['file'][1] == b"content"
        assert pinata_call[1]['headers']['pinata_api_key'] == 'test_key'

    def test_upload_report_both_fail(self, load_ipfs_module):
        """Test error when both local and Pinata fail."""
        mock_requests = MagicMock()

        mock_local_response = MagicMock()
        mock_local_response.raise_for_status.side_effect = Exception("Connection refused")
        mock_local_response.status_code = 500

        mock_pinata_response = MagicMock()
        mock_pinata_response.raise_for_status.side_effect = Exception("Pinata error")
        mock_pinata_response.status_code = 500

        mock_requests.post.side_effect = [mock_local_response, mock_pinata_response]

        module, _ = load_ipfs_module(
            mock_requests=mock_requests,
            env_vars={'PINATA_API_KEY': 'test_key', 'PINATA_SECRET_API_KEY': 'test_secret'}
        )

        try:
            module.upload_report(b"content", "report.pdf")
            assert False, "Should have raised RuntimeError"
        except RuntimeError as e:
            assert "IPFS is unavailable" in str(e)

    def test_upload_report_no_pinata_credentials(self, load_ipfs_module):
        """Test error when local fails and no Pinata credentials."""
        mock_requests = MagicMock()

        mock_local_response = MagicMock()
        mock_local_response.raise_for_status.side_effect = Exception("Connection refused")
        mock_local_response.status_code = 500
        mock_requests.post.return_value = mock_local_response

        module, _ = load_ipfs_module(mock_requests=mock_requests)

        try:
            module.upload_report(b"content", "report.pdf")
            assert False, "Should have raised RuntimeError"
        except RuntimeError as e:
            assert "IPFS is unavailable" in str(e)


class TestUploadReportPinataErrors:
    """Tests for Pinata error handling in upload_report."""

    def test_upload_report_pinata_200_logs_status(self, load_ipfs_module, caplog):
        caplog.set_level(logging.INFO, logger="ipfs_service")
        mock_requests = MagicMock()
        mock_local_response = MagicMock()
        mock_local_response.status_code = 500
        mock_pinata_response = MagicMock()
        mock_pinata_response.status_code = 200
        mock_pinata_response.json.return_value = {"IpfsHash": "QmPinataReport789"}
        mock_requests.post.side_effect = [mock_local_response, mock_pinata_response]

        module, _ = load_ipfs_module(
            mock_requests=mock_requests,
            env_vars={'PINATA_API_KEY': 'key', 'PINATA_SECRET_API_KEY': 'secret'}
        )
        result = module.upload_report(b"content", "report.pdf")
        assert result == "QmPinataReport789"
        assert any("Pinata file upload HTTP status: 200" in r.getMessage() for r in caplog.records)

    def test_upload_report_pinata_401_logs_status_and_body(self, load_ipfs_module, caplog):
        caplog.set_level(logging.INFO, logger="ipfs_service")
        mock_requests = MagicMock()
        mock_local_response = MagicMock()
        mock_local_response.status_code = 500
        mock_pinata_response = MagicMock()
        mock_pinata_response.status_code = 401
        mock_pinata_response.text = '{"error": "invalid API key"}'
        mock_requests.post.side_effect = [mock_local_response, mock_pinata_response]

        module, _ = load_ipfs_module(
            mock_requests=mock_requests,
            env_vars={'PINATA_API_KEY': 'key', 'PINATA_SECRET_API_KEY': 'secret'}
        )
        try:
            module.upload_report(b"content", "report.pdf")
            assert False, "Should have raised RuntimeError"
        except RuntimeError:
            pass
        assert any("Pinata file upload HTTP status: 401" in r.getMessage() for r in caplog.records)

    def test_upload_report_pinata_403_logs_status_and_body(self, load_ipfs_module, caplog):
        caplog.set_level(logging.INFO, logger="ipfs_service")
        mock_requests = MagicMock()
        mock_local_response = MagicMock()
        mock_local_response.status_code = 500
        mock_pinata_response = MagicMock()
        mock_pinata_response.status_code = 403
        mock_pinata_response.text = '{"error": "forbidden"}'
        mock_requests.post.side_effect = [mock_local_response, mock_pinata_response]

        module, _ = load_ipfs_module(
            mock_requests=mock_requests,
            env_vars={'PINATA_API_KEY': 'key', 'PINATA_SECRET_API_KEY': 'secret'}
        )
        try:
            module.upload_report(b"content", "report.pdf")
            assert False, "Should have raised RuntimeError"
        except RuntimeError:
            pass
        assert any("Pinata file upload HTTP status: 403" in r.getMessage() for r in caplog.records)

    def test_upload_report_pinata_429_logs_status_and_body(self, load_ipfs_module, caplog):
        caplog.set_level(logging.INFO, logger="ipfs_service")
        mock_requests = MagicMock()
        mock_local_response = MagicMock()
        mock_local_response.status_code = 500
        mock_pinata_response = MagicMock()
        mock_pinata_response.status_code = 429
        mock_pinata_response.text = '{"error": "rate limited"}'
        mock_requests.post.side_effect = [mock_local_response, mock_pinata_response]

        module, _ = load_ipfs_module(
            mock_requests=mock_requests,
            env_vars={'PINATA_API_KEY': 'key', 'PINATA_SECRET_API_KEY': 'secret'}
        )
        try:
            module.upload_report(b"content", "report.pdf")
            assert False, "Should have raised RuntimeError"
        except RuntimeError:
            pass
        assert any("Pinata file upload HTTP status: 429" in r.getMessage() for r in caplog.records)

    def test_upload_report_pinata_timeout_logs_exception_class(self, load_ipfs_module, caplog):
        caplog.set_level(logging.INFO, logger="ipfs_service")
        mock_requests = MagicMock()
        mock_local_response = MagicMock()
        mock_local_response.status_code = 500
        mock_requests.post.side_effect = [
            mock_local_response,
            requests.exceptions.Timeout("connection timed out"),
        ]

        module, _ = load_ipfs_module(
            mock_requests=mock_requests,
            env_vars={'PINATA_API_KEY': 'key', 'PINATA_SECRET_API_KEY': 'secret'}
        )
        try:
            module.upload_report(b"content", "report.pdf")
            assert False, "Should have raised RuntimeError"
        except RuntimeError:
            pass
        assert any(
            "Pinata file upload request error: Timeout" in r.getMessage()
            for r in caplog.records
        )

    def test_upload_report_pinata_missing_credentials_skipped(self, load_ipfs_module, caplog):
        caplog.set_level(logging.INFO, logger="ipfs_service")
        mock_requests = MagicMock()
        mock_local_response = MagicMock()
        mock_local_response.status_code = 500
        mock_requests.post.return_value = mock_local_response

        module, _ = load_ipfs_module(mock_requests=mock_requests)
        try:
            module.upload_report(b"content", "report.pdf")
            assert False, "Should have raised RuntimeError"
        except RuntimeError:
            pass
        assert mock_requests.post.call_count == 1
        assert any("Pinata API key configured: False" in r.getMessage() for r in caplog.records)


class TestUploadFile:
    """Tests for the upload_file function (alias for upload_report)."""

    def test_upload_file_is_alias_for_upload_report(self, load_ipfs_module):
        """Test that upload_file delegates to upload_report."""
        mock_requests = MagicMock()
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"Hash": "QmFileAlias"}
        mock_requests.post.return_value = mock_response

        module, _ = load_ipfs_module(mock_requests=mock_requests)

        result = module.upload_file(b"file content", "myfile.txt")

        assert result == "QmFileAlias"
        mock_requests.post.assert_called_once()
        call_args = mock_requests.post.call_args
        files = call_args[1]['files']
        assert files['file'][0] == "myfile.txt"
        assert files['file'][1] == b"file content"
