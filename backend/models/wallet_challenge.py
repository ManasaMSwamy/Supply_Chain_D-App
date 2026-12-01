"""Database model for Stage 2 wallet-ownership challenges.

A challenge is a single-use, short-lived (<= 5 minutes) message that a user must
sign with the private key of the wallet they want to bind. The nonce is 256 bits
of cryptographically secure randomness and is bound to the user id, wallet
address, and Sepolia chain id.

The schema is additive and does not touch existing tables. A migration script is
provided separately and is NOT executed by application startup.
"""

import datetime
import uuid

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)

from ..database.database import Base


class WalletVerificationChallenge(Base):
    __tablename__ = "wallet_verification_challenge"
    __table_args__ = (
        UniqueConstraint("nonce", name="uq_wallet_challenge_nonce"),
        Index("ix_wallet_challenge_user_address", "user_id", "address"),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False, index=True)
    address = Column(String(42), nullable=False)
    chain_id = Column(Integer, nullable=False)
    nonce = Column(String(64), nullable=False)
    message = Column(Text, nullable=False)
    issued_at = Column(DateTime, nullable=False, default=datetime.datetime.utcnow)
    expires_at = Column(DateTime, nullable=False)
    consumed = Column(Boolean, nullable=False, default=False)
    consumed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.datetime.utcnow)