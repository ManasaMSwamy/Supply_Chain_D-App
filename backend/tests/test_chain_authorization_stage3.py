"""
Stage 3 tests: on-chain authorization and routine transaction safety.

Covers the real SupplyChain.sol permissions:
- registerMedicine / storeBatch require an approved manufacturer.
- transferOwnership requires the signer to be the current on-chain owner.
- approveManufacturer / revokeManufacturer are owner-only and never signed by the
  routine backend (offline preparation only).
- Verified wallet ownership is enforced before any write.
- Duplicate medicine/batch sends are prevented via the idempotency ledger.

Isolated SQLite + fakes only. No network, no production DB, no migrations.
"""

import os
import uuid

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database.database import Base
import backend.models  # noqa: F401  (register all tables)
from backend.models import User
from backend.blockchain.authorization import (
    AuthorizationError,
    assert_not_owner_only,
    assert_owner_only,
    ensure_approved_manufacturer,
    ensure_current_owner,
    ensure_verified_wallet,
    idempotency_key,
)
from backend.blockchain.networks import SEPOLIA_CHAIN_ID
from backend.blockchain.signer import get_configured_signer
from backend.services import chain_operations as ops


# ---------------------------------------------------------------------------
# Fakes
# ---------------------------------------------------------------------------
class FakeCall:
    def __init__(self, contract, name, args, default):
        self.contract = contract
        self.name = name
        self.args = args
        self.default = default

    def call(self):
        self.contract.calls.append((self.name, self.args))
        return self.default

    def build_transaction(self, tx):
        self.contract.calls.append((self.name, self.args))
        return {**tx, "to": self.contract.address, "data": "0x"}


class FakeFunctions:
    def __init__(self, contract):
        self.contract = contract

    def approvedManufacturers(self, addr):
        return FakeCall(self.contract, "approvedManufacturers", (addr,), self.contract.approved)

    def getBatch(self, batch_id):
        owner = self.contract.current_owner
        return FakeCall(
            self.contract, "getBatch", (batch_id,),
            (batch_id, "BN", "MED", 1, "QR", owner, "IPFS", True),
        )

    def registerMedicine(self, *args):
        return FakeCall(self.contract, "registerMedicine", args, None)

    def storeBatch(self, *args):
        return FakeCall(self.contract, "storeBatch", args, None)

    def transferOwnership(self, *args):
        return FakeCall(self.contract, "transferOwnership", args, None)

    def approveManufacturer(self, *args):
        return FakeCall(self.contract, "approveManufacturer", args, None)

    def revokeManufacturer(self, *args):
        return FakeCall(self.contract, "revokeManufacturer", args, None)


class FakeContract:
    def __init__(self, approved=True, current_owner=None, address="0xContract"):
        self.address = address
        self.approved = approved
        self.current_owner = current_owner
        self.calls = []
        self.functions = FakeFunctions(self)


class FakeEth:
    def __init__(self, chain_id=SEPOLIA_CHAIN_ID, receipt_status=1):
        self.chain_id = chain_id
        self.gas_price = 1
        self.block_number = 10
        self.receipt_status = receipt_status
        self.send_calls = 0

    def send_raw_transaction(self, raw):
        self.send_calls += 1
        return "0xtx"

    def get_transaction_receipt(self, tx_hash):
        return {"status": self.receipt_status, "blockNumber": 10, "blockHash": b"\x00"}


class FakeW3:
    def __init__(self, eth):
        self.eth = eth

    def to_hex(self, value):
        if isinstance(value, str):
            return value
        return "0x" + bytes(value).hex()

    @staticmethod
    def to_checksum_address(value):
        return value


class FakeSigner:
    def __init__(self, address="0xSigner"):
        self.address = address

    def sign(self, tx):
        return type("Signed", (), {"raw_transaction": b"\x01"})()

    @staticmethod
    def raw_from_signed(signed):
        return signed.raw_transaction


def _w3(status=1):
    return FakeW3(FakeEth(receipt_status=status))


def _verified_user(address="0xSigner"):
    u = User(
        id=str(uuid.uuid4()),
        username=f"u{uuid.uuid4().hex[:8]}",
        email=f"{uuid.uuid4().hex[:8]}@x.com",
        hashed_password="x",
        role="Manufacturer",
        approval_status="Approved",
        blockchain_address=address,
        blockchain_address_verified_at=__import__("datetime").datetime.utcnow(),
    )
    return u


@pytest.fixture()
def session():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    db = Session()
    yield db
    db.close()


# ---------------------------------------------------------------------------
# Authorization guards
# ---------------------------------------------------------------------------
def test_ensure_verified_wallet_requires_proof():
    u = User(id="1", username="a", email="a@x.com", hashed_password="x", role="Manufacturer")
    with pytest.raises(AuthorizationError):
        ensure_verified_wallet(u)
    u.blockchain_address = "0xabc"
    with pytest.raises(AuthorizationError):
        ensure_verified_wallet(u)  # no verified_at
    u.blockchain_address_verified_at = __import__("datetime").datetime.utcnow()
    assert ensure_verified_wallet(u) == "0xabc"


def test_ensure_approved_manufacturer():
    contract = FakeContract(approved=False)
    with pytest.raises(AuthorizationError):
        ensure_approved_manufacturer(contract, "0xSigner")
    contract.approved = True
    ensure_approved_manufacturer(contract, "0xSigner")


