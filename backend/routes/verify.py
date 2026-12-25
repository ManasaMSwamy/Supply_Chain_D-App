import datetime
import json
import re
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from ..database import get_db
from ..ipfs import get_file
from ..models import Alert, Batch, Medicine, Telemetry

router = APIRouter(prefix="", tags=["Public Verification"])


def _utc_iso(timestamp: datetime.datetime | None) -> str | None:
    if timestamp is None:
        return None
    return timestamp.replace(tzinfo=datetime.timezone.utc).isoformat().replace("+00:00", "Z")


def _range_score(value: float, minimum: float, maximum: float) -> float:
    """Score a reading deterministically against one configured safe range.

    A reading in range scores 100. Outside the range, the score declines linearly
    by its distance from the nearest boundary relative to the allowed range width;
    one full range-width outside scores 0. Scores are always clamped to 0..100.
    """
    if minimum <= value <= maximum:
        return 100.0
    width = maximum - minimum
    if width <= 0:
        return 0.0
    distance = minimum - value if value < minimum else value - maximum
    return max(0.0, 100.0 * (1.0 - distance / width))


def _cold_chain_result(reading: Telemetry | None, medicine: Medicine) -> dict[str, Any]:
    limits = {
        "temperature": {"minimum": medicine.min_temp, "maximum": medicine.max_temp},
        "humidity": {"minimum": medicine.min_humidity, "maximum": medicine.max_humidity},
    }
    if reading is None:
        return {
            "cold_chain_status": "UNAVAILABLE",
            "condition_score": None,
            "condition_data_complete": False,
            "telemetry": None,
            "limits": limits,
        }

    temperature = reading.temperature
    humidity = reading.humidity
    telemetry = {
        "temperature": temperature,
        "humidity": humidity,
        "device_id": reading.device_id,
        "gps_latitude": reading.gps_latitude,
        "gps_longitude": reading.gps_longitude,
        "timestamp": _utc_iso(reading.timestamp),
    }
    if temperature is None or humidity is None:
        return {
            "cold_chain_status": "INCOMPLETE",
            "condition_score": None,
            "condition_data_complete": False,
            "telemetry": telemetry,
            "limits": limits,
        }

    temperature_score = _range_score(temperature, medicine.min_temp, medicine.max_temp)
    humidity_score = _range_score(humidity, medicine.min_humidity, medicine.max_humidity)
    safe = medicine.min_temp <= temperature <= medicine.max_temp and medicine.min_humidity <= humidity <= medicine.max_humidity
    return {
        "cold_chain_status": "SAFE" if safe else "UNSAFE",
        "condition_score": round((temperature_score + humidity_score) / 2, 1),
        "condition_data_complete": True,
        "telemetry": telemetry,
        "limits": limits,
    }


def _blockchain_status(batch: Batch, medicine: Medicine) -> dict[str, Any]:
    """Read the deployed contract and distinguish unavailable from a missing batch."""
    try:
        from ..blockchain.blockchain import connect_to_blockchain
        from ..blockchain.contract import load_contract

        # Use configurable RPC and chain ID, don't require specific chain ID
        w3 = connect_to_blockchain()
        # Load contract with allow_mock=False to prevent mock contract in production
        contract = load_contract(w3, allow_mock=False)
        code = w3.eth.get_code(contract.address)
        if not code:
            raise RuntimeError("Configured contract has no deployed bytecode")
    except Exception:
        return {"status": "UNAVAILABLE", "detail": "Blockchain verification unavailable."}

    try:
        batch_data = contract.functions.getBatch(batch.id).call()
        is_verified = contract.functions.verifyBatch(batch.id).call()
    except Exception as exc:
        # Distinguish transport/infrastructure failures (UNAVAILABLE) from
        # genuine contract reverts indicating a missing/unregistered batch (NOT FOUND).
        try:
            from web3.exceptions import ContractLogicError
            import requests.exceptions as _req_exc
        except ImportError:
            ContractLogicError = type(None)
            _req_exc = None

        if isinstance(exc, ContractLogicError):
            return {
                "status": "NOT FOUND",
                "detail": "Batch exists in the database but has not been registered on the deployed blockchain contract.",
                "contract_address": contract.address,
                "chain_id": w3.eth.chain_id,
            }
        if _req_exc is not None and isinstance(exc, _req_exc.RequestException):
            reason = re.sub(r"https?://[^\s]+", "<rpc-url>", str(exc)).strip()
            reason = reason or "Blockchain RPC transport failure."
            return {"status": "UNAVAILABLE", "detail": f"Blockchain verification unavailable: {reason}"}
        # For any other exception, check if it looks like a transport failure
        exc_name = type(exc).__name__.lower()
        if any(kw in exc_name for kw in ("connection", "timeout", "http", "request")):
            reason = re.sub(r"https?://[^\s]+", "<rpc-url>", str(exc)).strip()
            reason = reason or "Blockchain RPC transport failure."
            return {"status": "UNAVAILABLE", "detail": f"Blockchain verification unavailable: {reason}"}
        # Default: treat as contract revert (NOT FOUND) for backward compatibility
        return {
            "status": "NOT FOUND",
            "detail": "Batch exists in the database but has not been registered on the deployed blockchain contract.",
            "contract_address": contract.address,
            "chain_id": w3.eth.chain_id,
        }

    # A successful call must still match the database batch and linked medicine.
    if batch_data[0] != batch.id or batch_data[1] != batch.batch_number or batch_data[2] != medicine.code:
        return {
            "status": "NOT FOUND",
            "detail": "On-chain batch data does not match this public batch record.",
            "contract_address": contract.address,
            "chain_id": w3.eth.chain_id,
        }
    if not is_verified:
        return {
            "status": "NOT FOUND",
            "detail": "Batch is present on-chain but is not verified.",
            "contract_address": contract.address,
            "chain_id": w3.eth.chain_id,
            "batch_id": batch_data[0],
        }
    return {
        "status": "VERIFIED",
        "detail": "Verified by the deployed blockchain contract.",
        "contract_address": contract.address,
        "chain_id": w3.eth.chain_id,
        "batch_id": batch_data[0],
    }


