"""Cá nhân hóa: theo dõi nền tảng và nhận cảnh báo riêng (bảng app.platform_follow, migration 0009).

- GET    /api/v1/me/follows                 danh sách nền tảng đang theo dõi, kèm số cảnh báo chưa xem
- POST   /api/v1/me/follows                 theo dõi thêm một nền tảng (mức độ tối thiểu, loại chỉ số)
- PATCH  /api/v1/me/follows/{platform}      đổi mức độ tối thiểu, loại chỉ số, ghi chú
- DELETE /api/v1/me/follows/{platform}      bỏ theo dõi
- GET    /api/v1/me/alerts                  cảnh báo của các nền tảng đang theo dõi, lọc theo cấu hình từng nền tảng
- POST   /api/v1/me/alerts/seen             đánh dấu đã xem (số chưa xem về 0)
Mỗi người chỉ thấy và sửa danh sách của chính mình (lấy từ JWT, không nhận username từ client).
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from app.api.alerts import AlertOut, SELECT_ALERT, alert_from_row
from app.core.config import get_settings
from app.core.security import require_user
from app.schemas.auth import UserOut

router = APIRouter(prefix="/api/v1/me", tags=["Cá nhân hóa"])

Severity = Literal["thap", "trung_binh", "cao"]
SEVERITY_RANK = {"thap": 0, "trung_binh": 1, "cao": 2}
METRICS = {"negative_rate_2w", "app_version_negative_rate", "aspect_negative_rate", "forecast_sentiment_drop",
           "share_of_voice_drop"}


class FollowIn(BaseModel):
    platform_name: str = Field(min_length=1, max_length=100)
    min_severity: Severity = "thap"
    metrics: list[str] = Field(default_factory=list, description="Rỗng = mọi loại cảnh báo")
    note: str | None = Field(default=None, max_length=300)


class FollowPatch(BaseModel):
    min_severity: Severity | None = None
    metrics: list[str] | None = None
    note: str | None = Field(default=None, max_length=300)


class FollowOut(BaseModel):
    platform_name: str
    min_severity: Severity
    metrics: list[str]
    note: str | None
    created_at: datetime
    updated_at: datetime
    unseen_alerts: int = 0


class MyAlertsOut(BaseModel):
    total: int
    unseen: int
    data: list[AlertOut]


def _connect() -> psycopg.Connection:
    url = get_settings().database_url
    if not url:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Chưa cấu hình cơ sở dữ liệu")
    try:
        conn = psycopg.connect(url, connect_timeout=3)
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail=f"Không kết nối được CSDL ({type(exc).__name__})") from exc
    if not conn.execute("SELECT to_regclass('app.platform_follow') IS NOT NULL").fetchone()[0]:
        conn.close()
        raise HTTPException(status_code=503, detail="CSDL chưa chạy migration 0009 (app.platform_follow)")
    return conn


def _check_metrics(metrics: list[str] | None) -> list[str] | None:
    if metrics is None:
        return None
    unknown = sorted(set(metrics) - METRICS)
    if unknown:
        raise HTTPException(status_code=422, detail=f"Loại chỉ số không hợp lệ: {', '.join(unknown)}")
    return sorted(set(metrics))


def _canonical_platform(conn: psycopg.Connection, name: str) -> str:
    row = conn.execute("SELECT platform_name FROM dw.dim_platform WHERE lower(platform_name) = lower(%s)",
                       (name.strip(),)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail=f"Không có nền tảng {name!r}")
    return row[0]


def _matching_alerts(conn: psycopg.Connection, username: str, only_unseen: bool = False,
                     limit: int = 200) -> list[AlertOut]:
    follows = conn.execute(
        "SELECT platform_name, min_severity, metrics, last_seen_at FROM app.platform_follow WHERE username = %s",
        (username,),
    ).fetchall()
    if not follows:
        return []
    rows = conn.execute(
        SELECT_ALERT + " WHERE lower(p.platform_name) = ANY(%s) ORDER BY a.detected_at DESC LIMIT %s",
        ([f[0].lower() for f in follows], limit * 3),
    ).fetchall()
    config = {f[0].lower(): f for f in follows}
    out: list[AlertOut] = []
    for row in rows:
        alert = alert_from_row(row)
        _, min_severity, metrics, last_seen = config[alert.platform_name.lower()]
        if SEVERITY_RANK[alert.severity] < SEVERITY_RANK[min_severity]:
            continue
        if metrics and alert.metric_name.split(":", 1)[0] not in metrics:
            continue
        if only_unseen and last_seen is not None and alert.detected_at <= last_seen:
            continue
        out.append(alert)
    return out[:limit]


def _out(row: tuple, unseen: int = 0) -> FollowOut:
    return FollowOut(platform_name=row[0], min_severity=row[1], metrics=list(row[2] or []), note=row[3],
                     created_at=row[4], updated_at=row[5], unseen_alerts=unseen)


_FOLLOW_COLS = "platform_name, min_severity, metrics, note, created_at, updated_at"


@router.get("/follows", response_model=list[FollowOut], summary="Nền tảng tôi đang theo dõi")
def list_follows(user: UserOut = Depends(require_user)) -> list[FollowOut]:
    with _connect() as conn:
        rows = conn.execute(f"SELECT {_FOLLOW_COLS} FROM app.platform_follow WHERE username = %s ORDER BY platform_name",
                            (user.username,)).fetchall()
        unseen: dict[str, int] = {}
        for alert in _matching_alerts(conn, user.username, only_unseen=True):
            unseen[alert.platform_name] = unseen.get(alert.platform_name, 0) + 1
    return [_out(r, unseen.get(r[0], 0)) for r in rows]


@router.post("/follows", response_model=FollowOut, status_code=201, summary="Theo dõi một nền tảng")
def add_follow(payload: FollowIn, user: UserOut = Depends(require_user)) -> FollowOut:
    metrics = _check_metrics(payload.metrics) or []
    with _connect() as conn:
        name = _canonical_platform(conn, payload.platform_name)
        try:
            row = conn.execute(
                f"INSERT INTO app.platform_follow (username, platform_name, min_severity, metrics, note, last_seen_at) "
                f"VALUES (%s, %s, %s, %s, %s, now()) RETURNING {_FOLLOW_COLS}",
                (user.username, name, payload.min_severity, metrics, payload.note),
            ).fetchone()
        except psycopg.errors.UniqueViolation as exc:
            raise HTTPException(status_code=409, detail=f"Bạn đã theo dõi {name}") from exc
    return _out(row)


@router.patch("/follows/{platform_name}", response_model=FollowOut, summary="Đổi cấu hình theo dõi")
def update_follow(platform_name: str, payload: FollowPatch, user: UserOut = Depends(require_user)) -> FollowOut:
    metrics = _check_metrics(payload.metrics)
    if payload.min_severity is None and metrics is None and payload.note is None:
        raise HTTPException(status_code=422, detail="Không có trường nào để cập nhật")
    with _connect() as conn:
        row = conn.execute(
            f"UPDATE app.platform_follow SET min_severity = coalesce(%s, min_severity), metrics = coalesce(%s, metrics), "
            f"note = coalesce(%s, note), updated_at = now() WHERE username = %s AND lower(platform_name) = lower(%s) "
            f"RETURNING {_FOLLOW_COLS}",
            (payload.min_severity, metrics, payload.note, user.username, platform_name),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Bạn chưa theo dõi nền tảng này")
    return _out(row)


@router.delete("/follows/{platform_name}", status_code=204, summary="Bỏ theo dõi")
def delete_follow(platform_name: str, user: UserOut = Depends(require_user)) -> None:
    with _connect() as conn:
        deleted = conn.execute("DELETE FROM app.platform_follow WHERE username = %s AND lower(platform_name) = lower(%s)",
                               (user.username, platform_name)).rowcount
    if not deleted:
        raise HTTPException(status_code=404, detail="Bạn chưa theo dõi nền tảng này")


@router.get("/alerts", response_model=MyAlertsOut, summary="Cảnh báo riêng của các nền tảng tôi theo dõi")
def my_alerts(limit: int = Query(default=100, ge=1, le=500), user: UserOut = Depends(require_user)) -> MyAlertsOut:
    with _connect() as conn:
        data = _matching_alerts(conn, user.username, limit=limit)
        unseen = len(_matching_alerts(conn, user.username, only_unseen=True, limit=500))
    return MyAlertsOut(total=len(data), unseen=unseen, data=data)


@router.post("/alerts/seen", status_code=204, summary="Đánh dấu đã xem cảnh báo riêng")
def mark_seen(user: UserOut = Depends(require_user)) -> None:
    with _connect() as conn:
        conn.execute("UPDATE app.platform_follow SET last_seen_at = now() WHERE username = %s", (user.username,))
