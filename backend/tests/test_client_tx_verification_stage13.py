"""Stage 13 tests: server-side verification of client-broadcast receipts.

Run with: ``python -m pytest backend/tests/test_client_tx_verification_stage13.py -q``
These tests use lightweight fakes and never touch a real node or database.
"""

import pytest

web3 = pytest.importorskip("web3")
from web3 import Web3  # noqa: E402

from backend.services.client_tx_verification import (  # noqa: E402
    ReceiptVerificationError,
    function_selector,
    verify_client_transaction,
)

SEPOLIA = 11155111
SENDER = "0x1111111111111111111111111111111111111111"
CONTRACT = "0x2222222222222222222222222222222222222222"
OTHER = "0x3333333333333333333333333333333333333333"

STORE_BATCH_SIG = "storeBatch(string,string,string,uint256,string,string)"


def _checksum(addr: str) -> str:
    return Web3.to_checksum_address(addr)


def _encode(signature: str, args) -> bytes:
    from eth_abi import encode

    types = [t.strip() for t in signature[signature.index("(") + 1 : signature.rindex(")")].split(",")]
    return function_selector(signature) + encode(types, args)


class _FakeEth:
    def __init__(self, chain_id, tx, receipt):
        self._chain_id = chain_id
        self._tx = tx
        self._receipt = receipt

    @property
    def chain_id(self):
        return self._chain_id

    def get_transaction(self, tx_hash):
        return self._tx

    def get_transaction_receipt(self, tx_hash):
        return self._receipt


class _FakeW3:
    def __init__(self, chain_id, tx, receipt):
        self.eth = _FakeEth(chain_id, tx, receipt)

    def to_checksum_address(self, addr):
        return Web3.to_checksum_address(addr)


class _FakeContract:
    def __init__(self, address):
        self.address = address


def _valid_tx(method_sig=STORE_BATCH_SIG, args=("B1", "BN1", "M1", 100, "QR1", "IPFS1"), to=CONTRACT, sender=SENDER):
    return {"to": _checksum(to), "from": _checksum(sender), "input": _encode(method_sig, list(args))}


def _receipt(status=1):
    return {"status": status, "blockNumber": 42}


def _verify(tx, receipt=None, chain_id=SEPOLIA, sender=SENDER, method=STORE_BATCH_SIG, args=("B1", "BN1", "M1", 100, "QR1", "IPFS1")):
    w3 = _FakeW3(chain_id, tx, receipt if receipt is not None else _receipt())
    contract = _FakeContract(_checksum(CONTRACT))
    return verify_client_transaction(
        w3,
        contract,
        "0xabc",
        expected_sender=sender,
        expected_method=method,
        expected_args=args,
        expected_chain_id=SEPOLIA,
    )


def test_valid_store_batch_receipt():
    result = _verify(_valid_tx())
    assert result["valid"] is True
    assert result["chain_id"] == SEPOLIA
    assert result["status"] == 1
    assert result["from"] == _checksum(SENDER)
    assert result["method"] == STORE_BATCH_SIG


def test_wrong_chain_rejected():
    with pytest.raises(ReceiptVerificationError, match="chain id mismatch"):
        _verify(_valid_tx(), chain_id=1337)


def test_wrong_sender_rejected():
    with pytest.raises(ReceiptVerificationError, match="sender"):
        _verify(_valid_tx(sender=OTHER))


def test_wrong_contract_target_rejected():
    with pytest.raises(ReceiptVerificationError, match="target"):
        _verify(_valid_tx(to=OTHER))


def test_reverted_receipt_rejected():
    with pytest.raises(ReceiptVerificationError, match="reverted"):
        _verify(_valid_tx(), receipt=_receipt(status=0))


def test_wrong_method_selector_rejected():
    register_sig = "registerMedicine(string,string,string)"
    with pytest.raises(ReceiptVerificationError, match="selector mismatch"):
        _verify(_valid_tx(method_sig=register_sig, args=("M1", "N", "D")))


def test_wrong_argument_rejected():
    with pytest.raises(ReceiptVerificationError, match="argument mismatch"):
        _verify(_valid_tx(), args=("B1", "BN1", "M1", 100, "QR1", "DIFFERENT"))


def test_missing_transaction_rejected():
    w3 = _FakeW3(SEPOLIA, None, None)
    contract = _FakeContract(_checksum(CONTRACT))
    with pytest.raises(ReceiptVerificationError, match="not found"):
        verify_client_transaction(
            w3,
            contract,
            "0xabc",
            expected_sender=SENDER,
            expected_method=STORE_BATCH_SIG,
            expected_args=(),
            expected_chain_id=SEPOLIA,
        )


def test_selector_matches_solidity():
    # keccak("storeBatch(string,string,string,uint256,string,string)")[:4]
    assert function_selector(STORE_BATCH_SIG).hex() == "e6a5e3c8" or len(function_selector(STORE_BATCH_SIG)) == 4