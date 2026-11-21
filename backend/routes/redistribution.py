from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Optional
from pydantic import BaseModel
import datetime

from ..database import get_db
from ..models import RedistributionRequest, Batch, User, AuditLog
from ..schemas import RedistributionRequestCreate, RedistributionRequestUpdate, RedistributionRequestResponse
from ..auth.dependencies import get_current_user

router = APIRouter(prefix="/redistribution", tags=["Redistribution Workflow"])

ALLOWED_HOSPITAL_ROLES = ["Hospital", "Pharmacy"]


def _get_or_404(db: Session, request_id: str) -> RedistributionRequest:
    req = db.query(RedistributionRequest).filter(RedistributionRequest.id == request_id).first()
    if not req:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Redistribution request not found.")
    return req


def _validate_batch(batch: Batch, requesting_user_id: str) -> None:
    if batch.current_owner_id != requesting_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only request redistribution for batches you currently own."
        )
    if batch.status in ("Recalled", "Spoiled", "Expired", "Redistributed"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Batch is not eligible for redistribution (status: {batch.status})."
        )


@router.post("/requests", response_model=RedistributionRequestResponse, status_code=status.HTTP_201_CREATED)
def create_redistribution_request(
    req_in: RedistributionRequestCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Hospital creates a redistribution request for a batch it owns.
    Requires authentication. Only Hospital/Pharmacy roles may request.
    """
    if current_user.role not in ALLOWED_HOSPITAL_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Hospital or Pharmacy users can create redistribution requests."
        )

    batch = db.query(Batch).filter(Batch.id == req_in.batch_id).first()
    if not batch:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch not found.")

    _validate_batch(batch, current_user.id)

    requesting_hospital_id = req_in.requesting_hospital_id or current_user.id
    if requesting_hospital_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only create requests on behalf of your own account."
        )

    target = db.query(User).filter(User.id == req_in.target_hospital_id).first()
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target hospital not found.")
    if target.role not in ALLOWED_HOSPITAL_ROLES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Target must be a Hospital or Pharmacy."
        )
    if target.id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot request redistribution to the same institution."
        )

    if req_in.requested_quantity <= 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Requested quantity must be greater than 0.")
    if req_in.requested_quantity > batch.quantity:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Requested quantity ({req_in.requested_quantity}) exceeds available stock ({batch.quantity})."
        )

    db_request = RedistributionRequest(
        batch_id=batch.id,
        requesting_hospital_id=current_user.id,
        target_hospital_id=target.id,
        requested_quantity=req_in.requested_quantity,
        reason=req_in.reason,
        status="REQUESTED"
    )
    db.add(db_request)

    audit = AuditLog(
        id=str(__import__("uuid").uuid4()),
        user_id=current_user.id,
        action="CreateRedistributionRequest",
        table_name="redistribution_requests",
        record_id=db_request.id,
        old_value=None,
        new_value=f"batch={batch.id}|qty={req_in.requested_quantity}|target={target.id}"
    )
    db.add(audit)
    db.commit()
    db.refresh(db_request)
    return db_request


@router.get("/requests", response_model=List[RedistributionRequestResponse])
def list_redistribution_requests(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Return redistribution requests relevant to the current user.
    - Hospital users see requests they created or received.
    - Admin sees all requests.
    """
    if current_user.role == "Admin":
        return db.query(RedistributionRequest).order_by(RedistributionRequest.created_at.desc()).all()

    return db.query(RedistributionRequest).filter(
        (RedistributionRequest.requesting_hospital_id == current_user.id) |
        (RedistributionRequest.target_hospital_id == current_user.id)
    ).order_by(RedistributionRequest.created_at.desc()).all()


@router.get("/requests/{request_id}", response_model=RedistributionRequestResponse)
def get_redistribution_request(
    request_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get a single redistribution request detail.
    """
    req = _get_or_404(db, request_id)
    if current_user.role != "Admin" and current_user.id not in (req.requesting_hospital_id, req.target_hospital_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to view this request.")
    return req


@router.put("/requests/{request_id}", response_model=RedistributionRequestResponse)
def update_redistribution_request(
    request_id: str,
    req_in: RedistributionRequestUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Accept or Reject a pending redistribution request.
    Only the target hospital may accept/reject.
    """
    req = _get_or_404(db, request_id)
    if req.status != "REQUESTED":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot update request in status '{req.status}'. Only REQUESTED requests can be updated."
        )

    if current_user.role != "Admin" and current_user.id != req.target_hospital_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the target hospital or Admin may update this request."
        )

    if req_in.status not in ("ACCEPTED", "REJECTED"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Status must be ACCEPTED or REJECTED."
        )

    req.status = req_in.status
    db.commit()
    db.refresh(req)

    audit = AuditLog(
        id=str(__import__("uuid").uuid4()),
        user_id=current_user.id,
        action=f"RedistributionRequest{req_in.status}",
        table_name="redistribution_requests",
        record_id=req.id,
        old_value="REQUESTED",
        new_value=req_in.status
    )
    db.add(audit)
    db.commit()
    db.refresh(req)
    return req


