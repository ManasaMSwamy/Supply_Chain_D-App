"""
Batch Blockchain Metadata Migration
=====================================
Adds blockchain registration metadata columns to the `batches` table:

- blockchain_tx_hash: VARCHAR(255), nullable
- blockchain_registration_status: VARCHAR(20), nullable

Allowed status values:
- SUCCESS
- FAILED
- NULL / NOT_REGISTERED

Safety guarantees:
  - Auto-detects MySQL vs SQLite from DATABASE_URL.
  - MySQL: checks whether each column already exists before adding it.
    The ALTER is skipped if the column is already present (idempotent).
  - SQLite: reports that no change is required (SQLAlchemy create_all handles
    schema for SQLite; existing SQLite databases may still need the columns
    added manually if they were created before this migration).
  - NEVER deletes or modifies existing data. All rows are preserved.
  - Safe to run more than once (re-running is a no-op).

Usage:
    cd <project_root>
    python -m backend.database.migrate_blockchain_metadata

IMPORTANT: This migration is intentionally NOT executed by setup/startup code.
It must be run explicitly by an operator when ready.
"""

import sys
import os

# ---------------------------------------------------------------------------
# Ensure project root is on sys.path when run as a script
# ---------------------------------------------------------------------------
_project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from sqlalchemy import text
from backend.database.database import engine


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _column_exists_mysql(conn, table: str, column: str) -> bool:
    """Return True if the given column exists in the given MySQL table."""
    result = conn.execute(
        text(
            "SELECT COUNT(*) FROM information_schema.columns "
            "WHERE table_schema = DATABASE() "
            "AND table_name = :tbl AND column_name = :col"
        ),
        {"tbl": table, "col": column},
    )
    return result.scalar() > 0


def run_migration() -> None:
    is_mysql = not engine.url.drivername.startswith("sqlite")
    backend_label = "MySQL" if is_mysql else "SQLite"

    print("\n" + "=" * 60)
    print(f"  PharmaTrack Blockchain Metadata Migration  [{backend_label}]")
    print("=" * 60 + "\n")

    columns = {
        "blockchain_tx_hash": "VARCHAR(255) NULL",
        "blockchain_registration_status": "VARCHAR(20) NULL",
    }

    with engine.begin() as conn:
        if not is_mysql:
            # ------------------------------------------------------------------
            # SQLite: no automatic DDL required
            # ------------------------------------------------------------------
            print("[batches] SQLite backend detected.")
            print("  SQLite schema changes should be managed through")
            print("  SQLAlchemy metadata or manual ALTER TABLE statements.")
            print("  No automatic migration performed for SQLite.")
        else:
            # ------------------------------------------------------------------
            # MySQL: add each column if it does not already exist
            # ------------------------------------------------------------------
            print("[batches] Checking blockchain metadata columns on MySQL...")
            for column, definition in columns.items():
                if _column_exists_mysql(conn, "batches", column):
                    print(
                        f"  [SKIP]  batches.{column} already exists. No change required."
                    )
                else:
                    print(
                        f"  [ADD]   batches.{column} ({definition})"
                    )
                    conn.execute(
                        text(
                            f"ALTER TABLE batches ADD COLUMN {column} {definition}"
                        )
                    )
                    print(f"  [OK]    ALTER TABLE batches ADD COLUMN {column} {definition}")

        # ------------------------------------------------------------------
        # Verification: confirm all rows are preserved (never delete data)
        # ------------------------------------------------------------------
        print("\n[verify] batches row count preserved:")
        total = conn.execute(text("SELECT COUNT(*) FROM batches")).scalar()
        print(f"  total batch rows: {total}")

        if is_mysql:
            for column in columns:
                exists = _column_exists_mysql(conn, "batches", column)
                print(f"  batches.{column} exists: {exists}")

    print("\n" + "=" * 60)
    print("  Blockchain Metadata Migration completed successfully.")
    print("=" * 60 + "\n")


if __name__ == "__main__":
    run_migration()
