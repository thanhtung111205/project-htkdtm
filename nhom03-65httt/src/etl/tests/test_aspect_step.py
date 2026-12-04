"""Bước chấm khía cạnh M2 trong vòng chạy đêm (D23): bỏ qua khi thiếu mô hình, ghi nhật ký khi chạy hoặc lỗi."""

from __future__ import annotations

import subprocess

import run_pipeline


def _done(code: int, out: str = "", err: str = ""):
    return subprocess.CompletedProcess(args=[], returncode=code, stdout=out, stderr=err)


def test_skipped_without_model_is_not_a_failure(monkeypatch, tmp_path):
    monkeypatch.setattr(run_pipeline, "ASPECT_MODEL_DIR", tmp_path / "khong_co")
    monkeypatch.setattr(run_pipeline.subprocess, "run", lambda *a, **k: (_ for _ in ()).throw(AssertionError("không được chạy")))
    steps: list[dict] = []
    assert run_pipeline.run_aspect_scoring(steps) == 0
    assert steps == []


def test_success_logs_row_counts_and_only_scores_new_reviews(monkeypatch):
    seen = {}

    def fake_run(command, **kwargs):
        seen["command"] = command
        return _done(0, "Đã lưu 10 đánh giá mới.\nM2 mới: đọc 120 đánh giá, ghi 77 dòng khía cạnh.\n")

    monkeypatch.setattr(run_pipeline, "aspect_scoring_ready", lambda: True)
    monkeypatch.setattr(run_pipeline.subprocess, "run", fake_run)
    steps: list[dict] = []
    assert run_pipeline.run_aspect_scoring(steps) == 0
    assert "--only-new" in seen["command"] and "M2_phobert" in seen["command"]
    assert steps[0]["step"] == "score" and steps[0]["status"] == "success" and steps[0]["input_name"] == "M2_phobert"
    assert (steps[0]["rows_read"], steps[0]["rows_inserted"]) == (120, 77)


def test_failure_and_timeout_are_logged_without_stopping_the_run(monkeypatch):
    monkeypatch.setattr(run_pipeline, "aspect_scoring_ready", lambda: True)
    monkeypatch.setattr(run_pipeline.subprocess, "run", lambda *a, **k: _done(1, err="Traceback\nValueError: hỏng"))
    steps: list[dict] = []
    assert run_pipeline.run_aspect_scoring(steps) == 1
    assert steps[0]["status"] == "failed" and "hỏng" in steps[0]["error"]

    def slow(*a, **k):
        raise subprocess.TimeoutExpired(cmd="m2", timeout=1)

    monkeypatch.setattr(run_pipeline.subprocess, "run", slow)
    steps = []
    assert run_pipeline.run_aspect_scoring(steps) == 1
    assert steps[0]["status"] == "partial"


def test_forecast_step_logs_only_when_it_writes(monkeypatch):
    monkeypatch.setattr(run_pipeline.subprocess, "run", lambda *a, **k: _done(0, "M3: bỏ qua, đã có dự báo tháng 12/2026"))
    steps: list[dict] = []
    assert run_pipeline.run_forecast(steps) == 0 and steps == []
    seen = {}

    def wrote(command, **kwargs):
        seen["command"] = command
        return _done(0, "Đã ghi 512 dòng fact_forecast; không dự báo do chuỗi ngắn: DUOLINGO")

    monkeypatch.setattr(run_pipeline.subprocess, "run", wrote)
    assert run_pipeline.run_forecast(steps) == 0 and "--if-due" in seen["command"]
    assert steps[0]["input_name"] == "M3_forecast" and steps[0]["rows_inserted"] == 512
    monkeypatch.setattr(run_pipeline.subprocess, "run", lambda *a, **k: _done(1, err="RuntimeError: thiếu dim_model"))
    steps = []
    assert run_pipeline.run_forecast(steps) == 1 and steps[0]["status"] == "failed"