@router.post("/requests/{request_id}/dispatch", response_model=RedistributionRequestResponse)
def dispatch_redistribution_request(
    request_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Dispatch an accepted redistribution request.
    Only the requesting hospital (source owner) may dispatch.
    """
    req = _get_or_404(db, request_id)
    if req.status != "ACCEPTED":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot dispatch request in status '{req.status}'. Only ACCEPTED requests can be dispatched."
        )

    if current_user.role != "Admin" and current_user.id != req.requesting_hospital_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the requesting hospital or Admin may dispatch this request."
        )

    batch = db.query(Batch).filter(Batch.id == req.batch_id).first()
    if not batch:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch not found.")

    if batch.current_owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are no longer the owner of this batch."
        )

    if batch.quantity < req.requested_quantity:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Insufficient stock. Available: {batch.quantity}, requested: {req.requested_quantity}."
        )

    req.status = "DISPATCHED"
    req.dispatched_at = datetime.datetime.utcnow()
    db.commit()
    db.refresh(req)

    audit = AuditLog(
        id=str(__import__("uuid").uuid4()),
        user_id=current_user.id,
        action="RedistributionRequestDispatched",
        table_name="redistribution_requests",
        record_id=req.id,
        old_value="ACCEPTED",
        new_value=f"DISPATCHED|batch={batch.id}|qty={req.requested_quantity}"
    )
    db.add(audit)
    db.commit()
    db.refresh(req)
    return req


@router.post("/requests/{request_id}/receive", response_model=RedistributionRequestResponse)
def receive_redistribution_request(
    request_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Receive a dispatched redistribution request.
    Only the target hospital may receive.
    This updates batch ownership and quantity atomically.
    """
    req = _get_or_404(db, request_id)
    if req.status != "DISPATCHED":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot receive request in status '{req.status}'. Only DISPATCHED requests can be received."
        )

    if current_user.role != "Admin" and current_user.id != req.target_hospital_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the target hospital or Admin may receive this request."
        )

    batch = db.query(Batch).filter(Batch.id == req.batch_id).first()
    if not batch:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch not found.")

    if batch.current_owner_id != req.requesting_hospital_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Source hospital no longer owns this batch. Transfer cannot be completed."
        )

    if batch.quantity < req.requested_quantity:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Insufficient stock. Available: {batch.quantity}, requested: {req.requested_quantity}."
        )

    try:
        # Reduce source quantity
        batch.quantity -= req.requested_quantity
        if batch.quantity == 0:
            batch.status = "Redistributed"

        # Create child batch for recipient
        child_id = str(__import__("uuid").uuid4())
        child_batch_number = f"{batch.batch_number}-R{req.id[:8]}"
        child_qr = {
            "batch_id": child_id,
            "batch_number": child_batch_number,
            "parent_batch_id": batch.id,
            "medicine_id": batch.medicine_id,
            "manufacturer_id": batch.manufacturer_id,
            "source_owner_id": batch.current_owner_id,
            "destination_owner_id": req.target_hospital_id,
        }
        from ..models import Batch as BatchModel
        child_batch = BatchModel(
            id=child_id,
            batch_number=child_batch_number,
            medicine_id=batch.medicine_id,
            manufacturer_id=batch.manufacturer_id,
            current_owner_id=req.target_hospital_id,
            quantity=req.requested_quantity,
            manufacture_date=batch.manufacture_date,
            expiry_date=batch.expiry_date,
            status="Delivered",
            qr_code_hash=str(child_qr).replace("'", '"'),
            ipfs_hash=batch.ipfs_hash,
            smart_contract_address=batch.smart_contract_address,
            parent_batch_id=batch.id,
        )
        db.add(child_batch)

        # Update request
        req.status = "RECEIVED"
        req.received_at = datetime.datetime.utcnow()

        audit = AuditLog(
            id=str(__import__("uuid").uuid4()),
            user_id=current_user.id,
            action="RedistributionRequestReceived",
            table_name="redistribution_requests",
            record_id=req.id,
            old_value="DISPATCHED",
            new_value=f"RECEIVED|child={child_id}|qty={req.requested_quantity}"
        )
        db.add(audit)
        db.commit()
        db.refresh(req)
        return req
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to receive redistribution: {str(e)}"
        )


@router.get("/history", response_model=List[RedistributionRequestResponse])
def get_redistribution_history(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Return completed redistribution history (RECEIVED requests).
    Admin sees all. Others see only requests they are part of.
    """
    query = db.query(RedistributionRequest).filter(RedistributionRequest.status == "RECEIVED")
    if current_user.role != "Admin":
        query = query.filter(
            (RedistributionRequest.requesting_hospital_id == current_user.id) |
            (RedistributionRequest.target_hospital_id == current_user.id)
        )
    return query.order_by(RedistributionRequest.received_at.desc()).all()
