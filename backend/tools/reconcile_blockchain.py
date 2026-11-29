import argparse
import csv
import json
import os
import sys
from dataclasses import dataclass, field, asdict
from typing import List, Optional, Any

from dotenv import load_dotenv

try:
    from sqlalchemy.orm import Session
    from backend.database.database import SessionLocal
    from backend.models.batch import Batch
    SQLALCHEMY_AVAILABLE = True
except Exception:
    SQLALCHEMY_AVAILABLE = False
    SessionLocal = None
    Batch = None  # type: ignore

try:
    from web3 import Web3
    from backend.blockchain.contract import load_contract, SUPPLY_CHAIN_ABI
    WEB3_AVAILABLE = True
except Exception:
    WEB3_AVAILABLE = False


STATUS_MATCH = "MATCH"
STATUS_MISMATCH = "MISMATCH"
STATUS_NOT_FOUND = "NOT_FOUND"
STATUS_ERROR = "ERROR"


@dataclass
class BatchReconciliationResult:
    batch_id: str
    batch_number: str
    status: str
    db_contract_address: Optional[str] = None
    blockchain_contract_address: Optional[str] = None
    db_quantity: Optional[int] = None
    blockchain_quantity: Optional[int] = None
    db_qr_code_hash: Optional[str] = None
    blockchain_qr_code_value: Optional[str] = None
    db_ipfs_hash: Optional[str] = None
    blockchain_ipfs_hash: Optional[str] = None
    blockchain_verified: Optional[bool] = None
    error: Optional[str] = None


def _get_blockchain_state(w3: Any, contract: Any, batch_id: str) -> dict:
    try:
        batch_data = contract.functions.getBatch(batch_id).call()
        is_verified = contract.functions.verifyBatch(batch_id).call()
        return {
            "id": batch_data[0],
            "batch_number": batch_data[1],
            "medicine_code": batch_data[2],
            "quantity": batch_data[3],
            "qr_code_value": batch_data[4],
            "current_owner": batch_data[5],
            "ipfs_hash": batch_data[6],
            "is_verified": is_verified,
            "error": None,
        }
    except Exception as e:
        return {"error": str(e)}


def _load_env_contract_address() -> Optional[str]:
    load_dotenv()
    return os.getenv("CONTRACT_ADDRESS")


def reconcile_batch(db: Session, w3: Any, contract: Any, batch: "Batch") -> BatchReconciliationResult:
    if not batch.smart_contract_address:
        return BatchReconciliationResult(
            batch_id=batch.id,
            batch_number=batch.batch_number,
            status=STATUS_NOT_FOUND,
            error="No smart_contract_address configured for batch",
        )

    chain_state = _get_blockchain_state(w3, contract, batch.id)
    if chain_state.get("error"):
        return BatchReconciliationResult(
            batch_id=batch.id,
            batch_number=batch.batch_number,
            status=STATUS_ERROR,
            db_contract_address=batch.smart_contract_address,
            error=chain_state["error"],
        )

    mismatches = []
    if str(batch.quantity) != str(chain_state.get("quantity")):
        mismatches.append("quantity")
    db_qr = batch.qr_code_hash or ""
    bc_qr = chain_state.get("qr_code_value") or ""
    if db_qr != bc_qr:
        mismatches.append("qr_code_hash")
    db_ipfs = batch.ipfs_hash or ""
    bc_ipfs = chain_state.get("ipfs_hash") or ""
    if db_ipfs != bc_ipfs:
        mismatches.append("ipfs_hash")

    status = STATUS_MATCH if not mismatches else STATUS_MISMATCH

    return BatchReconciliationResult(
        batch_id=batch.id,
        batch_number=batch.batch_number,
        status=status,
        db_contract_address=batch.smart_contract_address,
        blockchain_contract_address=contract.address,
        db_quantity=batch.quantity,
        blockchain_quantity=chain_state.get("quantity"),
        db_qr_code_hash=batch.qr_code_hash,
        blockchain_qr_code_value=chain_state.get("qr_code_value"),
        db_ipfs_hash=batch.ipfs_hash,
        blockchain_ipfs_hash=chain_state.get("ipfs_hash"),
        blockchain_verified=chain_state.get("is_verified"),
        error="; ".join(mismatches) if mismatches else None,
    )


