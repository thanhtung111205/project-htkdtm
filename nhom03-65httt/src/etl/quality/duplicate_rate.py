"""Tỷ lệ đánh giá trùng nội dung theo nền tảng và theo kỳ (tháng), ghi dw.data_quality_log (N5b).

Trùng nội dung = cùng clean.review_text.text_hash trong CÙNG nền tảng và CÙNG tháng (theo ngày đăng, giờ Việt Nam).
Mỗi dòng nhật ký: check_type 'trung_noi_dung', source_name = tên nền tảng, details bắt đầu bằng "[dw] ky=YYYY-MM",
rows_checked = số đánh giá có text_hash trong kỳ, rows_failed = số dòng thừa (tổng số trừ số text_hash khác nhau).
Tỷ lệ trùng = rows_failed / rows_checked. Mỗi lần chạy ghi một đợt dòng mới cùng run_id (dashboard 6 lấy đợt mới nhất).
Đây là kiểm tra theo kỳ; kiểm tra gộp theo nguồn nằm ở check_quality.py. Hai loại dòng phân biệt bằng details.

    python src/etl/quality/duplicate_rate.py [--dry-run] [--platform TEN]
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

ETL_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ETL_DIR))

from common import connect  # noqa: E402

QUERY = """
    SELECT p.platform_name, t.year, t.month, count(*) AS checked, count(*) - count(DISTINCT c.text_hash) AS failed
    FROM dw.fact_review f
    JOIN dw.dim_platform p ON p.platform_key = f.platform_key
    JOIN dw.dim_time t ON t.time_key = f.time_key
    JOIN clean.review_text c ON c.review_key = f.review_key
    WHERE c.text_hash IS NOT NULL AND (%s::text IS NULL OR p.platform_name = %s)
    GROUP BY p.platform_name, t.year, t.month
    ORDER BY p.platform_name, t.year, t.month
"""


def run(conn, run_id: str | None = None, platform: str | None = None) -> list[dict]:
    """Ghi một đợt dòng vào dw.data_quality_log và trả danh sách kết quả. Hàm không commit."""
    run_id = run_id or "dup-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    results = []
    with conn.cursor() as cur:
        cur.execute(QUERY, (platform, platform))
        for name, year, month, checked, failed in cur.fetchall():
            period = f"{year}-{month:02d}"
            details = f"[dw] ky={period} đánh giá trùng nội dung (cùng text_hash) trong cùng nền tảng và tháng; đếm số dòng thừa"
            results.append({"run_id": run_id, "platform": name, "period": period, "rows_checked": checked, "rows_failed": failed})
            cur.execute(
                "INSERT INTO dw.data_quality_log (run_id, source_name, check_type, rows_checked, rows_failed, details) "
                "VALUES (%s, %s, 'trung_noi_dung', %s, %s, %s)",
                (run_id, name, checked, failed, details),
            )
    return results


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Tỷ lệ trùng nội dung theo nền tảng và tháng")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--platform")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    with connect() as conn:
        results = run(conn, platform=args.platform)
        conn.rollback() if args.dry_run else conn.commit()
    print(f"Đã ghi {len(results)} dòng trung_noi_dung{' (dry-run, đã hoàn tác)' if args.dry_run else ''}")
    by_platform: dict[str, list[int]] = {}
    for r in results:
        t = by_platform.setdefault(r["platform"], [0, 0])
        t[0] += r["rows_checked"]
        t[1] += r["rows_failed"]
    for name, (checked, failed) in sorted(by_platform.items()):
        print(f"  {name}: {failed}/{checked} dòng thừa trong kỳ ({failed / checked:.2%})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
