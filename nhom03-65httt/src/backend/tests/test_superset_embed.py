"""Kiểm thử API cấp guest token Superset (HA5) để website nhúng dashboard theo vai trò.

Không gọi Superset thật: client Superset được thay bằng bản giả qua dependency override.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.api import superset as superset_api
from app.core.config import get_settings
from app.main import app

client = TestClient(app)
SECRET = "khoa-ky-jwt-chi-dung-cho-kiem-thu-du-32-ky-tu"


@pytest.fixture(autouse=True)
def auth_env(monkeypatch):
    monkeypatch.setenv("AUTH_JWT_SECRET", SECRET)
    monkeypatch.setenv("AUTH_ADMIN_USER", "quantri_thu")
    monkeypatch.setenv("AUTH_ADMIN_PASSWORD", "MatKhauQuanTri1")
    monkeypatch.setenv("AUTH_VIEWER_USER", "nguoixem_thu")
    monkeypatch.setenv("AUTH_VIEWER_PASSWORD", "MatKhauXem1")


def login(username: str, password: str) -> dict[str, str]:
    response = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


class FakeSuperset:
    base_url = "http://superset:8088"

    def guest_token(self, slug, username):
        return "uuid-" + slug, f"token-for-{username}"


def test_guest_token_requires_login_and_known_slug():
    app.dependency_overrides[superset_api.get_client] = lambda: FakeSuperset()
    try:
        assert client.get("/api/v1/superset/guest-token?slug=tong-quan-bhi").status_code == 401
        viewer = login("nguoixem_thu", "MatKhauXem1")
        ok = client.get("/api/v1/superset/guest-token?slug=tong-quan-bhi", headers=viewer).json()
        assert ok == {"slug": "tong-quan-bhi", "embedded_id": "uuid-tong-quan-bhi", "token": "token-for-nguoixem_thu",
                      "superset_domain": get_settings().superset_public_url}
        assert client.get("/api/v1/superset/guest-token?slug=khong-co", headers=viewer).status_code == 404
    finally:
        app.dependency_overrides.pop(superset_api.get_client, None)


def test_guest_token_503_without_superset_password(monkeypatch):
    monkeypatch.setattr(get_settings(), "superset_admin_password", "")
    viewer = login("nguoixem_thu", "MatKhauXem1")
    assert client.get("/api/v1/superset/guest-token?slug=tong-quan-bhi", headers=viewer).status_code == 503
