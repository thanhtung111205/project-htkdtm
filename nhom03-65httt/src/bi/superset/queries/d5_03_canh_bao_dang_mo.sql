-- Dashboard 5, dataset 3: danh sách cảnh báo chưa xử lý (status khác da_xu_ly) kèm đề xuất hành động và bộ phận phụ trách.
-- Định nghĩa: lấy từ view dw.v_alert_open; so_canh_bao = 1 cho mỗi dòng để đếm theo nhóm nền tảng, nền tảng, ngày.
-- Đơn vị: metric_value và threshold cùng đơn vị với metric_name (tỷ lệ 0 đến 1 với các chỉ số tỷ lệ tiêu cực).
-- Bộ lọc thời gian dùng from_dttm, to_dttm trên ngày phát hiện của cảnh báo.
SELECT a.detected_date,
       p.platform_group,
       a.platform_name,
       a.aspect_name,
       a.metric_name,
       a.metric_value,
       a.threshold,
       a.status,
       a.recommended_action,
       a.responsible_department,
       1 AS so_canh_bao
FROM dw.v_alert_open a
JOIN dw.dim_platform p ON p.platform_name = a.platform_name
WHERE true
{% if from_dttm %}  AND a.detected_date >= '{{ from_dttm }}'
{% endif %}{% if to_dttm %}  AND a.detected_date <= '{{ to_dttm }}'
{% endif %}
