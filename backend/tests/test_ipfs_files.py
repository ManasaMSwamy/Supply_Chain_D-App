from unittest.mock import MagicMock, patch
import requests
from fastapi.testclient import TestClient

from backend.main import app
from backend.database.database import SessionLocal, get_db
from backend.auth.dependencies import get_current_user
from backend.models import User, Batch


ADMIN_USER = User(username="ipfs_admin_test", role="Admin")
NON_ADMIN_USER = User(username="ipfs_dist_test", role="Distributor")


def _override_admin():
    return ADMIN_USER


def _override_non_admin():
    return NON_ADMIN_USER


def _override_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _admin_client():
    app.dependency_overrides[get_current_user] = _override_admin
    app.dependency_overrides[get_db] = _override_db
    client = TestClient(app)
    return client


def _non_admin_client():
    app.dependency_overrides[get_current_user] = _override_non_admin
    app.dependency_overrides[get_db] = _override_db
    client = TestClient(app)
    return client


def _clear_overrides():
    app.dependency_overrides.clear()


class TestIpfsFilesPagination:
    def test_paginated_records_success(self):
        client = _admin_client()
        try:
            res = client.get("/api/ipfs/files?page=1&page_size=10")
        finally:
            _clear_overrides()
        assert res.status_code == 200, res.text
        body = res.json()
        assert set(body.keys()) >= {"items", "total", "page", "page_size", "pages"}
        assert body["page"] == 1
        assert body["page_size"] == 10
        assert body["pages"] == (body["total"] + 9) // 10
        assert len(body["items"]) == 10
        for item in body["items"]:
            assert set(item.keys()) == {
                "cid", "batch_id", "batch_number",
                "medicine_id", "medicine_name", "status",
            }
            assert item["status"] in {"AVAILABLE", "UNAVAILABLE", "UNKNOWN"}

    def test_second_page(self):
        client = _admin_client()
        try:
            res = client.get("/api/ipfs/files?page=2&page_size=10")
        finally:
            _clear_overrides()
        assert res.status_code == 200
        body = res.json()
        assert body["page"] == 2
        assert len(body["items"]) == 10
        first_ids = {i["batch_id"] for i in _admin_client().get("/api/ipfs/files?page=1&page_size=10").json()["items"]}
        second_ids = {i["batch_id"] for i in body["items"]}
        assert first_ids.isdisjoint(second_ids)
        _clear_overrides()

    def test_page_size_capped(self):
        client = _admin_client()
        try:
            res = client.get("/api/ipfs/files?page=1&page_size=999")
        finally:
            _clear_overrides()
        assert res.status_code == 422  # le=100 validation

    def test_invalid_page_rejected(self):
        client = _admin_client()
        try:
            res = client.get("/api/ipfs/files?page=0&page_size=10")
        finally:
            _clear_overrides()
        assert res.status_code == 422  # ge=1 validation


class TestIpfsFilesDuplicateCids:
    def test_duplicate_cids_remain_separate_records(self):
        client = _admin_client()
        try:
            res = client.get("/api/ipfs/files?page=1&page_size=100")
        finally:
            _clear_overrides()
        assert res.status_code == 200
        body = res.json()
        assert body["total"] == len(body["items"])
        assert len(body["items"]) == body["total"]
        # Duplicate CIDs must appear once per batch (separate batch_id).
        from collections import Counter
        cid_counts = Counter(i["cid"] for i in body["items"])
        dups = {cid: n for cid, n in cid_counts.items() if n > 1}
        assert len(dups) >= 4
        for cid, n in dups.items():
            assert n == 2
            batch_ids = {i["batch_id"] for i in body["items"] if i["cid"] == cid}
            assert len(batch_ids) == 2


class TestIpfsFilesCidDedup:
    def test_each_distinct_cid_checked_once_per_page(self):
        with patch("backend.routes.ipfs._check_cid_availability", return_value="AVAILABLE") as mock_check:
            client = _admin_client()
            try:
                res = client.get("/api/ipfs/files?page=1&page_size=100")
            finally:
                _clear_overrides()
        assert res.status_code == 200
        body = res.json()
        # 63 batches, 59 distinct CIDs -> 59 availability checks, 63 records.
        assert mock_check.call_count == len({i["cid"] for i in body["items"]})
        assert len(body["items"]) == body["total"]


class TestIpfsFilesStatusSemantics:
    def test_status_passed_through(self):
        expected: dict = {}

        def fake_check(cid):
            if cid not in expected:
                idx = len(expected)
                expected[cid] = (
                    "AVAILABLE" if idx % 3 == 0 else
                    "UNAVAILABLE" if idx % 3 == 1 else
                    "UNKNOWN"
                )
            return expected[cid]

        with patch("backend.routes.ipfs._check_cid_availability", side_effect=fake_check):
            client = _admin_client()
            try:
                res = client.get("/api/ipfs/files?page=1&page_size=5")
            finally:
                _clear_overrides()
        assert res.status_code == 200
        body = res.json()
        got = {i["cid"]: i["status"] for i in body["items"]}
        assert got == expected

    def test_unknown_is_not_mapped_to_unavailable(self):
        with patch("backend.routes.ipfs._check_cid_availability", return_value="UNKNOWN"):
            client = _admin_client()
            try:
                res = client.get("/api/ipfs/files?page=1&page_size=5")
            finally:
                _clear_overrides()
        assert res.status_code == 200
        assert all(i["status"] == "UNKNOWN" for i in res.json()["items"])


class TestIpfsFilesAvailabilityClassification:
    def test_kubo_200_available(self):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        with patch("backend.routes.ipfs.requests.post", return_value=mock_resp):
            from backend.routes.ipfs import _check_cid_availability
            assert _check_cid_availability("QmValid") == "AVAILABLE"

    def test_kubo_non_200_unavailable(self):
        mock_resp = MagicMock()
        mock_resp.status_code = 500
        with patch("backend.routes.ipfs.requests.post", return_value=mock_resp):
            from backend.routes.ipfs import _check_cid_availability
            assert _check_cid_availability("QmMissing") == "UNAVAILABLE"

    def test_kubo_connection_error_unknown(self):
        with patch("backend.routes.ipfs.requests.post", side_effect=requests.exceptions.ConnectionError("refused")):
            with patch("backend.routes.ipfs.requests.get", side_effect=requests.exceptions.ConnectionError("refused")):
                from backend.routes.ipfs import _check_cid_availability
                assert _check_cid_availability("QmDown") == "UNKNOWN"

    def test_kubo_timeout_unknown(self):
        with patch("backend.routes.ipfs.requests.post", side_effect=requests.exceptions.Timeout("timed out")):
            with patch("backend.routes.ipfs.requests.get", side_effect=requests.exceptions.Timeout("timed out")):
                from backend.routes.ipfs import _check_cid_availability
                assert _check_cid_availability("QmSlow") == "UNKNOWN"


class TestIpfsFilesAuth:
    def test_non_admin_rejected(self):
        client = _non_admin_client()
        try:
            res = client.get("/api/ipfs/files?page=1&page_size=10")
        finally:
            _clear_overrides()
        assert res.status_code == 403, res.text

    def test_no_token_rejected(self):
        client = TestClient(app)
        try:
            res = client.get("/api/ipfs/files?page=1&page_size=10")
        finally:
            _clear_overrides()
        assert res.status_code == 401, res.text
