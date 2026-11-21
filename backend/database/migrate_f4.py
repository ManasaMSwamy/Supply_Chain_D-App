"""
F4 Database Migration
=====================
Adds the `composition` column to the `medicines` table in a safe, idempotent
manner.  This supports the F4 Admin Medicine Approval & Manufacturer
Compliance Verification feature.

Safety guarantees:
  - Checks whether the column already exists before issuing ALTER TABLE.
  - Never drops tables, columns, or existing rows.
  - Never deletes users, medicines, batches, telemetry, alerts, IoT devices,
    blockchain transactions, or any other data.
  - Preserves Insulin Glargine, Comirnaty, Amoxicillin, existing batches,
    DHT11-001, telemetry, and blockchain records.
  - Safe to run more than once (re-running is a no-op).
  - Supports both MySQL and SQLite backends (auto-detected from DATABASE_URL).

Usage:
    cd <project_root>
    python -m backend.database.migrate_f4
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


def run_migration() -> None:
    is_mysql = not engine.url.drivername.startswith("sqlite")
    backend_label = "MySQL" if is_mysql else "SQLite"
    print(f"\n{'='*60}")
    print(f"  PharmaTrack F4 Migration  [{backend_label}]")
    print(f"{'='*60}\n")

    with engine.begin() as conn:
        # ----------------------------------------------------------------
        # 1. medicines table — add `composition` column if missing
        # ----------------------------------------------------------------
        print("[medicines] Adding F4 columns...")

        if _column_exists(conn, "medicines", "composition", is_mysql):
            print("  [SKIP]  medicines.composition already exists.")
        else:
            definition = "LONGTEXT NULL" if is_mysql else "TEXT"
            conn.execute(text(f"ALTER TABLE medicines ADD COLUMN composition {definition}"))
            print("  [ADD]   medicines.composition")

        # ----------------------------------------------------------------
        # 2. Verification counts
        # ----------------------------------------------------------------
        print("\n[verify] Row counts after migration:")

        for tbl in ("users", "medicines", "batches", "telemetries", "alerts", "iot_devices"):
            try:
                count = conn.execute(text(f"SELECT COUNT(*) FROM {tbl}")).scalar()
                print(f"  {tbl:<20} {count} row(s)")
            except Exception:
                print(f"  {tbl:<20} (table not found — skipped)")

        # ----------------------------------------------------------------
        # 3. Preserve existing medicines (show status distribution)
        # ----------------------------------------------------------------
        print("\n[verify] medicines approval_status distribution:")
        rows = conn.execute(
            text("SELECT approval_status, COUNT(*) FROM medicines GROUP BY approval_status")
        ).fetchall()
        for status, cnt in rows:
            print(f"  medicines.{status:<12} {cnt} row(s)")

    print(f"\n{'='*60}")
    print("  F4 Migration completed successfully.")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    run_migration()
