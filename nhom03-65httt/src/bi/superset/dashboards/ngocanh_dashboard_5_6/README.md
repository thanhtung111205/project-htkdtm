# Dashboard 5 và 6 (Ngọc Anh, N3)

Hai dashboard: **Dự báo và khuyến nghị** (5) và **Sức khỏe pipeline và chất lượng dữ liệu** (6). Dataset là truy vấn SQL trong [../../queries/](../../queries/) (`d5_*.sql`, `d6_*.sql`); mỗi tệp ghi định nghĩa và đơn vị, và dùng biến lọc thời gian `from_dttm`, `to_dttm` của Superset.

Thư mục này cùng cấp với bản xuất dashboard 1 đến 4 của Hưng nên không đụng vào tệp của Hưng; nhập riêng từng bộ.

## Nhập vào Superset (máy sạch)

1. Chạy Superset theo [../../README.md](../../README.md). Cấu hình cần có `ENABLE_TEMPLATE_PROCESSING` (đã bật trong `superset_config.py` của nhánh này); thiếu thì dataset có `from_dttm` báo lỗi.
2. Nén **nội dung** thư mục này (thấy `metadata.yaml`, `charts/`, `dashboards/`, `datasets/`, `databases/` ở gốc zip, trong một thư mục con duy nhất) thành `.zip`. Có thể bỏ `README.md`.
3. Superset, Dashboards, Import Dashboards, chọn zip. Hộp thoại hỏi mật khẩu của kết nối **EduVision DW**: nhập giá trị `SUPERSET_DB_PASSWORD` trong `.env` (tệp xuất chỉ chứa mật khẩu đã che `XXXXXXXXXX`, không có khóa thật). Nếu máy đã có kết nối "EduVision DW" từ `register_dw.py`, chọn ghi đè hoặc dùng kết nối đó.
4. Mở hai dashboard. Đã thử trên Superset 4.1.4: xóa hết dashboard, chart, dataset rồi nhập lại bằng API thì cả hai dashboard mở lại đủ biểu đồ, không lỗi.

## Bộ lọc và drill-down

- **Thời gian**, **Nhóm nền tảng**, **Nền tảng** (nền tảng phụ thuộc nhóm). Dashboard 5: áp cho mọi biểu đồ (đã kiểm: lọc ELSA Speak năm 2025 cho 24 dòng, lọc nhóm quốc tế cho 92 dòng, khớp truy vấn SQL độc lập).
- Dashboard 6: bộ lọc thời gian áp cho mọi biểu đồ. Nhóm nền tảng và nền tảng chỉ áp cho hai biểu đồ **tỷ lệ trùng nội dung**, vì nhật ký ETL và lỗi chất lượng theo nguồn không có cột nền tảng (nguồn như google_play, không phải nền tảng).
- Drill-down: bảng pivot mở rộng được **nhóm nền tảng, nền tảng** (sai số dự báo, cảnh báo, tỷ lệ trùng) và **tháng, ngày** (số dòng theo bước). Tổng nhóm là tổng các nền tảng bên dưới vì pivot chỉ dùng chỉ số cộng được (đếm, tổng).
- Biểu đồ đường dự báo gộp (trung bình) các nền tảng khi chưa lọc; chọn một nền tảng để xem riêng. Nền tảng chưa có dự báo (DUOLINGO, Khan Academy) không có dòng nào, biểu đồ trống, không lỗi.

## Dữ liệu hiện có (CSDL cục bộ lúc xuất)

- `fact_forecast` 246 dòng (7 nền tảng), `v_alert_open` 1 cảnh báo (DUOLINGO 7.147.1 từ N5a).
- `etl_run_log` mới có 1 lượt chạy `run_pipeline.py --skip-collect` (4 bước). Dashboard 6 sẽ đầy hơn khi pipeline tự chạy hằng ngày.
- Cảnh báo N4 (bất thường) chưa chạy trên DB cục bộ, nên chưa có trong danh sách cảnh báo.
- Dự báo M3 hiện dựa trên cảm xúc quy từ số sao, chưa phải nhãn M1 (xem `docs/thi_nghiem_e4.md`).
