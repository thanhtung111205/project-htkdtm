"""Kiểm thử bật/tắt nguồn từ trang Quản trị (app.source_setting): vòng chạy bỏ đúng collector bị tắt."""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ETL_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ETL_DIR))

import run_pipeline  # noqa: E402


def test_run_collectors_skips_disabled_pairs(monkeypatch, tmp_path):
    calls = []

    def fake_run(command, **kwargs):
        calls.append((Path(command[1]).name, command[command.index("--only") + 1]))
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(run_pipeline.subprocess, "run", fake_run)
    monkeypatch.setattr(run_pipeline.time, "sleep", lambda s: None)
    results = run_pipeline.run_collectors(["ELSA Speak", "HOCMAI"], tmp_path, 5, 2.0, 30,
                                          disabled={("ELSA Speak", "app_store")})
    assert ("app_store_collector.py", "ELSA Speak") not in calls
    assert ("google_play_collector.py", "ELSA Speak") in calls
    assert len(results) == 3


def test_enabled_targets_runs_per_platform_when_some_disabled():
    all_ids = [p["id"] for p in run_pipeline.load_platforms()]
    assert run_pipeline._enabled_targets(all_ids, "youtube", set()) == [None]
    targets = run_pipeline._enabled_targets(all_ids, "youtube", {("MONKEY", "youtube")})
    assert "MONKEY" not in targets and len(targets) == len(all_ids) - 1


def test_disabled_sources_is_empty_when_database_unavailable(monkeypatch):
    def broken(*args, **kwargs):
        raise OSError("không có CSDL")

    monkeypatch.setattr(run_pipeline, "connect", broken)
    assert run_pipeline.disabled_sources() == set()
