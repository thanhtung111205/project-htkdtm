"""Mục khuyến nghị hành động từ số liệu thật (G15, đề cương mục 10). GET /api/v1/insights.

Mỗi insight: một phát hiện có số liệu và cỡ mẫu, một hành động đề xuất, bộ phận phụ trách. Không dùng LLM: mọi con số
lấy thẳng từ kho; insight nào thiếu dữ liệu (ví dụ chưa có M2) thì bỏ qua thay vì đoán.
"""

from __future__ import annotations

from datetime import date
from typing import Any

import psycopg
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.core.config import get_settings
from app.core.security import require_user
from app.schemas.auth import UserOut

router = APIRouter(prefix="/api/v1", tags=["Khuyến nghị"])
MIN_REVIEWS = 30
ASPECT_DEPARTMENT = {"Technical": "Đội kỹ thuật", "Academic": "Product Manager",
                     "Customer Service": "Customer Success", "Pricing": "Marketing và Kinh doanh",
                     "Other": "Product Manager"}
ASPECT_VI = {"Technical": "kỹ thuật", "Academic": "học thuật", "Customer Service": "chăm sóc khách hàng",
             "Pricing": "giá", "Other": "khác"}


class Insight(BaseModel):
    key: str
    title: str
    finding: str
    action: str
    department: str
    severity: str  # info | warning | critical
    data: dict[str, Any] = {}


class InsightsOut(BaseModel):
    month: date | None
    data: list[Insight]


def _num(x: float, digits: int = 1) -> str:
    return f"{x:.{digits}f}".replace(".", ",")


def _pct(x: float) -> str:
    return _num(x * 100) + "%"


def build_insights(rows: dict[str, list[tuple]], month: date | None) -> list[Insight]:
    """Hàm thuần: nhận các tập số liệu đã truy vấn, trả danh sách insight (kiểm thử không cần CSDL)."""
    out: list[Insight] = []
    label = f"tháng {month.month}/{month.year}" if month else "kỳ gần nhất"
    ranked = [r for r in rows.get("latest", []) if r[1] >= MIN_REVIEWS and r[2] is not None]
    if len(ranked) >= 2:
        best = max(ranked, key=lambda r: r[2])
        worst = min(ranked, key=lambda r: r[2])
        out.append(Insight(
            key="xep_hang", title=f"Khoảng cách cảm xúc giữa các nền tảng {label}",
            finding=(f"{best[0]} dẫn đầu Sentiment Index {_num(best[2])} ({best[1]} đánh giá); {worst[0]} thấp nhất "
                     f"{_num(worst[2])} ({worst[1]} đánh giá). Chỉ xét nền tảng có từ {MIN_REVIEWS} đánh giá."),
            action=f"Phân tích các đánh giá tiêu cực của {worst[0]} để tìm nguyên nhân; học hỏi điểm mạnh được khen ở {best[0]}.",
            department="Product Manager", severity="warning" if worst[2] < 0 else "info",
            data={"best": best[0], "best_si": best[2], "worst": worst[0], "worst_si": worst[2]}))
    changes = [r for r in rows.get("change", []) if r[1] >= MIN_REVIEWS and r[3] >= MIN_REVIEWS]
    if changes:
        drop = min(changes, key=lambda r: r[2] - r[4])
        delta = drop[2] - drop[4]
        if delta < -5:
            out.append(Insight(
                key="giam_manh", title=f"{drop[0]} giảm cảm xúc mạnh nhất {label}",
                finding=f"Sentiment Index của {drop[0]} giảm {_num(abs(delta))} điểm so với tháng trước ({_num(drop[4])} → {_num(drop[2])}).",
                action="Đối chiếu với bảng sự kiện (bản cập nhật, khuyến mãi kết thúc, sự cố) trong cùng tháng; phản hồi các đánh giá 1-2 sao trong 48 giờ.",
                department="Customer Success", severity="critical" if delta < -15 else "warning",
                data={"platform": drop[0], "delta": delta}))
    aspects = rows.get("aspects", [])
    if aspects:
        top = max(aspects, key=lambda r: r[2] / r[1] if r[1] else 0)
        if top[1] >= 20:
            share = top[2] / top[1]
            out.append(Insight(
                key="khia_canh", title=f"Khía cạnh bị chê nhiều nhất: {ASPECT_VI.get(top[0], top[0])}",
                finding=f"{_pct(share)} trong {top[1]} lượt nhắc khía cạnh {ASPECT_VI.get(top[0], top[0])} (3 tháng gần nhất, mô hình M2) là tiêu cực.",
                action="Ưu tiên khắc phục khía cạnh này trong lộ trình sản phẩm quý tới và theo dõi tỷ lệ tiêu cực hằng tháng.",
                department=ASPECT_DEPARTMENT.get(top[0], "Product Manager"), severity="warning" if share > 0.5 else "info",
                data={"aspect": top[0], "mentions": top[1], "negative_share": share}))
    mismatch = [r for r in rows.get("mismatch", []) if r[1] >= MIN_REVIEWS]
    if mismatch:
        top = max(mismatch, key=lambda r: r[2] / r[1])
        rate = top[2] / top[1]
        if rate >= 0.05:
            out.append(Insight(
                key="lech_pha", title=f"Lệch pha số sao và nội dung ở {top[0]}",
                finding=f"{_pct(rate)} đánh giá có sao của {top[0]} (3 tháng, {top[1]} đánh giá) có số sao trái ngược nội dung.",
                action="Không chỉ nhìn điểm sao trung bình: đọc nhóm đánh giá 5 sao nhưng nội dung tiêu cực để phát hiện vấn đề bị che khuất.",
                department="Product Manager", severity="info", data={"platform": top[0], "rate": rate}))
    open_alerts = rows.get("alerts", [])
    if open_alerts:
        total = sum(r[1] for r in open_alerts)
        busiest = max(open_alerts, key=lambda r: r[1])
        out.append(Insight(
            key="canh_bao_mo", title=f"{total} cảnh báo chưa xử lý",
            finding="Theo bộ phận: " + "; ".join(f"{r[0] or 'chưa gán'} {r[1]}" for r in open_alerts) + ".",
            action=f"{busiest[0] or 'Product Manager'} cần xử lý trước; đổi trạng thái trên trang Cảnh báo khi đã có phản hồi.",
            department=busiest[0] or "Product Manager", severity="warning" if total >= 5 else "info",
            data={"total": total}))
    forecast = rows.get("forecast", [])
    if forecast:
        falling = [r for r in forecast if r[2] is not None and r[1] < r[2] - 5]
        if falling:
            worst = min(falling, key=lambda r: r[1] - r[2])
            out.append(Insight(
                key="du_bao", title=f"M3 dự báo {worst[0]} tiếp tục giảm",
                finding=f"Sentiment Index dự báo kỳ tới {_num(worst[1])}, thấp hơn tháng gần nhất ({_num(worst[2])}).",
                action="Chuẩn bị trước phương án truyền thông và hỗ trợ; kiểm tra các thay đổi sắp phát hành.",
                department="Ban điều hành", severity="warning", data={"platform": worst[0]}))
    return out


