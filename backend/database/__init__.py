from .database import engine, SessionLocal, Base, get_db
from .config import DATABASE_URL

__all__ = ["engine", "SessionLocal", "Base", "get_db", "DATABASE_URL", "init_db", "seed_db"]


def init_db() -> None:
    """
    Initialize the database by creating all tables.
    Lazy imports the actual implementation to avoid circular imports.
    """
    from .init_db import init_db as _init_db
    return _init_db()


def seed_db(db) -> None:
    """
    Seed the database with initial records.
    Lazy imports the actual implementation to avoid circular imports.
    """
    from .seed import seed_db as _seed_db
    return _seed_db(db)
