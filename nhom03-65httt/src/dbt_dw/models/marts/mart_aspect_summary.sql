-- Phân tích cảm xúc theo 4 khía cạnh và nền tảng (đọc từ dw, ghi view ở dw_marts).
SELECT
    p.platform_key,
    p.platform_name,
    p.platform_group,
    a.aspect_key,
    a.aspect_name,
    COUNT(fra.review_key) AS total_mentions,
    COUNT(*) FILTER (WHERE fra.sentiment_label = 'tich_cuc') AS positive_mentions,
    COUNT(*) FILTER (WHERE fra.sentiment_label = 'trung_tinh') AS neutral_mentions,
    COUNT(*) FILTER (WHERE fra.sentiment_label = 'tieu_cuc') AS negative_mentions,
    ROUND(
        CASE
            WHEN COUNT(fra.review_key) = 0 THEN 0
            ELSE COUNT(*) FILTER (WHERE fra.sentiment_label = 'tieu_cuc')::numeric / COUNT(fra.review_key)
        END,
        4
    ) AS negative_rate
FROM {{ source('dw', 'fact_review_aspect') }} AS fra
JOIN {{ source('dw', 'dim_platform') }} AS p
    ON p.platform_key = fra.platform_key
JOIN {{ source('dw', 'dim_aspect') }} AS a
    ON a.aspect_key = fra.aspect_key
GROUP BY p.platform_key, p.platform_name, p.platform_group, a.aspect_key, a.aspect_name
