"""
Chain Send Infrastructure Migration (Stage 1)
=============================================
Additive, idempotent migration that creates:
  - chain_nonce_allocation
  - chain_send_idempotency

Design (see PHASE_BLOCKCHAIN_SEPOLIA_IMPLEMENTATION_PLAN_V3.md):
- chain_nonce_allocation: UNIQUE(address, nonce) is the atomic guard that
  prevents two backend instances from reusing a nonce. A nonce is never reused
  while unresolved (PENDING/SENT/CONFIRMED, or FAILED with a tx_hash).
- chain_send_idempotency: primary key on idempotency_key guarantees at-most-once
  broadcast of a logical action.

Safety:
  - MySQL: CREATE TABLE IF NOT EXISTS; idempotent re-run.
  - SQLite: SQLAlchemy metadata create (checkfirst=True).
  - NEVER modifies/deletes existing data in any table.
  - This script is NOT executed by application startup. Run explicitly only
    after approval (CP3).

Usage (operator, explicit only):
    cd <project_root>
    python -m backend.database.migrate_chain_send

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

NONCE_TABLE = "chain_nonce_allocation"
IDEM_TABLE = "chain_send_idempotency"

MYSQL_NONCE = f"""
CREATE TABLE IF NOT EXISTS `{NONCE_TABLE}` (
  `id` VARCHAR(36) NOT NULL,
  `address` VARCHAR(42) NOT NULL,
  `nonce` INT NOT NULL,
  `status` VARCHAR(20) NOT NULL,
  `idempotency_key` VARCHAR(191) NOT NULL,
  `tx_hash` VARCHAR(66) NULL,
  `instance_id` VARCHAR(64) NULL,
  `error_code` VARCHAR(64) NULL,
  `created_at` DATETIME(6) NOT NULL,
  `updated_at` DATETIME(6) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_chain_nonce_address_nonce` (`address`, `nonce`),
  KEY `ix_chain_nonce_idempotency` (`idempotency_key`),
  KEY `ix_chain_nonce_address` (`address`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
""".strip()

MYSQL_IDEM = f"""
CREATE TABLE IF NOT EXISTS `{IDEM_TABLE}` (
  `idempotency_key` VARCHAR(191) NOT NULL,
  `request_hash` VARCHAR(64) NOT NULL,
  `status` VARCHAR(20) NOT NULL,
  `tx_hash` VARCHAR(66) NULL,
  `result_json` TEXT NULL,
  `created_at` DATETIME(6) NOT NULL,
  `updated_at` DATETIME(6) NOT NULL,
  PRIMARY KEY (`idempotency_key`)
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
            for table, ddl in ((NONCE_TABLE, MYSQL_NONCE), (IDEM_TABLE, MYSQL_IDEM)):
                if _table_exists(conn, table):
                    summary["skipped"].append(table)
                    log(f"  [SKIP] {table} already exists.")
                else:
                    conn.execute(text(ddl))
                    summary["created"].append(table)
                    log(f"  [CREATE] {table}")
            total = conn.execute(text("SELECT COUNT(*) FROM batches")).scalar()
            log(f"  [verify] batches rows preserved: {total}")
    else:
        from backend.models.chain_send import ChainNonceAllocation, ChainSendIdempotency

        insp = inspect(eng)
        existing = set(insp.get_table_names())
        for table, model in ((NONCE_TABLE, ChainNonceAllocation), (IDEM_TABLE, ChainSendIdempotency)):
            if table in existing:
                summary["skipped"].append(table)
                log(f"  [SKIP] {table} already exists (SQLite).")
            else:
                model.__table__.create(bind=eng, checkfirst=True)
                summary["created"].append(table)
                log(f"  [CREATE] {table} (SQLite).")

    log("  Migration completed (schema only).")
    return summary


if __name__ == "__main__":
    dbname = (default_engine.url.database or "")
    if dbname == "pharmatrack_db":
        print("[ABORT] Refusing to run against active database 'pharmatrack_db'.")
        print("        Use run_migration(engine=<isolated_test_engine>) or obtain explicit approval.")
        sys.exit(2)
    run_migration(default_engine)