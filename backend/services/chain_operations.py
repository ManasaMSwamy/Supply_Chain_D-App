"""Stage 3: routine write orchestration with on-chain authorization.

Routine writes (``registerMedicine``, ``storeBatch``, ``transferOwnership``) are
authorized against the deployed contract and then sent through the Stage 1
DB-backed transaction pipeline (nonce allocation + idempotency + receipts).

Owner-only operations (``approveManufacturer`` / ``revokeManufacturer``) are
NEVER signed here. They are prepared as unsigned transactions for the offline
owner wallet, and the backend only confirms the resulting receipt.

No owner private key is ever loaded by this module.
"""

from __future__ import annotations

from typing import Any, Optional

from sqlalchemy.orm import Session

from ..blockchain.authorization import (
    APPROVED_MANUFACTURER_METHODS,
    AuthorizationError,
    assert_not_owner_only,
    assert_owner_only,
    ensure_approved_manufacturer,
    ensure_current_owner,
    ensure_verified_wallet,
    idempotency_key,
)
from ..blockchain.networks import SEPOLIA_CHAIN_ID
from .chain_tx import SendResult, send_transaction

# Conservative fixed gas limits; the contract's string-heavy calls fit within
# these on Sepolia. Callers may override.
_GAS_REGISTER = 400_000
_GAS_STORE = 600_000
_GAS_TRANSFER = 300_000
_GAS_OWNER = 200_000


def to_receipt(result: SendResult, signer_address: str, contract_address: str) -> dict:
    """Map a SendResult to the receipt shape the routes already persist."""
    return {
        "tx_hash": result.tx_hash,
        "block_number": result.block_number,
        "block_hash": result.block_hash,
        "gas_used": None,
        "from_address": signer_address,
        "to_address": contract_address,
        "status": "success" if result.status == "CONFIRMED" else "failed",
        "nonce": result.nonce,
        "confirmations": result.confirmations,
        "detail": result.detail,
    }


def _fee_fields(w3: Any) -> dict:
    """Legacy (gasPrice) fee fields, kept simple and deterministic for tests."""
    try:
        gas_price = int(w3.eth.gas_price)
    except Exception:
        gas_price = 0
    return {"gasPrice": gas_price}


def register_medicine(
    session: Session,
    w3: Any,
    contract: Any,
    signer: Any,
    user: Any,
    code: str,
    name: str,
    description: str,
    timeout_seconds: int = 120,
    max_retries: int = 3,
    confirmations: int = 1,
) -> SendResult:
    """Register a medicine, enforcing verified wallet + on-chain approval."""
    assert_not_owner_only("registerMedicine")
    ensure_verified_wallet(user)
    ensure_approved_manufacturer(contract, signer.address)

    key = idempotency_key("registerMedicine", code)
    fees = _fee_fields(w3)

    def tx_factory(nonce: int, chain_id: int) -> dict:
        return contract.functions.registerMedicine(code, name, description).build_transaction(
            {
                "from": signer.address,
                "nonce": nonce,
                "chainId": chain_id,
                "gas": _GAS_REGISTER,
                **fees,
            }
        )

    return send_transaction(
        session,
        w3,
        signer,
        tx_factory,
        key,
        payload={"code": code, "name": name, "description": description},
        timeout_seconds=timeout_seconds,
        max_retries=max_retries,
        confirmations=confirmations,
    )


