"""
Sepolia deployment script for contracts/SupplyChain.sol (Stage 4).

SAFETY / SCOPE
--------------
- This script is PREPARED ONLY. It is NOT executed by the application, by
  startup, or by any test. Run it manually only after CP1 (network) and CP2
  (contract deployment) approval.
- It never prints or prompts for a private key. The deployer key is read from
  the environment variable ``DEPLOY_SEPOLIA_PRIVATE_KEY`` and is never logged.
- It never falls back to Ganache and refuses any chain other than Sepolia
  (11155111).
- It deploys the EXISTING ``contracts/SupplyChain.sol`` without modifying its
  permissions or source.
- It does NOT touch ``.env``, Render, Netlify, or any historical Ganache record.
  The new address/tx hash are written to a separate file under ``deployments/``.
- Deployed-bytecode permissions are NOT claimed as verified here. Source
  verification (Etherscan) is a separate, explicit step (``--verify``).

REQUIRED ENVIRONMENT (set in your shell / secret store; never commit):
    BLOCKCHAIN_RPC_URL=https://<sepolia-rpc>/<key>
    DEPLOY_SEPOLIA_PRIVATE_KEY=0x...            # deployer key (never printed)
    DEPLOYER_ADDRESS=0x...                      # must match the key's address
    ETHERSCAN_API_KEY=<key>                     # only for --verify

EXPLICIT CONFIRMATION (choose one):
    export CONFIRM_SEPOLIA_DEPLOY=true
    # or pass --confirm

USAGE (after approval):
    python deploy_sepolia.py --dry-run          # validate + compile, no send
    python deploy_sepolia.py --confirm          # deploy
    python deploy_sepolia.py --confirm --verify # deploy + Etherscan verify
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import sys
from typing import Any, Optional

# Ensure repository root is importable when run as a script.
_PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from backend.blockchain.networks import SEPOLIA_CHAIN_ID, redact_rpc_url

CONTRACT_PATH = os.path.join(_PROJECT_ROOT, "contracts", "SupplyChain.sol")
DEPLOYMENTS_DIR = os.path.join(_PROJECT_ROOT, "deployments")
SOLC_VERSION = "0.8.24"
# solc 0.8.24 commit hash used by solcx; required by Etherscan.
SOLC_COMMIT = "e11b9ed9"
CONTRACT_NAME = "SupplyChain"
ETHERSCAN_API = "https://api.etherscan.io/v2/api"


class DeploymentConfigError(RuntimeError):
    """Raised when deployment configuration is missing or invalid."""


# ---------------------------------------------------------------------------
# Validation helpers (pure, unit-testable)
# ---------------------------------------------------------------------------
def validate_chain_id(actual: int, expected: int = SEPOLIA_CHAIN_ID) -> int:
    """Return ``actual`` if it is Sepolia, else raise."""
    if int(actual) != int(expected):
        raise DeploymentConfigError(
            f"chain ID mismatch: connected {actual}, expected {expected} (Sepolia)"
        )
    return int(actual)


def validate_deployer(address: Optional[str]) -> str:
    """Validate and checksum the deployer address. Never logs the key."""
    if not address:
        raise DeploymentConfigError("DEPLOYER_ADDRESS is not set")
    try:
        from web3 import Web3

        checksum = Web3.to_checksum_address(address)
    except Exception as exc:
        raise DeploymentConfigError("DEPLOYER_ADDRESS is not a valid address") from exc
    if checksum.lower() == "0x0000000000000000000000000000000000000000":
        raise DeploymentConfigError("DEPLOYER_ADDRESS must not be the zero address")
    return checksum


def require_confirmation(confirm_flag: bool, env: Optional[dict] = None) -> bool:
    """Return True only when deployment is explicitly confirmed."""
    env = env if env is not None else os.environ
    flag = str(env.get("CONFIRM_SEPOLIA_DEPLOY", "")).lower() == "true"
    return bool(confirm_flag or flag)


def load_private_key(env: Optional[dict] = None) -> str:
    """Return the deployer private key from env. Never prints/returns it elsewhere."""
    env = env if env is not None else os.environ
    key = env.get("DEPLOY_SEPOLIA_PRIVATE_KEY")
    if not key:
        raise DeploymentConfigError(
            "DEPLOY_SEPOLIA_PRIVATE_KEY is not set (the key is never prompted for)"
        )
    return key


def load_rpc_url(env: Optional[dict] = None) -> str:
    env = env if env is not None else os.environ
    url = env.get("BLOCKCHAIN_RPC_URL")
    if not url:
        raise DeploymentConfigError("BLOCKCHAIN_RPC_URL is not set")
    return url


def build_deployment_record(
    *,
    address: str,
    tx_hash: str,
    chain_id: int,
    deployer: str,
    owner: str,
    block_number: int,
    gas_used: int,
    bytecode_length: int,
) -> dict:
    """Build the record persisted to deployments/ (no secrets)."""
    return {
        "network": "sepolia",
        "chain_id": chain_id,
        "contract_name": CONTRACT_NAME,
        "contract_address": address,
        "tx_hash": tx_hash,
        "deployer": deployer,
        "owner": owner,
        "block_number": block_number,
        "gas_used": gas_used,
        "deployed_bytecode_length": bytecode_length,
        "source": "contracts/SupplyChain.sol",
        "compiler": f"solc {SOLC_VERSION}",
        "recorded_at": datetime.datetime.utcnow().isoformat() + "Z",
        "note": "Deployed-bytecode permissions are UNVERIFIED until Etherscan source verification.",
    }


def write_deployment_record(record: dict, directory: str = DEPLOYMENTS_DIR) -> str:
    """Write the record to a new file; never overwrites Ganache/historical data."""
    os.makedirs(directory, exist_ok=True)
    path = os.path.join(directory, "sepolia_deployment.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(record, fh, indent=2)
    return path


# ---------------------------------------------------------------------------
# Compilation
# ---------------------------------------------------------------------------
def compile_contract(contract_path: str = CONTRACT_PATH) -> tuple[list, str]:
    """Compile SupplyChain.sol with solcx 0.8.24. Returns (abi, bytecode)."""
    import solcx

    solcx.set_solc_version(SOLC_VERSION)
    compiled = solcx.compile_files([contract_path], output_values=["abi", "bin"])
    data = compiled[next(iter(compiled))]
    return data["abi"], data["bin"]


# ---------------------------------------------------------------------------
# Etherscan source verification (explicit, opt-in)
# ---------------------------------------------------------------------------
def verify_etherscan(
    address: str,
    api_key: str,
    contract_path: str = CONTRACT_PATH,
    chain_id: int = SEPOLIA_CHAIN_ID,
) -> dict:
    """Submit source verification to Etherscan (HTTP API, not a chain tx)."""
    import requests

    with open(contract_path, "r", encoding="utf-8") as fh:
        source = fh.read()
    payload = {
        "apikey": api_key,
        "module": "contract",
        "action": "verifysourcecode",
        "chainid": str(chain_id),
        "contractaddress": address,
        "sourceCode": source,
        "contractname": CONTRACT_NAME,
        "compilerversion": f"v{SOLC_VERSION}+commit.{SOLC_COMMIT}",
        "optimizationUsed": "0",
        "runs": "200",
        "constructorArguSyntax": "",
    }
    resp = requests.post(ETHERSCAN_API, data=payload, timeout=60)
    return resp.json()


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------
def run(dry_run: bool, confirm: bool, verify: bool) -> dict:
    from eth_account import Account
    from web3 import Web3

    rpc_url = load_rpc_url()
    deployer = validate_deployer(os.getenv("DEPLOYER_ADDRESS"))
    key = load_private_key()

    # The key must belong to the declared deployer address.
    derived = Web3.to_checksum_address(Account.from_key(key).address)
    if derived.lower() != deployer.lower():
        raise DeploymentConfigError(
            "DEPLOYER_ADDRESS does not match DEPLOY_SEPOLIA_PRIVATE_KEY"
        )

    print(f"== Compiling {CONTRACT_PATH} (solc {SOLC_VERSION}) ==")
    abi, bytecode = compile_contract()
    print(f"  ABI entries: {len(abi)}; bytecode chars: {len(bytecode)}")

    w3 = Web3(Web3.HTTPProvider(rpc_url))
    if not w3.is_connected():
        raise DeploymentConfigError(f"cannot connect to RPC at {redact_rpc_url(rpc_url)}")
    validate_chain_id(w3.eth.chain_id)
    print(f"  Connected to Sepolia via {redact_rpc_url(rpc_url)} (chain id OK)")

    balance = w3.eth.get_balance(deployer)
    print(f"  Deployer {deployer} balance: {w3.from_wei(balance, 'ether')} ETH")
    if balance == 0:
        raise DeploymentConfigError("deployer has zero balance")

    if dry_run:
        print("== Dry run: validation + compile only; no transaction sent ==")
        return {"dry_run": True, "deployer": deployer, "chain_id": SEPOLIA_CHAIN_ID}

    if not require_confirmation(confirm):
        raise DeploymentConfigError(
            "deployment not confirmed; set CONFIRM_SEPOLIA_DEPLOY=true or pass --confirm"
        )

    factory = w3.eth.contract(abi=abi, bytecode=bytecode)
    gas_estimate = factory.constructor().estimate_gas({"from": deployer})
    tx = factory.constructor().build_transaction(
        {
            "from": deployer,
            "nonce": w3.eth.get_transaction_count(deployer),
            "gas": int(gas_estimate * 1.5) + 100_000,
            "gasPrice": int(w3.eth.gas_price),
            "chainId": SEPOLIA_CHAIN_ID,
        }
    )
    signed = Account.sign_transaction(tx, key)
    raw = getattr(signed, "raw_transaction", None) or getattr(signed, "rawTransaction")
    tx_hash = w3.to_hex(w3.eth.send_raw_transaction(raw))
    print(f"  Deployment tx: {tx_hash}")

    receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=180, poll_latency=1)
    if receipt["status"] != 1:
        raise DeploymentConfigError("deployment receipt status != 1")
    address = receipt["contractAddress"]

    code = w3.eth.get_code(Web3.to_checksum_address(address))
    if not code:
        raise DeploymentConfigError("no bytecode at deployed address")
    contract = w3.eth.contract(address=Web3.to_checksum_address(address), abi=abi)
    owner = contract.functions.owner().call()
    if owner.lower() != deployer.lower():
        raise DeploymentConfigError(f"owner mismatch: expected {deployer}, got {owner}")

    record = build_deployment_record(
        address=address,
        tx_hash=tx_hash,
        chain_id=SEPOLIA_CHAIN_ID,
        deployer=deployer,
        owner=owner,
        block_number=receipt["blockNumber"],
        gas_used=receipt["gasUsed"],
        bytecode_length=len(code),
    )
    path = write_deployment_record(record)
    print(f"  Recorded deployment to {path}")

    if verify:
        api_key = os.getenv("ETHERSCAN_API_KEY")
        if not api_key:
            raise DeploymentConfigError("ETHERSCAN_API_KEY is required for --verify")
        result = verify_etherscan(address, api_key)
        print(f"  Etherscan verification response: {result}")
        record["etherscan_verification"] = result
        write_deployment_record(record)

    print("== Deployment complete ==")
    print(f"  Contract address: {address}")
    print(f"  Tx hash: {tx_hash}")
    print(f"  owner() == deployer: TRUE")
    print("  NOTE: deployed-bytecode permissions remain UNVERIFIED until Etherscan")
    print("        source verification succeeds and the source is matched.")
    return record


def main(argv: Optional[list] = None) -> int:
    parser = argparse.ArgumentParser(description="Deploy SupplyChain.sol to Sepolia")
    parser.add_argument("--dry-run", action="store_true", help="validate + compile only")
    parser.add_argument("--confirm", action="store_true", help="explicit deployment confirmation")
    parser.add_argument("--verify", action="store_true", help="Etherscan source verification after deploy")
    args = parser.parse_args(argv)
    try:
        run(dry_run=args.dry_run, confirm=args.confirm, verify=args.verify)
    except DeploymentConfigError as exc:
        print(f"FATAL: {exc}")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())