"""Kiểm tra chất lượng bổ sung (G9, D25): lệch phân bố sao, nguồn trả 0, ghi đúng loại. Phần CSDL tự bỏ qua."""

import sys
from pathlib import Path

import pytest

ETL_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ETL_DIR))
sys.path.insert(0, str(ETL_DIR / "quality"))

from check_quality import STAR_MAX_SHIFT, run_extended_checks, star_shifts  # noqa: E402
from common import connect  # noqa: E402


def test_star_shift_needs_enough_reviews_in_both_windows():
    rows = [("a", 100, 40, 100, 10), ("b", 100, 40, 5, 1), ("c", 5, 1, 100, 10)]
    out = star_shifts(rows)
    assert [r[0] for r in out] == ["a"] and out[0][1] - out[0][2] >= STAR_MAX_SHIFT


def test_extended_checks_are_logged_and_rolled_back():
    try:
        conn = connect(connect_timeout=3)
        definition = conn.execute("SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conname = "
                                  "'data_quality_log_check_type_check'").fetchone()
    except Exception:  # noqa: BLE001
        pytest.skip("Không kết nối được CSDL")
    try:
        if not definition or "nguon_tra_0" not in definition[0]:
            pytest.skip("Chưa chạy migration 0012")
        results = run_extended_checks(conn, "kiem-thu-mo-rong", ["app_store_hocmai.csv"], 26)
        types = {r["check_type"] for r in results}
        assert {"ty_le_tieng_viet", "thieu_truong", "nguon_tra_0"} <= types
        zero = next(r for r in results if r["check_type"] == "nguon_tra_0")
        assert (zero["rows_checked"], zero["rows_failed"]) == (26, 1) and "app_store_hocmai" in zero["details"]
        assert all(0 <= r["rows_failed"] <= r["rows_checked"] for r in results)
        assert not [r for r in run_extended_checks(conn, "kiem-thu-2") if r["check_type"] == "nguon_tra_0"]
    finally:
        conn.rollback()
        conn.close()
