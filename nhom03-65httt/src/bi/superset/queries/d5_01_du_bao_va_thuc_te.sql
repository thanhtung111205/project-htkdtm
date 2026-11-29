-- Dashboard 5, dataset 1: dự báo M3 và giá trị thực tế khi có, kèm khoảng tin cậy 95 phần trăm.
-- Định nghĩa: mỗi dòng là một (nền tảng, tháng, chỉ số). du_bao là dự báo M3 cho tháng đó; thuc_te rỗng nếu tháng chưa có số thực tế
--   (dòng dự báo tháng kế tiếp); ci_duoi và ci_tren là khoảng tin cậy.
-- Đơn vị: sentiment_index theo thang -100 đến 100; negative_rate theo thang 0 đến 1.
-- Bộ lọc thời gian dùng biến from_dttm, to_dttm của Superset (không viết cứng ngày). Nền tảng chưa có dự báo (chuỗi quá ngắn) không có dòng nào.
SELECT t.full_date                AS month_start,
       p.platform_group,
       p.platform_name,
       CASE m.model_name WHEN 'M3_sentiment_index' THEN 'sentiment_index' ELSE 'negative_rate' END AS chi_so,
       f.forecast_value           AS du_bao,
       f.ci_lower                 AS ci_duoi,
       f.ci_upper                 AS ci_tren,
       f.actual_value             AS thuc_te,
       (f.actual_value IS NULL)   AS la_du_bao_tuong_lai
FROM dw.fact_forecast f
JOIN dw.dim_time     t ON t.time_key     = f.time_key
JOIN dw.dim_platform p ON p.platform_key = f.platform_key
JOIN dw.dim_model    m ON m.model_key    = f.model_key
WHERE m.model_name IN ('M3_sentiment_index', 'M3_negative_rate')
{% if from_dttm %}  AND t.full_date >= '{{ from_dttm }}'
{% endif %}{% if to_dttm %}  AND t.full_date <= '{{ to_dttm }}'
{% endif %}
