"""
Stage 1 tests: Sepolia connector, chain-id validation, contract bytecode
validation, DB-backed nonce allocation (incl. concurrency), idempotency,
pending recovery, receipt/confirmation handling, bounded retry, RPC failure,
and secure (redacted) logging.

Isolated SQLite only. No network, no production DB, no migrations applied.
"""

import os
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path

# Ensure a SQLite DATABASE_URL is used before any backend import so that no
# production MySQL connection is ever attempted during tests.
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.database.database import Base
import backend.models  # noqa: F401  (register all tables)
from backend.models.chain_send import ChainNonceAllocation, ChainSendIdempotency
from backend.blockchain.networks import (
    SEPOLIA_CHAIN_ID,
    redact_rpc_url,
    is_production_mode,
)
from backend.blockchain import blockchain as bc
from backend.blockchain.contract import assert_contract_has_code
from backend.services import chain_tx
from backend.services.chain_tx import (
    allocate_nonce,
    begin_idempotent,
    recover_pending,
    send_transaction,
    wait_for_receipt,
    IdempotencyConflict,
    BroadcastError,
)


# ---------------------------------------------------------------------------
# Fakes
# ---------------------------------------------------------------------------
class FakeEth:
    def __init__(self, chain_id=SEPOLIA_CHAIN_ID, receipts=None, send_results=None,
                 block_number=100):
        self.chain_id = chain_id
        self._receipts = receipts or {}
        self._send_results = list(send_results) if send_results is not None else ["0xtx"]
        self.block_number = block_number
        self.send_calls = 0

    def get_transaction_receipt(self, tx_hash):
        return self._receipts.get(tx_hash)

    def send_raw_transaction(self, raw):
        self.send_calls += 1
        item = self._send_results.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


class FakeW3:
    def __init__(self, eth: FakeEth):
        self.eth = eth
        self.is_connected_flag = True

    def is_connected(self):
        return self.is_connected_flag

    def to_hex(self, value):
        if isinstance(value, str):
            return value
        return "0x" + bytes(value).hex()

    @staticmethod
    def to_checksum_address(value):
        return value


class FakeWeb3Factory:
    """Stand-in for the Web3 class: callable + HTTPProvider, returns a fake."""

    def __init__(self, fake: FakeW3):
        self._fake = fake

    def __call__(self, *args, **kwargs):
        return self._fake

    @staticmethod
    def HTTPProvider(url):
        return ("httpprovider", url)


class FakeSigner:
    def __init__(self, address="0x00000000000000000000000000000000000000AA"):
        self.address = address

    def sign(self, tx):
        return type("S", (), {"raw_transaction": b"\x01\x02"})()

    @staticmethod
    def raw_from_signed(signed):
        return signed.raw_transaction


def _mk_w3(receipts=None, send_results=None, chain_id=SEPOLIA_CHAIN_ID, block_number=100):
    return FakeW3(FakeEth(chain_id=chain_id, receipts=receipts, send_results=send_results,
                          block_number=block_number))


def _tx_factory(nonce, chain_id):
    return {"from": "0xabc", "nonce": nonce, "chainId": chain_id, "data": "0x", "to": "0xdef"}


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------
@pytest.fixture()
def session():
    eng = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=eng)
    Session = sessionmaker(bind=eng)
    s = Session()
    yield s
    s.close()


@pytest.fixture()
def file_session():
    """File-backed SQLite for the concurrency test (separate sessions/threads)."""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp.close()
    eng = create_engine(
        f"sqlite:///{tmp.name}",
        connect_args={"check_same_thread": False, "timeout": 30},
    )
    Base.metadata.create_all(bind=eng)
    Session = sessionmaker(bind=eng)
    yield Session
    eng.dispose()
    try:
        os.unlink(tmp.name)
    except OSError:
        pass


# ---------------------------------------------------------------------------
# Network / chain-id validation
# ---------------------------------------------------------------------------
def test_sepolia_chain_id_ok(monkeypatch):
    monkeypatch.setenv("BLOCKCHAIN_RPC_URL", "https://sepolia.example/key")
    fake = _mk_w3(chain_id=SEPOLIA_CHAIN_ID)
    monkeypatch.setattr(bc, "Web3", FakeWeb3Factory(fake))
    w3 = bc.connect_to_sepolia()
    assert w3.eth.chain_id == SEPOLIA_CHAIN_ID


def test_sepolia_wrong_chain_id_rejected(monkeypatch):
    monkeypatch.setenv("BLOCKCHAIN_RPC_URL", "https://sepolia.example/key")
    fake = _mk_w3(chain_id=1)
    monkeypatch.setattr(bc, "Web3", FakeWeb3Factory(fake))
    with pytest.raises(ValueError, match="chain ID mismatch"):
        bc.connect_to_sepolia()


