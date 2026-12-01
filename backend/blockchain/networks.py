"""Network configuration and helpers for Sepolia production integration.

This module is intentionally free of any secret material. It centralises the
Sepolia chain id, production-mode detection, and safe (credential-redacting)
URL handling so that no RPC credential is ever written to logs.
"""

from __future__ import annotations

import os
from urllib.parse import urlsplit, urlunsplit

# Sepolia public testnet chain id (EIP-155).
SEPOLIA_CHAIN_ID = 11155111

# Status values for the DB-backed nonce allocation rows.
NONCE_PENDING = "PENDING"
NONCE_SENT = "SENT"
NONCE_CONFIRMED = "CONFIRMED"
NONCE_FAILED = "FAILED"

# Status values for the idempotency ledger rows.
IDEM_IN_PROGRESS = "IN_PROGRESS"
IDEM_CONFIRMED = "CONFIRMED"
IDEM_FAILED = "FAILED"

# Stage 14: client-broadcast (Model B) operation lifecycle. A manufacturer signs
# and broadcasts with their own wallet; the backend only ever advances these
# states after independently verifying the on-chain receipt.
OP_CREATED = "CREATED"
OP_AWAITING_SIGNATURE = "AWAITING_WALLET_SIGNATURE"
OP_SUBMITTED = "SUBMITTED"
OP_PENDING = "PENDING_CONFIRMATION"
OP_CONFIRMED = "CONFIRMED"
OP_FAILED = "FAILED"

# Terminal states (no further transitions expected).
OP_TERMINAL_STATES = (OP_CONFIRMED, OP_FAILED)


def is_production_mode() -> bool:
    """True when the process must use strict production blockchain settings.

    Production is signalled by ``ENVIRONMENT=production`` or
    ``BLOCKCHAIN_PRODUCTION_MODE=true``. Ganache fallback is never allowed in
    production.
    """
    env = os.getenv("ENVIRONMENT", "").lower()
    flag = os.getenv("BLOCKCHAIN_PRODUCTION_MODE", "").lower()
    return env == "production" or flag == "true"


def redact_rpc_url(url: str | None) -> str:
    """Return a log-safe representation of an RPC URL.

    Strips any embedded credentials (userinfo) and query string so that
    provider keys passed as ``https://host/<key>`` or ``user:pass@host`` are
    never emitted to logs. Only scheme + host + port are preserved.
    """
    if not url:
        return "<unset>"
    try:
        parts = urlsplit(url)
    except Exception:
        return "<redacted>"
    host = parts.hostname or "<host>"
    try:
        port = parts.port
    except ValueError:
        port = None
    netloc = host if port is None else f"{host}:{port}"
    return urlunsplit((parts.scheme or "<scheme>", netloc, "", "", ""))


def sepolia_rpc_url() -> str:
    """Return the configured Sepolia RPC URL or raise in production.

    In production ``BLOCKCHAIN_RPC_URL`` must be set explicitly; there is no
    Ganache fallback.
    """
    url = os.getenv("BLOCKCHAIN_RPC_URL")
    if not url and is_production_mode():
        raise RuntimeError(
            "Production mode requires BLOCKCHAIN_RPC_URL to be set "
            "(Ganache fallback is disabled)."
        )
    return url or ""