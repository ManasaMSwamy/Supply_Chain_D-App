"""DB-backed, multi-instance-safe transaction sending for Sepolia.

Responsibilities (Stage 1):
- Atomic nonce allocation with a UNIQUE(address, nonce) guard.
- Idempotency ledger so a logical action is broadcast at most once.
- Pending-transaction recovery (never reuse an unresolved nonce).
- Receipt + confirmation handling.
- Bounded timeout and retry that first checks for an already-broadcast tx.
- Secure logging (no secrets, no raw signed tx, no credentialed URLs).

The service never loads the contract owner key; it only uses a RoutineSigner.
All live paths require ``allow_mock=False`` at the caller level.
"""

from __future__ import annotations

import json
import logging
import os
import random
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from ..blockchain.networks import (
    IDEM_CONFIRMED,
    IDEM_FAILED,
    IDEM_IN_PROGRESS,
    NONCE_CONFIRMED,
    NONCE_FAILED,
    NONCE_PENDING,
    NONCE_SENT,
)
from ..models.chain_send import ChainNonceAllocation, ChainSendIdempotency

logger = logging.getLogger("chain_tx")

DEFAULT_TIMEOUT_SECONDS = 120
DEFAULT_MAX_RETRIES = 3
DEFAULT_CONFIRMATIONS = 1
DEFAULT_ALLOCATION_ATTEMPTS = 20


class ChainTxError(RuntimeError):
    """Base error for chain transaction orchestration."""


class IdempotencyConflict(ChainTxError):
    """Raised when an idempotency key is reused with different payload or is in progress."""


class NonceAllocationError(ChainTxError):
    """Raised when a nonce cannot be atomically allocated."""


class BroadcastError(ChainTxError):
    """Raised when a transaction could not be broadcast."""


@dataclass
class SendResult:
    tx_hash: Optional[str]
    status: str  # CONFIRMED | FAILED
    nonce: Optional[int]
    block_number: Optional[int] = None
    block_hash: Optional[str] = None
    receipt_status: Optional[int] = None
    confirmations: Optional[int] = None
    detail: Optional[str] = None
    already_broadcast: bool = False


def _instance_id() -> str:
    return os.getenv("RENDER_INSTANCE_ID") or os.getenv("HOSTNAME") or uuid.uuid4().hex[:16]


def _now() -> Any:
    import datetime

    return datetime.datetime.utcnow()


def _is_used_status(status: str, tx_hash: Optional[str]) -> bool:
    """A nonce is consumed (must not be reused) unless it failed before broadcast."""
    if status in (NONCE_PENDING, NONCE_SENT, NONCE_CONFIRMED):
        return True
    if status == NONCE_FAILED:
        return tx_hash is not None
    return False


def _request_hash(request_hash: Optional[str], payload: Any) -> str:
    if request_hash:
        return request_hash
    import hashlib

    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()


# ---------------------------------------------------------------------------
# Idempotency
# ---------------------------------------------------------------------------
def begin_idempotent(
    session: Session,
    idempotency_key: str,
    request_hash: str,
) -> Optional[ChainSendIdempotency]:
    """Reserve an idempotency key.

    Returns ``None`` when the caller may proceed (fresh reservation). Returns
    the existing row when a prior send already reached a terminal state. Raises
    ``IdempotencyConflict`` when the key is in progress or reused with a
    different payload.
    """
    row = ChainSendIdempotency(
        idempotency_key=idempotency_key,
        request_hash=request_hash,
        status=IDEM_IN_PROGRESS,
    )
    session.add(row)
    try:
        session.commit()
        return None
    except IntegrityError:
        session.rollback()
        existing = (
            session.query(ChainSendIdempotency)
            .filter(ChainSendIdempotency.idempotency_key == idempotency_key)
            .first()
        )
        if existing is None:  # pragma: no cover - defensive
            raise IdempotencyConflict("idempotency key in use")
        if existing.request_hash != request_hash:
            raise IdempotencyConflict("idempotency key reused with different payload")
        if existing.status == IDEM_IN_PROGRESS:
            raise IdempotencyConflict("action already in progress")
        return existing


def finish_idempotent(
    session: Session,
    idempotency_key: str,
    status: str,
    tx_hash: Optional[str],
    result: Optional[dict] = None,
) -> None:
    row = (
        session.query(ChainSendIdempotency)
        .filter(ChainSendIdempotency.idempotency_key == idempotency_key)
        .first()
    )
    if row is None:  # pragma: no cover - defensive
        return
    row.status = status
    row.tx_hash = tx_hash
    row.result_json = json.dumps(result, default=str) if result is not None else None
    row.updated_at = _now()
    session.commit()


