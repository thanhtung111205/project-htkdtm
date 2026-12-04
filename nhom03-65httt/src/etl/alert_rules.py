"""Ba quy tắc cảnh báo theo tháng của đề cương mục 10 (G25), ghi vào dw.fact_alert.

  1. aspect_negative_rate: tỷ lệ lượt nhắc tiêu cực của một khía cạnh (M2) vượt ngưỡng.
  2. forecast_sentiment_drop: M3 dự báo Sentiment Index tháng tới giảm quá mức so với tháng đã kết thúc gần nhất.
  3. share_of_voice_drop: nền tảng mất tỷ trọng đánh giá trong nhóm so với trung bình các tháng trước.

Ngưỡng ở config/alert_rules.yml. Chỉ xét tháng đã kết thúc; chạy lại không sinh trùng (khóa: tháng, nền tảng, chỉ số,
khía cạnh). generate_alerts.run() gọi write_rule_alerts() rồi điền khuyến nghị cho cả các cảnh báo này.

    python src/etl/alert_rules.py [--dry-run] [--all]
"""

from __future__ import annotations

import argparse
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import yaml

ETL_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ETL_DIR))

from common import connect, project_root  # noqa: E402

CONFIG_FILE = project_root() / "config" / "alert_rules.yml"
VN_TZ = timezone(timedelta(hours=7))
MONTHLY_METRICS = {"aspect_negative_rate", "forecast_sentiment_drop", "share_of_voice_drop"}


def load_config(path: Path = CONFIG_FILE) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def month_start(d: date) -> date:
    return d.replace(day=1)


def window(today: date, recent_days: int, all_periods: bool) -> tuple[date, date]:
    """Khoảng tháng được xét: [từ, trước) ; 'trước' là đầu tháng hiện tại (chỉ tháng đã kết thúc)."""
    end = month_start(today)
    start = date(2000, 1, 1) if all_periods else month_start(today - timedelta(days=recent_days))
    return start, end


# ---------------------------------------------------------------- tính ứng viên (thuần, kiểm thử không cần CSDL)
def aspect_candidates(rows: list[tuple], threshold: float, min_mentions: int, min_increase: float = 0.0,
                      baseline_months: int = 3, start: date | None = None, end: date | None = None) -> list[dict]:
    """rows: (month, platform_key, aspect_key, mentions, negative), có thể gồm cả các tháng trước khoảng xét.

    Cảnh báo khi tỷ lệ tiêu cực > threshold VÀ (nếu min_increase > 0) cao hơn trung bình baseline_months tháng trước của
    chính cặp nền tảng x khía cạnh ít nhất min_increase. Lý do: lỗi kỹ thuật hay chăm sóc khách hàng vốn chỉ được nhắc khi
    phàn nàn (tỷ lệ tiêu cực thường trên 85%), nên ngưỡng tuyệt đối đơn thuần sẽ báo động mọi tháng.
    Chưa đủ lịch sử thì chỉ xét ngưỡng tuyệt đối. Ngưỡng trả về là mức phải vượt (max của hai điều kiện).
    """
    series: dict[tuple, list[tuple]] = {}
    pooled: dict[tuple, list[int]] = {}  # (tháng, khía cạnh) -> [lượt nhắc, lượt tiêu cực] của mọi nền tảng
    for month, platform_key, aspect_key, mentions, negative in sorted(rows, key=lambda r: r[0]):
        series.setdefault((platform_key, aspect_key), []).append((month, mentions, negative))
        total = pooled.setdefault((month, aspect_key), [0, 0])
        total[0] += mentions
        total[1] += negative
    out = []
    for (platform_key, aspect_key), points in series.items():
        for i, (month, mentions, negative) in enumerate(points):
            if (start and month < start) or (end and month >= end) or mentions < min_mentions:
                continue
            rate = negative / mentions
            limit = threshold
            history = [n / m for _, m, n in points[max(0, i - baseline_months):i] if m >= min_mentions]
            if min_increase > 0 and len(history) == baseline_months:
                limit = max(threshold, sum(history) / len(history) + min_increase)
            elif min_increase > 0:
                # Chưa đủ lịch sử riêng: so với tỷ lệ chung của khía cạnh này trên mọi nền tảng cùng tháng
                all_mentions, all_negative = pooled[(month, aspect_key)]
                limit = max(threshold, all_negative / all_mentions + min_increase)
            if rate > limit:
                out.append({"month": month, "platform_key": platform_key, "aspect_key": aspect_key,
                            "metric_name": "aspect_negative_rate", "value": round(rate, 4), "threshold": round(limit, 4)})
    return out


