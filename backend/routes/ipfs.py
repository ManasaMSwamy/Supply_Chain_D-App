from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session, joinedload
from pydantic import BaseModel
from typing import Dict, Any, List, Optional
import base64
import datetime
import logging
import os
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed

from ..database import get_db
from ..ipfs import ipfs as ipfs_service
from ..auth.dependencies import get_current_user
from ..auth.dependencies import RoleChecker
from ..models import User, Batch

router = APIRouter(prefix="/ipfs", tags=["IPFS Storage"])

# ---------------------------------------------------------------------------
# GET /api/ipfs/files tuning constants
# ---------------------------------------------------------------------------
_DEFAULT_PAGE_SIZE = 20
_MAX_PAGE_SIZE = 100
# Per-CID availability check timeout. A single hung or slow IPFS daemon must
# never block the whole listing endpoint.
_IPFS_CHECK_TIMEOUT = 8.0
_MAX_CONCURRENCY = 8


def _check_cid_availability(cid: str) -> str:
    """Return 'AVAILABLE', 'UNAVAILABLE' or 'UNKNOWN' for a CID.

    AVAILABLE  : the IPFS daemon/gateway returned the content (HTTP 200).
    UNAVAILABLE: the daemon/gateway is reachable but explicitly responded that
                 the content does not exist or cannot be retrieved (non-200).
    UNKNOWN    : timeout, connection error, daemon unavailable, or any other
                 inconclusive outcome.
    """
    timeout = _IPFS_CHECK_TIMEOUT

    # 1. Local Kubo daemon (/api/v0/cat)
    if ipfs_service.IPFS_API_URL:
        try:
            response = requests.post(
                f"{ipfs_service.IPFS_API_URL}/cat",
                params={"arg": cid},
                timeout=timeout,
            )
            if response.status_code == 200:
                return "AVAILABLE"
            # Daemon is reachable and explicitly denied the content.
            return "UNAVAILABLE"
        except requests.exceptions.Timeout:
            return "UNKNOWN"
        except requests.exceptions.ConnectionError:
            # Daemon unreachable; fall through to the public gateway below.
            pass
        except Exception:
            return "UNKNOWN"

    # 2. Public IPFS gateway
    if ipfs_service.IPFS_GATEWAY:
        try:
            gateway_url = f"{ipfs_service.IPFS_GATEWAY.rstrip('/')}/{cid}"
            response = requests.get(gateway_url, timeout=timeout)
            if response.status_code == 200:
                return "AVAILABLE"
            return "UNAVAILABLE"
        except requests.exceptions.Timeout:
            return "UNKNOWN"
        except requests.exceptions.ConnectionError:
            return "UNKNOWN"
        except Exception:
            return "UNKNOWN"

    return "UNKNOWN"


