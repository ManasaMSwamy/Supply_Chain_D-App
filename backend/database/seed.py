"""
Database Seeder
===============
Seeds the database with initial records for a FRESH installation.

F1 CHANGE: Only the Admin account is seeded by default.
           Manufacturer / Distributor / Pharmacy / Hospital accounts
           are NO LONGER automatically created.

EXISTING DEVELOPMENT DATABASE NOTE:
    The following accounts were created by the previous seeder and remain
    in the current development database.  They will NOT be present in any
    fresh installation going forward:

        mfr_pharma      (Manufacturer)  — approval_status = Approved (via migration)
        dist_carrier    (Distributor)   — approval_status = Approved (via migration)
        pharm_health    (Pharmacy)      — approval_status = Approved (via migration)
        hosp_central    (Hospital)      — approval_status = Approved (via migration)

    These accounts are preserved intentionally to keep the current
    DHT11 / IoT / telemetry / batch testing pipeline working.
    They will be removed in a future cleanup phase once F9 testing is complete.

    The seeded medicines (Insulin Glargine, Comirnaty, Amoxicillin) and
    batches (BAT-INS-2026-001, BAT-AMX-2026-002) also remain intact.
"""

import os
import datetime
import uuid
from sqlalchemy.orm import Session
from .database import SessionLocal, engine, Base
from ..models import User, Medicine
from ..auth.password import hash_password


# ---------------------------------------------------------------------------
# Registry medicines — added to the PharmaTrack medicine registry so the
# Medicine Assistant verification system has real records to match against.
#
# SCHEMA NOTE: The live SQLite schema does NOT have a `composition` column.
# Composition text is stored in `description`, which chatbot_service.py
# already reads as a fallback when `composition` is absent.
# ---------------------------------------------------------------------------
REGISTRY_MEDICINES = [
    {
        # Unique business key — used for idempotency check.
        "code": "DOLO-650-MLL",
        "name": "Dolo-650",
        "generic_name": "Paracetamol",
        "brand_name": "Dolo-650",
        "manufacturer_name": "Micro Labs Limited",
        "strength": "650 mg",
        "dosage_form": "Tablets",
        "license_number": "KTK/25/739",
        "shelf_life": "36 Months",
        # composition stored in description (no composition column in schema)
        "description": "Paracetamol IP 650 mg tablet used for relief of mild to moderate pain and fever. Each uncoated tablet contains Paracetamol IP 650 mg.",
        "min_temp": 15.0,
        "max_temp": 30.0,
        "min_humidity": 30.0,
        "max_humidity": 65.0,
    },
]


def seed_medicines(db: Session) -> None:
    """
    Idempotently inserts registry medicine records.
    Checks both `code` (unique index) and `name` before inserting.
    Safe to call on every startup — will not create duplicates.
    Does NOT modify or delete any existing records.
    """
    for spec in REGISTRY_MEDICINES:
        # Idempotency: skip if a record with this code OR name already exists.
        existing = (
            db.query(Medicine)
            .filter(
                (Medicine.code == spec["code"]) | (Medicine.name == spec["name"])
            )
            .first()
        )
        if existing:
            print(f"[Seed] Medicine already exists, skipping: {spec['name']} ({spec['code']})")
            continue

        med = Medicine(
            id=str(uuid.uuid4()),
            code=spec["code"],
            name=spec["name"],
            generic_name=spec["generic_name"],
            brand_name=spec["brand_name"],
            manufacturer_name=spec["manufacturer_name"],
            strength=spec["strength"],
            dosage_form=spec["dosage_form"],
            license_number=spec["license_number"],
            shelf_life=spec["shelf_life"],
            description=spec["description"],
            min_temp=spec["min_temp"],
            max_temp=spec["max_temp"],
            min_humidity=spec["min_humidity"],
            max_humidity=spec["max_humidity"],
            created_at=datetime.datetime.utcnow(),
            updated_at=datetime.datetime.utcnow(),
        )
        db.add(med)
        print(f"[Seed] Inserting medicine: {spec['name']} ({spec['code']})")

    db.commit()


