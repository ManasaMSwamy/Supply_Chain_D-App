"""
Wallet Verification Migration (Stage 2)
=======================================
Additive, idempotent migration that adds:
  - users.blockchain_address (VARCHAR(42), nullable)
  - users.blockchain_address_verified_at (DATETIME, nullable)
  - wallet_verification_challenge (new table)

Design (see PHASE_BLOCKCHAIN_SEPOLIA_IMPLEMENTATION_PLAN_V3.md §7):
- A wallet address is only stored after a successful cryptographic ownership
  proof; this migration only adds storage.
- wallet_verification_challenge holds single-use, expiring (≤5 min) nonces bound
  to (user_id, address, chain_id). UNIQUE(nonce) prevents replay.

Safety:
  - MySQL: CREATE TABLE IF NOT EXISTS; columns added only when absent.
  - SQLite: CREATE TABLE via metadata (checkfirst); columns added only when absent.
  - NEVER modifies/deletes existing data in any table.
  - This script is NOT executed by application startup. Run explicitly only
    after approval (CP3).

Usage (operator, explicit only):
    cd <project_root>
    python -m backend.database.migrate_wallet_verification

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

CHALLENGE_TABLE = "wallet_verification_challenge"
USER_COLUMNS = {
    "blockchain_address": "VARCHAR(42) NULL",
    "blockchain_address_verified_at": "DATETIME NULL",
}

MYSQL_CHALLENGE = f"""
CREATE TABLE IF NOT EXISTS `{CHALLENGE_TABLE}` (
  `id` VARCHAR(36) NOT NULL,
  `user_id` VARCHAR(36) NOT NULL,
  `address` VARCHAR(42) NOT NULL,
  `chain_id` INT NOT NULL,
  `nonce` VARCHAR(64) NOT NULL,
  `message` TEXT NOT NULL,
  `issued_at` DATETIME(6) NOT NULL,
  `expires_at` DATETIME(6) NOT NULL,
  `consumed` BOOLEAN NOT NULL DEFAULT FALSE,
  `consumed_at` DATETIME(6) NULL,
  `created_at` DATETIME(6) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_wallet_challenge_nonce` (`nonce`),
  KEY `ix_wallet_challenge_user_address` (`user_id`, `address`),
  KEY `ix_wallet_challenge_user_id` (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
""".strip()


def _is_mysql(eng: Engine) -> bool:
    return not eng.url.drivername.startswith("sqlite")


def _column_names(conn, table: str) -> set[str]:
    return {col["name"] for col in inspect(conn).get_columns(table)}


def run_migration(engine: Optional[Engine] = None, verbose: bool = True) -> dict:
    eng = engine or default_engine
    is_mysql = _is_mysql(eng)
    summary = {
        "backend": "MySQL" if is_mysql else "SQLite",
        "created": [],
        "columns_added": [],
        "skipped": [],
        "errors": [],
    }

    def log(msg: str):
        if verbose:
            print(msg)

    with eng.begin() as conn:
        # 1) users columns (additive only)
        existing_cols = _column_names(conn, "users")
        for column, ddl_type in USER_COLUMNS.items():
            if column in existing_cols:
                summary["skipped"].append(f"users.{column}")
                log(f"  [SKIP] users.{column} already exists.")
            else:
                conn.execute(text(f"ALTER TABLE `users` ADD COLUMN `{column}` {ddl_type}"))
                summary["columns_added"].append(f"users.{column}")
                log(f"  [ADD] users.{column}")

        # 2) challenge table
        if is_mysql:
            conn.execute(text(MYSQL_CHALLENGE))
            summary["created"].append(CHALLENGE_TABLE)
            log(f"  [CREATE] {CHALLENGE_TABLE}")
        else:
            from backend.models.wallet_challenge import WalletVerificationChallenge

            if CHALLENGE_TABLE in inspect(conn).get_table_names():
                summary["skipped"].append(CHALLENGE_TABLE)
                log(f"  [SKIP] {CHALLENGE_TABLE} already exists (SQLite).")
            else:
                WalletVerificationChallenge.__table__.create(bind=conn, checkfirst=True)
                summary["created"].append(CHALLENGE_TABLE)
                log(f"  [CREATE] {CHALLENGE_TABLE} (SQLite).")

    log("  Migration completed (schema only).")
    return summary


if __name__ == "__main__":
    dbname = (default_engine.url.database or "")
    if dbname == "pharmatrack_db":
        print("[ABORT] Refusing to run against active database 'pharmatrack_db'.")
        print("        Use run_migration(engine=<isolated_test_engine>) or obtain explicit approval.")
        sys.exit(2)
    run_migration(default_engine)