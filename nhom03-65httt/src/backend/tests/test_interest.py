"""Kiểm thử GET /api/v1/interest (X6): mã HTTP, nền tảng có và không có Wikipedia, ngưỡng đủ mẫu của Sentiment Index."""

from __future__ import annotations

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app

client = TestClient(app)


def test_validation_returns_422():
    assert client.get("/api/v1/interest").status_code == 422
    assert client.get("/api/v1/interest?platform=ELSA&months=0").status_code == 422
    assert client.get("/api/v1/interest?platform=ELSA&months=121").status_code == 422
    assert client.get("/api/v1/interest?platform=ELSA&months=abc").status_code == 422


def test_without_database_returns_503(monkeypatch):
    monkeypatch.setattr(get_settings(), "database_url", "")
    assert client.get("/api/v1/interest?platform=ELSA").status_code == 503


@pytest.fixture()
def db_ready():
    url = get_settings().database_url
    if not url:
        pytest.skip("Chưa cấu hình DATABASE_URL")
    try:
        with psycopg.connect(url, connect_timeout=3) as conn, conn.cursor() as cur:
            cur.execute("SELECT to_regclass('dw.v_interest_monthly') IS NOT NULL")
            if not cur.fetchone()[0]:
                pytest.skip("CSDL chưa có view dw.v_interest_monthly (migration 0008)")
            cur.execute("SELECT count(*) FROM dw.v_interest_monthly")
            if cur.fetchone()[0] == 0:
                pytest.skip("CSDL chưa có dữ liệu Trends, Wikipedia")
    except psycopg.Error:
        pytest.skip("Không kết nối được CSDL cục bộ")


def test_unknown_platform_returns_404(db_ready):
    assert client.get("/api/v1/interest?platform=KHONG_CO_NEN_TANG").status_code == 404


def test_platform_with_wikipedia(db_ready):
    res = client.get("/api/v1/interest?platform=elsa speak&months=24")
    assert res.status_code == 200
    body = res.json()
    assert body["platform"] == "ELSA Speak"
    assert body["trends_available"] and body["wiki_available"] and body["wiki_message"] is None
    assert len(body["data"]) == 24
    months = [p["month"] for p in body["data"]]
    assert months == sorted(months), "dữ liệu phải theo thứ tự tháng tăng dần"
    assert any(p["wiki_views"] is not None for p in body["data"])


def test_platform_without_wikipedia_has_message_not_zero(db_ready):
    res = client.get("/api/v1/interest?platform=VUIHOC&months=12")
    assert res.status_code == 200
    body = res.json()
    assert body["trends_available"] and not body["wiki_available"]
    assert body["wiki_message"]
    assert all(p["wiki_views"] is None for p in body["data"]), "không có Wikipedia thì phải là null, không phải 0"


def test_sentiment_index_hidden_below_review_threshold(db_ready):
    body = client.get("/api/v1/interest?platform=ELSA Speak&months=120").json()
    for point in body["data"]:
        if point["reviews"] is not None and point["reviews"] < 30:
            assert point["sentiment_index"] is None
    assert any(p["sentiment_index"] is not None for p in body["data"])
