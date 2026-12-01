"""Stage 14: client-broadcast (Model B) operation orchestration.

The manufacturer's wallet signs and broadcasts; the backend verifies the receipt
and then synchronizes application records exactly once. No private keys are used
or stored here.
"""

from __future__ import annotations

import datetime
import json
import logging
import uuid
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..blockchain.networks import (
    OP_AWAITING_SIGNATURE,
    OP_CONFIRMED,
    OP_CREATED,
    OP_FAILED,
    OP_PENDING,
    OP_SUBMITTED,
    SEPOLIA_CHAIN_ID,
)
from ..models.batch import Batch
from ..models.blockchain_transaction import BlockchainTransaction
from ..models.chain_operation import ChainOperation
from ..services.client_tx_verification import (
    ReceiptVerificationError,
    verify_client_transaction,
)

logger = logging.getLogger("chain_operation")

# Canonical method signatures — the single source of truth. Never invent others.
METHOD_SIGNATURES = {
    "registerMedicine": "registerMedicine(string,string,string)",
    "storeBatch": "storeBatch(string,string,string,uint256,string,string)",
    "transferOwnership": "transferOwnership(string,address)",
}

# BlockchainTransaction.action label per method.
ACTION_LABELS = {
    "registerMedicine": "RegisterMedicine",
    "storeBatch": "StoreBatch",
    "transferOwnership": "Transfer",
}

# Methods a Manufacturer is permitted to execute.
MANUFACTURER_METHODS = ("registerMedicine", "storeBatch")


class OperationError(RuntimeError):
    """Base error for operation orchestration."""


class ValidationError(OperationError):
    """Raised when method/arguments are invalid."""


class OperationConflict(OperationError):
    """Raised on conflicting/duplicate submissions."""


class ReceiptRejected(OperationError):
    """Raised when the backend cannot verify the receipt."""


def _now() -> datetime.datetime:
    return datetime.datetime.utcnow()


def _checksum(address: str) -> str:
    from web3 import Web3

    return Web3.to_checksum_address(address)


def _is_valid_address(value: Any) -> bool:
    if not isinstance(value, str) or not value.startswith("0x") or len(value) != 42:
        return False
    try:
        _checksum(value)
        return True
    except Exception:
        return False


def validate_and_normalize(method: str, args: list) -> list:
    """Validate arguments for ``method`` and return a normalized copy.

    Raises :class:`ValidationError` on any problem. Addresses are checksummed;
    the uint quantity is coerced to ``int``.
    """
    if method not in METHOD_SIGNATURES:
        raise ValidationError(f"Unsupported method: {method}")
    if not isinstance(args, list):
        raise ValidationError("args must be a list")

    if method == "registerMedicine":
        if len(args) != 3 or not all(isinstance(a, str) for a in args):
            raise ValidationError("registerMedicine expects (code, name, description)")
        if not args[0].strip():
            raise ValidationError("Medicine code cannot be empty")
        return list(args)

    if method == "storeBatch":
        if len(args) != 6:
            raise ValidationError("storeBatch expects (id, batchNumber, medicineCode, quantity, qrCodeValue, ipfsHash)")
        _id, batch_number, medicine_code, quantity, qr, ipfs = args
        if not all(isinstance(x, str) for x in (_id, batch_number, medicine_code, qr, ipfs)):
            raise ValidationError("storeBatch string arguments must be strings")
        if not _id.strip():
            raise ValidationError("Batch id cannot be empty")
        if isinstance(quantity, bool) or not isinstance(quantity, int):
            raise ValidationError("quantity must be an integer")
        if quantity < 0:
            raise ValidationError("quantity must be non-negative")
        return [_id, batch_number, medicine_code, int(quantity), qr, ipfs]

    # transferOwnership
    if len(args) != 2 or not isinstance(args[0], str) or not args[0].strip():
        raise ValidationError("transferOwnership expects (batchId, newOwnerAddress)")
    if not _is_valid_address(args[1]):
        raise ValidationError("newOwner must be a valid Ethereum address")
    return [args[0], _checksum(args[1])]


def create_operation(db: Session, user: Any, method: str, args: list) -> ChainOperation:
    """Create a CREATED operation for an authenticated manufacturer."""
    if getattr(user, "role", None) != "Manufacturer":
        raise OperationError("Only Manufacturers can create blockchain operations")
    normalized = validate_and_normalize(method, args)
    op = ChainOperation(
        id=str(uuid.uuid4()),
        user_id=user.id,
        method=method,
        method_signature=METHOD_SIGNATURES[method],
        args_json=json.dumps(normalized),
        contract_address="",
        chain_id=SEPOLIA_CHAIN_ID,
        status=OP_CREATED,
        idempotency_key=uuid.uuid4().hex,
        request_hash=uuid.uuid4().hex,
    )
    db.add(op)
    db.commit()
    db.refresh(op)
    return op


