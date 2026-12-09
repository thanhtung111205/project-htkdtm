# dbt_dw (EduVision BI - tầng trình bày dw_marts)

Thư mục này cấu hình **dbt-postgres bản gọn** để quản lý các view phân tích ở schema `dw_marts` và kiểm thử dữ liệu tự động (`dbt test`), **không sửa hoặc quản lý các bảng đã có trong Alembic (`01`–`12`)**.

## Cài đặt và chạy

Từ thư mục `nhom03-65httt/`:

```powershell
pip install -r src/dbt_dw/requirements.txt
python src/dbt_dw/run_dbt.py --docs
```

Công cụ này là **tùy chọn**: chưa cài dbt thì `run_pipeline.py` ghi `skipped` và chạy tiếp như cũ. Image `etl-runner` hiện chưa kèm dbt nên trong Docker bước này tự bỏ qua; chạy dbt từ máy phát triển.

Các view tạo ra nằm ở schema `dw_marts` (`mart_platform_overview`, `mart_platform_monthly_kpi`, `mart_aspect_summary`, `mart_alert_summary`) và có 15 kiểm thử dữ liệu. Thư mục `logs/` và `target/` do dbt sinh ra đã được bỏ qua trong git.

Các câu lệnh tương đương:
- `dbt run --project-dir src/dbt_dw --profiles-dir src/dbt_dw`
- `dbt test --project-dir src/dbt_dw --profiles-dir src/dbt_dw`
- `dbt docs generate --project-dir src/dbt_dw --profiles-dir src/dbt_dw`
