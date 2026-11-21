from sqlalchemy.orm import Session
from fastapi import HTTPException, status
from ..auth.auth import authenticate_user, register_new_user, ROLES
from ..auth.jwt_handler import create_access_token
from ..schemas.schemas import UserCreate
from datetime import timedelta

class AuthController:
    @staticmethod
    def login(db: Session, username_or_email: str, password_plain: str):
        user = authenticate_user(db, username_or_email, password_plain)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect username/email or password",
                headers={"WWW-Authenticate": "Bearer"},
            )
        
        # Create token
        access_token_expires = timedelta(minutes=60)
        access_token = create_access_token(
            data={"sub": user.username, "role": user.role},
            expires_delta=access_token_expires
        )
        return {
            "access_token": access_token,
            "token_type": "bearer",
            "user": {
                "id": user.id,
                "username": user.username,
                "email": user.email,
                "role": user.role
            }
        }

    @staticmethod
    def register(db: Session, user_in: UserCreate):
        if user_in.role not in ROLES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid role. Supported roles: {', '.join(ROLES)}"
            )
        
        user = register_new_user(db, user_in)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Username or email already registered"
            )
        return user
