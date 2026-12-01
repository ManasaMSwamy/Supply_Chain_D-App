"""
Stage 15 tests: local testnet-readiness and disposable-deployment plan checks.

These are OFFLINE, read-only checks. They never connect to Sepolia, never print
secrets, never deploy, and never transact. They assert that:
  - readiness reports NOT TESTED when no RPC is configured (no invented config),
  - production config check fails safe and never leaks the key value,
  - the contract ABI exposes exactly the three confirmed methods with correct
    argument types (ABI stays in sync with SupplyChain.sol),
  - the deploy script rejects any chain other than Sepolia.
"""

import os

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

from backend.blockchain import readiness
from backend.blockchain.networks import SEPOLIA_CHAIN_ID
from backend.blockchain.contract import SUPPLY_CHAIN_ABI
import deploy_sepolia


def test_readiness_not_tested_without_rpc():
    result = readiness.run(env={})
    assert result["tested"] is False
    assert result["status"] == "NOT TESTED"


def test_config_fails_safe_and_no_key_leak():
    env = {
        "BLOCKCHAIN_ROUTINE_PRIVATE_KEY": "0xdeadbeef",
        "BLOCKCHAIN_ROUTINE_ADDRESS": "0x1111111111111111111111111111111111111111",
        "BLOCKCHAIN_OWNER_ADDRESS": "0x2222222222222222222222222222222222222222",
    }
    cfg = readiness.production_config_check(env)
    assert cfg["ok"] is False
    assert "BLOCKCHAIN_RPC_URL" in cfg["missing"]
    # The private key value must never appear in the report.
    assert "0xdeadbeef" not in str(cfg)


def test_owner_routine_must_differ():
    same = "0x1111111111111111111111111111111111111111"
    cfg = readiness.production_config_check(
        {"BLOCKCHAIN_ROUTINE_ADDRESS": same, "BLOCKCHAIN_OWNER_ADDRESS": same}
    )
    assert any("different" in i for i in cfg["invalid"])


def test_abi_exposes_confirmed_methods():
    funcs = {e["name"]: [i["type"] for i in e.get("inputs", [])] for e in SUPPLY_CHAIN_ABI if e.get("type") == "function"}
    assert funcs["registerMedicine"] == ["string", "string", "string"]
    assert funcs["storeBatch"] == ["string", "string", "string", "uint256", "string", "string"]
    assert funcs["transferOwnership"] == ["string", "address"]


def test_deploy_rejects_non_sepolia_chain():
    try:
        deploy_sepolia.validate_chain_id(1337)
        assert False, "expected rejection"
    except deploy_sepolia.DeploymentConfigError:
        pass
    assert deploy_sepolia.validate_chain_id(SEPOLIA_CHAIN_ID) == SEPOLIA_CHAIN_ID