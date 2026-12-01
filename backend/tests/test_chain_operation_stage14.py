"""
Stage 14 tests: client-broadcast (Model B) operation lifecycle, backend receipt
verification, idempotency, and database synchronization.

Covers: ABI/arg validation, role enforcement, wrong chain/sender, reverted and
pending receipts, duplicate tx hash, idempotent retry, sync-failure recovery, and
concurrent/duplicate synchronization.

Isolated SQLite only. No network, no production DB, no migrations applied.
"""

import os
import uuid

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database.database import Base, get_db
import backend.models  # noqa: F401  (register all tables)
from backend.models import Batch, BlockchainTransaction, Medicine, User
from backend.auth.dependencies import get_current_user
from backend.main import app
from backend.blockchain.networks import (
    OP_CONFIRMED,
    OP_CREATED,
    OP_FAILED,
    SEPOLIA_CHAIN_ID,
)
from backend.services import chain_operation_service as svc

from web3 import Web3

SENDER = "0x1111111111111111111111111111111111111111"
CONTRACT = "0x2222222222222222222222222222222222222222"
OTHER = "0x3333333333333333333333333333333333333333"


def _checksum(a: str) -> str:
    return Web3.to_checksum_address(a)


def _selector(sig: str) -> bytes:
    return Web3.keccak(text=sig)[:4]


def _encode(sig: str, args) -> bytes:
    from eth_abi import encode

    types = [t.strip() for t in sig[sig.index("(") + 1 : sig.rindex(")")].split(",")]
    return _selector(sig) + encode(types, args)


class _FakeEth:
    def __init__(self, chain_id, tx, receipt):
        self._chain_id = chain_id
        self._tx = tx
        self._receipt = receipt

    @property
    def chain_id(self):
        return self._chain_id

    def get_transaction(self, h):
        return self._tx

    def get_transaction_receipt(self, h):
        return self._receipt


class _FakeW3:
    def __init__(self, chain_id, tx, receipt):
        self.eth = _FakeEth(chain_id, tx, receipt)

    def to_checksum_address(self, a):
        return Web3.to_checksum_address(a)


class _FakeContract:
    def __init__(self, address):
        self.address = address


def _tx(method_sig, args, to=CONTRACT, sender=SENDER):
    return {"to": _checksum(to), "from": _checksum(sender), "input": _encode(method_sig, list(args))}


def _w3_for(method_sig, args, *, chain_id=SEPOLIA_CHAIN_ID, sender=SENDER, to=CONTRACT, status=1, receipt=True):
    tx = _tx(method_sig, args, to=to, sender=sender)
    rc = {"status": status, "blockNumber": 10} if receipt else None
    return _FakeW3(chain_id, tx, rc), _FakeContract(_checksum(CONTRACT))


@pytest.fixture()
def env():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    db = Session()

    owner = User(
        id=str(uuid.uuid4()),
        username="mfr",
        email="mfr@example.com",
        hashed_password="x",
        role="Manufacturer",
        approval_status="Approved",
        blockchain_address=SENDER,
        blockchain_address_verified_at=__import__("datetime").datetime.utcnow(),
    )
    other = User(
        id=str(uuid.uuid4()),
        username="pharm",
        email="pharm@example.com",
        hashed_password="x",
        role="Pharmacy",
        approval_status="Approved",
    )
    db.add_all([owner, other])
    db.commit()

    state = {"user": owner}

    def _override_db():
        yield db

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_current_user] = lambda: state["user"]
    client = TestClient(app)

    yield {"client": client, "db": db, "owner": owner, "other": other, "state": state}

    app.dependency_overrides.clear()
    db.close()


STORE_SIG = svc.METHOD_SIGNATURES["storeBatch"]
STORE_ARGS = ["B1", "BN1", "M1", 100, "QR1", "IPFS1"]


def _make_op(db, user, method="storeBatch", args=None):
    return svc.create_operation(db, user, method, args if args is not None else STORE_ARGS)


# --------------------------- validation / roles ---------------------------
def test_create_operation_success(env):
    op = _make_op(env["db"], env["owner"])
    assert op.status == OP_CREATED
    assert op.method_signature == STORE_SIG


def test_create_operation_non_manufacturer_rejected(env):
    with pytest.raises(svc.OperationError):
        _make_op(env["db"], env["other"])


def test_create_operation_invalid_method(env):
    with pytest.raises(svc.ValidationError):
        _make_op(env["db"], env["owner"], method="deleteEverything")


def test_create_operation_invalid_args(env):
    with pytest.raises(svc.ValidationError):
        _make_op(env["db"], env["owner"], args=["B1", "BN1", "M1", "not-int", "QR", "IPFS"])


def test_transfer_ownership_invalid_address(env):
    with pytest.raises(svc.ValidationError):
        _make_op(env["db"], env["owner"], method="transferOwnership", args=["B1", "0xnope"])


# --------------------------- successful verify + sync ---------------------------
def test_submit_success_confirms_and_records(env):
    db = env["db"]
    op = _make_op(db, env["owner"])
    w3, contract = _w3_for(STORE_SIG, STORE_ARGS)
    result = svc.submit_receipt(db, w3, contract, op, "0xabc")
    assert result["status"] == OP_CONFIRMED
    assert db.query(BlockchainTransaction).filter_by(tx_hash="0xabc").count() == 1


