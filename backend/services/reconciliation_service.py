"""Read-only historical batch reconciliation against the Sepolia contract.

Implements Stage 4 / plan §8.1: a NON-DESTRUCTIVE report that compares existing
PharmaTrack batch records with the deployed Sepolia ``SupplyChain`` contract.

Guarantees:
- Only reads ``batches`` (no INSERT/UPDATE/DELETE, no commit).
- Never registers historical batches, never sends transactions.
- Never overwrites IPFS CIDs, tx hashes, telemetry, alerts, approvals, statuses.
- Clearly separates the legacy (Ganache) tx hash from any Sepolia tx hash.

Categories per record:
- ``PRESENT``  : on-chain batch exists and matches the DB record.
- ``ABSENT``   : on-chain batch does not exist.
- ``MISMATCH`` : on-chain batch exists but a field differs.
- ``ERROR``    : on-chain lookup failed for a reason other than "not found".
"""

from __future__ import annotations

from typing import Any, Optional

from sqlalchemy.orm import Session

from ..models import Batch

PRESENT = "PRESENT"
ABSENT = "ABSENT"
MISMATCH = "MISMATCH"
ERROR = "ERROR"

# Fields compared between the DB record and the on-chain batch.
_COMPARED_FIELDS = ("batch_number", "quantity", "qr_code_hash", "ipfs_hash")


def _onchain_state(contract: Any, batch_id: str) -> tuple[Optional[dict], Optional[str]]:
    """Return (state, error). ``error`` is set when the call fails."""
    try:
        data = contract.functions.getBatch(batch_id).call()
        try:
            verified = contract.functions.verifyBatch(batch_id).call()
        except Exception:
            verified = None
        return (
            {
                "id": data[0],
                "batch_number": data[1],
                "medicine_code": data[2],
                "quantity": data[3],
                "qr_code_value": data[4],
                "current_owner": data[5],
                "ipfs_hash": data[6],
                "is_verified": verified,
            },
            None,
        )
    except Exception as exc:  # revert or RPC failure
        return None, str(exc)


def reconcile_batch(batch: Batch, contract: Any) -> dict:
    """Build a read-only reconciliation row for a single batch."""
    legacy_tx = batch.blockchain_tx_hash
    row = {
        "batch_id": batch.id,
        "batch_number": batch.batch_number,
        "ipfs_cid": batch.ipfs_hash,
        "legacy_tx_hash": legacy_tx,
        "legacy_tx_source": "legacy-ganache" if legacy_tx else None,
        # There is no per-batch Sepolia tx hash recorded yet; historical
        # registration is a separate, explicitly approved migration (CP5).
        "sepolia_tx_hash": None,
        "registration_status": batch.blockchain_registration_status,
        "sepolia_presence": ABSENT,
        "category": ABSENT,
        "mismatched_fields": [],
        "onchain": None,
        "error": None,
    }

    state, error = _onchain_state(contract, batch.id)
    if error is not None:
        lowered = error.lower()
        if "does not exist" in lowered or "batch" in lowered:
            row["category"] = ABSENT
            row["sepolia_presence"] = ABSENT
        else:
            row["category"] = ERROR
            row["sepolia_presence"] = "UNKNOWN"
            row["error"] = error
        return row

    row["sepolia_presence"] = PRESENT
    row["onchain"] = state

    mismatches = []
    if str(batch.batch_number) != str(state["batch_number"]):
        mismatches.append("batch_number")
    if str(batch.quantity) != str(state["quantity"]):
        mismatches.append("quantity")
    if (batch.qr_code_hash or "") != (state["qr_code_value"] or ""):
        mismatches.append("qr_code_hash")
    if (batch.ipfs_hash or "") != (state["ipfs_hash"] or ""):
        mismatches.append("ipfs_hash")

    row["mismatched_fields"] = mismatches
    row["category"] = MISMATCH if mismatches else PRESENT
    return row


def reconcile_all(db: Session, contract: Any, batch_id: Optional[str] = None) -> list[dict]:
    """Read-only reconciliation for all (or one) batch. Performs no writes."""
    query = db.query(Batch)
    if batch_id:
        query = query.filter(Batch.id == batch_id)
    return [reconcile_batch(batch, contract) for batch in query.all()]


def summarize(rows: list[dict]) -> dict:
    """Count categories for the report header."""
    summary = {PRESENT: 0, ABSENT: 0, MISMATCH: 0, ERROR: 0}
    for row in rows:
        summary[row["category"]] = summary.get(row["category"], 0) + 1
    summary["total"] = len(rows)
    return summary