from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Optional
from pydantic import BaseModel
import uuid
import random
import datetime
import json
import logging

from ..database import get_db
from ..models import Batch, Medicine, User, AuditLog, BlockchainTransaction, Telemetry, BatchTransfer
from ..schemas import BatchCreate, BatchUpdate, BatchResponse, BatchExpiryResponse, BatchSpoilagePredictionResponse
from ..auth.dependencies import get_current_user

router = APIRouter(prefix="/batches", tags=["Batches"])


def _user_can_track(user: User, batch: Batch) -> bool:
    if user.role == "Admin":
        return True
    if user.role == "Manufacturer":
        return batch.manufacturer_id == user.id or batch.current_owner_id == user.id
    if user.role in ("Distributor", "Pharmacy", "Hospital"):
        return batch.current_owner_id == user.id
    return False


@router.get("", response_model=List[BatchResponse])
def get_batches(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """
    Get batches visible to the current user.
    - Admin: all batches
    - Manufacturer: batches they manufacture or currently own
    - Distributor/Pharmacy/Hospital: batches they currently own
    Requires authentication.
    """
    if current_user.role == "Admin":
        return db.query(Batch).all()

    query = db.query(Batch).filter(
        (Batch.manufacturer_id == current_user.id) |
        (Batch.current_owner_id == current_user.id)
    )
    return query.all()


EXPIRY_WARNING_DAYS = 30

BLOCKED_REDISTRIBUTION_STATUSES = {
    "Recalled",
    "Spoiled",
    "Unsafe",
    "Flagged",
    "Expired",
    "Redistributed",
}


@router.get("/expiry", response_model=List[BatchExpiryResponse])
def get_batches_expiry(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Return batches with computed expiry status and redistribution availability.
    Results are filtered by user role.
    Requires authentication.
    """
    batches = db.query(Batch).all()
    now = datetime.datetime.utcnow()
    results = []

    for batch in batches:
        if not _user_can_track(current_user, batch):
            continue
        expiry_date = batch.expiry_date
        if expiry_date is None:
            continue

        days_remaining = (expiry_date - now).days

        if expiry_date < now:
            expiry_status = "EXPIRED"
        elif expiry_date <= now + datetime.timedelta(days=EXPIRY_WARNING_DAYS):
            expiry_status = "EXPIRING_SOON"
        else:
            expiry_status = "NOT_EXPIRED"

        redistribution_available = (
            batch.status not in BLOCKED_REDISTRIBUTION_STATUSES
            and batch.quantity > 0
            and expiry_date >= now
        )

        current_owner_name = None
        if batch.current_owner:
            current_owner_name = getattr(batch.current_owner, "organization_name", None)
            if not current_owner_name:
                current_owner_name = getattr(batch.current_owner, "username", None)

        medicine_name = batch.medicine.name if batch.medicine else "Unknown"

        results.append({
            "batch_id": batch.id,
            "batch_number": batch.batch_number,
            "medicine_name": medicine_name,
            "quantity": batch.quantity,
            "expiration_date": expiry_date,
            "days_remaining": days_remaining,
            "expiry_status": expiry_status,
            "current_owner_name": current_owner_name,
            "redistribution_available": redistribution_available,
        })

    return results


@router.get("/{batch_id}/spoilage-prediction", response_model=BatchSpoilagePredictionResponse)
def get_batch_spoilage_prediction(
    batch_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Return a rule-based spoilage prediction for a batch using its historical telemetry
    and the associated medicine's permitted storage limits.
    Requires authentication.
    """
    batch = db.query(Batch).filter(Batch.id == batch_id).first()
    if not batch:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Batch not found"
        )

    medicine = batch.medicine
    medicine_name = medicine.name if medicine else "Unknown"

    telemetries = db.query(Telemetry).filter(Telemetry.batch_id == batch_id).order_by(Telemetry.timestamp.asc()).all()

    if not telemetries:
        return {
            "batch_id": batch.id,
            "batch_number": batch.batch_number,
            "medicine_name": medicine_name,
            "prediction_status": "NO_DATA",
            "risk_score": None,
            "prediction_label": "Spoilage prediction unavailable",
            "reason": "No IoT telemetry is available for this batch.",
            "temperature_status": "NO_DATA",
            "humidity_status": "NO_DATA",
            "latest_temperature": None,
            "latest_humidity": None,
            "allowed_temperature": "N/A",
            "allowed_humidity": "N/A",
            "out_of_range_readings": 0,
            "total_readings_analyzed": 0,
            "latest_telemetry_timestamp": None,
            "data_available": False,
        }

    latest = telemetries[-1]
    latest_temperature = latest.temperature
    latest_humidity = latest.humidity
    latest_timestamp = latest.timestamp.isoformat() if latest.timestamp else None

    total_readings = len(telemetries)
    out_of_range_readings = 0
    temp_violations = 0
    hum_violations = 0

    if medicine:
        min_temp = medicine.min_temp
        max_temp = medicine.max_temp
        min_hum = medicine.min_humidity
        max_hum = medicine.max_humidity
        allowed_temperature = f"{min_temp}-{max_temp} °C"
        allowed_humidity = f"{min_hum}-{max_hum} %"
    else:
        min_temp = 2.0
        max_temp = 8.0
        min_hum = 30.0
        max_hum = 60.0
        allowed_temperature = "2-8 °C"
        allowed_humidity = "30-60 %"

    for t in telemetries:
        temp_out = t.temperature < min_temp or t.temperature > max_temp
        hum_out = t.humidity < min_hum or t.humidity > max_hum
        if temp_out or hum_out:
            out_of_range_readings += 1
        if temp_out:
            temp_violations += 1
        if hum_out:
            hum_violations += 1

    out_of_range_ratio = out_of_range_readings / total_readings if total_readings > 0 else 0.0
    temp_violation_ratio = temp_violations / total_readings if total_readings > 0 else 0.0
    hum_violation_ratio = hum_violations / total_readings if total_readings > 0 else 0.0

    # Risk score: 0-100
    # Base score from out-of-range ratio
    risk_score = min(100, int(out_of_range_ratio * 100))

    # Boost for repeated violations
    if temp_violation_ratio >= 0.5:
        risk_score = min(100, risk_score + 20)
    if hum_violation_ratio >= 0.5:
        risk_score = min(100, risk_score + 20)

    # Boost for severity beyond limits
    if latest_temperature is not None:
        if latest_temperature < min_temp:
            deviation = min_temp - latest_temperature
        elif latest_temperature > max_temp:
            deviation = latest_temperature - max_temp
        else:
            deviation = 0.0
        if deviation > 5:
            risk_score = min(100, risk_score + 15)
        elif deviation > 2:
            risk_score = min(100, risk_score + 5)

    if latest_humidity is not None and latest_humidity > max_hum:
        deviation = latest_humidity - max_hum
        if deviation > 20:
            risk_score = min(100, risk_score + 15)
        elif deviation > 10:
            risk_score = min(100, risk_score + 5)

    # Recency boost: if latest reading is out of range, add extra risk
    if latest_temperature is not None and (latest_temperature < min_temp or latest_temperature > max_temp):
        risk_score = min(100, risk_score + 10)
    if latest_humidity is not None and (latest_humidity < min_hum or latest_humidity > max_hum):
        risk_score = min(100, risk_score + 10)

    if risk_score >= 70:
        prediction_status = "HIGH_RISK"
        prediction_label = "High Spoilage Risk"
    elif risk_score >= 40:
        prediction_status = "MEDIUM_RISK"
        prediction_label = "Medium Spoilage Risk"
    else:
        prediction_status = "LOW_RISK"
        prediction_label = "Low Spoilage Risk"

    if temp_violation_ratio == 0 and hum_violation_ratio == 0:
        temperature_status = "IN_RANGE"
        humidity_status = "IN_RANGE"
    elif temp_violation_ratio > hum_violation_ratio:
        temperature_status = "OUT_OF_RANGE"
        humidity_status = "IN_RANGE" if hum_violation_ratio == 0 else "OUT_OF_RANGE"
    elif hum_violation_ratio > temp_violation_ratio:
        temperature_status = "IN_RANGE" if temp_violation_ratio == 0 else "OUT_OF_RANGE"
        humidity_status = "OUT_OF_RANGE"
    else:
        temperature_status = "OUT_OF_RANGE" if temp_violation_ratio > 0 else "IN_RANGE"
        humidity_status = "OUT_OF_RANGE" if hum_violation_ratio > 0 else "IN_RANGE"

    if prediction_status == "HIGH_RISK":
        reason = (
            f"Repeated or prolonged violations detected. "
            f"{out_of_range_readings} of {total_readings} readings were outside permitted limits. "
            f"Temperature violations: {temp_violations}, Humidity violations: {hum_violations}."
        )
    elif prediction_status == "MEDIUM_RISK":
        reason = (
            f"Some out-of-range readings detected. "
            f"{out_of_range_readings} of {total_readings} readings were outside permitted limits. "
            f"Evidence suggests moderate risk but does not indicate severe prolonged exposure."
        )
    else:
        reason = (
            f"Recent telemetry is within permitted storage limits. "
            f"{out_of_range_readings} of {total_readings} readings were outside permitted limits."
        )

    return {
        "batch_id": batch.id,
        "batch_number": batch.batch_number,
        "medicine_name": medicine_name,
        "prediction_status": prediction_status,
        "risk_score": risk_score,
        "prediction_label": prediction_label,
        "reason": reason,
        "temperature_status": temperature_status,
        "humidity_status": humidity_status,
        "latest_temperature": latest_temperature,
        "latest_humidity": latest_humidity,
        "allowed_temperature": allowed_temperature,
        "allowed_humidity": allowed_humidity,
        "out_of_range_readings": out_of_range_readings,
        "total_readings_analyzed": total_readings,
        "latest_telemetry_timestamp": latest_timestamp,
        "data_available": True,
    }


@router.get("/{id}", response_model=BatchResponse)
def get_batch_by_id(id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """
    Get a specific batch by ID.
    Requires authentication.
    """
    batch = db.query(Batch).filter(Batch.id == id).first()
    if not batch:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Batch not found"
        )
    return batch

@router.post("", response_model=BatchResponse, status_code=status.HTTP_201_CREATED)
def create_batch(
    batch_in: BatchCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Create a new batch.
    Requires authentication. Generates QR code automatically.
    """
    # Verify that the medicine exists
    medicine = db.query(Medicine).filter(Medicine.id == batch_in.medicine_id).first()
    if not medicine:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Medicine not found"
        )

    # F4: Only Approved medicines can be used to create batches
    if medicine.approval_status != "Approved":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot create batch: medicine '{medicine.name}' is {medicine.approval_status}. Only Approved medicines can be manufactured."
        )
    
    # Verify manufacturer and owner exist
    mfr = db.query(User).filter(User.id == batch_in.manufacturer_id).first()
    if not mfr or mfr.role != "Manufacturer":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid manufacturer"
        )
    
    owner = db.query(User).filter(User.id == batch_in.current_owner_id).first()
    if not owner:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid current owner"
        )

    # Use provided batch_number if supplied, otherwise auto-generate one in the format: BAT-[PREFIX]-[YEAR]-[SEQ]
    if batch_in.batch_number and batch_in.batch_number.strip():
        generated_batch_number = batch_in.batch_number.strip()
        duplicate = db.query(Batch).filter(Batch.batch_number == generated_batch_number).first()
        if duplicate:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Batch number '{generated_batch_number}' already exists"
            )
    else:
        year = batch_in.manufacture_date.year if batch_in.manufacture_date else datetime.datetime.utcnow().year
        
        med_prefix = "MED"
        if medicine and medicine.name:
            med_prefix = medicine.name.strip()[:3].upper().ljust(3, 'X')
        
        # Query database to find the maximum sequential number for the current year
        existing_batches = db.query(Batch.batch_number).all()
        max_num = 0
        for (bn,) in existing_batches:
            if not bn:
                continue
            parts = bn.split("-")
            b_year = None
            b_seq = None
            if len(parts) == 4:
                try:
                    b_year = int(parts[2])
                    b_seq = int(parts[3])
                except ValueError:
                    pass
            elif len(parts) == 3:
                try:
                    b_year = int(parts[1])
                    b_seq = int(parts[2])
                except ValueError:
                    pass
            if b_year == year and b_seq is not None:
                if b_seq > max_num:
                    max_num = b_seq
                
        next_num = max_num + 1
        
        # Ensure it is absolutely unique (avoid race conditions/duplicates)
        generated_batch_number = f"BAT-{med_prefix}-{year}-{next_num:04d}"
        attempts = 0
        while attempts < 20:
            duplicate = db.query(Batch).filter(Batch.batch_number == generated_batch_number).first()
            if not duplicate:
                break
            next_num += 1
            generated_batch_number = f"BAT-{med_prefix}-{year}-{next_num:04d}"
            attempts += 1

    # Validate dates: expiry_date must be strictly after manufacture_date
    if batch_in.expiry_date <= batch_in.manufacture_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Expiry date must be strictly after manufacture date."
        )

    # Generate QR automatically
    batch_id = str(uuid.uuid4())
    qr_code = json.dumps({
        "batch_id": batch_id,
        "medicine_id": batch_in.medicine_id,
        "manufacturer_id": batch_in.manufacturer_id
    }, separators=(',', ':'))

    db_batch = Batch(
        id=batch_id,
        batch_number=generated_batch_number,
        medicine_id=batch_in.medicine_id,
        manufacturer_id=batch_in.manufacturer_id,
        current_owner_id=batch_in.current_owner_id,
        quantity=batch_in.quantity,
        manufacture_date=batch_in.manufacture_date,
        expiry_date=batch_in.expiry_date,
        status="Created",
        qr_code_hash=qr_code,
        ipfs_hash=batch_in.ipfs_hash,
        smart_contract_address=batch_in.smart_contract_address
    )
    db.add(db_batch)
    db.commit()
    db.refresh(db_batch)

    if not db_batch.ipfs_hash:
        try:
            from ..ipfs import upload_json
            manifest = {
                "document_type": "SupplyChain D-App Batch Manifest",
                "batch_id": db_batch.id,
                "batch_number": db_batch.batch_number,
                "medicine_id": db_batch.medicine_id,
                "quantity": db_batch.quantity,
                "qr_code_hash": db_batch.qr_code_hash,
                "manufacture_date": db_batch.manufacture_date.isoformat() if db_batch.manufacture_date else None,
                "expiry_date": db_batch.expiry_date.isoformat() if db_batch.expiry_date else None,
                "created_at": datetime.datetime.utcnow().isoformat() + "Z",
            }
            real_cid = upload_json(manifest)
            db_batch.ipfs_hash = real_cid
            db.commit()
            db.refresh(db_batch)
        except Exception as e:
            logger = logging.getLogger("batch_routes")
            logger.warning(f"IPFS manifest upload failed for batch {db_batch.id}: {e}")

    # Record the initial Mint event in the application blockchain ledger.
    # Call the REAL SupplyChain.store_batch() contract function.
    # Production (Sepolia) enforces verified wallet + on-chain manufacturer
    # approval and uses the DB-backed idempotent sender; development falls back
    # to the legacy Ganache unlocked-account path.
    from ..blockchain.signer import require_configured_signer, SignerConfigurationError
    logger = logging.getLogger("batch_routes")
    try:
        signer = require_configured_signer()
    except SignerConfigurationError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="BLOCKCHAIN_SIGNER_NOT_CONFIGURED: routine signer is required in production.",
        )
    try:
        if signer is not None:
            from ..blockchain.blockchain import connect_to_sepolia, load_deployed_contract
            from ..services.chain_operations import store_batch as store_batch_op, to_receipt
            w3 = connect_to_sepolia()
            contract = load_deployed_contract(w3, allow_mock=False)
            result = store_batch_op(
                db, w3, contract, signer, current_user,
                db_batch.id, db_batch.batch_number,
                db_batch.medicine.code if db_batch.medicine else "",
                db_batch.quantity, db_batch.qr_code_hash, db_batch.ipfs_hash or "",
            )
            store_result = to_receipt(result, signer.address, contract.address)
        else:
            from ..blockchain.blockchain import store_batch
            store_result = store_batch(
                batch_id=db_batch.id,
                batch_number=db_batch.batch_number,
                medicine_code=db_batch.medicine.code if db_batch.medicine else "",
                quantity=db_batch.quantity,
                qr_code_value=db_batch.qr_code_hash,
                ipfs_hash=db_batch.ipfs_hash or "",
                from_private_key=None  # Ganache unlocked account
            )
        db_batch.blockchain_tx_hash = store_result["tx_hash"]
        db_batch.blockchain_registration_status = "SUCCESS"
        if not db_batch.smart_contract_address:
            db_batch.smart_contract_address = store_result.get("to_address")
        blockchain_tx = BlockchainTransaction(
            id=str(uuid.uuid4()),
            batch_id=db_batch.id,
            tx_hash=store_result["tx_hash"],
            from_address=store_result["from_address"],
            to_address=store_result["to_address"],
            action="Mint",
            block_number=store_result["block_number"],
            block_hash=store_result["block_hash"],
        )
        db.add(blockchain_tx)
        db.commit()
    except Exception as e:
        db_batch.blockchain_tx_hash = None
        db_batch.blockchain_registration_status = "FAILED"
        logger.error(f"Blockchain registration failed for batch {db_batch.id}: {e}")
        db.commit()
        return db_batch

    return db_batch

@router.put("/{id}", response_model=BatchResponse)
def update_batch(
    id: str,
    batch_in: BatchUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Update an existing batch.
    Requires authentication. Only the current owner (or Admin) may modify quantity/status.
    Ownership changes must go through the dedicated transfer endpoint.
    """
    db_batch = db.query(Batch).filter(Batch.id == id).first()
    if not db_batch:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Batch not found"
        )

    is_owner = db_batch.current_owner_id == current_user.id
    is_admin = current_user.role == "Admin"

    if not is_admin and not is_owner:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only update batches you currently own."
        )

    if batch_in.current_owner_id is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Use the batch transfer endpoint to change ownership."
        )

    if batch_in.batch_number is not None and batch_in.batch_number != db_batch.batch_number:
        existing_batch = db.query(Batch).filter(Batch.batch_number == batch_in.batch_number).first()
        if existing_batch:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Batch with this batch number already exists"
            )
        db_batch.batch_number = batch_in.batch_number
        db_batch.qr_code_hash = f"QR-BAT-{batch_in.batch_number}-{uuid.uuid4().hex[:8].upper()}"

    if batch_in.medicine_id is not None:
        med = db.query(Medicine).filter(Medicine.id == batch_in.medicine_id).first()
        if not med:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Medicine not found"
            )
        db_batch.medicine_id = batch_in.medicine_id

    if batch_in.manufacturer_id is not None:
        mfr = db.query(User).filter(User.id == batch_in.manufacturer_id).first()
        if not mfr or mfr.role != "Manufacturer":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid manufacturer"
            )
        db_batch.manufacturer_id = batch_in.manufacturer_id

    if batch_in.quantity is not None:
        if not is_admin and batch_in.quantity != db_batch.quantity:
            pass
        db_batch.quantity = batch_in.quantity
    if batch_in.manufacture_date is not None:
        db_batch.manufacture_date = batch_in.manufacture_date
    if batch_in.expiry_date is not None:
        db_batch.expiry_date = batch_in.expiry_date
    if batch_in.status is not None:
        db_batch.status = batch_in.status
    if batch_in.ipfs_hash is not None:
        db_batch.ipfs_hash = batch_in.ipfs_hash
    if batch_in.smart_contract_address is not None:
        db_batch.smart_contract_address = batch_in.smart_contract_address

    db.commit()
    db.refresh(db_batch)
    return db_batch

