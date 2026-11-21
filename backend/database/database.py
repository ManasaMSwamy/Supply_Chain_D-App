from sqlalchemy import create_engine, text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from .config import DATABASE_URL

# Create the SQLAlchemy engine for MySQL or SQLite
if DATABASE_URL.startswith("sqlite"):
    engine = create_engine(
        DATABASE_URL,
        connect_args={"check_same_thread": False}
    )
else:
    # pool_pre_ping checks connection liveness on each checkout, which is useful for MySQL
    engine = create_engine(
        DATABASE_URL,
        pool_pre_ping=True,
        pool_recycle=3600
    )
    # Verify MySQL connection immediately at startup — do NOT silently fall back to SQLite
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception as e:
        raise RuntimeError(
            f"[DB] Cannot connect to MySQL. Check DATABASE_URL in your .env file.\n"
            f"URL host/db: {DATABASE_URL.split('@')[-1]}\n"
            f"Error: {e}"
        ) from e

# Create configured SessionLocal class
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Create Base declarative class
Base = declarative_base()

# Database session dependency to yield session to FastAPI endpoints
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
