# Soda Core kiểm tra chất lượng kho dữ liệu (`dw`)

Kiểm tra tự động các bảng cốt lõi trong schema `dw` (`fact_review`, `fact_review_sentiment`, `fact_platform_period`, `dim_platform`, `dim_aspect`) bằng tệp khai báo YAML `checks.yml`.

## Cài đặt và chạy

Từ thư mục `nhom03-65httt/`:

```powershell
pip install -r src/etl/quality/soda/requirements.txt
python src/etl/quality/soda/run_soda.py
```

Với Python 3.12 trở lên, `requirements.txt` kéo thêm `setuptools` vì Soda 3.x còn dùng `distutils`. Chưa cài Soda thì `run_pipeline.py` ghi `skipped` và chạy tiếp như cũ. Bộ kiểm tra gồm 17 điều kiện trên 5 bảng.

Hoặc dùng CLI của Soda trực tiếp:

```powershell
soda scan -d eduvision_dw -c src/etl/quality/soda/configuration.yml src/etl/quality/soda/checks.yml
```
