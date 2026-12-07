-- KPI-07: Độ lệch cảm xúc báo chí và người học theo nền tảng-tháng
-- SI_bao_chi = (tich_cuc - tieu_cuc) / tong * 100
-- SI_nguoi_hoc = sentiment_index trong dw.v_platform_month
-- Chỉ trả cặp nền tảng-tháng có đủ cả hai phía; không thay dữ liệu thiếu bằng 0.

WITH news_month AS (
    SELECT f.platform_key,
           dp.platform_name,
           date_trunc('month', dt.full_date)::date AS month_start,
           COUNT(*) AS so_bai,
           ROUND(
               100.0 * (
                   COUNT(*) FILTER (WHERE f.sentiment_label = 'tich_cuc')
                   - COUNT(*) FILTER (WHERE f.sentiment_label = 'tieu_cuc')
               ) / NULLIF(COUNT(*), 0),
               2
           ) AS si_bao_chi
    FROM dw.fact_news_sentiment f
    JOIN dw.dim_time dt ON dt.time_key = f.time_key
    JOIN dw.dim_platform dp ON dp.platform_key = f.platform_key
    GROUP BY f.platform_key, dp.platform_name, date_trunc('month', dt.full_date)::date
),
learner_month AS (
    SELECT platform_key,
           month_start,
           new_review_count AS so_danh_gia,
           sentiment_index AS si_nguoi_hoc
    FROM dw.v_platform_month
    WHERE sentiment_index IS NOT NULL
)
SELECT n.month_start,
       n.platform_name,
       n.so_bai,
       l.so_danh_gia,
       n.si_bao_chi,
       l.si_nguoi_hoc,
       ROUND(n.si_bao_chi - l.si_nguoi_hoc, 2) AS do_lech_bao_chi_nguoi_hoc
FROM news_month n
JOIN learner_month l
  ON l.platform_key = n.platform_key
 AND l.month_start = n.month_start
WHERE n.so_bai >= 3
ORDER BY n.month_start, n.platform_name;
