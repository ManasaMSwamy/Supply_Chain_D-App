import uuid
import datetime
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from ..database.database import Base


class BatchBlockchainRegistrationEvent(Base):
    """Append-only registration evidence for batch blockchain remediation.

    Source of truth for remediation attempts and on-chain registration evidence.
    Never update or delete rows in application logic. Historical `batches`
    blockchain fields remain legacy and must not be overwritten/cleared.
    """

    __tablename__ = "batch_blockchain_registration_events"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_bbre_idempotency"),
        CheckConstraint(
            "receipt_status IS NULL OR receipt_status IN (0, 1)",
            name="chk_bbre_receipt",
        ),
        CheckConstraint("attempt_no >= 1", name="chk_bbre_attempt"),
        Index("ix_bbre_batch_occurred", "batch_id", "occurred_at", "id"),
        Index(
            "ix_bbre_batch_target_state",
            "batch_id",
            "chain_id",
            "target_contract_address",
            "state",
            "occurred_at",
        ),
        Index("ix_bbre_tx_hash", "tx_hash"),
        Index("ix_bbre_correlation", "correlation_id"),
        Index("ix_bbre_state_occurred", "state", "occurred_at"),
        Index("ix_bbre_event_type", "event_type", "occurred_at"),
        # Stage 10: do NOT force a charset/collation here. The child
        # `batch_id` FK must inherit the SAME charset/collation as the parent
        # `batches.id` (the DB/table default). Forcing utf8mb4_unicode_ci while
        # the parent uses the MySQL 8 default (utf8mb4_0900_ai_ci) caused
        # MySQL error 3780. Engine is still pinned to InnoDB.
        {"mysql_engine": "InnoDB"},
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    batch_id = Column(
        String(36),
        ForeignKey("batches.id", ondelete="RESTRICT", onupdate="RESTRICT", name="fk_bbre_batch"),
        nullable=False,
    )
    event_type = Column(String(48), nullable=False)
    state = Column(String(40), nullable=False)
    attempt_no = Column(Integer, nullable=False, default=1)
    chain_id = Column(Integer, nullable=False)
    target_contract_address = Column(String(42), nullable=True)
    actual_contract_address = Column(String(42), nullable=True)
    idempotency_key = Column(String(191), nullable=False)
    correlation_id = Column(String(36), nullable=True)
    tx_hash = Column(String(66), nullable=True)
    # Logical reference only (no DB FK) to preserve BlockchainTransaction independence.
    blockchain_transaction_id = Column(String(36), nullable=True)
    block_number = Column(Integer, nullable=True)
    block_hash = Column(String(66), nullable=True)
    from_address = Column(String(42), nullable=True)
    to_address = Column(String(42), nullable=True)
    receipt_status = Column(Integer, nullable=True)
    decoded_event_name = Column(String(64), nullable=True)
    decoded_batch_uuid = Column(String(36), nullable=True)
    onchain_exists = Column(Boolean, nullable=True)
    onchain_verified = Column(Boolean, nullable=True)
    evidence_source = Column(String(40), nullable=False)
    # Minimal legacy snapshot (point-in-time context, NOT blockchain proof).
    legacy_contract_address = Column(String(42), nullable=True)
    legacy_tx_hash = Column(String(66), nullable=True)
    legacy_registration_status = Column(String(20), nullable=True)
    legacy_snapshot_at = Column(DateTime(timezone=False), nullable=True)
    error_code = Column(String(64), nullable=True)
    error_detail_internal = Column(Text, nullable=True)  # internal only
    public_error_code = Column(String(64), nullable=True)
    # Logical reference only (no DB FK).
    created_by_user_id = Column(String(36), nullable=True)
    occurred_at = Column(DateTime(timezone=False), nullable=False)
    created_at = Column(DateTime(timezone=False), nullable=False, default=datetime.datetime.utcnow)

    batch = relationship("Batch", backref="blockchain_registration_events")
