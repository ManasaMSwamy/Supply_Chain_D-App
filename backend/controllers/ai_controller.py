import uuid
import json
import datetime
from sqlalchemy.orm import Session
from fastapi import HTTPException, status
from ..models import RedistributionSuggestion, Batch, User, AuditLog, Medicine
from ..schemas.schemas import RedistributionSuggestionCreate

# Roles allowed to receive redistributed stock.
ALLOWED_REDISTRIBUTION_TARGET_ROLES = ["Pharmacy", "Hospital"]

# Batch lifecycle states that are NOT eligible for redistribution.
BLOCKED_REDISTRIBUTION_STATUSES = {
    "Recalled",
    "Spoiled",
    "Unsafe",
    "Flagged",
    "Expired",
    "Redistributed",
}


def _is_batch_eligible(batch: Batch) -> bool:
    """Return True if the batch may be redistributed, False otherwise."""
    if batch.status in BLOCKED_REDISTRIBUTION_STATUSES:
        return False
    # Expired check based on expiry date
    if batch.expiry_date and batch.expiry_date < datetime.datetime.utcnow():
        return False
    return True


def _generate_child_batch_number(db: Session, parent_batch_number: str) -> str:
    """
    Generate the next available unique redistribution suffix for a parent lot.

    e.g. BAT-ABC-2026-0008-R1, -R2, -R3 ...
    """
    base = parent_batch_number
    candidate = None
    counter = 1
    while True:
        candidate = f"{base}-R{counter}"
        exists = db.query(Batch).filter(Batch.batch_number == candidate).first()
        if not exists:
            return candidate
        counter += 1