def test_ensure_current_owner():
    contract = FakeContract(current_owner="0xOwner")
    ensure_current_owner(contract, "b1", "0xowner")  # case-insensitive
    with pytest.raises(AuthorizationError):
        ensure_current_owner(contract, "b1", "0xIntruder")


def test_owner_only_guards():
    assert_owner_only("approveManufacturer")  # ok
    with pytest.raises(AuthorizationError):
        assert_owner_only("registerMedicine")
    assert_not_owner_only("registerMedicine")  # ok
    with pytest.raises(AuthorizationError):
        assert_not_owner_only("revokeManufacturer")


def test_idempotency_key_format():
    assert idempotency_key("registerMedicine", "MED-1") == "registerMedicine:MED-1"
    assert idempotency_key("transfer", "b1", "0xabc") == "transfer:b1:0xabc"


# ---------------------------------------------------------------------------
# Routine writes
# ---------------------------------------------------------------------------
def test_register_medicine_success(session):
    contract = FakeContract(approved=True)
    signer = FakeSigner()
    user = _verified_user(signer.address)
    result = ops.register_medicine(
        session, _w3(), contract, signer, user, "MED-1", "Med", "Desc"
    )
    assert result.status == "CONFIRMED"
    assert ("registerMedicine", ("MED-1", "Med", "Desc")) in contract.calls


def test_register_medicine_rejects_unverified_user(session):
    contract = FakeContract(approved=True)
    signer = FakeSigner()
    user = _verified_user(signer.address)
    user.blockchain_address_verified_at = None
    with pytest.raises(AuthorizationError):
        ops.register_medicine(session, _w3(), contract, signer, user, "MED-1", "Med", "D")


def test_register_medicine_rejects_unapproved_signer(session):
    contract = FakeContract(approved=False)
    signer = FakeSigner()
    user = _verified_user(signer.address)
    with pytest.raises(AuthorizationError):
        ops.register_medicine(session, _w3(), contract, signer, user, "MED-1", "Med", "D")


def test_register_medicine_duplicate_is_idempotent(session):
    contract = FakeContract(approved=True)
    signer = FakeSigner()
    user = _verified_user(signer.address)
    w3 = _w3()
    first = ops.register_medicine(session, w3, contract, signer, user, "MED-1", "Med", "D")
    second = ops.register_medicine(session, w3, contract, signer, user, "MED-1", "Med", "D")
    assert first.status == "CONFIRMED"
    assert second.status == "CONFIRMED"
    assert second.already_broadcast is True
    assert w3.eth.send_calls == 1  # never broadcast twice


def test_store_batch_success_and_duplicate(session):
    contract = FakeContract(approved=True)
    signer = FakeSigner()
    user = _verified_user(signer.address)
    w3 = _w3()
    r1 = ops.store_batch(
        session, w3, contract, signer, user, "b1", "BN", "MED", 10, "QR", "IPFS"
    )
    r2 = ops.store_batch(
        session, w3, contract, signer, user, "b1", "BN", "MED", 10, "QR", "IPFS"
    )
    assert r1.status == "CONFIRMED"
    assert r2.already_broadcast is True
    assert w3.eth.send_calls == 1


def test_transfer_requires_current_owner(session):
    contract = FakeContract(current_owner="0xOwner")
    signer = FakeSigner(address="0xIntruder")
    user = _verified_user(signer.address)
    with pytest.raises(AuthorizationError):
        ops.transfer_batch(session, _w3(), contract, signer, user, "b1", "0xNew")


def test_transfer_success_by_current_owner(session):
    contract = FakeContract(current_owner="0xOwner")
    signer = FakeSigner(address="0xOwner")
    user = _verified_user(signer.address)
    result = ops.transfer_batch(session, _w3(), contract, signer, user, "b1", "0xNew")
    assert result.status == "CONFIRMED"
    assert ("transferOwnership", ("b1", "0xNew")) in contract.calls


# ---------------------------------------------------------------------------
# Offline owner procedure
# ---------------------------------------------------------------------------
def test_prepare_owner_operation_is_unsigned():
    contract = FakeContract()
    prepared = ops.prepare_owner_operation(
        contract, "approveManufacturer", ["0xMfr"], chain_id=SEPOLIA_CHAIN_ID
    )
    assert prepared["status"] == "AWAITING_OWNER_SIGNATURE"
    assert prepared["method"] == "approveManufacturer"
    tx = prepared["unsigned_transaction"]
    assert "rawTransaction" not in tx and "raw_transaction" not in tx


def test_prepare_owner_operation_rejects_non_owner_method():
    contract = FakeContract()
    with pytest.raises(AuthorizationError):
        ops.prepare_owner_operation(contract, "registerMedicine", ["c", "n", "d"])


def test_confirm_owner_receipt():
    w3 = _w3(status=1)
    res = ops.confirm_owner_receipt(w3, "0xtx")
    assert res["confirmed"] is True
    w3_fail = _w3(status=0)
    assert ops.confirm_owner_receipt(w3_fail, "0xtx")["confirmed"] is False


def test_no_routine_signer_without_key(monkeypatch):
    monkeypatch.delenv("BLOCKCHAIN_ROUTINE_PRIVATE_KEY", raising=False)
    assert get_configured_signer() is None