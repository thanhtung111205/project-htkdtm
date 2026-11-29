# Phân tích theo phiên bản ứng dụng và tỷ lệ đánh giá trùng (N5)

Số liệu đo ngày 2026-11-29 trên 28.633 đánh giá trong CSDL cục bộ. Mã: `src/etl/analysis/app_version.py`, `src/etl/quality/duplicate_rate.py`; ngưỡng: `config/app_version.yml`.

## 1. Cảm xúc theo phiên bản và cảnh báo bản phát hành (N5a)

- **Cách nối**: `dw.fact_review` không có khóa phiên bản, nên nối `dw.fact_review` → `clean.review_text` (khóa `review_key`) → `raw.review_raw` (khóa `source`, `review_id`) lấy `app_version`. Không sửa schema.
- **Phạm vi**: chỉ đánh giá có sao (cảm xúc tạm tính theo số sao: 1 đến 2 là tiêu cực) và chỉ phiên bản có từ **30** đánh giá có sao (đề cương).
- **Quy tắc cảnh báo**: tỷ lệ tiêu cực của phiên bản cao hơn phần còn lại của cùng nền tảng ít nhất 10 điểm phần trăm (`min_gap`) và ít nhất 2 sai số chuẩn (`z_threshold`). Hai ngưỡng này là lựa chọn của nhóm, lý do ghi trong `config/app_version.yml`; cần thống nhất lại với Hưng nếu muốn đổi.
- **Chống báo lặp**: mỗi (nền tảng, phiên bản) tối đa một cảnh báo (`metric_name` = `app_version_negative_rate:<phiên bản>`, `time_key` = ngày có đánh giá đầu tiên); chạy lại ghi mới 0 dòng. Mặc định chỉ báo phiên bản xuất hiện trong 90 ngày gần đây, `--all` để xem lịch sử.
- **`dw.dim_app_version`**: điền 171 dòng (các phiên bản đủ 30 đánh giá). `release_date` là **ngày có đánh giá đầu tiên** của phiên bản, chỉ là xấp xỉ, không phải ngày phát hành thật của cửa hàng; `release_notes` để trống vì dữ liệu không có.
- **Đánh giá không có phiên bản** được gom vào nhóm `khong_ro_phien_ban`: thống kê nhưng không cảnh báo và không vào dimension. Có 5.092 trên 27.125 đánh giá có sao (ví dụ HOCMAI thiếu 825/2.621, MONKEY 896/3.499).

Phiên bản đủ ngưỡng theo nền tảng (trên tổng số phiên bản): Busuu 1/492, Khan Academy 4/84, DUOLINGO 11/70, MONKEY 15/224, HOCMAI 20/76, Memrise 23/359, ELSA Speak 30/180, VUIHOC 33/173, Quizlet 34/206. Busuu có rất nhiều phiên bản nhưng phần lớn dưới 30 đánh giá nên hầu như không phân tích được.

**Ví dụ trên dữ liệu thật** (kiểm tay bằng truy vấn riêng): HOCMAI 3.2.8 có 38 trên 49 đánh giá có sao là 1 đến 2 sao (77,6%) so với 33,9% của phần còn lại của HOCMAI (z = 6,5). Cảnh báo duy nhất hiện đang mở theo quy tắc mặc định (90 ngày): DUOLINGO 7.147.1, 33/128 tiêu cực (25,8%) so với 15,6%, đánh giá đầu 2026-11-05. Chạy `--all` cho 11 phiên bản trong toàn bộ lịch sử.

**Giới hạn**: `app_version` do người dùng ghi nhận khi đánh giá (phiên bản họ đang dùng), không phải thời điểm phát hành; thống kê chỉ dùng số sao, chưa dùng nhãn M1; chưa có khóa phiên bản trong fact nên không roll-up được trong OLAP (cần hỏi Tùng nếu muốn thêm cột `app_version_key`).

## 2. Tỷ lệ đánh giá trùng nội dung (N5b)

- **Định nghĩa**: cùng `text_hash` trong `clean.review_text`, cùng nền tảng, cùng tháng (theo ngày đăng). Số dòng thừa = tổng đánh giá trừ số `text_hash` khác nhau; tỷ lệ = dòng thừa / tổng.
- **Ghi vào** `dw.data_quality_log` với `check_type = 'trung_noi_dung'`, `source_name` = tên nền tảng, `details` bắt đầu bằng `[dw] ky=YYYY-MM`. Mỗi lần chạy ghi một đợt mới (cùng `run_id` bắt đầu `dup-`).
- **Kết quả** (cộng các tháng, 826 dòng nền tảng x tháng): DUOLINGO 656/3.753 (17,48%), Memrise 602/3.638 (16,55%), Quizlet 506/3.652 (13,86%), ELSA Speak 363/3.776 (9,61%), MONKEY 317/3.501 (9,05%), VUIHOC 289/3.570 (8,10%), Busuu 199/2.768 (7,19%), HOCMAI 152/2.829 (5,37%), Khan Academy 11/1.146 (0,96%).
- **Kiểm tay**: DUOLINGO 656 dòng thừa khớp truy vấn độc lập; test dựng dữ liệu mẫu 4 đánh giá có 3 bản trùng thì ra đúng 2 dòng thừa, và nội dung trùng khác tháng không bị tính.
- **Giới hạn**: văn bản ngắn như "tốt", "hay" trùng nhau tự nhiên nên không phải mọi bản trùng đều là spam; chưa dùng ở dashboard 6 (xem việc N3).
