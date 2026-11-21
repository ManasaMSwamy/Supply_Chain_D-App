import uuid
import datetime
from sqlalchemy import Column, String, Integer, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from ..database.database import Base

class Batch(Base):
    __tablename__ = "batches"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()), index=True)
    batch_number = Column(String(100), unique=True, index=True, nullable=False)
    medicine_id = Column(String(36), ForeignKey("medicines.id"), nullable=False)
    manufacturer_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    current_owner_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    quantity = Column(Integer, nullable=False)
    manufacture_date = Column(DateTime, nullable=False)
    expiry_date = Column(DateTime, nullable=False)
    status = Column(String(50), default="Created")  # Created, InTransit, Delivered, Recalled, Redistributed
    qr_code_hash = Column(String(255), nullable=True)
    ipfs_hash = Column(String(255), nullable=True)
    smart_contract_address = Column(String(255), nullable=True)
    blockchain_tx_hash = Column(String(255), nullable=True)
    blockchain_registration_status = Column(String(20), nullable=True)
    # Redistribution lineage (child lots point to original/parent batch)
    parent_batch_id = Column(String(36), ForeignKey("batches.id"), nullable=True, index=True)
    ai_decision_status = Column(String(50), nullable=True)
    ai_decision_priority = Column(String(20), nullable=True)
    ai_recommendation_msg = Column(String(500), nullable=True)
    ai_last_analyzed = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

    # Relationships
    medicine = relationship("Medicine", back_populates="batches")
    manufacturer = relationship("User", back_populates="manufactured_batches", foreign_keys=[manufacturer_id])
    current_owner = relationship("User", back_populates="owned_batches", foreign_keys=[current_owner_id])
    telemetries = relationship("Telemetry", back_populates="batch", cascade="all, delete-orphan")
    alerts = relationship("Alert", back_populates="batch", cascade="all, delete-orphan")
    blockchain_transactions = relationship("BlockchainTransaction", back_populates="batch", cascade="all, delete-orphan")
    redistribution_suggestions = relationship("RedistributionSuggestion", back_populates="batch", cascade="all, delete-orphan")
    redistribution_requests = relationship("RedistributionRequest", back_populates="batch", cascade="all, delete-orphan")
    iot_devices = relationship("IoTDevice", back_populates="batch")
    transfers = relationship("BatchTransfer", back_populates="batch", cascade="all, delete-orphan")
