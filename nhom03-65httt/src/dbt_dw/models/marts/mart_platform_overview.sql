-- Tổng hợp toàn thời gian theo từng nền tảng E-learning (đọc từ dw, ghi view ở dw_marts).
SELECT
    p.platform_key,
    p.platform_name,
    p.platform_group,
    COUNT(f.review_key) AS total_reviews,
    ROUND(AVG(f.rating)::numeric, 2) AS avg_rating,
    COUNT(*) FILTER (WHERE rs.sentiment_label = 'tich_cuc') AS positive_reviews,
    COUNT(*) FILTER (WHERE rs.sentiment_label = 'trung_tinh') AS neutral_reviews,
    COUNT(*) FILTER (WHERE rs.sentiment_label = 'tieu_cuc') AS negative_reviews,
    ROUND(
        CASE
            WHEN COUNT(rs.review_key) = 0 THEN 0
            ELSE COUNT(*) FILTER (WHERE rs.sentiment_label = 'tich_cuc')::numeric / COUNT(rs.review_key)
        END,
        4
    ) AS positive_rate,
    ROUND(
        CASE
            WHEN COUNT(rs.review_key) = 0 THEN 0
            ELSE COUNT(*) FILTER (WHERE rs.sentiment_label = 'tieu_cuc')::numeric / COUNT(rs.review_key)
        END,
        4
    ) AS negative_rate
FROM {{ source('dw', 'dim_platform') }} AS p
LEFT JOIN {{ source('dw', 'fact_review') }} AS f
    ON f.platform_key = p.platform_key
LEFT JOIN {{ source('dw', 'fact_review_sentiment') }} AS rs
    ON rs.review_key = f.review_key
GROUP BY p.platform_key, p.platform_name, p.platform_group
