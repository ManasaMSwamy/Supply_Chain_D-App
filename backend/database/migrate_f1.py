"""
F1 Database Migration
=====================
Adds approval lifecycle and profile columns to the `users` and `medicines`
tables in a safe, idempotent manner.

Safety guarantees:
  - Checks whether each column already exists before issuing ALTER TABLE.
  - Never drops tables, columns, or existing rows.
  - Never deletes users, medicines, batches, telemetry, or alerts.
  - Safe to run more than once (re-running is a no-op for already-added columns).
  - Sets approval_status = 'Approved' for ALL existing rows so current
    development accounts and IoT/telemetry testing continue to work.

Usage:
    cd <project_root>
    python -m backend.database.migrate_f1

Supports both MySQL and SQLite backends (auto-detected from DATABASE_URL).
"""

import sys
import os

# ---------------------------------------------------------------------------
# Ensure project root is on sys.path when run as a script
# ---------------------------------------------------------------------------
_project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from sqlalchemy import text, inspect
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
        # SQLite: use PRAGMA
        result = conn.execute(text(f"PRAGMA table_info({table})"))
        cols = [row[1] for row in result.fetchall()]
        return column in cols


def _add_column_if_missing(conn, table: str, column: str, definition: str, is_mysql: bool) -> bool:
    """
    Add `column` to `table` with the given SQL `definition` if it does not
    already exist.  Returns True if the column was added, False if skipped.
    """
    if _column_exists(conn, table, column, is_mysql):
        print(f"  [SKIP]  {table}.{column} already exists.")
        return False
    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {definition}"))
    print(f"  [ADD]   {table}.{column}")
    return True


# ---------------------------------------------------------------------------
# Column definitions
# ---------------------------------------------------------------------------

# users table — new F1 columns
USERS_COLUMNS = [
    # (column_name, SQL_definition_mysql, SQL_definition_sqlite)
    ("approval_status",    "VARCHAR(20) NOT NULL DEFAULT 'Approved'",  "VARCHAR(20) NOT NULL DEFAULT 'Approved'"),
    ("approved_by",        "VARCHAR(36) NULL",                          "VARCHAR(36)"),
    ("approved_at",        "DATETIME NULL",                             "DATETIME"),
    ("rejection_reason",   "TEXT NULL",                                 "TEXT"),
    ("created_by_id",      "VARCHAR(36) NULL",                          "VARCHAR(36)"),
    ("organization_name",  "VARCHAR(255) NULL",                         "VARCHAR(255)"),
    ("license_number",     "VARCHAR(100) NULL",                         "VARCHAR(100)"),
    ("regulatory_number",  "VARCHAR(100) NULL",                         "VARCHAR(100)"),
    ("contact_person",     "VARCHAR(255) NULL",                         "VARCHAR(255)"),
    ("phone",              "VARCHAR(50) NULL",                          "VARCHAR(50)"),
    ("address",            "TEXT NULL",                                  "TEXT"),
    ("city",               "VARCHAR(100) NULL",                         "VARCHAR(100)"),
    ("state",              "VARCHAR(100) NULL",                         "VARCHAR(100)"),
    ("country",            "VARCHAR(100) NULL",                         "VARCHAR(100)"),
    ("postal_code",        "VARCHAR(20) NULL",                          "VARCHAR(20)"),
    ("compliance_doc_data","LONGTEXT NULL",                             "TEXT"),
]

# medicines table — new F1 columns
MEDICINES_COLUMNS = [
    ("approval_status",  "VARCHAR(20) NOT NULL DEFAULT 'Approved'",  "VARCHAR(20) NOT NULL DEFAULT 'Approved'"),
    ("submitted_at",     "DATETIME NULL",                             "DATETIME"),
    ("approved_by",      "VARCHAR(36) NULL",                          "VARCHAR(36)"),
    ("approved_at",      "DATETIME NULL",                             "DATETIME"),
    ("rejection_reason", "TEXT NULL",                                  "TEXT"),
    ("packaging_image",  "LONGTEXT NULL",                             "TEXT"),
    ("license_image",    "LONGTEXT NULL",                             "TEXT"),
]


# ---------------------------------------------------------------------------
# Main migration
# ---------------------------------------------------------------------------

def run_migration() -> None:
    is_mysql = not engine.url.drivername.startswith("sqlite")
    backend_label = "MySQL" if is_mysql else "SQLite"
    print(f"\n{'='*60}")
    print(f"  PharmaTrack F1 Migration  [{backend_label}]")
    print(f"{'='*60}\n")

    with engine.begin() as conn:

        # ----------------------------------------------------------------
        # 1. users table
        # ----------------------------------------------------------------
        print("[users] Adding F1 columns...")
        users_added = 0
        for col_name, mysql_def, sqlite_def in USERS_COLUMNS:
            definition = mysql_def if is_mysql else sqlite_def
            if _add_column_if_missing(conn, "users", col_name, definition, is_mysql):
                users_added += 1

        # ----------------------------------------------------------------
        # 2. medicines table
        # ----------------------------------------------------------------
        print("\n[medicines] Adding F1 columns...")
        meds_added = 0
        for col_name, mysql_def, sqlite_def in MEDICINES_COLUMNS:
            definition = mysql_def if is_mysql else sqlite_def
            if _add_column_if_missing(conn, "medicines", col_name, definition, is_mysql):
                meds_added += 1

        # ----------------------------------------------------------------
        # 3. Back-fill existing rows
        #    Set approval_status = 'Approved' for any row that has NULL
        #    (can happen if the column was just added with a DEFAULT but
        #    the DB engine did not apply it to pre-existing rows on SQLite).
        # ----------------------------------------------------------------
        print("\n[backfill] Setting approval_status = 'Approved' for existing rows...")

        result = conn.execute(
            text("UPDATE users SET approval_status = 'Approved' WHERE approval_status IS NULL OR approval_status = ''")
        )
        print(f"  users    updated: {result.rowcount} row(s)")

        result = conn.execute(
            text("UPDATE medicines SET approval_status = 'Approved' WHERE approval_status IS NULL OR approval_status = ''")
        )
        print(f"  medicines updated: {result.rowcount} row(s)")

        # ----------------------------------------------------------------
        # 4. Verification counts
        # ----------------------------------------------------------------
        print("\n[verify] Row counts after migration:")

        for tbl in ("users", "medicines", "batches", "telemetries", "alerts", "iot_devices"):
            try:
                count = conn.execute(text(f"SELECT COUNT(*) FROM {tbl}")).scalar()
                print(f"  {tbl:<20} {count} row(s)")
            except Exception:
                print(f"  {tbl:<20} (table not found — skipped)")

        # ----------------------------------------------------------------
        # 5. Approval status distribution
        # ----------------------------------------------------------------
        print("\n[verify] approval_status distribution:")
        for tbl in ("users", "medicines"):
            rows = conn.execute(
                text(f"SELECT approval_status, COUNT(*) FROM {tbl} GROUP BY approval_status")
            ).fetchall()
            for status, cnt in rows:
                print(f"  {tbl}.{status:<12} {cnt} row(s)")

    print(f"\n{'='*60}")
    print("  F1 Migration completed successfully.")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    run_migration()