@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_batch(
    id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Delete a batch.
    Requires authentication.
    """
    db_batch = db.query(Batch).filter(Batch.id == id).first()
    if not db_batch:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Batch not found"
        )
    
    db.delete(db_batch)
    db.commit()
    return

# Batch Transfer APIs
class BatchTransferRequest(BaseModel):
    batch_id: Optional[str] = None
    batch_number: Optional[str] = None
    to_user_id: Optional[str] = None
    to_username: Optional[str] = None

def handle_batch_transfer(
    batch_in: BatchTransferRequest,
    db: Session,
    current_user: User
):
    # Resolve batch
    batch = None
    if batch_in.batch_id:
        batch = db.query(Batch).filter(Batch.id == batch_in.batch_id).first()
    elif batch_in.batch_number:
        batch = db.query(Batch).filter(Batch.batch_number == batch_in.batch_number).first()
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Must provide either batch_id or batch_number"
        )

    if not batch:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Batch not found"
        )

    # Resolve recipient
    recipient = None
    if batch_in.to_user_id:
        recipient = db.query(User).filter(User.id == batch_in.to_user_id).first()
    elif batch_in.to_username:
        recipient = db.query(User).filter(User.username == batch_in.to_username).first()
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Must provide either to_user_id or to_username"
        )

    if not recipient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recipient user not found"
        )

    # Check that caller is currently the owner of the batch
    if batch.current_owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You must be the current owner of the batch to transfer it"
        )

    # Prevent transferring to self
    if current_user.id == recipient.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot transfer batch to yourself"
        )

    # Validate transfer flow: Manufacturer -> Distributor -> Pharmacy -> Hospital
    sender_role = current_user.role
    recipient_role = recipient.role

    allowed = False
    if sender_role == "Manufacturer" and recipient_role == "Distributor":
        allowed = True
    elif sender_role == "Distributor" and recipient_role == "Pharmacy":
        allowed = True
    elif sender_role == "Pharmacy" and recipient_role == "Hospital":
        allowed = True

    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid transfer from role '{sender_role}' to role '{recipient_role}'. Supported sequence: Manufacturer -> Distributor -> Pharmacy -> Hospital."
        )

    old_owner_id = batch.current_owner_id

    # Create audit log
    audit_log = AuditLog(
        id=str(uuid.uuid4()),
        user_id=current_user.id,
        action="TransferBatch",
        table_name="batches",
        record_id=batch.id,
        old_value=old_owner_id,
        new_value=recipient.id
    )
    db.add(audit_log)

    # Create blockchain transaction record using REAL transfer_ownership()
    from ..blockchain.blockchain import (
        transfer_ownership,
        connect_to_ganache,
        connect_to_sepolia,
        load_deployed_contract,
    )
    from ..blockchain.signer import require_configured_signer, SignerConfigurationError
    from ..blockchain.wallet import resolve_blockchain_address
    try:
        signer = require_configured_signer()
    except SignerConfigurationError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="BLOCKCHAIN_SIGNER_NOT_CONFIGURED: routine signer is required in production.",
        )
    try:
        w3 = connect_to_sepolia() if signer is not None else connect_to_ganache()
        recipient_blockchain_address = resolve_blockchain_address(recipient, w3=w3)
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Recipient has no resolvable blockchain address: {str(e)}"
        )

    try:
        if signer is not None:
            # Production: enforce the signer is the current on-chain owner.
            from ..services.chain_operations import transfer_batch as transfer_op, to_receipt
            contract = load_deployed_contract(w3, allow_mock=False)
            result = transfer_op(
                db, w3, contract, signer, current_user,
                batch.id, recipient_blockchain_address,
            )
            transfer_result = to_receipt(result, signer.address, contract.address)
        else:
            transfer_result = transfer_ownership(
                batch_id=batch.id,
                new_owner_address=recipient_blockchain_address,
                from_private_key=None,  # Ganache unlocked account
                w3=w3
            )

        # Update local owner/status ONLY after blockchain confirmation
        batch.current_owner_id = recipient.id
        if recipient_role in ["Distributor", "Pharmacy"]:
            batch.status = "InTransit"
        elif recipient_role == "Hospital":
            batch.status = "Delivered"

        blockchain_tx = BlockchainTransaction(
            id=str(uuid.uuid4()),
            batch_id=batch.id,
            tx_hash=transfer_result["tx_hash"],
            from_address=transfer_result["from_address"],
            to_address=transfer_result["to_address"],
            action="Transfer",
            block_number=transfer_result["block_number"],
            block_hash=transfer_result["block_hash"],
        )
        db.add(blockchain_tx)

        # Create explicit transfer/shipment record
        db_transfer = BatchTransfer(
            batch_id=batch.id,
            sender_id=current_user.id,
            receiver_id=recipient.id,
            from_role=current_user.role,
            to_role=recipient.role,
            status="IN_TRANSIT",
            dispatched_at=datetime.datetime.utcnow(),
            quantity=batch.quantity,
            blockchain_tx_hash=transfer_result["tx_hash"],
        )
        db.add(db_transfer)

        db.commit()
        db.refresh(batch)
    except Exception as e:
        # Blockchain transfer failed — rollback DB changes
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Blockchain transfer failed: {str(e)}"
        )

    return {
        "message": "Batch transferred successfully",
        "batch": {
            "id": batch.id,
            "batch_number": batch.batch_number,
            "current_owner_id": batch.current_owner_id,
            "status": batch.status,
            "updated_at": batch.updated_at.isoformat() if batch.updated_at else None
        },
        "audit_log": {
            "id": audit_log.id,
            "action": audit_log.action,
            "old_value": audit_log.old_value,
            "new_value": audit_log.new_value,
            "timestamp": audit_log.timestamp.isoformat() if audit_log.timestamp else None
        },
        "blockchain_transaction": {
            "id": blockchain_tx.id,
            "tx_hash": blockchain_tx.tx_hash,
            "block_hash": blockchain_tx.block_hash,
            "from_address": blockchain_tx.from_address,
            "to_address": blockchain_tx.to_address,
            "action": blockchain_tx.action,
            "block_number": blockchain_tx.block_number,
            "timestamp": blockchain_tx.timestamp.isoformat() if blockchain_tx.timestamp else None
        }
    }

@router.post("/transfer")
def transfer_batch_batches(
    batch_in: BatchTransferRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return handle_batch_transfer(batch_in, db, current_user)

# Manufacturer approval / revocation endpoints
# Only Admin users can approve/revoke manufacturers

@router.post("/admin/approve-manufacturer")
def approve_manufacturer(
    manufacturer_address: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Prepare an offline owner-signed approveManufacturer transaction.

    Owner-only on-chain: the routine backend NEVER signs this. It returns an
    unsigned transaction for the offline owner wallet; the receipt is confirmed
    separately via /admin/owner-operation-receipt.
    """
    if current_user.role != "Admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Admin users can approve manufacturers"
        )

    from ..blockchain.blockchain import connect_to_sepolia, load_deployed_contract
    from ..blockchain.wallet import normalize_address
    from ..services.chain_operations import prepare_owner_operation

    try:
        address = normalize_address(manufacturer_address)
    except (ValueError, RuntimeError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid manufacturer wallet address."
        )

    w3 = connect_to_sepolia()
    contract = load_deployed_contract(w3, allow_mock=False)

    if contract.functions.approvedManufacturers(address).call():
        return {
            "approved": True,
            "previously_approved": True,
            "message": f"Manufacturer {address} is already approved",
        }

    prepared = prepare_owner_operation(
        contract, "approveManufacturer", [address], chain_id=w3.eth.chain_id
    )
    return {"approved": False, "previously_approved": False, **prepared}


