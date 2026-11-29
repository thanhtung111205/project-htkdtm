"""Kiểm thử nút "Cập nhật dữ liệu" (A1): phân quyền thật bằng JWT, đổi mã từ n8n/etl-runner, không lộ khóa.

Không gọi n8n thật: hàm `_call` được thay bằng bản giả ghi lại yêu cầu.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.api import refresh
from app.core.config import get_settings
from app.core.security import create_access_token
from app.main import app

client = TestClient(app)
TEST_JWT_SECRET = "khoa-kiem-thu-refresh-it-nhat-32-ky-tu"
WEBHOOK_KEY = "khoa-webhook-kiem-thu-0123456789"
RUNNER_TOKEN = "khoa-runner-kiem-thu-0123456789"


@pytest.fixture(autouse=True)
def configured(monkeypatch):
    monkeypatch.setenv("AUTH_JWT_SECRET", TEST_JWT_SECRET)
    settings = get_settings()
    monkeypatch.setattr(settings, "n8n_webhook_key", WEBHOOK_KEY)
    monkeypatch.setattr(settings, "etl_runner_token", RUNNER_TOKEN)
    monkeypatch.setattr(settings, "n8n_refresh_webhook_url", "http://n8n.test/webhook/eduvision-refresh")
    monkeypatch.setattr(settings, "etl_runner_url", "http://runner.test")


def headers(role: str) -> dict[str, str]:
    token, _ = create_access_token({"sub": f"kiem_thu_{role}", "role": role})
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def fake_call(monkeypatch):
    """Thay _call: trả lần lượt các (mã, nội dung) đặt trước và ghi lại yêu cầu đã gửi."""
    calls: list[dict] = []
    responses: list[tuple[int, object]] = []

    def _fake(url, *, method, headers, body, timeout):
        calls.append({"url": url, "method": method, "headers": headers, "body": body})
        result = responses.pop(0)
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(refresh, "_call", _fake)
    return calls, responses


def test_requires_login():
    assert client.post("/api/v1/admin/refresh", json={}).status_code == 401
    assert client.get("/api/v1/admin/refresh/status").status_code == 401


def test_viewer_is_forbidden(fake_call):
    calls, _ = fake_call
    assert client.post("/api/v1/admin/refresh", json={}, headers=headers("viewer")).status_code == 403
    assert client.get("/api/v1/admin/refresh/status", headers=headers("viewer")).status_code == 403
    assert calls == []  # viewer bị chặn trước khi API gọi n8n


def test_admin_start_forwards_to_webhook_with_key(fake_call):
    calls, responses = fake_call
    responses.append((202, {"accepted": True, "http_status": 202, "job_id": "abc123",
                            "status": "running", "started_at": "2026-11-28T15:00:00+00:00"}))
    response = client.post("/api/v1/admin/refresh", json={"only": ["ELSA Speak"], "count": 5, "dry_run": True},
                           headers=headers("admin"))
    assert response.status_code == 202
    assert response.json() == {"job_id": "abc123", "status": "running", "started_at": "2026-11-28T15:00:00+00:00"}
    sent = calls[0]
    assert sent["method"] == "POST" and sent["url"].endswith("/webhook/eduvision-refresh")
    assert sent["headers"]["X-Webhook-Key"] == WEBHOOK_KEY
    assert sent["body"] == {"only": ["ELSA Speak"], "count": 5, "dry_run": True, "skip_collect": False}
    assert WEBHOOK_KEY not in response.text


@pytest.mark.parametrize(
    ("upstream", "expected_code"),
    [
        ((409, {"detail": "đang có một vòng chạy", "job_id": "x1"}), 409),
        ((429, {"detail": "vừa chạy xong, thử lại sau 30 giây", "retry_after": 30}), 429),
        ((422, {"detail": "nền tảng không có trong cấu hình"}), 422),
        ((404, {"message": "webhook not registered"}), 503),
        ((403, "Authorization data is wrong!"), 502),
        ((500, {"message": "lỗi"}), 502),
    ],
)
def test_upstream_codes_are_mapped(fake_call, upstream, expected_code):
    _, responses = fake_call
    responses.append(upstream)
    response = client.post("/api/v1/admin/refresh", json={}, headers=headers("admin"))
    assert response.status_code == expected_code
    if expected_code == 429:
        assert response.json()["retry_after"] == 30


def test_n8n_down_returns_503(fake_call):
    _, responses = fake_call
    responses.append(ConnectionRefusedError("refused"))
    response = client.post("/api/v1/admin/refresh", json={}, headers=headers("admin"))
    assert response.status_code == 503
    assert "n8n" in response.json()["detail"]


def test_missing_webhook_key_returns_503(fake_call, monkeypatch):
    calls, _ = fake_call
    monkeypatch.setattr(get_settings(), "n8n_webhook_key", "")
    assert client.post("/api/v1/admin/refresh", json={}, headers=headers("admin")).status_code == 503
    assert calls == []


@pytest.mark.parametrize("body", [{"count": 0}, {"count": 501}, {"lenh": "rm -rf /"}, {"dry_run": "co"}])
def test_invalid_body_rejected_before_calling_n8n(fake_call, body):
    calls, _ = fake_call
    assert client.post("/api/v1/admin/refresh", json=body, headers=headers("admin")).status_code == 422
    assert calls == []


def test_status_reads_runner_and_trims_output(fake_call):
    calls, responses = fake_call
    long_tail = [f"dòng {i}" for i in range(100)]
    responses.append((200, {"running": False, "current": None,
                            "last_job": {"job_id": "abc", "status": "success", "output_tail": long_tail},
                            "consecutive_days": 3}))
    response = client.get("/api/v1/admin/refresh/status", headers=headers("admin"))
    assert response.status_code == 200
    data = response.json()
    assert data["consecutive_days"] == 3
    assert len(data["last_job"]["output_tail"]) == refresh.OUTPUT_TAIL_MAX
    assert calls[0]["headers"]["X-Runner-Token"] == RUNNER_TOKEN
    assert RUNNER_TOKEN not in response.text


def test_status_runner_down_returns_503(fake_call):
    _, responses = fake_call
    responses.append(TimeoutError("timed out"))
    assert client.get("/api/v1/admin/refresh/status", headers=headers("admin")).status_code == 503
