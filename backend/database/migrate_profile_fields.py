"""Idempotently add user-profile-only columns for Task 8A."""
import os, sys
from sqlalchemy import text
_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))) )
if _root not in sys.path: sys.path.insert(0, _root)
from backend.database.database import engine

def run_migration():
    mysql = not engine.url.drivername.startswith("sqlite")
    fields = {
        "profile_photo": "VARCHAR(255) NULL",
        "profile_description": "TEXT NULL",
        "designation": "VARCHAR(150) NULL",
        "operating_region": "VARCHAR(255) NULL",
        "department": "VARCHAR(255) NULL",
    }
    with engine.begin() as conn:
        if mysql:
            existing = {r[0] for r in conn.execute(text("SELECT column_name FROM information_schema.columns WHERE table_schema=DATABASE() AND table_name='users'"))}
        else:
            existing = {r[1] for r in conn.execute(text("PRAGMA table_info(users)"))}
        for name, definition in fields.items():
            if name not in existing:
                conn.execute(text(f"ALTER TABLE users ADD COLUMN {name} {definition}"))

if __name__ == "__main__":
    run_migration()
