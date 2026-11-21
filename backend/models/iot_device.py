import uuid
import datetime
from sqlalchemy import Column, String, Float, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from ..database.database import Base


class IoTDevice(Base):
    __tablename__ = "iot_devices"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()), index=True)
    device_id = Column(String(100), unique=True, index=True, nullable=False)
    device_name = Column(String(255), nullable=False)
    device_type = Column(String(50), nullable=False, default="DHT11")
    sensor_type = Column(String(50), nullable=True)
    batch_id = Column(String(36), ForeignKey("batches.id", ondelete="SET NULL"), nullable=True)
    manufacturer_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    facility_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    status = Column(String(50), nullable=False, default="Active")
    location = Column(String(255), nullable=True)
    last_seen = Column(DateTime, nullable=True)
    last_temperature = Column(Float, nullable=True)
    last_humidity = Column(Float, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

    # Relationships
    batch = relationship("Batch", back_populates="iot_devices")
    manufacturer = relationship("User", foreign_keys=[manufacturer_id], back_populates="iot_devices")
    facility = relationship("User", foreign_keys=[facility_id])
