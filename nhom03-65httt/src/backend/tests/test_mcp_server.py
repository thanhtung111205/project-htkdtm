"""Kiểm thử máy chủ MCP (X8): bắt tay, liệt kê công cụ, gọi công cụ, lỗi giao thức."""

from __future__ import annotations

import io
import json
from contextlib import contextmanager

from app import mcp_server


class FakeToolBox:
    def run(self, name, args):
        return {"loi": "thiếu tham số"} if name == "forecast" else {"cong_cu": name, "tham_so": args}


@contextmanager
def fake():
    yield FakeToolBox()


def _talk(server, *messages):
    out = io.StringIO()
    mcp_server.serve(server, [m if isinstance(m, str) else json.dumps(m) for m in messages], out)
    return [json.loads(line) for line in out.getvalue().splitlines()]


def test_handshake_list_and_call():
    server = mcp_server.Server(open_toolbox=fake)
    replies = _talk(server,
                    {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
                    {"jsonrpc": "2.0", "method": "notifications/initialized"},
                    {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                    {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "data_coverage", "arguments": {}}})
    assert [r["id"] for r in replies] == [1, 2, 3]
    assert replies[0]["result"]["protocolVersion"] == "2025-06-18"
    names = [t["name"] for t in replies[1]["result"]["tools"]]
    assert len(names) == 13 and "negative_topics" in names and "query_warehouse" in names
    assert all(t["inputSchema"]["type"] == "object" for t in replies[1]["result"]["tools"])
    assert replies[2]["result"]["isError"] is False
    assert json.loads(replies[2]["result"]["content"][0]["text"])["cong_cu"] == "data_coverage"


def test_errors_are_reported_not_raised():
    server = mcp_server.Server(open_toolbox=fake, allow_sql=False)
    replies = _talk(server, "khong phai json", {"jsonrpc": "2.0", "id": 1, "method": "resources/list"},
                    {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "query_warehouse"}},
                    {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "forecast"}})
    assert replies[0]["error"]["code"] == -32700 and replies[1]["error"]["code"] == -32601
    assert replies[2]["result"]["isError"] and replies[3]["result"]["isError"]
