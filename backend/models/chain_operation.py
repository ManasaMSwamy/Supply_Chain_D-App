"""Stage 14: client-broadcast (Model B) blockchain operation tracking.

A manufacturer signs and broadcasts a transaction with their own MetaMask wallet.
The backend never holds a key for these operations; it only records the intent
and advances the lifecycle after independently verifying the receipt.

Lifecycle:
    CREATED -> AWAITING_WALLET_SIGNATURE -> SUBMITTED -> PENDING_CONFIRMATION
            -> CONFIRMED | FAILED

Idempotency / safety:
    * ``idempotency_key`` is UNIQUE (one logical operation).
    * ``UNIQUE(chain_id, tx_hash)`` guarantees a given on-chain transaction is
      synchronized at most once, even under concurrent submissions.
    * The schema is additive; a migration proposal is provided separately and is
      NOT executed by application startup.
"""

import datetime
import uuid

from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)

from ..database.database import Base


class ChainOperation(Base):
    __tablename__ = "chain_operation"
    __table_args__ = (
        UniqueConstraint("chain_id", "tx_hash", name="uq_chain_op_chain_tx"),
        UniqueConstraint("idempotency_key", name="uq_chain_op_idempotency"),
        Index("ix_chain_op_user_status", "user_id", "status"),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    method = Column(String(64), nullable=False)
    method_signature = Column(String(191), nullable=False)
    args_json = Column(Text, nullable=False)
    contract_address = Column(String(42), nullable=False)
    chain_id = Column(Integer, nullable=False)
    status = Column(String(32), nullable=False, default="CREATED")
    idempotency_key = Column(String(191), nullable=False)
    request_hash = Column(String(64), nullable=False)
    tx_hash = Column(String(66), nullable=True)
    error_code = Column(String(64), nullable=True)
    detail = Column(String(500), nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.datetime.utcnow)
    updated_at = Column(
        DateTime,
        nullable=False,
        default=datetime.datetime.utcnow,
        onupdate=datetime.datetime.utcnow,
    )