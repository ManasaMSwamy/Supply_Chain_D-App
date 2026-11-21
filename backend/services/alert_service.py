import uuid
import datetime
from sqlalchemy.orm import Session
from typing import Optional

from ..models.models import Alert
from ..controllers.alert_controller import AlertController

class AlertService:
    @staticmethod
    def list_active_alerts(db: Session, skip: int = 0, limit: int = 100):
        return AlertController.get_active_alerts(db, skip, limit)

    @staticmethod
    def get_all_alerts(db: Session, skip: int = 0, limit: int = 100):
        return AlertController.get_all_alerts(db, skip, limit)

    @staticmethod
    def close_or_resolve_alert(db: Session, alert_id: str):
        return AlertController.resolve_alert(db, alert_id)

    @staticmethod
    def acknowledge_alert(db: Session, alert_id: str):
        return AlertController.acknowledge_alert(db, alert_id)

    @staticmethod
    def create_high_temperature_alert(
        db: Session, 
        batch_id: str, 
        temperature: float, 
        max_limit: float, 
        telemetry_id: Optional[str] = None
    ) -> Alert:
        """
        Generate and store an alert for high temperature threshold breach.
        """
        alert = Alert(
            id=str(uuid.uuid4()),
            batch_id=batch_id,
            telemetry_id=telemetry_id,
            type="HighTemperature",
            severity="Critical",
            message=f"CRITICAL: Temperature reading of {temperature}°C exceeds the maximum safe threshold of {max_limit}°C.",
            status="Active",
            timestamp=datetime.datetime.utcnow()
        )
        db.add(alert)
        db.commit()
        db.refresh(alert)
        return alert

    @staticmethod
    def create_high_humidity_alert(
        db: Session, 
        batch_id: str, 
        humidity: float, 
        max_limit: float, 
        telemetry_id: Optional[str] = None
    ) -> Alert:
        """
        Generate and store an alert for high humidity threshold breach.
        """
        alert = Alert(
            id=str(uuid.uuid4()),
            batch_id=batch_id,
            telemetry_id=telemetry_id,
            type="HighHumidity",
            severity="Critical",
            message=f"EMERGENCY: Humidity reading of {humidity}% exceeds the maximum safe threshold of {max_limit}%.",
            status="Active",
            timestamp=datetime.datetime.utcnow()
        )
        db.add(alert)
        db.commit()
        db.refresh(alert)
        return alert

    @staticmethod
    def create_near_expiry_alert(
        db: Session, 
        batch_id: str, 
        days_left: int
    ) -> Alert:
        """
        Generate and store an alert for near expiry status.
        """
        severity = "Critical" if days_left <= 7 else "High" if days_left <= 30 else "Medium"
        alert = Alert(
            id=str(uuid.uuid4()),
            batch_id=batch_id,
            type="NearExpiry",
            severity=severity,
            message=f"ADVISORY: Batch is nearing expiry. Only {days_left} days remaining until expiration.",
            status="Active",
            timestamp=datetime.datetime.utcnow()
        )
        db.add(alert)
        db.commit()
        db.refresh(alert)
        return alert

    @staticmethod
    def create_spoilage_risk_alert(
        db: Session, 
        batch_id: str, 
        spoilage_probability: float
    ) -> Alert:
        """
        Generate and store an alert for high spoilage risk.
        """
        severity = "Critical" if spoilage_probability > 0.75 else "High"
        alert = Alert(
            id=str(uuid.uuid4()),
            batch_id=batch_id,
            type="SpoilageRisk",
            severity=severity,
            message=f"CRITICAL RISK: Advanced AI predictor detects high spoilage probability of {spoilage_probability:.1%}.",
            status="Active",
            timestamp=datetime.datetime.utcnow()
        )
        db.add(alert)
        db.commit()
        db.refresh(alert)
        return alert

    @staticmethod
    def create_blockchain_failure_alert(
        db: Session, 
        batch_id: str, 
        error_message: str
    ) -> Alert:
        """
        Generate and store an alert for blockchain integration failure.
        """
        alert = Alert(
            id=str(uuid.uuid4()),
            batch_id=batch_id,
            type="BlockchainFailure",
            severity="High",
            message=f"ERROR: Failed to record batch transaction history to blockchain. Details: {error_message}",
            status="Active",
            timestamp=datetime.datetime.utcnow()
        )
        db.add(alert)
        db.commit()
        db.refresh(alert)
        return alert
