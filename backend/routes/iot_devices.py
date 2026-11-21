import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List

from ..database import get_db
from ..models import IoTDevice, User, Batch
from ..schemas import IoTDeviceCreate, IoTDeviceUpdate, IoTDeviceResponse
from ..auth.dependencies import get_current_user

router = APIRouter(prefix="/iot-devices", tags=["IoT Devices"])


@router.post("", response_model=IoTDeviceResponse, status_code=status.HTTP_201_CREATED)
def register_iot_device(
    device_in: IoTDeviceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Register a new DHT11/ESP32 IoT device.
    device_id must be unique. manufacturer_id must reference an existing User.
    If batch_id is supplied, the Batch must exist.
    """
    existing = db.query(IoTDevice).filter(IoTDevice.device_id == device_in.device_id).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"IoT device with device_id '{device_in.device_id}' already exists."
        )

    manufacturer = db.query(User).filter(User.id == device_in.manufacturer_id).first()
    if not manufacturer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Manufacturer with id '{device_in.manufacturer_id}' not found."
        )

    if device_in.batch_id is not None:
        batch = db.query(Batch).filter(Batch.id == device_in.batch_id).first()
        if not batch:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Batch with id '{device_in.batch_id}' not found."
            )

    db_device = IoTDevice(
        id=str(uuid.uuid4()),
        device_id=device_in.device_id,
        device_name=device_in.device_name,
        device_type=device_in.device_type,
        sensor_type=device_in.sensor_type,
        batch_id=device_in.batch_id,
        facility_id=device_in.facility_id,
        manufacturer_id=device_in.manufacturer_id,
        status=device_in.status,
        location=device_in.location,
        last_seen=device_in.last_seen,
        last_temperature=device_in.last_temperature,
        last_humidity=device_in.last_humidity
    )
    db.add(db_device)
    db.commit()
    db.refresh(db_device)
    return db_device


@router.get("", response_model=List[IoTDeviceResponse])
def get_iot_devices(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Return all registered IoT devices.
    """
    return db.query(IoTDevice).all()


@router.get("/batch/{batch_id}", response_model=List[IoTDeviceResponse])
def get_iot_devices_by_batch(
    batch_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Return all IoT devices linked to a specific batch.
    Returns an empty list if no devices are linked.
    """
    return db.query(IoTDevice).filter(IoTDevice.batch_id == batch_id).all()


@router.get("/{device_id}", response_model=IoTDeviceResponse)
def get_iot_device(
    device_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Retrieve one IoT device by its public device_id (e.g. DHT11-001).
    """
    db_device = db.query(IoTDevice).filter(IoTDevice.device_id == device_id).first()
    if not db_device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"IoT device '{device_id}' not found."
        )
    return db_device


@router.patch("/{device_id}", response_model=IoTDeviceResponse)
def update_iot_device(
    device_id: str,
    device_in: IoTDeviceUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Partially update an existing IoT device by its public device_id.
    device_id and id (primary key) cannot be changed through this endpoint.
    """
    db_device = db.query(IoTDevice).filter(IoTDevice.device_id == device_id).first()
    if not db_device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"IoT device '{device_id}' not found."
        )

    if device_in.manufacturer_id is not None:
        manufacturer = db.query(User).filter(User.id == device_in.manufacturer_id).first()
        if not manufacturer:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Manufacturer with id '{device_in.manufacturer_id}' not found."
            )
        db_device.manufacturer_id = device_in.manufacturer_id

    if device_in.batch_id is not None:
        batch = db.query(Batch).filter(Batch.id == device_in.batch_id).first()
        if not batch:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Batch with id '{device_in.batch_id}' not found."
            )
        db_device.batch_id = device_in.batch_id

    if device_in.device_name is not None:
        db_device.device_name = device_in.device_name
    if device_in.device_type is not None:
        db_device.device_type = device_in.device_type
    if device_in.sensor_type is not None:
        db_device.sensor_type = device_in.sensor_type
    if device_in.facility_id is not None:
        db_device.facility_id = device_in.facility_id
    if device_in.status is not None:
        db_device.status = device_in.status
    if device_in.location is not None:
        db_device.location = device_in.location
    if device_in.last_seen is not None:
        db_device.last_seen = device_in.last_seen
    if device_in.last_temperature is not None:
        db_device.last_temperature = device_in.last_temperature
    if device_in.last_humidity is not None:
        db_device.last_humidity = device_in.last_humidity

    db.commit()
    db.refresh(db_device)
    return db_device


@router.post("/{device_id}/bind-batch", response_model=IoTDeviceResponse)
def bind_device_to_batch(
    device_id: str,
    batch_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Bind an existing IoT device to a medicine batch.
    Only the owning Manufacturer or an Admin may bind a device.
    The batch must belong to the current user (or any batch if Admin).
    """
    db_device = db.query(IoTDevice).filter(IoTDevice.device_id == device_id).first()
    if not db_device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"IoT device '{device_id}' not found."
        )

    if current_user.role != "Admin" and db_device.manufacturer_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to bind this IoT device."
        )

    batch = db.query(Batch).filter(Batch.id == batch_id).first()
    if not batch:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Batch with id '{batch_id}' not found."
        )

    if current_user.role != "Admin" and batch.manufacturer_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only bind devices to your own batches."
        )

    db_device.batch_id = batch_id
    db.commit()
    db.refresh(db_device)
    return db_device


@router.delete("/{device_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_iot_device(
    device_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Delete an IoT device by its public device_id.
    Only the owning Manufacturer or an Admin may delete.
    """
    db_device = db.query(IoTDevice).filter(IoTDevice.device_id == device_id).first()
    if not db_device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"IoT device '{device_id}' not found."
        )

    if current_user.role != "Admin" and db_device.manufacturer_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to delete this IoT device."
        )

    db.delete(db_device)
    db.commit()
    return
