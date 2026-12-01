"""
Stage 4 tests: read-only historical batch reconciliation.

Proves the reconciliation service and endpoints never mutate batch records:
snapshots of every batch field are identical before and after, and no
historical batch is registered / no transaction is sent.

Isolated SQLite + fakes only. No network, no production DB, no migrations.
"""

import datetime
import os
import uuid

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database.database import Base, get_db
import backend.models  # noqa: F401
from backend.models import Batch, Medicine, User
from backend.auth.dependencies import get_current_user
from backend.main import app
from backend.services.reconciliation_service import (
    ABSENT,
    MISMATCH,
    PRESENT,
    reconcile_all,
    summarize,
)

SEPOLIA_CHAIN_ID = 11155111


# ---------------------------------------------------------------------------
# Fakes
# ---------------------------------------------------------------------------
class _Call:
    def __init__(self, fn):
        self.fn = fn

    def call(self):
        return self.fn()


class FakeFunctions:
    def __init__(self, mapping):
        self.mapping = mapping

    def getBatch(self, batch_id):
        if batch_id not in self.mapping:
            raise RuntimeError("Batch does not exist")
        return _Call(lambda: self.mapping[batch_id])

    def verifyBatch(self, batch_id):
        return _Call(lambda: True)


class FakeContract:
    def __init__(self, mapping, address="0xSepoliaContract"):
        self.address = address
        self.functions = FakeFunctions(mapping)


class FakeEth:
    chain_id = SEPOLIA_CHAIN_ID


class FakeW3:
    def __init__(self):
        self.eth = FakeEth()


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------
def _seed(db):
    med = Medicine(
        id=str(uuid.uuid4()),
        name="Med",
        code="MED-1",
        description="d",
        min_temp=2.0,
        max_temp=8.0,
        min_humidity=30.0,
        max_humidity=70.0,
        approval_status="Approved",
    )
    user = User(
        id=str(uuid.uuid4()),
        username="mfr",
        email="mfr@x.com",
        hashed_password="x",
        role="Manufacturer",
        approval_status="Approved",
    )
    db.add_all([med, user])
    db.commit()

    def mk(batch_number, ipfs, tx_hash, status="SUCCESS"):
        b = Batch(
            id=str(uuid.uuid4()),
            batch_number=batch_number,
            medicine_id=med.id,
            manufacturer_id=user.id,
            current_owner_id=user.id,
            quantity=100,
            manufacture_date=datetime.datetime.utcnow(),
            expiry_date=datetime.datetime.utcnow(),
            status="Created",
            qr_code_hash="QR-" + batch_number,
            ipfs_hash=ipfs,
            blockchain_tx_hash=tx_hash,
            blockchain_registration_status=status,
        )
        db.add(b)
        db.commit()
        return b

    present = mk("B-PRESENT", "QmPresent", "0xlegacy1")
    mismatch = mk("B-MISMATCH", "QmDb", "0xlegacy2")
    absent = mk("B-ABSENT", "QmAbsent", "0xlegacy3")
    return present, mismatch, absent


def _snapshot(db):
    db.expire_all()
    rows = db.query(Batch).order_by(Batch.batch_number).all()
    return [
        (
            b.id,
            b.batch_number,
            b.ipfs_hash,
            b.blockchain_tx_hash,
            b.blockchain_registration_status,
            b.quantity,
            b.status,
            b.qr_code_hash,
        )
        for b in rows
    ]


@pytest.fixture()
def db():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()


def _mapping(present, mismatch, absent):
    return {
        present.id: (present.id, present.batch_number, "MED-1", 100, present.qr_code_hash, "0xOwner", present.ipfs_hash, True),
        mismatch.id: (mismatch.id, mismatch.batch_number, "MED-1", 100, mismatch.qr_code_hash, "0xOwner", "QmDifferent", True),
        # absent.id intentionally missing
    }


