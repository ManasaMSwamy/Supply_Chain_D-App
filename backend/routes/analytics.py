"""Medicine-wise graphical analytics endpoints."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func
import datetime
from typing import List, Optional, Dict, Any

from ..database import get_db
from ..models import Medicine, Batch, Telemetry, BatchTransfer, DoseUsage, User
from ..auth.dependencies import get_current_user

router = APIRouter(prefix="/analytics", tags=["Analytics"])


def _user_can_track(user: User, batch: Batch) -> bool:
    """Check if the user can access this batch's data."""
    if user.role == "Admin":
        return True
    if user.role == "Manufacturer":
        return batch.manufacturer_id == user.id or batch.current_owner_id == user.id
    if user.role in ("Distributor", "Pharmacy", "Hospital"):
        return batch.current_owner_id == user.id
    return False


def _get_accessible_batches(db: Session, current_user: User, medicine_id: str) -> List[Batch]:
    """Return batches for a medicine that the current user is authorized to see."""
    medicine = db.query(Medicine).filter(Medicine.id == medicine_id).first()
    if not medicine:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Medicine not found")

    # Verify manufacturer ownership if applicable
    if current_user.role == "Manufacturer" and medicine.manufacturer_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only view your own medicines")

    batches = db.query(Batch).filter(Batch.medicine_id == medicine_id).all()
    accessible = [b for b in batches if _user_can_track(current_user, b)]
    return accessible