def test_submit_links_existing_batch(env):
    db = env["db"]
    med = Medicine(id=str(uuid.uuid4()), name="Med", code="MED-1", min_temp=2, max_temp=8, min_humidity=0, max_humidity=100)
    db.add(med)
    db.commit()
    batch = Batch(
        id="B1",
        batch_number="BN1",
        medicine_id=med.id,
        manufacturer_id=env["owner"].id,
        current_owner_id=env["owner"].id,
        quantity=100,
        manufacture_date=__import__("datetime").datetime.utcnow(),
        expiry_date=__import__("datetime").datetime.utcnow(),
    )
    db.add(batch)
    db.commit()

    op = _make_op(db, env["owner"])
    w3, contract = _w3_for(STORE_SIG, STORE_ARGS)
    svc.submit_receipt(db, w3, contract, op, "0xabc")
    db.refresh(batch)
    assert batch.blockchain_tx_hash == "0xabc"
    assert batch.blockchain_registration_status == "Confirmed"


# --------------------------- rejection paths ---------------------------
def test_submit_wrong_chain_rejected(env):
    db = env["db"]
    op = _make_op(db, env["owner"])
    w3, contract = _w3_for(STORE_SIG, STORE_ARGS, chain_id=1337)
    with pytest.raises(svc.ReceiptRejected):
        svc.submit_receipt(db, w3, contract, op, "0xabc")
    assert op.status == OP_FAILED


def test_submit_wrong_sender_rejected(env):
    db = env["db"]
    op = _make_op(db, env["owner"])
    w3, contract = _w3_for(STORE_SIG, STORE_ARGS, sender=OTHER)
    with pytest.raises(svc.ReceiptRejected):
        svc.submit_receipt(db, w3, contract, op, "0xabc")
    assert op.status == OP_FAILED


def test_submit_reverted_rejected(env):
    db = env["db"]
    op = _make_op(db, env["owner"])
    w3, contract = _w3_for(STORE_SIG, STORE_ARGS, status=0)
    with pytest.raises(svc.ReceiptRejected):
        svc.submit_receipt(db, w3, contract, op, "0xabc")
    assert op.status == OP_FAILED


def test_submit_pending_rejected(env):
    db = env["db"]
    op = _make_op(db, env["owner"])
    w3, contract = _w3_for(STORE_SIG, STORE_ARGS, receipt=False)
    with pytest.raises(svc.ReceiptRejected):
        svc.submit_receipt(db, w3, contract, op, "0xabc")
    assert op.status == OP_FAILED


def test_submit_wrong_method_args_rejected(env):
    db = env["db"]
    op = _make_op(db, env["owner"])
    # Sign calldata for different args than the operation expects.
    w3, contract = _w3_for(STORE_SIG, ["B1", "BN1", "M1", 100, "QR1", "DIFFERENT"])
    with pytest.raises(svc.ReceiptRejected):
        svc.submit_receipt(db, w3, contract, op, "0xabc")


# --------------------------- idempotency ---------------------------
def test_duplicate_tx_hash_is_idempotent(env):
    db = env["db"]
    op = _make_op(db, env["owner"])
    w3, contract = _w3_for(STORE_SIG, STORE_ARGS)
    svc.submit_receipt(db, w3, contract, op, "0xabc")
    # Re-submit the same hash: no duplicate record, still CONFIRMED.
    result = svc.submit_receipt(db, w3, contract, op, "0xabc")
    assert result["status"] == OP_CONFIRMED
    assert db.query(BlockchainTransaction).filter_by(tx_hash="0xabc").count() == 1


def test_idempotent_retry_after_confirmed(env):
    db = env["db"]
    op = _make_op(db, env["owner"])
    w3, contract = _w3_for(STORE_SIG, STORE_ARGS)
    svc.submit_receipt(db, w3, contract, op, "0xabc")
    # Even a bogus w3 must not re-process a CONFIRMED operation.
    result = svc.submit_receipt(db, None, None, op, "0xabc")
    assert result["status"] == OP_CONFIRMED


def test_sync_failure_then_recovery(env):
    db = env["db"]
    op = _make_op(db, env["owner"])
    bad_w3, bad_contract = _w3_for(STORE_SIG, STORE_ARGS, status=0)
    with pytest.raises(svc.ReceiptRejected):
        svc.submit_receipt(db, bad_w3, bad_contract, op, "0xabc")
    assert op.status == OP_FAILED
    # Retry with a valid receipt: recovers to CONFIRMED.
    good_w3, good_contract = _w3_for(STORE_SIG, STORE_ARGS)
    result = svc.submit_receipt(db, good_w3, good_contract, op, "0xabc")
    assert result["status"] == OP_CONFIRMED


def test_concurrent_duplicate_records_single_row(env):
    db = env["db"]
    op = _make_op(db, env["owner"])
    # Simulate another instance already wrote the BlockchainTransaction row.
    db.add(BlockchainTransaction(id=str(uuid.uuid4()), tx_hash="0xabc", from_address=SENDER, to_address=CONTRACT, action="StoreBatch"))
    db.commit()
    w3, contract = _w3_for(STORE_SIG, STORE_ARGS)
    result = svc.submit_receipt(db, w3, contract, op, "0xabc")
    assert result["status"] == OP_CONFIRMED
    assert db.query(BlockchainTransaction).filter_by(tx_hash="0xabc").count() == 1


# --------------------------- router guards ---------------------------
def test_router_create_invalid_method_400(env, monkeypatch):
    monkeypatch.setenv("CONTRACT_ADDRESS", CONTRACT)
    res = env["client"].post("/api/chain/operations", json={"method": "bogus", "args": []})
    assert res.status_code == 400


def test_router_create_requires_wallet_403(env, monkeypatch):
    monkeypatch.setenv("CONTRACT_ADDRESS", CONTRACT)
    env["state"]["user"] = env["other"]  # no blockchain_address
    res = env["client"].post("/api/chain/operations", json={"method": "storeBatch", "args": STORE_ARGS})
    assert res.status_code == 403