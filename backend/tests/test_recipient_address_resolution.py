"""
Focused tests for the recipient-address resolution bug in
backend/routes/batches.py:handle_batch_transfer.

The bug: recipient.username (e.g. "dist_carrier") was being passed to
blockchain.transfer_ownership() which calls w3.to_checksum_address(),
which raises InvalidAddress on a non-hex string.

These tests prove the fix:
  * resolve_blockchain_address() returns a valid EIP-55 0x address for any
    user-like object.
  * handle_batch_transfer() routes the resolved address into
    transfer_ownership() — never the username.
  * Missing/None user produces a 4xx (no DB commit).

The tests do NOT require a live Ganache or DB; they patch the blockchain
call and the DB so the resolver and the call-site wiring are exercised
end-to-end inside the route handler.
"""
import re
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException

from backend.blockchain.wallet import resolve_blockchain_address
from backend.routes.batches import handle_batch_transfer


# A valid EIP-55 0x address is 40 hex chars after "0x" and the optional checksum mix.
ADDRESS_RE = re.compile(r"^0x[a-fA-F0-9]{40}$")


# --------------------------------------------------------------------------- #
# (a) Username / user-id -> 0x address resolution                              #
# --------------------------------------------------------------------------- #

class TestResolveBlockchainAddress:
    def test_real_db_user_resolves_to_checksum_address(self):
        """A real DB User object must produce a valid EIP-55 0x address."""
        # The User model requires a hashed_password etc; we just need id/username/email
        # which resolve_blockchain_address uses.
        user = SimpleNamespace(
            id="c342defc-db75-45e6-b9b3-a4472692ac7e",
            username="dist_carrier",
            email="dist@example.com",
        )
        addr = resolve_blockchain_address(user)
        assert ADDRESS_RE.match(addr), f"not a 0x address: {addr!r}"
        assert addr.startswith("0x")
        assert len(addr) == 42

    def test_resolution_is_deterministic(self):
        """Same user must always produce the same address (id-based)."""
        user = SimpleNamespace(id="abc-123", username="mfr_pharma", email="m@x.com")
        a1 = resolve_blockchain_address(user)
        a2 = resolve_blockchain_address(user)
        assert a1 == a2

    def test_different_users_get_different_addresses(self):
        u1 = SimpleNamespace(id="u-1", username="alice", email="a@x.com")
        u2 = SimpleNamespace(id="u-2", username="bob",   email="b@x.com")
        assert resolve_blockchain_address(u1) != resolve_blockchain_address(u2)

    def test_known_dev_role_accounts_resolve(self):
        """All dev role accounts must resolve to a valid 0x address."""
        for uid, uname in [
            ("mfr-uuid",  "mfr_pharma"),
            ("dist-uuid", "dist_carrier"),
            ("pharm-uuid", "pharm_health"),
            ("hosp-uuid",  "hosp_central"),
            ("admin-uuid", "admin_user"),
        ]:
            user = SimpleNamespace(id=uid, username=uname, email=f"{uname}@x.com")
            addr = resolve_blockchain_address(user)
            assert ADDRESS_RE.match(addr), f"{uname} -> {addr!r}"

    def test_dict_user_resolves(self):
        addr = resolve_blockchain_address({"id": "u-9", "username": "x", "email": "x@x.com"})
        assert ADDRESS_RE.match(addr)

    def test_none_user_raises(self):
        with pytest.raises(ValueError):
            resolve_blockchain_address(None)

    def test_empty_user_raises(self):
        with pytest.raises(ValueError):
            resolve_blockchain_address(SimpleNamespace(id=None, username=None, email=None))

    def test_dev_roles_resolve_to_real_ganache_accounts(self):
        """Known dev roles must resolve to an address present in w3.eth.accounts."""
        mock_w3 = MagicMock()
        mock_accounts = [
            "0x6125ab4Ab229102f877666cD3F140D33E0Bd58bf",
            "0xc6b4eAC91149F28c83214724826C359AA13E18Cf",
            "0x54Ee0478a7F4077dc1cA2dD140f510e447BfEADA",
            "0x0917c7fA5eCd8F2142BF82afDb0761537907D834",
            "0x9762Ef9dF21AE0031Dd894f0fB2E0BF0E2f8B1b2",
        ]
        mock_w3.eth.accounts = mock_accounts
        mock_w3.to_checksum_address.side_effect = lambda x: x

        role_expected = {
            "Manufacturer": mock_accounts[1],
            "Distributor": mock_accounts[2],
            "Pharmacy":    mock_accounts[3],
            "Hospital":    mock_accounts[4],
        }
        for role, expected in role_expected.items():
            user = SimpleNamespace(id="uid", username="user", email="u@x.com", role=role)
            addr = resolve_blockchain_address(user, w3=mock_w3)
            assert addr == expected, f"{role} expected {expected}, got {addr}"
            assert addr in mock_accounts

    def test_unknown_role_falls_back_to_hash_with_w3(self):
        """Unknown roles should still get a hash-derived address even when w3 is provided."""
        mock_w3 = MagicMock()
        mock_w3.eth.accounts = ["0x" + "a" * 40]
        user = SimpleNamespace(id="uid", username="unknown", email="u@x.com", role="Admin")
        addr = resolve_blockchain_address(user, w3=mock_w3)
        assert ADDRESS_RE.match(addr)
        assert addr != mock_w3.eth.accounts[0]

    def test_no_w3_falls_back_to_hash_for_known_role(self):
        """Without w3, even known roles must get a valid hash-derived address."""
        user = SimpleNamespace(id="uid", username="mfr_pharma", email="m@x.com", role="Manufacturer")
        addr = resolve_blockchain_address(user)
        assert ADDRESS_RE.match(addr)


