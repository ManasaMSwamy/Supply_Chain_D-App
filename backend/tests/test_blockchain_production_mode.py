import os
from unittest.mock import MagicMock, patch

import pytest

from backend.blockchain.blockchain import (
    connect_to_blockchain,
    connect_to_ganache,
    _is_production_mode,
    WEB3_AVAILABLE,
)


@pytest.fixture(autouse=True)
def reset_env(monkeypatch):
    """Reset environment variables before each test."""
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    monkeypatch.delenv("BLOCKCHAIN_PRODUCTION_MODE", raising=False)
    monkeypatch.delenv("BLOCKCHAIN_RPC_URL", raising=False)
    monkeypatch.delenv("BLOCKCHAIN_CHAIN_ID", raising=False)
    monkeypatch.delenv("GANACHE_RPC", raising=False)
    monkeypatch.delenv("CHAIN_ID", raising=False)
    yield


class TestIsProductionMode:
    def test_default_not_production(self):
        assert _is_production_mode() is False

    def test_environment_production(self, monkeypatch):
        monkeypatch.setenv("ENVIRONMENT", "production")
        assert _is_production_mode() is True

    def test_environment_production_case_insensitive(self, monkeypatch):
        monkeypatch.setenv("ENVIRONMENT", "Production")
        assert _is_production_mode() is True

    def test_blockchain_production_mode_true(self, monkeypatch):
        monkeypatch.setenv("BLOCKCHAIN_PRODUCTION_MODE", "true")
        assert _is_production_mode() is True

    def test_blockchain_production_mode_false(self, monkeypatch):
        monkeypatch.setenv("BLOCKCHAIN_PRODUCTION_MODE", "false")
        assert _is_production_mode() is False

    def test_env_overrides_blockchain_flag(self, monkeypatch):
        monkeypatch.setenv("ENVIRONMENT", "production")
        monkeypatch.setenv("BLOCKCHAIN_PRODUCTION_MODE", "false")
        assert _is_production_mode() is True


class TestConnectToBlockchainProductionMode:
    @pytest.fixture
    def mock_web3(self):
        if not WEB3_AVAILABLE:
            pytest.skip("web3 not available")
        w3 = MagicMock()
        w3.is_connected.return_value = True
        w3.eth.chain_id = 11155111
        return w3

    def test_production_missing_rpc_url_raises(self, monkeypatch, mock_web3):
        monkeypatch.setenv("ENVIRONMENT", "production")
        with patch("backend.blockchain.blockchain.Web3", return_value=mock_web3):
            with pytest.raises(RuntimeError, match="BLOCKCHAIN_RPC_URL"):
                connect_to_blockchain()

    def test_production_missing_chain_id_raises(self, monkeypatch, mock_web3):
        monkeypatch.setenv("ENVIRONMENT", "production")
        monkeypatch.setenv("BLOCKCHAIN_RPC_URL", "https://eth-sepolia.example.com")
        with patch("backend.blockchain.blockchain.Web3", return_value=mock_web3):
            with pytest.raises(RuntimeError, match="BLOCKCHAIN_CHAIN_ID"):
                connect_to_blockchain()

    def test_production_invalid_chain_id_raises(self, monkeypatch, mock_web3):
        monkeypatch.setenv("ENVIRONMENT", "production")
        monkeypatch.setenv("BLOCKCHAIN_RPC_URL", "https://eth-sepolia.example.com")
        monkeypatch.setenv("BLOCKCHAIN_CHAIN_ID", "11155111")
        mock_web3.eth.chain_id = 1337
        with patch("backend.blockchain.blockchain.Web3", return_value=mock_web3):
            with pytest.raises(ValueError, match="chain ID is 1337, expected 11155111"):
                connect_to_blockchain()

    def test_production_valid_config_succeeds(self, monkeypatch, mock_web3):
        monkeypatch.setenv("ENVIRONMENT", "production")
        monkeypatch.setenv("BLOCKCHAIN_RPC_URL", "https://eth-sepolia.example.com")
        monkeypatch.setenv("BLOCKCHAIN_CHAIN_ID", "11155111")
        with patch("backend.blockchain.blockchain.Web3", return_value=mock_web3):
            w3 = connect_to_blockchain()
            assert w3 is mock_web3
            mock_web3.is_connected.assert_called_once()

    def test_production_explicit_args_override_env(self, monkeypatch, mock_web3):
        monkeypatch.setenv("ENVIRONMENT", "production")
        monkeypatch.setenv("BLOCKCHAIN_RPC_URL", "https://eth-sepolia.example.com")
        monkeypatch.setenv("BLOCKCHAIN_CHAIN_ID", "11155111")
        with patch("backend.blockchain.blockchain.Web3", return_value=mock_web3):
            w3 = connect_to_blockchain(rpc_url="https://custom-rpc.example.com", expected_chain_id=1337)
            assert w3 is mock_web3


