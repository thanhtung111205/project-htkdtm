"""Dọn bình luận YouTube thuộc video lạc đề đã nạp vào kho trước khi bộ thu có bộ lọc.

Dữ liệu thô không lưu mã video, nên hỏi lại YouTube Data API theo mã bình luận để biết video, rồi áp đúng quy tắc
`video_decision` của bộ thu. Bình luận mà API không còn trả về (đã xóa hoặc ẩn) được GIỮ LẠI vì không kết luận được.

    python src/etl/maintenance/loc_youtube.py                 # chỉ xét và ghi báo cáo, KHÔNG xóa
    python src/etl/maintenance/loc_youtube.py --apply         # xóa khỏi CSDL và tệp CSV đã thu; BẮT BUỘC đã sao lưu CSDL trước

Mã video của từng bình luận được lưu đệm trong --out để chạy lại không tốn hạn mức.
"""

from __future__ import annotations

import argparse
import csv
import json
import shutil
import sys
import time
from collections import defaultdict
from pathlib import Path

ETL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ETL / "collectors"))
sys.path.insert(0, str(ETL))

from collector_utils import read_env_value, select_platforms  # noqa: E402
from youtube_collector import Quota, api_get, video_decision  # noqa: E402

BATCH = 50
# Thứ tự xóa: bảng con trước bảng cha.
DELETES = (
    ("dw.fact_review_aspect", "review_key IN (SELECT review_key FROM bo)"),
    ("dw.fact_review_sentiment", "review_key IN (SELECT review_key FROM bo)"),
    ("app.review_feedback", "review_key IN (SELECT review_key FROM bo)"),
    ("dw.fact_review", "review_key IN (SELECT review_key FROM bo)"),
    ("clean.review_text", "review_key IN (SELECT review_key FROM bo)"),
)


def chunks(items: list[str]):
    for i in range(0, len(items), BATCH):
        yield items[i:i + BATCH]


def lookup(endpoint: str, ids: list[str], cache_file: Path, pick, key: str, quota: Quota, sleep: float) -> dict:
    """Tra theo lô, lưu đệm. Mã không được trả về ghi là null."""
    cache = json.loads(cache_file.read_text(encoding="utf-8")) if cache_file.is_file() else {}
    todo = [i for i in ids if i not in cache]
    for n, batch in enumerate(chunks(todo), 1):
        if not quota.can(1):
            raise SystemExit("Sắp hết hạn mức YouTube; chạy lại sau, phần đã tra được lưu đệm.")
        found = api_get(endpoint, {"part": "snippet", "id": ",".join(batch)}, key).get("items", [])
        quota.spend(1)
        got = {item["id"]: pick(item) for item in found}
        cache.update({i: got.get(i) for i in batch})
        if n % 20 == 0 or n * BATCH >= len(todo):
            cache_file.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
            print(f"  {endpoint}: {min(n * BATCH, len(todo))}/{len(todo)}")
        time.sleep(sleep)
    return cache


def classify(rows: list[tuple[str, str]], comment_video: dict, videos: dict, platforms: dict) -> list[dict]:
    """rows: (mã bình luận, nền tảng). Trả về quyết định cho từng bình luận."""
    result = []
    for review_id, product in rows:
        video_id = comment_video.get(review_id)
        info = videos.get(video_id) if video_id else None
        if not info:
            decision = "giu_khong_tra_duoc"
        else:
            decision = video_decision(platforms[product], video_id, info["title"], info["channel"])
        result.append({"review_id": review_id, "product": product, "video_id": video_id or "",
                       "title": (info or {}).get("title", ""), "channel": (info or {}).get("channel", ""),
                       "decision": decision})
    return result


def delete_reviews(conn, review_ids: list[str]) -> dict[str, int]:
    """Xóa các bình luận khỏi dw, clean và raw trong một giao dịch (người gọi commit)."""
    counts: dict[str, int] = {}
    with conn.cursor() as cur:
        cur.execute("CREATE TEMP TABLE bo_raw (review_id text PRIMARY KEY) ON COMMIT DROP")
        cur.executemany("INSERT INTO bo_raw VALUES (%s) ON CONFLICT DO NOTHING", [(i,) for i in review_ids])
        cur.execute("CREATE TEMP TABLE bo ON COMMIT DROP AS SELECT c.review_key FROM clean.review_text c "
                    "JOIN bo_raw b ON b.review_id = c.review_id WHERE c.source = 'youtube'")
        cur.execute("UPDATE clean.review_text SET near_dup_of = NULL WHERE near_dup_of IN (SELECT review_key FROM bo)")
        for table, where in DELETES:
            cur.execute("SELECT to_regclass(%s) IS NOT NULL", (table,))
            if cur.fetchone()[0]:
                cur.execute(f"DELETE FROM {table} WHERE {where}")
                counts[table] = cur.rowcount
        cur.execute("DELETE FROM raw.review_raw WHERE source = 'youtube' AND review_id IN (SELECT review_id FROM bo_raw)")
        counts["raw.review_raw"] = cur.rowcount
    return counts