# ---------------------------------------------------------------------------
# Nonce allocation (atomic, multi-instance safe)
# ---------------------------------------------------------------------------
def allocate_nonce(
    session: Session,
    address: str,
    idempotency_key: str,
    max_attempts: int = DEFAULT_ALLOCATION_ATTEMPTS,
) -> tuple[int, ChainNonceAllocation]:
    """Atomically allocate the next unused nonce for ``address``.

    Correctness relies on ``UNIQUE(address, nonce)``: if two instances compute
    the same candidate, exactly one insert wins and the loser retries with the
    next candidate. Unresolved nonces are never reused.
    """
    address = address.lower()
    last_error: Optional[Exception] = None
    for _ in range(max_attempts):
        # Monotonic allocation: candidate is always greater than every nonce ever
        # used for this address (any status). This guarantees an unresolved nonce
        # is never reused; gaps left by failed-before-broadcast rows are fine.
        existing = [
            row.nonce
            for row in session.query(ChainNonceAllocation)
            .filter(ChainNonceAllocation.address == address)
            .all()
        ]
        candidate = (max(existing) + 1) if existing else 0
        row = ChainNonceAllocation(
            address=address,
            nonce=candidate,
            status=NONCE_PENDING,
            idempotency_key=idempotency_key,
            instance_id=_instance_id(),
        )
        session.add(row)
        try:
            session.commit()
            return candidate, row
        except (IntegrityError, OperationalError) as exc:
            # IntegrityError -> another instance won the same nonce (retry).
            # OperationalError -> transient DB lock / deadlock (retry). MySQL
            # InnoDB uses next-key/gap locks under concurrency, so a short
            # randomized backoff before retrying avoids hot-loop deadlocks.
            session.rollback()
            last_error = exc
            time.sleep(random.uniform(0.005, 0.03))
            continue
    raise NonceAllocationError(
        f"could not allocate a unique nonce for {address} after {max_attempts} attempts"
    ) from last_error


def _mark_nonce(
    session: Session,
    row: ChainNonceAllocation,
    status: str,
    tx_hash: Optional[str] = None,
    error_code: Optional[str] = None,
) -> None:
    row.status = status
    if tx_hash is not None:
        row.tx_hash = tx_hash
    if error_code is not None:
        row.error_code = error_code
    row.updated_at = _now()
    session.commit()


# ---------------------------------------------------------------------------
# Pending recovery
# ---------------------------------------------------------------------------
def recover_pending(
    session: Session,
    w3: Any,
    timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS,
    confirmations: int = DEFAULT_CONFIRMATIONS,
) -> dict:
    """Reconcile unresolved rows. Never reuses an unresolved nonce.

    - PENDING (never broadcast) older than timeout -> FAILED (nonce reusable).
    - SENT with a tx_hash: query receipt; CONFIRMED / FAILED accordingly.
      If not found, the row stays SENT (nonce remains consumed).
    """
    summary = {"recovered": 0, "confirmed": 0, "failed": 0, "unresolved": 0}
    now = _now()
    rows = (
        session.query(ChainNonceAllocation)
        .filter(ChainNonceAllocation.status.in_([NONCE_PENDING, NONCE_SENT]))
        .all()
    )
    for row in rows:
        age = (now - row.created_at).total_seconds()
        if row.status == NONCE_PENDING and row.tx_hash is None:
            if age >= timeout_seconds:
                _mark_nonce(session, row, NONCE_FAILED, error_code="NEVER_BROADCAST")
                summary["failed"] += 1
                summary["recovered"] += 1
            else:
                summary["unresolved"] += 1
            continue

        if row.status == NONCE_SENT and row.tx_hash:
            receipt = _safe_receipt(w3, row.tx_hash)
            if receipt is None:
                summary["unresolved"] += 1
                continue
            status = receipt.get("status")
            if status == 1:
                _mark_nonce(session, row, NONCE_CONFIRMED)
                summary["confirmed"] += 1
                summary["recovered"] += 1
            else:
                _mark_nonce(session, row, NONCE_FAILED, error_code="ONCHAIN_FAILED")
                summary["failed"] += 1
                summary["recovered"] += 1
    return summary


