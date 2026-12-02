"""
Stage 37 tests: /api/chain/rpc-status read-only diagnostic endpoint.

Covers: success (chain ID 11155111), wrong chain ID rejection, and RPC
connection failure (HTTP 503). All RPC calls are mocked — no network, no
transactions, no deployments.
"""

import os

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database.database import Base, get_db
import backend.models  # noqa: F401  (register all tables)
from backend.models import User
from backend.auth.dependencies import get_current_user
from backend.main import app

SEPOLIA_CHAIN_ID = 11155111


class _FakeEth:
    def __init__(self, chain_id):
        self._chain_id = chain_id

    @property
    def chain_id(self):
        return self._chain_id


class _FakeW3:
    def __init__(self, chain_id):
        self.eth = _FakeEth(chain_id)


@pytest.fixture()
def env():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    db = Session()

    user = User(
        id="00000000-0000-0000-0000-000000000001",
        username="rpc_tester",
        email="rpc@example.com",
        hashed_password="x",
        role="Manufacturer",
        approval_status="Approved",
    )
    db.add(user)
    db.commit()

    def _override_db():
        yield db

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_current_user] = lambda: user
    client = TestClient(app)

    yield {"client": client, "db": db, "user": user}

    app.dependency_overrides.clear()
    db.close()


def _set_rpc_status(monkeypatch, chain_id=None, raise_on_connect=None):
    """Monkeypatch connect_to_sepolia in the route module's namespace."""
    import backend.blockchain.blockchain as bc

    class _FakeConnect:
        def __call__(self, rpc_url=None):
            if raise_on_connect:
                raise raise_on_connect
            return _FakeW3(chain_id if chain_id is not None else SEPOLIA_CHAIN_ID)

    monkeypatch.setattr(bc, "connect_to_sepolia", _FakeConnect())


# --------------------------- success ---------------------------
def test_rpc_status_success(monkeypatch, env):
    _set_rpc_status(monkeypatch, chain_id=SEPOLIA_CHAIN_ID)
    res = env["client"].get("/api/chain/rpc-status")
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["connected"] is True
    assert body["chain_id"] == SEPOLIA_CHAIN_ID
    assert body["network"] == "sepolia"
    # No RPC URL, API key, or credentials leaked.
    assert "rpc" not in body
    assert "url" not in body
    assert "key" not in body


# --------------------------- wrong chain ID ---------------------------
def test_rpc_status_wrong_chain_503(monkeypatch, env):
    _set_rpc_status(monkeypatch, chain_id=1337)  # Ganache, not Sepolia
    res = env["client"].get("/api/chain/rpc-status")
    assert res.status_code == 503, res.text
    body = res.json()
    assert body["detail"] == "Blockchain RPC is unavailable."


# --------------------------- RPC failure ---------------------------
def test_rpc_status_connection_failure_503(monkeypatch, env):
    _set_rpc_status(monkeypatch, raise_on_connect=ConnectionError("unreachable"))
    res = env["client"].get("/api/chain/rpc-status")
    assert res.status_code == 503, res.text
    body = res.json()
    assert body["detail"] == "Blockchain RPC is unavailable."


# --------------------------- authentication ---------------------------
def test_rpc_status_requires_auth(monkeypatch, env):
    import backend.blockchain.blockchain as bc

    class _FakeConnect:
        def __call__(self, rpc_url=None):
            return _FakeW3(SEPOLIA_CHAIN_ID)

    monkeypatch.setattr(bc, "connect_to_sepolia", _FakeConnect())

    # Remove the current_user override so the request has no authenticated user.
    app.dependency_overrides.pop(get_current_user, None)
    try:
        client = TestClient(app)
        res = client.get("/api/chain/rpc-status")
        assert res.status_code in (401, 403), res.text
    finally:
        app.dependency_overrides[get_current_user] = lambda: env["user"]
