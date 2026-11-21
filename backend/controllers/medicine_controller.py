from sqlalchemy.orm import Session
from fastapi import HTTPException, status
from ..models.models import Medicine
from ..schemas.schemas import MedicineCreate

class MedicineController:
    @staticmethod
    def create_medicine(db: Session, medicine_in: MedicineCreate):
        # Check if code already exists
        existing = db.query(Medicine).filter(Medicine.code == medicine_in.code).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Medicine code '{medicine_in.code}' already exists"
            )
        
        db_medicine = Medicine(
            name=medicine_in.name,
            code=medicine_in.code,
            description=medicine_in.description,
            min_temp=medicine_in.min_temp,
            max_temp=medicine_in.max_temp,
            min_humidity=medicine_in.min_humidity,
            max_humidity=medicine_in.max_humidity
        )
        db.add(db_medicine)
        db.commit()
        db.refresh(db_medicine)
        return db_medicine

    @staticmethod
    def get_medicine_by_id(db: Session, medicine_id: int):
        medicine = db.query(Medicine).filter(Medicine.id == medicine_id).first()
        if not medicine:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Medicine not found"
            )
        return medicine

    @staticmethod
    def list_medicines(db: Session, skip: int = 0, limit: int = 100):
        return db.query(Medicine).offset(skip).limit(limit).all()