def clean_csvs(raw_dir: Path, drop: set[str], backup_dir: Path) -> tuple[int, int]:
    """Bỏ các bình luận đó khỏi tệp CSV đã thu (nếu không, `run_pipeline.py --skip-collect` sẽ nạp lại).

    Bản gốc của mỗi tệp bị sửa được chép sang backup_dir. Tệp gán nhãn không bị đụng tới. Trả về (số tệp, số dòng bỏ).
    """
    paths = [p for folder in ("incoming", "context_incoming") for p in (raw_dir / folder).rglob("youtube_*.csv")]
    paths.append(raw_dir / "reviews.csv")
    files = removed = 0
    for path in sorted(paths):
        if not path.is_file() or path.name == "youtube_videos_log.csv":
            continue
        with open(path, encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            fields, rows = reader.fieldnames, list(reader)
        kept = [r for r in rows if r.get("review_id") not in drop]
        if len(kept) == len(rows):
            continue
        original = backup_dir / path.relative_to(raw_dir)
        original.parent.mkdir(parents=True, exist_ok=True)
        if not original.exists():
            shutil.copy2(path, original)
        with open(path, "w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            writer.writerows(kept)
        files += 1
        removed += len(rows) - len(kept)
    return files, removed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Dọn bình luận YouTube thuộc video lạc đề")
    parser.add_argument("--out", type=Path, default=ETL.parents[1] / "data" / "backup" / "loc_youtube")
    parser.add_argument("--env-file", type=Path, default=ETL.parents[1] / ".env")
    parser.add_argument("--sleep", type=float, default=0.3)
    parser.add_argument("--apply", action="store_true", help="xóa thật (đã sao lưu trước)")
    args = parser.parse_args(argv)
    from common import connect  # nạp muộn: kiểm thử phân loại không cần thư viện CSDL

    key = read_env_value("YOUTUBE_API_KEY")
    if not key:
        print("Thiếu YOUTUBE_API_KEY.", file=sys.stderr)
        return 3
    platforms = {p["id"]: p for p in select_platforms(None)}
    args.out.mkdir(parents=True, exist_ok=True)
    with connect(args.env_file) as conn, conn.cursor() as cur:
        cur.execute("SELECT review_id, product FROM raw.review_raw WHERE source = 'youtube' ORDER BY review_id")
        rows = cur.fetchall()
    quota = Quota(10000, 300)
    comment_video = lookup("commentThreads", [r[0] for r in rows], args.out / "binh_luan_video.json",
                           lambda item: item["snippet"].get("videoId"), key, quota, args.sleep)
    video_ids = sorted({v for v in comment_video.values() if v})
    videos = lookup("videos", video_ids, args.out / "video.json",
                    lambda item: {"title": item["snippet"].get("title", ""),
                                  "channel": item["snippet"].get("channelTitle", "")}, key, quota, args.sleep)
    result = classify(rows, comment_video, videos, platforms)

    with open(args.out / "quyet_dinh.csv", "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(result[0]))
        writer.writeheader()
        writer.writerows(result)
    summary: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for item in result:
        summary[item["product"]][item["decision"]] += 1
    print(f"Hạn mức YouTube đã dùng: {quota.used}")
    for product, counts in sorted(summary.items()):
        print(f"  {product:14} " + ", ".join(f"{k}={v}" for k, v in sorted(counts.items())))
    drop = [i["review_id"] for i in result if i["decision"].startswith("bo_")]
    print(f"Tổng {len(result)} bình luận; sẽ bỏ {len(drop)}")
    if not args.apply:
        print("Chưa xóa gì (thêm --apply để xóa).")
        return 0
    with connect(args.env_file) as conn:
        counts = delete_reviews(conn, drop)
        conn.commit()
    print("Đã xóa:", counts)
    files, removed = clean_csvs(ETL.parents[1] / "data" / "raw", set(drop), args.out / "csv_goc")
    print(f"Tệp CSV đã lọc: {files} tệp, bỏ {removed} dòng (bản gốc ở {args.out / 'csv_goc'})")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
