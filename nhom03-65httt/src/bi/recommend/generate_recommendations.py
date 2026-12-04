"""D10: khuyến nghị tự sinh từ kết quả mô hình, ghi vào dw.fact_recommendation. Không dùng LLM, mọi số truy được.

Ba nguồn:
  alert_n4     cảnh báo chưa xử lý trong dw.fact_alert (gộp theo nền tảng, kỳ, khía cạnh);
  forecast_m3  M3 dự báo Sentiment Index tháng đang chạy giảm từ forecast_min_drop điểm so với tháng đã kết thúc;
  aspect_m2    mỗi nền tảng một khía cạnh đáng xử lý nhất của tháng đã kết thúc gần nhất (M2).

Điểm ưu tiên = 100 x tác động x khẩn cấp x tin cậy, ba thành phần đều trong khoảng 0 đến 1 (docs/kpi_bhi.md).
Chạy lại không sinh trùng: xóa các dòng cùng nguồn của những kỳ đang tính rồi ghi lại, trong một giao dịch.

    python src/bi/recommend/generate_recommendations.py [--dry-run]
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src" / "etl"))

CONFIG_FILE = ROOT / "config" / "khuyen_nghi.yml"
RULES_FILE = ROOT / "config" / "recommendations.yml"
VN_TZ = timezone(timedelta(hours=7))
ASPECT_VN = {"Technical": "Kỹ thuật", "Academic": "Học thuật", "Customer Service": "Chăm sóc khách hàng",
             "Pricing": "Giá", "Other": "Khác"}
SOURCES = ("alert_n4", "forecast_m3", "aspect_m2")


def load_yaml(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return min(max(value, low), high)


def level(score: float) -> str:
    return "cao" if score >= 0.66 else "trung_binh" if score >= 0.33 else "thap"


def priority(impact: float, urgency: float, confidence: float) -> float:
    return round(100 * clamp(impact) * clamp(urgency) * clamp(confidence), 2)


def pct(value: float) -> str:
    return f"{value * 100:.1f}".replace(".", ",") + "%"


def num(value: float, digits: int = 1) -> str:
    return f"{value:.{digits}f}".replace(".", ",")


def record(platform_key: int, day: date, aspect: str, source: str, insight: str, numbers: dict, action: str,
           department: str, impact: float, urgency: float, confidence: float, model: str | None) -> dict[str, Any]:
    impact, urgency, confidence = clamp(impact), clamp(urgency), clamp(confidence)
    return {"platform_key": platform_key, "day": day, "aspect_name": aspect, "nguon": source, "insight": insight,
            "so_lieu": {**numbers, "diem_tac_dong": round(impact, 3), "diem_khan_cap": round(urgency, 3)},
            "hanh_dong": action, "bo_phan": department, "tac_dong": level(impact), "khan_cap": level(urgency),
            "tin_cay": round(confidence, 3), "diem_uu_tien": priority(impact, urgency, confidence), "model_name": model}


# ---------------------------------------------------------------- nguồn 1: cảnh báo
def from_alerts(alerts: list[dict]) -> list[dict]:
    """alerts: platform_key, platform_name, day, aspect_name|None, metric_name, value, threshold, status, action, department."""
    grouped: dict[tuple, list[dict]] = {}
    for a in alerts:
        grouped.setdefault((a["platform_key"], a["day"], a["aspect_name"] or "Tổng thể"), []).append(a)
    out = []
    for (platform_key, day, aspect), items in grouped.items():
        def excess(a: dict) -> float:
            return (a["value"] - a["threshold"]) / abs(a["threshold"]) if a["threshold"] else 0.0

        main = max(items, key=excess)
        insight = (f"{main['platform_name']}: {len(items)} cảnh báo chưa xử lý kỳ bắt đầu {day:%d/%m/%Y}; "
                   f"chỉ số {main['metric_name']} = {num(main['value'], 3)}, ngưỡng {num(main['threshold'], 3)}.")
        numbers = {"canh_bao": [{"chi_so": a["metric_name"], "gia_tri": a["value"], "nguong": a["threshold"],
                                 "trang_thai": a["status"]} for a in items]}
        urgency = 1.0 if any(a["status"] == "moi" for a in items) else 0.6
        out.append(record(platform_key, day, aspect, "alert_n4", insight, numbers,
                          main["action"] or "Rà soát các đánh giá tiêu cực của kỳ cảnh báo.",
                          main["department"] or "Product Manager", 0.5 + excess(main), urgency, 0.8, None))
    return out


# ---------------------------------------------------------------- nguồn 2: dự báo M3
def from_forecasts(rows: list[dict], cfg: dict, rules: dict) -> list[dict]:
    """rows: platform_key, platform_name, month, forecast, ci_low, ci_high, last_month, last_actual."""
    out = []
    rule = rules["metrics"]["forecast_sentiment_drop"]
    for r in rows:
        drop = r["last_actual"] - r["forecast"]
        if drop < float(cfg.get("forecast_min_drop", 10)):
            continue
        insight = (f"{r['platform_name']}: M3 dự báo Sentiment Index tháng {r['month']:%m/%Y} là {num(r['forecast'])}, "
                   f"thấp hơn {num(drop)} điểm so với {num(r['last_actual'])} của tháng {r['last_month']:%m/%Y}.")
        numbers = {"du_bao": r["forecast"], "khoang_tin_cay": [r["ci_low"], r["ci_high"]], "thuc_te_gan_nhat": r["last_actual"],
                   "muc_giam": round(drop, 2)}
        width = (r["ci_high"] - r["ci_low"]) if r["ci_high"] is not None and r["ci_low"] is not None else 100.0
        action = rule["action"].format(platform=r["platform_name"], period=f"{r['month']:%m/%Y}",
                                       metric="forecast_sentiment_drop", version="").strip()
        out.append(record(r["platform_key"], r["month"], "Tổng thể", "forecast_m3", insight, numbers, action,
                          rule["department"], drop / 30, 0.8, clamp(1 - width / 120, 0.2, 1.0), "M3_sentiment_index"))
    return out


# ---------------------------------------------------------------- nguồn 3: khía cạnh M2
def from_aspects(rows: list[dict], cfg: dict, rules: dict, impacts: dict[str, tuple[float, float, float]]) -> list[dict]:
    """rows: platform_key, platform_name, month, reviews, aspect_name, mentions, negative, prev_rate|None.

    impacts: khía cạnh -> (effect, ci_low, ci_high) lên Sentiment Index (I5). Mỗi nền tảng chọn một khía cạnh có điểm
    ưu tiên cao nhất, nên khía cạnh mà M2 hay gán nhầm tiêu cực (độ tin cậy thấp) không tự động đứng đầu.
    """
    strongest = max((abs(v[0]) for v in impacts.values() if v[1] * v[2] > 0), default=0.0)
    reliability = cfg.get("do_tin_cay_khia_canh", {})
    best: dict[int, dict] = {}
    for r in rows:
        if r["reviews"] < cfg.get("min_reviews", 30) or r["mentions"] < cfg.get("min_mentions", 20) or not r["negative"]:
            continue
        aspect = r["aspect_name"]
        if aspect not in rules["aspects"]:
            continue
        rate = r["negative"] / r["mentions"]
        share = r["negative"] / r["reviews"]
        effect = impacts.get(aspect)
        significant = effect is not None and effect[1] * effect[2] > 0 and strongest > 0
        weight = abs(effect[0]) / strongest if significant else 0.3
        impact = clamp(share / float(cfg.get("complaint_share_full", 0.3))) * (0.5 + 0.5 * weight)
        change = None if r["prev_rate"] is None else rate - r["prev_rate"]
        urgency = clamp(0.5 + 2 * (change or 0.0), 0.2, 1.0)
        confidence = float(reliability.get(aspect, 0.3)) * clamp(r["mentions"] / 50, 0.4, 1.0)
        name = ASPECT_VN.get(aspect, aspect)
        trend = "" if change is None else f" ({'tăng' if change >= 0 else 'giảm'} {num(abs(change) * 100)} điểm so với 3 tháng trước)"
        insight = (f"{r['platform_name']}: {name} bị chê {r['negative']}/{r['mentions']} lượt nhắc "
                   f"({pct(rate)}) trong tháng {r['month']:%m/%Y}{trend}.")
        numbers = {"luot_nhac": r["mentions"], "luot_tieu_cuc": r["negative"], "so_danh_gia": r["reviews"],
                   "ty_le_tieu_cuc": round(rate, 4), "ty_le_tren_moi_danh_gia": round(share, 4),
                   "ty_le_3_thang_truoc": None if r["prev_rate"] is None else round(r["prev_rate"], 4),
                   "tac_dong_si_moi_diem": None if effect is None else round(effect[0], 4),
                   "tac_dong_co_y_nghia": bool(significant)}
        rule = rules["aspects"][aspect]
        action = rule["action"].format(platform=r["platform_name"], period=f"{r['month']:%m/%Y}",
                                       metric="", version="").strip()
        item = record(r["platform_key"], r["month"], aspect, "aspect_m2", insight, numbers, action, rule["department"],
                      impact, urgency, confidence, "M2_phobert")
        if r["platform_key"] not in best or item["diem_uu_tien"] > best[r["platform_key"]]["diem_uu_tien"]:
            best[r["platform_key"]] = item
    return list(best.values())


# ---------------------------------------------------------------- đọc và ghi CSDL
def _dicts(cur) -> list[dict]:
    names = [c.name for c in cur.description]
    return [dict(zip(names, row)) for row in cur.fetchall()]


def read_alerts(cur) -> list[dict]:
    cur.execute(
        """
        SELECT a.platform_key, p.platform_name, t.full_date AS day, d.aspect_name, a.metric_name,
               a.metric_value::float AS value, a.threshold::float AS threshold, a.status,
               a.recommended_action AS action, a.responsible_department AS department
        FROM dw.fact_alert a
        JOIN dw.dim_platform p USING (platform_key)
        JOIN dw.dim_time t USING (time_key)
        LEFT JOIN dw.dim_aspect d ON d.aspect_key = a.aspect_key
        WHERE a.status <> 'da_xu_ly'
        """
    )
    return _dicts(cur)


def read_forecasts(cur, current: date) -> list[dict]:
    cur.execute(
        """
        SELECT f.platform_key, p.platform_name, t.full_date AS month, f.forecast_value::float AS forecast,
               f.ci_lower::float AS ci_low, f.ci_upper::float AS ci_high,
               last.month_start AS last_month, last.sentiment_index::float AS last_actual
        FROM dw.fact_forecast f
        JOIN dw.dim_model m ON m.model_key = f.model_key AND m.model_name = 'M3_sentiment_index'
        JOIN dw.dim_time t USING (time_key)
        JOIN dw.dim_platform p ON p.platform_key = f.platform_key
        JOIN LATERAL (SELECT v.month_start, v.sentiment_index FROM dw.v_platform_month v
                      WHERE v.platform_key = f.platform_key AND v.month_start < %(current)s AND v.sentiment_index IS NOT NULL
                      ORDER BY v.month_start DESC LIMIT 1) last ON true
        WHERE t.full_date = %(current)s
        """,
        {"current": current},
    )
    return _dicts(cur)


def read_aspects(cur, month: date) -> list[dict]:
    before = (month - timedelta(days=75)).replace(day=1)
    cur.execute(
        """
        WITH counts AS (
            SELECT a.platform_key, date_trunc('month', t.full_date)::date AS month_start, d.aspect_name,
                   count(*) AS mentions, count(*) FILTER (WHERE a.sentiment_label = 'tieu_cuc') AS negative
            FROM dw.fact_review_aspect a
            JOIN dw.dim_time t USING (time_key)
            JOIN dw.dim_aspect d ON d.aspect_key = a.aspect_key
            WHERE t.full_date >= %(history)s AND t.full_date < %(end)s
            GROUP BY 1, 2, 3
        )
        SELECT c.platform_key, p.platform_name, c.month_start AS month, v.new_review_count AS reviews, c.aspect_name,
               c.mentions, c.negative,
               (SELECT sum(h.negative)::float / nullif(sum(h.mentions), 0) FROM counts h
                WHERE h.platform_key = c.platform_key AND h.aspect_name = c.aspect_name
                  AND h.month_start < c.month_start) AS prev_rate
        FROM counts c
        JOIN dw.dim_platform p ON p.platform_key = c.platform_key
        JOIN dw.v_platform_month v ON v.platform_key = c.platform_key AND v.month_start = c.month_start
        WHERE c.month_start = %(month)s
        """,
        {"history": (before - timedelta(days=10)).replace(day=1), "end": (month + timedelta(days=32)).replace(day=1),
         "month": month},
    )
    return _dicts(cur)


def read_impacts(cur) -> dict[str, tuple[float, float, float]]:
    cur.execute("SELECT to_regclass('dw.fact_driver_impact') IS NOT NULL")
    if not cur.fetchone()[0]:
        return {}
    cur.execute("SELECT aspect_name, effect::float, ci_low::float, ci_high::float FROM dw.fact_driver_impact "
                "WHERE target = 'sentiment_index'")
    return {name: (effect, low, high) for name, effect, low, high in cur.fetchall()}


def write(cur, items: list[dict]) -> int:
    """Ghi khuyến nghị; nguồn alert_n4 phản ánh trạng thái hiện tại nên thay toàn bộ, hai nguồn kia thay theo kỳ."""
    cur.execute("DELETE FROM dw.fact_recommendation WHERE nguon = 'alert_n4'")
    for source in ("forecast_m3", "aspect_m2"):
        keys = sorted({int(i["day"].strftime("%Y%m%d")) for i in items if i["nguon"] == source})
        if keys:
            cur.execute("DELETE FROM dw.fact_recommendation WHERE nguon = %s AND time_key = ANY(%s)", (source, keys))
    for i in items:
        d = i["day"]
        time_key = int(d.strftime("%Y%m%d"))
        cur.execute(
            "INSERT INTO dw.dim_time (time_key, full_date, week, month, quarter, year) VALUES (%s, %s, "
            "extract(week FROM %s::date), extract(month FROM %s::date), extract(quarter FROM %s::date), "
            "extract(year FROM %s::date)) ON CONFLICT (time_key) DO NOTHING", (time_key, d, d, d, d, d))
        cur.execute(
            """
            INSERT INTO dw.fact_recommendation (platform_key, time_key, aspect_name, nguon, insight, so_lieu, hanh_dong,
                bo_phan, tac_dong, khan_cap, tin_cay, diem_uu_tien, model_name)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT ON CONSTRAINT uq_fact_recommendation DO UPDATE SET insight = EXCLUDED.insight,
                so_lieu = EXCLUDED.so_lieu, hanh_dong = EXCLUDED.hanh_dong, bo_phan = EXCLUDED.bo_phan,
                tac_dong = EXCLUDED.tac_dong, khan_cap = EXCLUDED.khan_cap, tin_cay = EXCLUDED.tin_cay,
                diem_uu_tien = EXCLUDED.diem_uu_tien, created_at = now()
            """,
            (i["platform_key"], time_key, i["aspect_name"], i["nguon"], i["insight"],
             json.dumps(i["so_lieu"], ensure_ascii=False, default=str), i["hanh_dong"], i["bo_phan"], i["tac_dong"],
             i["khan_cap"], i["tin_cay"], i["diem_uu_tien"], i["model_name"]))
    return len(items)


def run(conn, today: date | None = None, cfg: dict | None = None) -> dict[str, int]:
    """Sinh và ghi khuyến nghị; không commit."""
    cfg = cfg or load_yaml(CONFIG_FILE)
    rules = load_yaml(RULES_FILE)
    today = today or datetime.now(VN_TZ).date()
    current = today.replace(day=1)
    last_month = (current - timedelta(days=1)).replace(day=1)
    with conn.cursor() as cur:
        items = from_alerts(read_alerts(cur))
        items += from_forecasts(read_forecasts(cur, current), cfg, rules)
        items += from_aspects(read_aspects(cur, last_month), cfg, rules, read_impacts(cur))
        write(cur, items)
    return {source: sum(1 for i in items if i["nguon"] == source) for source in SOURCES}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="D10: sinh khuyến nghị vào dw.fact_recommendation")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    from common import connect

    with connect() as conn:
        summary = run(conn)
        if args.dry_run:
            with conn.cursor() as cur:
                cur.execute("SELECT diem_uu_tien, nguon, aspect_name, bo_phan, insight FROM dw.fact_recommendation "
                            "ORDER BY diem_uu_tien DESC LIMIT 12")
                for row in cur.fetchall():
                    print(f"{float(row[0]):6.2f} {row[1]:12s} {row[2]:10s} | {row[3]} | {row[4]}")
        conn.rollback() if args.dry_run else conn.commit()
    print(f"Khuyến nghị: {sum(summary.values())} dòng {summary}{' (dry-run)' if args.dry_run else ''}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
