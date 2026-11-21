from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional
import datetime

from ..database import get_db
from ..models import Batch, User, DoseUsage, AuditLog
from ..auth.dependencies import get_current_user

router = APIRouter(prefix="/dose-usage", tags=["Hospital Dose Usage"])


class DoseUsageCreate(BaseModel):
    batch_id: str
    amount: int
    patient_id: str
    purpose: Optional[str] = "Clinical Administration"


class DoseUsageResponse(BaseModel):
    id: str
    batch_id: str
    hospital_id: str
    patient_id: str
    amount_used: int
    purpose: Optional[str]
    recorded_at: str
    batch: Optional[dict] = None

    class Config:
        from_attributes = True


@router.post("", response_model=DoseUsageResponse, status_code=status.HTTP_201_CREATED)
def record_dose_usage(
    usage_in: DoseUsageCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role != "Hospital":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Hospital users can record dose usage.",
        )

    batch = db.query(Batch).filter(Batch.id == usage_in.batch_id).first()
    if not batch:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch not found.")

    if batch.current_owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only record usage for batches you currently own.",
        )

    if batch.quantity < usage_in.amount:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Insufficient stock. Available: {batch.quantity}, requested: {usage_in.amount}.",
        )

    if usage_in.amount <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Amount used must be greater than 0.",
        )

    new_quantity = batch.quantity - usage_in.amount

    usage = DoseUsage(
        batch_id=batch.id,
        hospital_id=current_user.id,
        patient_id=usage_in.patient_id.strip(),
        amount_used=usage_in.amount,
        purpose=usage_in.purpose.strip() if usage_in.purpose else "Clinical Administration",
    )
    db.add(usage)

    batch.quantity = new_quantity
    if batch.quantity == 0:
        batch.status = "Redistributed"

    audit = AuditLog(
        id=str(__import__("uuid").uuid4()),
        user_id=current_user.id,
        action="RecordDoseUsage",
        table_name="dose_usages",
        record_id=usage.id,
        old_value=str(batch.quantity),
        new_value=f"patient={usage_in.patient_id}|qty={usage_in.amount}|remaining={new_quantity}",
    )
    db.add(audit)
    db.commit()
    db.refresh(usage)
    db.refresh(batch)

    return DoseUsageResponse(
        id=usage.id,
        batch_id=usage.batch_id,
        hospital_id=usage.hospital_id,
        patient_id=usage.patient_id,
        amount_used=usage.amount_used,
        purpose=usage.purpose,
        recorded_at=usage.recorded_at.isoformat() if usage.recorded_at else None,
        batch={
            "id": batch.id,
            "batch_number": batch.batch_number,
            "quantity": batch.quantity,
            "status": batch.status,
        },
    )
