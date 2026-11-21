"""
Redistribution Database Migration
==================================
Adds the `parent_batch_id` column, index, and foreign key to the `batches`
table in a safe, idempotent, additive manner.  This supports the redistribution
execution flow where a child batch lot points back to its original/parent lot.

Safety guarantees:
  - Checks whether the column / index / FK already exist before issuing DDL.
  - Only ever issues ADD operations.  NEVER drops or recreates the `batches`
    table, and NEVER drops tables, columns, indexes, foreign keys, or rows.
  - Preserves every existing batch row unchanged.
  - Safe to run more than once (re-running is a no-op).
  - Supports the active MySQL backend (auto-detected from DATABASE_URL) and
    also remains SQLite-compatible.

Usage:
    cd <project_root>
    python -m backend.database.migrate_redistribution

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

def _column_exists(conn, table: str, column: str, is_mysql: bool) -> bool:
    """Return True if `column` already exists in `table`."""
    if is_mysql:
        result = conn.execute(
            text(
                "SELECT COUNT(*) FROM information_schema.columns "
                "WHERE table_schema = DATABASE() "
                "AND table_name = :tbl AND column_name = :col"
            ),
            {"tbl": table, "col": column},
        )
        return result.scalar() > 0
    else:
        result = conn.execute(text(f"PRAGMA table_info({table})"))
        cols = [row[1] for row in result.fetchall()]
        return column in cols


def _index_exists(conn, index_name: str, is_mysql: bool) -> bool:
    """Return True if an index named `index_name` exists."""
    if is_mysql:
        result = conn.execute(
            text(
                "SELECT COUNT(*) FROM information_schema.statistics "
                "WHERE table_schema = DATABASE() AND index_name = :idx"
            ),
            {"idx": index_name},
        )
        return result.scalar() > 0
    else:
        indexes = conn.execute(text("PRAGMA index_list(batches)")).fetchall()
        return any(row[1] == index_name for row in indexes)


def _foreign_key_exists(conn, fk_name: str, is_mysql: bool) -> bool:
    """Return True if a foreign key constraint named `fk_name` exists."""
    if is_mysql:
        result = conn.execute(
            text(
                "SELECT COUNT(*) FROM information_schema.referential_constraints "
                "WHERE constraint_schema = DATABASE() AND constraint_name = :fk"
            ),
            {"fk": fk_name},
        )
        return result.scalar() > 0
    else:
        # SQLite foreign key lists may be empty depending on FKs; treat
        # as best-effort and prefer the column existence guard on SQLite.
        return False


def run_migration() -> None:
    is_mysql = not engine.url.drivername.startswith("sqlite")
    backend_label = "MySQL" if is_mysql else "SQLite"
    print("\n" + "=" * 60)
    print(f"  PharmaTrack Redistribution Migration  [{backend_label}]")
    print("=" * 60 + "\n")

    with engine.begin() as conn:

        # ------------------------------------------------------------------
        # 1. Add parent_batch_id column (if missing)
        # ------------------------------------------------------------------
        print("[batches] Adding parent_batch_id column...")
        if _column_exists(conn, "batches", "parent_batch_id", is_mysql):
            print("  [SKIP]  batches.parent_batch_id already exists.")
        else:
            definition = "VARCHAR(36) NULL" if is_mysql else "VARCHAR(36)"
            conn.execute(
                text(f"ALTER TABLE batches ADD COLUMN parent_batch_id {definition}")
            )
            print("  [ADD]   batches.parent_batch_id")

        # ------------------------------------------------------------------
        # 2. Add index idx_batches_parent_batch_id (if missing)
        # ------------------------------------------------------------------
        print("\n[batches] Ensuring index idx_batches_parent_batch_id...")
        if _index_exists(conn, "idx_batches_parent_batch_id", is_mysql):
            print("  [SKIP]  idx_batches_parent_batch_id already exists.")
        else:
            conn.execute(
                text(
                    "CREATE INDEX idx_batches_parent_batch_id "
                    "ON batches (parent_batch_id)"
                )
            )
            print("  [ADD]   idx_batches_parent_batch_id")

        # ------------------------------------------------------------------
        # 3. Add FK fk_batch_parent (if missing)
        # ------------------------------------------------------------------
        print("\n[batches] Ensuring foreign key fk_batch_parent...")
        if _foreign_key_exists(conn, "fk_batch_parent", is_mysql):
            print("  [SKIP]  fk_batch_parent already exists.")
        else:
            if is_mysql:
                try:
                    conn.execute(
                        text(
                            "ALTER TABLE batches "
                            "ADD CONSTRAINT fk_batch_parent "
                            "FOREIGN KEY (parent_batch_id) "
                            "REFERENCES batches (id) ON DELETE SET NULL"
                        )
                    )
                    print("  [ADD]   fk_batch_parent (parent_batch_id -> batches.id)")
                except Exception as e:
                    # The column or index may exist but the constraint reference
                    # could already be present under a legacy name; do not abort.
                    print(f"  [WARN]  Could not add FK fk_batch_parent: {e}")
                    raise
            else:
                # SQLite cannot ALTER TABLE ADD CONSTRAINT. If the column exists
                # and the table was created with the FK in the DDL, it is already
                # sufficient. Nothing else to do here.
                print("  [SKIP]  SQLite: FK enforced via schema DDL (no ALTER ADD FK).")

        # ------------------------------------------------------------------
        # 4. Verification
        # ------------------------------------------------------------------
        print("\n[verify] batches columns now present:")
        cols = [row[1] for row in conn.execute(text("PRAGMA table_info(batches)")).fetchall()] if not is_mysql else None
        if cols is not None:
            has_col = "parent_batch_id" in cols
            print(f"  parent_batch_id: {has_col}")
        else:
            result = conn.execute(
                text(
                    "SELECT COUNT(*) FROM information_schema.columns "
                    "WHERE table_schema = DATABASE() "
                    "AND table_name = 'batches' AND column_name = 'parent_batch_id'"
                )
            )
            print(f"  parent_batch_id: {result.scalar() > 0}")

        total = conn.execute(text("SELECT COUNT(*) FROM batches")).scalar()
        print(f"  total batch rows preserved: {total}")

    print("\n" + "=" * 60)
    print("  Redistribution Migration completed successfully.")
    print("=" * 60 + "\n")


if __name__ == "__main__":
    run_migration()

