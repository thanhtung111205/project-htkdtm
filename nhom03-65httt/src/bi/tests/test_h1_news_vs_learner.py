from datetime import date
import sys
import os

# Giả lập sys.path để import etl.common
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "src", "etl"))

from src.etl.common import connect

def test_h1_news_vs_learner_sql():
    """Kiểm tra câu SQL đối chiếu báo chí và người học với dữ liệu giả định."""
    print("Bắt đầu kiểm thử H1 SQL...")
    with connect() as conn:
        with conn.cursor() as cur:
            # 1. Chuẩn bị dữ liệu giả
            cur.execute("SELECT platform_key FROM dw.dim_platform WHERE platform_name = 'DUOLINGO' LIMIT 1")
            row = cur.fetchone()
            if not row:
                print("Bỏ qua: Chưa có dữ liệu dim_platform")
                return
            pk = row[0]

            # Tạo time_key cho tháng 2024-01-01
            cur.execute("SELECT time_key FROM dw.dim_time WHERE full_date = '2024-01-01'")
            tk_row = cur.fetchone()
            if not tk_row:
                 cur.execute("INSERT INTO dw.dim_time (full_date, day, month, year, quarter) VALUES ('2024-01-01', 1, 1, 2024, 1) RETURNING time_key")
                 tk = cur.fetchone()[0]
            else:
                 tk = tk_row[0]

            # Chèn 3 bài báo (2 tích cực, 1 tiêu cực) -> SI = (2-1)/3 * 100 = 33.33
            cur.execute("DELETE FROM dw.fact_news_sentiment WHERE platform_key = %s AND time_key = %s", (pk, tk))
            cur.execute("INSERT INTO dw.fact_news_sentiment (source_key, article_id, platform_key, time_key, sentiment_label) VALUES "
                        "(1, 'art1', %s, %s, 'tich_cuc'), (1, 'art2', %s, %s, 'tich_cuc'), (1, 'art3', %s, %s, 'tieu_cuc')",
                        (pk, tk, pk, tk, pk, tk))

            # Chèn dữ liệu người học
            cur.execute("DELETE FROM dw.fact_platform_period WHERE platform_key = %s AND time_key = %s", (pk, tk))
            cur.execute("INSERT INTO dw.fact_platform_period (platform_key, time_key, new_review_count, sentiment_index) VALUES "
                        "(%s, %s, 100, 10.00)", (pk, tk))

            # 2. Chạy câu SQL từ file
            sql_path = os.path.join(ROOT, "src", "bi", "superset", "queries", "kpi_07_lech_bao_chi_nguoi_hoc.sql")
            with open(sql_path, "r", encoding="utf-8") as f:
                sql = f.read()

            cur.execute(sql)
            results = cur.fetchall()

            # 3. Kiểm tra kết quả
            if not results:
                raise AssertionError("SQL không trả về kết quả")

            res = [r for r in results if r[0] == date(2024, 1, 1)][0]
            print(f"Kết quả SQL: SI Báo chí={res[4]}, SI Người học={res[5]}, Độ lệch={res[6]}")

            assert float(res[4]) == 33.33, f"SI Báo chí sai: {res[4]}"
            assert float(res[5]) == 10.00, f"SI Người học sai: {res[5]}"
            assert float(res[6]) == 23.33, f"Độ lệch sai: {res[6]}"

            # Dọn dẹp
            conn.rollback()
            print("Kiểm thử H1 SQL: THÀNH CÔNG (đã rollback)")

if __name__ == "__main__":
    try:
        test_h1_news_vs_learner_sql()
    except Exception as e:
        print(f"LỖI KIỂM THỬ: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
