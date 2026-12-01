"""
Stage 8: MySQL/TiDB staging compatibility validation (disposable local MySQL).

Runs against a DISPOSABLE local MySQL instance only (default
mysql+pymysql://root@127.0.0.1:3310/pharmatrack_stage8). It NEVER connects to the
production TiDB cluster; set STAGE8_MYSQL_URL to override.

Validates, with independent connections / simulated backend instances:
  - schema creation + UNIQUE(address, nonce) and UNIQUE(idempotency_key)
  - concurrent nonce allocation (no duplicates)
  - transaction isolation / rollback
  - idempotency across sessions
  - pending transaction recovery
  - interrupted-transaction recovery after reconnect

Prints [PASS]/[FAIL] per check and a summary. Exit code != 0 on any failure.
"""

import os
import sys
import threading
import uuid

# CRITICAL: never let backend imports touch the production DB.
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.exc import IntegrityError, OperationalError

from backend.database.database import Base
import backend.models  # noqa: F401
from backend.models import ChainNonceAllocation, ChainSendIdempotency
from backend.services import chain_tx
from backend.blockchain.networks import NONCE_SENT, NONCE_CONFIRMED

SERVER_URL = os.getenv("STAGE8_MYSQL_SERVER", "mysql+pymysql://root@127.0.0.1:3310/")
DB_NAME = os.getenv("STAGE8_MYSQL_DB", "pharmatrack_stage8")
DB_URL = os.getenv("STAGE8_MYSQL_URL", f"{SERVER_URL}{DB_NAME}")

RESULTS = []


