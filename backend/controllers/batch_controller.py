from sqlalchemy.orm import Session
from fastapi import HTTPException, status
from ..models.models import Batch, Medicine, User
from ..schemas.schemas import BatchCreate

class BatchController:
    @staticmethod
    def create_batch(db: Session, batch_in: BatchCreate):
        # Validate medicine and users exist
        med = db.query(Medicine).filter(Medicine.id == batch_in.medicine_id).first()
        if not med:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Medicine not found")
        
        mfr = db.query(User).filter(User.id == batch_in.manufacturer_id).first()
        if not mfr or mfr.role != "Manufacturer":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid manufacturer user")
        
        owner = db.query(User).filter(User.id == batch_in.current_owner_id).first()
        if not owner:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid current owner user")
        
        # Check if batch number unique
        existing = db.query(Batch).filter(Batch.batch_number == batch_in.batch_number).first()
        if existing:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Batch number already exists")

        db_batch = Batch(
            batch_number=batch_in.batch_number,
            medicine_id=batch_in.medicine_id,
            manufacturer_id=batch_in.manufacturer_id,
            current_owner_id=batch_in.current_owner_id,
            quantity=batch_in.quantity,
            manufacture_date=batch_in.manufacture_date,
            expiry_date=batch_in.expiry_date,
            status=batch_in.status if batch_in.status else "Created",
            qr_code_hash=batch_in.qr_code_hash,
            ipfs_hash=batch_in.ipfs_hash,
            smart_contract_address=batch_in.smart_contract_address
        )
        db.add(db_batch)
        db.commit()
        db.refresh(db_batch)
        return db_batch

    @staticmethod
    def get_batch_by_id(db: Session, batch_id: int):
        batch = db.query(Batch).filter(Batch.id == batch_id).first()
        if not batch:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch not found")
        return batch

    @staticmethod
    def update_batch_owner(db: Session, batch_id: int, new_owner_id: int, new_status: str):
        batch = db.query(Batch).filter(Batch.id == batch_id).first()
        if not batch:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch not found")
        
        new_owner = db.query(User).filter(User.id == new_owner_id).first()
        if not new_owner:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="New owner not found")
        
        batch.current_owner_id = new_owner_id
        batch.status = new_status
        db.commit()
        db.refresh(batch)
        return batch

    @staticmethod
    def list_batches(db: Session, skip: int = 0, limit: int = 100):
        return db.query(Batch).offset(skip).limit(limit).all()
