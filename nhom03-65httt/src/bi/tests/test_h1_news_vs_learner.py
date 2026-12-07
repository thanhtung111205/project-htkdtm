import pytest
from datetime import date
import sys
import os

# Giả lập sys.path để import etl.common
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "src", "etl"))

try:
    from src.etl.common import connect
except ImportError:
    connect = None

def test_h1_news_vs_learner_sql():
    """Kiểm tra câu SQL đối chiếu báo chí và người học với dữ liệu giả định."""
    if connect is None:
        pytest.skip("Không thể kết nối CSDL hoặc thiếu thư viện psycopg")

    with connect() as conn:
        try:
            with conn.cursor() as cur:
                # 1. Chuẩn bị dữ liệu giả trong cùng một giao dịch
                # Tạo nền tảng giả
                cur.execute(
                    "INSERT INTO dw.dim_platform (platform_name, platform_group) "
                    "VALUES ('TEST_H1', 'Trong nước') RETURNING platform_key"
                )
                pk = cur.fetchone()[0]

                # Tạo time_key cho tháng giả 2099-01-01
                cur.execute("SELECT time_key FROM dw.dim_time WHERE full_date = '2099-01-01'")
                tk_row = cur.fetchone()
                if not tk_row:
                    cur.execute(
                        "INSERT INTO dw.dim_time (full_date, day, month, year, quarter, week) "
                        "VALUES ('2099-01-01', 1, 1, 2099, 1, 1) RETURNING time_key"
                    )
                    tk = cur.fetchone()[0]
                else:
                    tk = tk_row[0]

                # Lấy source_key báo chí (google_news = 3)
                cur.execute("SELECT source_key FROM dw.dim_source WHERE source_name = 'google_news'")
                sk_row = cur.fetchone()
                sk = sk_row[0] if sk_row else 3

                # TH1: Đủ điều kiện (3 bài báo, có người học) -> Phải xuất hiện
                cur.execute(
                    "INSERT INTO dw.fact_news_sentiment (source_key, article_id, platform_key, time_key, sentiment_label) VALUES "
                    "(%s, 'art1', %s, %s, 'tich_cuc'), "
                    "(%s, 'art2', %s, %s, 'tich_cuc'), "
                    "(%s, 'art3', %s, %s, 'tieu_cuc')",
                    (sk, pk, tk, sk, pk, tk, sk, pk, tk)
                )
                cur.execute(
                    "INSERT INTO dw.fact_platform_period (platform_key, time_key, new_review_count, sentiment_index) "
                    "VALUES (%s, %s, 100, 10.00)", (pk, tk)
                )

                # TH2: Nền tảng khác chỉ có 2 bài báo -> KHÔNG được xuất hiện
                cur.execute("INSERT INTO dw.dim_platform (platform_name, platform_group) VALUES ('TEST_H1_FEW', 'Trong nước') RETURNING platform_key")
                pk_few = cur.fetchone()[0]
                cur.execute(
                    "INSERT INTO dw.fact_news_sentiment (source_key, article_id, platform_key, time_key, sentiment_label) VALUES "
                    "(%s, 'art4', %s, %s, 'tich_cuc'), (%s, 'art5', %s, %s, 'tich_cuc')",
                    (sk, pk_few, tk, sk, pk_few, tk)
                )
                cur.execute("INSERT INTO dw.fact_platform_period (platform_key, time_key, new_review_count, sentiment_index) VALUES (%s, %s, 50, 20.00)", (pk_few, tk))

                # TH3: Nền tảng khác không có người học -> KHÔNG được xuất hiện
                cur.execute("INSERT INTO dw.dim_platform (platform_name, platform_group) VALUES ('TEST_H1_NO_L', 'Trong nước') RETURNING platform_key")
                pk_no_l = cur.fetchone()[0]
                cur.execute(
                    "INSERT INTO dw.fact_news_sentiment (source_key, article_id, platform_key, time_key, sentiment_label) VALUES "
                    "(%s, 'art6', %s, %s, 'tich_cuc'), (%s, 'art7', %s, %s, 'tich_cuc'), (%s, 'art8', %s, %s, 'tich_cuc')",
                    (sk, pk_no_l, tk, sk, pk_no_l, tk, sk, pk_no_l, tk)
                )

                # 2. Chạy câu SQL từ file
                sql_path = os.path.join(ROOT, "src", "bi", "superset", "queries", "kpi_07_lech_bao_chi_nguoi_hoc.sql")
                with open(sql_path, "r", encoding="utf-8") as f:
                    sql = f.read()

                cur.execute(sql)
                results = cur.fetchall()

                # 3. Kiểm tra kết quả
                test_results = [r for r in results if r[0] == date(2099, 1, 1)]

                # Chỉ có TEST_H1 thỏa mãn (>= 3 bài VÀ có người học)
                assert len(test_results) == 1, f"Sai số lượng kết quả: {[r[1] for r in test_results]}"

                res = test_results[0]
                assert res[1] == 'TEST_H1'
                assert int(res[2]) == 3, "Số bài báo không khớp"
                assert int(res[3]) == 100, "Số đánh giá không khớp"
                assert float(res[4]) == 33.33, f"SI Báo chí sai: {res[4]}"
                assert float(res[5]) == 10.00, f"SI Người học sai: {res[5]}"
                assert float(res[6]) == 23.33, f"Độ lệch sai: {res[6]}"

        finally:
            # LUÔN rollback để bảo vệ dữ liệu thật
            conn.rollback()
