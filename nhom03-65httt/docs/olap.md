# OLAP trên kho dữ liệu EduVision (Nhóm 03)

Đề cương yêu cầu kho hỗ trợ roll-up, drill-down, slice, dice, pivot. Tài liệu này chỉ dùng cột có thật trong schema `dw`
(xem [erd.md](erd.md), migration 0001 đến 0006). Truy vấn mẫu: [src/bi/olap/olap_queries.sql](../src/bi/olap/olap_queries.sql);
kiểm thử: `python -m pytest src/bi/tests/test_olap.py -q` (cần CSDL có dữ liệu, tự bỏ qua nếu chưa có).

## 1. Phân cấp của từng chiều

| Chiều | Phân cấp (cột có thật) | Ghi chú |
|---|---|---|
| `dim_time` | ngày (`full_date`) → tuần (`week`) → tháng (`month`) → quý (`quarter`) → năm (`year`) | Có thêm `day_of_week`, `is_weekend` (0006). `week` là tuần trong năm nên khi roll-up tuần lên tháng phải gộp qua `full_date`, không gộp theo `week` đơn thuần |
| `dim_hour` | giờ (`hour_key` 0 đến 23) → buổi (`day_part`) | Dùng kèm `dim_time`; `fact_review.hour_key` |
| `dim_platform` | nhóm (`platform_group`: trong_nuoc, quoc_te) → nền tảng (`platform_name`) | Thuộc tính thêm: `category`, `developer` (0006) |
| `dim_aspect` | khía cạnh (`aspect_name`, 5 giá trị) | Phẳng, một mức; chỉ nối qua `fact_review_aspect` |
| `dim_app_version` | nền tảng (`platform_key`) → phiên bản (`version_name`, `release_date`) | Chưa nối được với `fact_review` (fact không có khóa phiên bản). Drill-down theo phiên bản dùng `app_version` của `dw.v_review_filter` (mục 4), không dùng bảng này |
| `dim_source` | loại nguồn (`source_type`) → nguồn (`source_name`) | |

## 2. Phép OLAP áp vào chiều nào

| Phép | Chiều | Truy vấn | Ý nghĩa |
|---|---|---|---|
| Roll-up | `dim_time`: tháng → quý → năm | `rollup` (`GROUP BY ROLLUP (year, quarter, month)`) | Gộp dần số đánh giá, sao trung bình lên cấp cao |
| Drill-down | `dim_platform`: nhóm → nền tảng | `drilldown` (`ROLLUP (platform_group, platform_name)`) | Khoan từ nhóm xuống từng nền tảng; mức khía cạnh thêm bằng `fact_review_aspect` JOIN `dim_aspect` khi M2 có dữ liệu |
| Slice | `dim_time` cố định năm 2025 | `slice` | Cắt một lát theo một chiều |
| Dice | `dim_time` (2024 đến 2025), `dim_platform` (trong nước), `dim_source` (kho ứng dụng) | `dice` | Lọc đồng thời nhiều chiều |
| Pivot | `dim_platform` ở hàng, cảm xúc ở cột | `pivot` (`count(*) FILTER`) | Bảng chéo nền tảng x cảm xúc |
| Pivot, drill-down giờ | `dim_hour`: giờ → buổi (`day_part`) | `pivot_hour` | Cảm xúc theo buổi trong ngày (dùng `fact_review.hour_key`) |
| Dice | `dim_platform.category` x `dim_time` (năm) | `dice_category` | So nhóm ngoại ngữ với học tổng hợp theo năm |
| Drill-down | `dim_platform` | `mismatch` | Tỷ lệ cờ lệch pha `fact_review.is_mismatch` theo nền tảng |
| Drill-down | `dim_platform` → `app_version` | `drill_version` (`ROLLUP (platform_group, platform_name, app_version)`) | Từ cả kho xuống nhóm, nền tảng, phiên bản ứng dụng; dùng `dw.v_review_filter` |

## 3. Giới hạn hiện tại

- Cảm xúc ở truy vấn `pivot` quy đổi từ số sao (4 đến 5 tích cực, 3 trung tính, 1 đến 2 tiêu cực), theo [kpi_bhi.md](kpi_bhi.md). Khi nhãn M1 trong `dw.fact_review_sentiment` đầy đủ, có thể thay bằng `sentiment_label` của `dw.v_review_enriched`.
- `is_mismatch` (truy vấn `mismatch`) chỉ có giá trị cho đánh giá có số sao và đã có nhãn M1: 28.470 trên 45.316 dòng của `dw.fact_review` (bằng số dòng có `rating`, đo ngày 04/12/2026), phần còn lại rỗng nên không vào `mismatch_rate`. `category` đã nạp cho cả 9 nền tảng (`load_platform_attributes.py`).
- `dw.fact_review_aspect` đã có nhãn M2 (26.038 dòng, đo ngày 04/12/2026) và được xem ở dashboard Phân tích khía cạnh. Nhãn cảm xúc theo khía cạnh của Kỹ thuật và Chăm sóc khách hàng thiên về tiêu cực, xem báo cáo kỹ thuật mục 6.2.
- `dw.fact_review` không có khóa phiên bản (thuộc việc N5). Vì vậy phiên bản lấy từ `raw.review_raw.app_version` qua `dw.v_review_filter`; đánh giá không có phiên bản nằm ở `app_version = 'khong_ro'`: 22.091 trên 45.316 đánh giá (48,75%), đo ngày 04/12/2026. `dw.dim_app_version` có 177 dòng.
- Tệp không chứa dữ liệu thật; chỉ có truy vấn và mô tả.

