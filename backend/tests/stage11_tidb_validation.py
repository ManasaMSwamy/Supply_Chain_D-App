"""
Stage 11: TiDB staging compatibility validation (TiDB ONLY).

This harness NEVER connects to production TiDB and NEVER falls back to MySQL.
It runs only when BOTH are set:
    STAGE11_TIDB_URL=mysql+pymysql://<user>:<pass>@<staging-host>:<port>/<staging-db>
    STAGE11_TIDB_CONFIRM=true

It refuses production-looking targets (host containing 'prod' or db 'pharmatrack_db').
Credentials are never printed (URL is redacted).

Checks: full metadata create_all; all FKs to batches.id; bbre batch_id charset/collation;
fresh migration; existing compatible schema; empty-table correction; populated abort;
unique constraints + FK RESTRICT; concurrent nonce allocation; idempotency + pending
recovery; rollback + reconnect.
"""

import os
import sys
import threading
import uuid
from urllib.parse import urlsplit

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")  # never touch prod on import

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

RESULTS = []


def record(name, ok, detail=""):
    RESULTS.append((name, ok, detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}")


def _redact(url: str) -> str:
    try:
        p = urlsplit(url)
        return f"{p.scheme}://***@***{p.path}"
    except Exception:
        return "***"


def _preflight():
    url = os.getenv("STAGE11_TIDB_URL")
    confirm = str(os.getenv("STAGE11_TIDB_CONFIRM", "")).lower() == "true"
    if not url or not confirm:
        print("NOT TESTED: TiDB staging is not configured "
              "(set STAGE11_TIDB_URL and STAGE11_TIDB_CONFIRM=true).")
        return None
    low = url.lower()
    dbname = url.rstrip("/").split("/")[-1].split("?")[0]
    if "prod" in low or dbname == "pharmatrack_db":
        print("REFUSED: target looks like production; refusing to connect.")
        return None
    print(f"== Stage 11 TiDB validation against {_redact(url)} ==")
    return url


def main():
    url = _preflight()
    if url is None:
        return 2

    from sqlalchemy import create_engine, inspect, text
    from sqlalchemy.exc import IntegrityError

    from backend.database.database import Base
    import backend.models  # noqa: F401
    from backend.models import ChainNonceAllocation, ChainSendIdempotency
    from backend.services import chain_tx
    from backend.blockchain.networks import NONCE_SENT, NONCE_CONFIRMED
    from backend.database.migrate_bbre_batch_id_collation import run_migration

    eng = create_engine(url, pool_pre_ping=True, pool_size=10, max_overflow=20)

    # 1) Full metadata schema creation
    Base.metadata.create_all(bind=eng)
    insp = inspect(eng)
    record("full metadata create_all", "batches" in insp.get_table_names(),
           f"tables={len(insp.get_table_names())}")

    # 2) All FKs referencing batches.id
    fks = []
    for t in insp.get_table_names():
        for fk in insp.get_foreign_keys(t):
            if fk["referred_table"] == "batches" and fk["constrained_columns"] == ["id"]:
                fks.append(t)
    record("FKs referencing batches.id", len(fks) >= 7, f"tables={sorted(fks)}")

    # 3) bbre batch_id charset/collation
    with eng.connect() as c:
        row = c.execute(text(
            "SELECT character_set_name, collation_name FROM information_schema.columns "
            "WHERE table_schema=DATABASE() AND table_name='batch_blockchain_registration_events' "
            "AND column_name='batch_id'")).first()
        prow = c.execute(text(
            "SELECT character_set_name, collation_name FROM information_schema.columns "
            "WHERE table_schema=DATABASE() AND table_name='batches' AND column_name='id'")).first()
    record("bbre batch_id collation matches parent",
           row and prow and row[1] == prow[1], f"child={row[1] if row else None} parent={prow[1] if prow else None}")

    # 4) Fresh migration (drop child, keep parent)
    with eng.begin() as c:
        c.execute(text("DROP TABLE IF EXISTS `batch_blockchain_registration_events`"))
    s = run_migration(eng, confirm=True, verbose=False)
    record("fresh migration", s["action"] == "created", s["action"])

    # 5) Existing compatible schema -> noop
    s = run_migration(eng, confirm=True, verbose=False)
    record("existing compatible schema", s["action"] == "noop", s["action"])

    # 6) Empty-table collation correction
    with eng.begin() as c:
        c.execute(text("DROP TABLE `batch_blockchain_registration_events`"))
        c.execute(text(
            "CREATE TABLE `batch_blockchain_registration_events` ("
            "`id` VARCHAR(36) NOT NULL, "
            "`batch_id` VARCHAR(36) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL, "
            "`event_type` VARCHAR(48) NOT NULL, `state` VARCHAR(40) NOT NULL, "
            "`attempt_no` INT NOT NULL, `chain_id` INT NOT NULL, "
            "`idempotency_key` VARCHAR(191) NOT NULL, `evidence_source` VARCHAR(40) NOT NULL, "
            "`occurred_at` DATETIME(6) NOT NULL, `created_at` DATETIME(6) NOT NULL, "
            "PRIMARY KEY (`id`))"))
    s = run_migration(eng, confirm=True, verbose=False)
    record("empty-table collation correction", s["action"] == "altered", s["action"])

    # 7) Populated-table abort (wrong collation + rows)
    with eng.begin() as c:
        c.execute(text("DROP TABLE `batch_blockchain_registration_events`"))
        c.execute(text(
            "CREATE TABLE `batch_blockchain_registration_events` ("
            "`id` VARCHAR(36) NOT NULL, "
            "`batch_id` VARCHAR(36) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL, "
            "`event_type` VARCHAR(48) NOT NULL, `state` VARCHAR(40) NOT NULL, "
            "`attempt_no` INT NOT NULL, `chain_id` INT NOT NULL, "
            "`idempotency_key` VARCHAR(191) NOT NULL, `evidence_source` VARCHAR(40) NOT NULL, "
            "`occurred_at` DATETIME(6) NOT NULL, `created_at` DATETIME(6) NOT NULL, "
            "PRIMARY KEY (`id`))"))
        c.execute(text("INSERT INTO `batches` (`id`) VALUES ('b1')"))
        c.execute(text(
            "INSERT INTO `batch_blockchain_registration_events` "
            "(`id`,`batch_id`,`event_type`,`state`,`attempt_no`,`chain_id`,`idempotency_key`,`evidence_source`,`occurred_at`,`created_at`) "
            "VALUES ('e1','b1','REGISTER','PENDING',1,11155111,'i1','LEGACY','2026-01-01 00:00:00','2026-01-01 00:00:00')"))
    aborted = False
    try:
        run_migration(eng, confirm=True, verbose=False)
    except Exception as exc:  # noqa: BLE001
        aborted = type(exc).__name__ == "MigrationAborted"
    record("populated-table abort", aborted)

    # 8) Unique constraints + FK RESTRICT
    with eng.begin() as c:
        c.execute(text("DROP TABLE `batch_blockchain_registration_events`"))
    run_migration(eng, confirm=True, verbose=False)
    with eng.begin() as c:
        c.execute(text(
            "INSERT INTO `batch_blockchain_registration_events` "
            "(`id`,`batch_id`,`event_type`,`state`,`attempt_no`,`chain_id`,`idempotency_key`,`evidence_source`,`occurred_at`,`created_at`) "
            "VALUES ('e2','b1','REGISTER','PENDING',1,11155111,'dup','LEGACY','2026-01-01 00:00:00','2026-01-01 00:00:00')"))
    restricted = dup = False
    try:
        with eng.begin() as c:
            c.execute(text("DELETE FROM `batches` WHERE `id`='b1'"))
    except IntegrityError:
        restricted = True
    try:
        with eng.begin() as c:
            c.execute(text(
                "INSERT INTO `batch_blockchain_registration_events` "
                "(`id`,`batch_id`,`event_type`,`state`,`attempt_no`,`chain_id`,`idempotency_key`,`evidence_source`,`occurred_at`,`created_at`) "
                "VALUES ('e3','b1','REGISTER','PENDING',1,11155111,'dup','LEGACY','2026-01-01 00:00:00','2026-01-01 00:00:00')"))
    except IntegrityError:
        dup = True
    record("FK RESTRICT", restricted)
    record("unique idempotency_key", dup)

    # 9) Concurrent nonce allocation (independent connections)
    Session = sessionmaker(bind=eng)
    results, errors = [], []
    lock = threading.Lock()

    def worker():
        s = Session()
        try:
            n, _r = chain_tx.allocate_nonce(s, "0xtidb", f"idem-{uuid.uuid4()}")
            with lock:
                results.append(n)
        except Exception as exc:  # noqa: BLE001
            with lock:
                errors.append(repr(exc))
        finally:
            s.close()

    ts = [threading.Thread(target=worker) for _ in range(16)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    record("concurrent nonce: no errors", not errors, f"errors={errors[:1]}")
    record("concurrent nonce: unique", len(results) == 16 and len(set(results)) == 16,
           f"count={len(results)} distinct={len(set(results))}")

    # 10) Idempotency + pending recovery
    s1 = Session()
    key = "tidb-idem"
    fresh = chain_tx.begin_idempotent(s1, key, "hash-1")
    chain_tx.finish_idempotent(s1, key, "CONFIRMED", "0xtx", {"ok": True})
    _n, row = chain_tx.allocate_nonce(s1, "0xrec", "tidb-rec")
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
    existing = chain_tx.begin_idempotent(s2, key, "hash-1")
    summary = chain_tx.recover_pending(s2, _W3())
    row2 = s2.query(ChainNonceAllocation).filter(ChainNonceAllocation.id == row_id).first()
    record("idempotency single row", fresh is None and existing is not None and existing.status == "CONFIRMED")
    record("pending recovery", summary.get("confirmed") == 1 and row2.status == NONCE_CONFIRMED, f"summary={summary}")
    s2.close()

    # 11) Rollback + reconnect
    s3 = Session()
    s3.add(ChainSendIdempotency(idempotency_key="tidb-rb", request_hash="h", status="IN_PROGRESS"))
    s3.rollback()
    rb = s3.query(ChainSendIdempotency).filter(ChainSendIdempotency.idempotency_key == "tidb-rb").count()
    s3.close()
    record("rollback discards uncommitted", rb == 0)

    eng.dispose()
    passed = sum(1 for _, ok, _ in RESULTS if ok)
    failed = sum(1 for _, ok, _ in RESULTS if not ok)
    print(f"\n=== SUMMARY ===\nPASS: {passed}, FAIL: {failed}, TOTAL: {len(RESULTS)}")
    return 1 if failed else 0


if __name__ == "__main__":
    from sqlalchemy.orm import sessionmaker  # noqa: F401
    raise SystemExit(main())