@router.get("/files", response_model=Dict[str, Any])
def get_all_ipfs_files(
    db: Session = Depends(get_db),
    current_user: User = Depends(RoleChecker(["Admin"])),
    page: int = Query(1, ge=1, description="Page number (1-based)"),
    page_size: int = Query(
        _DEFAULT_PAGE_SIZE,
        ge=1,
        le=_MAX_PAGE_SIZE,
        description="Number of records per page",
    ),
):
    """
    Retrieve IPFS CIDs derived from batches with non-empty ipfs_hash. Admin only.

    Results are paginated at the database level so a slow or unavailable IPFS
    daemon cannot cause the whole listing request to time out. Each distinct CID
    within a page is availability-checked at most once (bounded concurrency,
    explicit per-check timeout), while every batch still gets its own response
    record (duplicate CIDs remain separate records).

    Availability semantics:
      - AVAILABLE : IPFS successfully retrieves the content.
      - UNAVAILABLE: IPFS explicitly confirms the content does not exist.
      - UNKNOWN   : timeout, daemon unavailable, network error, or inconclusive.
    """
    base_query = db.query(Batch).filter(
        Batch.ipfs_hash.isnot(None), Batch.ipfs_hash != ""
    )
    total = base_query.count()
    batches = (
        base_query.options(joinedload(Batch.medicine))
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    # Group batches by CID so each distinct CID is checked at most once per page.
    batches_by_cid: Dict[str, List] = {}
    for batch in batches:
        cid = (batch.ipfs_hash or "").strip()
        if cid:
            batches_by_cid.setdefault(cid, []).append(batch)

    # Check availability of distinct CIDs with bounded concurrency and a hard
    # per-check timeout so one slow CID cannot stall the listing.
    cid_status: Dict[str, str] = {}
    if batches_by_cid:
        workers = min(_MAX_CONCURRENCY, len(batches_by_cid))
        with ThreadPoolExecutor(max_workers=workers) as executor:
            future_to_cid = {
                executor.submit(_check_cid_availability, cid): cid
                for cid in batches_by_cid
            }
            for future in as_completed(future_to_cid):
                cid = future_to_cid[future]
                try:
                    cid_status[cid] = future.result(timeout=_IPFS_CHECK_TIMEOUT)
                except Exception:
                    cid_status[cid] = "UNKNOWN"

    items: List[Dict[str, Any]] = []
    for batch in batches:
        cid = (batch.ipfs_hash or "").strip()
        if not cid:
            continue
        medicine_name = None
        try:
            medicine = getattr(batch, "medicine", None)
            if medicine is not None:
                medicine_name = getattr(medicine, "name", None)
        except Exception:
            medicine_name = None
        items.append({
            "cid": cid,
            "batch_id": batch.id,
            "batch_number": batch.batch_number,
            "medicine_id": batch.medicine_id,
            "medicine_name": medicine_name,
            "status": cid_status.get(cid, "UNKNOWN"),
        })

    pages = max(1, (total + page_size - 1) // page_size)
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": pages,
    }


class PinIPFSRequest(BaseModel):
    ipfs_hash: str

class UploadIPFSRequest(BaseModel):
    name: str
    category: str
    content: str  # Expected to be Base64 encoded file content
    size: Optional[str] = None
    ipfs_hash: Optional[str] = None # This will be ignored as the new service generates the hash

@router.post("/upload", response_model=Dict[str, Any])
def upload_file_to_ipfs(
    req_body: UploadIPFSRequest,
    current_user: User = Depends(get_current_user)
):
    """
    Upload a file to IPFS. The 'content' field should be Base64 encoded.
    Requires authentication.
    """
    try:
        file_bytes = base64.b64decode(req_body.content)
        cid = ipfs_service.upload_file(file_bytes=file_bytes, filename=req_body.name)
        # Preserve API compatibility by returning a similar structure
        return {
            "name": req_body.name,
            "category": req_body.category,
            "ipfs_hash": cid,
            "size": f"{len(file_bytes)} bytes",
            "timestamp": datetime.datetime.utcnow().isoformat(),
        }
    except base64.binascii.Error:
        raise HTTPException(status_code=400, detail="Invalid Base64 content.")
    except Exception as e:
        # Catch exceptions from the IPFS service (e.g., connection error)
        raise HTTPException(status_code=503, detail=f"IPFS service error: {e}")

@router.get("/files", response_model=List[Dict[str, Any]])
def get_all_ipfs_files(
    db: Session = Depends(get_db),
    current_user: User = Depends(RoleChecker(["Admin"]))
):
    """
    Retrieve IPFS CIDs derived from batches with non-empty ipfs_hash. Admin only.
    """
    batches = db.query(Batch).filter(Batch.ipfs_hash.isnot(None)).all()
    result = []
    for batch in batches:
        cid = (batch.ipfs_hash or "").strip()
        if not cid:
            continue
        availability = "UNKNOWN"
        try:
            ipfs_service.get_file(cid)
            availability = "AVAILABLE"
        except Exception:
            availability = "UNAVAILABLE"
        medicine_name = None
        try:
            if batch.medicine is not None:
                medicine_name = getattr(batch.medicine, "name", None)
        except Exception:
            medicine_name = None
        result.append({
            "cid": cid,
            "batch_id": batch.id,
            "batch_number": batch.batch_number,
            "medicine_id": batch.medicine_id,
            "medicine_name": medicine_name,
            "status": availability,
        })
    return result

@router.post("/pin/{batch_id}", response_model=Dict[str, Any])
def pin_manifest_to_ipfs(
    batch_id: str,
    req_body: PinIPFSRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Associate/pin a decentralized IPFS manifest hash with a batch. Requires authentication.
    """
    # The new service pins automatically on upload. This endpoint now serves to
    # associate a CID with a batch record in the database.
    batch = db.query(Batch).filter(Batch.id == batch_id).first()
    if not batch:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch not found")
    
    batch.ipfs_hash = req_body.ipfs_hash
    db.commit()
    db.refresh(batch)
    
    return {"message": "IPFS hash associated with batch successfully.", "batch_id": batch.id, "ipfs_hash": batch.ipfs_hash}

@router.get("/resolve/{batch_id}", response_model=Dict[str, Any])
def resolve_ipfs_manifest(
    batch_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Resolve and retrieve the decentralized JSON metadata manifest from IPFS. Requires authentication.
    """
    batch = db.query(Batch).filter(Batch.id == batch_id).first()
    if not batch:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch not found")
    
    if not batch.ipfs_hash:
        raise HTTPException(status_code=404, detail="No IPFS hash associated with this batch.")

    try:
        file_content = ipfs_service.get_file(batch.ipfs_hash)
        return {"ipfs_hash": batch.ipfs_hash, "manifest": file_content.decode('utf-8')}
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Could not resolve CID from IPFS: {e}")


logger = logging.getLogger("ipfs_routes")


def _build_manifest(batch: Batch) -> dict:
    return {
        "document_type": "SupplyChain D-App Batch Manifest",
        "batch_id": batch.id,
        "batch_number": batch.batch_number,
        "medicine_id": batch.medicine_id,
        "quantity": batch.quantity,
        "qr_code_hash": batch.qr_code_hash,
        "manufacture_date": batch.manufacture_date.isoformat() if batch.manufacture_date else None,
        "expiry_date": batch.expiry_date.isoformat() if batch.expiry_date else None,
        "created_at": datetime.datetime.utcnow().isoformat() + "Z",
    }


def _is_valid_cid(cid: str) -> bool:
    if not cid:
        return False
    try:
        from ipaddress import ip_address
        if cid.startswith("Qm") or cid.startswith("b"):
            return True
    except Exception:
        pass
    return False


@router.post("/reconcile", response_model=Dict[str, Any])
def reconcile_ipfs_hashes(
    db: Session = Depends(get_db),
    current_user: User = Depends(RoleChecker(["Admin"]))
):
    """
    Admin-only: Find batches with missing or unresolvable IPFS CIDs,
    upload a real manifest to Kubo, and store the real CID.
    """
    batches = db.query(Batch).all()
    checked = 0
    registered = 0
    already_valid = 0
    failed = 0
    details = []

    for batch in batches:
        checked += 1
        cid = batch.ipfs_hash
        try:
            if not cid or not _is_valid_cid(cid):
                raise RuntimeError("Missing or invalid CID format")

            ipfs_service.get_file(cid)
            already_valid += 1
            details.append({
                "batch_id": batch.id,
                "batch_number": batch.batch_number,
                "ipfs_hash": cid,
                "status": "already_valid",
            })
        except Exception:
            try:
                manifest = _build_manifest(batch)
                real_cid = ipfs_service.upload_json(manifest)
                batch.ipfs_hash = real_cid
                db.commit()
                db.refresh(batch)
                registered += 1
                details.append({
                    "batch_id": batch.id,
                    "batch_number": batch.batch_number,
                    "ipfs_hash": real_cid,
                    "status": "registered",
                })
            except Exception as e:
                failed += 1
                logger.error(f"IPFS reconcile failed for batch {batch.id}: {e}")
                details.append({
                    "batch_id": batch.id,
                    "batch_number": batch.batch_number,
                    "status": "failed",
                    "error": str(e),
                })

    return {
        "checked": checked,
        "registered": registered,
        "already_valid": already_valid,
        "failed": failed,
        "details": details,
    }
