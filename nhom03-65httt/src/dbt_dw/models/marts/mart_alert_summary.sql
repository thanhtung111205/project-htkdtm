-- Thống kê cảnh báo theo nền tảng và trạng thái xử lý (đọc từ dw, ghi view ở dw_marts).
SELECT
    p.platform_key,
    p.platform_name,
    fa.status,
    COUNT(fa.alert_key) AS alert_count,
    MAX(fa.detected_at) AS latest_detected_at
FROM {{ source('dw', 'fact_alert') }} AS fa
JOIN {{ source('dw', 'dim_platform') }} AS p
    ON p.platform_key = fa.platform_key
GROUP BY p.platform_key, p.platform_name, fa.status
