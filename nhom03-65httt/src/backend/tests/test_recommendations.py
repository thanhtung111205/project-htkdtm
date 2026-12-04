"""Kiểm thử GET /api/v1/recommendations (D10)."""

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.security import require_user
from app.main import app
from app.schemas.auth import UserOut

client = TestClient(app)


@pytest.fixture()
def logged_in():
    app.dependency_overrides[require_user] = lambda: UserOut(username="viewer", role="viewer")
    yield
    app.dependency_overrides.pop(require_user, None)


def test_requires_login():
    assert client.get("/api/v1/recommendations").status_code == 401


def test_validation_and_missing_database(logged_in, monkeypatch):
    assert client.get("/api/v1/recommendations?limit=0").status_code == 422
    assert client.get("/api/v1/recommendations?group=khac").status_code == 422
    monkeypatch.setattr(get_settings(), "database_url", "")
    assert client.get("/api/v1/recommendations").status_code == 503


def test_list_is_sorted_by_priority(logged_in):
    if not get_settings().database_url:
        pytest.skip("Chưa cấu hình DATABASE_URL")
    res = client.get("/api/v1/recommendations?limit=50")
    if res.status_code == 503:
        pytest.skip("CSDL chưa sẵn sàng")
    body = res.json()
    scores = [r["priority"] for r in body["data"]]
    assert res.status_code == 200 and scores == sorted(scores, reverse=True)
    assert all(r["insight"] and r["action"] for r in body["data"])
