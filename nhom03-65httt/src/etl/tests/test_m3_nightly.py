"""Làm mới M3 trong vòng đêm (D25): chỉ huấn luyện trên tháng đã kết thúc, chỉ ghi khi tháng đang chạy chưa có dự báo.

Mọi kiểm thử dùng kết nối giả và hàm giả: không bài nào ghi vào kho thật (dw.fact_forecast).
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

ETL_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ETL_DIR))
sys.path.insert(0, str(ETL_DIR / "load"))
sys.path.insert(0, str(ETL_DIR.parent / "ml" / "forecast"))

import m3_forecast  # noqa: E402
import run_pipeline  # noqa: E402


class _Cursor:
    def __init__(self, conn):
        self.conn = conn

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, sql, params=None):
        self.conn.executed.append((" ".join(sql.split()), params))

    def fetchone(self):
        return (1,) if self.conn.has_row else None

    def fetchall(self):
        return []


class _FakeConn:
    """Ghi lại câu SQL; không có CSDL thật nên không thể ghi vào kho."""

    def __init__(self, has_row=False):
        self.has_row = has_row
        self.executed: list[tuple] = []
        self.commits = 0

    def cursor(self):
        return _Cursor(self)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def commit(self):
        self.commits += 1


def _args():
    return type("Args", (), {"env_file": None})()


# ---------------------------------------------------------------- m3_forecast
def test_month_start_and_load_panel_excludes_running_month() -> None:
    assert m3_forecast.month_start(date(2026, 12, 4)) == date(2026, 12, 1)
    conn = _FakeConn()
    m3_forecast.load_panel(conn, before=date(2026, 12, 1))
    sql, params = conn.executed[0]
    assert "t.full_date < %s::date" in sql
    assert params == (m3_forecast.MIN_REVIEWS, date(2026, 12, 1), date(2026, 12, 1))


def test_load_panel_without_before_keeps_every_month() -> None:
    conn = _FakeConn()
    m3_forecast.load_panel(conn)
    assert conn.executed[0][1] == (m3_forecast.MIN_REVIEWS, None, None)


def test_has_forecast_for_month_asks_m3_models_only() -> None:
    conn = _FakeConn(has_row=True)
    assert m3_forecast.has_forecast_for_month(conn, date(2026, 12, 1)) is True
    sql, params = conn.executed[0]
    assert "m.model_name = ANY(%s)" in sql
    assert params[0] == date(2026, 12, 1) and sorted(params[1]) == sorted(m3_forecast.TARGETS.values())
    assert m3_forecast.has_forecast_for_month(_FakeConn(has_row=False), date(2026, 12, 1)) is False


def test_write_current_month_skips_when_month_already_forecast(monkeypatch) -> None:
    monkeypatch.setattr(m3_forecast, "has_forecast_for_month", lambda conn, month: True)
    monkeypatch.setattr(m3_forecast, "write_forecasts", lambda *a, **k: (_ for _ in ()).throw(AssertionError("không được ghi")))
    monkeypatch.setattr(m3_forecast, "load_panel", lambda *a, **k: (_ for _ in ()).throw(AssertionError("không được tải")))
    result = m3_forecast.write_current_month(_FakeConn(), today=date(2026, 12, 4))
    assert result == {"status": "skipped", "month": date(2026, 12, 1), "rows": 0, "skipped_platforms": []}


def test_write_current_month_trains_on_finished_months_and_keeps_only_this_month(monkeypatch) -> None:
    seen = {}
    monkeypatch.setattr(m3_forecast, "has_forecast_for_month", lambda conn, month: False)

    def fake_panel(conn, before=None):
        seen["before"] = before
        return {"A": [1] * 30, "B": [1] * 5}  # B có chuỗi ngắn nên không dự báo

    monkeypatch.setattr(m3_forecast, "load_panel", fake_panel)
    monkeypatch.setattr(m3_forecast, "load_events", lambda conn: [])
    monkeypatch.setattr(m3_forecast, "build_rows", lambda panel, events, with_future=False: list(panel))
    monkeypatch.setattr(m3_forecast, "build_forecasts", lambda rows: [
        {"platform": "A", "month": date(2026, 10, 1), "actual": 5.0},   # walk-forward, giữ
        {"platform": "A", "month": date(2026, 12, 1), "actual": None},  # dự báo tháng đang chạy, giữ
        {"platform": "C", "month": date(2026, 11, 1), "actual": None},  # dự báo tương lai sai tháng, bỏ
    ])
    written = {}
    monkeypatch.setattr(m3_forecast, "write_forecasts", lambda conn, forecasts: written.setdefault("rows", forecasts) and len(forecasts))

    result = m3_forecast.write_current_month(_FakeConn(), today=date(2026, 12, 4))

    assert seen["before"] == date(2026, 12, 1)  # tháng 12 mới có một phần dữ liệu nên không dùng để huấn luyện
    assert [(f["platform"], f["month"]) for f in written["rows"]] == [("A", date(2026, 10, 1)), ("A", date(2026, 12, 1))]
    assert result["status"] == "written" and result["rows"] == 2 and result["skipped_platforms"] == ["B"]


def test_force_writes_even_when_month_has_forecast(monkeypatch) -> None:
    monkeypatch.setattr(m3_forecast, "has_forecast_for_month", lambda conn, month: True)
    monkeypatch.setattr(m3_forecast, "load_panel", lambda conn, before=None: {})
    monkeypatch.setattr(m3_forecast, "load_events", lambda conn: [])
    monkeypatch.setattr(m3_forecast, "build_rows", lambda *a, **k: [])
    monkeypatch.setattr(m3_forecast, "build_forecasts", lambda rows: [])
    monkeypatch.setattr(m3_forecast, "write_forecasts", lambda conn, forecasts: 0)
    assert m3_forecast.write_current_month(_FakeConn(), today=date(2026, 12, 4), force=True)["status"] == "written"


# ---------------------------------------------------------------- bước trong run_pipeline
def test_pipeline_step_logs_score_m3_forecast_on_success(monkeypatch) -> None:
    conn = _FakeConn()
    monkeypatch.setattr(run_pipeline, "connect", lambda env_file=None: conn)
    monkeypatch.setattr(m3_forecast, "write_current_month",
                        lambda c: {"status": "written", "month": date(2026, 12, 1), "rows": 8, "skipped_platforms": []})
    steps: list[dict] = []
    assert run_pipeline.run_m3_forecast(_args(), steps) == 0
    assert steps[0]["step"] == "score" and steps[0]["input_name"] == "M3_forecast"
    assert steps[0]["status"] == "success" and steps[0]["rows_inserted"] == 8
    assert conn.commits == 1


def test_pipeline_step_skipped_month_is_success_with_zero_rows(monkeypatch) -> None:
    monkeypatch.setattr(run_pipeline, "connect", lambda env_file=None: _FakeConn())
    monkeypatch.setattr(m3_forecast, "write_current_month",
                        lambda c: {"status": "skipped", "month": date(2026, 12, 1), "rows": 0, "skipped_platforms": []})
    steps: list[dict] = []
    assert run_pipeline.run_m3_forecast(_args(), steps) == 0
    assert steps[0]["status"] == "success" and steps[0]["rows_inserted"] == 0


def test_pipeline_step_error_is_logged_and_does_not_raise(monkeypatch) -> None:
    def broken(env_file=None):
        raise RuntimeError("mất kết nối")

    monkeypatch.setattr(run_pipeline, "connect", broken)
    steps: list[dict] = []
    assert run_pipeline.run_m3_forecast(_args(), steps) == 1
    assert steps[0]["status"] == "failed" and steps[0]["input_name"] == "M3_forecast"
    assert "mất kết nối" in steps[0]["error"]


def test_pipeline_step_skipped_without_numpy_is_not_a_failure(monkeypatch) -> None:
    monkeypatch.setattr(run_pipeline.importlib.util, "find_spec", lambda name: None)
    monkeypatch.setattr(run_pipeline, "connect", lambda env_file=None: (_ for _ in ()).throw(AssertionError("không được nối CSDL")))
    steps: list[dict] = []
    assert run_pipeline.run_m3_forecast(_args(), steps) == 0
    assert steps == []


def test_m3_step_runs_after_platform_period_and_before_alerts(monkeypatch, tmp_path) -> None:
    order: list[str] = []
    monkeypatch.setattr(run_pipeline, "SCORE_SCRIPT", tmp_path / "khong_co.py")
    monkeypatch.setattr(run_pipeline, "run_aspect_scoring", lambda steps: 0)
    monkeypatch.setattr(run_pipeline, "connect", lambda env_file=None: _FakeConn(has_row=True))
    monkeypatch.setattr(run_pipeline, "build_platform_period",
                        lambda conn, source: order.append("platform_period") or {"rows_upserted": 1, "fact_review_total": 1, "sentiment_source": "rating"})
    monkeypatch.setattr(run_pipeline, "run_m3_forecast", lambda args, steps: order.append("m3") or 0)
    monkeypatch.setattr(run_pipeline, "run_app_version", lambda args, steps: order.append("app_version") or 0)
    import generate_alerts

    monkeypatch.setattr(generate_alerts, "run", lambda conn: order.append("alert") or {"detected": 0, "inserted": 0, "filled": 0})
    assert run_pipeline.run_post_steps(_args(), []) == 0
    assert order == ["platform_period", "m3", "app_version", "alert"]