def _ipfs_status(cid: str | None) -> dict[str, str]:
    """Only report verified when the existing IPFS service resolves the stored CID."""
    if not cid:
        return {"status": "UNAVAILABLE", "detail": "No IPFS reference is associated with this batch.", "cid": None}
    try:
        get_file(cid)
        return {"status": "VERIFIED", "detail": "IPFS content resolved successfully.", "cid": cid}
    except Exception:
        return {"status": "UNAVAILABLE", "detail": "IPFS verification unavailable.", "cid": cid}


def _find_batch(search_term: str, db: Session) -> Batch | None:
    return db.query(Batch).filter(
        (Batch.id == search_term) |
        (Batch.batch_number == search_term) |
        (Batch.qr_code_hash == search_term)
    ).first()


def _safe_manifest_filename(batch_number: str) -> str:
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", batch_number or "batch")
    safe = safe.strip("._") or "batch"
    return f"{safe}-manifest.json"


@router.get("/verify/{batch_id}")
@router.get("/api/verify/{batch_id}")
def verify_medicine(batch_id: str, db: Session = Depends(get_db)):
    """Public, authentication-free batch verification using persisted records only."""
    search_term = batch_id.strip()
    batch = _find_batch(search_term, db)
    if not batch:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"No pharmaceutical record found matching QR or Batch reference '{batch_id}'.")

    medicine = batch.medicine
    if not medicine:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch record corrupted: medicine details not found.")

    # Timestamp then insertion time make this selection deterministic when timestamps tie.
    latest_reading = (
        db.query(Telemetry)
        .filter(Telemetry.batch_id == batch.id)
        .order_by(Telemetry.timestamp.desc(), Telemetry.created_at.desc(), Telemetry.id.desc())
        .first()
    )
    cold_chain = _cold_chain_result(latest_reading, medicine)
    blockchain = _blockchain_status(batch, medicine)
    ipfs = _ipfs_status(batch.ipfs_hash)

    has_recalls = batch.status == "Recalled"
    is_genuine = blockchain["status"] == "VERIFIED" and not has_recalls

    # Network + transaction provenance (additive, read-only). Legacy Ganache tx
    # hashes are reported separately from Sepolia verification and are never
    # relabelled as Sepolia.
    chain_id = blockchain.get("chain_id")
    if chain_id == 11155111:
        network_name = "Sepolia"
    elif chain_id == 1337:
        network_name = "Ganache (legacy)"
    elif chain_id is None:
        network_name = "Unknown"
    else:
        network_name = f"Chain {chain_id}"

    stored_tx_hash = batch.blockchain_tx_hash
    is_sepolia = chain_id == 11155111
    sepolia_tx_hash = stored_tx_hash if (is_sepolia and blockchain["status"] == "VERIFIED") else None
    legacy_tx_hash = stored_tx_hash if not is_sepolia else None

    # Compute telemetry summary using SQL aggregates
    breach_condition = or_(
        Telemetry.temperature < medicine.min_temp,
        Telemetry.temperature > medicine.max_temp,
        Telemetry.humidity < medicine.min_humidity,
        Telemetry.humidity > medicine.max_humidity,
    )

    total_readings = (
        db.query(func.count(Telemetry.id))
        .filter(Telemetry.batch_id == batch.id)
        .scalar()
    ) or 0

    violation_count = (
        db.query(func.count(Telemetry.id))
        .filter(Telemetry.batch_id == batch.id)
        .filter(breach_condition)
        .scalar()
    ) or 0

    temp_range = (
        db.query(func.min(Telemetry.temperature), func.max(Telemetry.temperature))
        .filter(Telemetry.batch_id == batch.id)
        .first()
    )
    temperature_range = {
        "min": temp_range[0] if temp_range and temp_range[0] is not None else None,
        "max": temp_range[1] if temp_range and temp_range[1] is not None else None,
    }

    hum_range = (
        db.query(func.min(Telemetry.humidity), func.max(Telemetry.humidity))
        .filter(Telemetry.batch_id == batch.id)
        .first()
    )
    humidity_range = {
        "min": hum_range[0] if hum_range and hum_range[0] is not None else None,
        "max": hum_range[1] if hum_range and hum_range[1] is not None else None,
    }

    latest_violation_row = (
        db.query(Telemetry)
        .filter(Telemetry.batch_id == batch.id)
        .filter(breach_condition)
        .order_by(Telemetry.timestamp.desc(), Telemetry.created_at.desc(), Telemetry.id.desc())
        .first()
    )
    latest_violation = None
    if latest_violation_row is not None:
        latest_violation = {
            "timestamp": latest_violation_row.timestamp,
            "temperature": latest_violation_row.temperature,
            "humidity": latest_violation_row.humidity,
            "device_id": latest_violation_row.device_id,
        }

    telemetry_summary = {
        "total_readings": total_readings,
        "violation_count": violation_count,
        "temperature_range": temperature_range,
        "humidity_range": humidity_range,
        "latest_violation": latest_violation,
    }

    return {
        "id": batch.id,
        "medicine_name": medicine.name,
        "brand_name": medicine.brand_name,
        "batch_number": batch.batch_number,
        "manufacture_date": batch.manufacture_date.isoformat() if batch.manufacture_date else None,
        "expiry_date": batch.expiry_date.isoformat() if batch.expiry_date else None,
        "current_status": batch.status,
        "blockchain_verification_status": blockchain["status"],
        "blockchain_verification_detail": blockchain["detail"],
        "blockchain_contract_address": blockchain.get("contract_address"),
        "blockchain_chain_id": blockchain.get("chain_id"),
        "blockchain_network_name": network_name,
        "blockchain_batch_id": blockchain.get("batch_id"),
        "blockchain_tx_hash": stored_tx_hash,
        "sepolia_tx_hash": sepolia_tx_hash,
        "legacy_tx_hash": legacy_tx_hash,
        "legacy_tx_source": "legacy-ganache" if legacy_tx_hash else None,
        "ipfs_certificate_status": ipfs["status"],
        "ipfs_verification_detail": ipfs["detail"],
        "authenticity_result": "Genuine" if is_genuine else "Verification incomplete",
        "ipfs_hash": ipfs.get("cid"),
        "telemetry_summary": telemetry_summary,
        **cold_chain,
    }

