from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Optional
import uuid
import datetime

from ..database import get_db
from ..models import Medicine, User, BlockchainTransaction
from ..schemas import MedicineCreate, MedicineUpdate, MedicineResponse, MedicineAdminResponse
from ..auth.dependencies import get_current_user, RoleChecker

router = APIRouter(prefix="/medicines", tags=["Medicines"])

_admin_only = RoleChecker(["Admin"])


@router.get("", response_model=List[MedicineResponse])
def get_medicines(
    approval_status: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get all medicines with optional approval_status filter.
    Accessible by all authenticated users.
    Manufacturer sees only their own submissions.
    Admin sees all.
    """
    q = db.query(Medicine)

    # Filter by approval_status if provided
    if approval_status and approval_status.lower() != "all":
        q = q.filter(Medicine.approval_status == approval_status)

    # Manufacturer sees only own medicines; Admin sees all
    if current_user.role == "Manufacturer":
        q = q.filter(Medicine.manufacturer_id == current_user.id)

    return q.order_by(Medicine.created_at.desc()).all()


@router.get("/{id}", response_model=MedicineResponse)
def get_medicine_by_id(id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """
    Get a medicine by ID.
    Accessible by all authenticated users.
    """
    medicine = db.query(Medicine).filter(Medicine.id == id).first()
    if not medicine:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Medicine not found"
        )

    # Manufacturer can only view their own medicines
    if current_user.role == "Manufacturer" and medicine.manufacturer_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only view your own medicines"
        )

    return medicine


@router.post("", response_model=MedicineResponse, status_code=status.HTTP_201_CREATED)
def create_medicine(
    medicine_in: MedicineCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Add a new medicine.
    Only Manufacturer can add.
    New submissions always get approval_status = "Pending".
    Server enforces this regardless of frontend payload.
    """
    if current_user.role != "Manufacturer":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Manufacturers can add medicines"
        )

    # Check for empty / whitespace-only required fields
    required_strings = {
        "name": medicine_in.name,
        "code": medicine_in.code,
        "generic_name": medicine_in.generic_name,
        "brand_name": medicine_in.brand_name,
        "manufacturer_name": medicine_in.manufacturer_name,
        "license_number": medicine_in.license_number,
        "dosage_form": medicine_in.dosage_form,
        "strength": medicine_in.strength,
        "shelf_life": medicine_in.shelf_life,
        "image_data": medicine_in.image_data,
    }
    for field_name, value in required_strings.items():
        if not value or not value.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"{field_name.replace('_', ' ').capitalize()} is a required field."
            )

    # Validate temperature range
    if medicine_in.min_temp > medicine_in.max_temp:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Minimum temperature cannot be greater than maximum temperature."
        )

    # Validate humidity range
    if medicine_in.min_humidity > medicine_in.max_humidity:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Minimum humidity cannot be greater than maximum humidity."
        )
    if medicine_in.min_humidity < 0 or medicine_in.max_humidity > 100:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Humidity percentage must be between 0% and 100%."
        )

    # Prevent duplicate medicine names
    existing_med_name = db.query(Medicine).filter(Medicine.name == medicine_in.name.strip()).first()
    if existing_med_name:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Medicine with this name already exists in the registry"
        )

    # Prevent duplicate NDC codes
    existing_med_code = db.query(Medicine).filter(Medicine.code == medicine_in.code.strip()).first()
    if existing_med_code:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Medicine with this catalog/NDC code already exists"
        )

    # Generate unique QR Code value
    qr_code = f"QR-MED-{medicine_in.code.strip()}-{uuid.uuid4().hex[:8].upper()}"

    # F4: Force approval_status = "Pending" — NEVER allow frontend to set "Approved"
    db_medicine = Medicine(
        id=str(uuid.uuid4()),
        name=medicine_in.name,
        code=medicine_in.code,
        description=medicine_in.description,
        min_temp=medicine_in.min_temp,
        max_temp=medicine_in.max_temp,
        min_humidity=medicine_in.min_humidity,
        max_humidity=medicine_in.max_humidity,
        qr_code_value=qr_code,
        manufacturer_id=current_user.id,
        generic_name=medicine_in.generic_name,
        brand_name=medicine_in.brand_name,
        manufacturer_name=medicine_in.manufacturer_name,
        license_number=medicine_in.license_number,
        dosage_form=medicine_in.dosage_form,
        strength=medicine_in.strength,
        shelf_life=medicine_in.shelf_life,
        image_data=medicine_in.image_data,
        packaging_image=medicine_in.packaging_image,
        license_image=medicine_in.license_image,
        composition=medicine_in.composition,
        approval_status="Pending",
        submitted_at=datetime.datetime.utcnow()
    )
    db.add(db_medicine)
    db.commit()
    db.refresh(db_medicine)

    # REAL Blockchain registration: call SupplyChain.registerMedicine()
    # Production (Sepolia) path enforces verified wallet + on-chain manufacturer
    # approval and uses the DB-backed idempotent sender. Development falls back
    # to the legacy Ganache unlocked-account path.
    from ..blockchain.signer import require_configured_signer, SignerConfigurationError
    try:
        signer = require_configured_signer()
    except SignerConfigurationError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="BLOCKCHAIN_SIGNER_NOT_CONFIGURED: routine signer is required in production.",
        )
    try:
        if signer is not None:
            from ..blockchain.blockchain import connect_to_sepolia, load_deployed_contract
            from ..services.chain_operations import register_medicine as register_medicine_op, to_receipt
            w3 = connect_to_sepolia()
            contract = load_deployed_contract(w3, allow_mock=False)
            result = register_medicine_op(
                db, w3, contract, signer, current_user,
                medicine_in.code, medicine_in.name, medicine_in.description,
            )
            reg_result = to_receipt(result, signer.address, contract.address)
        else:
            from ..blockchain.blockchain import register_medicine
            reg_result = register_medicine(
                _code=medicine_in.code,
                _name=medicine_in.name,
                _description=medicine_in.description,
                from_private_key=None  # Ganache unlocked account
            )
        if reg_result["status"] != "success":
            raise RuntimeError(f"Blockchain registration failed: {reg_result.get('status', 'unknown')}")

        blockchain_tx = BlockchainTransaction(
            id=str(uuid.uuid4()),
            batch_id=None,
            tx_hash=reg_result["tx_hash"],
            from_address=reg_result.get("from_address", ""),
            to_address=reg_result.get("to_address", ""),
            action="RegisterMedicine",
            block_number=reg_result["block_number"],
            block_hash=reg_result.get("block_hash", ""),
        )
        db.add(blockchain_tx)
        db.commit()
    except Exception as e:
        # Blockchain unavailable — DB record exists but blockchain registration failed.
        # Mirror the behaviour of /api/batches (see backend/routes/batches.py): the
        # DB row is authoritative; the medicine is returned to the caller so the
        # admin can approve it once the chain is back. We only log the failure so
        # that the API does not falsely 500 a successful create.
        import logging
        logging.getLogger("medicine_routes").warning(
            f"Blockchain registration failed for medicine {db_medicine.id}: {e}"
        )
        db.commit()
        db.refresh(db_medicine)

    return db_medicine


