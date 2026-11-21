from sqlalchemy.orm import Session
from .database import engine, Base
# Import all models to register them on the Base metadata
from ..models import (
    User,
    Medicine,
    Batch,
    Telemetry,
    Alert,
    AuditLog,
    BlockchainTransaction,
    RedistributionSuggestion,
    DoseUsage,
    BatchTransfer,
)

def init_db() -> None:
    """
    Initializes the database by creating all tables.
    Uses SQLAlchemy's metadata to auto-create tables if they do not exist.
    No manual SQL table creation is performed.
    """
    Base.metadata.create_all(bind=engine)