## 4. Drill-down tất cả nền tảng → từng nền tảng → phiên bản ứng dụng → đánh giá gốc (D11)

Đề cương yêu cầu đúng chuỗi này. Mỗi bước dùng một nơi:

| Bước | Ở đâu | Cách làm |
|---|---|---|
| Tất cả nền tảng | Dashboard "Sự kiện và Biến động" (`su-kien-bien-dong`), biểu đồ có sẵn | Tỷ lệ tiêu cực theo nền tảng |
| Nhóm → nền tảng → phiên bản | Cùng dashboard, bảng pivot **"Drill-down nhóm → nền tảng → phiên bản"** (dataset `v_review_filter`) | Đọc từ trái sang phải: nhóm, nền tảng, phiên bản; ba cột số liệu: số đánh giá, sao TB, tỷ lệ tiêu cực. Bảng tính trên toàn bộ lịch sử (không có bộ lọc thời gian riêng). Dòng `khong_ro` là đánh giá không có phiên bản |
| Đánh giá gốc | Trang Review Explorer của website | Mở `/review-explorer?platform=<nền tảng>&version=<phiên bản>`, ví dụ `/review-explorer?platform=DUOLINGO&version=6.103.6`. Trang lọc sẵn, hiện chip các bộ lọc đang bật; thêm `&lang=vi`, `&aspect=`, `&sentiment=`, `&rating=` nếu cần |

Ghi chú khi dùng:

- **Bảng pivot không có dòng tổng của nhóm và nền tảng.** Superset tính tổng phụ bằng phép cộng các ô con, mà sao trung bình và tỷ lệ không cộng được nên sẽ sai; mọi số trong bảng là số của đúng (nhóm, nền tảng, phiên bản) ở dòng đó. Tổng theo nhóm và nền tảng xem ở truy vấn `drill_version` (mức `grouping_level` 3 và 1) hoặc biểu đồ theo nền tảng.
- **Từ dòng pivot sang Review Explorer chưa bấm thẳng được**: Superset không tạo liên kết từ ô pivot ra website, nên sao chép tên nền tảng và phiên bản rồi ghép vào địa chỉ như trên.
- **Kiểm chứng** (đo ngày 04/12/2026): tổng số đánh giá của bảng là 45.316, bằng `count(*)` của `dw.fact_review`. Bảng có 1.906 dòng nền tảng x phiên bản: 1.897 dòng có phiên bản và 9 dòng `khong_ro` (một dòng mỗi nền tảng). Truy vấn `drill_version` ra 1.918 dòng = 1.906 (phiên bản) + 9 (tổng nền tảng) + 2 (tổng nhóm) + 1 (tổng toàn bộ); một dòng mẫu (DUOLINGO 6.103.6: 845 đánh giá, 4,4485 sao, 15,86% tiêu cực) khớp số đếm và sao trung bình tính thẳng từ `raw.review_raw`. Test: `python -m pytest src/bi/tests/test_olap.py -q`.
- **Cảm xúc** là nhãn M1 (`sentiment_label`), khác cách quy đổi từ số sao ở các truy vấn `pivot` phía trên (xem mục 3).

### Bộ lọc dùng chung Ngôn ngữ, Phiên bản và biểu đồ chịu bộ lọc (D12)

Hai bộ lọc này nhắm vào dataset `v_review_filter` (cột `lang`, `app_version`), nên chỉ áp cho biểu đồ dùng dataset đó:

| Dashboard | Biểu đồ chịu bộ lọc Ngôn ngữ, Phiên bản | Biểu đồ KHÔNG chịu |
|---|---|---|
| Tổng quan và BHI | "Đánh giá theo nền tảng (lọc ngôn ngữ, phiên bản)" | 4 thẻ số liệu dùng `v_platform_month` (đã gộp theo tháng, không có ngôn ngữ và phiên bản) |
| So sánh nền tảng | "Đánh giá theo nền tảng (lọc ngôn ngữ, phiên bản)" và "So sánh tiếng Việt và ngôn ngữ khác theo nhóm nền tảng" | 3 biểu đồ dùng `v_platform_month` và biểu đồ "Từ khóa trong đánh giá tiêu cực" |
| Sự kiện và Biến động | Không có hai bộ lọc này | Bảng pivot 33 chịu Thời gian, Nhóm nền tảng, Nền tảng (cùng tên cột) nhưng không lọc được theo ngôn ngữ, phiên bản |

Bộ lọc Thời gian, Nhóm nền tảng, Nền tảng áp lên cả biểu đồ dùng `v_review_filter`: Superset áp theo tên cột, còn thời gian dùng cột thời gian chính của từng dataset (`month_start` hoặc `full_date`). Riêng biểu đồ từ khóa tiêu cực không có cột thời gian nên không chịu bộ lọc Thời gian. Kiểm chứng ngày 04/12/2026 với `dw.v_review_filter`: chọn DUOLINGO cho 13.148 đánh giá ở bảng pivot (dashboard Sự kiện và Biến động) và hai bảng của dashboard So sánh nền tảng; thêm khoảng 01/01 đến 30/06/2026 cho 2.138; chọn DUOLINGO và tiếng Việt cho 6.921 ở hai bảng của dashboard So sánh nền tảng (bảng pivot không có bộ lọc ngôn ngữ).
