# Máy chủ MCP của EduVision BI

Máy chủ MCP cho phép một ứng dụng AI hỗ trợ MCP (ví dụ Claude Desktop) gọi các công cụ truy vấn kho của chatbot.
Máy chủ **chỉ đọc**, chạy qua stdio, không mở cổng mạng.

## Cách nối

Hệ thống đang chạy bằng Docker Compose, rồi thêm vào cấu hình MCP của ứng dụng khách:

```json
{
  "mcpServers": {
    "eduvision-bi": {
      "command": "docker",
      "args": ["exec", "-i", "eduvision-api", "python", "-m", "app.mcp_server"]
    }
  }
}
```

## Công cụ

Mười một công cụ của chatbot (phạm vi dữ liệu, chỉ số, xếp hạng, xu hướng, so sánh nhóm, dự báo, cảnh báo, sự kiện,
báo chí, khía cạnh, giải thích chỉ số) và `query_warehouse` (một câu SELECT trên schema `dw`).

## Giới hạn an toàn

- Kết nối ở chế độ chỉ đọc, mỗi câu tối đa 5 giây.
- `query_warehouse` được kiểm trước khi chạy, chạy bằng vai trò `chatbot_ro` (chỉ `SELECT` trên `dw`), tối đa 200 dòng.
- Không đọc được văn bản đánh giá, tài khoản hay cấu hình. Đặt `CHAT_SQL=false` để tắt `query_warehouse`.
- Ai chạy được lệnh `docker exec` trên máy thì dùng được máy chủ này; không đưa ra mạng ngoài.

## Thử nhanh

```bash
printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"data_coverage","arguments":{}}}' \
  | docker exec -i eduvision-api python -m app.mcp_server
```
