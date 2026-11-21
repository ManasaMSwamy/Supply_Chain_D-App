from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Response
from sqlalchemy.orm import Session
from typing import List, Optional
import uuid
from io import BytesIO
from PIL import Image, UnidentifiedImageError

from ..database import get_db
from ..models import User
from ..schemas import UserCreate, UserUpdate, UserResponse
from ..schemas.schemas import UserProfileUpdate, UserProfileResponse
from ..ipfs import get_file, upload_report
from ..auth.dependencies import get_current_user, RoleChecker
from ..auth.password import hash_password
from ..auth.auth import ROLES

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("/me/profile", response_model=UserProfileResponse)
def get_my_profile(current_user: User = Depends(get_current_user)):
    return current_user


@router.put("/me/profile", response_model=UserProfileResponse)
def update_my_profile(profile_in: UserProfileUpdate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    data = profile_in.model_dump(exclude_unset=True)
    if "email" in data and data["email"] != current_user.email:
        duplicate = db.query(User).filter(User.email == data["email"], User.id != current_user.id).first()
        if duplicate:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
    for field, value in data.items():
        setattr(current_user, field, value)
    db.commit()
    db.refresh(current_user)
    return current_user


@router.post("/me/profile-photo", response_model=UserProfileResponse)
async def upload_my_profile_photo(photo: UploadFile = File(...), db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    allowed = {"image/jpeg", "image/png", "image/webp"}
    if photo.content_type not in allowed:
        raise HTTPException(status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail="Only JPEG, PNG, and WebP images are allowed")
    content = await photo.read()
    if not content or len(content) > 2 * 1024 * 1024:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="Profile photo must be between 1 byte and 2 MB")
    # Do not rely on the browser-supplied MIME type alone.  Decoding and
    # verifying the image prevents executable/non-image payloads being pinned.
    try:
        with Image.open(BytesIO(content)) as image:
            image.verify()
            if image.format not in {"JPEG", "PNG", "WEBP"}:
                raise ValueError("unsupported image format")
    except (UnidentifiedImageError, OSError, ValueError):
        raise HTTPException(status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail="Profile photo content must be a valid JPEG, PNG, or WebP image")
    # Store only a CID/reference; upload_report uses the project's existing IPFS backend/fallback.
    current_user.profile_photo = upload_report(content, photo.filename or "profile-photo")
    db.commit()
    db.refresh(current_user)
    return current_user


@router.get("/profile-photo/{cid:path}")
def get_profile_photo(cid: str):
    """Serve a profile image through the configured IPFS service/gateway."""
    try:
        content = get_file(cid)
        with Image.open(BytesIO(content)) as image:
            media_type = {
                "JPEG": "image/jpeg",
                "PNG": "image/png",
                "WEBP": "image/webp",
            }.get(image.format)
    except FileNotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Profile photo was not found in IPFS")
    except (UnidentifiedImageError, OSError):
        raise HTTPException(status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail="Profile photo is not a supported image")

    if not media_type:
        raise HTTPException(status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail="Profile photo is not a supported image")
    return Response(content=content, media_type=media_type, headers={"Cache-Control": "public, max-age=3600"})

@router.get("", response_model=List[UserResponse])
def get_users(db: Session = Depends(get_db), current_user: User = Depends(RoleChecker(["Admin"]))):
    """
    Get all users.
    Admin-only user-management listing. Individual users use /me/profile.
    """
    users = db.query(User).all()
    return users

@router.get("/hospitals", response_model=List[UserResponse])
def get_hospitals(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """
    Get active approved hospital users.
    Accessible by any authenticated user for redistribution targeting.
    """
    users = db.query(User).filter(
        User.role == "Hospital",
        User.is_active == True,
        User.approval_status == "Approved"
    ).all()
    return users

@router.get("/{id}", response_model=UserResponse)
def get_user_by_id(id: str, db: Session = Depends(get_db), current_user: User = Depends(RoleChecker(["Admin"]))):
    """
    Get user by ID.
    Admin-only user-management detail. Individual users use /me/profile.
    """
    user = db.query(User).filter(User.id == id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    return user

@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_user(
    user_in: UserCreate, 
    db: Session = Depends(get_db), 
    admin_user: User = Depends(RoleChecker(["Admin"]))
):
    """
    Create a new user.
    Only accessible by Admin.
    """
    # Validate role
    if user_in.role not in ROLES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid role: {user_in.role}. Supported roles: {', '.join(ROLES)}"
        )
    
    # Check if username or email is already taken
    existing_username = db.query(User).filter(User.username == user_in.username).first()
    if existing_username:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username already registered"
        )
    
    existing_email = db.query(User).filter(User.email == user_in.email).first()
    if existing_email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    # Create user
    hashed = hash_password(user_in.password)
    db_user = User(
        id=str(uuid.uuid4()),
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

@router.put("/{id}", response_model=UserResponse)
def update_user(
    id: str,
    user_in: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Update a user.
    Only Admin can update other users or change roles.
    A user can update their own profile, but cannot change their own role.
    """
    db_user = db.query(User).filter(User.id == id).first()
    if not db_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Permission check: Only Admin can update other users
    is_admin = current_user.role == "Admin"
    if not is_admin and current_user.id != db_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to update this user"
        )
    
    # If role is being changed, verify that current user is an Admin
    if user_in.role is not None and user_in.role != db_user.role:
        if not is_admin:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only Admin can change roles"
            )
        if user_in.role not in ROLES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid role: {user_in.role}. Supported roles: {', '.join(ROLES)}"
            )
    
    # Validate username uniqueness if it is changing
    if user_in.username is not None and user_in.username != db_user.username:
        existing_username = db.query(User).filter(User.username == user_in.username).first()
        if existing_username:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Username already registered"
            )
        db_user.username = user_in.username

    # Validate email uniqueness if it is changing
    if user_in.email is not None and user_in.email != db_user.email:
        existing_email = db.query(User).filter(User.email == user_in.email).first()
        if existing_email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already registered"
            )
        db_user.email = user_in.email

    # Update password if provided
    if user_in.password is not None:
        db_user.hashed_password = hash_password(user_in.password)

    # Update is_active if provided
    if user_in.is_active is not None:
        db_user.is_active = user_in.is_active

    # Update role if provided
    if user_in.role is not None:
        db_user.role = user_in.role

    db.commit()
    db.refresh(db_user)
    return db_user

@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(
    id: str,
    db: Session = Depends(get_db),
    admin_user: User = Depends(RoleChecker(["Admin"]))
):
    """
    Delete a user.
    Only accessible by Admin.
    """
    db_user = db.query(User).filter(User.id == id).first()
    if not db_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    db.delete(db_user)
    db.commit()
    return
