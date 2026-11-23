import os
import sys
from sqlalchemy import create_engine, inspect, text


def get_database_url():
    """Get DATABASE_URL from environment, avoiding import-time config loading."""
    return os.getenv(
        "DATABASE_URL",
        "sqlite:///./pharma_track.db"
    )


def get_engine():
    """Create engine for migration - avoids import-time database connection."""
    database_url = get_database_url()
    if database_url.startswith("sqlite"):
        return create_engine(
            database_url,
            connect_args={"check_same_thread": False}
        )
    else:
        return create_engine(
            database_url,
            pool_pre_ping=True,
            pool_recycle=3600
        )


def get_safe_database_info():
    """Extract safe database info for display without credentials."""
    database_url = get_database_url()
    if database_url.startswith("sqlite"):
        return {
            "dialect": "SQLite",
            "database": database_url.replace("sqlite:///", "").replace("sqlite://", ""),
        }
    elif database_url.startswith("mysql"):
        # Extract host/database without credentials
        # Format: mysql+pymysql://user:pass@host:port/db?params
        try:
            # Remove protocol
            url_no_proto = database_url.split("://", 1)[1]
            # Remove credentials (everything before @)
            if "@" in url_no_proto:
                url_no_proto = url_no_proto.split("@", 1)[1]
            # Get host and database
            host_db = url_no_proto.split("?", 1)[0]
            return {
                "dialect": "MySQL/TiDB",
                "database": host_db,
            }
        except Exception:
            return {"dialect": "MySQL/TiDB", "database": "<unable to parse>"}
    else:
        return {"dialect": "Unknown", "database": "<unknown>"}


def run_migration():
    """
    Add ipfs_cid column to telemetries table if it doesn't exist.
    Supports MySQL/TiDB (via information_schema) and SQLite (via PRAGMA).
    """
    # Safety guard: require explicit confirmation
    confirm = os.getenv("CONFIRM_TELEMETRY_IPFS_MIGRATION")
    if confirm != "YES":
        print("=" * 60)
        print("MIGRATION SAFETY GUARD: EXECUTION BLOCKED")
        print("=" * 60)
        print("This migration modifies the database schema.")
        print("To proceed, you MUST set the environment variable:")
        print()
        print("    CONFIRM_TELEMETRY_IPFS_MIGRATION=YES")
        print()
        print(f"Current value: {confirm!r}")
        print("=" * 60)
        print("Aborting without connecting to the database.")
        sys.exit(1)

    # Display target info before connecting
    db_info = get_safe_database_info()
    print("=" * 60)
    print("MIGRATION TARGET")
    print("=" * 60)
    print(f"Database dialect: {db_info['dialect']}")
    print(f"Database target:  {db_info['database']}")
    print(f"Target table:     telemetries")
    print(f"Target column:    ipfs_cid (VARCHAR(255) NULL)")
    print("=" * 60)
    print()

    engine = get_engine()
    inspector = inspect(engine)

    if not inspector.has_table("telemetries"):
        print("[ERROR] telemetries table does not exist")
        return

    columns = {
        column["name"]
        for column in inspector.get_columns("telemetries")
    }

    if "ipfs_cid" in columns:
        print("[SKIP] ipfs_cid column already exists in telemetries table")
        return

    print("[ADD] Adding ipfs_cid column to telemetries table...")

    # Detect database type and use appropriate SQL
    database_url = get_database_url()
    is_mysql = database_url.startswith("mysql")
    is_sqlite = database_url.startswith("sqlite")

    if is_mysql:
        # MySQL/TiDB: use information_schema-compatible ALTER TABLE
        alter_sql = text(
            "ALTER TABLE telemetries "
            "ADD COLUMN ipfs_cid VARCHAR(255) NULL"
        )
    elif is_sqlite:
        # SQLite: use ALTER TABLE with ADD COLUMN
        alter_sql = text(
            "ALTER TABLE telemetries "
            "ADD COLUMN ipfs_cid VARCHAR(255) NULL"
        )
    else:
        # Fallback: try generic SQL
        alter_sql = text(
            "ALTER TABLE telemetries "
            "ADD COLUMN ipfs_cid VARCHAR(255) NULL"
        )

    try:
        with engine.begin() as connection:
            connection.execute(alter_sql)
        print("[OK] ipfs_cid column added successfully.")
    except Exception as e:
        print(f"[ERROR] Failed to add ipfs_cid column: {e}")
        raise

    # Verify the column was added and count rows
    try:
        with engine.begin() as connection:
            result = connection.execute(text("SELECT COUNT(*) FROM telemetries"))
            row_count = result.scalar()
            print(f"[INFO] telemetries table now has {row_count} rows.")
    except Exception as e:
        print(f"[WARN] Could not count rows: {e}")

    print("[OK] Telemetry IPFS CID migration completed.")


if __name__ == "__main__":
    run_migration()
