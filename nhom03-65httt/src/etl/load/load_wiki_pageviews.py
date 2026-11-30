"""Nạp lượt xem Wikipedia theo tháng vào clean.wiki_pageviews_monthly (cần migration 0008).

Đọc data/raw/context/wiki_pageviews_monthly.csv do wiki_pageviews_collector.py tạo. Wikimedia có thể chỉnh số liệu cũ
nên lần nạp sau GHI ĐÈ số của cùng (tháng, nền tảng, bài). Nền tảng không có trong dw.dim_platform vẫn được nạp nhưng
được liệt kê để kiểm tra. Hàm không commit.

    python src/etl/load/load_wiki_pageviews.py [--csv data/raw/context/wiki_pageviews_monthly.csv] [--dry-run]
"""

from __future__ import annotations

import argparse
import csv
import sys
from datetime import date
from pathlib import Path

import psycopg

_ETL_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ETL_DIR))

from common import connect, project_root  # noqa: E402

REQUIRED = {"month", "platform", "project", "article", "views"}
DEFAULT_CSV = project_root() / "data" / "raw" / "context" / "wiki_pageviews_monthly.csv"


def _month(value: str) -> date:
    year, month = value.strip()[:7].split("-")
    return date(int(year), int(month), 1)


def read_wiki_pageviews(csv_path: Path) -> list[dict]:
    """Đọc và kiểm tra tệp; lỗi định dạng báo kèm số dòng. Trùng (tháng, nền tảng, bài) thì dòng sau thắng."""
    if not csv_path.is_file():
        raise FileNotFoundError(f"Không tìm thấy tệp lượt xem Wikipedia: {csv_path}")
    rows: dict[tuple, dict] = {}
    with csv_path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        missing = REQUIRED - set(reader.fieldnames or [])
        if missing:
            raise ValueError("Thiếu cột trong wiki_pageviews_monthly.csv: " + ", ".join(sorted(missing)))
        for line, row in enumerate(reader, start=2):
            platform = (row.get("platform") or "").strip()
            project = (row.get("project") or "").strip()
            article = (row.get("article") or "").strip()
            if not (platform and project and article):
                raise ValueError(f"Dòng {line}: thiếu nền tảng, dự án hoặc tên bài")
            try:
                views = int(float(row["views"]))
                item = {"month": _month(row["month"]), "platform_name": platform, "project": project,
                        "article": article, "views": views,
                        "platform_group": (row.get("platform_group") or "").strip() or None}
            except (ValueError, IndexError, TypeError) as exc:
                raise ValueError(f"Dòng {line}: giá trị không hợp lệ ({exc})") from exc
            if views < 0:
                raise ValueError(f"Dòng {line}: lượt xem âm: {views}")
            rows[(item["month"], platform, project, article)] = item
    return list(rows.values())


def latest_month(conn: psycopg.Connection) -> date | None:
    """Tháng mới nhất đã có trong bảng (None khi bảng rỗng hoặc chưa có bảng)."""
    with conn.cursor() as cur:
        cur.execute("SELECT to_regclass('clean.wiki_pageviews_monthly') IS NOT NULL")
        if not cur.fetchone()[0]:
            return None
        cur.execute("SELECT max(month) FROM clean.wiki_pageviews_monthly")
        return cur.fetchone()[0]


def load_wiki_pageviews(conn: psycopg.Connection, rows: list[dict]) -> dict[str, object]:
    with conn.cursor() as cur:
        cur.execute("SELECT to_regclass('clean.wiki_pageviews_monthly') IS NOT NULL")
        if not cur.fetchone()[0]:
            raise RuntimeError("Chưa có bảng clean.wiki_pageviews_monthly: chạy migration 0008 trước.")
        cur.execute("SELECT platform_name FROM dw.dim_platform")
        known = {r[0] for r in cur.fetchall()}
        inserted = updated = 0
        for row in rows:
            cur.execute(
                """
                INSERT INTO clean.wiki_pageviews_monthly (month, platform_name, project, article, views, platform_group)
                VALUES (%(month)s, %(platform_name)s, %(project)s, %(article)s, %(views)s, %(platform_group)s)
                ON CONFLICT (month, platform_name, project, article) DO UPDATE SET
                    views = EXCLUDED.views,
                    platform_group = EXCLUDED.platform_group,
                    loaded_at = now()
                RETURNING (xmax = 0)
                """,
                row,
            )
            if cur.fetchone()[0]:
                inserted += 1
            else:
                updated += 1
    unknown = sorted({r["platform_name"] for r in rows} - known)
    return {"read": len(rows), "inserted": inserted, "updated": updated, "unknown_platforms": unknown}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Nạp lượt xem Wikipedia theo tháng vào clean.wiki_pageviews_monthly")
    parser.add_argument("--csv", type=Path, default=DEFAULT_CSV)
    parser.add_argument("--dry-run", action="store_true", help="Nạp thử rồi hoàn tác, không ghi")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    rows = read_wiki_pageviews(args.csv)
    with connect() as conn:
        result = load_wiki_pageviews(conn, rows)
        if args.dry_run:
            conn.rollback()
        else:
            conn.commit()
    print(f"Đọc {result['read']} dòng: thêm {result['inserted']}, cập nhật {result['updated']}"
          + (" (dry-run, đã hoàn tác)" if args.dry_run else ""))
    if result["unknown_platforms"]:
        print("Nền tảng chưa có trong dw.dim_platform:", ", ".join(result["unknown_platforms"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
