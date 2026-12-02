"""Stage 14: client-broadcast (Model B) operation endpoints.

The manufacturer builds, signs, and broadcasts the transaction with their own
wallet. The backend creates the operation intent, then independently verifies the
submitted receipt before marking it CONFIRMED and synchronizing records.
"""

import os

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..auth.dependencies import get_current_user
from ..blockchain.networks import OP_CONFIRMED, SEPOLIA_CHAIN_ID
from ..database import get_db
from ..models.user import User
from ..services import chain_operation_service as svc

router = APIRouter(prefix="/chain", tags=["Chain Operations (Model B)"])


class CreateOperationRequest(BaseModel):
    method: str
    args: list = []


class ReceiptRequest(BaseModel):
    tx_hash: str


class VerifyDeploymentRequest(BaseModel):
    tx_hash: str


def _contract_address() -> str:
    address = os.getenv("CONTRACT_ADDRESS")
    if not address or address == "0x0000000000000000000000000000000000000000":
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="CONTRACT_ADDRESS is not configured.",
        )
    return address


def _load_w3_contract():
    try:
        from ..blockchain.blockchain import connect_to_sepolia, load_deployed_contract

        w3 = connect_to_sepolia()
        contract = load_deployed_contract(w3, allow_mock=False)
        return w3, contract
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Blockchain connection is unavailable.",
        )


@router.post("/operations")
def create_operation(
    payload: CreateOperationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create an operation intent for the manufacturer to sign in MetaMask."""
    if not current_user.blockchain_address:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="A verified wallet address is required.",
        )
    contract_address = _contract_address()
    try:
        op = svc.create_operation(db, current_user, payload.method, payload.args)
    except svc.ValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except svc.OperationError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))

    op.contract_address = contract_address
    db.commit()
    return {
        "operation_id": op.id,
        "method": op.method,
        "method_signature": op.method_signature,
        "contract_address": contract_address,
        "chain_id": SEPOLIA_CHAIN_ID,
        "args": op.args_json,
        "status": op.status,
    }


@router.get("/operations/{op_id}")
def get_operation(
    op_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        op = svc.get_operation(db, op_id, current_user)
    except svc.OperationError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    return {
        "operation_id": op.id,
        "method": op.method,
        "status": op.status,
        "tx_hash": op.tx_hash,
        "chain_id": op.chain_id,
        "detail": op.detail,
    }


@router.post("/operations/{op_id}/receipt")
def submit_receipt(
    op_id: str,
    payload: ReceiptRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Verify a client-broadcast receipt and synchronize records exactly once."""
    if not current_user.blockchain_address or current_user.blockchain_address_verified_at is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Wallet ownership must be verified before submitting receipts.",
        )
    try:
        op = svc.get_operation(db, op_id, current_user)
    except svc.OperationError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))

    if op.status == OP_CONFIRMED:
        return svc._confirmed_payload(op)

    w3, contract = _load_w3_contract()
    try:
        return svc.submit_receipt(db, w3, contract, op, payload.tx_hash)
    except svc.ReceiptRejected as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        )
    except svc.OperationConflict as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    except svc.OperationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.get("/deploy-prepare")
def deploy_prepare(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return validated deployment data (compile + ABI/bytecode) for MetaMask signing.

    Read-only: never signs, never uses a private key, never broadcasts.
    """
    from ..blockchain.deploy_prepare import build_deploy_artifact, DeployPrepareError

    try:
        return build_deploy_artifact()
    except DeployPrepareError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.get("/rpc-status")
def rpc_status(
    current_user: User = Depends(get_current_user),
):
    """Read-only diagnostic: verify Sepolia RPC connectivity and chain ID.

    Returns only connection status, chain ID, and network name. Never exposes
    the RPC URL, API key, credentials, or exception details.
    """
    from ..blockchain.blockchain import connect_to_sepolia

    try:
        w3 = connect_to_sepolia()
        chain_id = int(w3.eth.chain_id)
        if chain_id != SEPOLIA_CHAIN_ID:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Blockchain RPC is unavailable.",
            )
        return {
            "connected": True,
            "chain_id": chain_id,
            "network": "sepolia",
        }
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Blockchain RPC is unavailable.",
        )


@router.post("/verify-deployment")
def verify_deployment(
    payload: VerifyDeploymentRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Independently verify a MetaMask deployment receipt (read-only)."""
    from ..blockchain.deploy_prepare import validate_deployer
    from ..services.deploy_verification import (
        DeploymentVerificationError,
        verify_deployment as verify,
    )

    expected = os.getenv("DEPLOYER_ADDRESS")
    if not expected:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="DEPLOYER_ADDRESS is not configured.",
        )
    try:
        expected = validate_deployer(expected)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="DEPLOYER_ADDRESS is invalid.",
        )

    w3, _contract = _load_w3_contract()
    try:
        return verify(w3, payload.tx_hash, expected_deployer=expected)
    except DeploymentVerificationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        )