# ---------------------------------------------------------------------------
# Receipt / confirmation
# ---------------------------------------------------------------------------
def _safe_receipt(w3: Any, tx_hash: str) -> Optional[dict]:
    try:
        raw = w3.eth.get_transaction_receipt(tx_hash)
    except Exception:
        return None
    if not raw:
        return None
    return {
        "status": raw.get("status"),
        "blockNumber": raw.get("blockNumber"),
        "blockHash": raw.get("blockHash"),
    }


def wait_for_receipt(
    w3: Any,
    tx_hash: str,
    timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS,
    confirmations: int = DEFAULT_CONFIRMATIONS,
    poll_interval: float = 1.0,
) -> dict:
    """Poll for a receipt until confirmed or timeout. Raises TimeoutError."""
    deadline = time.time() + timeout_seconds
    latest = getattr(w3.eth, "block_number", 0) or 0
    while time.time() < deadline:
        receipt = _safe_receipt(w3, tx_hash)
        if receipt is not None:
            status = receipt.get("status")
            block_number = receipt.get("blockNumber") or 0
            latest = getattr(w3.eth, "block_number", latest) or latest
            confs = (latest - block_number + 1) if latest else 1
            if status != 1:
                return {**receipt, "confirmations": confs, "ok": False}
            if confs >= confirmations:
                return {**receipt, "confirmations": confs, "ok": True}
        time.sleep(poll_interval)
    raise TimeoutError(f"receipt for {tx_hash} not confirmed within {timeout_seconds}s")


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------
def send_transaction(
    session: Session,
    w3: Any,
    signer: Any,
    tx_factory: Callable[[int, int], dict],
    idempotency_key: str,
    request_hash: Optional[str] = None,
    payload: Any = None,
    timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS,
    max_retries: int = DEFAULT_MAX_RETRIES,
    confirmations: int = DEFAULT_CONFIRMATIONS,
) -> SendResult:
    """Sign, broadcast, and confirm a contract transaction exactly once.

    ``tx_factory(nonce, chain_id)`` must return a fully-formed transaction dict
    (including ``from``, ``to``, ``data``, ``gas`` and EIP-1559 fee fields).
    Retry is bounded and always re-checks for an already-broadcast transaction
    before sending again.
    """
    req_hash = _request_hash(request_hash, payload if payload is not None else idempotency_key)
    existing = begin_idempotent(session, idempotency_key, req_hash)
    if existing is not None:
        return _result_from_existing(existing)

    recover_pending(session, w3, timeout_seconds, confirmations)

    chain_id = int(w3.eth.chain_id)
    address = signer.address.lower()

    attempt = 0
    last_error: Optional[Exception] = None
    while attempt < max_retries:
        attempt += 1
        nonce_row = None
        try:
            nonce, nonce_row = allocate_nonce(session, address, idempotency_key)
            tx = tx_factory(nonce, chain_id)
            signed = signer.sign(tx)
            raw = signer.raw_from_signed(signed)
            tx_hash = _to_hex(w3, w3.eth.send_raw_transaction(raw))
            _mark_nonce(session, nonce_row, NONCE_SENT, tx_hash=tx_hash)
            finish_idempotent(session, idempotency_key, IDEM_IN_PROGRESS, tx_hash)

            receipt = wait_for_receipt(w3, tx_hash, timeout_seconds, confirmations)
            if receipt.get("ok"):
                _mark_nonce(session, nonce_row, NONCE_CONFIRMED)
                finish_idempotent(
                    session, idempotency_key, IDEM_CONFIRMED, tx_hash,
                    {"tx_hash": tx_hash, "nonce": nonce, "status": "CONFIRMED"},
                )
                return SendResult(
                    tx_hash=tx_hash,
                    status="CONFIRMED",
                    nonce=nonce,
                    block_number=receipt.get("blockNumber"),
                    block_hash=_hex_or_none(receipt.get("blockHash")),
                    receipt_status=receipt.get("status"),
                    confirmations=receipt.get("confirmations"),
                )
            _mark_nonce(session, nonce_row, NONCE_FAILED, error_code="ONCHAIN_FAILED")
            finish_idempotent(session, idempotency_key, IDEM_FAILED, tx_hash,
                              {"tx_hash": tx_hash, "status": "FAILED"})
            return SendResult(
                tx_hash=tx_hash, status="FAILED", nonce=nonce,
                receipt_status=receipt.get("status"),
                detail="on-chain receipt status != 1",
            )
        except TimeoutError as exc:
            last_error = exc
            # A transaction may have been broadcast. NEVER re-send on retry:
            # either finalize from the existing tx_hash or fail without resending.
            if nonce_row is not None and nonce_row.tx_hash:
                _mark_nonce(session, nonce_row, NONCE_SENT, error_code="TIMEOUT")
            resolved = _finalize_existing_broadcast(
                session, idempotency_key, w3, timeout_seconds, confirmations
            )
            if resolved is not None:
                return resolved
            _finish_failed(session, idempotency_key, last_error)
            raise BroadcastError(
                f"transaction {idempotency_key} broadcast but not confirmed within timeout"
            )
        except Exception as exc:  # transient broadcast/RPC failure
            last_error = exc
            if nonce_row is not None and nonce_row.tx_hash is None:
                # Nothing was broadcast; the nonce is reusable.
                _mark_nonce(session, nonce_row, NONCE_FAILED, error_code="SEND_ERROR")
            # Defensive: if a prior attempt actually broadcast, finalize instead
            # of sending a duplicate.
            resolved = _finalize_existing_broadcast(
                session, idempotency_key, w3, timeout_seconds, confirmations, only_if_hash=True
            )
            if resolved is not None:
                return resolved
            continue

    _finish_failed(session, idempotency_key, last_error)
    raise BroadcastError(f"transaction {idempotency_key} failed after {max_retries} attempts")