def store_batch(
    session: Session,
    w3: Any,
    contract: Any,
    signer: Any,
    user: Any,
    batch_id: str,
    batch_number: str,
    medicine_code: str,
    quantity: int,
    qr_code_value: str,
    ipfs_hash: str,
    timeout_seconds: int = 120,
    max_retries: int = 3,
    confirmations: int = 1,
) -> SendResult:
    """Store a batch, enforcing verified wallet + on-chain approval."""
    assert_not_owner_only("storeBatch")
    ensure_verified_wallet(user)
    ensure_approved_manufacturer(contract, signer.address)

    key = idempotency_key("storeBatch", batch_id)
    fees = _fee_fields(w3)

    def tx_factory(nonce: int, chain_id: int) -> dict:
        return contract.functions.storeBatch(
            batch_id, batch_number, medicine_code, int(quantity), qr_code_value, ipfs_hash
        ).build_transaction(
            {
                "from": signer.address,
                "nonce": nonce,
                "chainId": chain_id,
                "gas": _GAS_STORE,
                **fees,
            }
        )

    return send_transaction(
        session,
        w3,
        signer,
        tx_factory,
        key,
        payload={
            "batch_id": batch_id,
            "batch_number": batch_number,
            "medicine_code": medicine_code,
            "quantity": quantity,
        },
        timeout_seconds=timeout_seconds,
        max_retries=max_retries,
        confirmations=confirmations,
    )


def transfer_batch(
    session: Session,
    w3: Any,
    contract: Any,
    signer: Any,
    user: Any,
    batch_id: str,
    new_owner_address: str,
    timeout_seconds: int = 120,
    max_retries: int = 3,
    confirmations: int = 1,
) -> SendResult:
    """Transfer a batch, enforcing the signer is the current on-chain owner."""
    assert_not_owner_only("transferOwnership")
    ensure_verified_wallet(user)
    ensure_current_owner(contract, batch_id, signer.address)

    key = idempotency_key("transfer", batch_id, new_owner_address)
    fees = _fee_fields(w3)

    def tx_factory(nonce: int, chain_id: int) -> dict:
        return contract.functions.transferOwnership(
            batch_id, new_owner_address
        ).build_transaction(
            {
                "from": signer.address,
                "nonce": nonce,
                "chainId": chain_id,
                "gas": _GAS_TRANSFER,
                **fees,
            }
        )

    return send_transaction(
        session,
        w3,
        signer,
        tx_factory,
        key,
        payload={"batch_id": batch_id, "new_owner": new_owner_address},
        timeout_seconds=timeout_seconds,
        max_retries=max_retries,
        confirmations=confirmations,
    )


# ---------------------------------------------------------------------------
# Offline owner-wallet procedure
# ---------------------------------------------------------------------------
def prepare_owner_operation(
    contract: Any,
    method: str,
    args: list,
    chain_id: int = SEPOLIA_CHAIN_ID,
) -> dict:
    """Build an UNSIGNED owner-only transaction for offline signing.

    The routine backend never signs this. The returned dict is handed to the
    offline owner wallet; the backend later confirms the receipt via
    :func:`confirm_owner_receipt`.
    """
    assert_owner_only(method)
    if method not in APPROVED_MANUFACTURER_METHODS and method not in ("approveManufacturer", "revokeManufacturer"):
        # Defensive: only the two owner methods are supported.
        raise AuthorizationError(f"unsupported owner method: {method}")

    fn = getattr(contract.functions, method)(*args)
    unsigned = fn.build_transaction(
        {
            "from": "0x0000000000000000000000000000000000000000",
            "nonce": 0,
            "chainId": chain_id,
            "gas": _GAS_OWNER,
            "gasPrice": 0,
        }
    )
    # Guarantee no signature material is present.
    unsigned.pop("rawTransaction", None)
    unsigned.pop("raw_transaction", None)
    return {
        "method": method,
        "args": list(args),
        "chain_id": chain_id,
        "unsigned_transaction": unsigned,
        "status": "AWAITING_OWNER_SIGNATURE",
    }


def confirm_owner_receipt(w3: Any, tx_hash: str) -> dict:
    """Confirm an owner operation by its receipt. Never sends anything."""
    receipt = w3.eth.get_transaction_receipt(tx_hash)
    status = receipt.get("status")
    return {
        "tx_hash": tx_hash,
        "status": status,
        "confirmed": status == 1,
        "block_number": receipt.get("blockNumber"),
    }