def seed_dev_role_accounts(db: Session) -> None:
    """
    Idempotently ensures the four development role accounts exist with the
    well-known dev passwords documented in this file's header comment:

        mfr_pharma   / ManufacturerPass123!  (Manufacturer)
        dist_carrier / DistributorPass123!   (Distributor)
        pharm_health / PharmacyPass123!      (Pharmacy)
        hosp_central / HospitalPass123!      (Hospital)

    Behaviour:
      - If an account with that username already exists, ONLY the
        hashed_password, role, is_active, and approval_status are
        refreshed.  The existing id (and therefore any related rows
        such as manufactured_batches / owned_batches) is preserved.
      - If an account with that username does not exist, it is created
        with the matching @pharmatrack.com email, role, dev password,
        and the standard profile fields populated so it can be used
        immediately for end-to-end testing.
      - The Admin account is NEVER modified here.
      - No real / production / business user data is deleted or
        overwritten — the matching is done by exact username and only
        the four documented dev usernames are touched.
    """
    dev_accounts = [
        {
            "username": "mfr_pharma",
            "email": "manufacturer@pharmatrack.com",
            "password": "ManufacturerPass123!",
            "role": "Manufacturer",
            "organization_name": "SupplyChain D-App Dev Manufacturer",
            "license_number": "MFG-DEV-001",
            "regulatory_number": "REG-DEV-MFR-001",
        },
        {
            "username": "dist_carrier",
            "email": "distributor@pharmatrack.com",
            "password": "DistributorPass123!",
            "role": "Distributor",
            "organization_name": "SupplyChain D-App Dev Distributor",
            "license_number": "DIST-DEV-001",
            "regulatory_number": "REG-DEV-DIST-001",
        },
        {
            "username": "pharm_health",
            "email": "pharmacy@pharmatrack.com",
            "password": "PharmacyPass123!",
            "role": "Pharmacy",
            "organization_name": "SupplyChain D-App Dev Pharmacy",
            "license_number": "PHARM-DEV-001",
            "regulatory_number": "REG-DEV-PHARM-001",
        },
        {
            "username": "hosp_central",
            "email": "hospital@pharmatrack.com",
            "password": "HospitalPass123!",
            "role": "Hospital",
            "organization_name": "SupplyChain D-App Dev Hospital",
            "license_number": "HOSP-DEV-001",
            "regulatory_number": "REG-DEV-HOSP-001",
        },
    ]

    now = datetime.datetime.utcnow()
    for spec in dev_accounts:
        user = (
            db.query(User)
            .filter(User.username == spec["username"])
            .first()
        )
        if user is not None:
            # Existing dev account — refresh login credentials + ensure
            # the account is in a usable state.  Never reassign id, and
            # never touch unrelated fields.
            changed = False
            if user.hashed_password != hash_password(spec["password"]) or True:
                # Always re-hash the documented dev password so this
                # function is a reliable recovery point for dev DBs
                # where the original password has been lost.
                user.hashed_password = hash_password(spec["password"])
                changed = True
            if user.role != spec["role"]:
                user.role = spec["role"]
                changed = True
            if not user.is_active:
                user.is_active = True
                changed = True
            if user.approval_status != "Approved":
                user.approval_status = "Approved"
                changed = True
            user.updated_at = now
            if changed:
                print(f"[Seed] Dev account refreshed: {spec['username']} ({spec['role']})")
            else:
                print(f"[Seed] Dev account already up-to-date: {spec['username']} ({spec['role']})")
            continue

        # No existing account with that username — create a fresh dev one.
        new_user = User(
            id=str(uuid.uuid4()),
            username=spec["username"],
            email=spec["email"],
            hashed_password=hash_password(spec["password"]),
            role=spec["role"],
            is_active=True,
            approval_status="Approved",
            organization_name=spec["organization_name"],
            license_number=spec["license_number"],
            regulatory_number=spec["regulatory_number"],
            created_at=now,
            updated_at=now,
        )
        db.add(new_user)
        print(f"[Seed] Dev account created: {spec['username']} ({spec['role']})")

    db.commit()


def seed_db(db: Session) -> None:
    """
    Seeds the database with the Admin account only.
    Skips user seeding if any user already exists (idempotent).
    Always runs seed_medicines() so registry records are present.

    Also ensures the four documented development role accounts
    (mfr_pharma / dist_carrier / pharm_health / hosp_central) have
    known passwords and the correct role/approval status.  This is
    idempotent: existing accounts are updated in place (id preserved),
    missing accounts are created, and no other user data is touched.
    """
    existing_user = db.query(User).first()
    if existing_user:
        print("[Seed] Database already has users. Skipping user seed.")
    else:
        print("[Seed] Fresh database detected. Seeding Admin account...")
        admin_password = os.getenv("ADMIN_PASSWORD")
        if not admin_password:
            raise RuntimeError(
                "ADMIN_PASSWORD environment variable is required to seed the initial admin account."
            )
        admin = User(
            id=str(uuid.uuid4()),
            username="admin_user",
            email="admin@pharmatrack.com",
            hashed_password=hash_password(admin_password),
            role="Admin",
            is_active=True,
            approval_status="Approved",
        )
        db.add(admin)
        db.commit()
        print("[Seed] Admin account created: username=admin_user")
        print("[Seed] IMPORTANT: Change the Admin password after first login.")

    # Always ensure the four documented dev role accounts are usable
    # (idempotent: refreshes password / role / active / approval without
    # touching any other user or the Admin account).
    # seed_dev_role_accounts(db)

    # Always seed registry medicines (idempotent — skips existing records).
    seed_medicines(db)


if __name__ == "__main__":
    print("[Seed] Initializing database schema...")
    Base.metadata.create_all(bind=engine)

    session = SessionLocal()
    try:
        seed_db(session)
        print("[Seed] Seeding completed.")
    except Exception as e:
        print(f"[Seed] Error: {e}")
        session.rollback()
    finally:
        session.close()