class AIController:
    @staticmethod
    def generate_redistribution_suggestions(db: Session, batch_id: str):
        batch = db.query(Batch).filter(Batch.id == batch_id).first()
        if not batch:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch not found")

        # Only generate suggestions for eligible batches.
        if not _is_batch_eligible(batch):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Batch '{batch.batch_number}' is not eligible for redistribution (current status: {batch.status})."
            )

        suggestions = []

        # Statuses for an existing suggestion that should BLOCK creating a new
        # duplicate. While a suggestion for this batch+target is still open
        # (Pending / Accepted / awaiting source-owner execution), forecasting
        # must not create another one.
        BLOCKING_DUPLICATE_STATUSES = ("Pending", "Accepted", "Awaiting Source Owner Execution")
        # Statuses that DO allow a new suggestion to be created (terminal /
        # superseded states).
        ALLOWED_PREVIOUS_STATUSES = ("Completed", "Rejected", "Cancelled")

        hospitals_and_pharmacies = db.query(User).filter(
            User.role.in_(ALLOWED_REDISTRIBUTION_TARGET_ROLES)
        ).all()
        for outlet in hospitals_and_pharmacies:
            if outlet.id == batch.current_owner_id:
                continue

            # --- Duplicate guard: do NOT create another suggestion if an open
            #     one already exists for this batch_id + target_owner_id. ---
            existing_open = db.query(RedistributionSuggestion).filter(
                RedistributionSuggestion.batch_id == batch.id,
                RedistributionSuggestion.target_owner_id == outlet.id,
                RedistributionSuggestion.status.in_(BLOCKING_DUPLICATE_STATUSES),
            ).first()

            if existing_open is not None:
                # An open suggestion already exists for this target — skip it.
                continue

            # If a previous suggestion exists, only allow a new one when it is
            # in a terminal state (Completed / Rejected / Cancelled). If any
            # other state is present, treat it as blocking as well.
            existing_any = db.query(RedistributionSuggestion).filter(
                RedistributionSuggestion.batch_id == batch.id,
                RedistributionSuggestion.target_owner_id == outlet.id,
            ).first()
            if existing_any is not None and existing_any.status not in ALLOWED_PREVIOUS_STATUSES:
                continue

            confidence = 0.85 if outlet.role == "Hospital" else 0.72

            db_suggestion = RedistributionSuggestion(
                batch_id=batch.id,
                source_owner_id=batch.current_owner_id,
                target_owner_id=outlet.id,
                suggested_quantity=int(batch.quantity * 0.5),
                reason=f"Predictive models show imminent high matching demand in target {outlet.role} location before batch expiry.",
                ai_confidence_score=confidence,
                status="Pending"
            )
            db.add(db_suggestion)
            suggestions.append(db_suggestion)

        db.commit()
        return suggestions

    @staticmethod
    def get_pending_suggestions(db: Session, current_user: User):
        # Admins see the full redistribution queue (newest first).
        if current_user.role == "Admin":
            return db.query(RedistributionSuggestion).order_by(
                RedistributionSuggestion.created_at.desc()
            ).all()

        # Non-admin users see only suggestions they are the source or target of.
        return db.query(RedistributionSuggestion).filter(
            (RedistributionSuggestion.source_owner_id == current_user.id) |
            (RedistributionSuggestion.target_owner_id == current_user.id)
        ).order_by(RedistributionSuggestion.created_at.desc()).all()

    @staticmethod
    def update_suggestion_status(db: Session, suggestion_id: str, status_str: str):
        suggestion = db.query(RedistributionSuggestion).filter(
            RedistributionSuggestion.id == suggestion_id
        ).first()
        if not suggestion:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Redistribution suggestion not found")

        # Only allow Accepted / Rejected transitions from Pending.
        if status_str not in ("Accepted", "Rejected"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid suggestion status. Only 'Accepted' or 'Rejected' are allowed."
            )

        if suggestion.status != "Pending":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot update suggestion: current status is '{suggestion.status}'. Only 'Pending' suggestions can be Accepted or Rejected."
            )

        suggestion.status = status_str
        db.commit()
        db.refresh(suggestion)
        return suggestion

    @staticmethod
    def execute_redistribution(db: Session, suggestion_id: str, current_user: User):
        """
        Execute an Accepted redistribution suggestion (owner-confirmed).

        This is ATOMIC: every DB change is wrapped in a single transaction. If any
        validation or write fails, the whole redistribution is rolled back.
        """
        suggestion = db.query(RedistributionSuggestion).filter(
            RedistributionSuggestion.id == suggestion_id
        ).first()
        if not suggestion:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Redistribution suggestion not found")

        # --- Concurrency / double-execution guard ---
        # Re-check status immediately before execution.
        if suggestion.status != "Accepted":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Suggestion must be 'Accepted' before execution (current status: '{suggestion.status}')."
            )

        # --- Source validation ---
        if suggestion.source_owner_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the current stock owner (source) may execute this redistribution."
            )

        batch = db.query(Batch).filter(Batch.id == suggestion.batch_id).first()
        if not batch:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch not found")

        if batch.current_owner_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not the current owner of this batch."
            )

        # --- Self redistribution guard ---
        if suggestion.source_owner_id == suggestion.target_owner_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot redistribute a batch to the same owner."
            )

        # --- Unsafe / lifecycle state guard ---
        if not _is_batch_eligible(batch):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Batch '{batch.batch_number}' is not eligible for redistribution (recalled/spoiled/expired/unsafe)."
            )

        # --- Medicine approval guard ---
        medicine = db.query(Medicine).filter(Medicine.id == batch.medicine_id).first()
        if medicine is not None and medicine.approval_status != "Approved":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Medicine associated with batch is not approved (status: {medicine.approval_status})."
            )

        # --- Recipient validation ---
        recipient = db.query(User).filter(User.id == suggestion.target_owner_id).first()
        if not recipient:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recipient user not found")
        if not recipient.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Recipient account is inactive."
            )
        if recipient.approval_status != "Approved":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Recipient is not approved (status: {recipient.approval_status})."
            )
        if recipient.role not in ALLOWED_REDISTRIBUTION_TARGET_ROLES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Recipient role '{recipient.role}' is not an allowed redistribution target."
            )

        # --- Quantity validation ---
        qty = suggestion.suggested_quantity
        if qty <= 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Suggested quantity must be greater than 0."
            )
        if qty > batch.quantity:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Suggested quantity ({qty}) exceeds available stock ({batch.quantity})."
            )

        # ============================================================
        # ATOMIC EXECUTION
        # ============================================================
        try:
            parent_batch_id = batch.id
            parent_remaining = batch.quantity - qty

            # Update source lot quantity (and status if fully moved out).
            batch.quantity = parent_remaining
            if parent_remaining == 0:
                batch.status = "Redistributed"

            # Create child batch lot for the recipient.
            child_batch_number = _generate_child_batch_number(db, batch.batch_number)
            child_id = str(uuid.uuid4())
            child_qr = {
                "batch_id": child_id,
                "batch_number": child_batch_number,
                "parent_batch_id": parent_batch_id,
                "medicine_id": batch.medicine_id,
                "manufacturer_id": batch.manufacturer_id,
                "source_owner_id": suggestion.source_owner_id,
                "destination_owner_id": suggestion.target_owner_id,
            }
            child_batch = Batch(
                id=child_id,
                batch_number=child_batch_number,
                medicine_id=batch.medicine_id,
                manufacturer_id=batch.manufacturer_id,
                current_owner_id=suggestion.target_owner_id,
                quantity=qty,
                manufacture_date=batch.manufacture_date,
                expiry_date=batch.expiry_date,
                status="InTransit",
                qr_code_hash=json.dumps(child_qr, separators=(',', ':')),
                ipfs_hash=batch.ipfs_hash,
                smart_contract_address=batch.smart_contract_address,
                parent_batch_id=parent_batch_id,
            )
            db.add(child_batch)

            # Mark suggestion Completed.
            suggestion.status = "Completed"

            # Audit log.
            audit_log = AuditLog(
                id=str(uuid.uuid4()),
                user_id=current_user.id,
                action="RedistributeBatch",
                table_name="batches",
                record_id=child_id,
                old_value=suggestion.source_owner_id,
                new_value=f"{suggestion.target_owner_id}|qty={qty}|parent={parent_batch_id}",
            )
            db.add(audit_log)

            db.commit()
            db.refresh(child_batch)
        except Exception as e:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Redistribution execution failed and was rolled back: {str(e)}",
            )

        return {
            "message": "Redistribution executed successfully",
            "suggestion": {
                "id": suggestion.id,
                "status": suggestion.status,
            },
            "source_batch": {
                "id": parent_batch_id,
                "batch_number": batch.batch_number,
                "quantity": batch.quantity,
                "status": batch.status,
            },
            "child_batch": {
                "id": child_batch.id,
                "batch_number": child_batch.batch_number,
                "quantity": child_batch.quantity,
                "status": child_batch.status,
                "current_owner_id": child_batch.current_owner_id,
                "parent_batch_id": child_batch.parent_batch_id,
            },
            "audit_log": {
                "id": audit_log.id,
                "action": audit_log.action,
                "old_value": audit_log.old_value,
                "new_value": audit_log.new_value,
            },
        }
