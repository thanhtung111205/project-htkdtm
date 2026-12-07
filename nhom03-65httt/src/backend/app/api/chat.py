"""POST /api/v1/chat: chatbot hỏi đáp trên số liệu.

Tầng 2 (D7, app/services/chat_agent.py): LLM chọn công cụ truy vấn kho, có chuỗi dự phòng Gemini, Groq, OpenRouter.
Tầng 1 (app/services/chatbot.py): truy vấn có tham số, dùng khi chưa có khóa LLM, LLM lỗi, hoặc câu trả lời LLM có số
không truy được nguồn.

Cần đăng nhập (Viewer hoặc Admin). Kết nối CSDL ở chế độ chỉ đọc, mỗi câu lệnh tối đa 5 giây.
Chưa cấu hình hoặc mất kết nối CSDL thì trả 503; câu hỏi rỗng hoặc chỉ có khoảng trắng trả 422.
"""

from __future__ import annotations

from typing import Any

import psycopg
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.core.security import require_user
from app.schemas.auth import UserOut
from app.schemas.common import ChatIn, ErrorOut
from app.services.chat_agent import ChatAgent
from app.services.chatbot import Store
from app.services.llm import LLMChain, providers_from_settings

router = APIRouter(prefix="/api/v1", tags=["Chatbot"])


class ChartPoint(BaseModel):
    label: str
    value: float


class ChartOut(BaseModel):
    kind: str = Field(description="bar (xếp hạng, so sánh) hoặc line (theo tháng)")
    title: str
    unit: str = ""
    points: list[ChartPoint]


class ChatOut(BaseModel):
    answer: str = Field(description="Câu trả lời tiếng Việt, có thể chứa **đậm** kiểu Markdown")
    intent: str = Field(description="Ý định nhận ra: overview, compare, compare_platforms, compare_group, trend, "
                                    "forecast, alert, event, news, explain, unknown")
    mode: str = Field(default="truy_van_tham_so",
                      description="agent_llm (tầng 2: LLM gọi công cụ) hoặc truy_van_tham_so (tầng 1)")
    model: str | None = Field(default=None, description="Nhà cung cấp và mô hình LLM đã trả lời (tầng 2)")
    tools_used: list[str] = Field(default_factory=list, description="Các công cụ truy vấn kho LLM đã gọi (tầng 2)")
    fallback_reason: str | None = Field(default=None, description="Lý do dùng tầng 1 thay vì LLM, nếu có")
    sql: str | None = Field(default=None, description="Câu SQL chỉ đọc do LLM viết đã chạy (Text-to-SQL), nếu có")
    platforms: list[str] = []
    period: str | None = None
    data: list[dict[str, Any]] = Field(default_factory=list, description="Số liệu dùng để trả lời (để vẽ bảng hoặc biểu đồ)")
    suggestions: list[str] = []
    chart: ChartOut | None = Field(default=None, description="Biểu đồ đi kèm (xếp hạng, xu hướng, chủ đề); null nếu không hợp vẽ")


@router.post(
    "/chat",
    response_model=ChatOut,
    responses={401: {"model": ErrorOut}, 422: {"model": ErrorOut}, 503: {"model": ErrorOut}},
    summary="Chatbot hỏi đáp trên số liệu (tầng 2 LLM gọi công cụ, lùi về tầng 1)",
)
def chat(payload: ChatIn, _user: UserOut = Depends(require_user)) -> ChatOut:
    question = payload.question.strip()
    if not question:
        raise HTTPException(status_code=422, detail="Câu hỏi không được để trống")
    settings = get_settings()
    url = settings.database_url
    if not url:
        raise HTTPException(status_code=503, detail="Chưa cấu hình cơ sở dữ liệu")
    providers = providers_from_settings(settings) if settings.chat_agent.lower() != "off" else []
    try:
        with psycopg.connect(url, connect_timeout=3, options="-c statement_timeout=5000") as conn:
            conn.read_only = True
            result = ChatAgent(Store(conn), LLMChain(providers), allow_sql=settings.chat_sql).answer(question)
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Không truy vấn được cơ sở dữ liệu") from exc
    tier1 = result.tier1
    return ChatOut(answer=result.answer, intent=tier1.intent if tier1 else "agent", mode=result.mode, model=result.model,
                   tools_used=result.tools_used, fallback_reason=result.fallback_reason,
                   platforms=tier1.platforms if tier1 else [], period=tier1.period if tier1 else None,
                   data=result.data, suggestions=tier1.suggestions if tier1 else [], sql=result.sql,
                   chart=result.chart)
