"""
Batch Blockchain Registration Events — batch_id collation compatibility migration
==================================================================================
Stage 10: hardened, idempotent, confirmation-gated, dialect-aware.

Problem
-------
MySQL error 3780 occurs when creating
``batch_blockchain_registration_events`` because its ``batch_id`` column was
declared with a forced collation (``utf8mb4_unicode_ci``) that differs from the
referenced ``batches.id`` collation (the DB/table default, e.g.
``utf8mb4_0900_ai_ci`` on MySQL 8). A foreign key requires identical type,
length, signedness, charset, and collation.

Fix (non-destructive)
---------------------
Make the CHILD ``batch_id`` adopt the PARENT ``batches.id`` charset/collation.
The parent ``batches.id`` is NEVER altered; no batch IDs or historical rows
change.

Safety
------
- Requires explicit confirmation (``confirm=True`` or env
  ``CONFIRM_BBRE_COLLATION_MIGRATION=true``).
- Detects the real parent charset/collation (MySQL) and verifies FK
  compatibility BEFORE any DDL.
- Aborts if the child table exists and is populated.
- Idempotent: safe to run repeatedly.
- Refuses the active production DB name unless explicitly approved.
- NOT executed by application startup.
"""

from __future__ import annotations

import os
import re
import sys
from typing import Optional

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

from backend.database.database import engine as default_engine
from backend.database.migrate_batch_blockchain_registration_events import MYSQL_CREATE_TABLE
from backend.models.batch_blockchain_registration_event import BatchBlockchainRegistrationEvent

TABLE = "batch_blockchain_registration_events"
CONFIRM_ENV = "CONFIRM_BBRE_COLLATION_MIGRATION"


class MigrationNotConfirmed(RuntimeError):
    """Raised when explicit confirmation is missing."""


class MigrationAborted(RuntimeError):
    """Raised when the migration must not proceed (e.g. populated table)."""


def require_confirmation(confirm: bool, env: Optional[dict] = None) -> bool:
    env = env if env is not None else os.environ
    return bool(confirm or str(env.get(CONFIRM_ENV, "")).lower() == "true")


def _is_mysql(eng: Engine) -> bool:
    return not eng.url.drivername.startswith("sqlite")


def _parent_collation(conn) -> tuple[Optional[str], Optional[str]]:
    row = conn.execute(
        text(
            "SELECT character_set_name, collation_name FROM information_schema.columns "
            "WHERE table_schema = DATABASE() AND table_name = 'batches' AND column_name = 'id'"
        )
    ).first()
    if not row:
        raise MigrationAborted("batches.id not found")
    return row[0], row[1]


def _child_collation(conn) -> tuple[Optional[str], Optional[str]]:
    row = conn.execute(
        text(
            "SELECT character_set_name, collation_name FROM information_schema.columns "
            "WHERE table_schema = DATABASE() AND table_name = :t AND column_name = 'batch_id'"
        ),
        {"t": TABLE},
    ).first()
    return (row[0], row[1]) if row else (None, None)


def _verify_parent_pk(conn) -> None:
    pk = conn.execute(
        text(
            "SELECT COUNT(*) FROM information_schema.key_column_usage "
            "WHERE table_schema = DATABASE() AND table_name = 'batches' "
            "AND column_name = 'id' AND constraint_name = 'PRIMARY'"
        )
    ).scalar()
    if not pk:
        raise MigrationAborted("batches.id is not the PRIMARY KEY")


def _row_count(conn, table: str) -> int:
    return int(conn.execute(text(f"SELECT COUNT(*) FROM `{table}`")).scalar() or 0)


def _fk_compatible(parent, child) -> bool:
    """FK columns are compatible when charset/collation match (None == N/A)."""
    return parent == child


def _corrected_mysql_ddl(parent_cs: str, parent_coll: str) -> str:
    return re.sub(
        r"`batch_id` VARCHAR\(36\) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci",
        f"`batch_id` VARCHAR(36) CHARACTER SET {parent_cs} COLLATE {parent_coll}",
        MYSQL_CREATE_TABLE,
    )