@router.put("/{id}", response_model=MedicineResponse)
def update_medicine(
    id: str,
    medicine_in: MedicineUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Edit a medicine.
    Only Manufacturer can edit, and only their own medicine.
    Cannot change approval_status through this endpoint.
    """
    if current_user.role != "Manufacturer":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Manufacturers can edit medicines"
        )

    db_medicine = db.query(Medicine).filter(Medicine.id == id).first()
    if not db_medicine:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Medicine not found"
        )

    # Check ownership
    if db_medicine.manufacturer_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only edit your own medicines"
        )

    # If code is changing, check uniqueness
    if medicine_in.code is not None and medicine_in.code != db_medicine.code:
        existing_med = db.query(Medicine).filter(Medicine.code == medicine_in.code).first()
        if existing_med:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Medicine with this code already exists"
            )
        db_medicine.code = medicine_in.code
        # Regenerate QR code if code is changed
        db_medicine.qr_code_value = f"QR-MED-{medicine_in.code}-{uuid.uuid4().hex[:8].upper()}"

    if medicine_in.name is not None:
        db_medicine.name = medicine_in.name
    if medicine_in.description is not None:
        db_medicine.description = medicine_in.description
    if medicine_in.min_temp is not None:
        db_medicine.min_temp = medicine_in.min_temp
    if medicine_in.max_temp is not None:
        db_medicine.max_temp = medicine_in.max_temp
    if medicine_in.min_humidity is not None:
        db_medicine.min_humidity = medicine_in.min_humidity
    if medicine_in.max_humidity is not None:
        db_medicine.max_humidity = medicine_in.max_humidity
    if medicine_in.generic_name is not None:
        db_medicine.generic_name = medicine_in.generic_name
    if medicine_in.brand_name is not None:
        db_medicine.brand_name = medicine_in.brand_name
    if medicine_in.manufacturer_name is not None:
        db_medicine.manufacturer_name = medicine_in.manufacturer_name
    if medicine_in.license_number is not None:
        db_medicine.license_number = medicine_in.license_number
    if medicine_in.dosage_form is not None:
        db_medicine.dosage_form = medicine_in.dosage_form
    if medicine_in.strength is not None:
        db_medicine.strength = medicine_in.strength
    if medicine_in.shelf_life is not None:
        db_medicine.shelf_life = medicine_in.shelf_life
    if medicine_in.image_data is not None:
        db_medicine.image_data = medicine_in.image_data
    if medicine_in.packaging_image is not None:
        db_medicine.packaging_image = medicine_in.packaging_image
    if medicine_in.license_image is not None:
        db_medicine.license_image = medicine_in.license_image
    if medicine_in.composition is not None:
        db_medicine.composition = medicine_in.composition

    db.commit()
    db.refresh(db_medicine)
    return db_medicine


@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_medicine(
    id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Delete a medicine.
    Only Manufacturer can delete their own medicine, or Admin can delete any.
    """
    db_medicine = db.query(Medicine).filter(Medicine.id == id).first()
    if not db_medicine:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Medicine not found"
        )

    # Only Admin or the owner Manufacturer can delete
    if current_user.role != "Admin" and (current_user.role != "Manufacturer" or db_medicine.manufacturer_id != current_user.id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to delete this medicine"
        )

    db.delete(db_medicine)
    db.commit()
    return


# ---------------------------------------------------------------------------
# F4: Admin-only medicine document endpoint
# ---------------------------------------------------------------------------
@router.get("/{id}/documents", response_model=MedicineAdminResponse)
def get_medicine_documents(
    id: str,
    db: Session = Depends(get_db),
    admin: User = Depends(_admin_only),
):
    """
    Admin-only endpoint returning full medicine detail including sensitive
    compliance evidence (packaging_image, license_image).
    """
    medicine = db.query(Medicine).filter(Medicine.id == id).first()
    if not medicine:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Medicine not found"
        )
    return medicine

