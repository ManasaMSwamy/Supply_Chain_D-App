"""
Stage 10: BatchBlockchainRegistrationEvent schema alignment + migration tests.

SQLite only (no MySQL server needed). Validates:
- the child model no longer forces a differing collation;
- full-metadata create_all succeeds and preserves columns/indexes/FKs/constraints;
- migration confirmation gate, fresh create, idempotency, populated abort,
  rollback safety, and FK integrity.
"""

import datetime
import os
import uuid

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from backend.database.database import Base
import backend.models  # noqa: F401
from backend.models import (
    Batch,
    BatchBlockchainRegistrationEvent,
    Medicine,
    User,
)
from backend.database.migrate_bbre_batch_id_collation import (
    MigrationAborted,
    MigrationNotConfirmed,
    run_migration,
)


def _engine():
    eng = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=eng)
    return eng


def _seed_batch(Session):
    s = Session()
    now = datetime.datetime.utcnow()
    med = Medicine(id=str(uuid.uuid4()), code="C1", name="M", min_temp=2, max_temp=8,
                   min_humidity=30, max_humidity=70, approval_status="Approved")
    user = User(id=str(uuid.uuid4()), username="u1", email="u1@x.com", hashed_password="x",
                role="Manufacturer", approval_status="Approved")
    s.add_all([med, user]); s.commit()
    b = Batch(id="batch-1", batch_number="B1", medicine_id=med.id, manufacturer_id=user.id,
              current_owner_id=user.id, quantity=1, manufacture_date=now, expiry_date=now,
              status="Created")
    s.add(b); s.commit()
    return s, b


def test_model_no_forced_collation():
    kwargs = BatchBlockchainRegistrationEvent.__table__.kwargs
    assert kwargs.get("mysql_collate") is None
    assert kwargs.get("mysql_charset") is None
    assert kwargs.get("mysql_engine") == "InnoDB"


def test_full_metadata_create_preserves_constraints():
    eng = _engine()
    insp = __import__("sqlalchemy").inspect(eng)
    cols = {c["name"] for c in insp.get_columns("batch_blockchain_registration_events")}
    assert {"id", "batch_id", "event_type", "state", "attempt_no", "chain_id",
            "idempotency_key", "evidence_source", "occurred_at", "created_at"} <= cols
    uniques = {tuple(sorted(u["column_names"])) for u in insp.get_unique_constraints("batch_blockchain_registration_events")}
    assert ("idempotency_key",) in uniques
    fks = insp.get_foreign_keys("batch_blockchain_registration_events")
    assert any(fk["referred_table"] == "batches" and fk["constrained_columns"] == ["batch_id"] for fk in fks)


def test_confirmation_gate():
    eng = _engine()
    with pytest.raises(MigrationNotConfirmed):
        run_migration(eng, confirm=False)


def test_fresh_create_and_idempotent():
    eng = _engine()
    # drop the table to simulate a fresh DB, keep batches
    with eng.begin() as c:
        c.execute(text("DROP TABLE batch_blockchain_registration_events"))
    s1 = run_migration(eng, confirm=True, verbose=False)
    assert s1["action"] == "created"
    s2 = run_migration(eng, confirm=True, verbose=False)
    assert s2["action"] == "noop"


def test_populated_abort_and_rollback(monkeypatch):
    import backend.database.migrate_bbre_batch_id_collation as m

    eng = _engine()
    Session = sessionmaker(bind=eng)
    s, b = _seed_batch(Session)
    s.add(BatchBlockchainRegistrationEvent(
        id="e1", batch_id=b.id, event_type="REGISTER", state="PENDING", attempt_no=1,
        chain_id=11155111, idempotency_key="idem-1", evidence_source="LEGACY",
        occurred_at=datetime.datetime.utcnow(),
    ))
    s.commit(); s.close()

    # Force the MySQL code path (collation mismatch) without a MySQL server.
    monkeypatch.setattr(m, "_is_mysql", lambda eng: True)
    monkeypatch.setattr(m, "_parent_collation", lambda conn: ("utf8mb4", "utf8mb4_0900_ai_ci"))
    monkeypatch.setattr(m, "_child_collation", lambda conn: ("utf8mb4", "utf8mb4_unicode_ci"))
    monkeypatch.setattr(m, "_verify_parent_pk", lambda conn: None)

    with pytest.raises(MigrationAborted):
        run_migration(eng, confirm=True, verbose=False)

    # Rollback safety: the existing event row must remain untouched.
    s2 = Session()
    assert s2.query(BatchBlockchainRegistrationEvent).count() == 1
    s2.close()


def test_fk_integrity():
    eng = _engine()
    with eng.begin() as c:
        c.execute(text("PRAGMA foreign_keys=ON"))
        with pytest.raises(IntegrityError):
            c.execute(text(
                "INSERT INTO batch_blockchain_registration_events "
                "(id,batch_id,event_type,state,attempt_no,chain_id,idempotency_key,evidence_source,occurred_at,created_at) "
                "VALUES ('x','missing','REGISTER','PENDING',1,11155111,'i','LEGACY','2026-01-01','2026-01-01')"
            ))