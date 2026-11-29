-- Dashboard 5, dataset 2: sai số tuyệt đối của dự báo M3 ở các tháng đã có số thực tế.
-- Định nghĩa: sai_so_tuyet_doi = |du_bao - thuc_te|; trung bình theo nền tảng là MAE. Chỉ lấy dòng có thuc_te (không tính tháng kế tiếp).
-- Đơn vị: cùng đơn vị với chỉ số (sentiment_index thang -100 đến 100; negative_rate thang 0 đến 1).
-- Tổng ở mức nhóm nền tảng = trung bình các dòng chi tiết của nhóm đó (drill-down nhóm nền tảng xuống nền tảng).
-- Bộ lọc thời gian dùng from_dttm, to_dttm.
SELECT t.full_date AS month_start,
       p.platform_group,
       p.platform_name,
       CASE m.model_name WHEN 'M3_sentiment_index' THEN 'sentiment_index' ELSE 'negative_rate' END AS chi_so,
       abs(f.forecast_value - f.actual_value) AS sai_so_tuyet_doi
FROM dw.fact_forecast f
JOIN dw.dim_time     t ON t.time_key     = f.time_key
JOIN dw.dim_platform p ON p.platform_key = f.platform_key
JOIN dw.dim_model    m ON m.model_key    = f.model_key
WHERE f.actual_value IS NOT NULL
  AND m.model_name IN ('M3_sentiment_index', 'M3_negative_rate')
{% if from_dttm %}  AND t.full_date >= '{{ from_dttm }}'
{% endif %}{% if to_dttm %}  AND t.full_date <= '{{ to_dttm }}'
{% endif %}