def forecast_candidates(rows: list[tuple], max_drop: float) -> list[dict]:
    """rows: (forecast_month, platform_key, forecast_value, last_actual). Cảnh báo khi last_actual - forecast > max_drop."""
    out = []
    for month, platform_key, forecast, actual in rows:
        if forecast is None or actual is None:
            continue
        drop = float(actual) - float(forecast)
        if drop > max_drop:
            out.append({"month": month, "platform_key": platform_key, "aspect_key": None,
                        "metric_name": "forecast_sentiment_drop", "value": round(drop, 4), "threshold": max_drop})
    return out


def share_candidates(series: dict[int, list[tuple]], cfg: dict, start: date, end: date) -> list[dict]:
    """series: platform_key -> [(month, share, group_reviews)] theo thời gian tăng dần."""
    k = int(cfg.get("baseline_months", 3))
    max_drop = float(cfg.get("max_drop", 0.10))
    min_base = float(cfg.get("min_baseline_share", 0.05))
    min_group = int(cfg.get("min_group_reviews", 50))
    out = []
    for platform_key, points in series.items():
        for i in range(k, len(points)):
            month, share, group_reviews = points[i]
            if not (start <= month < end) or share is None or group_reviews < min_group:
                continue
            base = [float(p[1]) for p in points[i - k:i] if p[1] is not None and p[2] >= min_group]
            if len(base) < k:
                continue
            baseline = sum(base) / k
            drop = baseline - float(share)
            if baseline >= min_base and drop >= max_drop:
                out.append({"month": month, "platform_key": platform_key, "aspect_key": None,
                            "metric_name": "share_of_voice_drop", "value": round(drop, 4), "threshold": max_drop})
    return out


# ---------------------------------------------------------------- đọc CSDL
def _aspect_rows(cur, start: date, end: date) -> list[tuple]:
    cur.execute(
        """
        SELECT date_trunc('month', t.full_date)::date, ra.platform_key, ra.aspect_key,
               count(*), count(*) FILTER (WHERE ra.sentiment_label = 'tieu_cuc')
        FROM dw.fact_review_aspect ra JOIN dw.dim_time t ON t.time_key = ra.time_key
        WHERE t.full_date >= %s AND t.full_date < %s
        GROUP BY 1, 2, 3
        """,
        (start, end),
    )
    return cur.fetchall()


def _forecast_rows(cur, model_name: str, today: date) -> list[tuple]:
    """Dự báo cho tháng hiện tại trở đi, so với Sentiment Index thực của tháng ĐÃ KẾT THÚC gần nhất của nền tảng."""
    current = month_start(today)
    cur.execute(
        """
        SELECT t.full_date, f.platform_key, f.forecast_value, last.sentiment_index
        FROM dw.fact_forecast f
        JOIN dw.dim_model m ON m.model_key = f.model_key AND m.model_name = %s
        JOIN dw.dim_time t ON t.time_key = f.time_key
        JOIN LATERAL (
            SELECT fp.sentiment_index FROM dw.fact_platform_period fp JOIN dw.dim_time tp ON tp.time_key = fp.time_key
            WHERE fp.platform_key = f.platform_key AND tp.full_date < %s
            ORDER BY tp.full_date DESC LIMIT 1
        ) last ON true
        WHERE t.full_date >= %s
        """,
        (model_name, current, current),
    )
    return cur.fetchall()


