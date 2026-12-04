"""Kiểm thử Text-to-SQL chỉ đọc (I1): bộ kiểm câu lệnh, công cụ query_warehouse trong agent, vai trò chatbot_ro."""

from __future__ import annotations

import psycopg
import pytest

from app.core.config import get_settings
from app.services import chat_agent as ca
from app.services import text_to_sql as t2s
from test_chat_agent import FakeStore, TODAY


@pytest.mark.parametrize("sql", [
    "SELECT platform_name, sum(new_review_count) FROM dw.v_platform_month GROUP BY 1",
    "WITH m AS (SELECT * FROM dw.v_platform_month) SELECT m.platform_name FROM m",
    "SELECT 'delete; drop' AS chu FROM dw.dim_platform",
    "SELECT platform_name FROM dw.dim_platform WHERE platform_name LIKE 'E%'",
])
def test_validate_accepts_read_only_dw_queries(sql):
    assert t2s.validate_sql(sql + ";") == sql


@pytest.mark.parametrize(("sql", "reason"), [
    ("DELETE FROM dw.fact_alert", "chỉ cho phép SELECT"),
    ("SELECT 1; DROP TABLE dw.fact_alert", "không được phép"),
    ("SELECT text FROM clean.review_text", "chỉ được đọc schema dw"),
    ("SELECT * FROM app.user_account", "chỉ được đọc schema dw"),
    ("SELECT * FROM information_schema.tables", "chỉ được đọc schema dw"),
    ("SELECT pg_sleep(10)", "không được phép"),
    ("SELECT query_to_xml('select 1', true, true, '')", "không được phép"),
    ("SELECT * INTO dw.x FROM dw.dim_platform", "không được phép"),
    ("SELECT 1 -- ghi chú", "chú thích"),
    ('SELECT * FROM "clean"."review_text"', "ngoặc kép"),
    ("WITH x AS (UPDATE dw.fact_alert SET status='moi' RETURNING 1) SELECT * FROM x", "không được phép"),
    ("", "rỗng"),
])
def test_validate_rejects_unsafe(sql, reason):
    with pytest.raises(t2s.UnsafeSql, match=reason):
        t2s.validate_sql(sql)


class ScriptedChain:
    """LLM giả: trả lần lượt các thông điệp đã soạn."""

    configured = True

    def __init__(self, *messages):
        self.messages, self.tools_seen = list(messages), []

    def clock(self):
        return 0.0

    def chat(self, _messages, tools, deadline=None):
        self.tools_seen.append([t["function"]["name"] for t in tools or []])
        return self.messages.pop(0), "gia:mo-hinh"


def _call(sql):
    return {"content": "", "tool_calls": [{"id": "c1", "function": {"name": "query_warehouse",
                                                                    "arguments": '{"sql": "%s"}' % sql}}]}


def test_agent_runs_sql_tool_and_returns_the_query(monkeypatch):
    ran = {}

    def fake_run(conn, sql, *a, **k):
        ran["sql"] = sql
        return [{"thu": 7, "so_danh_gia": 5120}]

    monkeypatch.setattr(ca, "run_readonly", fake_run)
    store = FakeStore()
    store.conn = object()
    sql = "SELECT day_of_week AS thu, count(*) AS so_danh_gia FROM dw.v_review_filter GROUP BY 1"
    chain = ScriptedChain(_call(sql), {"content": "Thứ 7 có 5.120 đánh giá."})
    result = ca.ChatAgent(store, chain, today=TODAY, allow_sql=True).answer("Thứ nào nhiều đánh giá nhất?")
    assert result.mode == "agent_llm" and result.sql == sql and ran["sql"] == sql
    assert "query_warehouse" in chain.tools_seen[0]


def test_sql_tool_is_hidden_and_refused_when_disabled(monkeypatch):
    monkeypatch.setattr(ca, "run_readonly", lambda *a, **k: pytest.fail("không được chạy SQL khi đang tắt"))
    chain = ScriptedChain(_call("SELECT 1"), {"content": "Hệ thống chưa có số liệu đó."})
    result = ca.ChatAgent(FakeStore(), chain, today=TODAY).answer("Câu ngoài công cụ")
    assert "query_warehouse" not in chain.tools_seen[0] and result.sql is None


def test_unsafe_sql_from_llm_is_not_executed(monkeypatch):
    monkeypatch.setattr(ca, "run_readonly", lambda *a, **k: pytest.fail("câu không an toàn không được chạy"))
    chain = ScriptedChain(_call("SELECT text FROM clean.review_text"), {"content": "Tôi không đọc được dữ liệu đó."})
    result = ca.ChatAgent(FakeStore(), chain, today=TODAY, allow_sql=True).answer("Cho xem nội dung đánh giá")
    assert result.sql is None


@pytest.fixture()
def conn():
    url = get_settings().database_url
    if not url:
        pytest.skip("Chưa cấu hình DATABASE_URL")
    try:
        connection = psycopg.connect(url, connect_timeout=3)
    except psycopg.Error:
        pytest.skip("Không kết nối được CSDL")
    if not connection.execute("SELECT 1 FROM pg_roles WHERE rolname = 'chatbot_ro'").fetchone():
        connection.close()
        pytest.skip("Chưa chạy migration 0009 (vai trò chatbot_ro)")
    yield connection
    connection.close()


def test_role_reads_dw_and_keeps_percent_signs(conn):
    rows = t2s.run_readonly(conn, "SELECT count(*) AS n FROM dw.dim_platform WHERE platform_name LIKE 'E%'")
    assert rows[0]["n"] >= 1


def test_role_cannot_read_review_text_even_if_validator_is_bypassed(conn):
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        t2s.run_readonly(conn, "SELECT text FROM clean.review_text")


def test_row_limit_applies(conn):
    assert len(t2s.run_readonly(conn, "SELECT generate_series(1, 1000) AS i")) == t2s.ROW_LIMIT
