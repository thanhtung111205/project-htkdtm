"""Phản hồi cho nhãn AI (X2): người dùng bấm đồng ý hoặc không đồng ý với nhãn M1, M2 của một đánh giá.

POST /api/v1/feedback           ghi hoặc cập nhật phản hồi (cần đăng nhập)
GET  /api/v1/feedback/mine      phản hồi của chính người đang đăng nhập cho danh sách đánh giá
GET  /api/v1/feedback/summary   tỷ lệ đồng ý theo mô hình, nhãn và nền tảng
Chỉ nhận nhãn đúng là nhãn đang có trong kho cho đánh giá đó, nên không ghi được nhãn bịa.
"""

from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator, Literal

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.core.security import require_user
from app.schemas.auth import UserOut
from app.schemas.common import ErrorOut

router = APIRouter(prefix="/api/v1/feedback", tags=["Phản hồi nhãn AI"])
ERRORS = {401: {"model": ErrorOut}, 404: {"model": ErrorOut}, 503: {"model": ErrorOut}}


class FeedbackIn(BaseModel):
    review_key: int = Field(ge=1)
    label_type: Literal["sentiment", "aspect"]
    label_value: str = Field(min_length=1, max_length=60)
    agree: bool


class FeedbackOut(FeedbackIn):
    model_name: str


class SummaryRow(BaseModel):
    model_name: str
    label_type: str
    label_value: str
    platform: str
    total: int
    agree: int


class SummaryOut(BaseModel):
    total: int
    agree: int
    agree_rate: float | None
    data: list[SummaryRow]


# Nhãn hiện có của một đánh giá, kèm tên mô hình đã gán.
_LABEL_SQL = {
    "sentiment": """
        SELECT m.model_name FROM dw.fact_review_sentiment s JOIN dw.dim_model m USING (model_key)
        WHERE s.review_key = %(key)s AND (s.sentiment_label = %(value)s
              OR %(value)s = CASE s.sentiment_label WHEN 'tich_cuc' THEN 'Tích cực' WHEN 'trung_tinh' THEN 'Trung lập'
                                                    WHEN 'tieu_cuc' THEN 'Tiêu cực' END)
        ORDER BY s.model_key DESC LIMIT 1
    """,
    "aspect": """
        SELECT m.model_name FROM dw.fact_review_aspect a JOIN dw.dim_aspect d USING (aspect_key)
        JOIN dw.dim_model m ON m.model_key = a.model_key
        WHERE a.review_key = %(key)s AND d.aspect_name = %(value)s LIMIT 1
    """,
}


@contextmanager
def database(read_only: bool = False) -> Iterator[psycopg.Connection]:
    url = get_settings().database_url
    if not url:
        raise HTTPException(status_code=503, detail="Chưa cấu hình cơ sở dữ liệu")
    try:
        with psycopg.connect(url, connect_timeout=3, options="-c statement_timeout=5000") as conn:
            conn.read_only = read_only
            yield conn
    except psycopg.errors.UndefinedTable as exc:
        raise HTTPException(status_code=503, detail="CSDL chưa chạy migration 0011 (app.review_feedback)") from exc
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail=f"Không truy vấn được cơ sở dữ liệu ({type(exc).__name__})") from exc


@router.post("", response_model=FeedbackOut, responses=ERRORS, summary="Ghi phản hồi cho một nhãn AI")
def send_feedback(payload: FeedbackIn, user: UserOut = Depends(require_user)) -> FeedbackOut:
    with database() as conn:
        row = conn.execute(_LABEL_SQL[payload.label_type],
                           {"key": payload.review_key, "value": payload.label_value}).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Đánh giá này không có nhãn đó")
        conn.execute(
            """
            INSERT INTO app.review_feedback (username, review_key, label_type, label_value, model_name, dong_y)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (username, review_key, label_type, label_value)
            DO UPDATE SET dong_y = EXCLUDED.dong_y, model_name = EXCLUDED.model_name, updated_at = now()
            """,
            (user.username, payload.review_key, payload.label_type, payload.label_value, row[0], payload.agree),
        )
    return FeedbackOut(**payload.model_dump(), model_name=row[0])


@router.get("/mine", response_model=list[FeedbackOut], responses=ERRORS, summary="Phản hồi của tôi cho các đánh giá")
def my_feedback(review_key: list[int] = Query(default=[], max_length=100),
                user: UserOut = Depends(require_user)) -> list[FeedbackOut]:
    if not review_key:
        return []
    with database(read_only=True) as conn:
        rows = conn.execute(
            "SELECT review_key, label_type, label_value, dong_y, model_name FROM app.review_feedback "
            "WHERE username = %s AND review_key = ANY(%s)", (user.username, review_key)).fetchall()
    return [FeedbackOut(review_key=r[0], label_type=r[1], label_value=r[2], agree=r[3], model_name=r[4]) for r in rows]


@router.get("/summary", response_model=SummaryOut, responses=ERRORS, summary="Tỷ lệ người dùng đồng ý với nhãn AI")
def summary(_user: UserOut = Depends(require_user)) -> SummaryOut:
    with database(read_only=True) as conn:
        rows = conn.execute(
            """
            SELECT r.model_name, r.label_type, r.label_value, p.platform_name, count(*), count(*) FILTER (WHERE r.dong_y)
            FROM app.review_feedback r
            JOIN dw.fact_review f USING (review_key)
            JOIN dw.dim_platform p USING (platform_key)
            GROUP BY 1, 2, 3, 4 ORDER BY 1, 2, 3, 4
            """).fetchall()
    data = [SummaryRow(model_name=r[0], label_type=r[1], label_value=r[2], platform=r[3], total=r[4], agree=r[5])
            for r in rows]
    total, agree = sum(d.total for d in data), sum(d.agree for d in data)
    return SummaryOut(total=total, agree=agree, agree_rate=round(agree / total, 4) if total else None, data=data)
