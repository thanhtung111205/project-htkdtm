"""Bốn loại kiểm tra chất lượng thêm ở D25: ty_le_tieng_viet, thieu_truong, nguon_tra_0, phan_bo_sao.

Phần đầu là hàm thuần (không cần CSDL). Phần sau chạy trên PostgreSQL thật trong giao dịch hoàn tác với nguồn riêng `qa_src2`,
tự bỏ qua nếu không kết nối được hoặc chưa áp migration 0012. Số kỳ vọng ghi cứng theo dữ liệu gieo, không tính lại bằng mã đang kiểm.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pytest

ETL_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ETL_DIR))
sys.path.insert(0, str(ETL_DIR / "quality"))

import check_quality as cq  # noqa: E402
from common import connect  # noqa: E402

SRC = "qa_src2"
JAN, FEB, MAR = date(2025, 1, 1), date(2025, 2, 1), date(2025, 3, 1)


# ---------------------------------------------------------------- hàm thuần
def test_rating_shift_flags_big_change_and_reports_numbers() -> None:
    rows = [("s", JAN, 5, 30), ("s", FEB, 1, 30)]  # hai phân bố hoàn toàn khác nhau
    [e] = cq.rating_shift_entries(rows)
    assert (e["source_name"], e["rows_checked"], e["rows_failed"]) == ("s", 30, 30)
    assert "1.000" in e["details"] and "vượt" in e["details"] and "2025-02" in e["details"] and "2025-01" in e["details"]


def test_rating_shift_same_distribution_is_not_failed() -> None:
    rows = [("s", JAN, 5, 20), ("s", JAN, 1, 10), ("s", FEB, 5, 20), ("s", FEB, 1, 10)]
    [e] = cq.rating_shift_entries(rows)
    assert e["rows_checked"] == 30 and e["rows_failed"] == 0 and "không vượt" in e["details"]


def test_rating_shift_at_threshold_is_not_failed_and_just_above_is() -> None:
    # kỳ trước 100 đánh giá toàn 5 sao; kỳ này 85 sao 5 và 15 sao 1: khoảng cách đúng 0,15
    rows = [("s", JAN, 5, 100), ("s", FEB, 5, 85), ("s", FEB, 1, 15)]
    assert cq.rating_shift_entries(rows)[0]["rows_failed"] == 0
    rows = [("s", JAN, 5, 100), ("s", FEB, 5, 80), ("s", FEB, 1, 20)]
    [e] = cq.rating_shift_entries(rows)
    assert e["rows_failed"] == 20  # khoảng cách 0,20 nhân 100 đánh giá


def test_rating_shift_uses_two_latest_qualified_months_and_skips_small_ones() -> None:
    rows = [("s", JAN, 5, 40), ("s", FEB, 5, 40), ("s", MAR, 1, 10)]  # tháng 3 dưới 30 đánh giá: bỏ
    [e] = cq.rating_shift_entries(rows)
    assert "2025-02" in e["details"] and "2025-01" in e["details"] and e["rows_failed"] == 0
    assert cq.rating_shift_entries([("s", JAN, 5, 40)]) == []          # chỉ một kỳ đủ lớn: không so được
    assert cq.rating_shift_entries([("s", JAN, 5, 5), ("s", FEB, 1, 5)]) == []


def test_rating_shift_is_per_source() -> None:
    rows = [("a", JAN, 5, 30), ("a", FEB, 1, 30), ("b", JAN, 5, 30), ("b", FEB, 5, 30)]
    got = {e["source_name"]: e["rows_failed"] for e in cq.rating_shift_entries(rows)}
    assert got == {"a": 30, "b": 0}


def test_zero_source_counts_empty_csv_files_per_source() -> None:
    csv_rows = {"google_play_elsa_speak.csv": 120, "google_play_busuu.csv": 0, "app_store_hocmai.csv": 0,
                "app_store_elsa_speak.csv": 5, "youtube_vuihoc.csv": 30, "khac.csv": 0}
    got = {e["source_name"]: (e["rows_checked"], e["rows_failed"], e["details"]) for e in cq.zero_source_entries(csv_rows)}
    assert set(got) == {"google_play", "app_store_vn", "youtube"}   # tệp lạ không thuộc nguồn nào bị bỏ
    assert got["google_play"][:2] == (2, 1) and "google_play_busuu.csv" in got["google_play"][2]
    assert got["app_store_vn"][:2] == (2, 1) and "app_store_hocmai.csv" in got["app_store_vn"][2]
    assert got["youtube"][:2] == (1, 0) and "không có" in got["youtube"][2]


def test_zero_source_without_csv_rows_logs_nothing_and_source_filter_applies() -> None:
    assert cq.zero_source_entries(None) == [] and cq.zero_source_entries({}) == []
    only = cq.zero_source_entries({"google_play_a.csv": 0, "youtube_a.csv": 3}, source="youtube")
    assert [e["source_name"] for e in only] == ["youtube"]


def test_language_share_is_informational_not_an_error() -> None:
    assert "ty_le_tieng_viet" in cq.INFO_CHECK_TYPES
    assert set(cq.EXTRA_CHECK_TYPES) == {"ty_le_tieng_viet", "thieu_truong", "nguon_tra_0", "phan_bo_sao"}


# ---------------------------------------------------------------- trên CSDL thật (giao dịch hoàn tác)
@pytest.fixture()
def conn():
    try:
        connection = connect(connect_timeout=3)
    except Exception as exc:
        pytest.skip(f"Không kết nối được PostgreSQL cục bộ: {type(exc).__name__}")
    try:
        with connection.cursor() as cur:
            cur.execute("SELECT to_regclass('dw.data_quality_log')")
            if cur.fetchone()[0] is None:
                pytest.skip("Chưa chạy migration 0004")
            if not cq.supports_extra_types(cur):
                pytest.skip("Chưa chạy migration 0012 (ràng buộc check_type chưa cho bốn loại mới)")
        yield connection
    finally:
        connection.rollback()
        connection.close()


def _seed(conn):
    with conn.cursor() as cur:
        cur.execute("INSERT INTO dw.dim_source (source_name, source_type) VALUES (%s, 'kho_ung_dung') RETURNING source_key", (SRC,))
        source_key = cur.fetchone()[0]
        cur.execute("SELECT platform_key FROM dw.dim_platform ORDER BY platform_key LIMIT 1")
        row = cur.fetchone()
        if row is None:
            cur.execute("INSERT INTO dw.dim_platform (platform_name, platform_group) VALUES ('QA_PLATFORM', 'trong_nuoc') RETURNING platform_key")
            row = cur.fetchone()
        platform_key = row[0]
        for d in ("2025-01-15", "2025-02-15"):
            cur.execute(
                "INSERT INTO dw.dim_time (time_key, full_date, week, month, quarter, year) "
                "VALUES (to_char(%s::date, 'YYYYMMDD')::int, %s::date, 1, extract(month FROM %s::date), "
                "extract(quarter FROM %s::date), extract(year FROM %s::date)) ON CONFLICT (time_key) DO NOTHING", (d, d, d, d, d))
        # raw: 6 dòng; thiếu ngày 1 (a), thiếu sao 1 (b), thiếu nền tảng 1 (c)
        raw = [("a", 3, "P", None), ("b", None, "P", "2025-01-15T03:00:00+00:00"), ("c", 3, "", "2025-01-15T03:00:00+00:00"),
               ("d", 3, "P", "2025-01-15T03:00:00+00:00"), ("e", 4, "P", "2025-01-15T03:00:00+00:00"), ("f", 5, "P", "2025-01-15T03:00:00+00:00")]
        for review_id, rating, product, created in raw:
            cur.execute("INSERT INTO raw.review_raw (source, review_id, rating, text, product, created_at) VALUES (%s, %s, %s, 'ok', %s, %s)",
                        (SRC, review_id, rating, product, created))
        # clean và fact: 60 đánh giá, 30 tháng 1 toàn 5 sao, 30 tháng 2 toàn 1 sao; 45 tiếng Việt, 15 khác
        cur.execute("INSERT INTO clean.review_text (review_id, source, text, text_hash) "
                    "SELECT 'p' || g, %s, 't', 'h' || g FROM generate_series(1, 60) g", (SRC,))
        cur.execute(
            """
            INSERT INTO dw.fact_review (review_key, time_key, platform_key, source_key, rating)
            SELECT review_key, CASE WHEN n <= 30 THEN 20250115 ELSE 20250215 END, %s, %s, CASE WHEN n <= 30 THEN 5 ELSE 1 END
            FROM (SELECT review_key, row_number() OVER (ORDER BY review_key) AS n FROM clean.review_text WHERE source = %s) c
            """, (platform_key, source_key, SRC))
        cur.execute("UPDATE clean.review_text c SET lang_guess = CASE WHEN n <= 45 THEN 'vi' ELSE 'other' END "
                    "FROM (SELECT review_key, row_number() OVER (ORDER BY review_key) AS n FROM clean.review_text WHERE source = %s) x "
                    "WHERE c.review_key = x.review_key", (SRC,))


def test_new_checks_logged_with_expected_numbers(conn) -> None:
    _seed(conn)
    results = cq_run(conn)
    got = {}
    for r in results:
        got.setdefault(r["check_type"], []).append(r)
    missing = [r for r in got["thieu_truong"] if r["layer"] == "raw"]
    assert sorted((r["rows_checked"], r["rows_failed"]) for r in missing) == [(6, 1), (6, 1), (6, 1)]
    assert {r["details"].split("thiếu ")[1].split(" ")[0] for r in missing} == {"ngày", "số", "nền"}
    [lang] = got["ty_le_tieng_viet"]
    assert (lang["source_name"], lang["rows_checked"], lang["rows_failed"]) == (SRC, 60, 45)   # 75 phần trăm tiếng Việt
    [shift] = got["phan_bo_sao"]
    assert (shift["source_name"], shift["rows_checked"], shift["rows_failed"]) == (SRC, 30, 30)
    assert "nguon_tra_0" not in got   # không truyền csv_rows thì bỏ loại này (đã kiểm bằng hàm thuần ở trên)
    with conn.cursor() as cur:   # đã nằm trong bảng nhật ký, đủ loại
        cur.execute("SELECT DISTINCT check_type FROM dw.data_quality_log WHERE run_id = 'test-extra' ORDER BY 1")
        assert [r[0] for r in cur.fetchall()] == sorted(set(cq.EXTRA_CHECK_TYPES) - {"nguon_tra_0"} | {
            "trung_khoa", "thieu_van_ban", "sao_ngoai_mien", "ngay_ngoai_mien", "mo_coi_khoa_ngoai", "trung_noi_dung"})


def cq_run(conn):
    return cq.run_checks(conn, source=SRC, run_id="test-extra")


def test_dry_run_computes_new_types_but_writes_nothing(conn) -> None:
    _seed(conn)
    dry = cq.run_checks(conn, source=SRC, run_id="test-extra-dry", dry_run=True)
    assert {r["check_type"] for r in dry} >= set(cq.EXTRA_CHECK_TYPES) - {"nguon_tra_0"}
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM dw.data_quality_log WHERE run_id = 'test-extra-dry'")
        assert cur.fetchone()[0] == 0
