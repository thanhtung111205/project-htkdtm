"""Kiểm thử ba quy tắc cảnh báo theo tháng (G25) và câu khuyến nghị đi kèm. Phần CSDL tự bỏ qua khi chưa có PostgreSQL."""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pytest

ETL_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ETL_DIR))

from alert_rules import (  # noqa: E402
    aspect_candidates,
    forecast_candidates,
    load_config,
    share_candidates,
    window,
    write_rule_alerts,
)
from common import connect  # noqa: E402
from generate_alerts import alert_period, build_recommendation, load_rules  # noqa: E402

M = date(2026, 10, 1)


def test_window_only_completed_months():
    start, end = window(date(2026, 11, 29), 70, False)
    assert end == date(2026, 11, 1)  # tháng 11 chưa kết thúc nên không xét
    assert start == date(2026, 9, 1)
    assert window(date(2026, 11, 29), 70, True)[0] == date(2000, 1, 1)


def test_aspect_rate_above_threshold_and_min_mentions():
    rows = [(M, 1, 2, 40, 25), (M, 1, 3, 40, 20), (M, 2, 2, 10, 9)]
    out = aspect_candidates(rows, threshold=0.5, min_mentions=20)
    assert [(a["platform_key"], a["aspect_key"]) for a in out] == [(1, 2)]  # 20/40 = 0,5 không vượt; 10 lượt nhắc bị bỏ
    assert out[0]["value"] == 0.625


def test_aspect_rule_requires_increase_over_own_baseline():
    kw = dict(threshold=0.5, min_mentions=20, min_increase=0.10, baseline_months=3, start=M, end=date(2026, 11, 1))
    hist = [(date(2026, m, 1), 1, 2, 100, 90) for m in (7, 8, 9)]  # kỹ thuật vốn 90% tiêu cực
    assert aspect_candidates(hist + [(M, 1, 2, 100, 92)], **kw) == []  # 92% nhưng chỉ tăng 2 điểm: không báo
    assert aspect_candidates(hist + [(M, 1, 2, 100, 99)], **kw) == []  # 99% chưa vượt 90% + 10 điểm
    hist80 = [(date(2026, m, 1), 1, 2, 100, 80) for m in (7, 8, 9)]
    out = aspect_candidates(hist80 + [(M, 1, 2, 100, 95)], **kw)
    assert [(a["value"], a["threshold"]) for a in out] == [(0.95, 0.9)]


def test_aspect_rule_without_history_compares_with_other_platforms():
    kw = dict(threshold=0.5, min_mentions=20, min_increase=0.10, baseline_months=3, start=M, end=date(2026, 11, 1))
    rows = [(M, 1, 2, 100, 92), (M, 2, 2, 100, 95),   # kỹ thuật: cả hai nền tảng đều cao như nhau, không báo
            (M, 1, 3, 100, 20), (M, 2, 3, 100, 60)]   # học thuật: nền tảng 2 cao hơn hẳn mức chung 40%
    out = aspect_candidates(rows, **kw)
    assert [(a["platform_key"], a["aspect_key"], a["value"]) for a in out] == [(2, 3, 0.6)]


def test_forecast_drop_strictly_greater():
    rows = [(M, 1, 10.0, 30.0), (M, 2, 15.0, 30.0), (M, 3, None, 30.0)]
    out = forecast_candidates(rows, max_drop=15)
    assert [a["platform_key"] for a in out] == [1]
    assert out[0]["value"] == 20.0


def test_share_drop_against_baseline_average():
    cfg = {"baseline_months": 3, "max_drop": 0.10, "min_baseline_share": 0.05, "min_group_reviews": 50}
    months = [date(2026, m, 1) for m in range(6, 11)]
    series = {
        1: [(months[0], 0.40, 100), (months[1], 0.42, 100), (months[2], 0.38, 100), (months[3], 0.39, 100), (months[4], 0.25, 100)],
        2: [(months[0], 0.03, 100), (months[1], 0.03, 100), (months[2], 0.03, 100), (months[3], 0.03, 100), (months[4], 0.0, 100)],
        3: [(months[0], 0.40, 100), (months[1], 0.40, 100), (months[2], 0.40, 100), (months[3], 0.40, 100), (months[4], 0.10, 20)],
    }
    out = share_candidates(series, cfg, date(2026, 10, 1), date(2026, 11, 1))
    assert [(a["platform_key"], a["month"]) for a in out] == [(1, months[4])]
    assert out[0]["value"] == pytest.approx(0.1467, abs=1e-4)  # (0,42 + 0,38 + 0,39) / 3 - 0,25


def test_monthly_period_covers_whole_month():
    assert alert_period("share_of_voice_drop", date(2026, 2, 1)) == (date(2026, 2, 1), date(2026, 2, 28))
    assert alert_period("negative_rate_2w", date(2026, 2, 1)) == (date(2026, 2, 1), date(2026, 2, 14))


@pytest.mark.parametrize(
    ("metric", "aspect", "department", "phrase"),
    [
        ("share_of_voice_drop", None, "Marketing và Kinh doanh", "tỷ trọng đánh giá trong nhóm giảm 14,0 điểm"),
        ("forecast_sentiment_drop", None, "Ban điều hành", "thấp hơn tháng trước 20,0 điểm"),
        ("aspect_negative_rate", "Pricing", "Marketing và Kinh doanh", "lượt nhắc khía cạnh Pricing"),
    ],
)
def test_recommendation_text_for_new_rules(metric, aspect, department, phrase):
    value = {"share_of_voice_drop": 0.14, "forecast_sentiment_drop": 20.0, "aspect_negative_rate": 0.62}[metric]
    threshold = {"share_of_voice_drop": 0.10, "forecast_sentiment_drop": 15, "aspect_negative_rate": 0.5}[metric]
    alert = {"metric_name": metric, "day": M, "platform_name": "ELSA Speak", "metric_value": value,
             "threshold": threshold, "aspect_name": aspect}
    text, dept = build_recommendation(load_rules(), alert, {"reviews": 0, "negative": 0, "dominant": None})
    assert dept == department
    assert phrase in text
    assert "ELSA Speak" in text and "01/10/2026 đến 31/10/2026" in text


def test_config_has_three_rules():
    cfg = load_config()
    assert {"aspect_negative_rate", "forecast_sentiment_drop", "share_of_voice_drop"} <= set(cfg)


def test_write_rule_alerts_idempotent_on_database():
    try:
        conn = connect(connect_timeout=3)
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"Không kết nối được PostgreSQL: {type(exc).__name__}")
    try:
        first = write_rule_alerts(conn, all_periods=True)
        second = write_rule_alerts(conn, all_periods=True)
        assert second["inserted"] == 0  # chạy lại không sinh trùng
        assert first["inserted"] >= 0
    finally:
        conn.rollback()
        conn.close()
