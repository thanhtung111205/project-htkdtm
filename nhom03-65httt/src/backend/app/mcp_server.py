"""Máy chủ MCP (X8) bọc các công cụ chatbot để ứng dụng AI khác hỏi số liệu của kho. Giao thức JSON-RPC 2.0 qua stdio.

Chỉ đọc: dùng lại đúng ToolBox của chatbot (truy vấn có tham số) và công cụ query_warehouse (SELECT kiểm trước, vai trò
chatbot_ro). Không mở cổng mạng, không cần thêm thư viện. Chạy trong container API:

    docker exec -i eduvision-api python -m app.mcp_server

Cách nối từ ứng dụng khách: docs/mcp.md.
"""

from __future__ import annotations

import json
import sys
from contextlib import contextmanager
from datetime import date
from typing import Any, Callable, Iterator

import psycopg

from app.core.config import get_settings
from app.services.chat_agent import SQL_TOOL, TOOLS, ToolBox
from app.services.chatbot import Store
from app.services.text_to_sql import UnsafeSql

PROTOCOL_VERSION = "2024-11-05"
SERVER_INFO = {"name": "eduvision-bi", "version": "1.0.0"}


def tool_list(allow_sql: bool) -> list[dict[str, Any]]:
    tools = [*TOOLS, SQL_TOOL] if allow_sql else TOOLS
    return [{"name": t["function"]["name"], "description": t["function"]["description"],
             "inputSchema": t["function"]["parameters"]} for t in tools]


@contextmanager
def warehouse() -> Iterator[ToolBox]:
    url = get_settings().database_url
    if not url:
        raise RuntimeError("Chưa cấu hình DATABASE_URL")
    with psycopg.connect(url, connect_timeout=3, options="-c statement_timeout=5000") as conn:
        conn.read_only = True
        store = Store(conn)
        latest_complete, latest_data = store.month_bounds(date.today())
        yield ToolBox(store, latest_complete, latest_data)


class Server:
    def __init__(self, open_toolbox: Callable = warehouse, allow_sql: bool = True) -> None:
        self.open_toolbox = open_toolbox
        self.allow_sql = allow_sql

    def call_tool(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        if name not in {t["name"] for t in tool_list(self.allow_sql)}:
            return {"isError": True, "content": [{"type": "text", "text": f"Không có công cụ {name}"}]}
        try:
            with self.open_toolbox() as toolbox:
                output = toolbox.run(name, args)
        except (UnsafeSql, RuntimeError, psycopg.Error) as exc:
            # Lỗi CSDL chỉ trả tên loại, không lộ chuỗi kết nối.
            reason = type(exc).__name__ if isinstance(exc, psycopg.Error) else str(exc)
            return {"isError": True, "content": [{"type": "text", "text": reason}]}
        return {"isError": "loi" in output,
                "content": [{"type": "text", "text": json.dumps(output, ensure_ascii=False, default=str)}]}

    def handle(self, message: dict[str, Any]) -> dict[str, Any] | None:
        method, ident = message.get("method"), message.get("id")
        if ident is None:                       # thông báo (notifications/...) không cần trả lời
            return None
        params = message.get("params") or {}
        if method == "initialize":
            result: dict[str, Any] = {"protocolVersion": params.get("protocolVersion") or PROTOCOL_VERSION,
                                      "capabilities": {"tools": {}}, "serverInfo": SERVER_INFO}
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = {"tools": tool_list(self.allow_sql)}
        elif method == "tools/call":
            args = params.get("arguments")
            result = self.call_tool(str(params.get("name")), args if isinstance(args, dict) else {})
        else:
            return {"jsonrpc": "2.0", "id": ident, "error": {"code": -32601, "message": f"Không hỗ trợ {method}"}}
        return {"jsonrpc": "2.0", "id": ident, "result": result}


def serve(server: Server, lines, out) -> None:
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
            if not isinstance(message, dict):
                raise ValueError
        except ValueError:
            reply: dict[str, Any] | None = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "JSON không hợp lệ"}}
        else:
            reply = server.handle(message)
        if reply is not None:
            out.write(json.dumps(reply, ensure_ascii=False) + "\n")
            out.flush()


def main() -> int:
    for stream in (sys.stdin, sys.stdout):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    serve(Server(allow_sql=get_settings().chat_sql), sys.stdin, sys.stdout)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
