"""Database models for multi-instance-safe transaction sending.

These tables back Stage 1 of the Sepolia integration:

- ``chain_nonce_allocation``: one row per (address, nonce) reservation. The
  ``UNIQUE(address, nonce)`` constraint is the atomic guard that prevents two
  backend instances from ever reusing the same nonce. A nonce is never reused
  while its row is unresolved (PENDING/SENT/CONFIRMED, or FAILED with a
  broadcast tx_hash).
- ``chain_send_idempotency``: one row per logical action. The primary key on
  ``idempotency_key`` guarantees a duplicate send is never broadcast twice.

The schema is additive and does not touch existing tables. A migration script
is provided separately and is NOT executed by application startup.
"""

import datetime
import uuid

from sqlalchemy import (
    Column,
    DateTime,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship  # noqa: F401  (kept for parity)

from ..database.database import Base


class ChainNonceAllocation(Base):
    __tablename__ = "chain_nonce_allocation"
    __table_args__ = (
        UniqueConstraint("address", "nonce", name="uq_chain_nonce_address_nonce"),
        Index("ix_chain_nonce_idempotency", "idempotency_key"),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    address = Column(String(42), nullable=False, index=True)
    nonce = Column(Integer, nullable=False)
    status = Column(String(20), nullable=False, default="PENDING")
    idempotency_key = Column(String(191), nullable=False)
    tx_hash = Column(String(66), nullable=True)
    instance_id = Column(String(64), nullable=True)
    error_code = Column(String(64), nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.datetime.utcnow)
    updated_at = Column(
        DateTime,
        nullable=False,
        default=datetime.datetime.utcnow,
        onupdate=datetime.datetime.utcnow,
    )


class ChainSendIdempotency(Base):
    __tablename__ = "chain_send_idempotency"

    idempotency_key = Column(String(191), primary_key=True)
    request_hash = Column(String(64), nullable=False)
    status = Column(String(20), nullable=False, default="IN_PROGRESS")
    tx_hash = Column(String(66), nullable=True)
    result_json = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.datetime.utcnow)
    updated_at = Column(
        DateTime,
        nullable=False,
        default=datetime.datetime.utcnow,
        onupdate=datetime.datetime.utcnow,
    )