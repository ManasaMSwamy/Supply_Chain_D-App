from sqlalchemy.orm import Session
from ..controllers.report_controller import ReportController

class ReportService:
    @staticmethod
    def generate_dashboard_metrics(db: Session):
        return ReportController.get_dashboard_summary(db)

    @staticmethod
    def get_system_audit_trail(db: Session, skip: int = 0, limit: int = 100):
        return ReportController.get_audit_logs(db, skip, limit)
