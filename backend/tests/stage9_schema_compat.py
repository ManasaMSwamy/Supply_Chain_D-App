"""
Stage 9: MySQL full-schema compatibility investigation (disposable MySQL 8).

Reproduces error 3780 for `batch_blockchain_registration_events.batch_id` ->
`batches.id`, identifies the exact difference (collation), and validates a
non-destructive fix (child column adopts the parent's charset/collation).

Runs ONLY against a disposable local MySQL (default 127.0.0.1:3310). Never
touches production. Prints [PASS]/[FAIL] and a summary.
"""

import os
import re
import sys

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError, OperationalError

from backend.database.migrate_batch_blockchain_registration_events import MYSQL_CREATE_TABLE

SERVER_URL = os.getenv("STAGE9_MYSQL_SERVER", "mysql+pymysql://root@127.0.0.1:3310/")
DB_NAME = os.getenv("STAGE9_MYSQL_DB", "pharmatrack_stage9")
DB_URL = f"{SERVER_URL}{DB_NAME}"

RESULTS = []


def record(name, ok, detail=""):
    RESULTS.append((name, ok, detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}")


def main():
    print(f"== Stage 9 schema compatibility against {DB_URL} ==")
    srv = create_engine(SERVER_URL)
    with srv.connect() as c:
        c.execute(text(f"DROP DATABASE IF EXISTS `{DB_NAME}`"))
        c.execute(text(f"CREATE DATABASE `{DB_NAME}`"))
        c.commit()
    srv.dispose()

    eng = create_engine(DB_URL)
    with eng.begin() as c:
        # Minimal parent with the DB/connection default charset/collation.
        c.execute(text("CREATE TABLE `batches` (`id` VARCHAR(36) NOT NULL, PRIMARY KEY (`id`))"))
        row = c.execute(text(
            "SELECT character_set_name, collation_name FROM information_schema.columns "
            "WHERE table_schema = DATABASE() AND table_name = 'batches' AND column_name = 'id'"
        )).first()
        parent_cs, parent_coll = row[0], row[1]
        record("parent batches.id collation", True, f"charset={parent_cs} collation={parent_coll}")

        # 1) Reproduce the failure with the existing migration DDL.
        reproduced = False
        try:
            c.execute(text(MYSQL_CREATE_TABLE))
        except OperationalError as exc:
            reproduced = "3780" in str(exc.orig) if hasattr(exc, "orig") else "3780" in str(exc)
            record("error 3780 reproduced", reproduced, str(exc.orig) if hasattr(exc, "orig") else str(exc))
        if not reproduced:
            record("error 3780 reproduced", False, "DDL unexpectedly succeeded")

    # 2) Apply the non-destructive fix: child batch_id adopts parent's cs/collation.
    fixed_ddl = re.sub(
        r"`batch_id` VARCHAR\(36\) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci",
        f"`batch_id` VARCHAR(36) CHARACTER SET {parent_cs} COLLATE {parent_coll}",
        MYSQL_CREATE_TABLE,
    )
    with eng.begin() as c:
        c.execute(text(f"DROP TABLE IF EXISTS `batch_blockchain_registration_events`"))
        c.execute(text(fixed_ddl))
        record("corrected DDL creates table", True, f"batch_id collation={parent_coll}")

        # 3) FK behaviour: valid insert, RESTRICT on parent delete, unique idempotency.
        c.execute(text("INSERT INTO `batches` (`id`) VALUES ('b-1')"))
        c.execute(text(
            "INSERT INTO `batch_blockchain_registration_events` "
            "(`id`,`batch_id`,`event_type`,`state`,`attempt_no`,`chain_id`,`idempotency_key`,"
            "`evidence_source`,`occurred_at`,`created_at`) VALUES "
            "('e-1','b-1','REGISTER','PENDING',1,11155111,'idem-1','LEGACY','2026-01-01 00:00:00','2026-01-01 00:00:00')"
        ))
        record("valid event insert", True)

        restricted = False
        try:
            c.execute(text("DELETE FROM `batches` WHERE `id`='b-1'"))
        except IntegrityError:
            restricted = True
        record("parent delete RESTRICTed", restricted)

        dup = False
        try:
            c.execute(text(
                "INSERT INTO `batch_blockchain_registration_events` "
                "(`id`,`batch_id`,`event_type`,`state`,`attempt_no`,`chain_id`,`idempotency_key`,"
                "`evidence_source`,`occurred_at`,`created_at`) VALUES "
                "('e-2','b-1','REGISTER','PENDING',1,11155111,'idem-1','LEGACY','2026-01-01 00:00:00','2026-01-01 00:00:00')"
            ))
        except IntegrityError:
            dup = True
        record("duplicate idempotency_key rejected", dup)

    # Cleanup disposable schema objects.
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