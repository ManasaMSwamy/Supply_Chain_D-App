"""
F3 — Admin Registration Approval Center
========================================
All endpoints require JWT + role == "Admin".
Non-admin → 403. Unauthenticated → 401.
"""
import datetime
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Optional
from pydantic import BaseModel

from ..database import get_db
from ..models import User, Medicine
from ..schemas import MedicineAdminResponse, MedicineRejectRequest
from ..auth.dependencies import RoleChecker

router = APIRouter(prefix="/admin", tags=["Admin Registration Approval"])

_admin_only = RoleChecker(["Admin"])


# ---------------------------------------------------------------------------
# Response schema — never exposes hashed_password or compliance_doc_data
# ---------------------------------------------------------------------------
class RegistrationRecord(BaseModel):
    id: str
    username: str
    email: str
    role: str
    organization_name: Optional[str] = None
    license_number: Optional[str] = None
    regulatory_number: Optional[str] = None
    contact_person: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    country: Optional[str] = None
    postal_code: Optional[str] = None
    approval_status: str
    is_active: bool
    approved_by: Optional[str] = None
    approved_at: Optional[datetime.datetime] = None
    rejection_reason: Optional[str] = None
    created_at: datetime.datetime
    has_compliance_doc: bool

    class Config:
        from_attributes = True


class RejectRequest(BaseModel):
    rejection_reason: str


class SuspendRequest(BaseModel):
    reason: Optional[str] = None


# ---------------------------------------------------------------------------
# GET /api/admin/registrations?status=Pending|Approved|Rejected|Suspended|All
# ---------------------------------------------------------------------------
@router.get("/registrations", response_model=List[RegistrationRecord])
def list_registrations(
    approval_status: Optional[str] = None,
    db: Session = Depends(get_db),
    admin: User = Depends(_admin_only),
):
    """List Manufacturer/Distributor/Pharmacy/Hospital registrations. Admin only."""
    q = db.query(User).filter(User.role.in_(_APPROVABLE_ROLES))
    if approval_status and approval_status.lower() != "all":
        q = q.filter(User.approval_status == approval_status)
    users = q.order_by(User.created_at.desc()).all()
    return [_to_record(u) for u in users]


# ---------------------------------------------------------------------------
# GET /api/admin/registrations/{id}
# ---------------------------------------------------------------------------
@router.get("/registrations/{user_id}", response_model=RegistrationRecord)
def get_registration(
    user_id: str,
    db: Session = Depends(get_db),
    admin: User = Depends(_admin_only),
):
    """Get full registration detail. Admin only."""
    u = _get_or_404(db, user_id)
    return _to_record(u)


# ---------------------------------------------------------------------------
# GET /api/admin/registrations/{id}/document
# Returns the compliance document as a data-URI string (Admin only).
# ---------------------------------------------------------------------------
@router.get("/registrations/{user_id}/document")
def get_compliance_document(
    user_id: str,
    db: Session = Depends(get_db),
    admin: User = Depends(_admin_only),
):
    """Return compliance document data URI. Admin only."""
    u = _get_or_404(db, user_id)
    if not u.compliance_doc_data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,
                            detail="No compliance document uploaded for this registration.")
    return {"compliance_doc_data": u.compliance_doc_data}


# ---------------------------------------------------------------------------
# POST /api/admin/registrations/{id}/approve
# ---------------------------------------------------------------------------
@router.post("/registrations/{user_id}/approve", response_model=RegistrationRecord)
def approve_registration(
    user_id: str,
    db: Session = Depends(get_db),
    admin: User = Depends(_admin_only),
):
    """Approve a Pending registration. Admin only."""
    u = _get_or_404(db, user_id)
    _require_pending(u, "approve")
    u.approval_status = "Approved"
    u.is_active = True
    u.approved_by = admin.id
    u.approved_at = datetime.datetime.utcnow()
    u.rejection_reason = None
    db.commit()
    db.refresh(u)
    return _to_record(u)


# ---------------------------------------------------------------------------
# POST /api/admin/registrations/{id}/reject
# ---------------------------------------------------------------------------
@router.post("/registrations/{user_id}/reject", response_model=RegistrationRecord)
def reject_registration(
    user_id: str,
    body: RejectRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(_admin_only),
):
    """Reject a registration with a mandatory reason. Admin only."""
    if not body.rejection_reason.strip():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail="A rejection reason is required.")
    u = _get_or_404(db, user_id)
    _require_pending(u, "reject")
    u.approval_status = "Rejected"
    u.is_active = False
    u.rejection_reason = body.rejection_reason.strip()
    u.approved_by = admin.id
    u.approved_at = datetime.datetime.utcnow()
    db.commit()
    db.refresh(u)
    return _to_record(u)


