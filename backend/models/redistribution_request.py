import uuid
import datetime
from sqlalchemy import Column, String, Integer, Text, DateTime, ForeignKey, Enum
from sqlalchemy.orm import relationship
from ..database.database import Base
import enum

class RedistributionStatus(str, enum.Enum):
    REQUESTED = "REQUESTED"
    PENDING = "PENDING"
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"
    DISPATCHED = "DISPATCHED"
    RECEIVED = "RECEIVED"
    CANCELLED = "CANCELLED"

class RedistributionRequest(Base):
    __tablename__ = "redistribution_requests"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()), index=True)
    batch_id = Column(String(36), ForeignKey("batches.id"), nullable=False)
    requesting_hospital_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    target_hospital_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    requested_quantity = Column(Integer, nullable=False)
    reason = Column(Text, nullable=True)
    status = Column(String(50), default="REQUESTED", nullable=False)
    dispatched_at = Column(DateTime, nullable=True)
    received_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

    # Relationships
    batch = relationship("Batch", back_populates="redistribution_requests")
    requesting_hospital = relationship("User", back_populates="requested_redistributions", foreign_keys=[requesting_hospital_id])
    target_hospital = relationship("User", back_populates="received_redistributions", foreign_keys=[target_hospital_id])
