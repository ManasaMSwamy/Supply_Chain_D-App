from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Dict, Any

from ..database import get_db
from ..schemas.schemas import BlockchainTransactionResponse, BlockchainTransactionCreate
from ..services.blockchain_service import BlockchainService
from ..auth.dependencies import get_current_user, RoleChecker
from ..models import User, Batch

router = APIRouter(prefix="/blockchain", tags=["Blockchain Ledger"])

_admin_only = RoleChecker(["Admin"])


@router.get("/all", response_model=List[BlockchainTransactionResponse])
def get_all_blockchain_transactions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Retrieve all blockchain transaction history across all batches. Requires authentication.
    """
    return BlockchainService.get_all_transactions(db)


@router.get("/history/{batch_id}", response_model=List[BlockchainTransactionResponse])
def get_blockchain_history(
    batch_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Retrieve blockchain transaction history for a specific batch. Requires authentication.
    """
    return BlockchainService.get_blockchain_history(db, batch_id)


@router.get("/sync/{batch_id}", response_model=Dict[str, Any])
def sync_ledger_state(
    batch_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Synchronize smart contract and verify ledger state integrity. Requires authentication.
    """
    try:
        return BlockchainService.sync_ledger_state(db, batch_id)
    except RuntimeError as e:
        # Ganache unavailable or contract not deployed. Surface a clean 503 so the
        # UI can show a meaningful "blockchain offline" state instead of a 500.
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(e),
        )


@router.post("/transaction", response_model=BlockchainTransactionResponse, status_code=status.HTTP_201_CREATED)
def record_on_chain_transaction(
    tx_in: BlockchainTransactionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Record an on-chain transaction event. Requires authentication.
    """
    return BlockchainService.record_on_chain_tx(db, tx_in)


@router.post("/reconcile", response_model=Dict[str, Any])
def reconcile_blockchain(
    db: Session = Depends(get_db),
    admin: User = Depends(_admin_only),
):
    """
    Reconcile all database batches against the deployed blockchain contract.
    Registers any database batches that are missing on-chain.
    Admin only.
    """
    from ..blockchain.blockchain import reconcile_batch_on_blockchain, connect_to_blockchain, load_deployed_contract

    try:
        w3 = connect_to_blockchain()
        contract = load_deployed_contract(w3)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Cannot connect to blockchain: {e}",
        )

    batches = db.query(Batch).all()
    results = []
    checked = 0
    already_registered = 0
    registered = 0
    failed = 0

    for batch in batches:
        checked += 1
        medicine = batch.medicine
        medicine_code = medicine.code if medicine else ""
        result = reconcile_batch_on_blockchain(
            batch_id=batch.id,
            batch_number=batch.batch_number,
            medicine_code=medicine_code,
            quantity=batch.quantity or 0,
            qr_code_value=batch.qr_code_hash or "",
            ipfs_hash=batch.ipfs_hash or "",
        )
        results.append(result)

        if result["action"] == "already_registered":
            already_registered += 1
            batch.blockchain_registration_status = "SUCCESS"
            if not batch.blockchain_tx_hash and result.get("tx_hash"):
                batch.blockchain_tx_hash = result["tx_hash"]
        elif result["action"] == "registered":
            registered += 1
            batch.blockchain_registration_status = "SUCCESS"
            batch.blockchain_tx_hash = result.get("tx_hash")
        else:
            failed += 1
            batch.blockchain_registration_status = "FAILED"
            batch.blockchain_tx_hash = None

    db.commit()

    return {
        "checked": checked,
        "already_registered": already_registered,
        "registered": registered,
        "failed": failed,
        "details": results,
    }



