from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from typing import List, Optional
from ..database import get_db
from ..models import User
from .jwt_handler import decode_access_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/token")
oauth2_scheme_optional = OAuth2PasswordBearer(tokenUrl="/api/auth/token", auto_error=False)

# ---------------------------------------------------------------------------
# Approval status messages (F1)
# ---------------------------------------------------------------------------
_APPROVAL_ERRORS = {
    "Pending": "Your registration is awaiting Admin approval.",
    "Rejected": "Your registration was rejected by the administrator.",
    "Suspended": "Your account has been suspended.",
}


def _check_approval_status(user: User) -> None:
    """
    Raise HTTP 403 for any non-Admin user whose approval_status is not 'Approved'.
    Admin accounts bypass this check entirely.
    """
    if user.role == "Admin":
        return
    approval = getattr(user, "approval_status", "Approved")
    if approval != "Approved":
        msg = _APPROVAL_ERRORS.get(approval, "Your account is not active.")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=msg,
        )


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    payload = decode_access_token(token)
    if payload is None:
        raise credentials_exception
    username: str = payload.get("sub")
    if username is None:
        raise credentials_exception

    user = db.query(User).filter(User.username == username).first()
    if user is None:
        raise credentials_exception

    # F1: block Pending / Rejected / Suspended users from all protected endpoints
    _check_approval_status(user)

    return user


def get_optional_current_user(
    token: Optional[str] = Depends(oauth2_scheme_optional),
    db: Session = Depends(get_db),
) -> Optional[User]:
    if not token:
        return None

    payload = decode_access_token(token)
    if payload is None:
        return None

    username: str = payload.get("sub")
    if username is None:
        return None

    user = db.query(User).filter(User.username == username).first()
    if user is None:
        return None

    _check_approval_status(user)
    return user


class RoleChecker:
    def __init__(self, allowed_roles: List[str]):
        self.allowed_roles = allowed_roles

    def __call__(self, current_user: User = Depends(get_current_user)) -> User:
        # get_current_user already enforces approval status, so only role check needed here
        if current_user.role not in self.allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"Operation not permitted for role: {current_user.role}. "
                    f"Allowed roles: {', '.join(self.allowed_roles)}"
                ),
            )
        return current_user
