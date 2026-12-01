"""
Stage 2 tests: secure wallet-ownership verification.

Covers: nonce issuance (256-bit, bound to user/address/chain), valid signature
acceptance, and rejection of expired, replayed, mismatched, already-claimed, and
cross-user challenges, plus the authentication requirement.

Isolated SQLite only. No network, no production DB, no migrations applied.
"""

import datetime
import os
import uuid

# Ensure a SQLite DATABASE_URL is used before any backend import so that no
# production MySQL connection is ever attempted during tests.
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database.database import Base, get_db
import backend.models  # noqa: F401  (register all tables)
from backend.models import AuditLog, User, WalletVerificationChallenge
from backend.auth.dependencies import get_current_user
from backend.main import app
from backend.blockchain.networks import SEPOLIA_CHAIN_ID

from eth_account import Account
from eth_account.messages import encode_defunct


def _sign(account, message: str) -> str:
    signed = Account.sign_message(encode_defunct(text=message), account.key)
    hex_sig = signed.signature.hex()
    return hex_sig if hex_sig.startswith("0x") else "0x" + hex_sig


@pytest.fixture()
def env():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    db = Session()

    owner = User(
        id=str(uuid.uuid4()),
        username="wallet_owner",
        email="owner@example.com",
        hashed_password="x",
        role="Manufacturer",
        approval_status="Approved",
    )
    other = User(
        id=str(uuid.uuid4()),
        username="wallet_other",
        email="other@example.com",
        hashed_password="x",
        role="Manufacturer",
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

    yield {
        "client": client,
        "db": db,
        "owner": owner,
        "other": other,
        "state": state,
    }

    app.dependency_overrides.clear()
    db.close()


def _issue(client, address):
    res = client.post("/api/wallet/nonce", json={"address": address})
    return res


def test_nonce_is_256_bit_and_bound(env):
    account = Account.create()
    res = _issue(env["client"], account.address)
    assert res.status_code == 200
    body = res.json()
    assert len(body["nonce"]) == 64  # 256 bits, hex
    assert body["chain_id"] == SEPOLIA_CHAIN_ID
    assert account.address in body["message"]
    assert body["nonce"] in body["message"]
    assert str(env["owner"].id) in body["message"]
    # Persisted challenge is bound to the user, address, and chain id.
    row = (
        env["db"]
        .query(WalletVerificationChallenge)
        .filter(WalletVerificationChallenge.nonce == body["nonce"])
        .first()
    )
    assert row is not None
    assert row.user_id == env["owner"].id
    assert row.chain_id == SEPOLIA_CHAIN_ID
    assert row.consumed is False


def test_valid_signature_binds_wallet(env):
    account = Account.create()
    body = _issue(env["client"], account.address).json()
    signature = _sign(account, body["message"])

    res = env["client"].post(
        "/api/wallet/verify",
        json={"address": account.address, "nonce": body["nonce"], "signature": signature},
    )
    assert res.status_code == 200
    assert res.json()["status"] == "VERIFIED"

    env["db"].refresh(env["owner"])
    assert env["owner"].blockchain_address.lower() == account.address.lower()
    assert env["owner"].blockchain_address_verified_at is not None

    audit = (
        env["db"]
        .query(AuditLog)
        .filter(AuditLog.action == "WalletAddressVerified")
        .first()
    )
    assert audit is not None
    # Audit must not contain the raw signature or nonce.
    assert signature not in (audit.new_value or "")
    assert body["nonce"] not in (audit.new_value or "")


def test_invalid_signature_rejected(env):
    account = Account.create()
    attacker = Account.create()
    body = _issue(env["client"], account.address).json()
    signature = _sign(attacker, body["message"])  # signed by the wrong key

    res = env["client"].post(
        "/api/wallet/verify",
        json={"address": account.address, "nonce": body["nonce"], "signature": signature},
    )
    assert res.status_code == 401
    env["db"].refresh(env["owner"])
    assert env["owner"].blockchain_address is None


def test_expired_challenge_rejected(env):
    account = Account.create()
    body = _issue(env["client"], account.address).json()
    signature = _sign(account, body["message"])

    row = (
        env["db"]
        .query(WalletVerificationChallenge)
        .filter(WalletVerificationChallenge.nonce == body["nonce"])
        .first()
    )
    row.expires_at = datetime.datetime.utcnow() - datetime.timedelta(seconds=1)
    env["db"].commit()

    res = env["client"].post(
        "/api/wallet/verify",
        json={"address": account.address, "nonce": body["nonce"], "signature": signature},
    )
    assert res.status_code == 401


def test_replay_rejected(env):
    account = Account.create()
    body = _issue(env["client"], account.address).json()
    signature = _sign(account, body["message"])
    payload = {"address": account.address, "nonce": body["nonce"], "signature": signature}

    first = env["client"].post("/api/wallet/verify", json=payload)
    assert first.status_code == 200
    second = env["client"].post("/api/wallet/verify", json=payload)
    assert second.status_code == 401


def test_wallet_already_claimed_by_other_user(env):
    account = Account.create()
    env["other"].blockchain_address = account.address
    env["db"].commit()

    res = _issue(env["client"], account.address)
    assert res.status_code == 409


def test_cannot_use_another_users_challenge(env):
    account = Account.create()
    body = _issue(env["client"], account.address).json()
    signature = _sign(account, body["message"])

    # Switch the authenticated user to someone else.
    env["state"]["user"] = env["other"]
    res = env["client"].post(
        "/api/wallet/verify",
        json={"address": account.address, "nonce": body["nonce"], "signature": signature},
    )
    assert res.status_code == 401


def test_wallet_address_mismatch_rejected(env):
    claimed = Account.create()
    signer = Account.create()
    body = _issue(env["client"], claimed.address).json()
    # Sign the message (which names `claimed`) with a different wallet.
    signature = _sign(signer, body["message"])

    res = env["client"].post(
        "/api/wallet/verify",
        json={"address": claimed.address, "nonce": body["nonce"], "signature": signature},
    )
    assert res.status_code == 401


def test_authentication_required(env):
    app.dependency_overrides.pop(get_current_user, None)
    res = env["client"].post(
        "/api/wallet/nonce", json={"address": Account.create().address}
    )
    assert res.status_code == 401