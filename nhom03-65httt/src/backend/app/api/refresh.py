"""Nút "Cập nhật dữ liệu ngay" cho admin (A1, HA4 cũ).

POST /api/v1/admin/refresh         gọi webhook n8n `eduvision-refresh` (đúng đề cương: nút bấm đi qua n8n),
                                   n8n gọi tiếp etl-runner chạy run_pipeline.py ở nền.
GET  /api/v1/admin/refresh/status  đọc tiến độ từ `GET /status` của etl-runner (n8n không có cổng xem trạng thái).

Khóa webhook và khóa bộ chạy chỉ nằm ở máy chủ (biến môi trường), không trả xuống trình duyệt.
Mã trả về: 202 đã bắt đầu; 409 đang có vòng chạy; 429 vừa chạy xong (kèm retry_after); 422 tham số sai;
503 chưa cấu hình hoặc workflow chưa bật hoặc không gọi được n8n / bộ chạy; 502 n8n trả lỗi lạ (ví dụ sai khóa).
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from app.core.config import get_settings
from app.core.security import require_admin
from app.schemas.auth import UserOut

router = APIRouter(prefix="/api/v1/admin/refresh", tags=["Quản trị: cập nhật dữ liệu"])

OUTPUT_TAIL_MAX = 25


class RefreshIn(BaseModel):
    """Giống hợp đồng của webhook n8n và etl-runner; trường lạ bị từ chối ngay tại API."""

    model_config = ConfigDict(extra="forbid")

    only: list[str] = Field(default_factory=list, max_length=20,
                            description="Tên nền tảng trong config/platforms.yml; để trống là tất cả")
    count: int = Field(default=100, ge=1, le=500, description="Số đánh giá mới tối đa mỗi nguồn")
    dry_run: bool = Field(default=False, description="Chạy thử, không ghi vào kho")
    skip_collect: bool = Field(default=False, description="Bỏ bước thu thập, chỉ chạy ETL trên dữ liệu đã có")


class RefreshStarted(BaseModel):
    job_id: str
    status: str
    started_at: str


def _call(url: str, *, method: str, headers: dict[str, str], body: dict | None, timeout: float) -> tuple[int, Any]:
    """Gọi HTTP và trả (mã, nội dung JSON hoặc chuỗi). Lỗi mạng ném OSError để nơi gọi đổi thành 503."""
    data = None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(url, data=data, method=method,
                                     headers={"Content-Type": "application/json", **headers})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 - URL lấy từ cấu hình máy chủ
            code, raw = response.status, response.read()
    except urllib.error.HTTPError as exc:  # mã 4xx, 5xx vẫn có nội dung cần đọc
        code, raw = exc.code, exc.read()
    text = raw.decode("utf-8", errors="replace")
    try:
        return code, json.loads(text) if text else {}
    except json.JSONDecodeError:
        return code, text


def _detail(payload: Any, fallback: str) -> str:
    if isinstance(payload, dict) and payload.get("detail"):
        return str(payload["detail"])
    return fallback


@router.post("", status_code=202, response_model=RefreshStarted,
             responses={409: {}, 429: {}, 422: {}, 502: {}, 503: {}},
             summary="Chạy cập nhật dữ liệu ngay (gọi webhook n8n)")
def start_refresh(payload: RefreshIn, _admin: UserOut = Depends(require_admin)):
    settings = get_settings()
    if not settings.n8n_webhook_key:
        raise HTTPException(status_code=503, detail="Máy chủ chưa cấu hình N8N_WEBHOOK_KEY nên chưa gọi được n8n")
    try:
        code, body = _call(settings.n8n_refresh_webhook_url, method="POST",
                           headers={"X-Webhook-Key": settings.n8n_webhook_key},
                           body=payload.model_dump(), timeout=settings.refresh_http_timeout)
    except OSError as exc:
        raise HTTPException(status_code=503,
                            detail=f"Không gọi được n8n ({type(exc).__name__}); kiểm tra dịch vụ n8n đã chạy") from exc

    if code == 202 and isinstance(body, dict) and body.get("job_id"):
        return RefreshStarted(job_id=str(body["job_id"]), status=str(body.get("status", "running")),
                              started_at=str(body.get("started_at", "")))
    if code == 409:
        return JSONResponse(status_code=409, content={
            "detail": "Đang có một vòng cập nhật chạy, chờ vòng này xong",
            "job_id": body.get("job_id") if isinstance(body, dict) else None})
    if code == 429:
        retry = body.get("retry_after") if isinstance(body, dict) else None
        return JSONResponse(status_code=429, content={
            "detail": _detail(body, "Vừa cập nhật xong, thử lại sau ít phút"), "retry_after": retry})
    if code == 422:
        raise HTTPException(status_code=422, detail=_detail(body, "Tham số không hợp lệ"))
    if code == 404:
        raise HTTPException(status_code=503,
                            detail="Workflow n8n 'Cập nhật dữ liệu' chưa bật (setup_n8n.py --activate webhook)")
    if code == 403:
        raise HTTPException(status_code=502, detail="n8n từ chối khóa webhook: kiểm tra N8N_WEBHOOK_KEY của API")
    raise HTTPException(status_code=502, detail=f"n8n trả mã {code} không mong đợi")


def _trim_job(job: Any) -> Any:
    """Bớt nhật ký dài của bộ chạy trước khi trả cho trình duyệt."""
    if isinstance(job, dict) and isinstance(job.get("output_tail"), list):
        return {**job, "output_tail": job["output_tail"][-OUTPUT_TAIL_MAX:]}
    return job


@router.get("/status", summary="Tiến độ cập nhật dữ liệu (đọc từ etl-runner)")
def refresh_status(_admin: UserOut = Depends(require_admin)) -> dict[str, Any]:
    settings = get_settings()
    if not settings.etl_runner_token:
        raise HTTPException(status_code=503, detail="Máy chủ chưa cấu hình ETL_RUNNER_TOKEN nên chưa xem được tiến độ")
    try:
        code, body = _call(settings.etl_runner_url.rstrip("/") + "/status", method="GET",
                           headers={"X-Runner-Token": settings.etl_runner_token}, body=None,
                           timeout=settings.refresh_http_timeout)
    except OSError as exc:
        raise HTTPException(status_code=503,
                            detail=f"Không gọi được bộ chạy ETL ({type(exc).__name__}); kiểm tra dịch vụ etl-runner") from exc
    if code != 200 or not isinstance(body, dict):
        raise HTTPException(status_code=502, detail=f"Bộ chạy ETL trả mã {code}")
    return {**body, "current": _trim_job(body.get("current")), "last_job": _trim_job(body.get("last_job"))}