@router.post("/reconcile/{batch_id}", response_model=Dict[str, Any])
def reconcile_single_batch(
    batch_id: str,
    db: Session = Depends(get_db),
    admin: User = Depends(_admin_only),
):
    from ..blockchain.blockchain import reconcile_batch_on_blockchain, connect_to_blockchain, load_deployed_contract
    from ..models.audit_log import AuditLog
    import json

    batch = db.query(Batch).filter(Batch.id == batch_id).first()
    if not batch:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="BATCH_NOT_FOUND")

    try:
        w3 = connect_to_blockchain()
        contract = load_deployed_contract(w3)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=f"BLOCKCHAIN_UNAVAILABLE: {e}")

    # Chain ID validation is now done in connect_to_blockchain based on BLOCKCHAIN_CHAIN_ID env var
    # No longer hardcoded to 1337

    medicine = batch.medicine
    medicine_code = medicine.code if medicine else ""
    previous_status = batch.blockchain_registration_status
    previous_hash = batch.blockchain_tx_hash

    try:
        contract.functions.getBatch(batch_id).call()
        is_verified = contract.functions.verifyBatch(batch_id).call()
        result = {
            "batch_id": batch_id,
            "batch_number": batch.batch_number,
            "action": "already_registered",
            "tx_hash": previous_hash,
            "block_number": None,
            "detail": "Batch is already registered on-chain.",
            "on_chain_verified": is_verified,
        }
    except Exception as error:
        if "Batch does not exist" not in str(error):
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"BLOCKCHAIN_LOOKUP_FAILED: {error}")
        result = reconcile_batch_on_blockchain(
            batch_id=batch.id,
            batch_number=batch.batch_number,
            medicine_code=medicine_code,
            quantity=batch.quantity or 0,
            qr_code_value=batch.qr_code_hash or "",
            ipfs_hash=batch.ipfs_hash or "",
        )

    if result.get("action") == "registered":
        try:
            contract.functions.getBatch(batch_id).call()
            verified = contract.functions.verifyBatch(batch_id).call()
        except Exception:
            verified = False
        if not verified:
            batch.blockchain_registration_status = "FAILED"
            db.commit()
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="REGISTRATION_FAILED")
        batch.blockchain_registration_status = "SUCCESS"
        batch.blockchain_tx_hash = result.get("tx_hash")
    elif result.get("action") == "already_registered":
        batch.blockchain_registration_status = "SUCCESS"
        if not batch.blockchain_tx_hash and result.get("tx_hash"):
            batch.blockchain_tx_hash = result.get("tx_hash")
    elif result.get("action") == "failed":
        batch.blockchain_registration_status = "FAILED"
        db.commit()
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"REGISTRATION_FAILED: {result.get('detail')}")

    db.commit()

    audit = AuditLog(
        user_id=admin.id,
        action="RECONCILE_SINGLE_BATCH",
        table_name="batches",
        record_id=batch_id,
        old_value=json.dumps({"status": previous_status, "tx_hash": previous_hash}),
        new_value=json.dumps({"status": batch.blockchain_registration_status, "tx_hash": batch.blockchain_tx_hash}),
    )
    db.add(audit)
    db.commit()

    final_status = "ALREADY_REGISTERED" if result.get("action") == "already_registered" else "VERIFIED"
    return {
        "status": final_status,
        "batch_id": batch_id,
        "batch_number": batch.batch_number,
        "tx_hash": batch.blockchain_tx_hash,
        "contract_address": contract.address,
        "chain_id": w3.eth.chain_id,
    }


# ---------------------------------------------------------------------------
# Read-only historical reconciliation (Stage 4 / plan §8.1)
# ---------------------------------------------------------------------------
@router.get("/reconciliation")
def get_reconciliation(
    db: Session = Depends(get_db),
    admin: User = Depends(_admin_only),
):
    """Read-only comparison of DB batches against the Sepolia contract.

    Never writes, never registers historical batches, never sends transactions.
    Admin only.
    """
    from ..blockchain.blockchain import connect_to_blockchain, load_deployed_contract
    from ..services.reconciliation_service import reconcile_all, summarize

    try:
        w3 = connect_to_blockchain()
        contract = load_deployed_contract(w3, allow_mock=False)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Cannot connect to blockchain: {e}",
        )

    rows = reconcile_all(db, contract)
    return {
        "read_only": True,
        "chain_id": w3.eth.chain_id,
        "contract_address": contract.address,
        "summary": summarize(rows),
        "records": rows,
    }


@router.get("/reconciliation/download")
def download_reconciliation(
    format: str = "csv",
    db: Session = Depends(get_db),
    admin: User = Depends(_admin_only),
):
    """Download the read-only reconciliation report as CSV or JSON. Admin only."""
    import csv
    import io
    import json

    from fastapi.responses import Response

    from ..blockchain.blockchain import connect_to_blockchain, load_deployed_contract
    from ..services.reconciliation_service import reconcile_all, summarize

    try:
        w3 = connect_to_blockchain()
        contract = load_deployed_contract(w3, allow_mock=False)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Cannot connect to blockchain: {e}",
        )

    rows = reconcile_all(db, contract)
    export_format = (format or "csv").lower()

    if export_format == "json":
        content = json.dumps(
            {"read_only": True, "summary": summarize(rows), "records": rows},
            indent=2,
            default=str,
        )
        media_type = "application/json"
        filename = "reconciliation.json"
    else:
        buffer = io.StringIO()
        fieldnames = [
            "batch_id",
            "batch_number",
            "ipfs_cid",
            "legacy_tx_hash",
            "legacy_tx_source",
            "sepolia_tx_hash",
            "registration_status",
            "sepolia_presence",
            "category",
            "mismatched_fields",
        ]
        writer = csv.DictWriter(buffer, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)
        content = buffer.getvalue()
        media_type = "text/csv"
        filename = "reconciliation.csv"

    return Response(
        content=content,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )
