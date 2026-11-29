"""Kiểm thử các API bổ sung cùng migration 0008: đăng ký, quản lý người dùng, nguồn dữ liệu, sự kiện, nhật ký ETL,
theo dõi nền tảng, khuyến nghị, guest token Superset.

Ca cần CSDL tự bỏ qua khi chưa có DATABASE_URL hoặc chưa chạy migration 0008; dữ liệu thử được xóa lại sau mỗi ca.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
import os
import uuid

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.api import superset as superset_api
from app.api.admin_logs import DaySummary, consecutive_success_days, overall_status
from app.api.insights import build_insights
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


@pytest.fixture()
def db(monkeypatch):
    url = get_settings().database_url or os.environ.get("DATABASE_URL", "")
    if not url:
        pytest.skip("Chưa cấu hình DATABASE_URL")
    try:
        conn = psycopg.connect(url, connect_timeout=3, autocommit=True)
    except psycopg.Error as exc:
        pytest.skip(f"Không kết nối được CSDL: {type(exc).__name__}")
    if not conn.execute("SELECT to_regclass('app.platform_follow') IS NOT NULL").fetchone()[0]:
        conn.close()
        pytest.skip("Chưa chạy migration 0008")
    monkeypatch.setattr(get_settings(), "database_url", url)
    yield conn
    conn.close()


def login(username: str, password: str) -> dict[str, str]:
    response = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


# ---------------------------------------------------------------- hàm thuần
def test_overall_status_rules():
    assert overall_status(["success", "success"]) == "success"
    assert overall_status(["success", "failed"]) == "partial"
    assert overall_status(["failed", "failed"]) == "failed"
    assert overall_status(["dry_run"]) == "dry_run"


def test_consecutive_days_counts_back_from_yesterday_if_today_not_run():
    days = [DaySummary(day=date(2026, 11, d), runs=1, success=1, failed=0, rows_inserted=0) for d in (25, 26, 27, 28)]
    assert consecutive_success_days(days, date(2026, 11, 29)) == 4
    assert consecutive_success_days(days, date(2026, 11, 30)) == 0


def test_build_insights_from_rows():
    month = date(2026, 10, 1)
    rows = {
        "latest": [("ELSA Speak", 96, 27.1), ("VUIHOC", 50, -12.0), ("Busuu", 5, 90.0)],
        "change": [("VUIHOC", 50, -12.0, 60, 10.0)],
        "aspects": [("Pricing", 100, 70), ("Technical", 200, 60)],
        "mismatch": [("ELSA Speak", 100, 9)],
        "alerts": [("Customer Success", 3), (None, 1)],
        "forecast": [("VUIHOC", -20.0, -12.0)],
    }
    keys = [i.key for i in build_insights(rows, month)]
    assert keys == ["xep_hang", "giam_manh", "khia_canh", "lech_pha", "canh_bao_mo", "du_bao"]
    first = build_insights(rows, month)[0]
    assert "ELSA Speak" in first.finding and "Busuu" not in first.finding  # Busuu dưới 30 đánh giá
    assert build_insights(rows, month)[2].department == "Marketing và Kinh doanh"


def test_build_insights_skips_missing_data():
    assert build_insights({}, None) == []


# ---------------------------------------------------------------- đăng ký và người dùng
def test_register_login_and_admin_manage(db):
    name = f"thu_{uuid.uuid4().hex[:8]}"
    try:
        created = client.post("/api/v1/auth/register", json={"username": name, "password": "MatKhau123",
                                                             "email": "thu@example.com"})
        assert created.status_code == 201 and created.json()["role"] == "viewer"
        assert client.post("/api/v1/auth/register", json={"username": name, "password": "MatKhau123"}).status_code == 409
        assert client.post("/api/v1/auth/register",
                           json={"username": "quantri_thu", "password": "MatKhau123"}).status_code == 409
        assert client.post("/api/v1/auth/register", json={"username": name + "x", "password": "chuachuso"}).status_code == 422

        viewer = login(name, "MatKhau123")
        assert client.get("/api/v1/auth/me", headers=viewer).json() == {"username": name, "role": "viewer"}
        assert client.get("/api/v1/users", headers=viewer).status_code == 403

        admin = login("quantri_thu", "MatKhauQuanTri1")
        users = client.get("/api/v1/users", headers=admin).json()
        user_id = next(u["user_id"] for u in users["data"] if u["username"] == name)
        assert {a["username"] for a in users["env_accounts"]} == {"quantri_thu", "nguoixem_thu"}
        assert client.patch(f"/api/v1/users/{user_id}", json={"role": "admin"}, headers=admin).json()["role"] == "admin"
        assert client.patch(f"/api/v1/users/{user_id}", json={"is_active": False}, headers=admin).status_code == 200
        bad = client.post("/api/v1/auth/login", json={"username": name, "password": "MatKhau123"})
        assert bad.status_code == 401  # tài khoản đã khóa
        assert client.post(f"/api/v1/users/{user_id}/password", json={"password": "MoiMoi456"},
                           headers=admin).status_code == 204
    finally:
        db.execute("DELETE FROM app.user_account WHERE username LIKE %s", (name + "%",))


def test_register_can_be_disabled(db, monkeypatch):
    monkeypatch.setenv("AUTH_ALLOW_REGISTER", "false")
    assert client.post("/api/v1/auth/register", json={"username": "abc_def", "password": "MatKhau123"}).status_code == 403


# ---------------------------------------------------------------- nguồn dữ liệu và sự kiện
def test_sources_list_and_toggle(db):
    admin = login("quantri_thu", "MatKhauQuanTri1")
    try:
        listing = client.get("/api/v1/admin/sources", headers=admin).json()
        assert listing["settings_available"] is True
        assert len(listing["data"]) == 9 * 4
        elsa_play = next(r for r in listing["data"] if r["platform_id"] == "ELSA Speak" and r["source"] == "google_play")
        assert elsa_play["records"] > 0 and elsa_play["enabled"] is True
        off = client.patch("/api/v1/admin/sources/ELSA Speak/youtube", json={"enabled": False}, headers=admin)
        assert off.status_code == 200 and off.json()["enabled"] is False and off.json()["updated_by"] == "quantri_thu"
        assert client.patch("/api/v1/admin/sources/Coursera/youtube", json={"enabled": False},
                            headers=admin).status_code == 404
        viewer = login("nguoixem_thu", "MatKhauXem1")
        assert client.get("/api/v1/admin/sources", headers=viewer).status_code == 403
    finally:
        db.execute("DELETE FROM app.source_setting WHERE platform_id = 'ELSA Speak' AND source = 'youtube'")


def test_event_crud(db):
    admin = login("quantri_thu", "MatKhauQuanTri1")
    viewer = login("nguoixem_thu", "MatKhauXem1")
    body = {"event_type": "khuyen_mai", "start_date": "2026-11-20", "end_date": "2026-11-27",
            "description": "Thử: khuyến mãi Black Friday", "platform_name": "elsa speak"}
    created = client.post("/api/v1/events", json=body, headers=admin)
    assert created.status_code == 201
    key = created.json()["event_key"]
    try:
        assert created.json()["platform_name"] == "ELSA Speak"
        assert client.post("/api/v1/events", json=body, headers=viewer).status_code == 403
        listed = client.get("/api/v1/events?platform=ELSA Speak&event_type=khuyen_mai", headers=viewer).json()
        assert any(e["event_key"] == key for e in listed["data"])
        body["end_date"] = "2026-11-01"
        assert client.put(f"/api/v1/events/{key}", json=body, headers=admin).status_code == 422  # kết thúc trước bắt đầu
        body["end_date"] = "2026-11-30"
        assert client.put(f"/api/v1/events/{key}", json=body, headers=admin).json()["end_date"] == "2026-11-30"
        assert client.delete(f"/api/v1/events/{key}", headers=admin).status_code == 204
        assert client.delete(f"/api/v1/events/{key}", headers=admin).status_code == 404
    finally:
        db.execute("DELETE FROM dw.dim_event WHERE event_key = %s", (key,))


# ---------------------------------------------------------------- nhật ký ETL
def test_etl_logs_endpoints(db):
    admin = login("quantri_thu", "MatKhauQuanTri1")
    runs = client.get("/api/v1/admin/etl-runs?limit=5", headers=admin).json()
    assert runs["total"] >= len(runs["data"]) > 0
    assert all(run["steps"] for run in runs["data"])
    summary = client.get("/api/v1/admin/etl-runs/summary?days=30", headers=admin).json()
    assert summary["last_run_at"] and summary["days"]
    quality = client.get("/api/v1/admin/data-quality", headers=admin).json()
    assert isinstance(quality["data"], list)


# ---------------------------------------------------------------- theo dõi nền tảng
def test_follow_crud_and_personal_alerts(db):
    viewer = login("nguoixem_thu", "MatKhauXem1")
    marker = datetime.now(timezone.utc)
    alert_key = db.execute(
        """INSERT INTO dw.fact_alert (time_key, platform_key, metric_name, metric_value, threshold, detected_at, status)
           SELECT 20261101, platform_key, 'share_of_voice_drop', 0.2, 0.1, %s, 'moi'
           FROM dw.dim_platform WHERE platform_name = 'VUIHOC' RETURNING alert_key""", (marker,)).fetchone()[0]
    try:
        assert client.post("/api/v1/me/follows", json={"platform_name": "vuihoc", "min_severity": "thap"},
                           headers=viewer).status_code == 201
        assert client.post("/api/v1/me/follows", json={"platform_name": "VUIHOC"}, headers=viewer).status_code == 409
        assert client.post("/api/v1/me/follows", json={"platform_name": "Coursera"}, headers=viewer).status_code == 404
        assert client.post("/api/v1/me/follows", json={"platform_name": "HOCMAI", "metrics": ["khong_co"]},
                           headers=viewer).status_code == 422
        db.execute("UPDATE app.platform_follow SET last_seen_at = %s - interval '1 minute' WHERE username = 'nguoixem_thu'",
                   (marker,))
        follows = client.get("/api/v1/me/follows", headers=viewer).json()
        assert follows[0]["platform_name"] == "VUIHOC" and follows[0]["unseen_alerts"] >= 1
        mine = client.get("/api/v1/me/alerts", headers=viewer).json()
        assert any(a["alert_key"] == alert_key for a in mine["data"]) and mine["unseen"] >= 1
        # ratio 2.0 -> mức cao; chỉ nhận negative_rate_2w thì cảnh báo này bị lọc
        patched = client.patch("/api/v1/me/follows/VUIHOC", json={"metrics": ["negative_rate_2w"]}, headers=viewer)
        assert patched.json()["metrics"] == ["negative_rate_2w"]
        assert not any(a["alert_key"] == alert_key for a in client.get("/api/v1/me/alerts", headers=viewer).json()["data"])
        assert client.post("/api/v1/me/alerts/seen", headers=viewer).status_code == 204
        assert client.delete("/api/v1/me/follows/VUIHOC", headers=viewer).status_code == 204
        assert client.delete("/api/v1/me/follows/VUIHOC", headers=viewer).status_code == 404
        # người khác không thấy danh sách của người này
        admin = login("quantri_thu", "MatKhauQuanTri1")
        assert client.get("/api/v1/me/follows", headers=admin).json() == []
    finally:
        db.execute("DELETE FROM app.platform_follow WHERE username = 'nguoixem_thu'")
        db.execute("DELETE FROM dw.fact_alert WHERE alert_key = %s", (alert_key,))


def test_insights_endpoint(db):
    viewer = login("nguoixem_thu", "MatKhauXem1")
    out = client.get("/api/v1/insights", headers=viewer).json()
    assert out["month"] and out["data"] and all(i["action"] and i["department"] for i in out["data"])


# ---------------------------------------------------------------- guest token Superset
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
