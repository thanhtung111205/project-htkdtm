-- Dashboard 6, dataset 1: các bước của các vòng chạy ETL (mỗi bước của mỗi lần chạy một dòng) từ dw.etl_run_log.
-- Định nghĩa: thoi_gian_giay = finished_at - started_at; so_dong_* là số dòng đọc, nạp, loại của bước đó.
-- Đơn vị: giây, số dòng. Dashboard sắp theo started_at giảm dần để thấy các vòng gần nhất.
-- Bộ lọc thời gian dùng from_dttm, to_dttm trên started_at. Không đọc raw hay clean (tài khoản chỉ đọc chỉ thấy schema dw).
SELECT run_id,
       step,
       started_at,
       finished_at,
       status,
       input_name,
       rows_read      AS so_dong_doc,
       rows_inserted  AS so_dong_nap,
       rows_dropped   AS so_dong_loai,
       round(extract(epoch FROM (finished_at - started_at))::numeric, 1) AS thoi_gian_giay,
       error_message
FROM dw.etl_run_log
WHERE true
{% if from_dttm %}  AND started_at >= '{{ from_dttm }}'
{% endif %}{% if to_dttm %}  AND started_at <= '{{ to_dttm }}'
{% endif %}
