from sqlalchemy.orm import Session
from ..controllers.batch_controller import BatchController
from ..schemas.schemas import BatchCreate

class BatchService:
    @staticmethod
    def register_batch(db: Session, batch_in: BatchCreate):
        return BatchController.create_batch(db, batch_in)

    @staticmethod
    def get_batch(db: Session, batch_id: int):
        return BatchController.get_batch_by_id(db, batch_id)

    @staticmethod
    def transfer_batch_custody(db: Session, batch_id: int, new_owner_id: int, status: str):
        return BatchController.update_batch_owner(db, batch_id, new_owner_id, status)

    @staticmethod
    def get_batches(db: Session, skip: int = 0, limit: int = 100):
        return BatchController.list_batches(db, skip, limit)
