from sqlalchemy.orm import Session
from ..models import User
from ..schemas import UserCreate
from .password import hash_password, verify_password
from .jwt_handler import create_access_token
from typing import Optional, Dict, Any

# Supported Roles
ROLES = ["Admin", "Manufacturer", "Distributor", "Pharmacy", "Hospital"]

def authenticate_user(db: Session, username_or_email: str, password_plain: str) -> Optional[User]:
    # Query by username or email
    user = db.query(User).filter(
        (User.username == username_or_email) | (User.email == username_or_email)
    ).first()
    
    if not user:
        return None
    if not verify_password(password_plain, user.hashed_password):
        return None
    return user

def register_new_user(db: Session, user_in: UserCreate) -> Optional[User]:
    # Check if exists
    existing = db.query(User).filter(
        (User.username == user_in.username) | (User.email == user_in.email)
    ).first()
    if existing:
        return None
    
    hashed = hash_password(user_in.password)
    db_user = User(
        username=user_in.username,
        email=user_in.email,
        hashed_password=hashed,
        role=user_in.role,
        is_active=user_in.is_active if user_in.is_active is not None else True
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user