# --------------------------------------------------------------------------- #
# (b) handle_batch_transfer uses resolved address (not username)              #
# --------------------------------------------------------------------------- #

def _make_user(uid, uname, role):
    return SimpleNamespace(
        id=uid,
        username=uname,
        email=f"{uname}@x.com",
        role=role,
    )


def _make_db_with_batch(batch):
    """Build a MagicMock Session that returns `batch` from the first .query().filter().first() chain."""
    db = MagicMock()
    # The handler queries Batch first, then User, then User again (for recipient).
    # Patch .query so it returns a chain that yields batch for the first call
    # and recipient for subsequent calls. We use side_effect to vary responses.
    q = MagicMock()
    q.filter.return_value.first.return_value = batch
    db.query.return_value = q
    return db


def _build_batch_in(batch_id="c342defc-db75-45e6-b9b3-a4472692ac7e",
                    to_user_id="dist-uuid"):
    """Build a BatchTransferRequest-shaped object."""
    # Avoid importing pydantic schemas; the handler only reads these attrs.
    return SimpleNamespace(
        batch_id=batch_id,
        batch_number=None,
        to_user_id=to_user_id,
        to_username=None,
    )


@patch("backend.blockchain.blockchain.transfer_ownership")
@patch("backend.blockchain.blockchain.connect_to_ganache", return_value=MagicMock())
@patch("backend.blockchain.wallet.resolve_blockchain_address", return_value="0x" + "a" * 40)
def test_transfer_passes_resolved_address_not_username(mock_resolve, mock_connect, mock_transfer):
    """
    Mfr -> Dist: the blockchain call must receive a valid 0x address derived
    from the recipient, not the recipient's username.
    """
    # Arrange
    mfr = _make_user("mfr-uuid", "mfr_pharma", "Manufacturer")
    dist = _make_user("dist-uuid", "dist_carrier", "Distributor")
    batch = SimpleNamespace(
        id="c342defc-db75-45e6-b9b3-a4472692ac7e",
        batch_number="E2E_FIXTURE-BAT-20260905180943",
        current_owner_id=mfr.id,
        manufacturer_id=mfr.id,
        quantity=100,
        status="Manufactured",
        updated_at=None,
    )
    db = MagicMock()
    # First query (Batch) -> batch; second query (User for recipient) -> dist.
    db.query.return_value.filter.return_value.first.side_effect = [batch, dist]

    mock_transfer.return_value = {
        "tx_hash": "0xdeadbeef",
        "block_number": 42,
        "block_hash": "0xcafe",
        "from_address": "0xe8B4Fda894eedB09986776D897EdDC57749D5B6F",
        "to_address": "0xresolved",
        "status": "success",
    }

    # Act
    handle_batch_transfer(_build_batch_in(to_user_id=dist.id), db, mfr)

    # Assert: blockchain was called with a valid 0x address, NOT "dist_carrier"
    assert mock_transfer.call_count == 1
    kwargs = mock_transfer.call_args.kwargs
    addr = kwargs["new_owner_address"]
    assert ADDRESS_RE.match(addr), f"invalid 0x address passed: {addr!r}"
    assert addr != "dist_carrier"
    assert addr != dist.username

    # And the DB row's current_owner must have been updated to the recipient.
    assert batch.current_owner_id == dist.id
    assert batch.status == "InTransit"  # Distributor -> InTransit


