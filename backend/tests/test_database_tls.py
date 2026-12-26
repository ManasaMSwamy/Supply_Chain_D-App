import os
from pathlib import Path

import pytest

from backend.database.database import _resolve_mysql_ssl_connect_args


def test_relative_ca_path_resolves_to_project_root(tmp_path, monkeypatch):
    project_root = Path(__file__).resolve().parents[2]
    (project_root / "backend" / "certs").mkdir(parents=True, exist_ok=True)
    ca_file = project_root / "backend" / "certs" / "ca.pem"
    if not ca_file.exists():
        ca_file.write_text("dummy")
    result = _resolve_mysql_ssl_connect_args("backend/certs/ca.pem")
    assert Path(result["ssl_ca"]).is_absolute()
    assert result["ssl_ca"] == str((project_root / "backend" / "certs" / "ca.pem").resolve())
    assert result["ssl_verify_cert"] is True
    assert result["ssl_verify_identity"] is True


def test_absolute_ca_path_preserved(tmp_path):
    ca_file = tmp_path / "ca.pem"
    ca_file.write_text("dummy")
    result = _resolve_mysql_ssl_connect_args(str(ca_file))
    assert result["ssl_ca"] == str(ca_file)
    assert result["ssl_verify_cert"] is True
    assert result["ssl_verify_identity"] is True


def test_missing_ca_raises():
    with pytest.raises(RuntimeError):
        _resolve_mysql_ssl_connect_args("backend/certs/does-not-exist.pem")
