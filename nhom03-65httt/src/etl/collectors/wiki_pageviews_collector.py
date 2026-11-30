"""Thu thập lượt xem Wikipedia theo tháng cho các nền tảng (Wikimedia Pageviews API, chính thức và miễn phí).

Lượt xem bài Wikipedia là thước đo mức quan tâm thứ hai bên cạnh Google Trends: lấy từ API chính thức nên ổn định
(không bị chặn 429 như pytrends) và là số tuyệt đối (không chuẩn hóa 0 đến 100), dùng để đối chiếu Trends trong E3
và làm đặc trưng cho M3. Bài viết của từng nền tảng khai báo ở config/platforms.yml (`wiki_articles`, dạng
"<ngôn ngữ>:<tên bài>"); nền tảng chưa có bài Wikipedia thì để danh sách rỗng.

Chỉ lấy THÁNG ĐÃ KẾT THÚC (tới hết tháng trước), chỉ lượt xem của người đọc (agent = user, bỏ bot), mọi thiết bị.
Quy tắc thu thập theo docs/dao_duc_phap_ly.md: giãn cách tối thiểu 2 giây, thử lại khi 429/5xx với độ trễ tăng dần,
User-Agent mô tả rõ mục đích (đặt WIKIMEDIA_USER_AGENT trong .env để thêm cách liên hệ theo chính sách Wikimedia).

Ví dụ (từ thư mục gốc kho):
    python nhom03-65httt/src/etl/collectors/wiki_pageviews_collector.py
    python nhom03-65httt/src/etl/collectors/wiki_pageviews_collector.py --since 2024-01-01 --only DUOLINGO

Kết quả: <out>/wiki_pageviews_monthly.csv (đè tệp; mỗi lần chạy lấy lại cả chuỗi từ --since).
Mã thoát: 0 khi mọi bài lấy được (bài không tồn tại chỉ báo, không tính lỗi); 1 khi có bài lỗi (phần lấy được vẫn
được ghi; mọi bài lỗi thì không ghi đè tệp cũ); 2 khi sai tham số.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.parse
from datetime import date, timedelta
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from collector_utils import (  # noqa: E402
    DEFAULT_OUT, USER_AGENT, CollectorError, check_sleep, http_get, load_config, read_env_value, select_platforms,
    write_csv,
)

API = "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article"
EARLIEST = date(2015, 7, 1)            # Pageviews API chỉ có số liệu từ 07/2015
FIELDS = ["month", "platform", "project", "article", "views", "platform_group"]


class ArticleMissing(CollectorError):
    """Bài không tồn tại hoặc không có lượt xem nào trong khoảng thời gian (API trả 404)."""


def parse_article(spec: str) -> tuple[str, str]:
    """"en:Khan Academy" -> ("en.wikipedia", "Khan_Academy"). Sai dạng thì báo lỗi rõ ràng."""
    lang, sep, title = (spec or "").partition(":")
    lang, title = lang.strip().lower(), title.strip()
    if not sep or not lang.isalpha() or not title:
        raise CollectorError(f"wiki_articles phải có dạng '<ngôn ngữ>:<tên bài>', nhận được {spec!r}")
    return f"{lang}.wikipedia", title.replace(" ", "_")


def last_complete_month_end(today: date) -> date:
    """Ngày cuối của tháng trước (tháng đã kết thúc gần nhất)."""
    return today.replace(day=1) - timedelta(days=1)


def article_url(project: str, article: str, start: date, end: date, agent: str = "user") -> str:
    title = urllib.parse.quote(article, safe="")
    return f"{API}/{project}/all-access/{agent}/{title}/monthly/{start:%Y%m%d}00/{end:%Y%m%d}00"


def parse_items(payload: dict[str, Any]) -> list[tuple[str, int]]:
    """[(YYYY-MM, lượt xem)] từ phản hồi API; timestamp có dạng 2025100100."""
    out = []
    for item in payload.get("items") or []:
        stamp = str(item.get("timestamp") or "")
        if len(stamp) >= 6 and item.get("views") is not None:
            out.append((f"{stamp[:4]}-{stamp[4:6]}", int(item["views"])))
    return out


def fetch_article(project: str, article: str, start: date, end: date, agent: str, user_agent: str) -> list[tuple[str, int]]:
    try:
        body = http_get(article_url(project, article, start, end, agent), headers={"User-Agent": user_agent})
    except CollectorError as exc:
        if "HTTP 404" in str(exc):
            raise ArticleMissing(f"{project}/{article}: không có bài hoặc không có lượt xem") from exc
        raise
    return parse_items(json.loads(body.decode("utf-8")))


def collect(platforms: list[dict[str, Any]], start: date, end: date, agent: str, user_agent: str,
            sleep: float) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Trả về (các dòng CSV, thống kê). Bài thiếu chỉ được báo; lỗi khác (mạng, 429 kéo dài) được đếm là lỗi."""
    rows: list[dict[str, Any]] = []
    stats = {"articles": 0, "ok": 0, "missing": 0, "failed": 0}
    for platform in platforms:
        for spec in platform.get("wiki_articles") or []:
            project, article = parse_article(spec)
            stats["articles"] += 1
            try:
                items = fetch_article(project, article, start, end, agent, user_agent)
                stats["ok"] += 1
                rows += [{"month": month, "platform": platform["id"], "project": project, "article": article,
                          "views": views, "platform_group": platform.get("platform_group", "quoc_te")}
                         for month, views in items]
                print(f" - {platform['id']:<14} {project}/{article}: {len(items)} tháng")
            except ArticleMissing as exc:
                stats["missing"] += 1
                print(f" - {platform['id']:<14} bỏ qua: {exc}", file=sys.stderr)
            except CollectorError as exc:
                stats["failed"] += 1
                print(f" - {platform['id']:<14} {project}/{article}: LỖI {exc}", file=sys.stderr)
            time.sleep(sleep)
    return rows, stats


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    defaults = (load_config().get("defaults") or {}).get("wikipedia") or {}
    parser = argparse.ArgumentParser(description="Thu thập lượt xem Wikipedia theo tháng cho các nền tảng.")
    parser.add_argument("--only", metavar="ID", help="Chỉ một nền tảng (ID khớp platforms.yml); mặc định tất cả")
    parser.add_argument("--since", default=str(defaults.get("since", "2019-01-01")),
                        help="Tháng bắt đầu (YYYY-MM-DD, mặc định lấy từ platforms.yml)")
    parser.add_argument("--agent", default=str(defaults.get("agent", "user")), choices=["user", "all-agents"],
                        help="user: chỉ người đọc (mặc định); all-agents: gồm cả bot")
    parser.add_argument("--sleep", type=float, default=2.0, help="Giây nghỉ giữa các lần gọi (tối thiểu 2)")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT / "context",
                        help="Thư mục lưu wiki_pageviews_monthly.csv")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None, today: date | None = None) -> int:
    args = parse_args(argv)
    try:
        check_sleep(args.sleep)
        platforms = select_platforms(args.only)
        start = max(date.fromisoformat(args.since).replace(day=1), EARLIEST)
        end = last_complete_month_end(today or date.today())
        if end < start:
            raise CollectorError(f"--since {args.since} chưa có tháng nào kết thúc")
        for platform in platforms:          # kiểm tra cấu hình trước khi gọi mạng
            for spec in platform.get("wiki_articles") or []:
                parse_article(spec)
    except (CollectorError, ValueError) as exc:
        print(f"Lỗi: {exc}", file=sys.stderr)
        return 2

    user_agent = read_env_value("WIKIMEDIA_USER_AGENT") or USER_AGENT
    print(f"Wikipedia pageviews {start:%Y-%m} đến {end:%Y-%m} ({args.agent}):")
    rows, stats = collect(platforms, start, end, args.agent, user_agent, args.sleep)
    print(f"Bài: {stats['articles']}, lấy được {stats['ok']}, không có bài {stats['missing']}, lỗi {stats['failed']}")
    if stats["ok"] == 0:
        print("Lỗi: không lấy được bài nào (không ghi đè tệp cũ)", file=sys.stderr)
        return 1
    path = args.out / "wiki_pageviews_monthly.csv"
    write_csv(path, FIELDS, rows)
    print(f"Đã ghi {len(rows)} dòng -> {path}")
    return 1 if stats["failed"] else 0     # có bài lỗi: vẫn ghi phần lấy được, nhưng báo để vòng ghi `partial`


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
