"""API tóm tắt cảm xúc báo chí (dw.fact_news_sentiment, M1 chấm trên tiêu đề bài báo)."""

from __future__ import annotations

from typing import Any

import psycopg
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.api.kpi import resolve_database_url


router = APIRouter(prefix="/api/v1/news", tags=["Báo chí"])


class NewsPlatform(BaseModel):
    platform_name: str
    platform_group: str
    articles: int
    positive: int
    neutral: int
    negative: int


class NewsSummaryOut(BaseModel):
    total_articles: int
    platforms: list[NewsPlatform]


def fetch_news_summary(database_url: str) -> tuple[int, list[tuple[Any, ...]]]:
    with psycopg.connect(database_url, connect_timeout=3) as conn:
        conn.read_only = True
        with conn.cursor() as cur:
            # Một bài có thể nhắc nhiều nền tảng nên tổng đếm theo article_id, không cộng các dòng theo nền tảng.
            cur.execute("SELECT count(DISTINCT (source_key, article_id)) FROM dw.fact_news_sentiment")
            total = int(cur.fetchone()[0])
            cur.execute(
                """
                SELECT p.platform_name, p.platform_group, count(*),
                       count(*) FILTER (WHERE f.sentiment_label = 'tich_cuc'),
                       count(*) FILTER (WHERE f.sentiment_label = 'trung_tinh'),
                       count(*) FILTER (WHERE f.sentiment_label = 'tieu_cuc')
                FROM dw.fact_news_sentiment f
                JOIN dw.dim_platform p USING (platform_key)
                GROUP BY p.platform_name, p.platform_group
                ORDER BY count(*) DESC, p.platform_name
                """
            )
            return total, cur.fetchall()


@router.get("/summary", response_model=NewsSummaryOut, summary="Số bài báo và phân bố cảm xúc theo nền tảng")
def news_summary() -> NewsSummaryOut:
    database_url = resolve_database_url()
    if not database_url:
        raise HTTPException(status_code=503, detail="Chưa cấu hình cơ sở dữ liệu")
    try:
        total, rows = fetch_news_summary(database_url)
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail=f"Không kết nối được cơ sở dữ liệu ({type(exc).__name__})") from exc
    return NewsSummaryOut(
        total_articles=total,
        platforms=[
            NewsPlatform(platform_name=r[0], platform_group=r[1], articles=int(r[2]),
                         positive=int(r[3]), neutral=int(r[4]), negative=int(r[5]))
            for r in rows
        ],
    )
