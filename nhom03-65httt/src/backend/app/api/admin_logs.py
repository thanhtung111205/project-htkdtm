"""Nhật ký ETL và chất lượng dữ liệu cho trang Quản trị (A2): đọc dw.etl_run_log và dw.data_quality_log. Chỉ Admin.

- GET /api/v1/admin/etl-runs           các vòng chạy gần nhất, mỗi vòng kèm các bước (thu thập, raw, clean, dw, chấm M1...)
- GET /api/v1/admin/etl-runs/summary   số vòng theo ngày và trạng thái, số ngày liên tiếp có vòng chạy thành công
- GET /api/v1/admin/data-quality       kết quả kiểm tra chất lượng (theo vòng chạy hoặc mới nhất)
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.core.config import get_settings
from app.core.security import require_admin
from app.schemas.auth import UserOut

router = APIRouter(prefix="/api/v1/admin", tags=["Quản trị dữ liệu"])


class RunStep(BaseModel):
    step: str
    status: str
    started_at: datetime
    finished_at: datetime | None
    rows_read: int | None
    rows_inserted: int | None
    rows_dropped: int | None
    error_message: str | None


class RunOut(BaseModel):
    run_id: str
    started_at: datetime
    finished_at: datetime | None
    status: str
    rows_inserted: int
    steps: list[RunStep]


class RunListOut(BaseModel):
    total: int
    data: list[RunOut]


class DaySummary(BaseModel):
    day: date
    runs: int
    success: int
    failed: int
    rows_inserted: int


class RunSummaryOut(BaseModel):
    days: list[DaySummary]
    consecutive_days: int
    last_run_at: datetime | None
    last_status: str | None


class QualityRow(BaseModel):
    checked_at: datetime
    run_id: str | None
    source_name: str | None
    check_type: str | None
    rows_checked: int
    rows_failed: int
    fail_rate: float
    details: str | None


class QualityOut(BaseModel):
    run_id: str | None
    data: list[QualityRow]


def _connect() -> psycopg.Connection:
    url = get_settings().database_url
    if not url:
        raise HTTPException(status_code=503, detail="Chưa cấu hình cơ sở dữ liệu")
    try:
        conn = psycopg.connect(url, connect_timeout=3)
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail=f"Không kết nối được CSDL ({type(exc).__name__})") from exc
    conn.read_only = True
    return conn


def overall_status(statuses: list[str]) -> str:
    """failed nếu mọi bước lỗi; partial nếu có bước lỗi; dry_run nếu chạy thử; còn lại success."""
    if statuses and all(s == "failed" for s in statuses):
        return "failed"
    if any(s in {"failed", "partial"} for s in statuses):
        return "partial"
    if statuses and all(s == "dry_run" for s in statuses):
        return "dry_run"
    return "success"


def consecutive_success_days(days: list[DaySummary], today: date) -> int:
    """Đếm ngày liên tiếp có ít nhất một vòng không lỗi hoàn toàn, tính ngược từ hôm nay (hoặc hôm qua nếu hôm nay chưa chạy)."""
    good = {d.day for d in days if d.success > 0}
    cursor = today if today in good else today - timedelta(days=1)
    count = 0
    while cursor in good:
        count += 1
        cursor -= timedelta(days=1)
    return count


@router.get("/etl-runs", response_model=RunListOut, summary="Các vòng chạy pipeline gần nhất (Admin)")
def etl_runs(limit: int = Query(default=20, ge=1, le=200), _admin: UserOut = Depends(require_admin)) -> RunListOut:
    with _connect() as conn:
        run_ids = [r[0] for r in conn.execute(
            "SELECT run_id FROM dw.etl_run_log GROUP BY run_id ORDER BY max(started_at) DESC LIMIT %s", (limit,)
        ).fetchall()]
        total = conn.execute("SELECT count(DISTINCT run_id) FROM dw.etl_run_log").fetchone()[0]
        rows = conn.execute(
            "SELECT run_id, step, status, started_at, finished_at, rows_read, rows_inserted, rows_dropped, error_message "
            "FROM dw.etl_run_log WHERE run_id = ANY(%s) ORDER BY started_at, log_key", (run_ids,)
        ).fetchall() if run_ids else []
    grouped: dict[str, list[RunStep]] = {rid: [] for rid in run_ids}
    for run_id, *rest in rows:
        grouped[run_id].append(RunStep(**dict(zip(RunStep.model_fields, rest))))
    data = []
    for run_id in run_ids:
        steps = grouped[run_id]
        finishes = [s.finished_at for s in steps if s.finished_at]
        data.append(RunOut(run_id=run_id, started_at=min(s.started_at for s in steps),
                           finished_at=max(finishes) if finishes else None,
                           status=overall_status([s.status for s in steps]),
                           rows_inserted=sum(s.rows_inserted or 0 for s in steps if s.step == "dw"),
                           steps=steps))
    return RunListOut(total=int(total), data=data)


@router.get("/etl-runs/summary", response_model=RunSummaryOut, summary="Tóm tắt vòng chạy theo ngày (Admin)")
def etl_runs_summary(days: int = Query(default=14, ge=1, le=90), _admin: UserOut = Depends(require_admin)) -> RunSummaryOut:
    with _connect() as conn:
        rows = conn.execute(
            """
            WITH runs AS (
                SELECT run_id, (min(started_at) AT TIME ZONE 'Asia/Ho_Chi_Minh')::date AS day,
                       bool_and(status = 'failed') AS all_failed,
                       bool_or(status = 'dry_run') AND bool_and(status = 'dry_run') AS dry,
                       coalesce(sum(rows_inserted) FILTER (WHERE step = 'dw'), 0) AS inserted
                FROM dw.etl_run_log GROUP BY run_id
            )
            SELECT day, count(*), count(*) FILTER (WHERE NOT all_failed AND NOT dry),
                   count(*) FILTER (WHERE all_failed), sum(inserted)
            FROM runs WHERE day >= (now() AT TIME ZONE 'Asia/Ho_Chi_Minh')::date - %s
            GROUP BY day ORDER BY day
            """,
            (days,),
        ).fetchall()
        last = conn.execute("SELECT max(started_at) FROM dw.etl_run_log").fetchone()[0]
        last_status = None
        if last:
            statuses = [r[0] for r in conn.execute(
                "SELECT status FROM dw.etl_run_log WHERE run_id = "
                "(SELECT run_id FROM dw.etl_run_log ORDER BY started_at DESC LIMIT 1)").fetchall()]
            last_status = overall_status(statuses)
        today = conn.execute("SELECT (now() AT TIME ZONE 'Asia/Ho_Chi_Minh')::date").fetchone()[0]
    summary = [DaySummary(day=r[0], runs=r[1], success=r[2], failed=r[3], rows_inserted=int(r[4] or 0)) for r in rows]
    return RunSummaryOut(days=summary, consecutive_days=consecutive_success_days(summary, today),
                         last_run_at=last, last_status=last_status)


@router.get("/data-quality", response_model=QualityOut, summary="Kết quả kiểm tra chất lượng dữ liệu (Admin)")
def data_quality(run_id: str | None = Query(default=None, max_length=64),
                 _admin: UserOut = Depends(require_admin)) -> QualityOut:
    with _connect() as conn:
        if run_id is None:
            row = conn.execute("SELECT run_id FROM dw.data_quality_log WHERE run_id IS NOT NULL "
                               "ORDER BY checked_at DESC LIMIT 1").fetchone()
            run_id = row[0] if row else None
        # Gộp theo (loại kiểm tra, nguồn): kiểm tra trùng nội dung ghi một dòng cho mỗi nền tảng x kỳ (hàng trăm dòng)
        rows = conn.execute(
            """
            SELECT max(checked_at), run_id, source_name, check_type, sum(rows_checked)::int, sum(rows_failed)::int,
                   CASE WHEN count(*) > 1 THEN count(*) || ' dòng chi tiết (nền tảng x kỳ)' ELSE max(details) END
            FROM dw.data_quality_log WHERE run_id IS NOT DISTINCT FROM %s
            GROUP BY run_id, source_name, check_type
            ORDER BY 6 DESC, check_type
            """,
            (run_id,),
        ).fetchall()
    data: list[dict[str, Any]] = []
    for r in rows:
        checked, failed = int(r[4]), int(r[5])
        data.append(dict(checked_at=r[0], run_id=r[1], source_name=r[2], check_type=r[3], rows_checked=checked,
                         rows_failed=failed, fail_rate=round(failed / checked, 4) if checked else 0.0, details=r[6]))
    return QualityOut(run_id=run_id, data=[QualityRow(**d) for d in data])
