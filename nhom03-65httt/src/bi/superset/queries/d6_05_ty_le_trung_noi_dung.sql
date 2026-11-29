-- Dashboard 6, dataset 5: tỷ lệ đánh giá trùng nội dung theo nền tảng và theo tháng (N5b, src/etl/quality/duplicate_rate.py).
-- Định nghĩa: trùng nội dung = cùng text_hash trong cùng nền tảng và cùng tháng; so_dong_thua = tổng đánh giá trừ số nội dung khác nhau;
--   ty_le_trung = so_dong_thua / so_danh_gia (0 đến 1). Chỉ lấy đợt chạy mới nhất của từng nền tảng để không cộng lặp các lần chạy.
-- Đơn vị: số dòng, tỷ lệ. Drill-down: nhóm nền tảng xuống nền tảng; tổng nhóm bằng tổng các nền tảng trong nhóm.
-- Bộ lọc thời gian dùng from_dttm, to_dttm trên tháng của kỳ (month_start).
WITH latest AS (
    SELECT DISTINCT ON (source_name, substring(details FROM 'ky=([0-9]{4}-[0-9]{2})'))
           source_name,
           to_date(substring(details FROM 'ky=([0-9]{4}-[0-9]{2})'), 'YYYY-MM') AS month_start,
           rows_checked, rows_failed
    FROM dw.data_quality_log
    WHERE check_type = 'trung_noi_dung' AND details LIKE '%ky=%'
    ORDER BY source_name, substring(details FROM 'ky=([0-9]{4}-[0-9]{2})'), checked_at DESC, check_key DESC
)
SELECT l.month_start,
       p.platform_group,
       p.platform_name,
       l.rows_checked AS so_danh_gia,
       l.rows_failed  AS so_dong_thua,
       round(l.rows_failed::numeric / NULLIF(l.rows_checked, 0), 4) AS ty_le_trung
FROM latest l
JOIN dw.dim_platform p ON p.platform_name = l.source_name
WHERE true
{% if from_dttm %}  AND l.month_start >= '{{ from_dttm }}'
{% endif %}{% if to_dttm %}  AND l.month_start <= '{{ to_dttm }}'
{% endif %}