class TestConnectToBlockchainDevelopmentMode:
    @pytest.fixture
    def mock_web3(self):
        if not WEB3_AVAILABLE:
            pytest.skip("web3 not available")
        w3 = MagicMock()
        w3.is_connected.return_value = True
        w3.eth.chain_id = 1337
        return w3

    def test_development_fallback_to_ganache_rpc(self, monkeypatch, mock_web3):
        monkeypatch.setenv("GANACHE_RPC", "http://127.0.0.1:8545")
        with patch("backend.blockchain.blockchain.Web3", return_value=mock_web3):
            w3 = connect_to_blockchain()
            assert w3 is mock_web3

    def test_development_fallback_to_chain_id(self, monkeypatch, mock_web3):
        monkeypatch.setenv("GANACHE_RPC", "http://127.0.0.1:8545")
        monkeypatch.setenv("CHAIN_ID", "1337")
        with patch("backend.blockchain.blockchain.Web3", return_value=mock_web3):
            w3 = connect_to_blockchain()
            assert w3 is mock_web3

    def test_development_no_chain_id_validation_when_not_set(self, monkeypatch, mock_web3):
        monkeypatch.setenv("GANACHE_RPC", "http://127.0.0.1:8545")
        mock_web3.eth.chain_id = 999999
        with patch("backend.blockchain.blockchain.Web3", return_value=mock_web3):
            w3 = connect_to_blockchain()
            assert w3 is mock_web3

    def test_development_explicit_chain_id_validation(self, monkeypatch, mock_web3):
        monkeypatch.setenv("GANACHE_RPC", "http://127.0.0.1:8545")
        mock_web3.eth.chain_id = 1337
        with patch("backend.blockchain.blockchain.Web3", return_value=mock_web3):
            w3 = connect_to_blockchain(expected_chain_id=1337)
            assert w3 is mock_web3

    def test_development_wrong_chain_id_raises(self, monkeypatch, mock_web3):
        monkeypatch.setenv("GANACHE_RPC", "http://127.0.0.1:8545")
        monkeypatch.setenv("CHAIN_ID", "1337")
        mock_web3.eth.chain_id = 999999
        with patch("backend.blockchain.blockchain.Web3", return_value=mock_web3):
            with pytest.raises(ValueError, match="chain ID is 999999, expected 1337"):
                connect_to_blockchain()


class TestConnectToGanache:
    @pytest.fixture
    def mock_web3(self):
        if not WEB3_AVAILABLE:
            pytest.skip("web3 not available")
        w3 = MagicMock()
        w3.is_connected.return_value = True
        w3.eth.chain_id = 1337
        return w3

    def test_connect_to_ganache_uses_chain_id_1337(self, monkeypatch, mock_web3):
        monkeypatch.setenv("GANACHE_RPC", "http://127.0.0.1:8545")
        with patch("backend.blockchain.blockchain.Web3", return_value=mock_web3):
            w3 = connect_to_ganache()
            assert w3 is mock_web3

    def test_connect_to_ganache_wrong_chain_id_raises(self, monkeypatch, mock_web3):
        monkeypatch.setenv("GANACHE_RPC", "http://127.0.0.1:8545")
        mock_web3.eth.chain_id = 11155111
        with patch("backend.blockchain.blockchain.Web3", return_value=mock_web3):
            with pytest.raises(ValueError, match="chain ID is 11155111, expected 1337"):
                connect_to_ganache()


class TestProductionModeVerifyIntegration:
    """Integration-style tests for _blockchain_status behavior in production mode."""

    def test_verify_returns_unavailable_when_production_missing_rpc(self, monkeypatch):
        from backend.blockchain.blockchain import connect_to_blockchain

        monkeypatch.setenv("ENVIRONMENT", "production")

        # connect_to_blockchain should raise RuntimeError in production without RPC URL
        with pytest.raises(RuntimeError, match="BLOCKCHAIN_RPC_URL"):
            connect_to_blockchain()

    def test_verify_returns_unavailable_when_production_missing_chain_id(self, monkeypatch):
        from backend.blockchain.blockchain import connect_to_blockchain

        monkeypatch.setenv("ENVIRONMENT", "production")
        monkeypatch.setenv("BLOCKCHAIN_RPC_URL", "https://eth-sepolia.example.com")

        # connect_to_blockchain should raise RuntimeError in production without chain ID
        with pytest.raises(RuntimeError, match="BLOCKCHAIN_CHAIN_ID"):
            connect_to_blockchain()

    def test_verify_returns_unavailable_when_web3_unavailable(self, monkeypatch):
        from backend.blockchain.blockchain import connect_to_blockchain, WEB3_AVAILABLE

        monkeypatch.setenv("ENVIRONMENT", "production")
        monkeypatch.setenv("BLOCKCHAIN_RPC_URL", "https://eth-sepolia.example.com")
        monkeypatch.setenv("BLOCKCHAIN_CHAIN_ID", "11155111")

        # Patch WEB3_AVAILABLE to False
        import backend.blockchain.blockchain as blockchain_module
        original_web3_available = blockchain_module.WEB3_AVAILABLE
        blockchain_module.WEB3_AVAILABLE = False

        try:
            with pytest.raises(ImportError, match="Web3 library not available"):
                connect_to_blockchain()
        finally:
            blockchain_module.WEB3_AVAILABLE = original_web3_available