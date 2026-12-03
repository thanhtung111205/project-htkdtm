"""Chạy bù khi lịch 02:00 bị lỡ (máy tắt)."""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import runner  # noqa: E402
from run_pipeline import VN_TZ  # noqa: E402


def _entry(day: int, hour: int, status: str = "success", collectors: int = 18, dry: bool = False) -> dict:
    return {"started_at": datetime(2026, 12, day, hour, tzinfo=VN_TZ).isoformat(), "status": status, "dry_run": dry,
            "summary": {"collectors_total": collectors}}


NOW = datetime(2026, 12, 4, 9, 0, tzinfo=VN_TZ)


def test_due_when_today_has_no_collect_cycle():
    assert runner.catchup_due([_entry(2, 2)], NOW)
    assert runner.catchup_due([], NOW)


def test_not_due_after_a_successful_or_partial_collect_today():
    assert not runner.catchup_due([_entry(4, 2)], NOW)
    assert not runner.catchup_due([_entry(4, 2, status="partial")], NOW)


def test_scoring_only_dry_run_or_failed_cycles_do_not_count():
    assert runner.catchup_due([_entry(4, 4, collectors=0)], NOW)
    assert runner.catchup_due([_entry(4, 2, dry=True)], NOW)
    assert runner.catchup_due([_entry(4, 2, status="failed")], NOW)


def test_waits_for_the_scheduled_run_before_catching_up():
    assert not runner.catchup_due([_entry(3, 2)], datetime(2026, 12, 4, 2, 30, tzinfo=VN_TZ))