def run_reconciliation(
    db: Session,
    w3: Any,
    contract: Any,
    batch_id: Optional[str] = None,
) -> List[BatchReconciliationResult]:
    if Batch is not None:
        query = db.query(Batch)
        if batch_id:
            query = query.filter(Batch.id == batch_id)
    else:
        query = db.query("batches")
        if batch_id:
            query = query.filter("id = :batch_id")
    batches = query.all()
    results = []
    for batch in batches:
        results.append(reconcile_batch(db, w3, contract, batch))
    return results


def _write_csv(results: List[BatchReconciliationResult], path: str) -> None:
    if not results:
        return
    fieldnames = list(asdict(results[0]).keys())
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for r in results:
            writer.writerow(asdict(r))


def _write_json(results: List[BatchReconciliationResult], path: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump([asdict(r) for r in results], f, indent=2)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Read-only blockchain reconciliation CLI")
    parser.add_argument("--batch-id", help="Filter reconciliation to a specific batch ID", default=None)
    parser.add_argument("--csv", help="Export reconciliation results to CSV file", default=None)
    parser.add_argument("--json", help="Export reconciliation results to JSON file", default=None)
    args = parser.parse_args(argv)

    if not SQLALCHEMY_AVAILABLE:
        print("[ERROR] SQLAlchemy is not available. Cannot query database.", file=sys.stderr)
        return 1

    contract_address = _load_env_contract_address()
    if not contract_address or contract_address == "0x0000000000000000000000000000000000000000":
        print("[ERROR] CONTRACT_ADDRESS is not configured in .env", file=sys.stderr)
        return 1

    if not WEB3_AVAILABLE:
        print("[ERROR] web3 is not installed. Cannot connect to Ganache.", file=sys.stderr)
        return 1

    try:
        w3 = Web3(Web3.HTTPProvider(os.getenv("GANACHE_RPC", "http://127.0.0.1:8545")))
        if not w3.is_connected():
            print("[ERROR] Cannot connect to Ganache at http://127.0.0.1:8545", file=sys.stderr)
            return 1
    except Exception as e:
        print(f"[ERROR] Ganache connection failed: {e}", file=sys.stderr)
        return 1

    try:
        contract = load_contract(w3, contract_address)
        checksum_address = w3.to_checksum_address(contract_address)
        code = w3.eth.get_code(checksum_address)
        if len(code) == 0:
            print(f"[ERROR] No contract bytecode found at {contract_address}", file=sys.stderr)
            return 1
    except Exception as e:
        print(f"[ERROR] Failed to load contract: {e}", file=sys.stderr)
        return 1

    db = SessionLocal()
    try:
        results = run_reconciliation(db, w3, contract, batch_id=args.batch_id)
    except Exception as e:
        print(f"[ERROR] Database query failed: {e}", file=sys.stderr)
        db.rollback()
        return 1
    finally:
        db.close()

    if not results:
        print("[INFO] No batches found for reconciliation.")
        return 0

    for r in results:
        if r.status == STATUS_MATCH:
            print(f"[MATCH] {r.batch_id} ({r.batch_number})")
        elif r.status == STATUS_MISMATCH:
            print(f"[MISMATCH] {r.batch_id} ({r.batch_number}): {r.error}")
        elif r.status == STATUS_NOT_FOUND:
            print(f"[NOT_FOUND] {r.batch_id} ({r.batch_number}): {r.error}")
        else:
            print(f"[ERROR] {r.batch_id} ({r.batch_number}): {r.error}")

    if args.csv:
        _write_csv(results, args.csv)
        print(f"[INFO] CSV report written to {args.csv}")

    if args.json:
        _write_json(results, args.json)
        print(f"[INFO] JSON report written to {args.json}")

    has_errors = any(r.status == STATUS_ERROR for r in results)
    has_mismatches = any(r.status == STATUS_MISMATCH for r in results)
    return 1 if (has_errors or has_mismatches) else 0


if __name__ == "__main__":
    raise SystemExit(main())
