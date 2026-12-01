"""
Stage 10: disposable MySQL 8 validation of the hardened BBRE collation migration.

Verifies: confirmation gate, fresh create, parent batches.id never modified,
idempotent repeat, FK integrity (RESTRICT + unique), empty-table correction,
and populated-table abort. Never touches production.
"""

import os
import sys

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError

from backend.database.migrate_bbre_batch_id_collation import (
    MigrationAborted,
    MigrationNotConfirmed,
    run_migration,
)

SERVER_URL = os.getenv("STAGE10_MYSQL_SERVER", "mysql+pymysql://root@127.0.0.1:3310/")
DB_NAME = os.getenv("STAGE10_MYSQL_DB", "pharmatrack_stage10")
DB_URL = f"{SERVER_URL}{DB_NAME}"

RESULTS = []


def record(name, ok, detail=""):
    RESULTS.append((name, ok, detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}")


def _parent_coll(conn):
    r = conn.execute(text(
        "SELECT character_set_name, collation_name FROM information_schema.columns "
        "WHERE table_schema=DATABASE() AND table_name='batches' AND column_name='id'")).first()
    return f"{r[0]}/{r[1]}"


def main():
    print(f"== Stage 10 MySQL validation against {DB_URL} ==")
    srv = create_engine(SERVER_URL)
    with srv.connect() as c:
        c.execute(text(f"DROP DATABASE IF EXISTS `{DB_NAME}`"))
        c.execute(text(f"CREATE DATABASE `{DB_NAME}`"))
        c.commit()
    srv.dispose()
    eng = create_engine(DB_URL)

    with eng.begin() as c:
        c.execute(text("CREATE TABLE `batches` (`id` VARCHAR(36) NOT NULL, PRIMARY KEY (`id`))"))
        before = _parent_coll(c)
    record("parent collation captured", True, before)

    # Confirmation gate
    try:
        run_migration(eng, confirm=False, verbose=False)
        record("confirmation gate", False, "did not raise")
    except MigrationNotConfirmed:
        record("confirmation gate", True)

    # Fresh create
    s = run_migration(eng, confirm=True, verbose=False)
    record("fresh create", s["action"] == "created", s["action"])

    # Parent never modified
    with eng.begin() as c:
        after = _parent_coll(c)
    record("batches.id unchanged", before == after, f"{before} -> {after}")

    # Idempotent repeat
    s2 = run_migration(eng, confirm=True, verbose=False)
    record("idempotent repeat", s2["action"] == "noop", s2["action"])

    # FK integrity
    with eng.begin() as c:
        c.execute(text("INSERT INTO `batches` (`id`) VALUES ('b1')"))
        c.execute(text(
            "INSERT INTO `batch_blockchain_registration_events` "
            "(`id`,`batch_id`,`event_type`,`state`,`attempt_no`,`chain_id`,`idempotency_key`,`evidence_source`,`occurred_at`,`created_at`) "
            "VALUES ('e1','b1','REGISTER','PENDING',1,11155111,'idem-1','LEGACY','2026-01-01 00:00:00','2026-01-01 00:00:00')"))
    restricted = False
    try:
        with eng.begin() as c:
            c.execute(text("DELETE FROM `batches` WHERE `id`='b1'"))
    except IntegrityError:
        restricted = True
    record("parent delete RESTRICTed", restricted)
    dup = False
    try:
        with eng.begin() as c:
            c.execute(text(
                "INSERT INTO `batch_blockchain_registration_events` "
                "(`id`,`batch_id`,`event_type`,`state`,`attempt_no`,`chain_id`,`idempotency_key`,`evidence_source`,`occurred_at`,`created_at`) "
                "VALUES ('e2','b1','REGISTER','PENDING',1,11155111,'idem-1','LEGACY','2026-01-01 00:00:00','2026-01-01 00:00:00')"))
    except IntegrityError:
        dup = True
    record("duplicate idempotency rejected", dup)

    # Empty-table correction: recreate child with a forced wrong collation (no FK)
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
    s3 = run_migration(eng, confirm=True, verbose=False)
    record("empty-table correction", s3["action"] == "altered", s3["action"])

    # Populated abort: wrong-collation child that already has rows.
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
        c.execute(text(
            "INSERT INTO `batch_blockchain_registration_events` "
            "(`id`,`batch_id`,`event_type`,`state`,`attempt_no`,`chain_id`,`idempotency_key`,`evidence_source`,`occurred_at`,`created_at`) "
            "VALUES ('e3','b1','REGISTER','PENDING',1,11155111,'idem-3','LEGACY','2026-01-01 00:00:00','2026-01-01 00:00:00')"))
    aborted = False
    try:
        run_migration(eng, confirm=True, verbose=False)
    except MigrationAborted:
        aborted = True
    record("populated-table abort", aborted)

    with eng.begin() as c:
        c.execute(text("DROP TABLE IF EXISTS `batch_blockchain_registration_events`"))
        c.execute(text("DROP TABLE IF EXISTS `batches`"))
    eng.dispose()

    passed = sum(1 for _, ok, _ in RESULTS if ok)
    failed = sum(1 for _, ok, _ in RESULTS if not ok)
    print(f"\n=== SUMMARY ===\nPASS: {passed}, FAIL: {failed}, TOTAL: {len(RESULTS)}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())