@patch("backend.blockchain.blockchain.transfer_ownership")
def test_transfer_rolls_back_when_recipient_unresolvable(mock_transfer):
    """
    If resolve_blockchain_address raises (e.g. a malformed user), the handler
    must NOT call the blockchain, MUST rollback, and MUST raise 4xx — never 5xx.
    """
    mfr = _make_user("mfr-uuid", "mfr_pharma", "Manufacturer")
    bad_recipient = SimpleNamespace(id=None, username=None, email=None, role="Distributor")
    batch = SimpleNamespace(
        id="batch-1", batch_number="BAT-1",
        current_owner_id=mfr.id, manufacturer_id=mfr.id, quantity=1, status="X",
        updated_at=None,
    )
    db = MagicMock()
    db.query.return_value.filter.return_value.first.side_effect = [batch, bad_recipient]

    with pytest.raises(HTTPException) as excinfo:
        handle_batch_transfer(_build_batch_in(to_user_id="x"), db, mfr)

    assert excinfo.value.status_code == 400
    assert "blockchain address" in str(excinfo.value.detail).lower()
    assert mock_transfer.call_count == 0
    assert batch.current_owner_id == mfr.id  # not mutated
    assert db.rollback.called


@patch("backend.blockchain.blockchain.transfer_ownership")
@patch("backend.blockchain.blockchain.connect_to_ganache", return_value=MagicMock())
@patch("backend.blockchain.wallet.resolve_blockchain_address", return_value="0x" + "a" * 40)
def test_transfer_rolls_back_when_blockchain_fails(mock_resolve, mock_connect, mock_transfer):
    """
    If transfer_ownership raises, DB must be rolled back and a 5xx returned.
    """
    mfr = _make_user("mfr-uuid", "mfr_pharma", "Manufacturer")
    dist = _make_user("dist-uuid", "dist_carrier", "Distributor")
    batch = SimpleNamespace(
        id="batch-1", batch_number="BAT-1",
        current_owner_id=mfr.id, manufacturer_id=mfr.id, quantity=1, status="X",
        updated_at=None,
    )
    db = MagicMock()
    db.query.return_value.filter.return_value.first.side_effect = [batch, dist]
    mock_transfer.side_effect = RuntimeError("ganache down")

    with pytest.raises(HTTPException) as excinfo:
        handle_batch_transfer(_build_batch_in(to_user_id=dist.id), db, mfr)

    assert excinfo.value.status_code == 500
    assert db.rollback.called
    assert batch.current_owner_id == mfr.id  # not mutated
