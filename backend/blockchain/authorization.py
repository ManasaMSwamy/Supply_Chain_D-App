"""Stage 3: on-chain authorization guards for the Sepolia write paths.

These helpers encode the *actual* permissions enforced by
``contracts/SupplyChain.sol``:

- ``approveManufacturer`` / ``revokeManufacturer`` -> ``onlyOwner``
- ``registerMedicine`` / ``storeBatch``           -> ``onlyApprovedManufacturer``
- ``transferOwnership``                          -> ``batchExists`` and
  ``currentOwner == msg.sender``

The guards never weaken the contract: they refuse to proceed unless the chain
itself would accept the call. They hold no private key and perform no writes.
"""

from __future__ import annotations

from typing import Any, Optional

# Methods that only the contract owner may call. The routine backend must never
# sign these; they are prepared for offline owner-wallet signing instead.
OWNER_ONLY_METHODS = frozenset({"approveManufacturer", "revokeManufacturer"})

# Methods restricted to approved manufacturers.
APPROVED_MANUFACTURER_METHODS = frozenset({"registerMedicine", "storeBatch"})


class AuthorizationError(RuntimeError):
    """Raised when a write is not authorized by the on-chain permissions."""


def ensure_verified_wallet(user: Any) -> str:
    """Return the user's verified wallet address or raise.

    A wallet address supplied by the frontend is never trusted; the user must
    have completed the Stage 2 cryptographic ownership proof (both the address
    and the verification timestamp must be present).
    """
    if user is None:
        raise AuthorizationError("authentication required")
    address = getattr(user, "blockchain_address", None)
    verified_at = getattr(user, "blockchain_address_verified_at", None)
    if not address or not verified_at:
        raise AuthorizationError(
            "manufacturer wallet ownership is not verified; complete wallet verification first"
        )
    return address


def is_approved_manufacturer(contract: Any, address: str) -> bool:
    """Read ``approvedManufacturers(address)`` from the deployed contract."""
    return bool(contract.functions.approvedManufacturers(address).call())


def ensure_approved_manufacturer(contract: Any, address: str) -> None:
    """Raise unless ``address`` is an approved manufacturer on-chain."""
    if not is_approved_manufacturer(contract, address):
        raise AuthorizationError(
            f"{address} is not an approved manufacturer on the deployed contract"
        )


def get_onchain_current_owner(contract: Any, batch_id: str) -> str:
    """Return the current on-chain owner address for ``batch_id``."""
    data = contract.functions.getBatch(batch_id).call()
    # getBatch returns (id, batchNumber, medicineCode, quantity, qrCodeValue,
    #                    currentOwner, ipfsHash, isVerified)
    return data[5]


def ensure_current_owner(contract: Any, batch_id: str, address: str) -> str:
    """Raise unless ``address`` is the current on-chain owner of the batch."""
    owner = get_onchain_current_owner(contract, batch_id)
    if not owner or owner.lower() != address.lower():
        raise AuthorizationError(
            "signing address is not the current on-chain owner of this batch"
        )
    return owner


def assert_owner_only(method: str) -> None:
    """Raise unless ``method`` is an owner-only contract method."""
    if method not in OWNER_ONLY_METHODS:
        raise AuthorizationError(f"{method} is not an owner-only method")


def assert_not_owner_only(method: str) -> None:
    """Raise if ``method`` is owner-only (routine signer must never call it)."""
    if method in OWNER_ONLY_METHODS:
        raise AuthorizationError(
            f"{method} is owner-only and must be signed offline by the owner wallet"
        )


def idempotency_key(action: str, *parts: Any) -> str:
    """Build a stable idempotency key, e.g. ``registerMedicine:MED-1``."""
    return ":".join([action, *[str(part) for part in parts]])


def resolve_optional_address(value: Optional[str]) -> Optional[str]:
    """Best-effort checksum normalization used for comparisons/logs."""
    if not value:
        return None
    try:
        from web3 import Web3

        return Web3.to_checksum_address(value)
    except Exception:
        return value