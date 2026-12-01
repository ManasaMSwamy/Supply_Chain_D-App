"""Stage 13: server-side verification of client-submitted blockchain receipts.

Model B (individual MetaMask wallets) means the browser builds and broadcasts the
transaction with the user's own wallet. The backend therefore never holds a key
for these operations; instead it *verifies* the resulting transaction before it
records anything or marks a batch/medicine as synced.

A receipt is only accepted when ALL of the following hold (plan §13):

    * the connected node is the expected chain (Sepolia, 11155111)
    * the transaction was mined (receipt present) with status == 1
    * ``tx.to`` is the configured SupplyChain contract
    * ``tx.from`` equals the wallet bound to the authenticated user
    * the calldata selector matches the expected contract method
    * the decoded arguments match the expected values

Nothing here sends transactions or holds private keys. Idempotency by transaction
hash is the caller's responsibility (it persists the hash as an idempotency key
so a replayed receipt can never trigger a duplicate sync).
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger("client_tx_verification")

try:  # web3 is optional in the test environment
    from web3 import Web3

    WEB3_AVAILABLE = True
except ModuleNotFoundError:  # pragma: no cover - exercised only without web3
    Web3 = None  # type: ignore[assignment]
    WEB3_AVAILABLE = False


class ReceiptVerificationError(RuntimeError):
    """Raised when a receipt cannot be verified (invalid result, never partial)."""


def _checksum(w3: Any, address: str) -> str:
    return w3.to_checksum_address(address)


def function_selector(signature: str) -> bytes:
    """Return the 4-byte selector for a canonical signature.

    ``signature`` is the canonical Solidity signature, e.g.
    ``"storeBatch(string,string,string,uint256,string,string)"``.
    """
    if not WEB3_AVAILABLE:
        raise ReceiptVerificationError("web3 is not available - cannot compute selector")
    return Web3.keccak(text=signature)[:4]


def verify_client_transaction(
    w3: Any,
    contract: Any,
    tx_hash: str,
    *,
    expected_sender: str,
    expected_method: str,
    expected_args: tuple[Any, ...] | list[Any] | None = None,
    expected_chain_id: int,
    contract_address: str | None = None,
) -> dict[str, Any]:
    """Verify a client-broadcast transaction against the expected operation.

    Returns a dict describing the verified transaction on success. Raises
    :class:`ReceiptVerificationError` on any failed check so callers can never
    mistake an unverified receipt for a successful on-chain operation.
    """
    if not WEB3_AVAILABLE or w3 is None:
        raise ReceiptVerificationError("web3 is not available - cannot verify transaction")

    contract_address = contract_address or getattr(contract, "address", None)
    if not contract_address:
        raise ReceiptVerificationError("contract address is unknown")

    try:
        tx_hash_hex = tx_hash if str(tx_hash).startswith("0x") else f"0x{tx_hash}"
        tx = w3.eth.get_transaction(tx_hash_hex)
    except Exception as exc:  # noqa: BLE001 - surface as verification failure
        raise ReceiptVerificationError(f"transaction lookup failed: {exc}") from exc

    if tx is None:
        raise ReceiptVerificationError("transaction not found on chain")

    # Chain must match the expected network (no cross-chain / ganache acceptance).
    try:
        chain_id = w3.eth.chain_id
    except Exception as exc:  # noqa: BLE001
        raise ReceiptVerificationError(f"could not read chain id: {exc}") from exc
    if int(chain_id) != int(expected_chain_id):
        raise ReceiptVerificationError(
            f"chain id mismatch: connected={chain_id} expected={expected_chain_id}"
        )

    # Destination must be the configured contract.
    tx_to = tx.get("to")
    if not tx_to or _checksum(w3, tx_to) != _checksum(w3, contract_address):
        raise ReceiptVerificationError("transaction target is not the SupplyChain contract")

    # Sender must be the wallet bound to the authenticated user.
    tx_from = tx.get("from")
    if not tx_from or _checksum(w3, tx_from) != _checksum(w3, expected_sender):
        raise ReceiptVerificationError("transaction sender does not match the bound wallet")

    # Calldata must target the expected method.
    input_data = tx.get("input") or b""
    if isinstance(input_data, str):
        input_bytes = bytes.fromhex(input_data[2:] if input_data.startswith("0x") else input_data)
    else:
        input_bytes = bytes(input_data)
    selector = function_selector(expected_method)
    if input_bytes[:4] != selector:
        raise ReceiptVerificationError(
            f"method selector mismatch: got 0x{input_bytes[:4].hex()} expected 0x{selector.hex()}"
        )

    # Decode and compare arguments when provided.
    decoded_args: list[Any] = []
    if expected_args is not None:
        decoded_args = _decode_args(w3, expected_method, input_bytes)
        if len(decoded_args) != len(expected_args):
            raise ReceiptVerificationError("argument count mismatch")
        for got, want in zip(decoded_args, expected_args):
            if not _args_equal(got, want):
                raise ReceiptVerificationError(
                    f"argument mismatch: got {got!r} expected {want!r}"
                )

    # Receipt must exist and have succeeded.
    try:
        receipt = w3.eth.get_transaction_receipt(tx_hash_hex)
    except Exception as exc:  # noqa: BLE001
        raise ReceiptVerificationError(f"receipt lookup failed: {exc}") from exc
    if receipt is None:
        raise ReceiptVerificationError("transaction is not mined yet")
    status = receipt.get("status")
    if status != 1:
        raise ReceiptVerificationError(f"transaction reverted (status={status})")

    return {
        "valid": True,
        "tx_hash": tx_hash_hex,
        "from": _checksum(w3, tx_from),
        "to": _checksum(w3, tx_to),
        "contract": _checksum(w3, contract_address),
        "chain_id": int(chain_id),
        "status": int(status),
        "block_number": receipt.get("blockNumber"),
        "method": expected_method,
        "args": decoded_args,
    }


def _decode_args(w3: Any, signature: str, input_bytes: bytes) -> list[Any]:
    """Decode the non-selector portion of calldata for ``signature``."""
    types = _arg_types(signature)
    if not types:
        return []
    try:
        from eth_abi import decode as abi_decode

        return list(abi_decode(types, input_bytes[4:]))
    except Exception as exc:  # noqa: BLE001
        raise ReceiptVerificationError(f"could not decode arguments: {exc}") from exc


def _arg_types(signature: str) -> list[str]:
    inside = signature[signature.index("(") + 1 : signature.rindex(")")]
    if not inside.strip():
        return []
    return [part.strip() for part in inside.split(",")]


def _args_equal(got: Any, want: Any) -> bool:
    if isinstance(got, (bytes, bytearray)) and isinstance(want, (bytes, bytearray)):
        return bytes(got) == bytes(want)
    if isinstance(got, bool) or isinstance(want, bool):
        return bool(got) == bool(want)
    if isinstance(got, int) and isinstance(want, int):
        return int(got) == int(want)
    return str(got).lower() == str(want).lower() if _is_address_like(got) else got == want


def _is_address_like(value: Any) -> bool:
    return isinstance(value, str) and value.startswith("0x") and len(value) == 42