def test_sepolia_missing_rpc_in_production(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.delenv("BLOCKCHAIN_RPC_URL", raising=False)
    with pytest.raises(RuntimeError, match="BLOCKCHAIN_RPC_URL"):
        bc.connect_to_sepolia()


def test_sepolia_rpc_unreachable(monkeypatch):
    monkeypatch.setenv("BLOCKCHAIN_RPC_URL", "https://sepolia.example/key")
    fake = _mk_w3()
    fake.is_connected_flag = False
    monkeypatch.setattr(bc, "Web3", FakeWeb3Factory(fake))
    with pytest.raises(ConnectionError):
        bc.connect_to_sepolia()


# ---------------------------------------------------------------------------
# Contract bytecode validation
# ---------------------------------------------------------------------------
def test_contract_bytecode_present():
    w3 = _mk_w3()
    w3.eth.get_code = lambda addr: b"0x6080"
    assert assert_contract_has_code(w3, "0xABCDEFabcdefABCDEFabcdefABCDEFabcdefABCD") == b"0x6080"


def test_contract_bytecode_missing_raises():
    w3 = _mk_w3()
    w3.eth.get_code = lambda addr: b""
    with pytest.raises(RuntimeError, match="No contract bytecode"):
        assert_contract_has_code(w3, "0xABCDEFabcdefABCDEFabcdefABCDEFabcdefABCD")


# ---------------------------------------------------------------------------
# Nonce allocation
# ---------------------------------------------------------------------------
def test_nonce_allocation_sequential(session):
    n0, _ = allocate_nonce(session, "0xAbC", "k0")
    n1, _ = allocate_nonce(session, "0xAbC", "k1")
    n2, _ = allocate_nonce(session, "0xAbC", "k2")
    assert (n0, n1, n2) == (0, 1, 2)


def test_nonce_allocation_does_not_reuse_unresolved(session):
    # PENDING and SENT rows must be treated as consumed.
    session.add(ChainNonceAllocation(address="0xabc", nonce=0, status="PENDING", idempotency_key="a"))
    session.add(ChainNonceAllocation(address="0xabc", nonce=1, status="SENT", idempotency_key="b", tx_hash="0xt"))
    session.commit()
    n, _ = allocate_nonce(session, "0xABC", "c")
    assert n == 2


def test_concurrent_nonce_allocation_unique(file_session):
    results = []
    lock = threading.Lock()

    def worker():
        s = file_session()
        try:
            n, _ = allocate_nonce(s, "0xCONC", idempotency_key=f"k-{uuid.uuid4().hex}")
            with lock:
                results.append(n)
        finally:
            s.close()

    threads = [threading.Thread(target=worker) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert len(results) == 8
    assert len(set(results)) == 8  # all distinct, no reuse


# ---------------------------------------------------------------------------
# Idempotency
# ---------------------------------------------------------------------------
def test_idempotency_replay_returns_existing(session):
    assert begin_idempotent(session, "key1", "hash1") is None
    chain_tx.finish_idempotent(session, "key1", "CONFIRMED", "0xtx", {"nonce": 0})
    existing = begin_idempotent(session, "key1", "hash1")
    assert existing is not None and existing.status == "CONFIRMED"


def test_idempotency_in_progress_conflict(session):
    begin_idempotent(session, "key2", "hash2")
    with pytest.raises(IdempotencyConflict, match="in progress"):
        begin_idempotent(session, "key2", "hash2")


def test_idempotency_payload_mismatch_conflict(session):
    begin_idempotent(session, "key3", "hashA")
    chain_tx.finish_idempotent(session, "key3", "CONFIRMED", "0xtx")
    with pytest.raises(IdempotencyConflict, match="different payload"):
        begin_idempotent(session, "key3", "hashB")


# ---------------------------------------------------------------------------
# Pending recovery
# ---------------------------------------------------------------------------
def test_recover_pending_never_broadcast_fails(session):
    import datetime
    old = datetime.datetime.utcnow() - datetime.timedelta(seconds=999)
    row = ChainNonceAllocation(address="0xabc", nonce=5, status="PENDING",
                               idempotency_key="p1", created_at=old, updated_at=old)
    session.add(row)
    session.commit()
    summary = recover_pending(session, _mk_w3(), timeout_seconds=10)
    assert summary["failed"] == 1
    assert row.status == "FAILED"


def test_recover_pending_mined_confirms(session):
    w3 = _mk_w3(receipts={"0xtx": {"status": 1, "blockNumber": 3, "blockHash": "0xb"}})
    row = ChainNonceAllocation(address="0xabc", nonce=6, status="SENT",
                               idempotency_key="p2", tx_hash="0xtx")
    session.add(row)
    session.commit()
    summary = recover_pending(session, w3, timeout_seconds=10)
    assert summary["confirmed"] == 1
    assert row.status == "CONFIRMED"


def test_recover_pending_onchain_failed(session):
    w3 = _mk_w3(receipts={"0xtx": {"status": 0, "blockNumber": 3, "blockHash": "0xb"}})
    row = ChainNonceAllocation(address="0xabc", nonce=7, status="SENT",
                               idempotency_key="p3", tx_hash="0xtx")
    session.add(row)
    session.commit()
    recover_pending(session, w3, timeout_seconds=10)
    assert row.status == "FAILED"


def test_recover_pending_unresolved_stays_sent(session):
    w3 = _mk_w3(receipts={})  # not found
    row = ChainNonceAllocation(address="0xabc", nonce=8, status="SENT",
                               idempotency_key="p4", tx_hash="0xunknown")
    session.add(row)
    session.commit()
    recover_pending(session, w3, timeout_seconds=10)
    assert row.status == "SENT"  # nonce stays consumed


# ---------------------------------------------------------------------------
# Receipt / confirmation
# ---------------------------------------------------------------------------
def test_wait_for_receipt_success():
    w3 = _mk_w3(receipts={"0xtx": {"status": 1, "blockNumber": 10, "blockHash": "0xb"}},
                block_number=100)
    r = wait_for_receipt(w3, "0xtx", timeout_seconds=2, confirmations=1, poll_interval=0.01)
    assert r["ok"] is True and r["status"] == 1


def test_wait_for_receipt_status_zero():
    w3 = _mk_w3(receipts={"0xtx": {"status": 0, "blockNumber": 10, "blockHash": "0xb"}})
    r = wait_for_receipt(w3, "0xtx", timeout_seconds=2, confirmations=1, poll_interval=0.01)
    assert r["ok"] is False


def test_wait_for_receipt_timeout():
    w3 = _mk_w3(receipts={})
    with pytest.raises(TimeoutError):
        wait_for_receipt(w3, "0xtx", timeout_seconds=0.2, poll_interval=0.05)


# ---------------------------------------------------------------------------
# send_transaction orchestration
# ---------------------------------------------------------------------------
def test_send_transaction_success(session):
    w3 = _mk_w3(receipts={"0xtx": {"status": 1, "blockNumber": 10, "blockHash": "0xb"}},
                send_results=["0xtx"])
    res = send_transaction(session, w3, FakeSigner(), _tx_factory, "send-1",
                           timeout_seconds=2, confirmations=1)
    assert res.status == "CONFIRMED" and res.nonce == 0 and res.tx_hash == "0xtx"
    row = session.query(ChainSendIdempotency).filter_by(idempotency_key="send-1").first()
    assert row.status == "CONFIRMED"


def test_send_transaction_receipt_failed(session):
    w3 = _mk_w3(receipts={"0xtx": {"status": 0, "blockNumber": 10, "blockHash": "0xb"}},
                send_results=["0xtx"])
    res = send_transaction(session, w3, FakeSigner(), _tx_factory, "send-2",
                           timeout_seconds=2, confirmations=1)
    assert res.status == "FAILED"


def test_send_transaction_idempotent_replay(session):
    w3 = _mk_w3(receipts={"0xtx": {"status": 1, "blockNumber": 10, "blockHash": "0xb"}},
                send_results=["0xtx"])
    r1 = send_transaction(session, w3, FakeSigner(), _tx_factory, "send-3",
                          timeout_seconds=2, confirmations=1)
    r2 = send_transaction(session, w3, FakeSigner(), _tx_factory, "send-3",
                          timeout_seconds=2, confirmations=1)
    assert r1.status == "CONFIRMED"
    assert r2.already_broadcast is True
    assert w3.eth.send_calls == 1  # only one broadcast


def test_send_transaction_retries_transient_failure(session):
    # First broadcast attempt raises; second succeeds. No duplicate broadcast.
    w3 = _mk_w3(receipts={"0xtx": {"status": 1, "blockNumber": 10, "blockHash": "0xb"}},
                send_results=[RuntimeError("transient rpc"), "0xtx"])
    res = send_transaction(session, w3, FakeSigner(), _tx_factory, "send-4",
                           timeout_seconds=2, confirmations=1, max_retries=3)
    assert res.status == "CONFIRMED"
    assert w3.eth.send_calls == 2


def test_send_transaction_no_resend_after_broadcast_timeout(session):
    # Broadcast succeeds but receipt never arrives: must NOT resend.
    w3 = _mk_w3(receipts={}, send_results=["0xtx"])
    res = send_transaction(session, w3, FakeSigner(), _tx_factory, "send-5",
                           timeout_seconds=0.2, confirmations=1, max_retries=3)
    assert res.status == "FAILED"
    assert w3.eth.send_calls == 1  # never re-sent


# ---------------------------------------------------------------------------
# Secure logging
# ---------------------------------------------------------------------------
def test_redact_rpc_url_hides_credentials():
    assert "key" not in redact_rpc_url("https://user:pass@host.example/v1/SECRETKEY")
    assert "SECRETKEY" not in redact_rpc_url("https://host.example/SECRETKEY")
    assert "host.example" in redact_rpc_url("https://host.example/SECRETKEY")


def test_production_mode_toggle(monkeypatch):
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    monkeypatch.delenv("BLOCKCHAIN_PRODUCTION_MODE", raising=False)
    assert is_production_mode() is False
    monkeypatch.setenv("BLOCKCHAIN_PRODUCTION_MODE", "true")
    assert is_production_mode() is True