# ---------------------------------------------------------------------------
# POST /api/admin/registrations/{id}/suspend
# ---------------------------------------------------------------------------
@router.post("/registrations/{user_id}/suspend", response_model=RegistrationRecord)
def suspend_account(
    user_id: str,
    body: SuspendRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(_admin_only),
):
    """Suspend an Approved account. Admin only."""
    u = _get_or_404(db, user_id)
    _require_approved(u, "suspend")
    u.approval_status = "Suspended"
    u.is_active = False
    if body.reason:
        u.rejection_reason = body.reason.strip()
    db.commit()
    db.refresh(u)
    return _to_record(u)


# ---------------------------------------------------------------------------
# GET /api/admin/summary  — registration counts for dashboard
# ---------------------------------------------------------------------------
@router.get("/summary")
def admin_registration_summary(
    db: Session = Depends(get_db),
    admin: User = Depends(_admin_only),
):
    """Return registration counts by status. Admin only."""
    base = db.query(User).filter(User.role.in_(_APPROVABLE_ROLES))
    return {
        "pending": base.filter(User.approval_status == "Pending").count(),
        "approved_manufacturers": db.query(User).filter(
            User.role == "Manufacturer", User.approval_status == "Approved").count(),
        "approved_distributors": db.query(User).filter(
            User.role == "Distributor", User.approval_status == "Approved").count(),
        "approved_pharmacies": db.query(User).filter(
            User.role == "Pharmacy", User.approval_status == "Approved").count(),
        "approved_hospitals": db.query(User).filter(
            User.role == "Hospital", User.approval_status == "Approved").count(),
        "rejected": base.filter(User.approval_status == "Rejected").count(),
        "suspended": base.filter(User.approval_status == "Suspended").count(),
    }


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
_APPROVABLE_ROLES = ("Manufacturer", "Distributor", "Pharmacy", "Hospital")


def _get_or_404(db: Session, user_id: str) -> User:
    u = db.query(User).filter(User.id == user_id).first()
    if not u:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    if u.role not in _APPROVABLE_ROLES:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Registration not found.",
        )
    return u


def _require_pending(u: User, action: str) -> None:
    if u.approval_status == "Pending":
        return
    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail=f"Cannot {action}: registration is already {u.approval_status}.",
    )


def _require_approved(u: User, action: str) -> None:
    if u.approval_status == "Approved":
        return
    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail=f"Cannot {action}: account is {u.approval_status}, not Approved.",
    )


def _to_record(u: User) -> RegistrationRecord:
    return RegistrationRecord(
        id=u.id,
        username=u.username,
        email=u.email,
        role=u.role,
        organization_name=u.organization_name,
        license_number=u.license_number,
        regulatory_number=u.regulatory_number,
        contact_person=u.contact_person,
        phone=u.phone,
        address=u.address,
        city=u.city,
        state=u.state,
        country=u.country,
        postal_code=u.postal_code,
        approval_status=u.approval_status,
        is_active=u.is_active,
        approved_by=u.approved_by,
        approved_at=u.approved_at,
        rejection_reason=u.rejection_reason,
        created_at=u.created_at,
        has_compliance_doc=bool(u.compliance_doc_data),
    )


# ===========================================================================
# F4 — Admin Medicine Approval & Manufacturer Compliance Verification
# ===========================================================================
# All endpoints require JWT + role == "Admin".
# Non-admin → 403. Unauthenticated → 401.


# ---------------------------------------------------------------------------
# GET /api/admin/medicines?approval_status=Pending|Approved|Rejected|All
# ---------------------------------------------------------------------------
@router.get("/medicines", response_model=List[MedicineAdminResponse])
def list_admin_medicines(
    approval_status: Optional[str] = None,
    db: Session = Depends(get_db),
    admin: User = Depends(_admin_only),
):
    """List all medicine submissions with optional status filter. Admin only."""
    q = db.query(Medicine)
    if approval_status and approval_status.lower() != "all":
        q = q.filter(Medicine.approval_status == approval_status)
    medicines = q.order_by(Medicine.created_at.desc()).all()
    return [_to_medicine_record(m, db) for m in medicines]


# ---------------------------------------------------------------------------
# GET /api/admin/medicines-summary  — medicine approval counts for dashboard
# ---------------------------------------------------------------------------
@router.get("/medicines-summary")
def admin_medicine_summary(
    db: Session = Depends(get_db),
    admin: User = Depends(_admin_only),
):
    """Return medicine submission counts by status. Admin only."""
    base = db.query(Medicine)
    return {
        "pending": base.filter(Medicine.approval_status == "Pending").count(),
        "approved": base.filter(Medicine.approval_status == "Approved").count(),
        "rejected": base.filter(Medicine.approval_status == "Rejected").count(),
        "total": base.count(),
    }


