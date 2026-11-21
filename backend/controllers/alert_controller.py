from sqlalchemy.orm import Session
from fastapi import HTTPException, status
from ..models.models import Alert

class AlertController:
    @staticmethod
    def get_active_alerts(db: Session, skip: int = 0, limit: int = 100):
        return db.query(Alert).filter(Alert.status == "Active").offset(skip).limit(limit).all()

    @staticmethod
    def get_all_alerts(db: Session, skip: int = 0, limit: int = 100):
        return db.query(Alert).order_by(Alert.timestamp.desc()).offset(skip).limit(limit).all()

    @staticmethod
    def resolve_alert(db: Session, alert_id: int):
        alert = db.query(Alert).filter(Alert.id == alert_id).first()
        if not alert:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found")
        
        alert.status = "Resolved"
        db.commit()
        db.refresh(alert)
        return alert

    @staticmethod
    def acknowledge_alert(db: Session, alert_id: int):
        alert = db.query(Alert).filter(Alert.id == alert_id).first()
        if not alert:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found")
        
        alert.status = "Acknowledged"
        db.commit()
        db.refresh(alert)
        return alert
