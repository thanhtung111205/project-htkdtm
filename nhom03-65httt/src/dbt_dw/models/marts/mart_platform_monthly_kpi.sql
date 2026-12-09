-- Bảng tổng hợp theo nền tảng và tháng phục vụ dashboard KPI & BHI (đọc từ dw, ghi view ở dw_marts).
SELECT
    fp.platform_key,
    p.platform_name,
    p.platform_group,
    t.year,
    t.month,
    t.full_date AS period_start,
    fp.new_review_count,
    fp.positive_rate,
    fp.negative_rate,
    fp.avg_rating,
    fp.sentiment_index,
    fp.bhi,
    fp.review_share_in_group
FROM {{ source('dw', 'fact_platform_period') }} AS fp
JOIN {{ source('dw', 'dim_platform') }} AS p
    ON p.platform_key = fp.platform_key
JOIN {{ source('dw', 'dim_time') }} AS t
    ON t.time_key = fp.time_key
