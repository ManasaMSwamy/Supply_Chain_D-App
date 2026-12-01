"""
Stage 12: Sepolia testnet readiness checks (read-only, no secrets, no transactions).

Provides pure, unit-testable validators plus a CLI that inspects the CURRENT
environment. It NEVER prints or logs private keys, NEVER sends transactions, and
NEVER deploys. Missing configuration is reported as a safe failure (never a
silent Ganache/mock fallback).

CLI:
    python -m backend.blockchain.readiness
"""

from __future__ import annotations

import os
import sys
from typing import Any, Optional

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from backend.blockchain.networks import SEPOLIA_CHAIN_ID, is_production_mode, redact_rpc_url

try:  # optional at import time; tests may monkeypatch this symbol
    from web3 import Web3
except Exception:  # pragma: no cover
    Web3 = None

ZERO_ADDRESS = "0x0000000000000000000000000000000000000000"


class ReadinessError(RuntimeError):
    """Raised when a readiness check fails."""


def _checksum(address: Optional[str]) -> str:
    if not address or not isinstance(address, str):
        raise ReadinessError("address is required")
    candidate = address.strip()
    if not candidate.startswith("0x") or len(candidate) != 42:
        raise ReadinessError("address must be a 0x-prefixed 20-byte hex string")
    try:
        from web3 import Web3

        return Web3.to_checksum_address(candidate)
    except Exception as exc:
        raise ReadinessError("invalid address") from exc


def validate_chain_id(actual: int, expected: int = SEPOLIA_CHAIN_ID) -> int:
    if int(actual) != int(expected):
        raise ReadinessError(f"chain ID mismatch: {actual} != {expected} (Sepolia)")
    return int(actual)


def validate_contract_address(address: Optional[str]) -> str:
    checksum = _checksum(address)
    if checksum.lower() == ZERO_ADDRESS:
        raise ReadinessError("contract address is the zero address")
    return checksum


def validate_routine_address(address: Optional[str]) -> str:
    return _checksum(address)


def validate_owner_address(address: Optional[str]) -> str:
    return _checksum(address)


def ensure_distinct(owner: str, routine: str) -> None:
    if owner.lower() == routine.lower():
        raise ReadinessError("owner and routine addresses must be different")


def check_balance_wei(w3: Any, address: str) -> int:
    return int(w3.eth.get_balance(_checksum(address)))


def format_ether(wei: int) -> float:
    try:
        from web3 import Web3

        return float(Web3.from_wei(int(wei), "ether"))
    except Exception:
        return float(int(wei) / 1e18)


def contract_has_code(w3: Any, address: str) -> bool:
    code = w3.eth.get_code(_checksum(address))
    return bool(code)


def production_config_check(env: Optional[dict] = None) -> dict:
    """Inspect config presence/format. Never reads or prints the private key value."""
    env = env if env is not None else os.environ
    missing, invalid, warnings = [], [], []

    rpc = env.get("BLOCKCHAIN_RPC_URL")
    if not rpc:
        missing.append("BLOCKCHAIN_RPC_URL")

    # Presence only — the key value is never read into the report.
    if not env.get("BLOCKCHAIN_ROUTINE_PRIVATE_KEY"):
        missing.append("BLOCKCHAIN_ROUTINE_PRIVATE_KEY")

    routine = env.get("BLOCKCHAIN_ROUTINE_ADDRESS")
    if not routine:
        missing.append("BLOCKCHAIN_ROUTINE_ADDRESS")
    else:
        try:
            routine = validate_routine_address(routine)
        except ReadinessError as exc:
            invalid.append(f"BLOCKCHAIN_ROUTINE_ADDRESS: {exc}")

    owner = env.get("BLOCKCHAIN_OWNER_ADDRESS")
    if not owner:
        missing.append("BLOCKCHAIN_OWNER_ADDRESS")
    else:
        try:
            owner = validate_owner_address(owner)
        except ReadinessError as exc:
            invalid.append(f"BLOCKCHAIN_OWNER_ADDRESS: {exc}")

    contract = env.get("CONTRACT_ADDRESS")
    if not contract:
        missing.append("CONTRACT_ADDRESS")
    else:
        try:
            validate_contract_address(contract)
        except ReadinessError as exc:
            invalid.append(f"CONTRACT_ADDRESS: {exc}")

    chain_env = env.get("BLOCKCHAIN_CHAIN_ID")
    if chain_env:
        try:
            validate_chain_id(int(chain_env))
        except (ReadinessError, ValueError):
            invalid.append("BLOCKCHAIN_CHAIN_ID must be 11155111")

    if routine and owner:
        try:
            ensure_distinct(owner, routine)
        except ReadinessError as exc:
            invalid.append(str(exc))

    if not is_production_mode():
        warnings.append("not in production mode (checks are advisory)")

    return {"ok": not missing and not invalid, "missing": missing,
            "invalid": invalid, "warnings": warnings}


def run(env: Optional[dict] = None) -> dict:
    """Execute live checks if RPC is configured; otherwise report NOT TESTED."""
    env = env if env is not None else os.environ
    rpc = env.get("BLOCKCHAIN_RPC_URL")
    result: dict = {"tested": False, "config": production_config_check(env)}
    if not rpc:
        result["status"] = "NOT TESTED"
        result["reason"] = "BLOCKCHAIN_RPC_URL is not configured"
        return result

    from web3 import Web3 as _Web3  # local import for real use

    factory = Web3 if Web3 is not None else _Web3
    w3 = factory(factory.HTTPProvider(rpc))
    if not w3.is_connected():
        raise ReadinessError(f"cannot connect to RPC at {redact_rpc_url(rpc)}")
    chain_id = validate_chain_id(w3.eth.chain_id)
    result["tested"] = True
    result["chain_id"] = chain_id
    result["rpc"] = redact_rpc_url(rpc)

    contract = env.get("CONTRACT_ADDRESS")
    if contract:
        result["contract_address"] = validate_contract_address(contract)
        result["contract_has_code"] = contract_has_code(w3, contract)

    routine = env.get("BLOCKCHAIN_ROUTINE_ADDRESS")
    if routine:
        result["routine_address"] = validate_routine_address(routine)
        wei = check_balance_wei(w3, routine)
        result["routine_balance_ether"] = format_ether(wei)

    owner = env.get("BLOCKCHAIN_OWNER_ADDRESS")
    if owner:
        result["owner_address"] = validate_owner_address(owner)
        if routine:
            ensure_distinct(result["owner_address"], result["routine_address"])
            result["owner_routine_distinct"] = True
    result["status"] = "OK"
    return result


def main() -> int:
    try:
        result = run()
    except ReadinessError as exc:
        print(f"FATAL: {exc}")
        return 2
    import json

    print(json.dumps(result, indent=2, default=str))
    return 0 if result.get("status") == "OK" else 3


if __name__ == "__main__":
    raise SystemExit(main())