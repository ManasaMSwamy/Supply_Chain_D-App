import uuid
import datetime
from sqlalchemy import Column, String, Integer, Text, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from ..database.database import Base


class DoseUsage(Base):
    __tablename__ = "dose_usages"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()), index=True)
    batch_id = Column(String(36), ForeignKey("batches.id"), nullable=False)
    hospital_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    patient_id = Column(String(255), nullable=False)
    amount_used = Column(Integer, nullable=False)
    purpose = Column(Text, nullable=True)
    recorded_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

    batch = relationship("Batch")
    hospital = relationship("User", foreign_keys=[hospital_id])
