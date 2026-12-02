import os
from sqlalchemy import create_engine, text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from .config import DATABASE_URL


def _redact_database_url(url: str) -> str:
    """Return a log-safe representation of a database URL.

    Strips any embedded credentials (userinfo) so that passwords are never
    emitted to logs. Only scheme + host + port + path are preserved.
    """
    if not url:
        return "<unset>"
    try:
        from urllib.parse import urlsplit

        parts = urlsplit(url)
        host = parts.hostname or "<host>"
        try:
            port = parts.port
        except ValueError:
            port = None
        return f"{parts.scheme}://{host}{':' + str(port) if port else ''}{parts.path}"
    except Exception:
        return "<redacted>"


def _is_staging(environment: str | None) -> bool:
    """True only when the process is explicitly configured as staging."""
    env = (environment if environment is not None else os.getenv("ENVIRONMENT", "")).lower()
    return env == "staging"


def _resolve_mysql_ssl_connect_args(tidb_ca_path: str | None) -> dict:
    """Build PyMySQL SSL connect args for staging TiDB with CA verification.

    The CA certificate is always loaded from the configured file path (never
    embedded in source). TLS certificate and hostname verification remain
    enabled; there is no insecure fallback. Raises a sanitized RuntimeError if
    the CA file is missing or unreadable.
    """
    ca_path = tidb_ca_path if tidb_ca_path is not None else os.getenv("TIDB_CA_PATH", "")
    if not ca_path:
        raise RuntimeError(
            "[DB] Staging TLS configuration error: TIDB_CA_PATH is not set. "
            "Set TIDB_CA_PATH to the TiDB CA certificate file "
            "(e.g. /etc/secrets/tidb-ca.pem). No connection was attempted."
        )
    if not os.path.isfile(ca_path) or not os.access(ca_path, os.R_OK):
        raise RuntimeError(
            "[DB] Staging TLS configuration error: TIDB_CA_PATH does not point to a "
            "readable file. Provide a valid TiDB CA certificate at the configured "
            "path. No connection was attempted."
        )
    # ssl_verify_cert -> ssl.CERT_REQUIRED; ssl_verify_identity -> hostname check.
    # ssl_disabled is never set, so PyMySQL's secure default (disabled=False) holds.
    return {
        "ssl_ca": ca_path,
        "ssl_verify_cert": True,
        "ssl_verify_identity": True,
    }


def create_database_engine(
    database_url: str | None = None,
    environment: str | None = None,
    tidb_ca_path: str | None = None,
    verify_connection: bool = True,
):
    """Create the SQLAlchemy engine for the given configuration.

    - SQLite: unchanged local behaviour (check_same_thread disabled).
    - MySQL/TiDB in staging: TLS via the CA at TIDB_CA_PATH, verification on.
    - MySQL/TiDB otherwise (production / local): existing behaviour preserved
      (no TLS args injected here; production is never redirected to staging).
    """
    url = database_url if database_url is not None else DATABASE_URL

    if url.startswith("sqlite"):
        return create_engine(url, connect_args={"check_same_thread": False})

    connect_args: dict = {}
    if _is_staging(environment):
        # Fails loudly (sanitized) if the CA is missing/unreadable — never
        # silently falls back to an insecure connection.
        connect_args = _resolve_mysql_ssl_connect_args(tidb_ca_path)

    # pool_pre_ping checks connection liveness on each checkout, which is useful for MySQL
    engine = create_engine(
        url,
        pool_pre_ping=True,
        pool_recycle=3600,
        connect_args=connect_args,
    )
    # Verify MySQL connection immediately at startup — do NOT silently fall back
    # to SQLite. The error is sanitized so credentials never reach the logs.
    if verify_connection:
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
        except Exception as e:
            raise RuntimeError(
                f"[DB] Cannot connect to MySQL. Check DATABASE_URL in your .env file.\n"
                f"URL host/db: {_redact_database_url(url)}\n"
                f"Error: {e}"
            ) from e
    return engine


# Create the configured SQLAlchemy engine at import time (unchanged contract).
engine = create_database_engine()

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