@router.post("/admin/revoke-manufacturer")
def revoke_manufacturer(
    manufacturer_address: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Prepare an offline owner-signed revokeManufacturer transaction.

    Owner-only on-chain: the routine backend NEVER signs this.
    """
    if current_user.role != "Admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Admin users can revoke manufacturers"
        )

    from ..blockchain.blockchain import connect_to_sepolia, load_deployed_contract
    from ..blockchain.wallet import normalize_address
    from ..services.chain_operations import prepare_owner_operation

    try:
        address = normalize_address(manufacturer_address)
    except (ValueError, RuntimeError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid manufacturer wallet address."
        )

    w3 = connect_to_sepolia()
    contract = load_deployed_contract(w3, allow_mock=False)

    if not contract.functions.approvedManufacturers(address).call():
        return {
            "revoked": False,
            "previously_revoked": True,
            "message": f"Manufacturer {address} is not currently approved",
        }

    prepared = prepare_owner_operation(
        contract, "revokeManufacturer", [address], chain_id=w3.eth.chain_id
    )
    return {"revoked": False, "previously_revoked": False, **prepared}


@router.post("/admin/owner-operation-receipt")
def owner_operation_receipt(
    tx_hash: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Confirm an offline owner operation by its transaction receipt (Admin only)."""
    if current_user.role != "Admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Admin users can confirm owner operations"
        )
    from ..blockchain.blockchain import connect_to_sepolia
    from ..services.chain_operations import confirm_owner_receipt

    w3 = connect_to_sepolia()
    return confirm_owner_receipt(w3, tx_hash)