def _finalize_existing_broadcast(
    session: Session,
    idempotency_key: str,
    w3: Any,
    timeout_seconds: int,
    confirmations: int,
    only_if_hash: bool = False,
) -> Optional[SendResult]:
    """Finalize a prior broadcast for this idempotency key, if any.

    Returns a SendResult when a broadcast tx reached a terminal state, or when
    an unresolved broadcast must not be re-sent (returns a FAILED result). If
    ``only_if_hash`` is True and there is no broadcast tx_hash, returns None so
    the caller may safely retry.
    """
    row = (
        session.query(ChainNonceAllocation)
        .filter(ChainNonceAllocation.idempotency_key == idempotency_key)
        .order_by(ChainNonceAllocation.created_at.desc())
        .first()
    )
    if row is None or not row.tx_hash:
        return None if only_if_hash else None
    try:
        receipt = wait_for_receipt(w3, row.tx_hash, timeout_seconds, confirmations)
    except TimeoutError:
        # Unresolved broadcast: do not resend.
        return SendResult(
            tx_hash=row.tx_hash, status="FAILED", nonce=row.nonce,
            detail="broadcast unresolved after timeout", already_broadcast=True,
        )
    if receipt.get("ok"):
        _mark_nonce(session, row, NONCE_CONFIRMED)
        finish_idempotent(session, idempotency_key, IDEM_CONFIRMED, row.tx_hash,
                          {"tx_hash": row.tx_hash, "nonce": row.nonce, "status": "CONFIRMED"})
        return SendResult(
            tx_hash=row.tx_hash, status="CONFIRMED", nonce=row.nonce,
            block_number=receipt.get("blockNumber"),
            receipt_status=receipt.get("status"),
            confirmations=receipt.get("confirmations"),
            already_broadcast=True,
        )
    _mark_nonce(session, row, NONCE_FAILED, error_code="ONCHAIN_FAILED")
    finish_idempotent(session, idempotency_key, IDEM_FAILED, row.tx_hash,
                      {"tx_hash": row.tx_hash, "status": "FAILED"})
    return SendResult(
        tx_hash=row.tx_hash, status="FAILED", nonce=row.nonce,
        receipt_status=receipt.get("status"), already_broadcast=True,
    )


def _result_from_existing(row: ChainSendIdempotency) -> SendResult:
    result = json.loads(row.result_json) if row.result_json else {}
    return SendResult(
        tx_hash=row.tx_hash,
        status="CONFIRMED" if row.status == IDEM_CONFIRMED else "FAILED",
        nonce=result.get("nonce"),
        detail="idempotent replay",
        already_broadcast=True,
    )


def _finish_failed(session: Session, idempotency_key: str, error: Optional[Exception]) -> None:
    code = "ERROR"
    if isinstance(error, TimeoutError):
        code = "TIMEOUT"
    finish_idempotent(session, idempotency_key, IDEM_FAILED, None, {"error": code})


def _to_hex(w3: Any, value: Any) -> str:
    if isinstance(value, str):
        return value
    try:
        return w3.to_hex(value)
    except Exception:
        return str(value)


def _hex_or_none(value: Any) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, str):
        return value
    try:
        return "0x" + bytes(value).hex()
    except Exception:
        return str(value)