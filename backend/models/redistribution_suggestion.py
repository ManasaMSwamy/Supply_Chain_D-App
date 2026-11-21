import uuid
import datetime
from sqlalchemy import Column, String, Integer, Float, Text, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from ..database.database import Base

class RedistributionSuggestion(Base):
    __tablename__ = "redistribution_suggestions"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()), index=True)
    batch_id = Column(String(36), ForeignKey("batches.id"), nullable=False)
    source_owner_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    target_owner_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    suggested_quantity = Column(Integer, nullable=False)
    reason = Column(Text, nullable=True)
    ai_confidence_score = Column(Float, nullable=False)
    status = Column(String(50), default="Pending")  # Pending, Accepted, Rejected, Completed
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

    # Relationships
    batch = relationship("Batch", back_populates="redistribution_suggestions")
    source_owner = relationship("User", back_populates="sent_suggestions", foreign_keys=[source_owner_id])
    target_owner = relationship("User", back_populates="received_suggestions", foreign_keys=[target_owner_id])
