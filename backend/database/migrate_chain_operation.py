"""
Chain Operation Migration (Stage 14 — Model B)
==============================================
Additive, idempotent migration that creates:
  - chain_operation

Design (see PHASE_SEPOLIA_STAGE14_TRANSACTION_EXECUTION_REPORT.md):
- chain_operation tracks a manufacturer's client-broadcast (MetaMask) operation
  through its lifecycle (CREATED -> ... -> CONFIRMED | FAILED).
- UNIQUE(chain_id, tx_hash) guarantees a given on-chain transaction is
  synchronized at most once, even under concurrent submissions.
- UNIQUE(idempotency_key) guarantees one logical operation.

Safety:
  - MySQL: CREATE TABLE IF NOT EXISTS; idempotent re-run.
  - SQLite: SQLAlchemy metadata create (checkfirst=True).
  - NEVER modifies/deletes existing data in any table.
  - This script is NOT executed by application startup. Run explicitly only
    after DBA approval. TiDB-compatible (InnoDB / utf8mb4).

Usage (operator, explicit only):
    cd <project_root>
    python -m backend.database.migrate_chain_operation

For isolated testing, call run_migration(engine=<test_engine>).
"""

from __future__ import annotations

import os
import sys
from typing import Optional

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

from backend.database.database import engine as default_engine

OP_TABLE = "chain_operation"

MYSQL_OP = f"""
CREATE TABLE IF NOT EXISTS `{OP_TABLE}` (
  `id` VARCHAR(36) NOT NULL,
  `user_id` VARCHAR(36) NOT NULL,
  `method` VARCHAR(64) NOT NULL,
  `method_signature` VARCHAR(191) NOT NULL,
  `args_json` TEXT NOT NULL,
  `contract_address` VARCHAR(42) NOT NULL,
  `chain_id` INT NOT NULL,
  `status` VARCHAR(32) NOT NULL,
  `idempotency_key` VARCHAR(191) NOT NULL,
  `request_hash` VARCHAR(64) NOT NULL,
  `tx_hash` VARCHAR(66) NULL,
  `error_code` VARCHAR(64) NULL,
  `detail` VARCHAR(500) NULL,
  `created_at` DATETIME(6) NOT NULL,
  `updated_at` DATETIME(6) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_chain_op_chain_tx` (`chain_id`, `tx_hash`),
  UNIQUE KEY `uq_chain_op_idempotency` (`idempotency_key`),
  KEY `ix_chain_op_user_status` (`user_id`, `status`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
""".strip()


def _is_mysql(eng: Engine) -> bool:
    return not eng.url.drivername.startswith("sqlite")


def _table_exists(conn, table: str) -> bool:
    return conn.execute(
        text(
            "SELECT COUNT(*) FROM information_schema.tables "
            "WHERE table_schema = DATABASE() AND table_name = :t"
        ),
        {"t": table},
    ).scalar() > 0


def run_migration(engine: Optional[Engine] = None, verbose: bool = True) -> dict:
    eng = engine or default_engine
    is_mysql = _is_mysql(eng)
    summary = {"backend": "MySQL" if is_mysql else "SQLite", "created": [], "skipped": [], "errors": []}

    def log(msg: str):
        if verbose:
            print(msg)

    if is_mysql:
        with eng.begin() as conn:
            if _table_exists(conn, OP_TABLE):
                summary["skipped"].append(OP_TABLE)
                log(f"  [SKIP] {OP_TABLE} already exists.")
            else:
                conn.execute(text(MYSQL_OP))
                summary["created"].append(OP_TABLE)
                log(f"  [CREATE] {OP_TABLE}")
            total = conn.execute(text("SELECT COUNT(*) FROM batches")).scalar()
            log(f"  [verify] batches rows preserved: {total}")
    else:
        from backend.models.chain_operation import ChainOperation

        insp = inspect(eng)
        existing = set(insp.get_table_names())
        if OP_TABLE in existing:
            summary["skipped"].append(OP_TABLE)
            log(f"  [SKIP] {OP_TABLE} already exists (SQLite).")
        else:
            ChainOperation.__table__.create(bind=eng, checkfirst=True)
            summary["created"].append(OP_TABLE)
            log(f"  [CREATE] {OP_TABLE} (SQLite).")

    log("  Migration completed (schema only).")
    return summary


if __name__ == "__main__":
    dbname = (default_engine.url.database or "")
    if dbname == "pharmatrack_db":
        print("[ABORT] Refusing to run against active database 'pharmatrack_db'.")
        print("        Use run_migration(engine=<isolated_test_engine>) or obtain explicit approval.")
        sys.exit(2)
    run_migration(default_engine)