def _share_series(cur) -> dict[int, list[tuple]]:
    cur.execute(
        """
        SELECT fp.platform_key, t.full_date, fp.review_share_in_group,
               sum(fp.new_review_count) OVER (PARTITION BY p.platform_group, t.full_date)
        FROM dw.fact_platform_period fp
        JOIN dw.dim_time t ON t.time_key = fp.time_key
        JOIN dw.dim_platform p ON p.platform_key = fp.platform_key
        ORDER BY fp.platform_key, t.full_date
        """
    )
    series: dict[int, list[tuple]] = {}
    for platform_key, month, share, group_reviews in cur.fetchall():
        series.setdefault(platform_key, []).append((month, share, int(group_reviews or 0)))
    return series


def _insert(cur, alert: dict, detected_at: datetime) -> bool:
    time_key = int(alert["month"].strftime("%Y%m%d"))
    cur.execute(
        """
        INSERT INTO dw.fact_alert (time_key, platform_key, aspect_key, metric_name, metric_value, threshold, detected_at, status)
        SELECT %s, %s, %s, %s, %s, %s, %s, 'moi'
        WHERE NOT EXISTS (
            SELECT 1 FROM dw.fact_alert a
            WHERE a.time_key = %s AND a.platform_key = %s AND a.metric_name = %s
              AND a.aspect_key IS NOT DISTINCT FROM %s
        )
        """,
        (time_key, alert["platform_key"], alert["aspect_key"], alert["metric_name"], alert["value"], alert["threshold"],
         detected_at, time_key, alert["platform_key"], alert["metric_name"], alert["aspect_key"]),
    )
    return cur.rowcount == 1


def write_rule_alerts(conn, cfg: dict | None = None, today: date | None = None, all_periods: bool = False) -> dict:
    """Tính ba quy tắc và ghi cảnh báo mới; không commit. Trả về số ứng viên và số dòng mới theo quy tắc."""
    cfg = cfg or load_config()
    today = today or datetime.now(VN_TZ).date()
    start, end = window(today, int(cfg.get("recent_days", 70)), all_periods)
    summary = {}
    with conn.cursor() as cur:
        a_cfg = cfg.get("aspect_negative_rate", {})
        months = int(a_cfg.get("baseline_months", 3))
        history_start = date(start.year - (1 if start.month <= months else 0), (start.month - months - 1) % 12 + 1, 1)
        aspect = aspect_candidates(_aspect_rows(cur, history_start, end), float(a_cfg.get("threshold", 0.5)),
                                   int(a_cfg.get("min_mentions", 20)), float(a_cfg.get("min_increase", 0.0)),
                                   months, start, end)
        f_cfg = cfg.get("forecast_sentiment_drop", {})
        forecast = forecast_candidates(_forecast_rows(cur, f_cfg.get("model_name", "M3_sentiment_index"), today),
                                       float(f_cfg.get("max_drop", 15)))
        share = share_candidates(_share_series(cur), cfg.get("share_of_voice_drop", {}), start, end)
        detected_at = datetime.now(timezone.utc)
        for name, items in (("aspect_negative_rate", aspect), ("forecast_sentiment_drop", forecast),
                            ("share_of_voice_drop", share)):
            inserted = sum(_insert(cur, item, detected_at) for item in items)
            summary[name] = {"candidates": len(items), "inserted": inserted}
    summary["inserted"] = sum(v["inserted"] for v in summary.values() if isinstance(v, dict))
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="G25: ba quy tắc cảnh báo theo tháng vào dw.fact_alert")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--all", action="store_true", help="quét mọi tháng đã kết thúc, không chỉ tháng gần đây")
    parser.add_argument("--env-file", type=Path, default=None)
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    with connect(args.env_file) as conn:
        summary = write_rule_alerts(conn, all_periods=args.all)
        conn.rollback() if args.dry_run else conn.commit()
    for name in ("aspect_negative_rate", "forecast_sentiment_drop", "share_of_voice_drop"):
        print(f"{name}: {summary[name]['candidates']} ứng viên, {summary[name]['inserted']} cảnh báo mới")
    print("(dry-run, đã hoàn tác)" if args.dry_run else f"Tổng cảnh báo mới: {summary['inserted']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
