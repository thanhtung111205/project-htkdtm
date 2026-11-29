-- Dashboard 6, dataset 2: thời điểm cập nhật gần nhất của từng bước ETL.
-- Định nghĩa: thoi_diem_gan_nhat = finished_at lớn nhất trong các lần chạy thành công (success hoặc partial) của bước đó.
-- Đơn vị: timestamptz. Bước chưa có lần chạy thành công không có dòng.
-- Bộ lọc thời gian dùng from_dttm, to_dttm trên started_at.
SELECT step,
       max(finished_at) FILTER (WHERE status IN ('success', 'partial')) AS thoi_diem_gan_nhat,
       count(*)                       AS so_lan_chay,
       count(*) FILTER (WHERE status = 'failed') AS so_lan_loi
FROM dw.etl_run_log
WHERE status IN ('success', 'partial', 'failed')
{% if from_dttm %}  AND started_at >= '{{ from_dttm }}'
{% endif %}{% if to_dttm %}  AND started_at <= '{{ to_dttm }}'
{% endif %}GROUP BY step
