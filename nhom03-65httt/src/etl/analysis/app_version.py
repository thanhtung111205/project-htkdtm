"""Phân tích cảm xúc theo phiên bản ứng dụng và cảnh báo bản phát hành bị đánh giá thấp (N5a).

dw.fact_review KHÔNG có khóa phiên bản, nên nối qua clean.review_text (source, review_id) với raw.review_raw.app_version.
- Chỉ xét phiên bản có từ min_reviews đánh giá có sao (config/app_version.yml, đề cương: 30).
- Đánh giá không có phiên bản gom vào nhóm riêng (khong_ro_phien_ban): được thống kê nhưng không cảnh báo, không vào dim_app_version.
- dw.dim_app_version điền từ dữ liệu: mỗi (nền tảng, phiên bản đủ ngưỡng) một dòng; release_date là NGÀY CÓ ĐÁNH GIÁ ĐẦU TIÊN
  của phiên bản đó (xấp xỉ, không phải ngày phát hành thật của cửa hàng); release_notes để trống.
- Cảnh báo ghi dw.fact_alert với metric_name = <prefix>:<phiên bản>, time_key = ngày đánh giá đầu tiên; chạy lại không trùng.

    python src/etl/analysis/app_version.py [--dry-run] [--all] [--platform TEN]
"""

from __future__ import annotations

import argparse
import math
import sys
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import yaml

ETL_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ETL_DIR))

from common import connect, project_root  # noqa: E402


def load_config(path: Path | None = None) -> dict:
    return yaml.safe_load((path or project_root() / "config" / "app_version.yml").read_text(encoding="utf-8"))


@dataclass
class VersionStat:
    platform: str
    version: str
    reviews: int          # đánh giá có sao của phiên bản
    negative: int
    first_seen: date
    rate: float
    other_rate: float     # tỷ lệ tiêu cực của phần còn lại của nền tảng
    z: float
    threshold: float
    is_alert: bool = False