# ---------------------------------------------------------------------------
# GET /api/admin/medicines/{id}
# ---------------------------------------------------------------------------
@router.get("/medicines/{medicine_id}", response_model=MedicineAdminResponse)
def get_admin_medicine(
    medicine_id: str,
    db: Session = Depends(get_db),
    admin: User = Depends(_admin_only),
):
    """Get full medicine detail including compliance evidence. Admin only."""
    m = _get_medicine_or_404(db, medicine_id)
    return _to_medicine_record(m, db)


# ---------------------------------------------------------------------------
# GET /api/admin/medicines/{id}/document
# Returns compliance evidence (packaging_image, license_image) as data-URI.
# ---------------------------------------------------------------------------
@router.get("/medicines/{medicine_id}/document")
def get_medicine_document(
    medicine_id: str,
    db: Session = Depends(get_db),
    admin: User = Depends(_admin_only),
):
    """Return medicine compliance evidence data URIs. Admin only."""
    m = _get_medicine_or_404(db, medicine_id)
    return {
        "packaging_image": m.packaging_image,
        "license_image": m.license_image,
        "image_data": m.image_data,
    }


# ---------------------------------------------------------------------------
# POST /api/admin/medicines/{id}/approve
# ---------------------------------------------------------------------------
@router.post("/medicines/{medicine_id}/approve", response_model=MedicineAdminResponse)
def approve_medicine(
    medicine_id: str,
    db: Session = Depends(get_db),
    admin: User = Depends(_admin_only),
):
    """Approve a Pending medicine submission. Admin only."""
    m = _get_medicine_or_404(db, medicine_id)
    _require_medicine_pending(m, "approve")
    m.approval_status = "Approved"
    m.approved_by = admin.id
    m.approved_at = datetime.datetime.utcnow()
    m.rejection_reason = None
    db.commit()
    db.refresh(m)
    return _to_medicine_record(m, db)


# ---------------------------------------------------------------------------
# POST /api/admin/medicines/{id}/reject
# ---------------------------------------------------------------------------
@router.post("/medicines/{medicine_id}/reject", response_model=MedicineAdminResponse)
def reject_medicine(
    medicine_id: str,
    body: MedicineRejectRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(_admin_only),
):
    """Reject a Pending medicine submission with a mandatory reason. Admin only."""
    if not body.rejection_reason.strip():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail="A rejection reason is required.")
    m = _get_medicine_or_404(db, medicine_id)
    _require_medicine_pending(m, "reject")
    m.approval_status = "Rejected"
    m.rejection_reason = body.rejection_reason.strip()
    m.approved_by = admin.id
    m.approved_at = datetime.datetime.utcnow()
    db.commit()
    db.refresh(m)
    return _to_medicine_record(m, db)


# ---------------------------------------------------------------------------
# F4 Helpers
# ---------------------------------------------------------------------------
def _get_medicine_or_404(db: Session, medicine_id: str) -> Medicine:
    m = db.query(Medicine).filter(Medicine.id == medicine_id).first()
    if not m:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Medicine not found.")
    return m


def _require_medicine_pending(m: Medicine, action: str) -> None:
    if m.approval_status == "Pending":
        return
    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail=f"Cannot {action}: medicine is already {m.approval_status}.",
    )


def _to_medicine_record(m: Medicine, db: Session) -> MedicineAdminResponse:
    """Build a MedicineAdminResponse with manufacturer organization name."""
    org = None
    if m.manufacturer_id:
        mfr = db.query(User).filter(User.id == m.manufacturer_id).first()
        if mfr:
            org = mfr.organization_name or mfr.username
    return MedicineAdminResponse(
        id=m.id,
        name=m.name,
        code=m.code,
        description=m.description,
        min_temp=m.min_temp,
        max_temp=m.max_temp,
        min_humidity=m.min_humidity,
        max_humidity=m.max_humidity,
        generic_name=m.generic_name,
        brand_name=m.brand_name,
        manufacturer_name=m.manufacturer_name,
        license_number=m.license_number,
        dosage_form=m.dosage_form,
        strength=m.strength,
        shelf_life=m.shelf_life,
        image_data=m.image_data,
        composition=m.composition,
        qr_code_value=m.qr_code_value,
        manufacturer_id=m.manufacturer_id,
        approval_status=m.approval_status,
        submitted_at=m.submitted_at,
        approved_by=m.approved_by,
        approved_at=m.approved_at,
        rejection_reason=m.rejection_reason,
        packaging_image=m.packaging_image,
        license_image=m.license_image,
        manufacturer_org=org,
        created_at=m.created_at,
        updated_at=m.updated_at,
    )
