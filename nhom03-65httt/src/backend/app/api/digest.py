"""GET /api/v1/digest/weekly: bản tin tuần cho n8n gửi email (X3).

Chấp nhận một trong hai: tài khoản Admin (Bearer token), hoặc khóa X-Webhook-Key trùng N8N_WEBHOOK_KEY (khóa mà API
và n8n đã dùng chung). Chưa cấu hình khóa thì chỉ Admin gọi được.
"""

from __future__ import annotations

import hmac
from datetime import date
from typing import Any

import psycopg
from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel

from app.core.config import get_settings
from app.core.security import get_current_user, oauth2_scheme
from app.schemas.common import ErrorOut
from app.services.digest import weekly_digest

router = APIRouter(prefix="/api/v1/digest", tags=["Bản tin"])


class DigestOut(BaseModel):
    start_date: date
    end_date: date
    open_alerts: int
    platforms: list[dict[str, Any]]
    subject: str
    html: str


async def require_digest_access(
    x_webhook_key: str | None = Header(default=None),
    credentials: HTTPAuthorizationCredentials | None = Depends(oauth2_scheme),
) -> None:
    expected = get_settings().n8n_webhook_key
    if x_webhook_key is not None:
        if expected and hmac.compare_digest(x_webhook_key.encode("utf-8"), expected.encode("utf-8")):
            return
        raise HTTPException(status_code=401, detail="Sai khóa X-Webhook-Key")
    user = await get_current_user(credentials)
    if user.role.lower() != "admin":
        raise HTTPException(status_code=403, detail="Yêu cầu quyền Quản trị viên (Admin)")


@router.get("/weekly", response_model=DigestOut, dependencies=[Depends(require_digest_access)],
            responses={401: {"model": ErrorOut}, 403: {"model": ErrorOut}, 404: {"model": ErrorOut}, 503: {"model": ErrorOut}},
            summary="Bản tin tuần: 7 ngày dữ liệu gần nhất so với 7 ngày trước")
def weekly() -> DigestOut:
    url = get_settings().database_url
    if not url:
        raise HTTPException(status_code=503, detail="Chưa cấu hình cơ sở dữ liệu")
    try:
        with psycopg.connect(url, connect_timeout=3, options="-c statement_timeout=15000") as conn:
            conn.read_only = True
            result = weekly_digest(conn)
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Không truy vấn được cơ sở dữ liệu") from exc
    if result is None:
        raise HTTPException(status_code=404, detail="Kho chưa có đánh giá")
    return DigestOut(**result)
