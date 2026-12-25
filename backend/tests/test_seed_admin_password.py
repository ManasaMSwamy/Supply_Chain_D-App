import os

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.database.database import Base
from backend.database.seed import seed_db


@pytest.fixture
def db_session(monkeypatch):
    monkeypatch.delenv("ADMIN_PASSWORD", raising=False)
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()


def test_seed_requires_admin_password(db_session, monkeypatch):
    monkeypatch.delenv("ADMIN_PASSWORD", raising=False)
    with pytest.raises(RuntimeError, match="ADMIN_PASSWORD"):
        seed_db(db_session)


def test_seed_creates_admin_with_env_password(db_session, monkeypatch):
    monkeypatch.setenv("ADMIN_PASSWORD", "StrongPass123!")
    seed_db(db_session)
    from backend.models import User

    admin = db_session.query(User).filter_by(username="admin_user").first()
    assert admin is not None
    assert admin.role == "Admin"


def test_seed_preserves_existing_users(db_session, monkeypatch):
    from backend.models import User
    import uuid

    existing = User(
        id=str(uuid.uuid4()),
        username="existing",
        email="existing@example.com",
        hashed_password="x",
        role="Manufacturer",
        is_active=True,
        approval_status="Approved",
    )
    db_session.add(existing)
    db_session.commit()

    monkeypatch.delenv("ADMIN_PASSWORD", raising=False)
    seed_db(db_session)

    assert db_session.query(User).count() == 1
    assert db_session.query(User).filter_by(username="existing").first() is not None