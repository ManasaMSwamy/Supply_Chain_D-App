"""
Stage 7: MySQL/TiDB compatibility checks for the DB-backed nonce/idempotency
layer.

These tests do NOT run a MySQL server (none is available locally). They verify:
- the schema compiles for the MySQL dialect and declares the required UNIQUE
  constraints;
- concurrent allocation across independent sessions/connections yields unique
  nonces (no duplicate `(address, nonce)`);
- idempotency and pending recovery behave correctly across separate sessions.

They are supplementary evidence only; live multi-instance MySQL behaviour is
NOT proven by SQLite and must be validated in a staging MySQL/TiDB environment.
"""

import os
import tempfile
import uuid

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

from sqlalchemy import UniqueConstraint, create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.schema import CreateTable
from sqlalchemy.dialects import mysql

from backend.database.database import Base
import backend.models  # noqa: F401
from backend.models import ChainNonceAllocation, ChainSendIdempotency
from backend.services import chain_tx
from backend.blockchain.networks import NONCE_CONFIRMED, NONCE_SENT


def _mysql_ddl(model):
    return str(CreateTable(model.__table__).compile(dialect=mysql.dialect())).upper()


def test_mysql_ddl_compiles_with_unique_constraints():
    nonce_ddl = _mysql_ddl(ChainNonceAllocation)
    idem_ddl = _mysql_ddl(ChainSendIdempotency)
    assert "CHAIN_NONCE_ALLOCATION" in nonce_ddl
    assert "CHAIN_SEND_IDEMPOTENCY" in idem_ddl
    assert "UNIQUE" in nonce_ddl
    assert "UQ_CHAIN_NONCE_ADDRESS_NONCE" in nonce_ddl


def test_unique_address_nonce_constraint_present():
    uniques = [
        c
        for c in ChainNonceAllocation.__table__.constraints
        if isinstance(c, UniqueConstraint)
    ]
    assert any(set(c.columns.keys()) == {"address", "nonce"} for c in uniques)


def _file_engine():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    engine = create_engine(f"sqlite:///{path}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    return engine, path


def test_concurrent_allocation_unique_across_sessions():
    import threading

    engine, path = _file_engine()
    Session = sessionmaker(bind=engine)
    results = []
    errors = []
    lock = threading.Lock()

    def worker():
        s = Session()
        try:
            nonce, _row = chain_tx.allocate_nonce(s, "0xabc", f"idem-{uuid.uuid4()}")
            with lock:
                results.append(nonce)
        except Exception as exc:  # noqa: BLE001
            with lock:
                errors.append(exc)
        finally:
            s.close()

    threads = [threading.Thread(target=worker) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert not errors, errors
    assert len(results) == 8
    assert len(set(results)) == 8
    try:
        os.remove(path)
    except OSError:
        pass


def test_idempotency_across_sessions():
    engine, path = _file_engine()
    Session = sessionmaker(bind=engine)
    key = "registerMedicine:MED-1"
    req_hash = "hash-1"

    s1 = Session()
    fresh = chain_tx.begin_idempotent(s1, key, req_hash)
    assert fresh is None  # fresh reservation -> caller may proceed
    chain_tx.finish_idempotent(s1, key, "CONFIRMED", "0xtx", {"status": 1})
    s1.close()

    s2 = Session()
    existing = chain_tx.begin_idempotent(s2, key, req_hash)
    assert existing is not None
    assert existing.status == "CONFIRMED"
    assert existing.tx_hash == "0xtx"
    s2.close()

    try:
        os.remove(path)
    except OSError:
        pass


def test_pending_recovery_across_sessions():
    engine, path = _file_engine()
    Session = sessionmaker(bind=engine)

    s1 = Session()
    _nonce, row = chain_tx.allocate_nonce(s1, "0xdef", "idem-recover")
    row.status = NONCE_SENT
    row.tx_hash = "0xabc"
    s1.commit()
    row_id = row.id
    s1.close()

    class _Eth:
        block_number = 10

        def get_transaction_receipt(self, tx_hash):
            return {"status": 1, "blockNumber": 10, "blockHash": b"\x00"}

    class _W3:
        eth = _Eth()

        def to_hex(self, v):
            return v if isinstance(v, str) else "0x" + bytes(v).hex()

    s2 = Session()
    summary = chain_tx.recover_pending(s2, _W3())
    assert summary["confirmed"] == 1
    row2 = s2.query(ChainNonceAllocation).filter(ChainNonceAllocation.id == row_id).first()
    assert row2.status == NONCE_CONFIRMED
    s2.close()

    try:
        os.remove(path)
    except OSError:
        pass


def test_failed_before_broadcast_nonce_not_reused():
    engine, path = _file_engine()
    Session = sessionmaker(bind=engine)
    s = Session()
    n1, row1 = chain_tx.allocate_nonce(s, "0xaaa", "idem-fail-1")
    row1.status = "FAILED"
    row1.tx_hash = None
    s.commit()
    n2, _row2 = chain_tx.allocate_nonce(s, "0xaaa", "idem-fail-2")
    assert n2 != n1
    s.close()
    try:
        os.remove(path)
    except OSError:
        pass