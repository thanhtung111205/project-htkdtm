# Kết quả thí nghiệm E2: số sao và cảm xúc văn bản quanh sự kiện

Script: `src/ml/aspects/experiment_e2.py` (`python src/ml/aspects/experiment_e2.py --output-dir data/reports`).
Chạy ngày 29/11/2026 trên bản sao kho dữ liệu cùng ngày (37.556 đánh giá, 320 sự kiện trong `dw.dim_event`), nhãn cảm xúc M1 PhoBERT.

## Câu hỏi

Khi có sự kiện (bản cập nhật, khuyến mãi, mùa thi, sự cố), cảm xúc trong nội dung đánh giá (Sentiment Index từ M1) có phản ánh
thay đổi rõ hơn số sao trung bình không, và hai tín hiệu lệch nhau bao nhiêu?

## Cách đo

- Mỗi cặp sự kiện x nền tảng: so 14 ngày trước sự kiện với 14 ngày sau khi sự kiện kết thúc.
- Chỉ tính ngày có từ 5 đánh giá. Ngưỡng "thay đổi đáng kể": Sentiment Index đổi từ 10 điểm (thang -100 đến 100),
  số sao đổi từ 0,5 sao (thang 1 đến 5). Hai ngưỡng là lựa chọn của nhóm.
- Độ trễ phát hiện: số ngày từ khi sự kiện kết thúc đến ngày đầu tiên một trong hai tín hiệu vượt ngưỡng.
- Lệch pha: đánh giá 4 đến 5 sao nhưng M1 gán tiêu cực, hoặc 1 đến 2 sao nhưng M1 gán tích cực.

## Kết quả

| Chỉ số | Giá trị |
|---|---:|
| Cặp sự kiện x nền tảng | 268 |
| Cặp đủ dữ liệu để so sánh cả hai tín hiệu | 192 |
| Cặp có Sentiment Index thay đổi từ 10 điểm | 146 (76%) |
| Cặp có số sao thay đổi từ 0,5 sao | 85 (44%) |
| Biên độ dao động lớn nhất trung bình: số sao | 0,98 sao |
| Biên độ dao động lớn nhất trung bình: Sentiment Index | 51,4 điểm |
| Cặp phát hiện được tín hiệu sau sự kiện | 75; trễ trung bình 4,6 ngày, trung vị 3 ngày |
| Tỷ lệ lệch pha số sao và nội dung | 7,3% (866 / 11.865 đánh giá có cả sao và nhãn) |

## Diễn giải

1. Cảm xúc văn bản nhạy hơn số sao: với cùng các sự kiện, Sentiment Index vượt ngưỡng ở 76% số cặp, số sao chỉ ở 44%.
   Đây là lý do hệ thống dùng Sentiment Index (không chỉ số sao) cho cảnh báo và dự báo M3.
2. Hai thang đo khác nhau nên so tỷ lệ vượt ngưỡng, không so trực tiếp biên độ. Kết luận phụ thuộc hai ngưỡng đã chọn;
   đổi ngưỡng thì tỷ lệ đổi theo.
3. Khoảng 7% đánh giá có số sao trái với nội dung: nếu chỉ nhìn số sao sẽ bỏ sót nhóm này (khuyến nghị "lệch pha" trên trang
   Tổng quan dùng chính chỉ số này).
4. Hạn chế: sự kiện trong `dim_event` có dòng "cần kiểm tra"; nhiều nền tảng có ít đánh giá mỗi ngày nên 76 cặp không đủ dữ liệu.
   Các ca lệch pha mẫu nằm ở `e2_mismatch_cases_private.csv` (có nội dung đánh giá, không đưa lên Git).

## Sửa lỗi kèm theo

`experiment_e2.py` trước đây chọn `model_key` lớn nhất của tên `M1_phobert`. Kho có hai dòng `M1_phobert` (v0 chứa toàn bộ nhãn,
v1 rỗng) nên lần chạy cũ ra 0 đánh giá có cảm xúc. Nay script chọn phiên bản có nhiều nhãn nhất.
