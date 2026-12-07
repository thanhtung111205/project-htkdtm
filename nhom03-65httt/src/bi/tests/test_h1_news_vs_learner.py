"""Kiểm thử câu SQL KPI-07 (độ lệch cảm xúc báo chí và người học) trên dữ liệu giả.

Mọi dòng giả được chèn trong một giao dịch rồi rollback, không đụng dữ liệu thật:
nền tảng giả TEST_H1_*, tháng giả 01/2099 (time_key 20990101). Không có CSDL thì skip.
"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SQL_PATH = ROOT / "src" / "bi" / "superset" / "queries" / "kpi_07_lech_bao_chi_nguoi_hoc.sql"
sys.path.insert(0, str(ROOT))

THANG_GIA = date(2099, 1, 1)
TIME_KEY_GIA = 20990101


def _connect():
    try:
        from src.etl.common import connect
    except ImportError as exc:  # thiếu psycopg hoặc cấu hình
        pytest.skip(f"Không nạp được src.etl.common: {exc}")
    try:
        return connect()
    except Exception as exc:  # noqa: BLE001 - CSDL chưa chạy
        pytest.skip(f"Không kết nối được CSDL: {exc}")


def _tao_nen_tang(cur, ten: str) -> int:
    cur.execute(
        "INSERT INTO dw.dim_platform (platform_name, platform_group) VALUES (%s, 'trong_nuoc') RETURNING platform_key",
        (ten,),
    )
    return cur.fetchone()[0]


def _them_bai_bao(cur, source_key: int, platform_key: int, nhan: list[str]) -> None:
    for i, label in enumerate(nhan):
        cur.execute(
            "INSERT INTO dw.fact_news_sentiment (source_key, article_id, platform_key, time_key, sentiment_label) "
            "VALUES (%s, %s, %s, %s, %s)",
            (source_key, f"test_h1_{platform_key}_{i}", platform_key, TIME_KEY_GIA, label),
        )


def _them_nguoi_hoc(cur, platform_key: int, so_danh_gia: int, si: float) -> None:
    cur.execute(
        "INSERT INTO dw.fact_platform_period (platform_key, time_key, new_review_count, sentiment_index) "
        "VALUES (%s, %s, %s, %s)",
        (platform_key, TIME_KEY_GIA, so_danh_gia, si),
    )


def test_kpi07_chi_tra_cap_du_hai_phia_va_tu_3_bai():
    conn = _connect()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO dw.dim_time (time_key, full_date, week, month, quarter, year) "
                "VALUES (%s, %s, 1, 1, 1, 2099) ON CONFLICT (full_date) DO NOTHING",
                (TIME_KEY_GIA, THANG_GIA),
            )
            cur.execute("SELECT time_key FROM dw.dim_time WHERE full_date = %s", (THANG_GIA,))
            assert cur.fetchone()[0] == TIME_KEY_GIA

            cur.execute("SELECT source_key FROM dw.dim_source WHERE source_name = 'google_news'")
            row = cur.fetchone()
            if row is None:
                pytest.skip("Kho chưa có nguồn google_news trong dw.dim_source")
            source_key = row[0]

            # Đủ điều kiện: 3 bài (2 tích cực, 1 tiêu cực) và có người học -> phải xuất hiện.
            du = _tao_nen_tang(cur, "TEST_H1_DU")
            _them_bai_bao(cur, source_key, du, ["tich_cuc", "tich_cuc", "tieu_cuc"])
            _them_nguoi_hoc(cur, du, 100, 10.0)

            # Chỉ 2 bài -> không xuất hiện.
            it_bai = _tao_nen_tang(cur, "TEST_H1_IT_BAI")
            _them_bai_bao(cur, source_key, it_bai, ["tich_cuc", "tich_cuc"])
            _them_nguoi_hoc(cur, it_bai, 50, 20.0)

            # Có 3 bài nhưng không có người học -> không xuất hiện.
            khong_nh = _tao_nen_tang(cur, "TEST_H1_KHONG_NGUOI_HOC")
            _them_bai_bao(cur, source_key, khong_nh, ["tich_cuc", "tich_cuc", "tich_cuc"])

            cur.execute(SQL_PATH.read_text(encoding="utf-8"))
            cot = [d.name for d in cur.description]
            ket_qua = [dict(zip(cot, r)) for r in cur.fetchall() if r[0] == THANG_GIA]

        assert [r["platform_name"] for r in ket_qua] == ["TEST_H1_DU"]
        r = ket_qua[0]
        assert r["so_bai"] == 3
        assert r["so_danh_gia"] == 100
        assert float(r["si_bao_chi"]) == pytest.approx(33.33)
        assert float(r["si_nguoi_hoc"]) == pytest.approx(10.0)
        assert float(r["do_lech_bao_chi_nguoi_hoc"]) == pytest.approx(23.33)
    finally:
        conn.rollback()
        conn.close()
