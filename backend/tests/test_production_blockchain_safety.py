"""
Stage 7: production blockchain safety.

In production the connectors must require Sepolia and must NEVER silently fall
back to Ganache or a mock contract/signer. These tests assert the guards.
"""

import os

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

import pytest

from backend.blockchain import blockchain as bc
from backend.blockchain.signer import (
    SignerConfigurationError,
    get_configured_signer,
    require_configured_signer,
)


class _FakeW3:
    class eth:
        chain_id = 11155111


def test_production_never_returns_mock_contract(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.delenv("BLOCKCHAIN_PRODUCTION_MODE", raising=False)
    monkeypatch.delenv("CONTRACT_ADDRESS", raising=False)
    # allow_mock=True must be ignored in production; no mock is returned.
    with pytest.raises(Exception) as exc:
        bc.load_deployed_contract(_FakeW3(), address=None, allow_mock=True)
    assert "Mock" not in type(exc.value).__name__


def test_production_requires_sepolia_chain_id(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("BLOCKCHAIN_RPC_URL", "https://sepolia.example/key")

    class _Eth:
        chain_id = 1337

        @staticmethod
        def is_connected():
            return True

    class _W3:
        eth = _Eth()

        def is_connected(self):
            return True

    class _Web3Factory:
        def __call__(self, *a, **k):
            return _W3()

        @staticmethod
        def HTTPProvider(url):
            return ("httpprovider", url)

    monkeypatch.setattr(bc, "Web3", _Web3Factory())
    with pytest.raises(ValueError, match="chain ID mismatch"):
        bc.connect_to_sepolia()


def test_production_missing_signer_raises(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.delenv("BLOCKCHAIN_ROUTINE_PRIVATE_KEY", raising=False)
    with pytest.raises(SignerConfigurationError):
        require_configured_signer()


def test_dev_missing_signer_returns_none(monkeypatch):
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    monkeypatch.delenv("BLOCKCHAIN_PRODUCTION_MODE", raising=False)
    monkeypatch.delenv("BLOCKCHAIN_ROUTINE_PRIVATE_KEY", raising=False)
    assert get_configured_signer() is None
    assert require_configured_signer() is None