batch_router = APIRouter(prefix="/batch", tags=["Batch"])

@batch_router.post("/transfer")
def transfer_batch_batch(
    batch_in: BatchTransferRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return handle_batch_transfer(batch_in, db, current_user)


@router.get("/{batch_id}/timeline")
def get_batch_timeline(
    batch_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Return a real batch lifecycle timeline built from actual database records:
    - Batch creation
    - Blockchain transactions
    - Transfer/shipment records
    - Telemetry events
    - Redistribution requests
    - Audit log entries
    """
    batch = db.query(Batch).filter(Batch.id == batch_id).first()
    if not batch:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch not found")

    def build_timeline_for(b: Batch) -> list:
        events = []

        # 1. Manufactured / Created
        events.append({
            "event": "Manufactured",
            "timestamp": b.manufacture_date.isoformat() if b.manufacture_date else None,
            "actor": b.manufacturer.username if b.manufacturer else None,
            "details": f"Batch {b.batch_number} created. Quantity: {b.quantity}. Status: {b.status}.",
            "source": "database"
        })

        # 2. Blockchain registration events
        for tx in sorted(b.blockchain_transactions, key=lambda x: x.timestamp or datetime.datetime.min):
            events.append({
                "event": tx.action,
                "timestamp": tx.timestamp.isoformat() if tx.timestamp else None,
                "actor": tx.from_address,
                "details": f"Tx: {tx.tx_hash}. Block: {tx.block_number}.",
                "source": "blockchain"
            })

        # 3. Transfer/shipment records
        transfers = db.query(BatchTransfer).filter(BatchTransfer.batch_id == b.id).order_by(BatchTransfer.dispatched_at.asc(), BatchTransfer.created_at.asc()).all()
        for transfer in transfers:
            if transfer.dispatched_at:
                events.append({
                    "event": f"Dispatched ({transfer.from_role or 'Unknown'} → {transfer.to_role or 'Unknown'})",
                    "timestamp": transfer.dispatched_at.isoformat(),
                    "actor": transfer.sender.username if transfer.sender else transfer.sender_id,
                    "details": f"From: {transfer.from_location or 'N/A'}. To: {transfer.to_location or 'N/A'}. Quantity: {transfer.quantity or 'N/A'}. Tx: {transfer.blockchain_tx_hash or 'N/A'}.",
                    "source": "transfer"
                })
            if transfer.received_at:
                events.append({
                    "event": f"Received by {transfer.to_role or 'Unknown'}",
                    "timestamp": transfer.received_at.isoformat(),
                    "actor": transfer.receiver.username if transfer.receiver else transfer.receiver_id,
                    "details": f"From: {transfer.from_location or 'N/A'}. To: {transfer.to_location or 'N/A'}. Status: {transfer.status}.",
                    "source": "transfer"
                })
            if transfer.current_temperature is not None or transfer.current_humidity is not None:
                events.append({
                    "event": f"Transfer Conditions ({transfer.status})",
                    "timestamp": transfer.received_at.isoformat() if transfer.received_at else transfer.dispatched_at.isoformat() if transfer.dispatched_at else None,
                    "actor": transfer.sender.username if transfer.sender else transfer.sender_id,
                    "details": f"Temp: {transfer.current_temperature}°C, Humidity: {transfer.current_humidity}%. Cold-chain: {transfer.cold_chain_status or 'N/A'}.",
                    "source": "transfer"
                })

        # 4. Redistribution requests
        for req in sorted(b.redistribution_requests, key=lambda x: x.created_at or datetime.datetime.min):
            events.append({
                "event": f"Redistribution {req.status}",
                "timestamp": req.created_at.isoformat() if req.created_at else None,
                "actor": req.requesting_hospital.username if req.requesting_hospital else None,
                "details": f"Requested {req.requested_quantity} units to {req.target_hospital.username if req.target_hospital else req.target_hospital_id}. Reason: {req.reason or 'N/A'}",
                "source": "database"
            })
            if req.dispatched_at:
                events.append({
                    "event": "Redistribution Dispatched",
                    "timestamp": req.dispatched_at.isoformat(),
                    "actor": req.requesting_hospital.username if req.requesting_hospital else None,
                    "details": f"Dispatched to {req.target_hospital.username if req.target_hospital else req.target_hospital_id}.",
                    "source": "database"
                })
            if req.received_at:
                events.append({
                    "event": "Redistribution Received",
                    "timestamp": req.received_at.isoformat(),
                    "actor": req.target_hospital.username if req.target_hospital else None,
                    "details": f"Received by {req.target_hospital.username if req.target_hospital else req.target_hospital_id}.",
                    "source": "database"
                })

        # 5. Telemetry events
        telemetries = sorted(b.telemetries, key=lambda x: x.timestamp or datetime.datetime.min)
        if telemetries:
            shown_telemetry = []
            if len(telemetries) <= 5:
                shown_telemetry = telemetries
            else:
                shown_telemetry = [telemetries[0], telemetries[-1]]
                for t in telemetries[1:-1]:
                    medicine = b.medicine
                    if medicine:
                        temp_breach = t.temperature < medicine.min_temp or t.temperature > medicine.max_temp
                        hum_breach = t.humidity < medicine.min_humidity or t.humidity > medicine.max_humidity
                        if temp_breach or hum_breach:
                            shown_telemetry.append(t)

            for t in shown_telemetry:
                medicine = b.medicine
                status = "UNKNOWN"
                if medicine:
                    temp_ok = medicine.min_temp <= t.temperature <= medicine.max_temp
                    hum_ok = medicine.min_humidity <= t.humidity <= medicine.max_humidity
                    if temp_ok and hum_ok:
                        status = "SAFE"
                    else:
                        status = "UNSAFE"
                events.append({
                    "event": f"Telemetry: {status}",
                    "timestamp": t.timestamp.isoformat() if t.timestamp else None,
                    "actor": t.device_id,
                    "details": f"Temp: {t.temperature}°C, Humidity: {t.humidity}%. Status: {status}. Sensor: {t.sensor_status or 'OK'}.",
                    "source": "telemetry"
                })

        # 6. Audit log entries related to this batch
        audit_entries = db.query(AuditLog).filter(
            AuditLog.table_name == "batches",
            AuditLog.record_id == b.id
        ).order_by(AuditLog.timestamp.asc()).all()
        for entry in audit_entries:
            events.append({
                "event": entry.action,
                "timestamp": entry.timestamp.isoformat() if entry.timestamp else None,
                "actor": entry.user.username if entry.user else None,
                "details": entry.new_value or entry.old_value or "No details",
                "source": "audit"
            })

        return events

    timeline = build_timeline_for(batch)

    # If this batch has a parent, include parent's timeline events too
    if batch.parent_batch_id:
        parent_batch = db.query(Batch).filter(Batch.id == batch.parent_batch_id).first()
        if parent_batch:
            parent_events = build_timeline_for(parent_batch)
            for evt in parent_events:
                evt["source"] = f"parent:{evt.get('source', 'unknown')}"
            timeline = parent_events + timeline
            timeline.sort(key=lambda x: (x["timestamp"] is None, x["timestamp"] or ""))

    return {
        "batch_id": batch.id,
        "batch_number": batch.batch_number,
        "medicine_name": batch.medicine.name if batch.medicine else "Unknown",
        "current_status": batch.status,
        "current_owner": batch.current_owner.username if batch.current_owner else None,
        "parent_batch_id": batch.parent_batch_id,
        "timeline": timeline
    }

from ..services.batch_spoilage_prediction import predict_batch

@router.get("/{batch_id}/spoilage-prediction", response_model=BatchSpoilagePredictionResponse)
def get_batch_spoilage_prediction(
    batch_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Experimental spoilage prediction for a batch.
    Returns read-only prediction result without modifying batch state.
    """
    batch = db.query(Batch).filter(Batch.id == batch_id).first()
    if not batch:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch not found")
    if not _user_can_track(current_user, batch):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized for this batch")
    return predict_batch(db, batch_id)


from ..ml.explainability import explain_batch_prediction

@router.get("/{batch_id}/spoilage-explanation")
def get_batch_spoilage_explanation(
    batch_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Experimental spoilage prediction explanation for a batch.
    Returns read-only explanation data without modifying batch state.
    """
    batch = db.query(Batch).filter(Batch.id == batch_id).first()
    if not batch:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch not found")
    if not _user_can_track(current_user, batch):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized for this batch")
    base = predict_batch(db, batch_id)
    return explain_batch_prediction(base)
