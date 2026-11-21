"""
Tests for the shared IoT device identity resolver.

These tests verify that the bridge and the simulator will always target the
correct registered IoT device — the root cause of the
GET /api/telemetry/device/DHT11/latest -> 404 regression.
"""

from unittest.mock import MagicMock, patch

import pytest

from backend.iot.device_resolver import resolve_device_identity, resolve_or_default


def _make_device(device_id: str, batch_id=None, manufacturer_id="mfr-1", updated_at=None):
    d = MagicMock()
    d.device_id = device_id
    d.batch_id = batch_id
    d.manufacturer_id = manufacturer_id
    d.updated_at = updated_at
    return d


class TestResolveDeviceIdentity:
    def test_returns_none_when_no_devices(self):
        db = MagicMock()
        db.query.return_value.filter.return_value.order_by.return_value.first.return_value = None
        db.query.return_value.order_by.return_value.first.return_value = None
        with patch("backend.iot.device_resolver.SessionLocal", return_value=db):
            assert resolve_device_identity() is None

    def test_preferred_device_id_wins(self):
        db = MagicMock()
        preferred = _make_device("DHT11", batch_id="batch-A")
        # First filter (preferred) returns the preferred device
        filter_chain = MagicMock()
        filter_chain.first.return_value = preferred
        db.query.return_value.filter.return_value = filter_chain

        with patch("backend.iot.device_resolver.SessionLocal", return_value=db):
            device_id, batch_id = resolve_device_identity(preferred_device_id="DHT11")
            assert device_id == "DHT11"
            assert batch_id == "batch-A"

    def test_falls_back_to_bound_device_for_manufacturer(self):
        db = MagicMock()
        bound = _make_device("DHT11", batch_id="batch-bound", manufacturer_id="mfr-1")

        # Build a flexible query mock. .first() returns None for the preferred
        # lookup (no preferred given), then returns the bound device for the
        # manufacturer-scoped lookup, and None thereafter.
        first_calls = iter([None, bound, None, None])
        order_by_calls = iter([bound, bound, bound])

        chain = MagicMock()
        chain.first.side_effect = lambda: next(first_calls)
        chain.order_by.return_value.first.side_effect = lambda: next(order_by_calls)

        q = MagicMock()
        q.filter.return_value = chain
        q.order_by.return_value = chain
        db.query.return_value = q

        with patch("backend.iot.device_resolver.SessionLocal", return_value=db):
            device_id, batch_id = resolve_device_identity(manufacturer_id="mfr-1")
            assert device_id == "DHT11"
            assert batch_id == "batch-bound"

    def test_falls_back_to_globally_bound_device(self):
        db = MagicMock()
        bound = _make_device("DHT11", batch_id="batch-X")

        chain1 = MagicMock()
        chain1.first.return_value = None
        chain1.order_by.return_value = chain1

        chain2 = MagicMock()
        chain2.first.return_value = bound
        chain2.order_by.return_value = chain2

        q = MagicMock()
        q.filter.return_value = chain1
        q.order_by.return_value = chain2
        db.query.return_value = q

        with patch("backend.iot.device_resolver.SessionLocal", return_value=db):
            device_id, batch_id = resolve_device_identity()
            assert device_id == "DHT11"
            assert batch_id == "batch-X"

    def test_uses_supplied_db_session(self):
        db = MagicMock()
        device = _make_device("DHT11", batch_id="b1")
        chain = MagicMock()
        chain.first.return_value = device
        db.query.return_value.filter.return_value = chain

        # Should NOT create a new session when one is passed
        with patch("backend.iot.device_resolver.SessionLocal") as session_local:
            device_id, batch_id = resolve_device_identity(db=db, preferred_device_id="DHT11")
            assert device_id == "DHT11"
            assert batch_id == "b1"
            session_local.assert_not_called()


class TestResolveOrDefault:
    def test_uses_resolved_when_available(self):
        db = MagicMock()
        device = _make_device("DHT11", batch_id="batch-real")
        chain = MagicMock()
        chain.first.return_value = device
        db.query.return_value.filter.return_value = chain

        with patch("backend.iot.device_resolver.SessionLocal", return_value=db):
            device_id, batch_id = resolve_or_default(default_device_id="stale", default_batch_id="stale-batch")
            assert device_id == "DHT11"
            assert batch_id == "batch-real"

    def test_falls_back_to_env_defaults(self):
        db = MagicMock()
        # All queries return None
        chain = MagicMock()
        chain.first.return_value = None
        chain.order_by.return_value.first.return_value = None
        db.query.return_value.filter.return_value = chain
        db.query.return_value.order_by.return_value.first.return_value = None

        env = {"ARDUINO_DEVICE_ID": "ENV-DEV", "ARDUINO_BATCH_ID": "ENV-BATCH"}
        with patch("backend.iot.device_resolver.SessionLocal", return_value=db), \
             patch.dict("os.environ", env, clear=True):
            device_id, batch_id = resolve_or_default(default_device_id=None, default_batch_id=None)
            assert device_id == "ENV-DEV"
            assert batch_id == "ENV-BATCH"

    def test_falls_back_to_hardcoded_last_resort(self):
        db = MagicMock()
        chain = MagicMock()
        chain.first.return_value = None
        chain.order_by.return_value.first.return_value = None
        db.query.return_value.filter.return_value = chain
        db.query.return_value.order_by.return_value.first.return_value = None

        with patch("backend.iot.device_resolver.SessionLocal", return_value=db), \
             patch.dict("os.environ", {}, clear=True):
            device_id, batch_id = resolve_or_default(default_device_id=None, default_batch_id=None)
            # No env vars, no DB rows -> last-resort placeholder so callers don't crash
            assert device_id  # non-empty string
            assert device_id != ""