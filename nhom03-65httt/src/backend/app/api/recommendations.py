"""GET /api/v1/recommendations: khuyến nghị tự sinh (D10), xếp theo điểm ưu tiên.

Mỗi nguồn chỉ lấy kỳ mới nhất của từng nền tảng, riêng cảnh báo lấy mọi cảnh báo chưa xử lý. Cần đăng nhập.
Chưa cấu hình CSDL hoặc chưa chạy migration 0010 thì trả 503.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.core.config import get_settings
from app.core.security import require_user
from app.schemas.auth import UserOut
from app.schemas.common import ErrorOut

router = APIRouter(prefix="/api/v1", tags=["Khuyến nghị"])


class RecommendationOut(BaseModel):
    recommendation_key: int
    platform: str
    platform_group: str
    period: date
    aspect_name: str
    source: str
    insight: str
    evidence: dict[str, Any]
    action: str
    department: str | None
    impact: str | None
    urgency: str | None
    confidence: float | None
    priority: float | None
    created_at: datetime


class RecommendationListOut(BaseModel):
    total: int
    data: list[RecommendationOut]


_SQL = """
WITH latest AS (
    SELECT r.*, p.platform_name, p.platform_group, t.full_date,
           max(t.full_date) OVER (PARTITION BY r.platform_key, r.nguon) AS newest
    FROM dw.fact_recommendation r
    JOIN dw.dim_platform p USING (platform_key)
    JOIN dw.dim_time t USING (time_key)
)
SELECT recommendation_key, platform_name, platform_group, full_date, aspect_name, nguon, insight, so_lieu, hanh_dong,
       bo_phan, tac_dong, khan_cap, tin_cay::float, diem_uu_tien::float, created_at, count(*) OVER () AS total
FROM latest
WHERE (nguon = 'alert_n4' OR full_date = newest)
  AND (%(platform)s::text IS NULL OR lower(platform_name) = lower(%(platform)s))
  AND (%(group)s::text IS NULL OR platform_group = %(group)s)
ORDER BY diem_uu_tien DESC NULLS LAST, recommendation_key
LIMIT %(limit)s
"""


@router.get("/recommendations", response_model=RecommendationListOut,
            responses={503: {"model": ErrorOut}}, summary="Khuyến nghị hành động xếp theo điểm ưu tiên")
def recommendations(
    platform: str | None = Query(default=None, max_length=100),
    group: Literal["trong_nuoc", "quoc_te"] | None = None,
    limit: int = Query(default=10, ge=1, le=100),
    _user: UserOut = Depends(require_user),
) -> RecommendationListOut:
    url = get_settings().database_url
    if not url:
        raise HTTPException(status_code=503, detail="Chưa cấu hình cơ sở dữ liệu")
    try:
        with psycopg.connect(url, connect_timeout=3, options="-c statement_timeout=5000") as conn:
            conn.read_only = True
            rows = conn.execute(_SQL, {"platform": platform, "group": group, "limit": limit}).fetchall()
    except psycopg.errors.UndefinedTable as exc:
        raise HTTPException(status_code=503, detail="CSDL chưa chạy migration 0010 (dw.fact_recommendation)") from exc
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail=f"Không truy vấn được cơ sở dữ liệu ({type(exc).__name__})") from exc
    names = ("recommendation_key", "platform", "platform_group", "period", "aspect_name", "source", "insight",
             "evidence", "action", "department", "impact", "urgency", "confidence", "priority", "created_at")
    return RecommendationListOut(total=rows[0][-1] if rows else 0,
                                 data=[RecommendationOut(**dict(zip(names, row[:-1]))) for row in rows])