def get_operation(db: Session, op_id: str, user: Any) -> ChainOperation:
    op = (
        db.query(ChainOperation)
        .filter(ChainOperation.id == op_id, ChainOperation.user_id == user.id)
        .first()
    )
    if op is None:
        raise OperationError("Operation not found")
    return op


def submit_receipt(
    db: Session,
    w3: Any,
    contract: Any,
    op: ChainOperation,
    tx_hash: str,
) -> dict:
    """Verify a client-broadcast receipt and synchronize records exactly once.

    Idempotent: re-submitting the same tx hash returns the confirmed result
    without creating duplicate records. Concurrent submissions are safe via the
    UNIQUE(chain_id, tx_hash) constraint.
    """
    if op.status == OP_CONFIRMED:
        return _confirmed_payload(op)

    tx_hash = tx_hash if str(tx_hash).startswith("0x") else f"0x{tx_hash}"
    if op.tx_hash and op.tx_hash.lower() != tx_hash.lower():
        raise OperationConflict("Operation already has a different transaction hash")

    op.tx_hash = tx_hash
    op.status = OP_PENDING
    op.updated_at = _now()
    db.commit()

    expected_args = json.loads(op.args_json)
    try:
        result = verify_client_transaction(
            w3,
            contract,
            tx_hash,
            expected_sender=_checksum(_user_address(db, op)),
            expected_method=op.method_signature,
            expected_args=tuple(expected_args),
            expected_chain_id=op.chain_id,
        )
    except ReceiptVerificationError as exc:
        op.status = OP_FAILED
        op.error_code = "RECEIPT_REJECTED"
        op.detail = str(exc)[:500]
        op.updated_at = _now()
        db.commit()
        raise ReceiptRejected(str(exc)) from exc

    try:
        _synchronize(db, op, result)
        op.status = OP_CONFIRMED
        op.detail = None
        op.error_code = None
        op.updated_at = _now()
        db.commit()
    except IntegrityError:
        # A concurrent submission already synchronized this tx hash.
        db.rollback()
        op = get_operation(db, op.id, _UserRef(op.user_id))
        if op.status == OP_CONFIRMED:
            return _confirmed_payload(op)
        raise OperationConflict("Concurrent synchronization detected; retry")

    return _confirmed_payload(op)


def _synchronize(db: Session, op: ChainOperation, result: dict) -> None:
    """Persist the verified transaction and link existing records idempotently."""
    existing = (
        db.query(BlockchainTransaction)
        .filter(BlockchainTransaction.tx_hash == result["tx_hash"])
        .first()
    )
    batch_id = None
    if op.method in ("storeBatch", "transferOwnership"):
        args = json.loads(op.args_json)
        batch = _find_batch(db, args[0])
        if batch is not None:
            batch_id = batch.id
            batch.smart_contract_address = result["contract"]
            batch.blockchain_tx_hash = result["tx_hash"]
            batch.blockchain_registration_status = "Confirmed"

    if existing is None:
        db.add(
            BlockchainTransaction(
                id=str(uuid.uuid4()),
                batch_id=batch_id,
                tx_hash=result["tx_hash"],
                from_address=result["from"],
                to_address=result["to"],
                action=ACTION_LABELS.get(op.method, op.method),
                block_number=result.get("block_number"),
            )
        )
        db.flush()


def _find_batch(db: Session, key: str) -> Batch | None:
    from sqlalchemy import func

    return (
        db.query(Batch)
        .filter(
            (Batch.id == key)
            | (func.lower(Batch.batch_number) == key.lower())
        )
        .first()
    )


def _user_address(db: Session, op: ChainOperation) -> str:
    from ..models.user import User

    user = db.query(User).filter(User.id == op.user_id).first()
    if user is None or not user.blockchain_address:
        raise ReceiptRejected("Bound wallet address is missing")
    return user.blockchain_address


class _UserRef:
    """Lightweight user stand-in carrying only the id (for get_operation)."""

    def __init__(self, user_id: str):
        self.id = user_id


def _confirmed_payload(op: ChainOperation) -> dict:
    return {
        "status": OP_CONFIRMED,
        "operation_id": op.id,
        "method": op.method,
        "tx_hash": op.tx_hash,
        "chain_id": op.chain_id,
    }