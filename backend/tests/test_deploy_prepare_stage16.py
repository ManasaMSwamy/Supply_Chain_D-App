"""
Stage 16 tests: MetaMask-safe deployment PREPARATION (offline, no broadcast).

Covers: bytecode validation, ABI validation, wrong network enforcement, missing
RPC handling, wrong/invalid deployer rejection, and that the private key is never
read or emitted. No network, no deploy, no transactions.
"""

import os

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

import pytest

from backend.blockchain import deploy_prepare as dp
from deploy_sepolia import DeploymentConfigError, validate_chain_id


def test_validate_bytecode_accepts_valid():
    out = dp.validate_bytecode("0x60016000")
    assert out == "0x60016000"


@pytest.mark.parametrize("bad", ["", "0x", "0x123", "0xzz", "0x" + "00" * 4])
def test_validate_bytecode_rejects_invalid(bad):
    with pytest.raises(dp.DeployPrepareError):
        dp.validate_bytecode(bad)


def test_validate_abi_requires_methods():
    good = [
        {"type": "constructor", "inputs": []},
        {"type": "function", "name": "registerMedicine", "inputs": [{"type": "string"}, {"type": "string"}, {"type": "string"}]},
        {"type": "function", "name": "storeBatch", "inputs": [{"type": "string"}, {"type": "string"}, {"type": "string"}, {"type": "uint256"}, {"type": "string"}, {"type": "string"}]},
        {"type": "function", "name": "transferOwnership", "inputs": [{"type": "string"}, {"type": "address"}]},
    ]
    dp.validate_abi(good)  # no raise
    with pytest.raises(dp.DeployPrepareError):
        dp.validate_abi([{"type": "constructor", "inputs": []}])  # missing methods


def test_wrong_network_rejected():
    with pytest.raises(DeploymentConfigError):
        validate_chain_id(1337)
    assert validate_chain_id(11155111) == 11155111


def test_missing_rpc_is_not_tested():
    rpc = dp.check_rpc(None)
    assert rpc["status"] == "RPC_NOT_TESTED"


def test_wrong_or_invalid_deployer_rejected():
    with pytest.raises(DeploymentConfigError):
        dp.validate_deployer("0x0000000000000000000000000000000000000000")
    with pytest.raises(DeploymentConfigError):
        dp.validate_deployer("not-an-address")


def test_prepare_does_not_read_private_key():
    env = {"DEPLOY_SEPOLIA_PRIVATE_KEY": "0xdeadbeef", "DEPLOYER_ADDRESS": "0x1111111111111111111111111111111111111111"}
    result = dp.prepare(env=env, rpc_url=None)
    assert result["broadcast"] is False
    assert result["rpc"]["status"] == "RPC_NOT_TESTED"
    assert "0xdeadbeef" not in str(result)
    assert result["deployment_data"].startswith("0x")
    assert result["bytecode_length"] > 0


def test_prepare_invalid_deployer_raises():
    with pytest.raises(DeploymentConfigError):
        dp.prepare(env={"DEPLOYER_ADDRESS": "0x0000000000000000000000000000000000000000"}, rpc_url=None)