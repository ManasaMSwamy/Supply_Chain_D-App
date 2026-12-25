import datetime
import logging
import time
import uuid
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List, Dict, Any

from ..database import get_db
from ..models import Telemetry, Batch, Medicine, Alert, User
from ..schemas import TelemetryCreate, TelemetryResponse
from ..services.iot_service import IoTService
from ..auth.dependencies import get_current_user

router = APIRouter(prefix="/telemetry", tags=["IoT Telemetry"])
logger = logging.getLogger("telemetry")


def _utc_iso(timestamp: datetime.datetime | None) -> str | None:
    """Serialize the UTC-naive database timestamp as an explicit ISO-8601 UTC value."""
    if timestamp is None:
        return None
    return timestamp.replace(tzinfo=datetime.timezone.utc).isoformat().replace("+00:00", "Z")


def _user_can_track(user: User, batch: Batch) -> bool:
    if user.role == "Admin":
        return True
    if user.role == "Manufacturer":
        return batch.manufacturer_id == user.id or batch.current_owner_id == user.id
    if user.role == "Distributor":
        return batch.current_owner_id == user.id
    if user.role == "Pharmacy":
        return batch.current_owner_id == user.id
    if user.role == "Hospital":
        return batch.current_owner_id == user.id
    return False

@router.post("", status_code=status.HTTP_201_CREATED)
def create_telemetry(
    telemetry_in: TelemetryCreate,
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """
    Ingest a new telemetry reading from an IoT sensor (like DHT11 + Arduino + ESP8266).
    Automatically:
    - Stores the telemetry reading in MySQL/DB.
    - Triggers Scikit-Learn AI predictions (spoilage probability, expiry risk).
    - Checks safety thresholds and raises alerts.
    - Pins a detailed telemetry log manifest to IPFS.
    - Records the cryptographic telemetry hash on the blockchain.
    """
    try:
        result = IoTService.process_device_reading(
            db=db,
            batch_id=telemetry_in.batch_id,
            temperature=telemetry_in.temperature,
            humidity=telemetry_in.humidity,
            device_id=telemetry_in.device_id,
            gps_latitude=telemetry_in.gps_latitude,
            gps_longitude=telemetry_in.gps_longitude,
            sensor_status=telemetry_in.sensor_status
        )
        return result
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process telemetry reading: {str(e)}"
        )

@router.get("/device/{device_id}/latest")
def get_latest_telemetry_for_device(
    device_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Return the single most-recent telemetry reading for a given device_id.
    Returns 404 if no readings exist yet or the user is not authorized for the associated batch.
    Used by the Manufacturer Dashboard to display live DHT11 readings.
    """
    reading = (
        db.query(Telemetry)
        .filter(Telemetry.device_id == device_id)
        .order_by(Telemetry.timestamp.desc())
        .first()
    )
    if not reading:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No telemetry found for device '{device_id}'."
        )
    batch = db.query(Batch).filter(Batch.id == reading.batch_id).first()
    if not batch or not _user_can_track(current_user, batch):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No telemetry found for device."
        )
    return {
        "id":          reading.id,
        "batch_id":    reading.batch_id,
        "device_id":   reading.device_id,
        "temperature": reading.temperature,
        "humidity":    reading.humidity,
        "gps_latitude": reading.gps_latitude,
        "gps_longitude": reading.gps_longitude,
        "sensor_status": reading.sensor_status,
        "timestamp":   _utc_iso(reading.timestamp),
    }


@router.get("/latest", response_model=List[Dict[str, Any]])
def get_latest_telemetry_for_all_batches(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Return the single most-recent telemetry reading for every batch that has telemetry.
    Includes batch number, medicine name, device ID, GPS, temperature, humidity,
    timestamp, and cold-chain status.
    Results are filtered by user role.
    """
    latest_per_batch_subq = (
        db.query(
            Telemetry.batch_id,
            func.max(Telemetry.timestamp).label("max_ts")
        )
        .group_by(Telemetry.batch_id)
        .subquery()
    )

    readings = (
        db.query(Telemetry, Batch, Medicine)
        .join(Batch, Telemetry.batch_id == Batch.id)
        .join(Medicine, Batch.medicine_id == Medicine.id)
        .join(
            latest_per_batch_subq,
            (Telemetry.batch_id == latest_per_batch_subq.c.batch_id) &
            (Telemetry.timestamp == latest_per_batch_subq.c.max_ts),
        )
        .all()
    )

    results = []
    for telemetry, batch, medicine in readings:
        if not _user_can_track(current_user, batch):
            continue
        temp = telemetry.temperature
        hum = telemetry.humidity
        temp_ok = temp is not None and medicine.min_temp <= temp <= medicine.max_temp
        hum_ok = hum is not None and medicine.min_humidity <= hum <= medicine.max_humidity

        if temp is None or hum is None:
            cold_chain_status = "NO TELEMETRY"
        elif not temp_ok or not hum_ok:
            cold_chain_status = "UNSAFE"
        else:
            cold_chain_status = "SAFE"

        results.append({
            "id": telemetry.id,
            "batch_id": batch.id,
            "batch_number": batch.batch_number,
            "medicine_name": medicine.name,
            "device_id": telemetry.device_id,
            "temperature": temp,
            "humidity": hum,
            "gps_latitude": telemetry.gps_latitude,
            "gps_longitude": telemetry.gps_longitude,
            "timestamp": _utc_iso(telemetry.timestamp),
            "sensor_status": telemetry.sensor_status,
            "cold_chain_status": cold_chain_status,
            "temperature_min": medicine.min_temp,
            "temperature_max": medicine.max_temp,
            "humidity_min": medicine.min_humidity,
            "humidity_max": medicine.max_humidity,
        })

    return results


@router.get("/{batch_id}", response_model=List[TelemetryResponse])
def get_telemetry_for_batch(
    batch_id: str,
    limit: int = Query(500, ge=1, le=5000),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Retrieve telemetry history for a specific batch.
    Requires authentication and batch access.
    """
    batch = db.query(Batch).filter(Batch.id == batch_id).first()
    if not batch:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Batch with ID {batch_id} not found."
        )
    if not _user_can_track(current_user, batch):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this batch."
        )
    
    start = time.monotonic()
    rows = db.query(Telemetry).filter(Telemetry.batch_id == batch_id).order_by(Telemetry.timestamp.desc()).offset(offset).limit(limit).all()
    elapsed = time.monotonic() - start
    logger.info(
        f"telemetry batch={batch_id} user={current_user.username} role={current_user.role} "
        f"limit={limit} offset={offset} returned_count={len(rows)} duration_ms={elapsed * 1000:.1f}"
    )
    return rows

# force reload
