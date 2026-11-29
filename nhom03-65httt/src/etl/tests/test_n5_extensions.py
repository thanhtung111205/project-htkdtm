"""Kiểm thử N5: cảnh báo phiên bản ứng dụng và tỷ lệ trùng nội dung. Phần cần CSDL chạy trong giao dịch và hoàn tác."""

import sys
from datetime import date
from pathlib import Path

import pytest

ETL_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ETL_DIR))
sys.path.insert(0, str(ETL_DIR / "analysis"))
sys.path.insert(0, str(ETL_DIR / "quality"))

import app_version as av  # noqa: E402
import duplicate_rate as dup  # noqa: E402
from common import connect  # noqa: E402

CFG = {"min_reviews": 30, "min_gap": 0.10, "z_threshold": 2.0, "recent_days": 90,
       "metric_name_prefix": "app_version_negative_rate", "no_version_label": "khong_ro_phien_ban"}


def _rows(version, n, neg, day=date(2026, 11, 1)):
    return [("P", version, day, 1 if i < neg else 5) for i in range(n)]


def test_version_below_min_reviews_never_alerts():
    rows = _rows("1.0", 400, 120) + _rows("2.0", 29, 29)      # 2.0 toàn tiêu cực nhưng chỉ 29 đánh giá
    stats, summary = av.analyze(rows, CFG)
    assert [s.version for s in stats] == ["1.0"] and summary["P"]["versions_eligible"] == 1


def test_clearly_low_version_alerts_once_and_small_gap_does_not():
    rows = _rows("1.0", 300, 90) + _rows("2.0", 60, 42) + _rows("3.0", 60, 20)   # 2.0: 70% so với khoảng 30%
    stats, _ = av.analyze(rows, CFG)
    alerts = av.alertable(stats, CFG, date(2026, 11, 29))
    assert [a.version for a in alerts] == ["2.0"]


def test_no_version_goes_to_own_group_without_error():
    rows = [("P", None, date(2026, 11, 1), 1)] * 50 + _rows("1.0", 100, 30)
    stats, summary = av.analyze(rows, CFG)
    assert summary["P"]["no_version"] == 50 and summary["P"]["versions_total"] == 1
    assert all(s.version != CFG["no_version_label"] for s in stats)


def test_old_versions_not_alerted_unless_all():
    rows = _rows("1.0", 300, 90) + _rows("2.0", 60, 42, date(2024, 1, 5))
    stats, _ = av.analyze(rows, CFG)
    assert av.alertable(stats, CFG, date(2026, 11, 29)) == []
    assert len(av.alertable(stats, CFG, date(2026, 11, 29), all_versions=True)) == 1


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
                pytest.skip("Chưa chạy migration")
        yield connection
    finally:
        connection.rollback()
        connection.close()


def _seed(conn, reviews):
    """reviews: (review_id, text_hash, ngày, phiên bản, sao). Nền tảng QA_N5, nguồn qa_n5 (tạo trong giao dịch)."""
    with conn.cursor() as cur:
        cur.execute("INSERT INTO dw.dim_platform (platform_name, platform_group) VALUES ('QA_N5', 'trong_nuoc') RETURNING platform_key")
        pk = cur.fetchone()[0]
        cur.execute("INSERT INTO dw.dim_source (source_name, source_type) VALUES ('qa_n5', 'khac') RETURNING source_key")
        sk = cur.fetchone()[0]
        for rid, h, d, ver, rating in reviews:
            tk = int(d.strftime("%Y%m%d"))
            cur.execute("INSERT INTO dw.dim_time (time_key, full_date, week, month, quarter, year) VALUES (%s, %s, 1, %s, %s, %s) "
                        "ON CONFLICT (time_key) DO NOTHING", (tk, d, d.month, (d.month - 1) // 3 + 1, d.year))
            cur.execute("INSERT INTO raw.review_raw (source, review_id, rating, text, created_at, app_version) "
                        "VALUES ('qa_n5', %s, %s, 'x', %s, %s)", (rid, rating, f"{d.isoformat()}T05:00:00+00:00", ver))
            cur.execute("INSERT INTO clean.review_text (review_id, source, text, text_hash) VALUES (%s, 'qa_n5', 'x', %s) RETURNING review_key",
                        (rid, h))
            cur.execute("INSERT INTO dw.fact_review (review_key, time_key, platform_key, source_key, rating) "
                        "VALUES (%s, %s, %s, %s, %s)", (cur.fetchone()[0], tk, pk, sk, rating))


def test_duplicate_rate_matches_hand_count(conn):
    jan, feb = date(2025, 1, 10), date(2025, 2, 10)
    _seed(conn, [("1", "h1", jan, None, 5), ("2", "h1", jan, None, 5), ("3", "h1", jan, None, 5), ("4", "h2", jan, None, 5),
                 ("5", "h1", feb, None, 5), ("6", "h3", feb, None, 5)])  # tháng 2: h1 trùng với tháng 1 nhưng khác kỳ nên không tính
    results = {r["period"]: r for r in dup.run(conn, run_id="test-dup", platform="QA_N5")}
    assert (results["2025-01"]["rows_checked"], results["2025-01"]["rows_failed"]) == (4, 2)   # đếm tay: 3 bản h1 thừa 2
    assert (results["2025-02"]["rows_checked"], results["2025-02"]["rows_failed"]) == (2, 0)
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM dw.data_quality_log WHERE run_id = 'test-dup' AND check_type = 'trung_noi_dung'")
        assert cur.fetchone()[0] == 2


def test_app_version_alert_written_once_and_dim_filled(conn):
    base = date(2026, 11, 20)
    reviews = [(f"a{i}", f"ha{i}", base, "1.0", 1 if i < 90 else 5) for i in range(300)]
    reviews += [(f"b{i}", f"hb{i}", base, "2.0", 1 if i < 42 else 5) for i in range(60)]
    reviews += [(f"c{i}", f"hc{i}", base, "3.0", 1) for i in range(29)]          # 29 đánh giá toàn tiêu cực: không được cảnh báo
    reviews += [(f"d{i}", f"hd{i}", base, None, 5) for i in range(10)]          # không có phiên bản
    _seed(conn, reviews)
    first = av.run(conn, CFG, platform="QA_N5", today=date(2026, 11, 29))
    second = av.run(conn, CFG, platform="QA_N5", today=date(2026, 11, 29))
    assert [a.version for a in first["alerts"]] == ["2.0"] and first["inserted"] == 1 and second["inserted"] == 0
    with conn.cursor() as cur:
        cur.execute("SELECT version_name, release_date FROM dw.dim_app_version d JOIN dw.dim_platform p USING (platform_key) "
                    "WHERE p.platform_name = 'QA_N5' ORDER BY 1")
        assert cur.fetchall() == [("1.0", base), ("2.0", base)]   # 3.0 dưới 30 đánh giá không vào dimension
