from sqlalchemy.orm import Session
from ..controllers.medicine_controller import MedicineController
from ..schemas.schemas import MedicineCreate

class MedicineService:
    @staticmethod
    def add_medicine(db: Session, medicine_in: MedicineCreate):
        return MedicineController.create_medicine(db, medicine_in)

    @staticmethod
    def get_medicine(db: Session, medicine_id: int):
        return MedicineController.get_medicine_by_id(db, medicine_id)

    @staticmethod
    def list_all_medicines(db: Session, skip: int = 0, limit: int = 100):
        return MedicineController.list_medicines(db, skip, limit)
