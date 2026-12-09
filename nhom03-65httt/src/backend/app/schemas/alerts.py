from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field


AlertStatus = Literal["moi", "dang_xu_ly", "da_xu_ly"]
Severity = Literal["cao", "trung_binh", "thap"]


class AlertStatusIn(BaseModel):
    status: AlertStatus
    resolution_note: str | None = Field(default=None, max_length=1000,
                                        description="Ghi chú kết quả xử lý; giữ ghi chú cũ nếu bỏ trống")


class AlertOut(BaseModel):
    alert_key: int
    detected_at: datetime
    detected_date: date
    platform_name: str
    aspect_name: str | None = None
    metric_name: str
    metric_value: float
    threshold: float
    severity: Severity
    status: AlertStatus
    recommended_action: str | None = None
    responsible_department: str | None = None
    notified: bool
    handled_by: str | None = None
    handled_at: datetime | None = None
    resolution_note: str | None = None
    response_hours: float | None = Field(default=None, description="Số giờ từ lúc phát hiện đến lúc xử lý xong")


class AlertListOut(BaseModel):
    total: int = Field(ge=0)
    items: list[AlertOut]


class AlertSummaryOut(BaseModel):
    total: int = Field(ge=0)
    by_platform: dict[str, int]
    by_severity: dict[Severity, int]
    resolved: int = Field(default=0, ge=0, description="Số cảnh báo đã xử lý trong phạm vi lọc")
    avg_response_hours: float | None = Field(default=None, description="Thời gian phản hồi trung bình (giờ)")
