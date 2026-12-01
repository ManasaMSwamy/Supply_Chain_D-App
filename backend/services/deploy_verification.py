"""Stage 17: independent backend verification of a MetaMask deployment receipt.

Read-only. Never signs, never holds a key, never broadcasts. The backend
independently fetches the transaction and receipt from the configured Sepolia
node and only reports VERIFIED when ALL hold:
  - connected chain id == 11155111
  - the transaction is a contract creation (tx.to is None)
  - tx.from == the expected deployer
  - the receipt exists with status == 1
  - the receipt contains a contract address
  - the deployed contract has non-empty bytecode
"""

from __future__ import annotations

from typing import Any, Optional

from ..blockchain.networks import SEPOLIA_CHAIN_ID


class DeploymentVerificationError(RuntimeError):
    """Raised when a deployment receipt cannot be verified."""


def _checksum(w3: Any, address: str) -> str:
    return w3.to_checksum_address(address)


def verify_deployment(
    w3: Any,
    tx_hash: str,
    *,
    expected_deployer: str,
    expected_chain_id: int = SEPOLIA_CHAIN_ID,
) -> dict:
    if w3 is None:
        raise DeploymentVerificationError("web3 is not available")

    tx_hash_hex = tx_hash if str(tx_hash).startswith("0x") else f"0x{tx_hash}"

    try:
        chain_id = int(w3.eth.chain_id)
    except Exception as exc:  # noqa: BLE001
        raise DeploymentVerificationError(f"could not read chain id: {exc}") from exc
    if chain_id != int(expected_chain_id):
        raise DeploymentVerificationError(
            f"chain id mismatch: connected={chain_id} expected={expected_chain_id}"
        )

    try:
        tx = w3.eth.get_transaction(tx_hash_hex)
    except Exception as exc:  # noqa: BLE001
        raise DeploymentVerificationError(f"transaction lookup failed: {exc}") from exc
    if tx is None:
        raise DeploymentVerificationError("transaction not found on chain")

    # A contract creation transaction must have no `to` address.
    if tx.get("to") not in (None, "", "0x"):
        raise DeploymentVerificationError("transaction has a `to` address; not a contract creation")

    tx_from = tx.get("from")
    if not tx_from or _checksum(w3, tx_from) != _checksum(w3, expected_deployer):
        raise DeploymentVerificationError("transaction sender does not match the expected deployer")

    try:
        receipt = w3.eth.get_transaction_receipt(tx_hash_hex)
    except Exception as exc:  # noqa: BLE001
        raise DeploymentVerificationError(f"receipt lookup failed: {exc}") from exc
    if receipt is None:
        raise DeploymentVerificationError("transaction is not mined yet")
    if receipt.get("status") != 1:
        raise DeploymentVerificationError(f"deployment reverted (status={receipt.get('status')})")

    contract_address = receipt.get("contractAddress")
    if not contract_address:
        raise DeploymentVerificationError("receipt did not include a contract address")

    try:
        code = w3.eth.get_code(_checksum(w3, contract_address))
    except Exception as exc:  # noqa: BLE001
        raise DeploymentVerificationError(f"could not read deployed code: {exc}") from exc
    if not code or (isinstance(code, str) and code.lower() in ("0x", "0x0")):
        raise DeploymentVerificationError("no bytecode deployed at the contract address")

    return {
        "verified": True,
        "tx_hash": tx_hash_hex,
        "contract_address": _checksum(w3, contract_address),
        "deployed_bytecode_length": len(code) - 2 if isinstance(code, str) else len(bytes(code).hex()),
        "from": _checksum(w3, tx_from),
        "chain_id": chain_id,
        "block_number": receipt.get("blockNumber"),
    }