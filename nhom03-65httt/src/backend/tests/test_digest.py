"""Kiểm thử bản tin tuần (X3): cách tính mức đổi, nội dung email, quyền gọi API."""

from __future__ import annotations

from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app
from app.services import digest

client = TestClient(app)


def test_change_only_when_both_weeks_have_enough_reviews():
    rows = digest.summarize([("A", 100, 100, 30, 10), ("B", 100, 5, 50, 1), ("C", 200, 100, 10, 20)])
    assert [r["platform"] for r in rows] == ["A", "C", "B"]          # tăng tiêu cực nhiều nhất đứng đầu, ít mẫu cuối
    assert rows[0]["change"] == 20.0 and rows[1]["change"] == -15.0
    assert rows[2]["change"] is None and rows[2]["low_sample"]


def test_email_escapes_names_and_states_the_date_range():
    subject, html = digest.render(date(2026, 11, 27), date(2026, 12, 3),
                                  digest.summarize([("<b>X</b>", 40, 40, 4, 2)]), 3)
    assert "27/11" in subject and "03/12/2026" in subject
    assert "<b>X</b>" not in html and "&lt;b&gt;X" in html and "+5,0" in html


def test_api_requires_key_or_admin(monkeypatch):
    monkeypatch.setattr(get_settings(), "n8n_webhook_key", "khoa-dung-dai-du-16-ky-tu")
    monkeypatch.setattr(get_settings(), "database_url", "")
    assert client.get("/api/v1/digest/weekly").status_code == 401
    assert client.get("/api/v1/digest/weekly", headers={"X-Webhook-Key": "sai"}).status_code == 401
    assert client.get("/api/v1/digest/weekly", headers={"X-Webhook-Key": "khoa-dung-dai-du-16-ky-tu"}).status_code == 503


def test_empty_configured_key_never_matches(monkeypatch):
    monkeypatch.setattr(get_settings(), "n8n_webhook_key", "")
    assert client.get("/api/v1/digest/weekly", headers={"X-Webhook-Key": ""}).status_code == 401


def test_real_warehouse_digest():
    if not get_settings().database_url or not get_settings().n8n_webhook_key:
        pytest.skip("Cần DATABASE_URL và N8N_WEBHOOK_KEY")
    res = client.get("/api/v1/digest/weekly", headers={"X-Webhook-Key": get_settings().n8n_webhook_key})
    if res.status_code in (404, 503):
        pytest.skip("CSDL chưa sẵn sàng")
    body = res.json()
    assert res.status_code == 200 and body["platforms"] and "<table" in body["html"]
