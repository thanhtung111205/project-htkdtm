# Đối chiếu đề cương với phân công (lập tối 26/11/2026)

> Tệp nội bộ của Tùng, **không commit**. Nguồn: `De_Cuong_Nhom03.docx` (mục 2 đến 16), `ke_hoach_hoan_thien_th5.md`, `prompt_va_tieu_chi_kiem_thu.md`, schema và dữ liệu thật trong CSDL ngày 26/11.

## 0. Cập nhật ngày 01/12/2026 (D16)

Rà lại từng khoảng trống G1 đến G28 trên kho thật và nhánh `nhom03-65httt` (sau PR #45). Việc còn lại đã giao trong `docs/giao_viec_05_12.md`, hạn 05/12. Bảng chỉ tiêu định lượng đã đo nằm ở `bao_cao_ky_thuat.md` mục 12.

| Mã | Trạng thái 01/12 | Bằng chứng hoặc việc còn lại |
|---|---|---|
| G1 | ✅ | `dim_time` có `day_of_week`, `is_weekend`; giờ nằm ở `fact_review.hour_key` |
| G2 | ✅ | `dim_platform` có `developer`, `category` |
| G3 | ✅ | `fact_review` có `sentiment_label`, `sentiment_score`, `review_length`, `is_mismatch` |
| G4 | ✅ | `fact_alert` có `recommended_action`, `responsible_department` |
| G5 | ✅ 01/12 | `text_quality.py` (lấy từ nhánh dự phòng): bỏ HTML, rút ký tự lặp, chuẩn hóa viết tắt và emoji (`text_norm`), cờ chất lượng, tách câu, simhash gần trùng. Đã chạy bù 42.425 dòng: 86,6% `ok`, 98 gần trùng. Gắn cờ, không xóa |
| G6 | ⏳ | Tách câu cho ABSA: Thái Anh xác nhận M2 đã xử lý ở bước suy luận |
| G7 | ✅ | `dim_app_version` 175 dòng |
| G8 | ⏳ D12 | Bộ lọc ngôn ngữ, phiên bản trên dashboard (Ngọc Anh, 05/12) |
| G9 | ⏳ D25 | 4 loại kiểm tra chất lượng còn thiếu (Ngọc Anh, 05/12) |
| G10 | ✅ D14 | `src/etl/import_manual.py`, 12 kiểm thử, `docs/nhap_du_lieu_du_phong.md` |
| G11 | ✅ | `docs/thi_nghiem_e1_uit_vsfc.md` |
| G12 | ✅ | `clean.trends_monthly`, `clean.wiki_pageviews_monthly`, `dw.v_interest_monthly` |
| G13 | ⏳ D13 | Bảng `app.user_account`, `app.source_setting` đã có (migration 0009); API và giao diện đăng ký, nguồn, sự kiện ở nhánh backup, Hoàng Anh đưa vào (05/12) |
| G14 | ✅ 01/12 | Dịch vụ `web` (Vite build, nginx) trong `docker-compose.yml`, cổng 3000; đã chạy thử, tải lại đường dẫn con không lỗi |
| G15 | ⏳ D10 | Khuyến nghị có số liệu thật, báo cáo mục 8 (Hưng, 05/12) |
| G16 | ⏳ D8 | Chatbot tầng 2 xong (D7, gói miễn phí, 3 nhà cung cấp dự phòng); chờ bộ 10 câu của Hoàng Anh (03/12) để chấm |
| G17 | ⏳ D26, D27 | Đặc tả và use case xong (báo cáo mục 1); còn hướng dẫn sử dụng (Hoàng Anh), slide (Hưng), bản DOCX/PDF (Tùng, 08/12) |
| G18 | ⏳ D24 | Treemap từ khóa tiêu cực ở dashboard 2 (Thái Anh, 05/12), không chờ M4 |
| G19 | ✅ | Tập vàng người 1.144 dòng đồng thuận, người với người kappa 0,789 |
| G20 | ✅ huấn luyện, ⏳ nạp kho | M2 macro-F1 0,802 (hiện diện khía cạnh); `fact_review_aspect` vẫn 0 dòng, chờ D2 (Thái Anh, 03/12) |
| G21 | ✅ | Vòng chạy có 7 nguồn (bước `news`, `wiki`, `trends`, `app_info` trong `etl_run_log`) |
| G22 | ✅ | `dw.etl_run_log` ghi từng bước, 7 ngày liên tiếp 25/11 đến 01/12 |
| G23 | ⚠️ Một phần | Vòng đêm đã chấm M1, dựng `fact_platform_period`, sinh cảnh báo; **chưa chấm M2** (D23, Thái Anh) và **chưa chạy lại M3** (D25, Ngọc Anh) |
| G24 | ❓ Cần Hưng xác nhận | So sánh trên giai đoạn chung, ghi cỡ mẫu ở dashboard 2 và trang So sánh |
| G25 | ✅ | `generate_alerts.py` có quy tắc tỷ trọng (`dominant_share` trong `config/recommendations.yml`) |
| G26 | ✅ 01/12 | Báo cáo mục 9.1: cơ cấu ngôn ngữ theo nền tảng và nguồn (60,2% tiếng Việt). Bộ lọc ngôn ngữ trên dashboard ở D12 |
| G27 | ✅ 01/12 | Báo cáo Q6: tiếng Việt 54,4% 5 sao, 25,9% 1 sao; 1–2 sao nội dung tích cực 4,5% theo M1 (đề cương ước 12% theo từ khóa) |
| G28 | ⏳ D5 | Thử lời nhắc thứ hai (Hoàng Anh, 04/12) |

**4 khoảng trống dưới đây đã làm xong ngày 01/12 (Tùng):**
1. **G14:** đưa website vào Docker Compose (dịch vụ `web` phục vụ bản build). Đề xuất: Tùng, cùng lúc với D22.
2. **G5:** các bước làm sạch còn thiếu của đề cương mục 6. Đề xuất: Tùng (ETL). Làm trước D22, vì phải chạy lại lớp clean.
3. **G26:** đoạn báo cáo cơ cấu ngôn ngữ theo nền tảng. Đề xuất: Tùng, báo cáo mục 9; số liệu có sẵn bằng một câu SQL.
4. **G27:** tính lại các số sơ bộ của đề cương. Đề xuất: Tùng, báo cáo mục 7, Q6.

**Một chỉ tiêu định lượng chưa đạt mức tối thiểu:** macro-F1 sentiment của M1 trên nhãn người là 0,677, dưới 0,70. Báo cáo đã ghi trung thực ở mục 10 và 12. Nếu còn thời gian (giai đoạn 2), huấn luyện thêm M1 bằng nhãn người để vượt 0,70.

**Lưu ý số liệu lệch giữa hai nơi.** Lời giải thích M3 trong chatbot (`app/services/chatbot.py`, mục EXPLAIN) ghi MAE SI 14,59 so với trung bình trượt 14,30 trên 118 lượt, còn `docs/thi_nghiem_e4.md` ghi 13,65 so với 13,84 trên 116 điểm. Cần Ngọc Anh xác nhận bản đúng để sửa một nơi.

## 1. Kết luận

Kế hoạch hiện có **chưa đủ như đề cương**, dù phần đầu kế hoạch ghi "không cắt việc nào":

1. **Kế hoạch tự mâu thuẫn:** dòng 41 của `ke_hoach_hoan_thien_th5.md` ghi "Cắt trước khi trễ: T10 (M4, E3), T6 tầng 2, TA1 là tùy chọn", tức đang cho phép bỏ 4 hạng mục. Cần **xóa dòng này** và gán người, hạn cho từng hạng mục.
2. **Có 20 hạng mục của đề cương không có người nhận** hoặc chỉ làm một phần (mục 3 bên dưới). Trong đó có 4 hạng mục là **tiêu chí chấm trực tiếp** (mục 15 của đề cương).
3. **T1 (ETL) chưa hoàn thành đủ theo đề cương mục 6** như đã ghi "xong" trước đó: pipeline nạp được dữ liệu nhưng còn thiếu nhiều bước làm sạch và chất lượng.

## 2. Hai việc đang bị cho phép cắt, cần chốt có người làm

| Mã | Hạng mục (đề cương) | Đề xuất người | Hạn | Mức tối thiểu để "có mặt đầy đủ" |
|---|---|---|---|---|
| T10 / M4 | Phân cụm chủ đề phàn nàn (mục 8.1) | Hoàng Anh (sau khi HA2, HA3 xong), Tùng rà | 29/11 12:00 | BERTopic hoặc embedding + K-Means trên đánh giá tiêu cực; silhouette; diễn giải thủ công 5 cụm; bảng từ khóa chủ đề cho dashboard 2 |
| E3 | Đối chiếu độc lập (a) mẫu so với số sao công bố, (b) số đánh giá so với Google Trends, (c) báo chí so với người học | Hoàng Anh (a, b), Thái Anh (c, dùng TA4) | 29/11 12:00 | Mỗi phần một bảng số liệu và 3 dòng kết luận; (c) ghi rõ chỉ mang tính khám phá |
| T6 tầng 2 | Chatbot Text-to-SQL chỉ đọc (mục 11) | Tùng | 29/11 12:00 | Giữ nguyên yêu cầu: vai trò `chatbot_ro`, từ chối câu lệnh ghi; tầng 1 làm trước |
| TA1 | Thu thập sâu bổ sung phần còn mỏng | Thái Anh | 29/11 12:00 | Chạy cho nền tảng thiếu dữ liệu (Duolingo, Khan Academy, Memrise trong dữ liệu 36 tháng gần nhất) và ghi số liệu trước và sau |

## 3. Khoảng trống: hạng mục của đề cương chưa có người nhận

| # | Đề cương | Hiện trạng thật | Đề xuất người | Hạn |
|---|---|---|---|---|
| G1 | **Mục 7.2 và tiêu chí chấm (b)**: `dim_time` có giờ, thứ, cờ cuối tuần | `dim_time` chỉ có `full_date, week, month, quarter, year` | Ngọc Anh (migration 0006, backfill) | 28/11 12:00 |
| G2 | Mục 7.2: `dim_platform` có nhà phát triển, nhóm (học tổng hợp, ngoại ngữ) | Chỉ có `platform_name, platform_group (trong nước/quốc tế), play_id, ios_id` | Ngọc Anh (nguồn: `config/platforms.yml`, `app_info.csv`) | 28/11 12:00 |
| G3 | Mục 7.1: `fact_review` có điểm cảm xúc, nhãn, độ dài, **cờ lệch pha** | Chỉ `rating, thumbs_up`; nhãn ở bảng riêng; độ dài và cờ lệch pha chỉ tính khi gọi API | Ngọc Anh: thêm cột hoặc view có ghi chú độ lệch so với đề cương | 28/11 12:00 |
| G4 | Mục 10: `fact_alert` kèm **đề xuất hành động và bộ phận phụ trách** | Không có cột nào cho hai thông tin này | Ngọc Anh (migration cùng G1) rồi Tùng (T7) điền | 28/11 12:00 |
| G5 | **Mục 6 làm sạch**: bỏ thẻ HTML; bỏ đánh giá quá ngắn hoặc ký tự lặp; chuẩn hóa emoji và từ viết tắt; loại trùng **gần giống** | `cleaning.py` chỉ có NFC, gộp khoảng trắng, che email và điện thoại, băm nội dung trùng **chính xác**, bỏ rỗng | Thái Anh (T1b, thêm bước vào `cleaning.py` và test) | 28/11 18:00 |
| G6 | Mục 6 biến đổi: tách câu và tiền xử lý văn bản cho ABSA | Chưa có | Thái Anh (cùng G5, phục vụ M2) | 28/11 18:00 |
| G7 | Mục 6: gắn phiên bản và sự kiện theo ngày; `dim_app_version` | `dim_app_version` rỗng (0 dòng); `app_info.csv` có sẵn, chưa nạp | Thái Anh (loader từ `app_info.csv`, liên kết đánh giá với phiên bản) | 28/11 18:00 |
| G8 | Mục 9.2: bộ lọc dùng chung **phiên bản, ngôn ngữ** cho dashboard | `lang_guess` chỉ ở `clean.review_text`; phiên bản chưa vào `dw` | Ngọc Anh (đưa vào view cho Superset, cùng G3) | 28/11 18:00 |
| G9 | Mục 6 chất lượng: tỷ lệ tiếng Việt, tỷ lệ thiếu trường, đối chiếu tổng và phân bố sao với cửa hàng, cảnh báo khi nguồn trả 0 | `check_quality.py` có 6 loại kiểm tra (trùng khóa, thiếu văn bản, sao và ngày ngoài miền, mồ côi, trùng nội dung); chưa có 3 loại còn lại | Ngọc Anh (mở rộng N1) | 28/11 18:00 |
| G10 | Mục 2: **có phương án nhập CSV/Excel dự phòng** | Chỉ có `--skip-collect` nạp CSV trong thư mục `incoming`, chưa có tài liệu và test | Tùng (tài liệu, test, ví dụ) | 28/11 18:00 |
| G11 | Mục 8.1 và 4.3: **bổ trợ UIT-VSFC** và các bộ sentiment tiếng Việt khác để kiểm tra tổng quát hóa | Đã tải UIT-VSFC (16.175 câu) nhưng M1 **chưa dùng** | Tùng (T2: một thí nghiệm có và không dùng dữ liệu bổ trợ, ghi vào E1) | 28/11 18:00 |
| G12 | Mục 8.1 M3: **mức quan tâm Google Trends** làm đặc trưng; E3(b) | Có `trends_monthly.csv` (855 dòng) nhưng **không có bảng nào trong CSDL** (galaxy chỉ 6 fact, 7 dim) | Tùng (bảng `clean.trends_monthly`, loader từ T4); Ngọc Anh dùng làm đặc trưng | 27/11 22:00 |
| G13 | Mục 11: website có **đăng ký**, quản lý người dùng, màn hình lịch ETL, quản lý nguồn và sự kiện | JWT hiện chỉ có hai tài khoản đặt trong `.env`; không có bảng người dùng, không có đăng ký | Hoàng Anh (HA3 mở rộng và HA4) | 29/11 12:00 |
| G14 | Mục 5 và 13: **Docker Compose chạy cả website** | Compose có API, PostgreSQL, Superset, n8n; website chạy riêng bằng `npm run dev` | Tùng (thêm dịch vụ frontend dùng nginx) với Hoàng Anh | 29/11 10:00 |
| G15 | Mục 10: mục khuyến nghị có **insight từ số liệu thật** (6 dòng khung) | Chưa có số liệu; phụ thuộc dashboard và M2, M3 | Hưng (HU4), Tùng (T7) | 29/11 12:00 |
| G16 | Mục 11 chatbot: **bộ 10 câu hỏi mẫu**, gói miễn phí kèm phương án dự phòng | Chưa có bộ câu hỏi, chưa chọn nhà cung cấp | Tùng (T6) | 29/11 12:00 |
| G17 | Mục 13 tài liệu: đặc tả yêu cầu, sơ đồ kiến trúc, luồng dữ liệu, mô tả ETL, hướng dẫn sử dụng; slide kèm ảnh demo; bảng kiểm tra khả thi; trả lời Q1 đến Q6 | Chỉ có `erd.md`, `dao_duc_phap_ly.md`, `kpi_bhi.md`; không hạng mục nào có người nhận | Tùng (báo cáo, kiến trúc, luồng dữ liệu, Q1–Q6), Ngọc Anh (ERD, OLAP, ETL), Hoàng Anh (hướng dẫn sử dụng), Hưng (slide, ảnh demo) | 29/11 16:00 |
| G18 | Mục 9.2: dashboard 2 có **treemap hoặc đám mây từ khóa chủ đề** | Chưa có bảng từ khóa hay chủ đề | Hoàng Anh (từ M4) | 29/11 10:00 |
| G19 | Mục 2: ghi nhận **tập vàng người đủ lớn** (tối thiểu 300, mục tiêu 500) | 4 người gán × 140 trừ 100 mẫu trùng khoảng 460; phần của Tùng gán bằng LLM không tính | 4 bạn gán **tối đa 280 dòng được giao** (không chỉ 140) | 27/11 12:00 |
| G20 | Mục 8.1: macro-F1 ABSA đạt **0,65** | Baseline từ khóa chỉ 0,528 | Thái Anh huấn luyện M2 PhoBERT thật (TA3) | 28/11 18:00 |

## 4. Mở rộng trong đề cương ("nếu còn thời gian"): vẫn giao người, ưu tiên cuối

| Hạng mục | Đề xuất | Hạn | Mức tối thiểu |
|---|---|---|---|
| Thông báo Telegram | Tùng (thêm một nút Telegram vào workflow cảnh báo n8n) | 29/11 12:00 | Gửi cảnh báo thử vào một nhóm thử |
| Xuất báo cáo PDF | Hưng (xuất ảnh dashboard hoặc báo cáo cảnh báo ra PDF) | 29/11 12:00 | Một báo cáo mẫu |
| Cảm xúc theo phiên bản và cảnh báo bản phát hành đánh giá thấp (N5) | Ngọc Anh, phụ thuộc G7 | 29/11 12:00 | Chỉ xét phiên bản từ 30 đánh giá |
| Sentiment Index có trọng số lượt hữu ích (HU5) | Hưng | 29/11 12:00 | Một truy vấn và ghi chú App Store hầu như không có lượt hữu ích |
| Tỷ lệ đánh giá trùng nội dung (N5) | Ngọc Anh | 29/11 12:00 | Đã có sẵn kiểm tra `trung_noi_dung` |
| Thu thập thêm nguồn (trang đánh giá, blog công khai) | Thái Anh, **chỉ sau khi đọc robots.txt**; kết quả ghi trung thực kể cả không thực hiện được | 29/11 12:00 | Một báo cáo kiểm tra khả thi |

## 5. Đối chiếu ngắn gọn theo từng mục đề cương

| Mục | Nội dung | Trạng thái |
|---|---|---|
| 2, 4 | Collector Google Play, App Store | **Xong**, tự chạy bằng n8n |
| 2, 4 | YouTube, RSS báo chí, Trends, thông tin ứng dụng | Mã xong (T4, chưa commit); **thiếu bảng Trends (G12)**, loader phiên bản (G7) |
| 2, 4 | CSV/Excel dự phòng | Thiếu (G10) |
| 4.3 | UIT-VSFC, bộ sentiment khác | Thiếu (G11) |
| 6 | Làm sạch, chuẩn hóa, biến đổi, chất lượng | **Một phần**: thiếu G5, G6, G7, G9 |
| 7 | Galaxy schema, 6 fact, 7 dim | Có; **thiếu cột G1, G2, G3, G4** |
| 7.3 | OLAP | Giao N6, chưa làm |
| 8.1 | M1 | Xong huấn luyện và chấm điểm; thiếu đo trên nhãn người, thiếu G11 |
| 8.1 | M2 | Baseline 0,528; **cần PhoBERT** (G20) |
| 8.1 | M3 | Giao N2, mới có dữ liệu |
| 8.1 | M4, bất thường | M4 chưa có người (T10); bất thường giao N4, **cần hỗ trợ kỳ hai tuần** (đề cương mục 8.1 và KPI-09) |
| 8.3 | E1, E2, E4 bắt buộc; E3 tùy chọn | E1 một phần; E2 có mã nhưng yếu; E4 chưa; E3 chưa có người |
| 9 | 10 KPI, 6 dashboard nhúng website | Superset chạy, **0 dashboard**; nhúng chưa cấu hình |
| 10 | Khuyến nghị tự sinh | T7 chưa làm; thiếu G4, G15 |
| 11 | Website, phân quyền, n8n, chatbot | Đăng nhập thật; 1/9 trang dữ liệu thật; n8n **xong**; chatbot chưa; **thiếu G13, G14** |
| 12, 13 | Tài liệu, báo cáo, slide | **Thiếu G17** |
| 13 | Chỉ tiêu định lượng (tập vàng, F1, kappa, 3 ngày, 6 dashboard, 10 câu chatbot) | Chưa đạt: tập vàng người, kappa LLM với người, ABSA ≥ 0,65, dashboard, chatbot |

## 6. Việc cần chốt ngay

1. Xóa dòng "Cắt trước khi trễ" trong `ke_hoach_hoan_thien_th5.md`.
2. Gán G1 đến G20 theo đề xuất trên (hoặc đổi người) và gửi lại cho từng bạn **kèm hạn**.
3. Sửa N4 (phát hiện bất thường) thành **hỗ trợ cả kỳ hai tháng và kỳ hai tuần**, vì đề cương định nghĩa KPI "Số kỳ bất thường" theo 8 kỳ hai tuần.
4. Sửa ghi nhận T1: pipeline nạp dữ liệu xong nhưng chưa đủ bước làm sạch của mục 6.
5. Hỏi tình hình Hưng ngay: 0/8 việc đã nộp, trong khi anh ấy giữ API KPI, 4 dashboard và slide.

---

## 7. Lượt rà thứ hai (tối 26/11, rà từng câu của mục 2 đến 14): thêm 8 khoảng trống

Lượt rà này đọc cả mục 14 (rủi ro và phương án dự phòng, vốn là **cam kết** trong đề cương) và kiểm chứng trên mã, dữ liệu thật.

| # | Đề cương | Hiện trạng thật | Đề xuất người | Hạn |
|---|---|---|---|---|
| G21 | Mục 2, 4, 13: nguồn tự động **3 trở lên** (thêm YouTube hoặc báo chí RSS) | `run_pipeline.py` chỉ gọi 2 collector (`google_play`, `app_store`); YouTube, RSS, Trends, thông tin ứng dụng (T4) **chưa nằm trong vòng chạy tự động** | Tùng (thêm vào `COLLECTORS` và test, sau khi commit T4) | 28/11 12:00 |
| G22 | Mục 2, 6: lịch sử chạy ETL ghi vào kho | `run_pipeline.py` chỉ ghi tệp JSONL; bảng `dw.etl_run_log` chỉ có 2 dòng do bước chấm M1 | Tùng (nạp JSONL vào bảng sau mỗi vòng) | 27/11 18:00 |
| G23 | **Mục 11: chuỗi cập nhật định kỳ** gồm thu thập, ETL, **gán nhãn AI, tính lại chỉ số, làm mới dashboard** | Vòng chạy dừng sau khi nạp `dw`. Mỗi ngày có đánh giá mới nhưng **chưa ai tự chấm M1, tính lại `fact_platform_period`, sinh cảnh báo**; hiện làm tay | Tùng: nối `score_all.py`, `build_platform_period.py`, N4, T7 vào cuối vòng chạy | 28/11 18:00 |
| G24 | Mục 3 và 14: so sánh nền tảng **trên giai đoạn chung, ghi cỡ mẫu** | Chưa có trong yêu cầu của dashboard 3 và trang So sánh | Hưng (HU2) | 28/11 18:00 |
| G25 | Mục 10: ba quy tắc cảnh báo (tỷ lệ tiêu cực khía cạnh vượt ngưỡng; dự báo giảm quá mức cho phép; **nền tảng mất tỷ trọng đánh giá**) | Quy tắc thứ ba chưa có trong N4 và T7 | Tùng (T7), Ngọc Anh (N4 cung cấp chuỗi tỷ trọng) | 29/11 10:00 |
| G26 | Mục 14: lọc tiếng Việt cho mô hình chính, **chỉ so sánh trên cùng ngôn ngữ, báo cáo rõ cơ cấu ngôn ngữ** | 31,7% đánh giá là `other` (ngắn, tiếng Anh, emoji); chưa có báo cáo cơ cấu ngôn ngữ, chưa có bộ lọc ngôn ngữ | Ngọc Anh (G8 đưa `lang` vào view), Tùng (báo cáo) | 28/11 18:00 |
| G27 | Mục 10 và 4.6: **tính lại** các số liệu sơ bộ trong đề cương (57% 5 sao, 26% 1 sao, 12% 1 đến 2 sao có từ tích cực) trên dữ liệu mở rộng và bằng M1 | Chưa tính lại; M1 cho tỷ lệ lệch pha thật là 1.827 đánh giá | Tùng (T11) | 29/11 14:00 |
| G28 | Mục 14: thử **hai lời nhắc** LLM, chọn lời nhắc khớp nhãn người hơn | Mới đo độ nhất quán giữa hai lần gán cùng một lời nhắc (kappa 0,912), chưa so hai lời nhắc khác nhau | Hoàng Anh (HA1, khi có tập vàng người) | 28/11 18:00 |

### Đã kiểm tra và KHÔNG phải khoảng trống
- `raw.review_raw` có đủ `reply_text` (phản hồi nhà phát triển), `author_hash`, `app_version` (22.261/28.892 dòng có giá trị), `crawled_at`: đạt yêu cầu lưu dữ liệu thô nguyên trạng và ẩn danh.
- `docs/kpi_bhi.md` có đủ 10 KPI (KPI-01 đến KPI-10) cộng BHI: khớp 11 chỉ số của đề cương mục 9.1.
- Các bảng `dw` là bảng thật (có thêm view, không thay thế).

## 8. Nghiệm thu theo tiêu chí chấm (mục 15), để không phát hiện muộn

Chốt **29/11 14:00**: Tùng chạy từng dòng dưới đây trên máy sạch và ghi đạt hoặc chưa đạt. Mỗi người tự kiểm phần mình trước 29/11 12:00.

| Tiêu chí | Cách kiểm | Người |
|---|---|---|
| a. Pipeline | Chạy `run_pipeline.py` một vòng đủ 5 nguồn; kiểm `etl_run_log` có dòng; chạy lại không trùng; có làm sạch đủ mục 6 | Tùng, Thái Anh |
| b. Galaxy schema, OLAP | `\d dw.dim_time` có giờ và cờ cuối tuần; 6 fact và 7 dim; 5 truy vấn OLAP chạy được; ERD trong báo cáo | Ngọc Anh |
| c. Dashboard | 6 dashboard có bộ lọc (thời gian, nền tảng, nguồn, khía cạnh, phiên bản, ngôn ngữ), drill-down, nhúng vào website theo vai trò | Hưng, Ngọc Anh, Hoàng Anh |
| d. Mô hình | M1, M2, M3 có số đo trên **nhãn người**, có baseline, có API; kết quả lưu vào kho và hiện trên giao diện | Tùng, Thái Anh, Ngọc Anh |
| e. Khuyến nghị | `fact_alert` có đề xuất hành động và bộ phận; mục khuyến nghị có số liệu thật; email qua n8n | Tùng, Hưng |
| f. Website | Đăng ký, đăng nhập, hai vai trò, quản lý nguồn và sự kiện, tìm kiếm, lọc | Hoàng Anh |
| g. Tự động hóa, chatbot | Workflow n8n chạy thật; chatbot đạt bộ 10 câu hỏi mẫu | Tùng |
| h. Hồ sơ | `docker compose up` chạy cả hệ thống; báo cáo, slide, ảnh demo; README đúng sự thật | Tùng, Hưng |

### Chỉ tiêu định lượng của mục 13 cần kiểm riêng (đạt tối thiểu thì mới an toàn)
| Chỉ tiêu | Tối thiểu | Hiện tại |
|---|---|---|
| Tập vàng người | 300 | Chưa nhận tệp nào |
| Kappa LLM với người | 0,50 | Chưa đo |
| macro-F1 sentiment | 0,70 | 0,86 trên nhãn LLM; chưa đo trên người |
| macro-F1 ABSA | **0,60** | **0,528 (baseline), chưa đạt** |
| Dự báo so với baseline | báo cáo trung thực | Chưa làm |
| Pipeline tự chạy | 3 ngày | 2 ngày (đang chờ ngày 27/11) |
| Dashboard nhúng | 4 | **0** |
| Chatbot trả lời đúng | 6/10 | Chưa làm |
