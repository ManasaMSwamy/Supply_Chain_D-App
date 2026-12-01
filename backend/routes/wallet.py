"""Stage 2: secure manufacturer wallet-ownership verification.

A wallet address supplied by the frontend is never trusted on its own. The user
must prove control of the wallet by signing a single-use, short-lived challenge:

    POST /api/wallet/nonce   -> issue a 256-bit nonce bound to (user, address, chain)
    POST /api/wallet/verify  -> recover the signer and bind the address on success

Both endpoints require authentication (``get_current_user``).
"""

import datetime
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..auth.dependencies import get_current_user
from ..blockchain.networks import SEPOLIA_CHAIN_ID
from ..blockchain.wallet import (
    build_wallet_login_message,
    normalize_address,
    verify_wallet_signature,
)
from ..database import get_db
from ..models import AuditLog, User, WalletVerificationChallenge

router = APIRouter(prefix="/wallet", tags=["Wallet Verification"])

# Challenges expire within five minutes (plan §7.4).
NONCE_TTL_SECONDS = 300


class NonceRequest(BaseModel):
    address: str


class VerifyRequest(BaseModel):
    address: str
    nonce: str
    signature: str


# Stage 13: canonical method signatures the backend will accept for a
# client-broadcast transaction. Anything not listed here is rejected so a caller
# cannot verify an arbitrary contract call.
METHOD_SIGNATURES = {
    "registerMedicine": "registerMedicine(string,string,string)",
    "storeBatch": "storeBatch(string,string,string,uint256,string,string)",
    "transferOwnership": "transferOwnership(string,address)",
}


class VerifyReceiptRequest(BaseModel):
    tx_hash: str
    method: str
    args: list = []


def _now() -> datetime.datetime:
    return datetime.datetime.utcnow()


def _mask(address: str | None) -> str | None:
    """Mask an address for audit logs; never log secrets or signatures."""
    if not address:
        return None
    return f"{address[:6]}...{address[-4:]}" if len(address) > 10 else address


def _address_claimed_by_other(db: Session, address: str, user_id: str) -> bool:
    return (
        db.query(User)
        .filter(
            User.blockchain_address.isnot(None),
            func.lower(User.blockchain_address) == address.lower(),
            User.id != user_id,
        )
        .first()
        is not None
    )


