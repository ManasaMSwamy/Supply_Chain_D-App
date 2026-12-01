"""
Stage 16: MetaMask-safe deployment PREPARATION (read-only, no broadcast).

This module prepares a DISPOSABLE Sepolia test-contract deployment for signing by
the MetaMask deployer account. It NEVER reads, prints, or stores a private key and
NEVER broadcasts a transaction. The deployer key is never used here; the wallet
(MetaMask) signs client-side.

It performs:
  - compile contracts/SupplyChain.sol (solc 0.8.24),
  - validate the ABI (constructor + the three confirmed methods),
  - validate the deployment bytecode (non-empty, valid hex),
  - check RPC connectivity and enforce Sepolia chain id 11155111 (when RPC given),
  - validate the intended deployer address (from DEPLOYER_ADDRESS, never a key),
  - return the deployment calldata (0x + bytecode) for the wallet to send.

CLI:
    python -m backend.blockchain.deploy_prepare
"""

from __future__ import annotations

import json
import os
import sys
from typing import Any, Optional

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from backend.blockchain.networks import SEPOLIA_CHAIN_ID, redact_rpc_url
from deploy_sepolia import (
    CONTRACT_NAME,
    SOLC_VERSION,
    DeploymentConfigError,
    compile_contract,
    validate_chain_id,
    validate_deployer,
)

EXPECTED_SOLC_VERSION = "0.8.24"

REQUIRED_FUNCTIONS = {
    "registerMedicine": ["string", "string", "string"],
    "storeBatch": ["string", "string", "string", "uint256", "string", "string"],
    "transferOwnership": ["string", "address"],
}

HEX_DIGITS = set("0123456789abcdefABCDEF")


class DeployPrepareError(RuntimeError):
    """Raised when deployment preparation fails validation."""


def validate_bytecode(bytecode: str) -> str:
    """Validate deployment bytecode and return it (0x-prefixed)."""
    if not bytecode or not isinstance(bytecode, str):
        raise DeployPrepareError("bytecode is empty")
    raw = bytecode[2:] if bytecode.startswith("0x") else bytecode
    if len(raw) == 0:
        raise DeployPrepareError("bytecode is empty")
    if len(raw) % 2 != 0:
        raise DeployPrepareError("bytecode has odd length")
    if any(c not in HEX_DIGITS for c in raw):
        raise DeployPrepareError("bytecode is not valid hex")
    if set(raw.lower()) == {"0"}:
        raise DeployPrepareError("bytecode is all zeros")
    return "0x" + raw.lower()


def validate_abi(abi: list) -> None:
    """Ensure the ABI exposes a constructor and the three confirmed methods."""
    funcs = {e.get("name"): [i.get("type") for i in e.get("inputs", [])] for e in abi if e.get("type") == "function"}
    for name, types in REQUIRED_FUNCTIONS.items():
        if funcs.get(name) != types:
            raise DeployPrepareError(f"ABI mismatch for {name}: {funcs.get(name)} != {types}")
    if not any(e.get("type") == "constructor" for e in abi):
        raise DeployPrepareError("ABI is missing the constructor")


def check_rpc(rpc_url: Optional[str]) -> dict:
    """Connect (if a URL is given) and enforce Sepolia chain id. Never prints creds."""
    if not rpc_url:
        return {"status": "RPC_NOT_TESTED", "reason": "BLOCKCHAIN_RPC_URL is not configured"}
    from web3 import Web3

    w3 = Web3(Web3.HTTPProvider(rpc_url))
    if not w3.is_connected():
        raise DeployPrepareError(f"cannot connect to RPC at {redact_rpc_url(rpc_url)}")
    chain_id = validate_chain_id(w3.eth.chain_id)
    return {"status": "OK", "chain_id": chain_id, "rpc": redact_rpc_url(rpc_url)}


def _compile() -> tuple[list, str]:
    """Compile with an explicit solc version and a clear error on failure.

    Requires the ``py-solc-x`` dependency (``solcx``). If the compiler is missing,
    cannot be installed, or the version is unexpected, a DeployPrepareError is
    raised with an actionable message. Never deploys or broadcasts.
    """
    if SOLC_VERSION != EXPECTED_SOLC_VERSION:
        raise DeployPrepareError(
            f"unexpected solc version {SOLC_VERSION}; expected {EXPECTED_SOLC_VERSION}"
        )
    try:
        return compile_contract()
    except DeployPrepareError:
        raise
    except Exception as exc:  # noqa: BLE001 - surface a clear, actionable error
        raise DeployPrepareError(
            f"solidity compiler unavailable or failed (solc {EXPECTED_SOLC_VERSION}): {exc}. "
            "Install the 'py-solc-x' dependency and ensure solc 0.8.24 can be installed."
        ) from exc


def build_deploy_artifact(env: Optional[dict] = None) -> dict:
    """Compile + validate and return deployment data WITHOUT any RPC/key/broadcast."""
    env = env if env is not None else os.environ
    abi, bytecode = _compile()
    validate_abi(abi)
    deployment_bytecode = validate_bytecode(bytecode)
    deployer_raw = env.get("DEPLOYER_ADDRESS")
    deployer = validate_deployer(deployer_raw) if deployer_raw else None
    return {
        "contract_name": CONTRACT_NAME,
        "chain_id": SEPOLIA_CHAIN_ID,
        "constructor_args": [],
        "deployment_data": deployment_bytecode,
        "bytecode_length": len(deployment_bytecode) - 2,
        "abi": abi,
        "deployer": deployer,
        "deployer_configured": deployer is not None,
        "broadcast": False,
    }


def prepare(env: Optional[dict] = None, rpc_url: Optional[str] = None) -> dict:
    """Prepare deployment data WITHOUT broadcasting and WITHOUT any private key."""
    env = env if env is not None else os.environ
    rpc_url = rpc_url if rpc_url is not None else env.get("BLOCKCHAIN_RPC_URL")

    abi, bytecode = _compile()
    validate_abi(abi)
    deployment_bytecode = validate_bytecode(bytecode)

    rpc = check_rpc(rpc_url)

    deployer_raw = env.get("DEPLOYER_ADDRESS")
    deployer = validate_deployer(deployer_raw) if deployer_raw else None

    # Explicitly never read the private key.
    if "DEPLOY_SEPOLIA_PRIVATE_KEY" in env:
        # Presence is tolerated (the key is simply ignored), but never read/printed.
        pass

    return {
        "contract_name": CONTRACT_NAME,
        "chain_id": SEPOLIA_CHAIN_ID,
        "constructor_args": [],
        "deployment_data": deployment_bytecode,
        "bytecode_length": len(deployment_bytecode) - 2,
        "abi": abi,
        "rpc": rpc,
        "deployer": deployer,
        "deployer_configured": deployer is not None,
        "broadcast": False,
        "note": "Sign and broadcast with the MetaMask deployer account; never a backend key.",
    }


def main() -> int:
    try:
        result = prepare()
    except (DeployPrepareError, DeploymentConfigError) as exc:
        print(f"FATAL: {exc}")
        return 2
    # Write the full artifact to a NEW file (never overwrites Ganache/historical data).
    os.makedirs(os.path.join(_PROJECT_ROOT, "deployments"), exist_ok=True)
    artifact = os.path.join(_PROJECT_ROOT, "deployments", "sepolia_deploy_prepare.json")
    with open(artifact, "w", encoding="utf-8") as fh:
        json.dump(result, fh, indent=2)
    summary = {k: v for k, v in result.items() if k != "abi"}
    summary["abi_functions"] = len(result["abi"])
    summary["artifact"] = artifact
    print(json.dumps(summary, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())