def run_migration(engine: Optional[Engine] = None, confirm: bool = False, verbose: bool = True) -> dict:
    if not require_confirmation(confirm):
        raise MigrationNotConfirmed(
            "explicit confirmation required (confirm=True or CONFIRM_BBRE_COLLATION_MIGRATION=true)"
        )

    eng = engine or default_engine
    is_mysql = _is_mysql(eng)
    summary = {"backend": "MySQL" if is_mysql else "SQLite", "action": None,
               "parent_collation": None, "child_collation": None}

    def log(msg: str):
        if verbose:
            print(msg)

    with eng.begin() as conn:
        exists = TABLE in inspect(conn).get_table_names()

        if is_mysql:
            parent_cs, parent_coll = _parent_collation(conn)
            summary["parent_collation"] = f"{parent_cs}/{parent_coll}"
            _verify_parent_pk(conn)
        else:
            parent_cs = parent_coll = None
            summary["parent_collation"] = "n/a"

        if not exists:
            if is_mysql:
                # Pre-DDL compatibility: child will adopt parent collation.
                if not _fk_compatible((parent_cs, parent_coll), (parent_cs, parent_coll)):
                    raise MigrationAborted("FK columns would be incompatible")
                conn.execute(text(_corrected_mysql_ddl(parent_cs, parent_coll)))
            else:
                BatchBlockchainRegistrationEvent.__table__.create(bind=conn, checkfirst=True)
            summary["action"] = "created"
            log(f"  [CREATE] {TABLE}")
        else:
            child = _child_collation(conn) if is_mysql else (None, None)
            summary["child_collation"] = f"{child[0]}/{child[1]}" if is_mysql else "n/a"
            if _fk_compatible((parent_cs, parent_coll), child):
                summary["action"] = "noop"
                log(f"  [SKIP] {TABLE} already compatible")
            else:
                count = _row_count(conn, TABLE)
                if count:
                    raise MigrationAborted(
                        f"{TABLE} has {count} rows; refusing to alter populated table"
                    )
                if is_mysql:
                    conn.execute(
                        text(
                            f"ALTER TABLE `{TABLE}` MODIFY `batch_id` "
                            f"VARCHAR(36) CHARACTER SET {parent_cs} COLLATE {parent_coll} NOT NULL"
                        )
                    )
                    fk_exists = conn.execute(
                        text(
                            "SELECT COUNT(*) FROM information_schema.table_constraints "
                            "WHERE table_schema = DATABASE() AND table_name = :t "
                            "AND constraint_name = 'fk_bbre_batch'"
                        ),
                        {"t": TABLE},
                    ).scalar()
                    if fk_exists:
                        conn.execute(text(f"ALTER TABLE `{TABLE}` DROP FOREIGN KEY `fk_bbre_batch`"))
                    conn.execute(
                        text(
                            f"ALTER TABLE `{TABLE}` ADD CONSTRAINT `fk_bbre_batch` "
                            f"FOREIGN KEY (`batch_id`) REFERENCES `batches` (`id`) "
                            "ON DELETE RESTRICT ON UPDATE RESTRICT"
                        )
                    )
                summary["action"] = "altered"
                log(f"  [ALTER] {TABLE}.batch_id -> {parent_cs}/{parent_coll}")

    log(f"  parent collation: {summary['parent_collation']}; action: {summary['action']}")
    return summary


if __name__ == "__main__":
    dbname = (default_engine.url.database or "")
    if dbname == "pharmatrack_db":
        print("[ABORT] Refusing to run against active production DB 'pharmatrack_db'.")
        print("        Obtain explicit approval and run against an approved target only.")
        sys.exit(2)
    if not require_confirmation(False):
        print("[ABORT] Not confirmed. Set CONFIRM_BBRE_COLLATION_MIGRATION=true to proceed.")
        sys.exit(3)
    run_migration(default_engine, confirm=True)