# ---------------------------------------------------------------------------
# Service tests
# ---------------------------------------------------------------------------
def test_categories(db):
    present, mismatch, absent = _seed(db)
    contract = FakeContract(_mapping(present, mismatch, absent))
    rows = {r["batch_number"]: r for r in reconcile_all(db, contract)}

    assert rows["B-PRESENT"]["category"] == PRESENT
    assert rows["B-MISMATCH"]["category"] == MISMATCH
    assert "ipfs_hash" in rows["B-MISMATCH"]["mismatched_fields"]
    assert rows["B-ABSENT"]["category"] == ABSENT
    assert rows["B-ABSENT"]["sepolia_presence"] == ABSENT


def test_legacy_vs_sepolia_tx_distinguished(db):
    present, mismatch, absent = _seed(db)
    contract = FakeContract(_mapping(present, mismatch, absent))
    row = next(r for r in reconcile_all(db, contract) if r["batch_number"] == "B-PRESENT")
    assert row["legacy_tx_hash"] == "0xlegacy1"
    assert row["legacy_tx_source"] == "legacy-ganache"
    assert row["sepolia_tx_hash"] is None
    assert row["ipfs_cid"] == "QmPresent"
    assert row["registration_status"] == "SUCCESS"


def test_service_is_read_only(db):
    present, mismatch, absent = _seed(db)
    before = _snapshot(db)
    contract = FakeContract(_mapping(present, mismatch, absent))
    reconcile_all(db, contract)
    after = _snapshot(db)
    assert before == after
    assert len(after) == 3


def test_summarize(db):
    present, mismatch, absent = _seed(db)
    contract = FakeContract(_mapping(present, mismatch, absent))
    summary = summarize(reconcile_all(db, contract))
    assert summary["total"] == 3
    assert summary[PRESENT] == 1
    assert summary[MISMATCH] == 1
    assert summary[ABSENT] == 1


# ---------------------------------------------------------------------------
# Endpoint tests (read-only)
# ---------------------------------------------------------------------------
def _client(db, admin):
    def _override_db():
        yield db

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_current_user] = lambda: admin
    return TestClient(app)


def test_endpoint_is_read_only(db, monkeypatch):
    present, mismatch, absent = _seed(db)
    admin = User(id="admin", username="admin", email="a@x.com", hashed_password="x", role="Admin")
    contract = FakeContract(_mapping(present, mismatch, absent))

    monkeypatch.setattr(
        "backend.blockchain.blockchain.connect_to_blockchain", lambda: FakeW3()
    )
    monkeypatch.setattr(
        "backend.blockchain.blockchain.load_deployed_contract",
        lambda w3, allow_mock=False: contract,
    )

    before = _snapshot(db)
    client = _client(db, admin)
    try:
        res = client.get("/api/blockchain/reconciliation")
        assert res.status_code == 200
        body = res.json()
        assert body["read_only"] is True
        assert body["chain_id"] == SEPOLIA_CHAIN_ID
        assert body["summary"]["total"] == 3
        assert len(body["records"]) == 3
    finally:
        app.dependency_overrides.clear()

    after = _snapshot(db)
    assert before == after  # endpoint performed no writes


def test_download_report_csv(db, monkeypatch):
    present, mismatch, absent = _seed(db)
    admin = User(id="admin", username="admin", email="a@x.com", hashed_password="x", role="Admin")
    contract = FakeContract(_mapping(present, mismatch, absent))

    monkeypatch.setattr(
        "backend.blockchain.blockchain.connect_to_blockchain", lambda: FakeW3()
    )
    monkeypatch.setattr(
        "backend.blockchain.blockchain.load_deployed_contract",
        lambda w3, allow_mock=False: contract,
    )

    before = _snapshot(db)
    client = _client(db, admin)
    try:
        res = client.get("/api/blockchain/reconciliation/download?format=csv")
        assert res.status_code == 200
        assert "text/csv" in res.headers["content-type"]
        assert "attachment" in res.headers["content-disposition"]
        assert "B-PRESENT" in res.text
        assert "legacy-ganache" in res.text
    finally:
        app.dependency_overrides.clear()

    assert before == _snapshot(db)