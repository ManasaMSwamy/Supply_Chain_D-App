"""
Batch Blockchain Registration Events Migration (Phase 3)
========================================================
Additive, idempotent migration that creates:
  - batch_blockchain_registration_events

Design: BLOCKCHAIN_REGISTRATION_FINAL_DESIGN.md / ARCHITECTURE_DECISIONS.
- Append-only evidence table; no in-place event mutation in app logic.
- Separate event_type and state.
- Minimal legacy snapshot columns (context only, NOT blockchain proof).
- No batches.current_*/legacy_* columns. No BlockchainTransaction changes.
- No historical mass-import. No fabricated tx/receipts.

Safety:
  - MySQL: checks table existence before CREATE TABLE; creates indexes/FK/CHECKs
    via explicit DDL with existence checks where needed. Idempotent re-run.
  - SQLite: uses SQLAlchemy metadata create for the table (checkfirst=True).
  - NEVER modifies/deletes existing data in any table.
  - NEVER inserts registration events (schema only).

Usage (operator, explicit only — do NOT run against active DB without approval):
    cd <project_root>
    python -m backend.database.migrate_batch_blockchain_registration_events

For isolated testing, call run_migration(engine=<test_engine>).
"""

from __future__ import annotations

import os
import sys
from typing import Optional

_project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

from backend.database.database import engine as default_engine

TABLE_NAME = "batch_blockchain_registration_events"

MYSQL_CREATE_TABLE = f"""
CREATE TABLE IF NOT EXISTS `{TABLE_NAME}` (
  `id` VARCHAR(36) NOT NULL,
  `batch_id` VARCHAR(36) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL,
  `event_type` VARCHAR(48) NOT NULL,
  `state` VARCHAR(40) NOT NULL,
  `attempt_no` INT UNSIGNED NOT NULL DEFAULT 1,
  `chain_id` INT UNSIGNED NOT NULL,
  `target_contract_address` VARCHAR(42) NULL,
  `actual_contract_address` VARCHAR(42) NULL,
  `idempotency_key` VARCHAR(191) NOT NULL,
  `correlation_id` VARCHAR(36) NULL,
  `tx_hash` VARCHAR(66) NULL,
  `blockchain_transaction_id` VARCHAR(36) NULL,
  `block_number` INT UNSIGNED NULL,
  `block_hash` VARCHAR(66) NULL,
  `from_address` VARCHAR(42) NULL,
  `to_address` VARCHAR(42) NULL,
  `receipt_status` TINYINT NULL,
  `decoded_event_name` VARCHAR(64) NULL,
  `decoded_batch_uuid` VARCHAR(36) NULL,
  `onchain_exists` TINYINT(1) NULL,
  `onchain_verified` TINYINT(1) NULL,
  `evidence_source` VARCHAR(40) NOT NULL,
  `legacy_contract_address` VARCHAR(42) NULL,
  `legacy_tx_hash` VARCHAR(66) NULL,
  `legacy_registration_status` VARCHAR(20) NULL,
  `legacy_snapshot_at` DATETIME(6) NULL,
  `error_code` VARCHAR(64) NULL,
  `error_detail_internal` TEXT NULL,
  `public_error_code` VARCHAR(64) NULL,
  `created_by_user_id` VARCHAR(36) NULL,
  `occurred_at` DATETIME(6) NOT NULL,
  `created_at` DATETIME(6) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_bbre_idempotency` (`idempotency_key`),
  CONSTRAINT `fk_bbre_batch` FOREIGN KEY (`batch_id`) REFERENCES `batches` (`id`)
    ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `chk_bbre_receipt` CHECK (`receipt_status` IS NULL OR `receipt_status` IN (0, 1)),
  CONSTRAINT `chk_bbre_attempt` CHECK (`attempt_no` >= 1),
  KEY `ix_bbre_batch_occurred` (`batch_id`, `occurred_at`, `id`),
  KEY `ix_bbre_batch_target_state` (`batch_id`, `chain_id`, `target_contract_address`, `state`, `occurred_at`),
  KEY `ix_bbre_tx_hash` (`tx_hash`),
  KEY `ix_bbre_correlation` (`correlation_id`),
  KEY `ix_bbre_state_occurred` (`state`, `occurred_at`),
  KEY `ix_bbre_event_type` (`event_type`, `occurred_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
""".strip()


def _is_mysql(eng: Engine) -> bool:
    return not eng.url.drivername.startswith("sqlite")


