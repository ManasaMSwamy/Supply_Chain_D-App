from sqlalchemy.orm import Session
from ..models.models import Batch, Telemetry, Alert, AuditLog, RedistributionSuggestion, IoTDevice
from sqlalchemy import func

class ReportController:
    @staticmethod
    def get_dashboard_summary(db: Session):
        total_batches = db.query(Batch).count()
        total_telemetries = db.query(Telemetry).count()
        active_alerts = db.query(Alert).filter(Alert.status == "Active").count()
        
        # AI Decision metrics
        ai_safe_count = db.query(Batch).filter(Batch.ai_decision_status == "Safe").count()
        ai_unsafe_count = db.query(Batch).filter(Batch.ai_decision_status == "Unsafe").count()
        total_suggestions = db.query(RedistributionSuggestion).count()
        
        # Count batches by status
        status_counts = db.query(Batch.status, func.count(Batch.id)).group_by(Batch.status).all()
        status_summary = {status: count for status, count in status_counts}

        # IoT device metrics
        registered_iot_devices = db.query(IoTDevice).count()
        online_iot_devices = db.query(IoTDevice).filter(IoTDevice.status == "Active").count()

        # Unsafe batches: flagged or AI-unsafe
        unsafe_batches_count = db.query(Batch).filter(
            (Batch.ai_decision_status == "Unsafe") | (Batch.status == "Flagged")
        ).count()

        return {
            "total_batches": total_batches,
            "total_telemetry_points": total_telemetries,
            "active_alerts_count": active_alerts,
            "batches_by_status": status_summary,
            "ai_safe_count": ai_safe_count,
            "ai_unsafe_count": ai_unsafe_count,
            "total_redistribution_suggestions": total_suggestions,
            "registered_iot_devices": registered_iot_devices,
            "online_iot_devices": online_iot_devices,
            "unsafe_batches_count": unsafe_batches_count,
        }

    @staticmethod
    def get_audit_logs(db: Session, skip: int = 0, limit: int = 100):
        return db.query(AuditLog).order_by(AuditLog.timestamp.desc()).offset(skip).limit(limit).all()
