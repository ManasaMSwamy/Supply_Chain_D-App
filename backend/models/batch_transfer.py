import uuid
import datetime
from sqlalchemy import Column, String, Integer, Float, DateTime, ForeignKey, Enum
from sqlalchemy.orm import relationship
from ..database.database import Base
import enum


class TransferStatus(str, enum.Enum):
    IN_TRANSIT = "IN_TRANSIT"
    DELIVERED = "DELIVERED"
    RECEIVED = "RECEIVED"
    CANCELLED = "CANCELLED"


class BatchTransfer(Base):
    __tablename__ = "batch_transfers"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()), index=True)
    batch_id = Column(String(36), ForeignKey("batches.id", ondelete="CASCADE"), nullable=False)
    sender_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    receiver_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    from_role = Column(String(50), nullable=True)
    to_role = Column(String(50), nullable=True)
    from_location = Column(String(255), nullable=True)
    to_location = Column(String(255), nullable=True)
    status = Column(String(50), nullable=False, default="IN_TRANSIT")
    dispatched_at = Column(DateTime, nullable=True)
    received_at = Column(DateTime, nullable=True)
    quantity = Column(Integer, nullable=True)
    blockchain_tx_hash = Column(String(255), nullable=True)
    current_temperature = Column(Float, nullable=True)
    current_humidity = Column(Float, nullable=True)
    cold_chain_status = Column(String(50), nullable=True)
    notes = Column(String(500), nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

    # Relationships
    batch = relationship("Batch", back_populates="transfers")
    sender = relationship("User", foreign_keys=[sender_id])
    receiver = relationship("User", foreign_keys=[receiver_id])
