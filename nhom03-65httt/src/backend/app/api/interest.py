"""GET /api/v1/interest: mức quan tâm (Google Trends, Wikipedia) đặt cạnh Sentiment Index theo tháng (X6).

Dữ liệu lấy từ view dw.v_interest_monthly (migration 0008) và dw.v_platform_month. Quy ước:
- Google Trends: thang chung quy về nền tảng mốc DUOLINGO, nên so được giữa các nền tảng; tháng đang chạy là dữ liệu dở dang.
- Wikipedia: chỉ có với nền tảng có bài riêng; nền tảng không có thì wiki_available = false, không trả số 0.
- Sentiment Index chỉ trả khi tháng có từ 30 đánh giá mới; ít hơn trả null để biểu đồ không vẽ điểm thiếu mẫu.
Nền tảng lạ trả 404, tham số sai 422, chưa cấu hình hoặc mất kết nối CSDL trả 503.
"""

from __future__ import annotations

from datetime import date

import psycopg
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from app.core.config import get_settings
from app.schemas.common import ErrorOut
from app.services.anomaly import find_platform

router = APIRouter(prefix="/api/v1", tags=["Mức quan tâm"])

MIN_REVIEWS = 30  # cùng ngưỡng đủ mẫu với bộ câu hỏi đánh giá chatbot (D8)
TRENDS_NOTE = "Google Trends quy về thang chung với nền tảng mốc DUOLINGO; chỉ dùng để so xu hướng, không phải lượt truy cập thật."
WIKI_MISSING = "Nền tảng này không có bài viết riêng trên Wikipedia nên không có lượt xem."


class InterestPoint(BaseModel):
    month: date
    trends: float | None
    trends_is_partial: bool
    wiki_views: int | None
    reviews: int | None
    sentiment_index: float | None


class InterestOut(BaseModel):
    platform: str
    trends_available: bool
    wiki_available: bool
    trends_note: str
    wiki_message: str | None
    data: list[InterestPoint]


@router.get(
    "/interest",
    response_model=InterestOut,
    responses={404: {"model": ErrorOut}, 503: {"model": ErrorOut}},
    summary="Mức quan tâm (Google Trends, Wikipedia) và Sentiment Index theo tháng",
)
def interest(
    platform: str = Query(min_length=1, max_length=100, description="Tên nền tảng, ví dụ ELSA Speak"),
    months: int = Query(default=36, ge=1, le=120, description="Số tháng gần nhất trả về"),
) -> InterestOut:
    url = get_settings().database_url
    if not url:
        raise HTTPException(status_code=503, detail="Chưa cấu hình cơ sở dữ liệu")
    try:
        with psycopg.connect(url, connect_timeout=3) as conn:
            conn.read_only = True
            name = find_platform(conn, platform)
            if name is None:
                raise HTTPException(status_code=404, detail=f"Không có nền tảng {platform!r}")
            availability = conn.execute(
                "SELECT count(trends_scaled_to_anchor), count(wiki_views) FROM dw.v_interest_monthly WHERE platform_name = %s",
                (name,),
            ).fetchone()
            rows = conn.execute(
                """
                SELECT i.month, i.trends_scaled_to_anchor, i.trends_is_partial, i.wiki_views,
                       p.new_review_count, p.sentiment_index
                FROM dw.v_interest_monthly i
                LEFT JOIN dw.v_platform_month p ON p.platform_name = i.platform_name AND p.month_start = i.month
                WHERE i.platform_name = %s
                ORDER BY i.month DESC
                LIMIT %s
                """,
                (name, months),
            ).fetchall()
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail=f"Không kết nối được cơ sở dữ liệu ({type(exc).__name__})") from exc

    points = []
    for month, trends, partial, wiki, reviews, si in reversed(rows):
        enough = reviews is not None and int(reviews) >= MIN_REVIEWS and si is not None
        points.append(InterestPoint(
            month=month,
            trends=None if trends is None else round(float(trends), 2),
            trends_is_partial=bool(partial),
            wiki_views=None if wiki is None else int(wiki),
            reviews=None if reviews is None else int(reviews),
            sentiment_index=round(float(si), 1) if enough else None,
        ))
    wiki_available = int(availability[1]) > 0
    return InterestOut(
        platform=name,
        trends_available=int(availability[0]) > 0,
        wiki_available=wiki_available,
        trends_note=TRENDS_NOTE,
        wiki_message=None if wiki_available else WIKI_MISSING,
        data=points,
    )
