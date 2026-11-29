-- Dashboard 6, dataset 3: số dòng đọc, nạp và loại theo bước ETL và theo ngày.
-- Định nghĩa: cộng so_dong_* của các dòng nhật ký trong ngày (giờ Việt Nam) theo bước. ty_le_loai = loại / đọc (0 đến 1, rỗng nếu không đọc dòng nào).
-- Đơn vị: số dòng. Drill-down: tháng xuống ngày (cột thang và ngay); tổng tháng bằng tổng các ngày trong tháng.
-- Bộ lọc thời gian dùng from_dttm, to_dttm trên started_at.
SELECT (started_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date               AS ngay,
       date_trunc('month', started_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date AS thang,
       step,
       sum(rows_read)      AS so_dong_doc,
       sum(rows_inserted)  AS so_dong_nap,
       sum(rows_dropped)   AS so_dong_loai,
       round(sum(rows_dropped)::numeric / NULLIF(sum(rows_read), 0), 4) AS ty_le_loai
FROM dw.etl_run_log
WHERE true
{% if from_dttm %}  AND started_at >= '{{ from_dttm }}'
{% endif %}{% if to_dttm %}  AND started_at <= '{{ to_dttm }}'
{% endif %}GROUP BY 1, 2, step
