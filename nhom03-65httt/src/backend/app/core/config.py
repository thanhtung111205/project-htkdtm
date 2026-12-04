"""Cấu hình ứng dụng, đọc từ biến môi trường (hoặc tệp .env khi chạy cục bộ không dùng Docker)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "dev"
    # Ví dụ: postgresql://user:matkhau@localhost:5432/eduvision. Để trống nếu chưa kết nối CSDL.
    database_url: str = ""
    # Đường dẫn tới config/platforms.yml; để trống thì tự tìm ngược lên từ thư mục mã nguồn.
    platforms_file: str = ""
    # Các nguồn được phép gọi API (website), cách nhau bằng dấu phẩy.
    cors_origins: str = "http://localhost:3000,http://localhost:5173"
    # Nhúng Superset bằng guest token (HA5). superset_url: địa chỉ API gọi tới (trong Docker là tên dịch vụ);
    # superset_public_url: địa chỉ trình duyệt mở. Mật khẩu quản trị Superset chỉ ở máy chủ.
    superset_url: str = "http://superset:8088"
    superset_public_url: str = "http://localhost:8088"
    superset_admin_user: str = "admin"
    superset_admin_password: str = ""
    # M1 cảm xúc (T2). auto: PhoBERT nếu có mô hình và thư viện torch, không thì TF-IDF; phobert hoặc tfidf để ép một loại.
    m1_backend: str = "auto"
    # Để trống thì tự tìm models/m1_phobert_sentiment và models/m1_tfidf_lr/model.joblib ngược lên từ mã nguồn.
    m1_model_dir: str = ""
    m1_baseline_path: str = ""
    m1_threads: int = 2
    # Nạp sẵn mô hình M1 ở luồng nền khi API khởi động (tránh lần gọi đầu chờ vài giây). Docker bật, kiểm thử tắt.
    m1_warmup: bool = False
    # Nút "Cập nhật dữ liệu" (A1): API gọi webhook n8n để chạy ETL, đọc tiến độ từ bộ chạy etl-runner.
    # Hai khóa chỉ nằm ở máy chủ, không bao giờ trả xuống trình duyệt. Địa chỉ mặc định là tên dịch vụ trong Docker Compose.
    n8n_refresh_webhook_url: str = "http://n8n:5678/webhook/eduvision-refresh"
    n8n_webhook_key: str = ""
    etl_runner_url: str = "http://etl-runner:8099"
    etl_runner_token: str = ""
    refresh_http_timeout: float = 10.0
    # Chatbot tầng 2 (D7): LLM chọn công cụ truy vấn kho. Khóa chỉ ở máy chủ. Thiếu hết khóa thì chatbot dùng tầng 1.
    # chat_agent: auto (dùng LLM khi có khóa) hoặc off (luôn tầng 1).
    chat_agent: str = "auto"
    chat_sql: bool = True              # cho LLM viết câu SELECT chỉ đọc khi các công cụ có sẵn không đủ (I1)
    llm_providers: str = "gemini,groq,openrouter"
    gemini_api_key: str = ""
    gemini_model: str = ""
    gemini_fallback_model: str = ""
    fallback_ai_api_key: str = ""      # Groq (chuẩn OpenAI)
    fallback_ai_base_url: str = ""
    fallback_ai_model: str = ""
    openrouter_api_key: str = ""
    openrouter_model: str = ""         # chỉ nhận mô hình có hậu tố :free

    def resolve_model_path(self, configured: str, relative: str) -> Path | None:
        """Đường dẫn mô hình M1: theo biến môi trường nếu có, không thì tìm thư mục models/ ngược lên từ mã nguồn."""
        if configured:
            path = Path(configured)
            return path if path.exists() else None
        for parent in Path(__file__).resolve().parents:
            candidate = parent / "models" / relative
            if candidate.exists():
                return candidate
        return None

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    def resolve_platforms_file(self) -> Path | None:
        """Trả về đường dẫn tới platforms.yml, hoặc None nếu không tìm thấy."""
        if self.platforms_file:
            path = Path(self.platforms_file)
            return path if path.is_file() else None
        for parent in Path(__file__).resolve().parents:
            candidate = parent / "config" / "platforms.yml"
            if candidate.is_file():
                return candidate
        return None


@lru_cache
def get_settings() -> Settings:
    return Settings()