def record(name, ok, detail=""):
    RESULTS.append((name, ok, detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}")


def _create_database():
    eng = create_engine(SERVER_URL, pool_pre_ping=True)
    with eng.connect() as conn:
        conn.execute(text(f"CREATE DATABASE IF NOT EXISTS `{DB_NAME}`"))
        conn.commit()
    eng.dispose()


def _engine():
    return create_engine(DB_URL, pool_pre_ping=True, pool_size=10, max_overflow=20)


def _constraints_exist(engine):
    insp = __import__("sqlalchemy").inspect(engine)
    uniques = {
        tuple(sorted(c["column_names"]))
        for c in insp.get_unique_constraints("chain_nonce_allocation")
    }
    idem_pk = insp.get_pk_constraint("chain_send_idempotency")
    return uniques, idem_pk


def test_schema_and_constraints(engine):
    insp = __import__("sqlalchemy").inspect(engine)
    uniques, idem_pk = _constraints_exist(engine)
    ok_addr = any(set(u) == {"address", "nonce"} for u in uniques)
    record("schema created", True, f"tables={insp.get_table_names()}")
    record("UNIQUE(address, nonce)", ok_addr, f"uniques={uniques}")
    record("idempotency PK", idem_pk.get("constrained_columns") == ["idempotency_key"], f"pk={idem_pk.get('constrained_columns')}")


def test_concurrent_allocation(engine):
    Session = sessionmaker(bind=engine)
    n = 16
    results, errors = [], []
    lock = threading.Lock()

    def worker():
        s = Session()
        try:
            nonce, _row = chain_tx.allocate_nonce(s, "0xconc", f"idem-{uuid.uuid4()}")
            with lock:
                results.append(nonce)
        except Exception as exc:  # noqa: BLE001
            with lock:
                errors.append(repr(exc))
        finally:
            s.close()

    threads = [threading.Thread(target=worker) for _ in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    record("concurrent allocation: no errors", not errors, f"errors={errors[:2]}")
    record("concurrent allocation: unique nonces", len(results) == n and len(set(results)) == n,
           f"count={len(results)} distinct={len(set(results))}")


def test_unique_address_nonce(engine):
    Session = sessionmaker(bind=engine)
    s = Session()
    addr = "0xdup"
    _n, row = chain_tx.allocate_nonce(s, addr, "idem-dup-1")
    s.commit()
    dup = ChainNonceAllocation(address=addr, nonce=row.nonce, status="PENDING", idempotency_key="idem-dup-2")
    s.add(dup)
    raised = False
    try:
        s.commit()
    except IntegrityError:
        raised = True
        s.rollback()
    record("duplicate (address, nonce) rejected", raised, f"nonce={row.nonce}")
    s.close()


def test_idempotency_unique(engine):
    Session = sessionmaker(bind=engine)
    key = "idem-unique-key"
    s1 = Session()
    fresh = chain_tx.begin_idempotent(s1, key, "hash-A")
    chain_tx.finish_idempotent(s1, key, "CONFIRMED", "0xtx", {"ok": True})
    s1.close()

    s2 = Session()
    existing = chain_tx.begin_idempotent(s2, key, "hash-A")
    count = s2.query(ChainSendIdempotency).filter(ChainSendIdempotency.idempotency_key == key).count()
    record("idempotency: fresh reservation", fresh is None, f"fresh={fresh}")
    record("idempotency: no duplicate row", count == 1 and existing is not None and existing.status == "CONFIRMED",
           f"count={count} status={getattr(existing, 'status', None)}")
    s2.close()


def test_rollback(engine):
    Session = sessionmaker(bind=engine)
    s = Session()
    # A reservation that is never committed must be discarded on rollback.
    s.add(ChainSendIdempotency(idempotency_key="idem-rollback", request_hash="hash-R", status="IN_PROGRESS"))
    s.rollback()
    count = s.query(ChainSendIdempotency).filter(ChainSendIdempotency.idempotency_key == "idem-rollback").count()
    record("rollback discards uncommitted reservation", count == 0, f"count={count}")
    s.close()


def test_pending_recovery(engine):
    Session = sessionmaker(bind=engine)
    s = Session()
    _n, row = chain_tx.allocate_nonce(s, "0xrec", "idem-rec")
    row.status = NONCE_SENT
    row.tx_hash = "0xabc"
    s.commit()
    row_id = row.id
    s.close()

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
    row2 = s2.query(ChainNonceAllocation).filter(ChainNonceAllocation.id == row_id).first()
    record("pending recovery confirms SENT", summary.get("confirmed") == 1 and row2.status == NONCE_CONFIRMED,
           f"summary={summary} status={row2.status}")
    s2.close()


def test_reconnect_recovery(engine):
    # Simulate an interrupted backend: dispose the pool, reconnect, recover.
    engine.dispose()
    Session = sessionmaker(bind=engine)
    s = Session()
    _n, row = chain_tx.allocate_nonce(s, "0xreconnect", "idem-reconnect")
    row.status = NONCE_SENT
    row.tx_hash = "0xdef"
    s.commit()
    row_id = row.id
    s.close()

    engine.dispose()  # hard drop of pooled connections

    class _Eth:
        block_number = 11

        def get_transaction_receipt(self, tx_hash):
            return {"status": 1, "blockNumber": 11, "blockHash": b"\x01"}

    class _W3:
        eth = _Eth()

        def to_hex(self, v):
            return v if isinstance(v, str) else "0x" + bytes(v).hex()

    s2 = Session()
    summary = chain_tx.recover_pending(s2, _W3())
    row2 = s2.query(ChainNonceAllocation).filter(ChainNonceAllocation.id == row_id).first()
    record("reconnect + interrupted recovery", summary.get("confirmed") == 1 and row2.status == NONCE_CONFIRMED,
           f"summary={summary} status={row2.status}")
    s2.close()


def main():
    print(f"== Stage 8 MySQL validation against {DB_URL} ==")
    _create_database()
    engine = _engine()
    try:
        # Create only the tables Stage 8 validates. (Full-metadata create_all is
        # blocked by a pre-existing, unrelated FK type mismatch on
        # batch_blockchain_registration_events -> batches; reported separately.)
        Base.metadata.drop_all(
            bind=engine,
            tables=[ChainNonceAllocation.__table__, ChainSendIdempotency.__table__],
        )
        Base.metadata.create_all(
            bind=engine,
            tables=[ChainNonceAllocation.__table__, ChainSendIdempotency.__table__],
        )
        test_schema_and_constraints(engine)
        test_concurrent_allocation(engine)
        test_unique_address_nonce(engine)
        test_idempotency_unique(engine)
        test_rollback(engine)
        test_pending_recovery(engine)
        test_reconnect_recovery(engine)
    finally:
        engine.dispose()

    passed = sum(1 for _, ok, _ in RESULTS if ok)
    failed = sum(1 for _, ok, _ in RESULTS if not ok)
    print(f"\n=== SUMMARY ===\nPASS: {passed}, FAIL: {failed}, TOTAL: {len(RESULTS)}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())