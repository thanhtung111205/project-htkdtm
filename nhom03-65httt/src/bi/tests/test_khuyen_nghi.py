"""Kiểm thử D10: điểm ưu tiên, chọn khía cạnh theo độ tin cậy, ghi lại không sinh trùng (phần CSDL tự bỏ qua)."""

import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src" / "bi" / "recommend"))
sys.path.insert(0, str(ROOT / "src" / "etl"))

import generate_recommendations as g  # noqa: E402
from common import connect  # noqa: E402

CFG, RULES = g.load_yaml(g.CONFIG_FILE), g.load_yaml(g.RULES_FILE)
NOV = date(2026, 11, 1)


def _aspect(aspect, mentions, negative, prev=None, reviews=200, platform=1):
    return {"platform_key": platform, "platform_name": "ELSA Speak", "month": NOV, "reviews": reviews,
            "aspect_name": aspect, "mentions": mentions, "negative": negative, "prev_rate": prev}


def test_priority_is_product_of_three_parts():
    assert g.priority(0.5, 1.0, 0.8) == 40.0
    assert g.priority(3.0, 1.0, 1.0) == 100.0 and g.priority(-1, 1, 1) == 0.0
    assert [g.level(v) for v in (0.1, 0.4, 0.9)] == ["thap", "trung_binh", "cao"]


def test_unreliable_aspect_does_not_win_only_because_its_rate_is_high():
    rows = [_aspect("Customer Service", 60, 60), _aspect("Academic", 100, 30)]
    out = g.from_aspects(rows, CFG, RULES, {})
    assert len(out) == 1 and out[0]["aspect_name"] == "Academic"
    assert "30/100" in out[0]["insight"] and out[0]["so_lieu"]["ty_le_tieu_cuc"] == 0.3
    assert out[0]["bo_phan"] == RULES["aspects"]["Academic"]["department"]


def test_small_samples_are_skipped():
    assert g.from_aspects([_aspect("Academic", 5, 5), _aspect("Pricing", 50, 20, reviews=10)], CFG, RULES, {}) == []


def test_significant_driver_raises_impact():
    rows = [_aspect("Academic", 100, 30)]
    weak = g.from_aspects(rows, CFG, RULES, {"Academic": (-0.1, -0.5, 0.3), "Technical": (-2.0, -2.5, -1.5)})[0]
    strong = g.from_aspects(rows, CFG, RULES, {"Academic": (-2.0, -2.5, -1.5)})[0]
    assert strong["diem_uu_tien"] > weak["diem_uu_tien"]
    assert strong["so_lieu"]["tac_dong_co_y_nghia"] and not weak["so_lieu"]["tac_dong_co_y_nghia"]


def test_forecast_only_when_drop_is_large_enough():
    base = {"platform_key": 1, "platform_name": "ELSA Speak", "month": date(2026, 12, 1), "ci_low": 0.0,
            "ci_high": 60.0, "last_month": NOV, "last_actual": 40.0}
    assert g.from_forecasts([{**base, "forecast": 35.0}], CFG, RULES) == []
    out = g.from_forecasts([{**base, "forecast": 25.0}], CFG, RULES)
    assert out[0]["nguon"] == "forecast_m3" and out[0]["so_lieu"]["muc_giam"] == 15.0 and "12/2026" in out[0]["insight"]


def test_alerts_of_same_period_are_merged():
    base = {"platform_key": 1, "platform_name": "Quizlet", "day": date(2026, 10, 1), "aspect_name": None,
            "status": "moi", "action": "Làm A", "department": "Marketing và Kinh doanh", "threshold": 0.1}
    out = g.from_alerts([{**base, "metric_name": "a", "value": 0.11}, {**base, "metric_name": "b", "value": 0.3}])
    assert len(out) == 1 and len(out[0]["so_lieu"]["canh_bao"]) == 2 and "b = 0,300" in out[0]["insight"]


def test_running_twice_does_not_duplicate_rows():
    try:
        conn = connect(connect_timeout=3)
        ready = conn.execute("SELECT to_regclass('dw.fact_recommendation') IS NOT NULL").fetchone()[0]
    except Exception:  # noqa: BLE001
        pytest.skip("Không kết nối được CSDL")
    try:
        if not ready:
            pytest.skip("Chưa chạy migration 0010")
        first = g.run(conn)
        count = conn.execute("SELECT count(*) FROM dw.fact_recommendation").fetchone()[0]
        assert g.run(conn) == first
        assert conn.execute("SELECT count(*) FROM dw.fact_recommendation").fetchone()[0] == count
    finally:
        conn.rollback()
        conn.close()
