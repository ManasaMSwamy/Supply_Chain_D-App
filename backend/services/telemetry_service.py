from sqlalchemy.orm import Session
from ..controllers.telemetry_controller import TelemetryController
from ..schemas.schemas import TelemetryCreate

class TelemetryService:
    @staticmethod
    def ingest_iot_telemetry(db: Session, telemetry_in: TelemetryCreate):
        return TelemetryController.record_telemetry(db, telemetry_in)

    @staticmethod
    def fetch_batch_history(db: Session, batch_id: int):
        return TelemetryController.get_telemetry_history(db, batch_id)
