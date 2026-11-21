from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List

from ..database import get_db
from ..schemas.schemas import AlertResponse
from ..services.alert_service import AlertService
from ..auth.dependencies import get_current_user
from ..models import User, Alert, Medicine, Batch

router = APIRouter(prefix="/alerts", tags=["System Alerts"])

def _alert_response(alert):
    telemetry, batch = alert.telemetry, alert.batch
    medicine = batch.medicine if batch else None
    return {
        "id": alert.id,
        "batch_id": alert.batch_id,
        "telemetry_id": alert.telemetry_id,
        "type": alert.type,
        "severity": alert.severity,
        "message": alert.message,
        "status": alert.status,
        "timestamp": alert.timestamp,
        "medicine_name": medicine.name if medicine else None,
        "temperature": telemetry.temperature if telemetry else None,
        "humidity": telemetry.humidity if telemetry else None,
        "device_id": telemetry.device_id if telemetry else None,
        "gps_latitude": telemetry.gps_latitude if telemetry else None,
        "gps_longitude": telemetry.gps_longitude if telemetry else None,
        "allowed_temperature_min": medicine.min_temp if medicine else None,
        "allowed_temperature_max": medicine.max_temp if medicine else None,
        "allowed_humidity_min": medicine.min_humidity if medicine else None,
        "allowed_humidity_max": medicine.max_humidity if medicine else None,
    }

def _filter_alerts_by_role(db: Session, current_user: User):
    if current_user.role == "Admin":
        return db.query(Alert)
    return db.query(Alert).join(Batch, Alert.batch_id == Batch.id).filter(
        (Batch.manufacturer_id == current_user.id) |
        (Batch.current_owner_id == current_user.id)
    )

@router.get("", response_model=List[AlertResponse])
def get_all_alerts(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get alerts visible to the current user.
    - Admin: all alerts
    - Others: alerts for batches they manufacture or own
    Requires authentication.
    """
    query = _filter_alerts_by_role(db, current_user)
    return [_alert_response(alert) for alert in query.order_by(Alert.timestamp.desc()).offset(skip).limit(limit).all()]

@router.get("/active", response_model=List[AlertResponse])
def get_active_alerts(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get active alerts visible to the current user.
    - Admin: all active alerts
    - Others: active alerts for batches they manufacture or own
    Requires authentication.
    """
    query = _filter_alerts_by_role(db, current_user).filter(Alert.status == "Active")
    return [_alert_response(alert) for alert in query.order_by(Alert.timestamp.desc()).offset(skip).limit(limit).all()]

@router.put("/{alert_id}/resolve", response_model=AlertResponse)
def resolve_alert(
    alert_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Mark an alert as resolved. Requires authentication.
    Users can only resolve alerts for batches they are authorized to view.
    """
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found")
    
    if current_user.role != "Admin":
        batch = db.query(Batch).filter(Batch.id == alert.batch_id).first()
        if not batch or (batch.manufacturer_id != current_user.id and batch.current_owner_id != current_user.id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to resolve this alert")
    
    return _alert_response(AlertService.close_or_resolve_alert(db, alert_id=alert_id))

@router.put("/{alert_id}/acknowledge", response_model=AlertResponse)
def acknowledge_alert(
    alert_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Mark an alert as acknowledged. Requires authentication.
    Users can only acknowledge alerts for batches they are authorized to view.
    """
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found")
    
    if current_user.role != "Admin":
        batch = db.query(Batch).filter(Batch.id == alert.batch_id).first()
        if not batch or (batch.manufacturer_id != current_user.id and batch.current_owner_id != current_user.id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to acknowledge this alert")
    
    return _alert_response(AlertService.acknowledge_alert(db, alert_id=alert_id))