def _mysql_table_exists(conn, table: str) -> bool:
    r = conn.execute(
        text(
            "SELECT COUNT(*) FROM information_schema.tables "
            "WHERE table_schema = DATABASE() AND table_name = :t"
        ),
        {"t": table},
    )
    return r.scalar() > 0


def _mysql_constraint_exists(conn, table: str, name: str) -> bool:
    r = conn.execute(
        text(
            "SELECT COUNT(*) FROM information_schema.table_constraints "
            "WHERE table_schema = DATABASE() AND table_name = :t AND constraint_name = :n"
        ),
        {"t": table, "n": name},
    )
    return r.scalar() > 0


def _mysql_index_exists(conn, table: str, name: str) -> bool:
    r = conn.execute(
        text(
            "SELECT COUNT(*) FROM information_schema.statistics "
            "WHERE table_schema = DATABASE() AND table_name = :t AND index_name = :n"
        ),
        {"t": table, "n": name},
    )
    return r.scalar() > 0


def run_migration(engine: Optional[Engine] = None, verbose: bool = True) -> dict:
    """Run the Phase 3 additive migration. Safe to rerun. Returns summary."""
    eng = engine or default_engine
    is_mysql = _is_mysql(eng)
    backend = "MySQL" if is_mysql else "SQLite"
    summary = {"backend": backend, "table": TABLE_NAME, "created": False, "skipped": False, "errors": []}

    def log(msg: str):
        if verbose:
            print(msg)

    log("\n" + "=" * 64)
    log(f"  Batch Blockchain Registration Events Migration  [{backend}]")
    log("=" * 64)

    if is_mysql:
        with eng.begin() as conn:
            if _mysql_table_exists(conn, TABLE_NAME):
                log(f"  [SKIP] {TABLE_NAME} already exists. Verifying key objects...")
                summary["skipped"] = True
                # Idempotent safety: ensure critical unique/FK/index names exist (best-effort).
                if not _mysql_constraint_exists(conn, TABLE_NAME, "uq_bbre_idempotency"):
                    log("  [WARN] uq_bbre_idempotency missing on existing table; manual review required.")
                    summary["errors"].append("missing_uq_bbre_idempotency")
                if not _mysql_constraint_exists(conn, TABLE_NAME, "fk_bbre_batch"):
                    log("  [WARN] fk_bbre_batch missing on existing table; manual review required.")
                    summary["errors"].append("missing_fk_bbre_batch")
            else:
                log(f"  [CREATE] {TABLE_NAME} (InnoDB, utf8mb4_unicode_ci)")
                conn.execute(text(MYSQL_CREATE_TABLE))
                summary["created"] = True
                log(f"  [OK] Created {TABLE_NAME}")
            # Preservation check
            batches = conn.execute(text("SELECT COUNT(*) FROM batches")).scalar()
            log(f"  [verify] batches rows preserved: {batches}")
    else:
        # SQLite: additive metadata create for this table only.
        from backend.models.batch_blockchain_registration_event import BatchBlockchainRegistrationEvent

        insp = inspect(eng)
        if TABLE_NAME in insp.get_table_names():
            log(f"  [SKIP] {TABLE_NAME} already exists (SQLite).")
            summary["skipped"] = True
        else:
            BatchBlockchainRegistrationEvent.__table__.create(bind=eng, checkfirst=True)
            summary["created"] = True
            log(f"  [OK] Created {TABLE_NAME} via SQLAlchemy metadata (SQLite).")
        with eng.connect() as conn:
            try:
                batches = conn.execute(text("SELECT COUNT(*) FROM batches")).scalar()
                log(f"  [verify] batches rows preserved: {batches}")
            except Exception:
                log("  [verify] batches table not present in isolated schema (OK for schema-only test).")

    log("=" * 64)
    log("  Migration completed (schema only; no events inserted).")
    log("=" * 64 + "\n")
    return summary


if __name__ == "__main__":
    # Guardrail: refuse to run against the configured production-like DB name by default.
    url = str(default_engine.url)
    dbname = (default_engine.url.database or "")
    if dbname == "pharmatrack_db":
        print("[ABORT] Refusing to run against active database 'pharmatrack_db'.")
        print("        Use run_migration(engine=<isolated_test_engine>) or obtain explicit approval and edit guard.")
        sys.exit(2)
    run_migration(default_engine)
