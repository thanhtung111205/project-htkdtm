"""CORS cho website: mọi phương thức mà giao diện gọi phải qua được bước preflight của trình duyệt.

TestClient không tự gửi preflight nên lỗi thiếu phương thức chỉ lộ ra trên trình duyệt; test này gửi preflight thật.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
ORIGIN = "http://localhost:3000"


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/api/v1/alerts"),
        ("POST", "/api/v1/admin/refresh"),
        ("PATCH", "/api/v1/alerts/1/status"),
    ],
)
def test_preflight_allows_methods_used_by_website(method, path):
    response = client.options(path, headers={
        "Origin": ORIGIN,
        "Access-Control-Request-Method": method,
        "Access-Control-Request-Headers": "authorization,content-type",
    })
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == ORIGIN
    assert method in response.headers["access-control-allow-methods"]


def test_preflight_rejects_unknown_origin():
    response = client.options("/api/v1/alerts", headers={
        "Origin": "http://trang-la.example",
        "Access-Control-Request-Method": "GET",
    })
    assert "access-control-allow-origin" not in response.headers
