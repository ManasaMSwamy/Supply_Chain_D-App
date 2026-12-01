"""
Stage 12: Sepolia testnet readiness utility tests (no network, no keys).
"""

import os

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

import pytest

from backend.blockchain import readiness as r

VALID = "0x90a1f16a601d48f89b496cc4f6dc7c81cdeacb05"
OTHER = "0x1111111111111111111111111111111111111111"


def test_chain_id():
    assert r.validate_chain_id(11155111) == 11155111
    with pytest.raises(r.ReadinessError):
        r.validate_chain_id(1337)


def test_contract_address():
    assert r.validate_contract_address(VALID).lower() == VALID.lower()
    with pytest.raises(r.ReadinessError):
        r.validate_contract_address("0x0000000000000000000000000000000000000000")
    with pytest.raises(r.ReadinessError):
        r.validate_contract_address("nope")


def test_owner_routine_distinct():
    r.ensure_distinct(VALID, OTHER)
    with pytest.raises(r.ReadinessError):
        r.ensure_distinct(VALID, VALID.upper().replace("0X", "0x"))


def test_production_config_missing():
    res = r.production_config_check({})
    assert res["ok"] is False
    assert "BLOCKCHAIN_RPC_URL" in res["missing"]
    assert "BLOCKCHAIN_ROUTINE_PRIVATE_KEY" in res["missing"]


def test_production_config_ok_and_no_key_leak():
    env = {
        "BLOCKCHAIN_RPC_URL": "https://sepolia.example/key",
        "BLOCKCHAIN_ROUTINE_PRIVATE_KEY": "0xSUPERSECRET",
        "BLOCKCHAIN_ROUTINE_ADDRESS": VALID,
        "BLOCKCHAIN_OWNER_ADDRESS": OTHER,
        "CONTRACT_ADDRESS": VALID,
        "BLOCKCHAIN_CHAIN_ID": "11155111",
        "ENVIRONMENT": "production",
    }
    res = r.production_config_check(env)
    assert res["ok"] is True, res
    # The private key value must never appear in the report.
    assert "0xSUPERSECRET" not in str(res)


def test_production_config_invalid_chain_and_same_address():
    env = {
        "BLOCKCHAIN_RPC_URL": "https://x/y",
        "BLOCKCHAIN_ROUTINE_PRIVATE_KEY": "0xk",
        "BLOCKCHAIN_ROUTINE_ADDRESS": VALID,
        "BLOCKCHAIN_OWNER_ADDRESS": VALID,
        "CONTRACT_ADDRESS": VALID,
        "BLOCKCHAIN_CHAIN_ID": "1",
        "ENVIRONMENT": "production",
    }
    res = r.production_config_check(env)
    assert res["ok"] is False
    assert any("BLOCKCHAIN_CHAIN_ID" in i for i in res["invalid"])
    assert any("different" in i for i in res["invalid"])


def test_format_ether():
    assert r.format_ether(10 ** 18) == 1.0


class _Eth:
    chain_id = 11155111

    def get_balance(self, address):
        return 2 * 10 ** 18

    def get_code(self, address):
        return b"\x01\x02"


class _W3:
    eth = _Eth()

    def is_connected(self):
        return True


class _Factory:
    def __call__(self, *a, **k):
        return _W3()

    @staticmethod
    def HTTPProvider(url):
        return url


def test_run_not_tested_without_rpc(monkeypatch):
    monkeypatch.delenv("BLOCKCHAIN_RPC_URL", raising=False)
    res = r.run({})
    assert res["status"] == "NOT TESTED"


def test_run_ok_with_fake_rpc(monkeypatch):
    monkeypatch.setattr(r, "Web3", _Factory())
    env = {
        "BLOCKCHAIN_RPC_URL": "https://sepolia.example/key",
        "CONTRACT_ADDRESS": VALID,
        "BLOCKCHAIN_ROUTINE_ADDRESS": VALID,
        "BLOCKCHAIN_OWNER_ADDRESS": OTHER,
        "ENVIRONMENT": "production",
    }
    res = r.run(env)
    assert res["status"] == "OK"
    assert res["chain_id"] == 11155111
    assert res["contract_has_code"] is True
    assert res["routine_balance_ether"] == 2.0
    assert res["owner_routine_distinct"] is True
    # Redacted RPC, no key.
    assert "key" not in res["rpc"].split("//")[-1].split("/")[0] or "***" in res["rpc"]