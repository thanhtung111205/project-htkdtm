"""Kiểm thử phản hồi nhãn AI (X2): đăng nhập, kiểm tra đầu vào, ghi lại không nhân dòng, nhãn bịa bị từ chối."""

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.security import require_user
from app.main import app
from app.schemas.auth import UserOut

client = TestClient(app)
USER = "kiem_thu_phan_hoi"


@pytest.fixture()
def logged_in():
    app.dependency_overrides[require_user] = lambda: UserOut(username=USER, role="viewer")
    yield
    app.dependency_overrides.pop(require_user, None)


def test_requires_login():
    assert client.post("/api/v1/feedback", json={}).status_code == 401
    assert client.get("/api/v1/feedback/summary").status_code == 401


def test_validation_and_missing_database(logged_in, monkeypatch):
    assert client.post("/api/v1/feedback", json={"review_key": 0, "label_type": "sentiment", "label_value": "x", "agree": True}).status_code == 422
    assert client.post("/api/v1/feedback", json={"review_key": 1, "label_type": "khac", "label_value": "x", "agree": True}).status_code == 422
    assert client.get("/api/v1/feedback/mine").json() == []
    monkeypatch.setattr(get_settings(), "database_url", "")
    assert client.get("/api/v1/feedback/summary").status_code == 503


@pytest.fixture()
def labelled():
    url = get_settings().database_url
    if not url:
        pytest.skip("Chưa cấu hình DATABASE_URL")
    try:
        with psycopg.connect(url, connect_timeout=3) as conn:
            if not conn.execute("SELECT to_regclass('app.review_feedback') IS NOT NULL").fetchone()[0]:
                pytest.skip("Chưa chạy migration 0011")
            row = conn.execute("SELECT review_key, sentiment_label FROM dw.fact_review_sentiment LIMIT 1").fetchone()
    except psycopg.Error:
        pytest.skip("Không kết nối được CSDL")
    if row is None:
        pytest.skip("Chưa có nhãn M1")
    yield row
    with psycopg.connect(url) as conn:
        conn.execute("DELETE FROM app.review_feedback WHERE username = %s", (USER,))


def test_press_again_updates_instead_of_adding(logged_in, labelled):
    key, label = labelled
    body = {"review_key": key, "label_type": "sentiment", "label_value": label, "agree": True}
    assert client.post("/api/v1/feedback", json=body).status_code == 200
    assert client.post("/api/v1/feedback", json={**body, "agree": False}).status_code == 200
    mine = client.get(f"/api/v1/feedback/mine?review_key={key}").json()
    assert len(mine) == 1 and mine[0]["agree"] is False and mine[0]["model_name"].startswith("M1")
    summary = client.get("/api/v1/feedback/summary").json()
    assert summary["total"] >= 1 and 0 <= summary["agree_rate"] <= 1
    assert client.post("/api/v1/feedback", json={**body, "label_value": "nhan_bia"}).status_code == 404
