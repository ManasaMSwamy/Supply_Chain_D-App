"""
Phase 3 schema-only migration tests (isolated SQLite, no active DB/network/chain).
"""
import uuid
from sqlalchemy import create_engine, inspect, text
from backend.database.database import Base
from backend.database.migrate_batch_blockchain_registration_events import TABLE_NAME, run_migration
import backend.models  # noqa: F401


def _eng():
    eng = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=eng, checkfirst=True)
    return eng


def test_migration_idempotent_sqlite():
    eng = _eng()
    r1 = run_migration(engine=eng, verbose=False)
    r2 = run_migration(engine=eng, verbose=False)
    # If table was pre-created by Base.metadata.create_all (model registered), migration reports skipped; both are idempotent.
    assert r1["created"] is True or r1["skipped"] is True
    assert r2["skipped"] is True
    assert TABLE_NAME in inspect(eng).get_table_names()



def test_schema_columns_and_unique_present():
    eng = _eng()
    run_migration(engine=eng, verbose=False)
    cols = {c["name"] for c in inspect(eng).get_columns(TABLE_NAME)}
    for required in [
        "id", "batch_id", "event_type", "state", "attempt_no", "chain_id",
        "target_contract_address", "actual_contract_address", "idempotency_key",
        "correlation_id", "tx_hash", "blockchain_transaction_id", "block_number",
        "block_hash", "from_address", "to_address", "receipt_status",
        "decoded_event_name", "decoded_batch_uuid", "onchain_exists",
        "onchain_verified", "evidence_source", "legacy_contract_address",
        "legacy_tx_hash", "legacy_registration_status", "legacy_snapshot_at",
        "error_code", "error_detail_internal", "public_error_code",
        "created_by_user_id", "occurred_at", "created_at",
    ]:
        assert required in cols
    uniques = inspect(eng).get_unique_constraints(TABLE_NAME)
    names = {u.get("name") for u in uniques}
    cols_sets = [tuple(u.get("column_names") or []) for u in uniques]
    assert "uq_bbre_idempotency" in names or ("idempotency_key",) in cols_sets