@router.get("/verify/{batch_id}/manifest")
@router.get("/api/verify/{batch_id}/manifest")
def download_manifest(batch_id: str, db: Session = Depends(get_db)):
    """Public, read-only download of the verified IPFS JSON manifest for a batch.
    Uses the CID from the authoritative active database record and validates content.
    """
    search_term = batch_id.strip()
    batch = _find_batch(search_term, db)
    if not batch:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"No pharmaceutical record found matching QR or Batch reference '{batch_id}'.")

    cid = (batch.ipfs_hash or "").strip()
    if not cid:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No IPFS manifest is associated with this batch.")

    try:
        content = get_file(cid)
    except FileNotFoundError:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="IPFS manifest is unavailable. The content could not be retrieved.")
    except Exception:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="IPFS manifest is unavailable.")

    # Validate JSON
    try:
        manifest = json.loads(content.decode("utf-8"))
    except Exception:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Stored IPFS content is not a valid JSON manifest.")

    if not isinstance(manifest, dict):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="IPFS manifest has an unexpected format.")

    # Confirm manifest identifies the requested database batch
    manifest_batch_id = manifest.get("batch_id")
    manifest_batch_number = manifest.get("batch_number")
    if manifest_batch_id is not None and str(manifest_batch_id) != str(batch.id):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="IPFS manifest batch identity does not match the requested batch.")
    if manifest_batch_number is not None and str(manifest_batch_number) != str(batch.batch_number):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="IPFS manifest batch number does not match the requested batch.")
    # Require at least one identifying field to be present and consistent
    if manifest_batch_id is None and manifest_batch_number is None:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="IPFS manifest does not identify a batch.")

    filename = _safe_manifest_filename(batch.batch_number)
    headers = {
        "Content-Disposition": f'attachment; filename="{filename}"',
        "Cache-Control": "no-store",
    }
    # Return original bytes unchanged
    return Response(content=content, media_type="application/json", headers=headers)
