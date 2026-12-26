import os
from pathlib import Path
from sqlalchemy import create_engine, text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from .config import DATABASE_URL


def _redact_database_url(url: str) -> str:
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
    env = (environment if environment is not None else os.getenv("ENVIRONMENT", "")).lower()
    return env == "staging"


def _resolve_mysql_ssl_connect_args(tidb_ca_path: str | None) -> dict:
    ca_path = tidb_ca_path if tidb_ca_path is not None else os.getenv("TIDB_CA_PATH", "")
    if not ca_path:
        raise RuntimeError(
            "[DB] Staging TLS configuration error: TIDB_CA_PATH is not set. "
            "Set TIDB_CA_PATH to the TiDB CA certificate file "
            "(e.g. /etc/secrets/tidb-ca.pem). No connection was attempted."
        )
    project_root = Path(__file__).resolve().parent.parent.parent
    resolved_ca = Path(ca_path)
    if not resolved_ca.is_absolute():
        resolved_ca = project_root / resolved_ca
    if not resolved_ca.is_file() or not os.access(resolved_ca, os.R_OK):
        raise RuntimeError(
            "[DB] Staging TLS configuration error: TIDB_CA_PATH does not point to a "
            "readable file. Provide a valid TiDB CA certificate at the configured "
            "path. No connection was attempted."
        )
    return {
        "ssl_ca": str(resolved_ca),
        "ssl_verify_cert": True,
        "ssl_verify_identity": True,
    }


def create_database_engine(
    database_url: str | None = None,
    environment: str | None = None,
    tidb_ca_path: str | None = None,
    verify_connection: bool = True,
):
    url = database_url if database_url is not None else DATABASE_URL

    if url.startswith("sqlite"):
        return create_engine(url, connect_args={"check_same_thread": False})

    project_root = Path(__file__).resolve().parent.parent.parent
    ca_path = (
        tidb_ca_path
        if tidb_ca_path is not None
        else os.getenv("TIDB_CA_PATH")
        or str(project_root / "backend" / "certs" / "ca.pem")
    )

    connect_args = _resolve_mysql_ssl_connect_args(ca_path)

    engine = create_engine(
        url,
        pool_pre_ping=True,
        pool_recycle=3600,
        connect_args=connect_args,
    )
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


engine = create_database_engine()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
