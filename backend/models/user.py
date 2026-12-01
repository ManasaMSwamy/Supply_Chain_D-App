import uuid
import datetime
from sqlalchemy import Column, String, Boolean, DateTime, Text
from sqlalchemy.orm import relationship
from ..database.database import Base

class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()), index=True)
    username = Column(String(100), unique=True, index=True, nullable=False)
    email = Column(String(100), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    role = Column(String(50), nullable=False)  # Admin, Manufacturer, Distributor, Pharmacy, Hospital
    is_active = Column(Boolean, default=True)

    # F1: Approval lifecycle — Pending | Approved | Rejected | Suspended
    approval_status = Column(String(20), nullable=False, default="Approved")
    approved_by = Column(String(36), nullable=True)       # user.id of the Admin who approved/rejected
    approved_at = Column(DateTime, nullable=True)
    rejection_reason = Column(Text, nullable=True)
    created_by_id = Column(String(36), nullable=True)     # FK to parent user (Manufacturer→Distributor, Distributor→Pharmacy)

    # F1: Organisation / registration profile fields
    organization_name = Column(String(255), nullable=True)
    license_number = Column(String(100), nullable=True)
    regulatory_number = Column(String(100), nullable=True)
    contact_person = Column(String(255), nullable=True)
    phone = Column(String(50), nullable=True)
    address = Column(Text, nullable=True)
    city = Column(String(100), nullable=True)
    state = Column(String(100), nullable=True)
    country = Column(String(100), nullable=True)
    postal_code = Column(String(20), nullable=True)
    compliance_doc_data = Column(Text, nullable=True)     # base64 compliance document
    profile_photo = Column(String(255), nullable=True)    # IPFS CID/reference, never a filesystem path
    profile_description = Column(Text, nullable=True)
    designation = Column(String(150), nullable=True)
    operating_region = Column(String(255), nullable=True)
    department = Column(String(255), nullable=True)

    # Stage 2: verified self-custody wallet binding. The address is only ever
    # written after a successful cryptographic ownership proof (see
    # routes/wallet.py); it is never trusted from the client directly.
    blockchain_address = Column(String(42), nullable=True, index=True)
    blockchain_address_verified_at = Column(DateTime, nullable=True)

    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

    # Relationships
    manufactured_batches = relationship("Batch", back_populates="manufacturer", foreign_keys="Batch.manufacturer_id")
    owned_batches = relationship("Batch", back_populates="current_owner", foreign_keys="Batch.current_owner_id")
    audit_logs = relationship("AuditLog", back_populates="user")
    sent_suggestions = relationship("RedistributionSuggestion", back_populates="source_owner", foreign_keys="RedistributionSuggestion.source_owner_id")
    received_suggestions = relationship("RedistributionSuggestion", back_populates="target_owner", foreign_keys="RedistributionSuggestion.target_owner_id")
    requested_redistributions = relationship("RedistributionRequest", back_populates="requesting_hospital", foreign_keys="RedistributionRequest.requesting_hospital_id")
    received_redistributions = relationship("RedistributionRequest", back_populates="target_hospital", foreign_keys="RedistributionRequest.target_hospital_id")
    iot_devices = relationship("IoTDevice", back_populates="manufacturer", foreign_keys="IoTDevice.manufacturer_id")
