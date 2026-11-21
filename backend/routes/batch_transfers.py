from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime

from ..database import get_db
from ..models import Batch, BatchTransfer, User, AuditLog, BlockchainTransaction
from ..schemas import BatchTransferCreate, BatchTransferUpdate, BatchTransferResponse
from ..auth.dependencies import get_current_user

router = APIRouter(prefix="/batch-transfers", tags=["Batch Transfers"])


def _utc_iso(timestamp: datetime | None) -> str | None:
    if timestamp is None:
        return None
    return timestamp.replace(tzinfo=datetime.timezone.utc).isoformat().replace("+00:00", "Z")


@router.post("", response_model=BatchTransferResponse, status_code=status.HTTP_201_CREATED)
def create_batch_transfer(
    transfer_in: BatchTransferCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Create a new batch transfer (dispatch).
    The sender must be the current owner of the batch.
    """
    batch = db.query(Batch).filter(Batch.id == transfer_in.batch_id).first()
    if not batch:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Batch not found",
        )

    if batch.current_owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You must be the current owner of the batch to dispatch it",
        )

    receiver = None
    if transfer_in.receiver_id:
        receiver = db.query(User).filter(User.id == transfer_in.receiver_id).first()
        if not receiver:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Receiver not found",
            )

    db_transfer = BatchTransfer(
        batch_id=transfer_in.batch_id,
        sender_id=current_user.id,
        receiver_id=transfer_in.receiver_id,
        from_role=current_user.role,
        to_role=transfer_in.to_role,
        from_location=transfer_in.from_location,
        to_location=transfer_in.to_location,
        status="IN_TRANSIT",
        dispatched_at=datetime.utcnow(),
        quantity=transfer_in.quantity or batch.quantity,
        blockchain_tx_hash=transfer_in.blockchain_tx_hash,
        current_temperature=transfer_in.current_temperature,
        current_humidity=transfer_in.current_humidity,
        cold_chain_status=transfer_in.cold_chain_status,
        notes=transfer_in.notes,
    )
    db.add(db_transfer)

    # Update batch status to InTransit if not already
    if batch.status not in ("InTransit", "Delivered"):
        batch.status = "InTransit"

    audit = AuditLog(
        id=str(__import__("uuid").uuid4()),
        user_id=current_user.id,
        action="DispatchBatch",
        table_name="batch_transfers",
        record_id=db_transfer.id,
        old_value=batch.current_owner_id,
        new_value=transfer_in.receiver_id or "",
    )
    db.add(audit)
    db.commit()
    db.refresh(db_transfer)
    return db_transfer


@router.get("/batch/{batch_id}", response_model=List[BatchTransferResponse])
def get_transfers_for_batch(
    batch_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Return all transfer records for a specific batch.
    """
    batch = db.query(Batch).filter(Batch.id == batch_id).first()
    if not batch:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Batch not found",
        )

    transfers = (
        db.query(BatchTransfer)
        .filter(BatchTransfer.batch_id == batch_id)
        .order_by(BatchTransfer.dispatched_at.asc(), BatchTransfer.created_at.asc())
        .all()
    )
    return transfers


@router.put("/{transfer_id}", response_model=BatchTransferResponse)
def update_batch_transfer(
    transfer_id: str,
    transfer_in: BatchTransferUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Update a batch transfer (e.g., mark as delivered / received).
    """
    transfer = db.query(BatchTransfer).filter(BatchTransfer.id == transfer_id).first()
    if not transfer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transfer not found",
        )

    batch = db.query(Batch).filter(Batch.id == transfer.batch_id).first()
    if not batch:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Batch not found",
        )

    if transfer_in.status is not None:
        transfer.status = transfer_in.status
        if transfer_in.status in ("DELIVERED", "RECEIVED") and transfer.received_at is None:
            transfer.received_at = datetime.utcnow()

    if transfer_in.received_at is not None:
        transfer.received_at = transfer_in.received_at

    if transfer_in.current_temperature is not None:
        transfer.current_temperature = transfer_in.current_temperature
    if transfer_in.current_humidity is not None:
        transfer.current_humidity = transfer_in.current_humidity
    if transfer_in.cold_chain_status is not None:
        transfer.cold_chain_status = transfer_in.cold_chain_status
    if transfer_in.notes is not None:
        transfer.notes = transfer_in.notes

    # If transfer is received, update batch ownership
    if transfer.status in ("DELIVERED", "RECEIVED") and transfer.receiver_id:
        batch.current_owner_id = transfer.receiver_id
        if transfer.to_role in ("Distributor", "Pharmacy"):
            batch.status = "InTransit"
        elif transfer.to_role == "Hospital":
            batch.status = "Delivered"

    db.commit()
    db.refresh(transfer)
    return transfer


@router.get("", response_model=List[BatchTransferResponse])
def get_all_batch_transfers(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Get all batch transfers visible to the current user.
    """
    query = db.query(BatchTransfer)
    if current_user.role != "Admin":
        query = query.filter(
            (BatchTransfer.sender_id == current_user.id)
            | (BatchTransfer.receiver_id == current_user.id)
        )
    return query.order_by(BatchTransfer.dispatched_at.desc()).offset(skip).limit(limit).all()


@router.post("/batch/{batch_id}/receive", response_model=BatchTransferResponse)
def receive_batch_transfer(
    batch_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Receive a batch transfer. Finds the latest IN_TRANSIT transfer for the batch
    and marks it as RECEIVED with the current timestamp.
    Also updates the batch's current owner and status.
    """
    batch = db.query(Batch).filter(Batch.id == batch_id).first()
    if not batch:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Batch not found",
        )

    transfer = (
        db.query(BatchTransfer)
        .filter(BatchTransfer.batch_id == batch_id, BatchTransfer.status == "IN_TRANSIT")
        .order_by(BatchTransfer.dispatched_at.desc(), BatchTransfer.created_at.desc())
        .first()
    )
    if not transfer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No in-transit transfer found for this batch",
        )

    if transfer.receiver_id and transfer.receiver_id != current_user.id and current_user.role != "Admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to receive this transfer",
        )

    transfer.status = "RECEIVED"
    transfer.received_at = datetime.utcnow()
    if current_user.role != "Admin":
        transfer.receiver_id = current_user.id

    batch.current_owner_id = current_user.id
    if transfer.to_role == "Hospital":
        batch.status = "Delivered"
    else:
        batch.status = "InTransit"

    audit = AuditLog(
        id=str(__import__("uuid").uuid4()),
        user_id=current_user.id,
        action="ReceiveBatch",
        table_name="batch_transfers",
        record_id=transfer.id,
        old_value="IN_TRANSIT",
        new_value="RECEIVED",
    )
    db.add(audit)
    db.commit()
    db.refresh(transfer)
    return transfer
