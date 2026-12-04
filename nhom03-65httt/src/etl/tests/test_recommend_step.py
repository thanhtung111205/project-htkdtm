"""Bước khuyến nghị trong vòng chạy đêm (D10, I5)."""

from __future__ import annotations

import subprocess

import run_pipeline


def test_runs_impact_then_recommendations_and_logs_row_count(monkeypatch):
    ran = []

    def fake(command, **kwargs):
        ran.append(command[1])
        return subprocess.CompletedProcess(command, 0, stdout="Khuyến nghị: 5 dòng {}", stderr="")

    monkeypatch.setattr(run_pipeline.subprocess, "run", fake)
    steps: list[dict] = []
    assert run_pipeline.run_recommendations(steps) == 0
    assert ran[0].endswith("yeu_to_tac_dong.py") and ran[1].endswith("generate_recommendations.py")
    assert (steps[0]["input_name"], steps[0]["rows_inserted"]) == ("khuyen_nghi", 5)


def test_failure_is_logged_and_stops_the_chain(monkeypatch):
    calls = []

    def fake(command, **kwargs):
        calls.append(command)
        return subprocess.CompletedProcess(command, 1, stdout="", stderr="ValueError: hỏng")

    monkeypatch.setattr(run_pipeline.subprocess, "run", fake)
    steps: list[dict] = []
    assert run_pipeline.run_recommendations(steps) == 1
    assert len(calls) == 1 and steps[0]["status"] == "failed" and "hỏng" in steps[0]["error"]


def test_missing_code_is_skipped(monkeypatch, tmp_path):
    monkeypatch.setattr(run_pipeline, "RECOMMEND_SCRIPTS", (tmp_path / "khong_co.py",))
    steps: list[dict] = []
    assert run_pipeline.run_recommendations(steps) == 0 and steps == []
