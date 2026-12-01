"""Routine (hot) wallet signer for Sepolia write paths.

Security properties:
- Loads ONLY the routine private key (``BLOCKCHAIN_ROUTINE_PRIVATE_KEY``).
- The contract owner key is NEVER loaded here (owner ops stay offline).
- The private key is never logged, repr'd, or included in exceptions.
- Produces a raw signed transaction suitable for ``eth_sendRawTransaction``.
"""

from __future__ import annotations

import logging
import os

logger = logging.getLogger("blockchain_signer")

try:
    from eth_account import Account
    from web3 import Web3
    WEB3_AVAILABLE = True
except ModuleNotFoundError:  # pragma: no cover - environment dependent
    Account = None  # type: ignore
    Web3 = None  # type: ignore
    WEB3_AVAILABLE = False


class SignerConfigurationError(RuntimeError):
    """Raised when the routine signer is not configured."""


class RoutineSigner:
    """Signs transactions with the routine backend hot wallet.

    The signer deliberately exposes only the public address and a ``sign``
    method. The private key is held in a private attribute and is never
    rendered into logs or error messages.
    """

    def __init__(self, private_key: str | None = None):
        if not WEB3_AVAILABLE:
            raise SignerConfigurationError(
                "web3/eth-account not available; cannot create routine signer"
            )
        key = private_key or os.getenv("BLOCKCHAIN_ROUTINE_PRIVATE_KEY")
        if not key:
            raise SignerConfigurationError(
                "BLOCKCHAIN_ROUTINE_PRIVATE_KEY is not configured"
            )
        try:
            self._account = Account.from_key(key)
        except Exception as exc:  # do not include the key in the message
            raise SignerConfigurationError(
                "BLOCKCHAIN_ROUTINE_PRIVATE_KEY is invalid"
            ) from exc
        self.address = Web3.to_checksum_address(self._account.address)

    def sign(self, transaction: dict):
        """Sign a transaction dict and return the signed object.

        The returned object exposes ``raw_transaction`` (eth-account >= 0.13)
        or ``rawTransaction`` (older). Callers must not log the result.
        """
        return self._account.sign_transaction(transaction)

    @staticmethod
    def raw_from_signed(signed) -> bytes:
        raw = getattr(signed, "raw_transaction", None)
        if raw is None:
            raw = getattr(signed, "rawTransaction", None)
        if raw is None:
            raise SignerConfigurationError("signed transaction has no raw payload")
        return raw


def get_configured_signer() -> "RoutineSigner | None":
    """Return a RoutineSigner when the routine key is configured, else None.

    Returning ``None`` (instead of raising) lets callers fall back to the legacy
    development path while production (with ``BLOCKCHAIN_ROUTINE_PRIVATE_KEY``)
    always uses the authorized Sepolia path.
    """
    try:
        return RoutineSigner()
    except SignerConfigurationError:
        return None


def require_configured_signer() -> "RoutineSigner | None":
    """Return the routine signer, or raise a clear error in production.

    In production a missing signer is a configuration error and must NEVER fall
    back to Ganache/mock. Outside production ``None`` is returned so the legacy
    local-development path can be used.
    """
    from .networks import is_production_mode

    signer = get_configured_signer()
    if signer is None and is_production_mode():
        raise SignerConfigurationError(
            "BLOCKCHAIN_ROUTINE_PRIVATE_KEY is not configured in production; "
            "refusing to fall back to Ganache/mock"
        )
    return signer