@router.get("/medicines")
def get_analytics_medicines(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[Dict[str, Any]]:
    """Return medicines accessible to the current role for analytics selection."""
    q = db.query(Medicine)

    if current_user.role == "Manufacturer":
        q = q.filter(Medicine.manufacturer_id == current_user.id)

    medicines = q.order_by(Medicine.name.asc()).all()
    results = []
    for med in medicines:
        # For non-manufacturer roles, only include medicines that have at least one accessible batch
        if current_user.role in ("Distributor", "Pharmacy", "Hospital"):
            batches = db.query(Batch).filter(Batch.medicine_id == med.id).all()
            accessible = [b for b in batches if _user_can_track(current_user, b)]
            if not accessible:
                continue
        results.append({
            "id": med.id,
            "name": med.name,
            "generic_name": med.generic_name,
            "code": med.code,
        })
    return results


@router.get("/medicines/{medicine_id}/batches")
def get_analytics_medicine_batches(
    medicine_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[Dict[str, Any]]:
    """Return accessible batches for a specific medicine."""
    accessible = _get_accessible_batches(db, current_user, medicine_id)
    return [
        {
            "id": b.id,
            "batch_number": b.batch_number,
            "quantity": b.quantity,
            "status": b.status,
            "manufacture_date": b.manufacture_date.isoformat() if b.manufacture_date else None,
            "expiry_date": b.expiry_date.isoformat() if b.expiry_date else None,
        }
        for b in accessible
    ]


@router.get("/medicines/{medicine_id}/stock")
def get_analytics_stock(
    medicine_id: str,
    batch_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Return batch-wise stock data for a medicine."""
    accessible = _get_accessible_batches(db, current_user, medicine_id)

    if batch_id:
        accessible = [b for b in accessible if b.id == batch_id]
        if not accessible:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch not found or not accessible")

    items = []
    for batch in accessible:
        # Received quantity from transfers (status RECEIVED/DELIVERED, where this user is receiver)
        received = 0
        dispatched = 0
        if current_user.role == "Distributor":
            # Incoming: transfers where receiver is this distributor
            rec_q = db.query(func.coalesce(func.sum(BatchTransfer.quantity), 0)).filter(
                BatchTransfer.batch_id == batch.id,
                BatchTransfer.receiver_id == current_user.id,
                BatchTransfer.status.in_(["RECEIVED", "DELIVERED"]),
            ).scalar()
            received = int(rec_q or 0)
            # Outgoing: transfers where sender is this distributor
            disp_q = db.query(func.coalesce(func.sum(BatchTransfer.quantity), 0)).filter(
                BatchTransfer.batch_id == batch.id,
                BatchTransfer.sender_id == current_user.id,
            ).scalar()
            dispatched = int(disp_q or 0)
        elif current_user.role in ("Pharmacy", "Hospital"):
            # Received: transfers where receiver is this entity
            rec_q = db.query(func.coalesce(func.sum(BatchTransfer.quantity), 0)).filter(
                BatchTransfer.batch_id == batch.id,
                BatchTransfer.receiver_id == current_user.id,
                BatchTransfer.status.in_(["RECEIVED", "DELIVERED"]),
            ).scalar()
            received = int(rec_q or 0)
            # Dispensed/Consumed: from dose_usages for hospitals
            if current_user.role == "Hospital":
                disp_q = db.query(func.coalesce(func.sum(DoseUsage.amount_used), 0)).filter(
                    DoseUsage.batch_id == batch.id,
                    DoseUsage.hospital_id == current_user.id,
                ).scalar()
                dispatched = int(disp_q or 0)
            else:
                # Pharmacy dispensed: dispatched quantity not tracked separately in transfers for pharmacy
                # Use quantity reductions as proxy not available; show 0 if not tracked
                dispatched = 0
        elif current_user.role == "Manufacturer":
            # Manufacturer: "received" = total produced (original quantity context not stored separately)
            # "dispatched" = transfers sent by manufacturer
            disp_q = db.query(func.coalesce(func.sum(BatchTransfer.quantity), 0)).filter(
                BatchTransfer.batch_id == batch.id,
                BatchTransfer.sender_id == current_user.id,
            ).scalar()
            dispatched = int(disp_q or 0)
            received = 0  # Not applicable for manufacturer

        items.append({
            "batch_id": batch.id,
            "batch_number": batch.batch_number,
            "available_quantity": batch.quantity,
            "received_quantity": received,
            "dispatched_quantity": dispatched,
            "status": batch.status,
        })

    medicine = db.query(Medicine).filter(Medicine.id == medicine_id).first()
    return {
        "medicine_id": medicine_id,
        "medicine_name": medicine.name if medicine else None,
        "items": items,
    }


@router.get("/medicines/{medicine_id}/telemetry")
def get_analytics_telemetry(
    medicine_id: str,
    batch_id: Optional[str] = None,
    limit: int = 200,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Return temperature and humidity telemetry for a medicine's batches."""
    accessible = _get_accessible_batches(db, current_user, medicine_id)
    medicine = db.query(Medicine).filter(Medicine.id == medicine_id).first()

    if batch_id:
        accessible = [b for b in accessible if b.id == batch_id]
        if not accessible:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch not found or not accessible")

    batch_ids = [b.id for b in accessible]
    if not batch_ids:
        return {
            "medicine_id": medicine_id,
            "medicine_name": medicine.name if medicine else None,
            "storage_limits": {
                "min_temp": medicine.min_temp if medicine else None,
                "max_temp": medicine.max_temp if medicine else None,
                "min_humidity": medicine.min_humidity if medicine else None,
                "max_humidity": medicine.max_humidity if medicine else None,
            },
            "items": [],
        }

    # Limit to prevent loading all records at once
    limit = min(max(limit, 1), 500)
    readings = (
        db.query(Telemetry)
        .filter(Telemetry.batch_id.in_(batch_ids))
        .order_by(Telemetry.timestamp.desc())
        .limit(limit)
        .all()
    )

    items = []
    for t in reversed(readings):  # chronological order
        items.append({
            "batch_id": t.batch_id,
            "timestamp": t.timestamp.isoformat() if t.timestamp else None,
            "temperature": t.temperature,
            "humidity": t.humidity,
            "device_id": t.device_id,
        })

    return {
        "medicine_id": medicine_id,
        "medicine_name": medicine.name if medicine else None,
        "storage_limits": {
            "min_temp": medicine.min_temp if medicine else None,
            "max_temp": medicine.max_temp if medicine else None,
            "min_humidity": medicine.min_humidity if medicine else None,
            "max_humidity": medicine.max_humidity if medicine else None,
        },
        "items": items,
    }


@router.get("/medicines/{medicine_id}/expiry")
def get_analytics_expiry(
    medicine_id: str,
    batch_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Return expiry overview grouped by days remaining for a medicine's batches."""
    accessible = _get_accessible_batches(db, current_user, medicine_id)
    medicine = db.query(Medicine).filter(Medicine.id == medicine_id).first()

    if batch_id:
        accessible = [b for b in accessible if b.id == batch_id]
        if not accessible:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch not found or not accessible")

    now = datetime.datetime.utcnow()
    categories = {
        "expired": 0,
        "expiring_30": 0,
        "expiring_60": 0,
        "expiring_90": 0,
        "more_than_90": 0,
    }
    batch_details = []

    for batch in accessible:
        if batch.expiry_date is None:
            continue
        days_remaining = (batch.expiry_date - now).days
        if days_remaining < 0:
            categories["expired"] += 1
            cat = "expired"
        elif days_remaining <= 30:
            categories["expiring_30"] += 1
            cat = "expiring_30"
        elif days_remaining <= 60:
            categories["expiring_60"] += 1
            cat = "expiring_60"
        elif days_remaining <= 90:
            categories["expiring_90"] += 1
            cat = "expiring_90"
        else:
            categories["more_than_90"] += 1
            cat = "more_than_90"

        batch_details.append({
            "batch_id": batch.id,
            "batch_number": batch.batch_number,
            "expiry_date": batch.expiry_date.isoformat(),
            "days_remaining": days_remaining,
            "category": cat,
        })

    return {
        "medicine_id": medicine_id,
        "medicine_name": medicine.name if medicine else None,
        "categories": categories,
        "batches": batch_details,
    }


@router.get("/medicines/{medicine_id}/spoilage-history")
def get_analytics_spoilage_history(
    medicine_id: str,
    batch_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Return historical spoilage prediction records if they exist.

    PharmaTrack currently does not persist historical prediction records.
    This endpoint returns an explicit unavailable response rather than
    generating artificial history.
    """
    accessible = _get_accessible_batches(db, current_user, medicine_id)
    medicine = db.query(Medicine).filter(Medicine.id == medicine_id).first()

    if batch_id:
        accessible = [b for b in accessible if b.id == batch_id]
        if not accessible:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch not found or not accessible")

    # No prediction history table exists in the database.
    # Return empty with explicit message - never fabricate data.
    return {
        "medicine_id": medicine_id,
        "medicine_name": medicine.name if medicine else None,
        "available": False,
        "message": "Historical spoilage prediction records are not stored. Only current predictions are available.",
        "items": [],
    }
