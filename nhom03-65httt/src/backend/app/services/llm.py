"""Gọi LLM theo chuẩn OpenAI Chat Completions, có chuỗi nhà cung cấp dự phòng (T6 tầng 2, D7).

Gemini, Groq và OpenRouter đều có điểm cuối tương thích OpenAI, nên dùng chung một hàm gọi. Thứ tự lấy từ
LLM_PROVIDERS (mặc định "gemini,groq,openrouter"); khóa đọc từ biến môi trường, không ghi trong mã.

Khi một bên trả 429 (hết hạn mức), 5xx (quá tải) hoặc quá thời gian chờ, bên đó bị "nghỉ" COOLDOWN_SECONDS và
chuyển sang bên kế tiếp. Hết bên để thử thì ném LLMUnavailable để chatbot lùi về tầng 1 (truy vấn có tham số).
Chỉ dùng thư viện chuẩn (urllib) để ảnh API không phải cài thêm gói.
"""

from __future__ import annotations

import json
import socket
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable

COOLDOWN_SECONDS = 60.0
REQUEST_TIMEOUT = 20.0
RETRYABLE_STATUS = {408, 409, 425, 429, 500, 502, 503, 504}

GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai"
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"


@dataclass(frozen=True)
class Provider:
    name: str        # nhãn hiển thị, ví dụ "gemini:gemini-flash-latest"
    base_url: str
    api_key: str
    model: str


class LLMError(RuntimeError):
    """Một nhà cung cấp lỗi. retryable=True nghĩa là nên chuyển bên kế tiếp và cho bên này nghỉ."""

    def __init__(self, message: str, *, retryable: bool) -> None:
        super().__init__(message)
        self.retryable = retryable


class LLMUnavailable(RuntimeError):
    """Mọi nhà cung cấp đều lỗi hoặc đang nghỉ, hoặc chưa cấu hình khóa nào."""


# Hàm vận chuyển: (url, headers, body) -> JSON trả về. Tách ra để kiểm thử không gọi mạng.
Transport = Callable[[str, dict[str, str], dict[str, Any], float], dict[str, Any]]


def urllib_transport(url: str, headers: dict[str, str], body: dict[str, Any], timeout: float) -> dict[str, Any]:
    request = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 (URL cấu hình cố định https)
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        # Không đưa nội dung phản hồi vào thông báo: có thể lẫn thông tin tài khoản.
        raise LLMError(f"HTTP {exc.code}", retryable=exc.code in RETRYABLE_STATUS) from None
    except (urllib.error.URLError, socket.timeout, TimeoutError) as exc:
        raise LLMError(f"không kết nối được ({type(exc).__name__})", retryable=True) from None
    except json.JSONDecodeError:
        raise LLMError("phản hồi không phải JSON", retryable=True) from None


def providers_from_settings(settings: Any) -> list[Provider]:
    """Dựng danh sách theo LLM_PROVIDERS. Bên thiếu khóa hoặc thiếu tên mô hình bị bỏ qua (không lỗi)."""
    order = [p.strip().lower() for p in (getattr(settings, "llm_providers", "") or "gemini,groq,openrouter").split(",")]
    result: list[Provider] = []
    for name in order:
        if name == "gemini" and settings.gemini_api_key:
            for model in dict.fromkeys(m for m in (settings.gemini_model, settings.gemini_fallback_model) if m):
                result.append(Provider(f"gemini:{model}", GEMINI_BASE_URL, settings.gemini_api_key, model))
        elif name == "groq" and settings.fallback_ai_api_key and settings.fallback_ai_base_url and settings.fallback_ai_model:
            result.append(Provider(f"groq:{settings.fallback_ai_model}", settings.fallback_ai_base_url.rstrip("/"),
                                   settings.fallback_ai_api_key, settings.fallback_ai_model))
        elif name == "openrouter" and settings.openrouter_api_key and settings.openrouter_model:
            # Chỉ dùng mô hình miễn phí (hậu tố :free) để không phát sinh chi phí.
            if settings.openrouter_model.endswith(":free") or settings.openrouter_model == "openrouter/free":
                result.append(Provider(f"openrouter:{settings.openrouter_model}", OPENROUTER_BASE_URL,
                                       settings.openrouter_api_key, settings.openrouter_model))
    return result


class LLMChain:
    """Gọi lần lượt các nhà cung cấp. Trạng thái nghỉ dùng chung trong tiến trình (biến lớp)."""

    _cooldown_until: dict[str, float] = {}

    def __init__(self, providers: list[Provider], transport: Transport = urllib_transport,
                 clock: Callable[[], float] = time.monotonic, timeout: float = REQUEST_TIMEOUT) -> None:
        self.providers = providers
        self.transport = transport
        self.clock = clock
        self.timeout = timeout

    @property
    def configured(self) -> bool:
        return bool(self.providers)

    def chat(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None = None,
             deadline: float | None = None) -> tuple[dict[str, Any], str]:
        """Trả (message của assistant, tên nhà cung cấp đã trả lời).

        deadline: mốc thời gian (theo clock) phải xong; quá mốc thì không thử bên nào nữa, để người dùng không chờ lâu.
        """
        errors: list[str] = []
        for provider in self.providers:
            now = self.clock()
            if deadline is not None and now >= deadline - 1:
                errors.append("hết thời gian chờ")
                break
            if self._cooldown_until.get(provider.name, 0.0) > now:
                errors.append(f"{provider.name}: đang nghỉ")
                continue
            timeout = self.timeout if deadline is None else max(1.0, min(self.timeout, deadline - now))
            body: dict[str, Any] = {"model": provider.model, "messages": messages, "temperature": 0}
            if tools:
                body["tools"] = tools
                body["tool_choice"] = "auto"
            # User-Agent riêng: Cloudflare trước Groq và OpenRouter chặn User-Agent mặc định "Python-urllib" (HTTP 403).
            headers = {"Content-Type": "application/json", "Authorization": f"Bearer {provider.api_key}",
                       "User-Agent": "EduVisionBI-chatbot/1.0"}
            try:
                data = self.transport(f"{provider.base_url}/chat/completions", headers, body, timeout)
                message = data["choices"][0]["message"]
            except LLMError as exc:
                errors.append(f"{provider.name}: {exc}")
                if exc.retryable:
                    self._cooldown_until[provider.name] = self.clock() + COOLDOWN_SECONDS
                continue
            except (KeyError, IndexError, TypeError):
                errors.append(f"{provider.name}: phản hồi sai định dạng")
                continue
            return message, provider.name
        raise LLMUnavailable("; ".join(errors) or "chưa cấu hình nhà cung cấp LLM nào")

    @classmethod
    def reset_cooldown(cls) -> None:
        cls._cooldown_until.clear()