@router.post("/nonce")
def issue_nonce(
    payload: NonceRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Issue a single-use, expiring challenge for the given wallet address."""
    try:
        address = normalize_address(payload.address)
    except (ValueError, RuntimeError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid wallet address.",
        )

    if _address_claimed_by_other(db, address, current_user.id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This wallet address is already linked to another account.",
        )

    now = _now()
    expires_at = now + datetime.timedelta(seconds=NONCE_TTL_SECONDS)
    nonce = uuid.uuid4().hex + uuid.uuid4().hex  # 256 bits of randomness
    issued_at = now.isoformat()
    expires_iso = expires_at.isoformat()

    # Invalidate any outstanding challenges for this user/address pair so only
    # the newest challenge can be used.
    db.query(WalletVerificationChallenge).filter(
        WalletVerificationChallenge.user_id == current_user.id,
        func.lower(WalletVerificationChallenge.address) == address.lower(),
        WalletVerificationChallenge.consumed.is_(False),
    ).update(
        {
            WalletVerificationChallenge.consumed: True,
            WalletVerificationChallenge.consumed_at: now,
        },
        synchronize_session=False,
    )

    message = build_wallet_login_message(
        user_id=current_user.id,
        address=address,
        chain_id=SEPOLIA_CHAIN_ID,
        nonce=nonce,
        issued_at=issued_at,
        expires_at=expires_iso,
    )

    challenge = WalletVerificationChallenge(
        id=str(uuid.uuid4()),
        user_id=current_user.id,
        address=address,
        chain_id=SEPOLIA_CHAIN_ID,
        nonce=nonce,
        message=message,
        issued_at=now,
        expires_at=expires_at,
        consumed=False,
    )
    db.add(challenge)
    db.commit()

    return {
        "address": address,
        "chain_id": SEPOLIA_CHAIN_ID,
        "nonce": nonce,
        "message": message,
        "issued_at": issued_at,
        "expires_at": expires_iso,
    }


@router.post("/verify")
def verify_wallet(
    payload: VerifyRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Verify ownership of a wallet and bind it to the authenticated user."""
    try:
        address = normalize_address(payload.address)
    except (ValueError, RuntimeError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid wallet address.",
        )

    if not payload.signature:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Signature is required.",
        )

    # Reject if the wallet is already bound to a different user.
    if _address_claimed_by_other(db, address, current_user.id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This wallet address is already linked to another account.",
        )

    challenge = (
        db.query(WalletVerificationChallenge)
        .filter(
            WalletVerificationChallenge.nonce == payload.nonce,
            WalletVerificationChallenge.user_id == current_user.id,
            func.lower(WalletVerificationChallenge.address) == address.lower(),
        )
        .first()
    )
    if challenge is None:
        # Unknown nonce, or bound to a different user/address.
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or already-used challenge.",
        )

    now = _now()
    if challenge.consumed:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Challenge already used.",
        )
    if now > challenge.expires_at:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Challenge has expired.",
        )

    if not verify_wallet_signature(challenge.message, payload.signature, address):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Signature does not match the wallet address.",
        )

    # Atomically consume the challenge (guards against concurrent replay).
    consumed = (
        db.query(WalletVerificationChallenge)
        .filter(
            WalletVerificationChallenge.id == challenge.id,
            WalletVerificationChallenge.consumed.is_(False),
        )
        .update(
            {
                WalletVerificationChallenge.consumed: True,
                WalletVerificationChallenge.consumed_at: now,
            },
            synchronize_session=False,
        )
    )
    if consumed == 0:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Challenge already used.",
        )

    previous = current_user.blockchain_address
    current_user.blockchain_address = address
    current_user.blockchain_address_verified_at = now

    audit = AuditLog(
        id=str(uuid.uuid4()),
        user_id=current_user.id,
        action="WalletAddressVerified",
        table_name="users",
        record_id=current_user.id,
        old_value=_mask(previous),
        new_value=f"address={_mask(address)}",
    )
    db.add(audit)
    db.commit()
    db.refresh(current_user)

    return {
        "status": "VERIFIED",
        "address": current_user.blockchain_address,
        "chain_id": SEPOLIA_CHAIN_ID,
        "verified_at": current_user.blockchain_address_verified_at.isoformat(),
    }


@router.post("/verify-receipt")
def verify_receipt(
    payload: VerifyReceiptRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Verify a client-broadcast transaction against the bound wallet (Stage 13).

    The browser signs and broadcasts with the user's own wallet (Model B); the
    backend never holds a key for this. The receipt is accepted only when the
    chain, contract, sender, method, and arguments all match. This endpoint is
    read-only: it never mutates batches/medicines or sends transactions.
    """
    if not current_user.blockchain_address:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="A verified wallet address is required before verifying receipts.",
        )
    if current_user.blockchain_address_verified_at is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Wallet ownership has not been verified.",
        )

    signature = METHOD_SIGNATURES.get(payload.method)
    if signature is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported contract method.",
        )

    try:
        from ..blockchain.blockchain import connect_to_sepolia
        from ..blockchain.contract import load_contract
        from ..services.client_tx_verification import (
            ReceiptVerificationError,
            verify_client_transaction,
        )

        w3 = connect_to_sepolia()
        contract = load_contract(w3, allow_mock=False)
        result = verify_client_transaction(
            w3,
            contract,
            payload.tx_hash,
            expected_sender=current_user.blockchain_address,
            expected_method=signature,
            expected_args=tuple(payload.args),
            expected_chain_id=SEPOLIA_CHAIN_ID,
        )
    except ReceiptVerificationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        )
    except HTTPException:
        raise
    except Exception:  # noqa: BLE001 - never leak internals
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Blockchain receipt verification is unavailable.",
        )

    audit = AuditLog(
        id=str(uuid.uuid4()),
        user_id=current_user.id,
        action="ClientTxReceiptVerified",
        table_name="users",
        record_id=current_user.id,
        old_value=None,
        new_value=f"tx={_mask(result['tx_hash'])} method={payload.method}",
    )
    db.add(audit)
    db.commit()

    return {
        "status": "VERIFIED",
        "method": payload.method,
        "tx_hash": result["tx_hash"],
        "from": result["from"],
        "to": result["to"],
        "chain_id": result["chain_id"],
        "block_number": result["block_number"],
    }