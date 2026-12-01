"""
Stage 17 tests: independent backend verification of a MetaMask deployment receipt.

Covers: success, wrong chain, transaction with a `to` (not a creation), wrong
deployer, missing contract address, no deployed code, not mined, reverted.
Offline fakes only; no network, no broadcast, no key.
"""

import os

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

import pytest
from web3 import Web3

from backend.services.deploy_verification import (
    DeploymentVerificationError,
    verify_deployment,
)

DEPLOYER = "0x1111111111111111111111111111111111111111"
CONTRACT = "0x2222222222222222222222222222222222222222"
SEPOLIA = 11155111


def _checksum(a: str) -> str:
    return Web3.to_checksum_address(a)


class _FakeEth:
    def __init__(self, chain_id, tx, receipt, code):
        self._chain_id = chain_id
        self._tx = tx
        self._receipt = receipt
        self._code = code

    @property
    def chain_id(self):
        return self._chain_id

    def get_transaction(self, h):
        return self._tx

    def get_transaction_receipt(self, h):
        return self._receipt

    def get_code(self, addr):
        return self._code


class _FakeW3:
    def __init__(self, chain_id, tx, receipt, code):
        self.eth = _FakeEth(chain_id, tx, receipt, code)

    def to_checksum_address(self, a):
        return Web3.to_checksum_address(a)


def _verify(tx, receipt, code, chain_id=SEPOLIA, deployer=DEPLOYER):
    return verify_deployment(_FakeW3(chain_id, tx, receipt, code), "0xabc", expected_deployer=deployer)


def _creation_tx(to=None, sender=DEPLOYER):
    return {"to": to, "from": _checksum(sender), "input": "0x60016000"}


def _receipt(status=1, contract=CONTRACT):
    return {"status": status, "blockNumber": 5, "contractAddress": contract}


def test_verify_success():
    result = _verify(_creation_tx(), _receipt(), "0x60016000")
    assert result["verified"] is True
    assert result["contract_address"] == _checksum(CONTRACT)


def test_wrong_chain_rejected():
    with pytest.raises(DeploymentVerificationError, match="chain id mismatch"):
        _verify(_creation_tx(), _receipt(), "0x60", chain_id=1337)


def test_transaction_with_to_rejected():
    with pytest.raises(DeploymentVerificationError, match="not a contract creation"):
        _verify(_creation_tx(to=CONTRACT), _receipt(), "0x60")


def test_wrong_deployer_rejected():
    with pytest.raises(DeploymentVerificationError, match="sender"):
        _verify(_creation_tx(sender="0x3333333333333333333333333333333333333333"), _receipt(), "0x60")


def test_missing_contract_address_rejected():
    with pytest.raises(DeploymentVerificationError, match="contract address"):
        _verify(_creation_tx(), _receipt(contract=None), "0x60")


def test_no_deployed_code_rejected():
    with pytest.raises(DeploymentVerificationError, match="no bytecode"):
        _verify(_creation_tx(), _receipt(), "0x")


def test_not_mined_rejected():
    with pytest.raises(DeploymentVerificationError, match="not mined"):
        _verify(_creation_tx(), None, "0x60")


def test_reverted_rejected():
    with pytest.raises(DeploymentVerificationError, match="reverted"):
        _verify(_creation_tx(), _receipt(status=0), "0x60")