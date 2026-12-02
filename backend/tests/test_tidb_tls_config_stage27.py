"""
Stage 27: TiDB TLS connection configuration tests.

These tests never open a real database connection:
- the pure resolver ``_resolve_mysql_ssl_connect_args`` is exercised directly, and
- engines built for non-staging targets never connect at build time.

They verify:
1. Staging MySQL config includes the configured CA certificate path.
2. A missing CA file fails safely (sanitized error).
3. No insecure TLS fallback is possible.
4. SQLite configuration remains unchanged.
5. Credentials and certificate contents are never exposed in logs.
6. Production configuration is not accidentally redirected to staging.
"""

import os
import sys
from pathlib import Path

import pytest

# Never let backend imports touch a real DB during collection.
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

backend_path = Path(__file__).parent.parent
if str(backend_path) not in sys.path:
    sys.path.insert(0, str(backend_path))

from backend.database.database import (  # noqa: E402
    _is_staging,
    _redact_database_url,
    _resolve_mysql_ssl_connect_args,
    create_database_engine,
)


MYSQL_URL = "mysql+pymysql://app_user:SUPER_SECRET_PW_123@staging-tidb.example.com:4000/pharmatrack_staging"


def _write_dummy_ca(tmp_path, content="-----BEGIN CERTIFICATE-----\nDUMMY_CERT_BODY_9f3a\n-----END CERTIFICATE-----\n"):
    ca = tmp_path / "tidb-ca.pem"
    ca.write_text(content, encoding="utf-8")
    return str(ca)


class TestStagingTlsConfig:
    def test_staging_includes_configured_ca_path(self, tmp_path):
        ca_path = _write_dummy_ca(tmp_path)
        args = _resolve_mysql_ssl_connect_args(ca_path)
        assert args["ssl_ca"] == ca_path
        assert args["ssl_verify_cert"] is True
        assert args["ssl_verify_identity"] is True

    def test_staging_reads_ca_from_env_when_not_passed(self, tmp_path, monkeypatch):
        ca_path = _write_dummy_ca(tmp_path)
        monkeypatch.setenv("TIDB_CA_PATH", ca_path)
        # tidb_ca_path=None -> resolver falls back to TIDB_CA_PATH.
        args = _resolve_mysql_ssl_connect_args(None)
        assert args["ssl_ca"] == ca_path

    def test_missing_ca_file_fails_safely(self, tmp_path):
        missing = str(tmp_path / "does-not-exist.pem")
        with pytest.raises(RuntimeError) as exc:
            create_database_engine(
                database_url=MYSQL_URL,
                environment="staging",
                tidb_ca_path=missing,
                verify_connection=False,
            )
        msg = str(exc.value)
        assert "TIDB_CA_PATH" in msg
        # Sanitized: no credentials, no certificate material.
        assert "SUPER_SECRET_PW_123" not in msg
        assert "BEGIN CERTIFICATE" not in msg

    def test_unset_ca_path_fails_safely(self, monkeypatch):
        monkeypatch.delenv("TIDB_CA_PATH", raising=False)
        with pytest.raises(RuntimeError) as exc:
            create_database_engine(
                database_url=MYSQL_URL,
                environment="staging",
                tidb_ca_path=None,
                verify_connection=False,
            )
        assert "TIDB_CA_PATH is not set" in str(exc.value)

    def test_no_insecure_tls_fallback_possible(self, tmp_path):
        ca_path = _write_dummy_ca(tmp_path)
        args = _resolve_mysql_ssl_connect_args(ca_path)
        # ssl_disabled must never be truthy; verification must stay on.
        assert args.get("ssl_disabled") is not True
        assert args.get("ssl_verify_cert") is True
        assert args.get("ssl_verify_identity") is True
        assert args.get("ssl_ca")

    def test_staging_engine_builds_with_valid_ca(self, tmp_path):
        ca_path = _write_dummy_ca(tmp_path)
        # Must not raise; verification args are wired via the resolver.
        engine = create_database_engine(
            database_url=MYSQL_URL,
            environment="staging",
            tidb_ca_path=ca_path,
            verify_connection=False,
        )
        assert engine is not None


class TestSqliteUnchanged:
    def test_sqlite_config_unchanged(self):
        engine = create_database_engine(
            database_url="sqlite:///./local_dev.db",
            environment="staging",  # even in staging, sqlite path is untouched
            tidb_ca_path="/nonexistent/ca.pem",
            verify_connection=False,
        )
        args = engine.dialect.create_connect_args(engine.url)[1]
        assert args.get("check_same_thread") is False
        assert "ssl_ca" not in args
        assert "ssl_disabled" not in args


class TestNoCredentialOrCertLeakInLogs:
    def test_credentials_and_cert_not_in_stdout(self, tmp_path, capsys):
        ca_path = _write_dummy_ca(tmp_path, content="CERT_SECRET_BODY_abc123\n")
        create_database_engine(
            database_url=MYSQL_URL,
            environment="staging",
            tidb_ca_path=ca_path,
            verify_connection=False,
        )
        out = capsys.readouterr()
        combined = out.out + out.err
        assert "SUPER_SECRET_PW_123" not in combined
        assert "CERT_SECRET_BODY_abc123" not in combined

    def test_missing_ca_error_does_not_leak_credentials(self, tmp_path):
        missing = str(tmp_path / "nope.pem")
        with pytest.raises(RuntimeError) as exc:
            create_database_engine(
                database_url=MYSQL_URL,
                environment="staging",
                tidb_ca_path=missing,
                verify_connection=False,
            )
        assert "SUPER_SECRET_PW_123" not in str(exc.value)

    def test_redact_database_url_strips_userinfo(self):
        redacted = _redact_database_url(MYSQL_URL)
        assert "SUPER_SECRET_PW_123" not in redacted
        assert "app_user" not in redacted
        assert "staging-tidb.example.com" in redacted


class TestProductionNotRedirected:
    def test_production_does_not_inject_staging_tls(self, tmp_path):
        ca_path = _write_dummy_ca(tmp_path)
        prod_url = "mysql+pymysql://app_user:PROD_PW_456@prod-tidb.example.com:4000/pharmatrack_db"
        # Production path must NOT call the staging resolver: a missing CA would
        # raise if it did, so use a non-existent path to prove it is skipped.
        engine = create_database_engine(
            database_url=prod_url,
            environment="production",
            tidb_ca_path="/nonexistent/prod-should-not-read.pem",
            verify_connection=False,
        )
        # Production behaviour preserved: URL unchanged, not redirected.
        assert engine.url.username == "app_user"
        assert engine.url.database == "pharmatrack_db"
        assert engine.url.host == "prod-tidb.example.com"

    def test_unset_environment_does_not_inject_staging_tls(self, monkeypatch, tmp_path):
        monkeypatch.delenv("ENVIRONMENT", raising=False)
        # Non-existent CA path: would raise if the staging resolver were used.
        engine = create_database_engine(
            database_url=MYSQL_URL,
            environment=None,
            tidb_ca_path="/nonexistent/ignored.pem",
            verify_connection=False,
        )
        assert engine.url.host == "staging-tidb.example.com"

    def test_is_staging_detection(self, monkeypatch):
        monkeypatch.delenv("ENVIRONMENT", raising=False)
        assert _is_staging("staging") is True
        assert _is_staging("Staging") is True
        assert _is_staging("production") is False
        assert _is_staging("") is False
        assert _is_staging(None) is False