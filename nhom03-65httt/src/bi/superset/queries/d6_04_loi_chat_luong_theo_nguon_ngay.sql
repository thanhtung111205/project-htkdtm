-- Dashboard 6, dataset 4: lỗi chất lượng dữ liệu theo nguồn, loại kiểm tra và ngày từ dw.data_quality_log.
-- Định nghĩa: so_dong_loi và so_dong_kiem cộng theo (ngày kiểm tra, nguồn, loại). ty_le_loi = lỗi / kiểm (0 đến 1).
-- Loại trừ các dòng trùng nội dung theo kỳ (details chứa "ky="): chúng nằm ở dataset 5 để không cộng lặp.
-- Đơn vị: số dòng. Drill-down: tháng xuống ngày. Một lần kiểm tra ghi nhiều dòng nên tổng theo ngày cộng các đợt chạy trong ngày.
-- Bộ lọc thời gian dùng from_dttm, to_dttm trên checked_at.
SELECT (checked_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date                    AS ngay,
       date_trunc('month', checked_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date AS thang,
       coalesce(source_name, 'khong_ro')                                      AS nguon,
       check_type                                                             AS loai_kiem_tra,
       sum(rows_failed)                                                       AS so_dong_loi,
       sum(rows_checked)                                                      AS so_dong_kiem,
       round(sum(rows_failed)::numeric / NULLIF(sum(rows_checked), 0), 4)     AS ty_le_loi
FROM dw.data_quality_log
WHERE details NOT LIKE '%ky=%'
{% if from_dttm %}  AND checked_at >= '{{ from_dttm }}'
{% endif %}{% if to_dttm %}  AND checked_at <= '{{ to_dttm }}'
{% endif %}GROUP BY 1, 2, 3, 4
