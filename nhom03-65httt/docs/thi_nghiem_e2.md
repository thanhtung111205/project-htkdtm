# Thí nghiệm E2: điểm sao và cảm xúc văn bản quanh sự kiện

Chạy ngày 01/12/2026 trên kho thật, gồm 42.425 đánh giá, tất cả đã có nhãn M1 (`M1_phobert` v0).

## Câu hỏi

Quanh các sự kiện đã biết (cập nhật ứng dụng, khuyến mãi, mùa thi), số sao trung bình hay Sentiment Index (SI) từ nội dung đánh giá phản ánh biến động **rõ hơn và sớm hơn**?

## Cách làm

Script: `src/ml/aspects/experiment_e2.py`. Kiểm thử: `src/ml/tests/test_experiment_e2.py`.

- **Sự kiện:** lấy `dw.dim_event` có `needs_review = false`, cộng 2 bản cập nhật ELSA có ngày công bố rõ. Hai bản cập nhật này mang cột `event_warning` vì ngày rollout chưa xác minh. Sự kiện chung, ví dụ ngày sale, được áp cho từng nền tảng. Kết quả: 270 cặp sự kiện × nền tảng, thuộc 36 sự kiện.
- **Cửa sổ:** 14 ngày trước và 14 ngày sau sự kiện.
- **Mẫu phân tích chính:** 99 cặp có ít nhất 20 đánh giá có nhãn ở cả hai phía. Gồm 88 khuyến mãi, 9 mùa thi, 2 cập nhật.
- **SI** theo `docs/kpi_bhi.md`: `SI = (P − N) / T × 100`, trong đó T tính cả nhãn trung tính.
- **Tín hiệu:** một ngày sau sự kiện có ít nhất 5 đánh giá, và chỉ số lệch khỏi mức trước sự kiện quá ngưỡng. Ngưỡng là 0,5 sao, hoặc 10 điểm SI. **Độ trễ** là số ngày từ sự kiện đến ngày đầu tiên có tín hiệu, đo riêng cho từng chỉ số.
- **Lệch pha:** đánh giá từ 4 sao trở lên nhưng nhãn tiêu cực, hoặc từ 2 sao trở xuống nhưng nhãn tích cực.

Chạy lại:

```bash
python src/ml/aspects/experiment_e2.py
```

Lệnh ghi `data/reports/e2_results.csv` (không commit). Tệp ca lệch pha `e2_mismatch_cases_private.csv` chứa nội dung người dùng đã che email, số điện thoại và đường dẫn. Tệp này chỉ dùng nội bộ.

## Kết quả (99 cặp đủ dữ liệu)

| Chỉ số | Số sao trung bình | Sentiment Index |
|---|---|---|
| Biến động trung bình (giá trị tuyệt đối) | 0,38 sao | 18,0 điểm |
| Biến động quy ra % thang đo | 9,6% (thang 1 đến 5) | 9,0% (thang −100 đến 100) |
| Số cặp có tín hiệu | 45 | **79** |
| Chỉ chỉ số này báo, chỉ số kia không | 2 | **36** |
| Độ trễ phát hiện trung bình | 5,4 ngày | **4,0 ngày** |
| Khi cả hai cùng báo (43 cặp) | sớm hơn ở 2 cặp | **sớm hơn ở 12 cặp**, bằng nhau ở 29 cặp |

- **Hai chỉ số cùng chiều nhưng không thay nhau được.** Tương quan giữa mức đổi sao và mức đổi SI là 0,65; cùng chiều ở 70% số cặp.
- **Lệch pha trong cửa sổ sự kiện là 7,40%** (896 trên 12.101 đánh giá có cả sao và nhãn). Gần mức chung của toàn kho ở mục Q6.

**Kiểm tra độ nhạy theo ngưỡng.** Ngưỡng 10 điểm SI chỉ bằng 5% thang đo, trong khi ngưỡng 0,5 sao bằng 12,5%. Vì vậy mình chạy lại với ngưỡng SI tương đương là 25 điểm. Kết quả vẫn cùng chiều:

| | Số sao | SI (ngưỡng 25) |
|---|---|---|
| Số cặp có tín hiệu | 45 | 68 |
| Chỉ chỉ số này báo | 7 | 30 |
| Độ trễ trung bình | 5,4 ngày | 4,4 ngày |
| Khi cả hai cùng báo (38 cặp) | sớm hơn ở 6 cặp | sớm hơn ở 10 cặp, bằng nhau ở 22 cặp |

**Theo loại sự kiện** (trung bình mức đổi, sau trừ trước):

| Loại | Đổi số sao | Đổi SI |
|---|---|---|
| Cập nhật (2 cặp) | −0,10 | +8,8 |
| Khuyến mãi (88 cặp) | −0,05 | −1,5 |
| Mùa thi (9 cặp) | +0,27 | +0,8 |

**Hai bản cập nhật ELSA Speak** (ngày rollout chưa xác minh, chỉ mang tính thăm dò):
- **27/10/2023:** SI tăng 29,2 điểm, tín hiệu SI xuất hiện sau 9 ngày; số sao chỉ tăng 0,18, không vượt ngưỡng.
- **18/02/2025:** SI giảm 11,7 điểm, số sao giảm 0,38. Không ngày nào đủ 5 đánh giá vượt ngưỡng, nên không có tín hiệu theo ngày.

## Kết luận

1. **SI nhạy hơn và sớm hơn số sao.** SI phát hiện biến động ở 79/99 cặp sự kiện, số sao chỉ ở 45/99. Khi cả hai cùng báo, SI sớm hơn hoặc bằng ở 41/43 cặp. Kết luận giữ nguyên khi siết ngưỡng SI cho tương đương ngưỡng sao.
2. **Số sao bỏ sót thay đổi nằm trong nội dung.** Ví dụ rõ nhất là cập nhật ELSA tháng 10/2023: SI tăng gần 30 điểm trong khi số sao gần như đứng yên. Điều này ủng hộ việc dùng M1 cho cảnh báo (quy tắc N4) thay vì chỉ theo dõi số sao.
3. **Khuyến mãi chung không tạo biến động nhất quán** (trung bình gần 0). Phần lớn sự kiện trong kho là ngày sale áp cho mọi nền tảng, nên không nên diễn giải là tác động của khuyến mãi lên từng nền tảng. Mùa thi có xu hướng tăng nhẹ số sao.

## Giới hạn

- **Không phải quan hệ nhân quả.** Đây là so sánh trước và sau trong cửa sổ 14 ngày, không có nhóm đối chứng. Phân tích chuỗi thời gian ngắt quãng (I4) là phần nâng cấp.
- **Mẫu cập nhật ứng dụng rất nhỏ** (2 cặp), và ngày rollout chưa xác minh.
- **Kết quả phụ thuộc ngưỡng.** Đã kiểm tra độ nhạy ở 2 mức ngưỡng SI. Ngày có dưới 5 đánh giá không được tính tín hiệu, nên nền tảng ít đánh giá ít khi xuất hiện trong kết quả.
- **SI dựa trên nhãn M1.** M1 đạt macro-F1 0,677 trên tập vàng người, nên SI mang sai số của mô hình.

## Sửa lỗi trong lần chạy này

`dw.dim_model` có 2 phiên bản `M1_phobert`: v0 có 42.425 nhãn, v1 đăng ký nhưng có 0 nhãn. Script cũ lấy phiên bản mới nhất, nên mọi SI đều rỗng. Script nay chọn phiên bản mới nhất **có nhãn trong kho**. Ngoài ra, độ trễ được tách thành `rating_lag_days` và `sentiment_lag_days` để so riêng hai chỉ số.
