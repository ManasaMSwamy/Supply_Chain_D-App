from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func
from datetime import datetime, timezone
from typing import Any, Optional
import logging
import time

from ..database import get_db
from ..models import Batch, Medicine, User, BatchTransfer, Telemetry
from ..schemas import BatchResponse
from ..auth.dependencies import get_current_user

router = APIRouter(prefix="/tracking", tags=["Tracking"])

logger = logging.getLogger("tracking")


def _utc_iso(timestamp: datetime | None) -> str | None:
    if timestamp is None:
        return None
    return timestamp.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")


def _user_can_track(user: User, batch: Batch, participated_ids: set[str] | None = None) -> bool:
    if user.role == "Admin":
        return True
    if batch.manufacturer_id == user.id or batch.current_owner_id == user.id:
        return True
    # Custody-chain participants (sender or receiver of any transfer of this
    # batch) keep tracking visibility even after ownership has moved on.
    if participated_ids and batch.id in participated_ids:
        return True
    return False


def _participated_batch_ids(db: Session, user: User) -> set[str]:
    """Batch ids where the user took part in custody as sender or receiver."""
    rows = (
        db.query(BatchTransfer.batch_id)
        .filter(
            (BatchTransfer.sender_id == user.id)
            | (BatchTransfer.receiver_id == user.id)
        )
        .distinct()
        .all()
    )
    return {row[0] for row in rows}


def _latest_transfer(batch: Batch) -> Optional[BatchTransfer]:
    transfers = sorted(
        batch.transfers,
        key=lambda t: (t.dispatched_at or datetime.min, t.created_at or datetime.min),
        reverse=True,
    )
    return transfers[0] if transfers else None


def _user_location(user: User | None) -> str | None:
    """Build a human-readable location string from a User's organisation/address fields.

    The BatchTransfer columns ``from_location`` / ``to_location`` are NULL in the
    database, so we derive them from the actual sender / receiver users instead of
    returning None.
    """
    if user is None:
        return None
    parts: list[str] = []
    if user.organization_name:
        parts.append(user.organization_name)
    if user.address:
        parts.append(user.address)
    if user.city:
        parts.append(user.city)
    if user.state:
        parts.append(user.state)
    if user.country:
        parts.append(user.country)
    return ", ".join(parts) if parts else user.username if user else None


def _latest_telemetry(batch: Batch) -> Optional[Telemetry]:
    readings = sorted(batch.telemetries, key=lambda t: t.timestamp or datetime.min, reverse=True)
    return readings[0] if readings else None


def _serialize_batch_tracking(batch: Batch, current_user: User) -> dict[str, Any]:
    medicine = batch.medicine
    latest_t = _latest_telemetry(batch)
    latest_tr = _latest_transfer(batch)

    temp = latest_t.temperature if latest_t else None
    hum = latest_t.humidity if latest_t else None
    ts = _utc_iso(latest_t.timestamp) if latest_t else None
    gps = None
    if latest_t and latest_t.gps_latitude is not None and latest_t.gps_longitude is not None:
        gps = {
            "latitude": latest_t.gps_latitude,
            "longitude": latest_t.gps_longitude,
        }

    if temp is None or hum is None or medicine is None:
        cold_chain_status = "NO TELEMETRY"
    else:
        temp_ok = medicine.min_temp <= temp <= medicine.max_temp
        hum_ok = medicine.min_humidity <= hum <= medicine.max_humidity
        cold_chain_status = "SAFE" if (temp_ok and hum_ok) else "UNSAFE"

    return {
        "id": batch.id,
        "batch_number": batch.batch_number,
        "medicine_name": medicine.name if medicine else "Unknown",
        "status": batch.status,
        "current_owner_id": batch.current_owner_id,
        "current_owner": batch.current_owner.username if batch.current_owner else None,
        "quantity": batch.quantity,
        "created_at": _utc_iso(batch.created_at),
        "latest_transfer": {
            "id": latest_tr.id if latest_tr else None,
            "from_role": latest_tr.from_role if latest_tr else None,
            "to_role": latest_tr.to_role if latest_tr else None,
            "from_location": _user_location(latest_tr.sender) if latest_tr else None,
            "to_location": _user_location(latest_tr.receiver) if latest_tr else None,
            "status": latest_tr.status if latest_tr else None,
            "dispatched_at": _utc_iso(latest_tr.dispatched_at) if latest_tr else None,
            "received_at": _utc_iso(latest_tr.received_at) if latest_tr else None,
            "sender_id": latest_tr.sender_id if latest_tr else None,
            "receiver_id": latest_tr.receiver_id if latest_tr else None,
            "sender": latest_tr.sender.username if latest_tr and latest_tr.sender else None,
            "receiver": latest_tr.receiver.username if latest_tr and latest_tr.receiver else None,
            "current_temperature": latest_tr.current_temperature if latest_tr else None,
            "current_humidity": latest_tr.current_humidity if latest_tr else None,
            "cold_chain_status": latest_tr.cold_chain_status if latest_tr else cold_chain_status,
        } if latest_tr else None,
        "latest_telemetry": {
            "temperature": temp,
            "humidity": hum,
            "timestamp": ts,
            "device_id": latest_t.device_id if latest_t else None,
            "sensor_status": latest_t.sensor_status if latest_t else None,
            "gps": gps,
        } if latest_t else None,
        "cold_chain_status": cold_chain_status,
        "allowed_temperature": f"{medicine.min_temp}-{medicine.max_temp} °C" if medicine else "N/A",
        "allowed_humidity": f"{medicine.min_humidity}-{medicine.max_humidity} %" if medicine else "N/A",
        "can_track": _user_can_track(current_user, batch),
    }


