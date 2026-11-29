"""Cấu hình Superset cho EduVision BI. Mọi giá trị bí mật lấy từ biến môi trường (docker-compose, .env), không viết cứng."""

import os


def _required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(
            f"Thiếu biến môi trường {name}. Đặt trong tệp .env (xem .env.example), không ghi vào mã."
        )
    return value


# Khóa bí mật của Superset (mã hóa mật khẩu kết nối, phiên đăng nhập). Bắt buộc, không có giá trị mặc định.
SECRET_KEY = _required("SUPERSET_SECRET_KEY")

# Metadata của Superset (người dùng, dataset, dashboard) lưu SQLite trong volume Docker: đủ cho học tập và demo.
# Dữ liệu phân tích nằm ở PostgreSQL (schema dw), Superset chỉ đọc qua tài khoản chỉ đọc.
SQLALCHEMY_DATABASE_URI = "sqlite:////app/superset_home/superset.db"

# Nhúng dashboard vào website bằng guest token (HA5): API backend xin token tại /api/v1/security/guest_token/,
# website dùng @superset-ui/embedded-sdk. Vai trò khách EmbedViewer do setup_embedded.py tạo (Gamma + đọc dataset).
# Bật Jinja trong dataset SQL để dùng biến lọc thời gian from_dttm, to_dttm (dashboard 5 và 6, queries/d5_*, d6_*).
FEATURE_FLAGS = {"EMBEDDED_SUPERSET": True, "ENABLE_TEMPLATE_PROCESSING": True, "DRILL_BY": True, "DRILL_TO_DETAIL": True}
GUEST_TOKEN_JWT_SECRET = _required("SUPERSET_GUEST_TOKEN_SECRET")
GUEST_ROLE_NAME = "EmbedViewer"
GUEST_TOKEN_JWT_EXP_SECONDS = 300  # token ngắn hạn; SDK tự xin lại qua API backend

# Cho phép website (Vite dev, cổng 3000) nhúng dashboard bằng iframe: giữ nguyên CSP mặc định của Superset,
# chỉ thêm frame-ancestors; bỏ X-Frame-Options SAMEORIGIN vì cổng 3000 và 8088 là hai origin khác nhau.
# Thêm origin khác (ví dụ khi deploy) qua biến SUPERSET_FRAME_ANCESTORS, cách nhau dấu phẩy.
_FRAME_ANCESTORS = [
    origin.strip()
    for origin in os.environ.get(
        "SUPERSET_FRAME_ANCESTORS", "http://localhost:3000,http://127.0.0.1:3000"
    ).split(",")
    if origin.strip()
]
TALISMAN_CONFIG = {
    "content_security_policy": {
        "base-uri": ["'self'"],
        "default-src": ["'self'"],
        "img-src": ["'self'", "blob:", "data:", "https://apachesuperset.gateway.scarf.sh", "https://static.scarf.sh/"],
        "worker-src": ["'self'", "blob:"],
        "connect-src": ["'self'", "https://api.mapbox.com", "https://events.mapbox.com"],
        "object-src": "'none'",
        "style-src": ["'self'", "'unsafe-inline'"],
        "script-src": ["'self'", "'strict-dynamic'"],
        "frame-ancestors": ["'self'", *_FRAME_ANCESTORS],
    },
    "content_security_policy_nonce_in": ["script-src"],
    "frame_options": None,
    "force_https": False,
    "session_cookie_secure": False,
}

# Không gửi thống kê ẩn danh và không bật CSRF-exempt: giữ mặc định an toàn.
SUPERSET_WEBSERVER_TIMEOUT = 120
ROW_LIMIT = 50000