def fetch_rows(conn, platform: str | None = None):
    """(nền tảng, phiên bản hoặc None, ngày đăng, sao) cho mọi đánh giá có sao."""
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT p.platform_name, nullif(btrim(r.app_version), ''),
                   (r.created_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date, f.rating
            FROM dw.fact_review f
            JOIN dw.dim_platform p ON p.platform_key = f.platform_key
            JOIN clean.review_text c ON c.review_key = f.review_key
            JOIN raw.review_raw r ON r.source = c.source AND r.review_id = c.review_id
            WHERE f.rating IS NOT NULL AND r.created_at IS NOT NULL AND (%s::text IS NULL OR p.platform_name = %s)
            """,
            (platform, platform),
        )
        return cur.fetchall()


def analyze(rows, cfg: dict) -> tuple[list[VersionStat], dict]:
    """Trả (thống kê các phiên bản đủ ngưỡng, tóm tắt theo nền tảng gồm nhóm không rõ phiên bản)."""
    plat: dict[str, dict] = {}
    for name, version, day, rating in rows:
        p = plat.setdefault(name, {"n": 0, "neg": 0, "versions": {}})
        neg = 1 if rating <= 2 else 0
        p["n"] += 1
        p["neg"] += neg
        key = version or cfg["no_version_label"]
        v = p["versions"].setdefault(key, {"n": 0, "neg": 0, "first": day})
        v["n"] += 1
        v["neg"] += neg
        v["first"] = min(v["first"], day)
    stats: list[VersionStat] = []
    summary = {}
    for name, p in plat.items():
        no_ver = p["versions"].get(cfg["no_version_label"], {"n": 0})["n"]
        summary[name] = {"reviews": p["n"], "no_version": no_ver,
                         "versions_total": len(p["versions"]) - (1 if no_ver else 0), "versions_eligible": 0}
        for version, v in p["versions"].items():
            if version == cfg["no_version_label"] or v["n"] < cfg["min_reviews"]:
                continue
            summary[name]["versions_eligible"] += 1
            rest_n, rest_neg = p["n"] - v["n"], p["neg"] - v["neg"]
            if rest_n <= 0:
                continue
            other = min(max(rest_neg / rest_n, 0.01), 0.99)
            se = math.sqrt(other * (1 - other) / v["n"])
            rate = v["neg"] / v["n"]
            z = (rate - other) / se
            stats.append(VersionStat(name, version, v["n"], v["neg"], v["first"], rate, other, z,
                                     other + cfg["z_threshold"] * se,
                                     is_alert=rate - other >= cfg["min_gap"] and z >= cfg["z_threshold"]))
    return stats, summary


def today_vn() -> date:
    return datetime.now(timezone(timedelta(hours=7))).date()


def alertable(stats: list[VersionStat], cfg: dict, today: date, all_versions: bool = False) -> list[VersionStat]:
    return [s for s in stats if s.is_alert and (all_versions or (today - s.first_seen).days <= cfg["recent_days"])]


def fill_dim_app_version(conn, stats: list[VersionStat]) -> int:
    n = 0
    with conn.cursor() as cur:
        for s in stats:
            cur.execute(
                """
                INSERT INTO dw.dim_app_version (platform_key, version_name, release_date)
                SELECT platform_key, %s, %s FROM dw.dim_platform WHERE platform_name = %s
                ON CONFLICT (platform_key, version_name) DO UPDATE SET release_date = EXCLUDED.release_date
                """,
                (s.version, s.first_seen, s.platform),
            )
            n += cur.rowcount
    return n


def write_alerts(conn, cfg: dict, alerts: list[VersionStat]) -> int:
    inserted = 0
    with conn.cursor() as cur:
        for s in alerts:
            metric = f"{cfg['metric_name_prefix']}:{s.version}"
            cur.execute(
                """
                INSERT INTO dw.fact_alert (time_key, platform_key, metric_name, metric_value, threshold, detected_at, status)
                SELECT t.time_key, p.platform_key, %s, %s, %s, now(), 'moi'
                FROM dw.dim_platform p JOIN dw.dim_time t ON t.full_date = %s
                WHERE p.platform_name = %s
                  AND NOT EXISTS (SELECT 1 FROM dw.fact_alert a WHERE a.platform_key = p.platform_key
                                  AND a.time_key = t.time_key AND a.metric_name = %s)
                """,
                (metric, round(s.rate, 4), round(s.threshold, 4), s.first_seen, s.platform, metric),
            )
            inserted += cur.rowcount
    return inserted


def run(conn, cfg: dict, platform: str | None = None, all_versions: bool = False, today: date | None = None) -> dict:
    stats, summary = analyze(fetch_rows(conn, platform), cfg)
    alerts = alertable(stats, cfg, today or today_vn(), all_versions)
    return {"stats": stats, "summary": summary, "alerts": alerts,
            "dim_rows": fill_dim_app_version(conn, stats), "inserted": write_alerts(conn, cfg, alerts)}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Cảm xúc theo phiên bản ứng dụng và cảnh báo bản phát hành")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--all", action="store_true", help="cảnh báo mọi phiên bản trong lịch sử, không chỉ bản mới")
    parser.add_argument("--platform")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    cfg = load_config()
    with connect() as conn:
        res = run(conn, cfg, args.platform, args.all)
        conn.rollback() if args.dry_run else conn.commit()
    print(f"Phiên bản đủ ngưỡng: {len(res['stats'])}; dim_app_version ghi {res['dim_rows']} dòng; "
          f"cảnh báo đủ điều kiện {len(res['alerts'])}, ghi mới {res['inserted']}"
          f"{' (dry-run, đã hoàn tác)' if args.dry_run else ''}")
    for name, s in sorted(res["summary"].items()):
        print(f"  {name}: {s['reviews']} đánh giá có sao, không rõ phiên bản {s['no_version']}, "
              f"{s['versions_total']} phiên bản, đủ {cfg['min_reviews']} đánh giá: {s['versions_eligible']}")
    for s in res["alerts"]:
        print(f"  CẢNH BÁO {s.platform} {s.version}: tiêu cực {s.rate:.1%} ({s.negative}/{s.reviews}) "
              f"so với {s.other_rate:.1%}, z={s.z:.1f}, đánh giá đầu {s.first_seen}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
