import re
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional

from ..database import get_db
from ..schemas import UserCreate, UserResponse
from ..auth.auth import authenticate_user, ROLES
from ..auth.password import hash_password, verify_password
from ..auth.jwt_handler import create_access_token
from ..auth.dependencies import get_current_user
from ..models import User

router = APIRouter(prefix="/auth", tags=["Authentication"])

# Roles allowed for public self-registration
# Admin is intentionally NOT included — Admin accounts can only be provisioned by an existing Admin.
PUBLIC_REGISTRATION_ROLES = ["Manufacturer", "Distributor", "Pharmacy", "Hospital"]

_PASSWORD_RE = re.compile(r'^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[^a-zA-Z0-9]).{8,}$')

def _validate_password_strength(password: str) -> None:
    if not _PASSWORD_RE.match(password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Password must be at least 8 characters and include "
                "an uppercase letter, a lowercase letter, a number, "
                "and a special character."
            )
        )

class LoginRequest(BaseModel):
    username: str
    password: str

class RegisterSuccessResponse(BaseModel):
    success: bool
    message: str

@router.post("/register", response_model=RegisterSuccessResponse, status_code=status.HTTP_201_CREATED)
def register(user_in: UserCreate, db: Session = Depends(get_db)):
    print("[Register API] Request received: username='%s', email='%s', role='%s'" % (user_in.username, user_in.email, user_in.role), flush=True)

    # F2: Block roles not allowed for public registration
    if user_in.role not in PUBLIC_REGISTRATION_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Public registration is available for Manufacturer, Distributor, Pharmacy, and Hospital accounts. Admin accounts cannot self-register."
        )

    if not user_in.username.strip() or not user_in.email.strip() or not user_in.password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username, email, and password must not be empty"
        )

    # F2: Strong password validation (backend-enforced)
    _validate_password_strength(user_in.password)

    # Duplicate check
    try:
        if db.query(User).filter(User.username == user_in.username).first():
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username already exists")
        if db.query(User).filter(User.email == user_in.email).first():
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already exists")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                            detail=f"Database error during duplicate check: {str(e)}")

    try:
        hashed = hash_password(user_in.password)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                            detail=f"Password hashing failed: {str(e)}")

    try:
        db_user = User(
            username=user_in.username.strip(),
            email=user_in.email.strip(),
            hashed_password=hashed,
            role=user_in.role,
            is_active=True,
            # F2: Always Pending — never trust client-submitted approval_status
            approval_status="Pending",
            # F2: Organisation profile fields
            organization_name=user_in.organization_name,
            license_number=user_in.license_number,
            regulatory_number=user_in.regulatory_number,
            contact_person=user_in.contact_person,
            phone=user_in.phone,
            address=user_in.address,
            city=user_in.city,
            state=user_in.state,
            country=user_in.country,
            postal_code=user_in.postal_code,
            compliance_doc_data=user_in.compliance_doc_data,
        )
        db.add(db_user)
        db.commit()
        db.refresh(db_user)
        print("[Register API] User created (Pending): id=%s" % db_user.id, flush=True)
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                            detail=f"Database insert failed: {str(e)}")

    return {
        "success": True,
        "message": "Registration submitted successfully. Your account is awaiting Admin approval."
    }

@router.post("/token")
def token(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.query(User).filter(
        (User.username == form_data.username) | (User.email == form_data.username)
    ).first()
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    # F1: block non-Approved non-Admin users from obtaining a token
    if user.role != "Admin":
        approval = getattr(user, "approval_status", "Approved")
        if approval == "Pending":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                                detail="Your registration is awaiting Admin approval.")
        elif approval == "Rejected":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                                detail="Your registration was rejected by the administrator.")
        elif approval == "Suspended":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                                detail="Your account has been suspended.")
    access_token = create_access_token(data={"sub": user.username})
    return {"access_token": access_token, "token_type": "bearer"}

@router.post("/login")
def login(login_data: LoginRequest, db: Session = Depends(get_db)):
    # 400 Invalid input check
    if not login_data.username.strip() or not login_data.password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username and password are required"
        )

    user = db.query(User).filter(
        (User.username == login_data.username) | (User.email == login_data.username)
    ).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )

    if not verify_password(login_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # F1: block non-Approved non-Admin users from obtaining a token via /login
    if user.role != "Admin":
        approval = getattr(user, "approval_status", "Approved")
        if approval == "Pending":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                                detail="Your registration is awaiting Admin approval.")
        elif approval == "Rejected":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                                detail="Your registration was rejected by the administrator.")
        elif approval == "Suspended":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                                detail="Your account has been suspended.")

    # Generate access token
    access_token = create_access_token(data={"sub": user.username})
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "role": user.role,
            "is_active": user.is_active,
            "approval_status": getattr(user, "approval_status", "Approved"),
            "created_at": user.created_at
        }
    }

@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user


