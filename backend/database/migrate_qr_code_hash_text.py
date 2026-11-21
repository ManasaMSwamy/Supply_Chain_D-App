"""
QR Code Hash TEXT Migration
============================
Fixes the redistribution execution failure caused by mysql `qr_code_hash`
storing a JSON metadata string (~375 characters) while the column is defined
as VARCHAR(255), which truncates/invalidates the value.

This migration widens `batches.qr_code_hash` to TEXT on MySQL.

Safety guarantees:
  - Auto-detects MySQL vs SQLite from DATABASE_URL.
  - MySQL: checks the CURRENT data type of `batches.qr_code_hash` before
    running DDL. If it is already TEXT (or a larger compatible text type),
    the ALTER is skipped (idempotent). Otherwise it runs:
        ALTER TABLE batches MODIFY COLUMN qr_code_hash TEXT NULL;
  - SQLite: reports that no change is required (SQLite does not enforce
    VARCHAR length limits).
  - NEVER deletes or modifies existing data. All rows are preserved.
  - Safe to run more than once (re-running is a no-op).

Usage:
    cd <project_root>
    python -m backend.database.migrate_qr_code_hash_text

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

def _current_column_type_mysql(conn, table: str, column: str):
    """Return the current MySQL DATA_TYPE of `table`.`column`, or None."""
    result = conn.execute(
        text(
            "SELECT DATA_TYPE FROM information_schema.columns "
            "WHERE table_schema = DATABASE() "
            "AND table_name = :tbl AND column_name = :col"
        ),
        {"tbl": table, "col": column},
    )
    row = result.fetchone()
    return row[0] if row else None


def _is_text_type(data_type: str) -> bool:
    """Return True if the given MySQL data type can hold text >= 375 chars.

    TEXT types in MySQL: TINYTEXT(255), TEXT(65535), MEDIUMTEXT, LONGTEXT.
    We only treat TINYTEXT as insufficient (255 max, same problem as VARCHAR).
    """
    if not data_type:
        return False
    dt = data_type.lower()
    return dt in ("text", "mediumtext", "longtext")


def run_migration() -> None:
    is_mysql = not engine.url.drivername.startswith("sqlite")
    backend_label = "MySQL" if is_mysql else "SQLite"
    print("\n" + "=" * 60)
    print(f"  PharmaTrack QR Code Hash TEXT Migration  [{backend_label}]")
    print("=" * 60 + "\n")

    with engine.begin() as conn:

        if not is_mysql:
            # ------------------------------------------------------------------
            # SQLite: no change required
            # ------------------------------------------------------------------
            print("[batches] SQLite backend detected.")
            print("  SQLite does not enforce VARCHAR length limits, so")
            print("  qr_code_hash can already store the full JSON metadata string.")
            print("  No schema modification is required.")
        else:
            # ------------------------------------------------------------------
            # MySQL: inspect current type, then MODIFY to TEXT if needed
            # ------------------------------------------------------------------
            print("[batches] Checking current type of batches.qr_code_hash on MySQL...")
            current_type = _current_column_type_mysql(conn, "batches", "qr_code_hash")

            if current_type is None:
                print(f"  [SKIP]  batches.qr_code_hash column not found — nothing to do.")
            elif _is_text_type(current_type):
                print(
                    f"  [SKIP]  batches.qr_code_hash is already {current_type.upper()} "
                    f"(sufficient for JSON metadata). No change required."
                )
            else:
                print(
                    f"  [MODIFY] batches.qr_code_hash from {current_type.upper()} "
                    f"-> TEXT NULL"
                )
                conn.execute(
                    text("ALTER TABLE batches MODIFY COLUMN qr_code_hash TEXT NULL")
                )
                print("  [OK]    ALTER TABLE batches MODIFY COLUMN qr_code_hash TEXT NULL")

        # ------------------------------------------------------------------
        # Verification: confirm all rows are preserved (never delete data)
        # ------------------------------------------------------------------
        print("\n[verify] batches row count preserved:")
        total = conn.execute(text("SELECT COUNT(*) FROM batches")).scalar()
        print(f"  total batch rows: {total}")

        if is_mysql:
            new_type = _current_column_type_mysql(conn, "batches", "qr_code_hash")
            print(f"  batches.qr_code_hash data type now: {new_type.upper() if new_type else 'N/A'}")

    print("\n" + "=" * 60)
    print("  QR Code Hash TEXT Migration completed successfully.")
    print("=" * 60 + "\n")


if __name__ == "__main__":
    run_migration()
