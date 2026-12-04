"""Bản tin tuần (X3): 7 ngày dữ liệu gần nhất so với 7 ngày liền trước, theo nền tảng, kèm cảnh báo đang mở.

Mốc "gần nhất" là ngày mới nhất có đánh giá trong kho (không phải hôm nay), để vòng thu thập lỡ một hai ngày
thì bản tin vẫn so đúng hai tuần dữ liệu và ghi rõ khoảng ngày.
"""

from __future__ import annotations

from datetime import date, timedelta
from html import escape
from typing import Any

MIN_SAMPLE = 30

_PERIOD_SQL = """
SELECT p.platform_name,
       count(*) FILTER (WHERE t.full_date >  %(mid)s) AS reviews,
       count(*) FILTER (WHERE t.full_date <= %(mid)s) AS prev_reviews,
       count(*) FILTER (WHERE t.full_date >  %(mid)s AND s.sentiment_label = 'tieu_cuc') AS negative,
       count(*) FILTER (WHERE t.full_date <= %(mid)s AND s.sentiment_label = 'tieu_cuc') AS prev_negative
FROM dw.fact_review f
JOIN dw.dim_time t USING (time_key)
JOIN dw.dim_platform p USING (platform_key)
JOIN (SELECT DISTINCT ON (review_key) review_key, sentiment_label FROM dw.fact_review_sentiment
      ORDER BY review_key, model_key DESC) s USING (review_key)
WHERE t.full_date > %(start)s AND t.full_date <= %(end)s
GROUP BY 1 ORDER BY 1
"""


def _rate(negative: int, total: int) -> float | None:
    return round(100 * negative / total, 1) if total else None


def summarize(rows: list[tuple]) -> list[dict[str, Any]]:
    """Mỗi nền tảng: số đánh giá, tỷ lệ tiêu cực hai tuần và mức đổi (điểm phần trăm, chỉ khi cả hai tuần đủ mẫu)."""
    out = []
    for name, reviews, prev, negative, prev_negative in rows:
        rate, prev_rate = _rate(negative, reviews), _rate(prev_negative, prev)
        enough = reviews >= MIN_SAMPLE and prev >= MIN_SAMPLE
        out.append({"platform": name, "reviews": reviews, "prev_reviews": prev, "negative_rate": rate,
                    "prev_negative_rate": prev_rate, "change": round(rate - prev_rate, 1) if enough else None,
                    "low_sample": not enough})
    return sorted(out, key=lambda r: (r["change"] is None, -(r["change"] or 0), r["platform"]))


def _vn(value: float | None) -> str:
    return "–" if value is None else str(value).replace(".", ",")


def render(start: date, end: date, platforms: list[dict[str, Any]], alerts: int) -> tuple[str, str]:
    subject = f"[EduVision BI] Bản tin tuần {start:%d/%m} – {end:%d/%m/%Y}"
    total, prev = sum(p["reviews"] for p in platforms), sum(p["prev_reviews"] for p in platforms)
    cells = []
    for p in platforms:
        change = "ít mẫu" if p["low_sample"] else f"{'+' if p['change'] > 0 else ''}{_vn(p['change'])}"
        cells.append(f"<tr><td>{escape(p['platform'])}</td><td align=right>{p['reviews']}</td>"
                     f"<td align=right>{_vn(p['negative_rate'])}</td><td align=right>{change}</td></tr>")
    html = (f"<h2>Bản tin tuần EduVision BI</h2><p>Dữ liệu từ {start:%d/%m/%Y} đến {end:%d/%m/%Y}: "
            f"<b>{total}</b> đánh giá (tuần trước: {prev}). Cảnh báo đang mở: <b>{alerts}</b>.</p>"
            "<table border=1 cellpadding=6 cellspacing=0><tr><th>Nền tảng</th><th>Số đánh giá</th>"
            "<th>Tỷ lệ tiêu cực (%)</th><th>Đổi so với tuần trước (điểm %)</th></tr>" + "".join(cells) + "</table>"
            f"<p>Nền tảng có dưới {MIN_SAMPLE} đánh giá ở một trong hai tuần thì không tính mức đổi. "
            "Tuần gần nhất có thể chưa thu thập đủ.</p>")
    return subject, html


def weekly_digest(conn) -> dict[str, Any] | None:
    with conn.cursor() as cur:
        cur.execute("SELECT max(t.full_date) FROM dw.fact_review f JOIN dw.dim_time t USING (time_key)")
        end = cur.fetchone()[0]
        if end is None:
            return None
        cur.execute(_PERIOD_SQL, {"start": end - timedelta(days=14), "mid": end - timedelta(days=7), "end": end})
        platforms = summarize(cur.fetchall())
        cur.execute("SELECT count(*) FROM dw.v_alert_open")
        alerts = int(cur.fetchone()[0])
    start = end - timedelta(days=6)
    subject, html = render(start, end, platforms, alerts)
    return {"start_date": start, "end_date": end, "open_alerts": alerts, "platforms": platforms,
            "subject": subject, "html": html}
