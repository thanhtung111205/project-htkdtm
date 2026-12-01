# Nhập dữ liệu dự phòng từ CSV hoặc Excel

Đề cương mục 2 yêu cầu có phương án nhập CSV/Excel khi không thu thập tự động được. Ví dụ: kho ứng dụng chặn collector, mất mạng, hoặc doanh nghiệp, khảo sát gửi dữ liệu dạng bảng.

Dữ liệu nhập tay **đi đúng đường của dữ liệu thu tự động**: raw, clean, dw, chấm M1, tổng hợp `fact_platform_period`, cảnh báo, kiểm tra chất lượng. Vì vậy dashboard, website và chatbot thấy dữ liệu này như mọi nguồn khác.

## Quy trình 2 bước

```bash
cd nhom03-65httt

# Bước 1: kiểm tra và chuyển về 12 cột chuẩn (không ghi vào kho)
python src/etl/import_manual.py duong_dan/du_lieu.xlsx --source khao_sat --dry-run   # chỉ kiểm tra, báo lỗi từng dòng
python src/etl/import_manual.py duong_dan/du_lieu.xlsx --source khao_sat             # ghi data/raw/incoming/manual_<thời điểm>/

# Bước 2: nạp vào kho bằng vòng chạy thường, bỏ bước thu thập
python src/etl/run_pipeline.py --skip-collect --incoming data/raw/incoming/manual_<thời điểm> --dry-run   # chạy thử, hoàn tác
python src/etl/run_pipeline.py --skip-collect --incoming data/raw/incoming/manual_<thời điểm>
```

Bước 1 in sẵn lệnh của bước 2. Luôn truyền `--incoming` đúng thư mục `manual_...`. Nếu để mặc định, vòng chạy sẽ đọc lại mọi CSV cũ trong `incoming`. Không sinh dòng trùng, nhưng chậm.

## Định dạng tệp vào

Nhận `.csv` (UTF-8) và `.xlsx`. Với Excel, chỉ đọc trang tính đầu tiên. Tên cột viết tự do, có dấu hay không dấu đều được:

| Cột chuẩn | Tên cột được nhận | Bắt buộc |
|---|---|---|
| Nền tảng | `nen_tang`, `platform`, `ung_dung`, `app`, `san_pham` | Có, hoặc dùng `--platform` cho cả tệp |
| Nội dung | `noi_dung`, `binh_luan`, `danh_gia`, `text`, `review`, `y_kien` | Có |
| Số sao | `so_sao`, `sao`, `diem`, `rating`, `stars` | Không (1 đến 5) |
| Ngày | `ngay`, `ngay_danh_gia`, `thoi_gian`, `date` | Không (ISO hoặc dd/mm/yyyy, mặc định giờ Việt Nam) |
| Mã đánh giá | `ma_danh_gia`, `review_id`, `id` | Không (thiếu thì sinh mã ổn định từ nội dung) |
| Người dùng | `nguoi_dung`, `ten`, `author`, `user` | Không (chỉ lưu dạng băm) |
| Phiên bản | `phien_ban`, `app_version`, `version` | Không |
| Lượt hữu ích | `luot_huu_ich`, `thumbs_up`, `likes` | Không |
| Phản hồi | `phan_hoi`, `tra_loi`, `reply_text` | Không |

Tạo tệp mẫu: `python src/etl/import_manual.py --tao-mau data/raw/mau.csv`. Tệp gồm 3 dòng minh họa định dạng, có nhãn `[MẪU]`, **không phải dữ liệu thật**, chỉ dùng để chạy thử với `--dry-run`. Mẫu nằm trong mã (`SAMPLE_CSV`) vì thư mục nhóm không đưa tệp CSV lên GitHub.

## Kiểm tra từng dòng

Dòng lỗi bị bỏ và in lý do, kèm số dòng trong tệp. Các dòng hợp lệ vẫn được ghi.

- Thiếu nội dung.
- Nền tảng không có trong `config/platforms.yml`. Tên được so khớp không phân biệt hoa thường và đưa về đúng tên trong cấu hình, ví dụ `duolingo` thành `DUOLINGO`. Muốn thêm nền tảng thì thêm khối vào `platforms.yml` trước.
- Số sao ngoài 1 đến 5, hoặc không phải số nguyên.
- Ngày không đọc được.
- Trùng mã đánh giá trong cùng tệp.

## An toàn dữ liệu

- **Chống trùng khi nhập lại.** Mã đánh giá sinh từ nền tảng, người dùng, ngày và nội dung, nên nhập lại cùng tệp không tạo dòng trùng. Kho chặn trùng theo cặp `(source, review_id)`.
- **Không lưu tên thật.** Tên người dùng chỉ lưu 12 ký tự đầu của SHA-256, giống collector.
- **Nguồn lạ xếp loại `khac`.** Cột `source` nhận giá trị `--source`, mặc định là `nhap_tay`. Trong `dw.dim_source`, nguồn lạ được xếp loại `khac`, nên lọc hoặc tách được trên dashboard.
- **Không đưa tệp lên GitHub.** Thư mục `data/raw/incoming/` đã bị `.gitignore` chặn.

## Kiểm thử

```bash
python -m pytest src/etl/tests/test_import_manual.py -q
```

Bộ kiểm thử gồm 12 trường hợp, không cần cơ sở dữ liệu:
- nhận tên cột có dấu;
- chuẩn hóa nền tảng và ngày;
- mã đánh giá ổn định khi nhập lại;
- bỏ dòng lỗi kèm lý do;
- tệp ghi ra đọc được bằng chính bộ nạp raw của ETL;
- đọc Excel có ô ngày;
- tệp mẫu tạo bằng `--tao-mau` hợp lệ;
- `--dry-run` không ghi tệp.

Đã chạy thử đầu cuối ngày 01/12/2026 với tệp mẫu và `run_pipeline --skip-collect --dry-run --no-post`. Kết quả: 3 dòng đọc, 3 dòng vào raw, 3 vào clean, 3 vào `fact_review`, sau đó hoàn tác.
