"""Kiểm thử nguồn bối cảnh trong vòng đêm: collector và bộ nạp lượt xem Wikipedia, hạn tháng của Google Trends và
Wikipedia, bước nhật ký của từng nguồn.

Không gọi mạng: HTTP và collector được thay bằng hàm giả. Phần CSDL bỏ qua khi chưa kết nối được hoặc chưa áp
migration 0008; mọi thay đổi được hoàn tác.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from datetime import date
from pathlib import Path

import pytest

ETL_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ETL_DIR))
sys.path.insert(0, str(ETL_DIR / "load"))
sys.path.insert(0, str(ETL_DIR / "collectors"))

import run_pipeline  # noqa: E402
import wiki_pageviews_collector as wiki  # noqa: E402
from collector_utils import CollectorError  # noqa: E402
from common import connect  # noqa: E402
from load_wiki_pageviews import load_wiki_pageviews, read_wiki_pageviews  # noqa: E402


# ---------------------------------------------------------------- collector Wikipedia
def test_parse_article_builds_project_and_title() -> None:
    assert wiki.parse_article("en:Khan Academy") == ("en.wikipedia", "Khan_Academy")
    assert wiki.parse_article(" VI : ELSA Speak ") == ("vi.wikipedia", "ELSA_Speak")
    for bad in ("Duolingo", "en:", ":Duolingo", "e1:Duolingo"):
        with pytest.raises(CollectorError):
            wiki.parse_article(bad)


def test_last_complete_month_end_and_url() -> None:
    assert wiki.last_complete_month_end(date(2026, 11, 30)) == date(2026, 10, 31)
    assert wiki.last_complete_month_end(date(2026, 1, 1)) == date(2025, 12, 31)
    url = wiki.article_url("en.wikipedia", "Khan_Academy", date(2019, 1, 1), date(2026, 10, 31))
    assert url.endswith("/en.wikipedia/all-access/user/Khan_Academy/monthly/2019010100/2026103100")


def test_parse_items_reads_month_and_views() -> None:
    payload = {"items": [{"timestamp": "2026090100", "views": 1200}, {"timestamp": "2026100100", "views": 950},
                         {"timestamp": "bad"}]}
    assert wiki.parse_items(payload) == [("2026-09", 1200), ("2026-10", 950)]


def test_collect_skips_missing_article_and_counts_failures(monkeypatch) -> None:
    def fake_http_get(url, headers=None, **_):
        assert headers and headers["User-Agent"] == "UA-thu"
        if "Missing" in url:
            raise CollectorError("HTTP 404 từ wikimedia.org")
        if "Broken" in url:
            raise CollectorError("HTTP 503 từ wikimedia.org")
        return json.dumps({"items": [{"timestamp": "2026100100", "views": 7}]}).encode()

    monkeypatch.setattr(wiki, "http_get", fake_http_get)
    monkeypatch.setattr(wiki.time, "sleep", lambda _s: None)
    platforms = [{"id": "DUOLINGO", "platform_group": "quoc_te", "wiki_articles": ["en:Duolingo", "en:Missing"]},
                 {"id": "VUIHOC", "platform_group": "trong_nuoc", "wiki_articles": []},
                 {"id": "Busuu", "wiki_articles": ["en:Broken"]}]
    rows, stats = wiki.collect(platforms, date(2026, 10, 1), date(2026, 10, 31), "user", "UA-thu", 0)
    assert stats == {"articles": 3, "ok": 1, "missing": 1, "failed": 1}
    assert rows == [{"month": "2026-10", "platform": "DUOLINGO", "project": "en.wikipedia", "article": "Duolingo",
                     "views": 7, "platform_group": "quoc_te"}]


def test_main_keeps_old_file_when_every_article_fails(monkeypatch, tmp_path) -> None:
    old = tmp_path / "wiki_pageviews_monthly.csv"
    old.write_text("cu", encoding="utf-8")
    monkeypatch.setattr(wiki, "select_platforms", lambda _only: [{"id": "DUOLINGO", "wiki_articles": ["en:Duolingo"]}])
    monkeypatch.setattr(wiki, "http_get", lambda *a, **k: (_ for _ in ()).throw(CollectorError("HTTP 429 từ x")))
    monkeypatch.setattr(wiki.time, "sleep", lambda _s: None)
    code = wiki.main(["--out", str(tmp_path), "--since", "2026-01-01"], today=date(2026, 11, 30))
    assert code == 1
    assert old.read_text(encoding="utf-8") == "cu"


def test_main_rejects_bad_config_before_network(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(wiki, "select_platforms", lambda _only: [{"id": "X", "wiki_articles": ["khong-hop-le"]}])
    monkeypatch.setattr(wiki, "http_get", lambda *a, **k: pytest.fail("không được gọi mạng"))
    assert wiki.main(["--out", str(tmp_path)], today=date(2026, 11, 30)) == 2


def test_every_platform_declares_wiki_articles_in_valid_form() -> None:
    from collector_utils import select_platforms
    platforms = select_platforms(None)
    assert len(platforms) == 9
    for platform in platforms:
        assert isinstance(platform.get("wiki_articles"), list), platform["id"]
        for spec in platform["wiki_articles"]:
            wiki.parse_article(spec)


# ---------------------------------------------------------------- đọc tệp
FIELDS = ["month", "platform", "project", "article", "views", "platform_group"]


def _write(path: Path, rows: list[dict]) -> Path:
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    return path


def _row(month="2026-10", platform="DUOLINGO", article="Duolingo", views="100"):
    return {"month": month, "platform": platform, "project": "en.wikipedia", "article": article, "views": views,
            "platform_group": "quoc_te"}


def test_read_wiki_pageviews_dedupes_and_validates(tmp_path) -> None:
    rows = read_wiki_pageviews(_write(tmp_path / "w.csv", [_row(views="100"), _row(views="120"), _row("2026-09")]))
    assert sorted((r["month"], r["views"]) for r in rows) == [(date(2026, 9, 1), 100), (date(2026, 10, 1), 120)]
    with pytest.raises(ValueError, match="Dòng 2"):
        read_wiki_pageviews(_write(tmp_path / "x.csv", [_row(views="-5")]))
    with pytest.raises(ValueError, match="Dòng 2"):
        read_wiki_pageviews(_write(tmp_path / "y.csv", [_row(views="nhieu")]))
    (tmp_path / "z.csv").write_text("month,platform\n2026-10,DUOLINGO\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Thiếu cột"):
        read_wiki_pageviews(tmp_path / "z.csv")


# ---------------------------------------------------------------- hạn tháng trong pipeline
def test_monthly_due_only_when_last_complete_month_missing() -> None:
    today = date(2026, 12, 2)
    assert run_pipeline.last_complete_month(today) == date(2026, 11, 1)
    assert run_pipeline.monthly_due(None, today)
    assert run_pipeline.monthly_due(date(2026, 10, 1), today)
    assert not run_pipeline.monthly_due(date(2026, 11, 1), today)
    assert not run_pipeline.monthly_due(date(2026, 10, 1), date(2026, 11, 30))


def _args() -> argparse.Namespace:
    return argparse.Namespace(env_file=None, sleep=2.0, refresh_context=False)


class _Conn:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def commit(self):
        pass


def test_run_context_source_loads_fresh_file_and_marks_partial(monkeypatch, tmp_path) -> None:
    csv_path = tmp_path / "wiki.csv"

    def fake_collector(script, extra, timeout):
        csv_path.write_text("x", encoding="utf-8")
        return {"returncode": 1, "tail": "một bài lỗi", "seconds": 0.1}

    monkeypatch.setattr(run_pipeline, "_run_collector", fake_collector)
    monkeypatch.setattr(run_pipeline, "connect", lambda *_: _Conn())
    steps: list[dict] = []
    failures = run_pipeline.run_context_source(_args(), steps, "wiki", "s.py", [], 10, csv_path,
                                               lambda conn, path: {"read": 3, "inserted": 2, "updated": 1})
    assert failures == 1
    assert steps[0]["step"] == "wiki" and steps[0]["status"] == "partial"
    assert steps[0]["rows_read"] == 3 and steps[0]["rows_inserted"] == 2


def test_run_context_source_does_not_load_stale_file(monkeypatch, tmp_path) -> None:
    csv_path = tmp_path / "trends.csv"
    csv_path.write_text("cu", encoding="utf-8")
    os.utime(csv_path, (1_000_000_000, 1_000_000_000))       # tệp của lần chạy trước
    monkeypatch.setattr(run_pipeline, "_run_collector",
                        lambda *a: {"returncode": 1, "tail": "Google Trends tiếp tục từ chối", "seconds": 0.1})
    monkeypatch.setattr(run_pipeline, "connect", lambda *_: pytest.fail("không được nạp tệp cũ"))
    steps: list[dict] = []
    assert run_pipeline.run_context_source(_args(), steps, "trends", "s.py", [], 10, csv_path, lambda c, p: {}) == 1
    assert steps[0]["status"] == "failed" and "từ chối" in steps[0]["error"]


def test_run_context_sources_skips_monthly_sources_when_up_to_date(monkeypatch) -> None:
    called: list[str] = []
    monkeypatch.setattr(run_pipeline, "run_context_source",
                        lambda args, steps, step, *rest: called.append(step) or 0)
    monkeypatch.setattr(run_pipeline, "connect", lambda *_: _Conn())
    monkeypatch.setattr(run_pipeline, "latest_trends_month", lambda conn: date(2026, 10, 1))
    monkeypatch.setattr(run_pipeline, "latest_wiki_month", lambda conn: date(2026, 9, 1))
    assert run_pipeline.run_context_sources(_args(), [], today=date(2026, 11, 30)) == 0
    assert called == ["app_info", "wiki"]               # Trends đã có 10/2026, Wikipedia còn thiếu
    called.clear()
    forced = argparse.Namespace(env_file=None, sleep=2.0, refresh_context=True)
    run_pipeline.run_context_sources(forced, [], today=date(2026, 11, 30))
    assert called == ["app_info", "trends", "wiki"]


def test_save_run_steps_falls_back_when_database_rejects_context_steps(monkeypatch) -> None:
    written: list[list[str]] = []

    def fake_write(conn, run_id, steps):
        names = [s["step"] for s in steps]
        if "wiki" in names:                      # CSDL còn ở 0007: ràng buộc từ chối bước mới
            raise RuntimeError("vi phạm etl_run_log_step_check")
        written.append(names)

    monkeypatch.setattr(run_pipeline, "connect", lambda *_: _Conn())
    monkeypatch.setattr(run_pipeline, "write_steps", fake_write)
    run_pipeline.save_run_steps(_args(), "r1", [{"step": "collect"}, {"step": "wiki"}, {"step": "dw"}])
    assert written == [["collect", "dw"]]


# ---------------------------------------------------------------- CSDL
def _db_or_skip():
    try:
        conn = connect()
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"Không kết nối được PostgreSQL: {exc}")
    with conn.cursor() as cur:
        cur.execute("SELECT to_regclass('clean.wiki_pageviews_monthly') IS NOT NULL")
        if not cur.fetchone()[0]:
            conn.close()
            pytest.skip("Chưa áp migration 0008")
    return conn


def test_load_wiki_pageviews_upserts_and_view_joins_trends(tmp_path) -> None:
    conn = _db_or_skip()
    try:
        rows = read_wiki_pageviews(_write(tmp_path / "w.csv", [
            _row("2001-01", "NEN_TANG_THU", "Bai_A", "10"), _row("2001-01", "NEN_TANG_THU", "Bai_B", "5")]))
        first = load_wiki_pageviews(conn, rows)
        assert first["inserted"] == 2 and first["unknown_platforms"] == ["NEN_TANG_THU"]
        rows[0]["views"] = 12
        again = load_wiki_pageviews(conn, rows)
        assert again["inserted"] == 0 and again["updated"] == 2
        with conn.cursor() as cur:
            cur.execute("SELECT wiki_views, wiki_articles, trends_scaled_to_anchor FROM dw.v_interest_monthly "
                        "WHERE platform_name = 'NEN_TANG_THU' AND month = '2001-01-01'")
            assert cur.fetchone() == (17, 2, None)
        from load_run_log import write_steps
        steps = [{"step": s, "status": "success", "started_at": "2001-01-01T00:00:00+00:00"}
                 for s in ("app_info", "trends", "wiki")]
        assert write_steps(conn, "test_ctx_0008", steps) == 3
    finally:
        conn.rollback()
        conn.close()
