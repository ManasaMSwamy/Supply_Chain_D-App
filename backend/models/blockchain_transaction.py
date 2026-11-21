import uuid
import datetime
from sqlalchemy import Column, String, Integer, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from ..database.database import Base

class BlockchainTransaction(Base):
    __tablename__ = "blockchain_transactions"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()), index=True)
    batch_id = Column(String(36), ForeignKey("batches.id"), nullable=True)
    tx_hash = Column(String(255), unique=True, index=True, nullable=False)
    from_address = Column(String(255), nullable=False)
    to_address = Column(String(255), nullable=True)
    action = Column(String(100), nullable=False)  # Mint, Transfer, RecordTelemetry, AlertGenerated
    block_number = Column(Integer, nullable=True)
    block_hash = Column(String(255), nullable=True)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

    # Relationships
    batch = relationship("Batch", back_populates="blockchain_transactions")
