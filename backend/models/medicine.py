import uuid
import datetime
from sqlalchemy import Column, String, Float, Text, DateTime, ForeignKey
from sqlalchemy.dialects.mysql import LONGTEXT
from sqlalchemy.orm import relationship
from ..database.database import Base

class Medicine(Base):
    __tablename__ = "medicines"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()), index=True)
    name = Column(String(255), nullable=False)
    code = Column(String(100), unique=True, index=True, nullable=False)  # SKU or National Drug Code
    description = Column(Text, nullable=True)
    min_temp = Column(Float, nullable=False)  # Celsius
    max_temp = Column(Float, nullable=False)  # Celsius
    min_humidity = Column(Float, nullable=False)  # percentage
    max_humidity = Column(Float, nullable=False)  # percentage
    qr_code_value = Column(String(255), unique=True, index=True, nullable=True)
    manufacturer_id = Column(String(36), ForeignKey("users.id"), nullable=True)

    # Existing improved fields
    generic_name = Column(String(255), nullable=True)
    brand_name = Column(String(255), nullable=True)
    manufacturer_name = Column(String(255), nullable=True)
    license_number = Column(String(100), nullable=True)
    dosage_form = Column(String(100), nullable=True)
    strength = Column(String(100), nullable=True)
    shelf_life = Column(String(100), nullable=True)
    image_data = Column(LONGTEXT().with_variant(Text, "sqlite"), nullable=True)  # LONGTEXT on MySQL, Text on SQLite

    # F4: Composition / active ingredients (separate from description)
    composition = Column(LONGTEXT().with_variant(Text, "sqlite"), nullable=True)

    # F1: Medicine approval lifecycle — Draft | Pending | Approved | Rejected
    approval_status = Column(String(20), nullable=False, default="Approved")
    submitted_at = Column(DateTime, nullable=True)
    approved_by = Column(String(36), nullable=True)   # user.id of Admin who approved/rejected
    approved_at = Column(DateTime, nullable=True)
    rejection_reason = Column(Text, nullable=True)

    # F1: Additional evidence images
    packaging_image = Column(LONGTEXT().with_variant(Text, "sqlite"), nullable=True)
    license_image = Column(LONGTEXT().with_variant(Text, "sqlite"), nullable=True)

    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

    # Relationships
    batches = relationship("Batch", back_populates="medicine")
    manufacturer = relationship("User", foreign_keys=[manufacturer_id])

