"""Quản lý nguồn dữ liệu và bảng sự kiện (G13, đề cương mục 11).

- GET  /api/v1/admin/sources: mỗi nền tảng x nguồn: bật/tắt, số bản ghi trong kho, ngày dữ liệu mới nhất.
- PATCH /api/v1/admin/sources/{platform_id}/{source}: bật/tắt; run_pipeline.py đọc app.source_setting và bỏ nguồn tắt.
- GET  /api/v1/events (mọi người dùng), POST/PATCH/DELETE (Admin): thêm, sửa, xóa sự kiện trong dw.dim_event.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field, model_validator

from app.api.platforms import load_platforms
from app.core.config import get_settings
from app.core.security import require_admin, require_user
from app.schemas.auth import UserOut

router = APIRouter(tags=["Quản trị dữ liệu"])

SourceName = Literal["google_play", "app_store", "youtube", "news"]
SOURCES: tuple[SourceName, ...] = ("google_play", "app_store", "youtube", "news")
# Tên nguồn trong dw.dim_source tương ứng từng nguồn cấu hình
DW_SOURCE = {"google_play": "google_play", "app_store": "app_store_vn", "youtube": "youtube"}
EventType = Literal["cap_nhat", "khuyen_mai", "mua_thi", "su_co"]


def _connect() -> psycopg.Connection:
    url = get_settings().database_url
    if not url:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Chưa cấu hình cơ sở dữ liệu")
    try:
        return psycopg.connect(url, connect_timeout=3)
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail=f"Không kết nối được CSDL ({type(exc).__name__})") from exc


def _has_table(conn: psycopg.Connection, name: str) -> bool:
    return bool(conn.execute("SELECT to_regclass(%s) IS NOT NULL", (name,)).fetchone()[0])


# ---------------------------------------------------------------- nguồn dữ liệu
class SourceRow(BaseModel):
    platform_id: str
    platform_group: str
    source: SourceName
    enabled: bool
    records: int = Field(description="Số đánh giá trong dw.fact_review (nguồn news: số bài trong clean.news_article)")
    latest_date: date | None
    updated_at: datetime | None = None
    updated_by: str | None = None


class SourceListOut(BaseModel):
    data: list[SourceRow]
    last_collect_at: datetime | None
    last_collect_status: str | None
    settings_available: bool = Field(description="False khi CSDL chưa chạy migration 0009: chỉ xem, chưa bật/tắt được")


class SourcePatchIn(BaseModel):
    enabled: bool
    note: str | None = Field(default=None, max_length=300)


@router.get("/api/v1/admin/sources", response_model=SourceListOut, summary="Nguồn dữ liệu theo nền tảng (Admin)")
def list_sources(_admin: UserOut = Depends(require_admin)) -> SourceListOut:
    platforms = load_platforms()
    with _connect() as conn:
        counts: dict[tuple[str, str], tuple[int, date | None]] = {}
        for name, source, n, latest in conn.execute(
            """
            SELECT p.platform_name, s.source_name, count(*), max(t.full_date)
            FROM dw.fact_review f
            JOIN dw.dim_platform p ON p.platform_key = f.platform_key
            JOIN dw.dim_source s ON s.source_key = f.source_key
            JOIN dw.dim_time t ON t.time_key = f.time_key
            GROUP BY 1, 2
            """
        ).fetchall():
            counts[(name.casefold(), source)] = (int(n), latest)
        if _has_table(conn, "clean.news_article"):
            for name, n, latest in conn.execute(
                "SELECT platform_name, count(*), max(published_at)::date FROM clean.news_article GROUP BY 1"
            ).fetchall():
                counts[(str(name).casefold(), "news")] = (int(n), latest)
        settings_available = _has_table(conn, "app.source_setting")
        settings: dict[tuple[str, str], tuple[bool, datetime, str | None]] = {}
        if settings_available:
            for pid, source, enabled, updated_at, updated_by in conn.execute(
                "SELECT platform_id, source, enabled, updated_at, updated_by FROM app.source_setting"
            ).fetchall():
                settings[(pid, source)] = (enabled, updated_at, updated_by)
        last = None
        if _has_table(conn, "dw.etl_run_log"):
            last = conn.execute(
                "SELECT started_at, status FROM dw.etl_run_log WHERE step = 'collect' ORDER BY started_at DESC LIMIT 1"
            ).fetchone()

    rows: list[SourceRow] = []
    for platform in platforms:
        for source in SOURCES:
            key_source = DW_SOURCE.get(source, "news")
            n, latest = counts.get((platform.id.casefold(), key_source), (0, None))
            enabled, updated_at, updated_by = settings.get((platform.id, source), (True, None, None))
            rows.append(SourceRow(platform_id=platform.id, platform_group=platform.group, source=source, enabled=enabled,
                                  records=n, latest_date=latest, updated_at=updated_at, updated_by=updated_by))
    return SourceListOut(data=rows, last_collect_at=last[0] if last else None,
                         last_collect_status=last[1] if last else None, settings_available=settings_available)


@router.patch("/api/v1/admin/sources/{platform_id}/{source}", response_model=SourceRow,
              summary="Bật hoặc tắt thu thập một nguồn của một nền tảng (Admin)")
def patch_source(platform_id: str, source: SourceName, payload: SourcePatchIn,
                 admin: UserOut = Depends(require_admin)) -> SourceRow:
    platform = next((p for p in load_platforms() if p.id == platform_id), None)
    if platform is None:
        raise HTTPException(status_code=404, detail="Nền tảng không có trong config/platforms.yml")
    with _connect() as conn:
        if not _has_table(conn, "app.source_setting"):
            raise HTTPException(status_code=503, detail="CSDL chưa chạy migration 0009 (app.source_setting)")
        enabled, updated_at, updated_by = conn.execute(
            """
            INSERT INTO app.source_setting (platform_id, source, enabled, note, updated_at, updated_by)
            VALUES (%s, %s, %s, %s, now(), %s)
            ON CONFLICT (platform_id, source) DO UPDATE
                SET enabled = EXCLUDED.enabled, note = EXCLUDED.note,
                    updated_at = EXCLUDED.updated_at, updated_by = EXCLUDED.updated_by
            RETURNING enabled, updated_at, updated_by
            """,
            (platform_id, source, payload.enabled, payload.note, admin.username),
        ).fetchone()
    return SourceRow(platform_id=platform_id, platform_group=platform.group, source=source, enabled=enabled,
                     records=0, latest_date=None, updated_at=updated_at, updated_by=updated_by)


# ---------------------------------------------------------------- sự kiện
class EventIn(BaseModel):
    event_type: EventType
    start_date: date
    end_date: date | None = None
    description: str = Field(min_length=3, max_length=500)
    platform_name: str | None = Field(default=None, description="Để trống nếu sự kiện chung (ví dụ mùa thi)")
    needs_review: bool = False

    @model_validator(mode="after")
    def check_dates(self) -> "EventIn":
        if self.end_date and self.end_date < self.start_date:
            raise ValueError("Ngày kết thúc phải sau hoặc bằng ngày bắt đầu")
        return self


class EventOut(BaseModel):
    event_key: int
    event_type: EventType
    start_date: date
    end_date: date | None
    description: str | None
    platform_name: str | None
    needs_review: bool


class EventListOut(BaseModel):
    total: int
    data: list[EventOut]


_EVENT_SELECT = """
SELECT e.event_key, e.event_type, e.start_date, e.end_date, e.description, p.platform_name, e.needs_review
FROM dw.dim_event e LEFT JOIN dw.dim_platform p ON p.platform_key = e.platform_key
"""


def _platform_key(conn: psycopg.Connection, name: str | None) -> int | None:
    if not name:
        return None
    row = conn.execute("SELECT platform_key FROM dw.dim_platform WHERE lower(platform_name) = lower(%s)", (name,)).fetchone()
    if row is None:
        raise HTTPException(status_code=422, detail=f"Không có nền tảng {name!r} trong kho")
    return int(row[0])


@router.get("/api/v1/events", response_model=EventListOut, summary="Danh sách sự kiện (cập nhật, khuyến mãi, mùa thi, sự cố)")
def list_events(
    platform: str | None = Query(default=None, max_length=100),
    event_type: EventType | None = None,
    needs_review: bool | None = None,
    limit: int = Query(default=200, ge=1, le=1000),
    _user: UserOut = Depends(require_user),
) -> EventListOut:
    conditions, params = ["1=1"], []
    if platform:
        conditions.append("lower(p.platform_name) = lower(%s)")
        params.append(platform)
    if event_type:
        conditions.append("e.event_type = %s")
        params.append(event_type)
    if needs_review is not None:
        conditions.append("e.needs_review = %s")
        params.append(needs_review)
    with _connect() as conn:
        total = conn.execute(
            "SELECT count(*) FROM dw.dim_event e LEFT JOIN dw.dim_platform p ON p.platform_key = e.platform_key WHERE "
            + " AND ".join(conditions), params).fetchone()[0]
        rows = conn.execute(_EVENT_SELECT + " WHERE " + " AND ".join(conditions)
                            + " ORDER BY e.start_date DESC, e.event_key DESC LIMIT %s", [*params, limit]).fetchall()
    return EventListOut(total=int(total), data=[EventOut(**dict(zip(EventOut.model_fields, row))) for row in rows])


@router.post("/api/v1/events", response_model=EventOut, status_code=201, summary="Thêm sự kiện (Admin)")
def create_event(payload: EventIn, _admin: UserOut = Depends(require_admin)) -> EventOut:
    with _connect() as conn:
        key = conn.execute(
            "INSERT INTO dw.dim_event (event_type, start_date, end_date, description, platform_key, needs_review) "
            "VALUES (%s, %s, %s, %s, %s, %s) RETURNING event_key",
            (payload.event_type, payload.start_date, payload.end_date, payload.description,
             _platform_key(conn, payload.platform_name), payload.needs_review),
        ).fetchone()[0]
        row = conn.execute(_EVENT_SELECT + " WHERE e.event_key = %s", (key,)).fetchone()
    return EventOut(**dict(zip(EventOut.model_fields, row)))


@router.put("/api/v1/events/{event_key}", response_model=EventOut, summary="Sửa sự kiện (Admin)")
def update_event(event_key: int, payload: EventIn, _admin: UserOut = Depends(require_admin)) -> EventOut:
    with _connect() as conn:
        cur = conn.execute(
            "UPDATE dw.dim_event SET event_type = %s, start_date = %s, end_date = %s, description = %s, "
            "platform_key = %s, needs_review = %s WHERE event_key = %s",
            (payload.event_type, payload.start_date, payload.end_date, payload.description,
             _platform_key(conn, payload.platform_name), payload.needs_review, event_key),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Không tìm thấy sự kiện")
        row = conn.execute(_EVENT_SELECT + " WHERE e.event_key = %s", (event_key,)).fetchone()
    return EventOut(**dict(zip(EventOut.model_fields, row)))


@router.delete("/api/v1/events/{event_key}", status_code=204, summary="Xóa sự kiện (Admin)")
def delete_event(event_key: int, _admin: UserOut = Depends(require_admin)) -> None:
    with _connect() as conn:
        if conn.execute("DELETE FROM dw.dim_event WHERE event_key = %s", (event_key,)).rowcount == 0:
            raise HTTPException(status_code=404, detail="Không tìm thấy sự kiện")
