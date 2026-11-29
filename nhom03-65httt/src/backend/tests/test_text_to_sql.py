"""Kiểm thử chatbot tầng 2 (Text-to-SQL chỉ đọc): bộ kiểm câu lệnh, vai trò chatbot_ro, luồng trả lời với LLM giả."""

from __future__ import annotations

import os

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.security import require_user
from app.main import app
from app.schemas.auth import UserOut
from app.services import text_to_sql as t2s


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT platform_name, sum(new_review_count) FROM dw.v_platform_month GROUP BY 1",
        "WITH m AS (SELECT * FROM dw.v_platform_month) SELECT m.platform_name FROM m",
        "SELECT p.platform_name, f.forecast_value FROM dw.fact_forecast f JOIN dw.dim_platform p USING (platform_key)",
        "SELECT 'delete; drop' AS chu FROM dw.dim_platform",  # từ khóa nằm trong chuỗi thì không tính
    ],
)
def test_validate_accepts_read_only_dw_queries(sql):
    assert t2s.validate_sql(sql) == sql


@pytest.mark.parametrize(
    ("sql", "reason"),
    [
        ("DELETE FROM dw.fact_alert", "chỉ cho phép SELECT"),
        ("SELECT 1; DROP TABLE dw.fact_alert", "không được phép"),
        ("SELECT text FROM clean.review_text", "chỉ được đọc schema dw"),
        ("SELECT * FROM app.user_account", "chỉ được đọc schema dw"),
        ("SELECT * FROM information_schema.tables", "chỉ được đọc schema dw"),
        ("SELECT pg_sleep(10)", "không được phép"),
        ("SELECT * INTO dw.x FROM dw.dim_platform", "không được phép"),
        ("SELECT 1 -- ghi chú", "chú thích"),
        ('SELECT * FROM "clean"."review_text"', "ngoặc kép"),
        ("WITH x AS (UPDATE dw.fact_alert SET status='moi' RETURNING 1) SELECT * FROM x", "không được phép"),
    ],
)
def test_validate_rejects_unsafe(sql, reason):
    with pytest.raises(t2s.UnsafeSql, match=reason):
        t2s.validate_sql(sql)


def test_extract_sql_from_block_and_unsupported():
    assert t2s.extract_sql("```sql\nSELECT 1;\n```") == "SELECT 1"
    assert t2s.extract_sql("KHONG_HO_TRO") is None


@pytest.fixture()
def conn():
    url = get_settings().database_url or os.environ.get("DATABASE_URL", "")
    if not url:
        pytest.skip("Chưa cấu hình DATABASE_URL")
    try:
        connection = psycopg.connect(url, connect_timeout=3)
    except psycopg.Error as exc:
        pytest.skip(f"Không kết nối được CSDL: {type(exc).__name__}")
    if not connection.execute("SELECT 1 FROM pg_roles WHERE rolname = 'chatbot_ro'").fetchone():
        connection.close()
        pytest.skip("Chưa chạy migration 0008 (vai trò chatbot_ro)")
    yield connection
    connection.close()


def test_role_can_read_dw(conn):
    rows = t2s.run_readonly(conn, "SELECT count(*) AS n FROM dw.dim_platform", 3000, 10)
    assert rows[0]["n"] >= 1


def test_role_cannot_read_review_text_even_if_validator_bypassed(conn):
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        t2s.run_readonly(conn, "SELECT text FROM clean.review_text", 3000, 10)


def test_role_cannot_write_even_if_validator_bypassed(conn):
    with pytest.raises(psycopg.Error):
        t2s.run_readonly(conn, "SELECT * FROM dw.fact_alert", 3000, 10) and None
        conn.execute("SET ROLE chatbot_ro")
        conn.execute("DELETE FROM dw.fact_alert WHERE false")
    conn.rollback()


def test_row_limit_and_timeout(conn):
    rows = t2s.run_readonly(conn, "SELECT g FROM generate_series(1, 1000) g", 3000, 7)
    assert len(rows) == 7
    with pytest.raises(psycopg.errors.QueryCanceled):
        t2s.run_readonly(conn, "SELECT count(*) FROM generate_series(1, 100000000) g", 100, 10)


def test_answer_flow_with_fake_llm(conn):
    calls = []

    def fake(prompt):
        calls.append(prompt)
        if "Câu hỏi:" in prompt and "Kết quả" not in prompt:
            return "```sql\nSELECT platform_name AS nen_tang FROM dw.dim_platform ORDER BY 1 LIMIT 3\n```"
        return "Có 3 nền tảng đầu theo thứ tự chữ cái."

    out = t2s.TextToSql(conn, fake).answer("liệt kê 3 nền tảng")
    assert out.supported and len(out.data) == 3 and "nen_tang" in out.data[0]
    assert "dw.v_platform_month" in calls[0]  # lời nhắc có mô tả schema
    assert "Text-to-SQL chỉ đọc" in out.answer


def test_answer_refuses_unsafe_generated_sql(conn):
    out = t2s.TextToSql(conn, lambda p: "```sql\nSELECT text FROM clean.review_text\n```").answer("đọc nội dung")
    assert not out.supported and "an toàn" in out.answer and out.data == []


def test_chat_endpoint_uses_tier2_only_for_unknown(monkeypatch, conn):
    monkeypatch.setattr(get_settings(), "gemini_api_key", "khoa-gia")
    monkeypatch.setattr(t2s, "gemini_generate", lambda *a, **k: "KHONG_HO_TRO")
    import app.api.chat as chat_api

    monkeypatch.setattr(chat_api, "gemini_generate", lambda *a, **k: "KHONG_HO_TRO")
    app.dependency_overrides[require_user] = lambda: UserOut(username="kiem_thu", role="viewer")
    try:
        client = TestClient(app)
        known = client.post("/api/v1/chat", json={"question": "Sentiment Index được tính như thế nào?"}).json()
        assert known["mode"] == "truy_van_tham_so"
        unknown = client.post("/api/v1/chat", json={"question": "con mèo của tôi tên gì"}).json()
        assert unknown["mode"] == "text_to_sql" and unknown["intent"] == "unknown"
    finally:
        app.dependency_overrides.pop(require_user, None)
