"""Kiểm thử phần đo của E2 (src/ml/aspects/experiment_e2.py) bằng dữ liệu giả, không cần cơ sở dữ liệu."""

from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "aspects"))

import experiment_e2 as e2  # noqa: E402

EVENT_DAY = date(2026, 6, 1)
EVENT = {"event_key": 1, "event_type": "cap_nhat", "start_date": EVENT_DAY, "end_date": None,
         "event_warning": None, "model_name": "M1_phobert"}
PLATFORM = {"platform_key": 1, "platform_name": "Duolingo"}


def _rows(day: date, n: int, rating: int, label: str) -> list[dict]:
    return [{"review_date": day, "review_key": i, "rating": rating, "text": "x", "sentiment_label": label}
            for i in range(n)]


def test_si_theo_kpi_bhi_tinh_ca_trung_tinh():
    rows = _rows(EVENT_DAY, 2, 5, "tich_cuc") + _rows(EVENT_DAY, 1, 1, "tieu_cuc") + _rows(EVENT_DAY, 1, 3, "trung_tinh")
    si, n = e2._sentiment_index(rows)
    assert n == 4 and si == 25.0  # (2 - 1) / 4 * 100


def test_cam_xuc_bao_som_hon_so_sao():
    # Trước sự kiện: 5 sao, tích cực. Ngày +1: sao vẫn 5 nhưng văn bản đã tiêu cực. Ngày +3: sao mới tụt.
    rows = []
    for k in range(1, 8):
        rows += _rows(EVENT_DAY - timedelta(days=k), 5, 5, "tich_cuc")
    rows += _rows(EVENT_DAY + timedelta(days=1), 5, 5, "tieu_cuc")
    rows += _rows(EVENT_DAY + timedelta(days=3), 5, 1, "tieu_cuc")
    result, cases = e2._measure_event(EVENT, PLATFORM, rows, window_days=14)

    assert result["sentiment_lag_days"] == 1
    assert result["rating_lag_days"] == 3
    assert result["detection_lag_days"] == 1
    assert result["rating_change"] < 0 and result["sentiment_index_change"] < 0
    # 5 dòng 5 sao nhưng tiêu cực là lệch pha
    assert result["mismatch_count"] == 5 and len(cases) == 5


def test_khong_du_5_danh_gia_moi_ngay_thi_khong_bao_tin_hieu():
    rows = []
    for k in range(1, 8):
        rows += _rows(EVENT_DAY - timedelta(days=k), 5, 5, "tich_cuc")
    rows += _rows(EVENT_DAY + timedelta(days=1), 4, 1, "tieu_cuc")  # chỉ 4 đánh giá
    result, _ = e2._measure_event(EVENT, PLATFORM, rows, window_days=14)
    assert result["rating_lag_days"] is None and result["sentiment_lag_days"] is None
