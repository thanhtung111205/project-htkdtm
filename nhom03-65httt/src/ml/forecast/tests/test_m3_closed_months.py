from datetime import date, datetime, timezone

from src.ml.forecast.m3_forecast import closed_months, current_month


def test_current_month_uses_vietnam_time():
    assert current_month(datetime(2026, 11, 30, 18, 0, tzinfo=timezone.utc)) == date(2026, 12, 1)
    assert current_month(datetime(2026, 12, 15, tzinfo=timezone.utc)) == date(2026, 12, 1)


def test_running_month_is_removed_from_training_data():
    panel = {"A": [{"month": date(2026, 11, 1)}, {"month": date(2026, 12, 1)}], "B": [{"month": date(2026, 12, 1)}]}
    assert closed_months(panel, date(2026, 12, 1)) == {"A": [{"month": date(2026, 11, 1)}]}
