from sqlalchemy.orm import Session
from fastapi import HTTPException, status
from ..models.models import Telemetry, Batch, Alert
from ..schemas.schemas import TelemetryCreate

class TelemetryController:
    @staticmethod
    def record_telemetry(db: Session, telemetry_in: TelemetryCreate):
        batch = db.query(Batch).filter(Batch.id == telemetry_in.batch_id).first()
        if not batch:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch not found")
        
        # Save telemetry
        db_telemetry = Telemetry(
            batch_id=telemetry_in.batch_id,
            temperature=telemetry_in.temperature,
            humidity=telemetry_in.humidity,
            gps_latitude=telemetry_in.gps_latitude,
            gps_longitude=telemetry_in.gps_longitude,
            device_id=telemetry_in.device_id
        )
        db.add(db_telemetry)
        db.commit()
        db.refresh(db_telemetry)

        # Trigger automatic safety check
        medicine = batch.medicine
        alerts_triggered = []

        if telemetry_in.temperature < medicine.min_temp or telemetry_in.temperature > medicine.max_temp:
            # Temperature breach alert
            alert_msg = f"Temperature breach detected: {telemetry_in.temperature}C. Target: {medicine.min_temp}C to {medicine.max_temp}C."
            db_alert = Alert(
                batch_id=batch.id,
                telemetry_id=db_telemetry.id,
                type="TemperatureBreach",
                severity="Critical" if (telemetry_in.temperature > medicine.max_temp + 5 or telemetry_in.temperature < medicine.min_temp - 5) else "High",
                message=alert_msg,
                status="Active"
            )
            db.add(db_alert)
            alerts_triggered.append(db_alert)

        if telemetry_in.humidity < medicine.min_humidity or telemetry_in.humidity > medicine.max_humidity:
            # Humidity breach alert
            alert_msg = f"Humidity breach detected: {telemetry_in.humidity}%. Target: {medicine.min_humidity}% to {medicine.max_humidity}%."
            db_alert = Alert(
                batch_id=batch.id,
                telemetry_id=db_telemetry.id,
                type="HumidityBreach",
                severity="Medium",
                message=alert_msg,
                status="Active"
            )
            db.add(db_alert)
            alerts_triggered.append(db_alert)

        if alerts_triggered:
            db.commit()
            # Mark batch status to flagged if severe breaches occur
            batch.status = "Flagged"
            db.commit()

        return {
            "telemetry": db_telemetry,
            "alerts": [a.id for a in alerts_triggered]
        }

    @staticmethod
    def get_telemetry_history(db: Session, batch_id: int):
        return db.query(Telemetry).filter(Telemetry.batch_id == batch_id).order_by(Telemetry.timestamp.desc()).all()
