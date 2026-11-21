import uuid
import datetime
from sqlalchemy import Column, String, Text, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from ..database.database import Base

class Alert(Base):
    __tablename__ = "alerts"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()), index=True)
    batch_id = Column(String(36), ForeignKey("batches.id"), nullable=False)
    telemetry_id = Column(String(36), ForeignKey("telemetries.id"), nullable=True)
    type = Column(String(50), nullable=False)  # TemperatureBreach, HumidityBreach, RouteDeviation
    severity = Column(String(50), nullable=False)  # Low, Medium, High, Critical
    message = Column(Text, nullable=False)
    status = Column(String(50), default="Active")  # Active, Resolved, Ignored
    timestamp = Column(DateTime, default=datetime.datetime.utcnow)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

    # Relationships
    batch = relationship("Batch", back_populates="alerts")
    telemetry = relationship("Telemetry", back_populates="alerts")