@router.get("/insights", response_model=InsightsOut, summary="Khuyến nghị hành động từ số liệu thật")
def insights(_user: UserOut = Depends(require_user)) -> InsightsOut:
    url = get_settings().database_url
    if not url:
        raise HTTPException(status_code=503, detail="Chưa cấu hình cơ sở dữ liệu")
    try:
        with psycopg.connect(url, connect_timeout=3, options="-c statement_timeout=5000") as conn:
            conn.read_only = True
            month = conn.execute(
                "SELECT max(month_start) FROM dw.v_platform_month "
                "WHERE month_start < date_trunc('month', now() AT TIME ZONE 'Asia/Ho_Chi_Minh')").fetchone()[0]
            rows: dict[str, list[tuple]] = {}
            rows["latest"] = conn.execute(
                "SELECT platform_name, new_review_count, sentiment_index::float FROM dw.v_platform_month "
                "WHERE month_start = %s", (month,)).fetchall()
            rows["change"] = conn.execute(
                """SELECT a.platform_name, a.new_review_count, a.sentiment_index::float, b.new_review_count,
                          b.sentiment_index::float
                   FROM dw.v_platform_month a JOIN dw.v_platform_month b
                     ON b.platform_name = a.platform_name AND b.month_start = (a.month_start - interval '1 month')::date
                   WHERE a.month_start = %s""", (month,)).fetchall()
            if conn.execute("SELECT to_regclass('dw.v_aspect_month') IS NOT NULL").fetchone()[0]:
                rows["aspects"] = conn.execute(
                    "SELECT aspect_name, sum(mentions)::int, sum(negative_mentions)::int FROM dw.v_aspect_month "
                    "WHERE month_start > (%s::date - interval '3 month') AND aspect_name <> 'Other' GROUP BY 1",
                    (month,)).fetchall()
            rows["mismatch"] = conn.execute(
                """SELECT p.platform_name, count(*) FILTER (WHERE f.is_mismatch IS NOT NULL)::int,
                          count(*) FILTER (WHERE f.is_mismatch)::int
                   FROM dw.fact_review f JOIN dw.dim_platform p USING (platform_key) JOIN dw.dim_time t USING (time_key)
                   WHERE t.full_date > (%s::date - interval '2 month') AND f.rating IS NOT NULL GROUP BY 1""",
                (month,)).fetchall()
            rows["alerts"] = conn.execute(
                "SELECT responsible_department, count(*)::int FROM dw.fact_alert WHERE status <> 'da_xu_ly' "
                "GROUP BY 1 ORDER BY 2 DESC").fetchall()
            rows["forecast"] = conn.execute(
                """SELECT p.platform_name, f.forecast_value::float, last.sentiment_index::float
                   FROM dw.fact_forecast f JOIN dw.dim_model m USING (model_key) JOIN dw.dim_time t USING (time_key)
                   JOIN dw.dim_platform p USING (platform_key)
                   LEFT JOIN dw.v_platform_month last ON last.platform_name = p.platform_name AND last.month_start = %s
                   WHERE m.model_name = 'M3_sentiment_index' AND t.full_date > %s""", (month, month)).fetchall()
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail=f"Không truy vấn được CSDL ({type(exc).__name__})") from exc
    return InsightsOut(month=month, data=build_insights(rows, month))