@router.get("", response_model=list[dict[str, Any]])
def list_trackable_batches(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role not in ("Admin", "Manufacturer", "Distributor", "Pharmacy", "Hospital"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tracking is not available for your role",
        )

    if current_user.role == "Admin":
        batches = db.query(Batch).all()
    else:
        participated = _participated_batch_ids(db, current_user)
        batches = (
            db.query(Batch)
            .filter(
                (Batch.manufacturer_id == current_user.id)
                | (Batch.current_owner_id == current_user.id)
                | (Batch.id.in_(participated))
            )
            .all()
        )
        return [
            _serialize_batch_tracking(b, current_user)
            for b in batches
            if _user_can_track(current_user, b, participated)
        ]

    return [_serialize_batch_tracking(b, current_user) for b in batches if _user_can_track(current_user, b)]


@router.get("/{batch_id}", response_model=dict[str, Any])
def get_batch_tracking(
    batch_id: str,
    limit: int = Query(500, ge=1, le=5000),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role not in ("Admin", "Manufacturer", "Distributor", "Pharmacy", "Hospital"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tracking is not available for your role",
        )

    batch = (
        db.query(Batch)
        .options(joinedload(Batch.current_owner), joinedload(Batch.manufacturer))
        .filter(Batch.id == batch_id)
        .first()
    )
    if not batch:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch not found")

    participated = _participated_batch_ids(db, current_user)
    if not _user_can_track(current_user, batch, participated):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not have access to track this batch")

    medicine = batch.medicine

    transfers = (
        db.query(BatchTransfer)
        .options(joinedload(BatchTransfer.sender), joinedload(BatchTransfer.receiver))
        .filter(BatchTransfer.batch_id == batch_id)
        .order_by(BatchTransfer.dispatched_at.asc(), BatchTransfer.created_at.asc(), BatchTransfer.id.asc())
        .offset(offset)
        .limit(limit)
        .all()
    )

    telemetries = (
        db.query(Telemetry)
        .filter(Telemetry.batch_id == batch_id)
        .order_by(Telemetry.timestamp.asc(), Telemetry.created_at.asc(), Telemetry.id.asc())
        .offset(offset)
        .limit(limit)
        .all()
    )

    # Genuine latest telemetry (independent of paginated slice)
    latest_telemetry = (
        db.query(Telemetry)
        .filter(Telemetry.batch_id == batch_id)
        .order_by(Telemetry.timestamp.desc(), Telemetry.created_at.desc(), Telemetry.id.desc())
        .first()
    )

    # Genuine latest transfer (independent of paginated slice)
    latest_transfer = (
        db.query(BatchTransfer)
        .filter(BatchTransfer.batch_id == batch_id)
        .order_by(BatchTransfer.dispatched_at.desc(), BatchTransfer.created_at.desc(), BatchTransfer.id.desc())
        .first()
    )

    start = time.monotonic()

    temp = latest_telemetry.temperature if latest_telemetry else None
    hum = latest_telemetry.humidity if latest_telemetry else None

    if temp is None or hum is None or medicine is None:
        cold_chain_status = "NO TELEMETRY"
    else:
        temp_ok = medicine.min_temp <= temp <= medicine.max_temp
        hum_ok = medicine.min_humidity <= hum <= medicine.max_humidity
        cold_chain_status = "SAFE" if (temp_ok and hum_ok) else "UNSAFE"

    telemetry_history = []
    for t in telemetries:
        t_temp = t.temperature
        t_hum = t.humidity
        if t_temp is None or t_hum is None or medicine is None:
            t_status = "NO TELEMETRY"
        else:
            t_temp_ok = medicine.min_temp <= t_temp <= medicine.max_temp
            t_hum_ok = medicine.min_humidity <= t_hum <= medicine.max_humidity
            t_status = "SAFE" if (t_temp_ok and t_hum_ok) else "UNSAFE"
        telemetry_history.append({
            "id": t.id,
            "temperature": t_temp,
            "humidity": t_hum,
            "timestamp": _utc_iso(t.timestamp),
            "device_id": t.device_id,
            "sensor_status": t.sensor_status,
            "gps_latitude": t.gps_latitude,
            "gps_longitude": t.gps_longitude,
            "status": t_status,
        })

    violations = [t for t in telemetry_history if t["status"] == "UNSAFE"]
    latest_violation = violations[-1] if violations else None

    transfer_history = []
    for tr in transfers:
        transfer_history.append({
            "id": tr.id,
            "from_role": tr.from_role,
            "to_role": tr.to_role,
            "from_location": _user_location(tr.sender),
            "to_location": _user_location(tr.receiver),
            "status": tr.status,
            "dispatched_at": _utc_iso(tr.dispatched_at),
            "received_at": _utc_iso(tr.received_at),
            "sender": tr.sender.username if tr.sender else None,
            "receiver": tr.receiver.username if tr.receiver else None,
            "current_temperature": tr.current_temperature,
            "current_humidity": tr.current_humidity,
            "cold_chain_status": tr.cold_chain_status,
            "blockchain_tx_hash": tr.blockchain_tx_hash,
        })

    elapsed = time.monotonic() - start
    logger.info(
        f"tracking batch={batch_id} user={current_user.username} role={current_user.role} "
        f"limit={limit} offset={offset} telemetry_count={len(telemetries)} "
        f"transfer_count={len(transfers)} duration_ms={elapsed * 1000:.1f}"
    )

    return {
        "batch_id": batch.id,
        "batch_number": batch.batch_number,
        "medicine_name": medicine.name if medicine else "Unknown",
        "quantity": batch.quantity,
        "status": batch.status,
        "current_owner": batch.current_owner.username if batch.current_owner else None,
        "manufacturer": batch.manufacturer.username if batch.manufacturer else None,
        "cold_chain_status": cold_chain_status,
        "latest_telemetry": {
            "temperature": temp,
            "humidity": hum,
            "timestamp": _utc_iso(latest_telemetry.timestamp) if latest_telemetry else None,
            "device_id": latest_telemetry.device_id if latest_telemetry else None,
            "sensor_status": latest_telemetry.sensor_status if latest_telemetry else None,
            "gps": {
                "latitude": latest_telemetry.gps_latitude,
                "longitude": latest_telemetry.gps_longitude,
            } if latest_telemetry and latest_telemetry.gps_latitude is not None and latest_telemetry.gps_longitude is not None else None,
        } if latest_telemetry else None,
        "allowed_temperature": f"{medicine.min_temp}-{medicine.max_temp} °C" if medicine else "N/A",
        "allowed_humidity": f"{medicine.min_humidity}-{medicine.max_humidity} %" if medicine else "N/A",
        "telemetry_history": telemetry_history,
        "transfer_history": transfer_history,
        "total_telemetry_readings": db.query(func.count(Telemetry.id)).filter(Telemetry.batch_id == batch_id).scalar() or 0,
        "violation_count": len(violations),
        "latest_violation": latest_violation,
        "current_stage": latest_transfer.to_role if latest_transfer else "Manufacturer",
        "current_status": latest_transfer.status if latest_transfer else batch.status,
    }
