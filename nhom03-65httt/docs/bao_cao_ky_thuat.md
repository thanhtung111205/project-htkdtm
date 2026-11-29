# Báo cáo kỹ thuật EduVision BI (Nhóm 03 – 65HTTT)

> **Trạng thái:** bản khung ngày 28/11/2026, dùng cho buổi báo cáo tiến độ 30/11; bản cuối nộp 15/12.
> Số liệu trong báo cáo lấy trực tiếp từ kho `dw` ngày 28/11/2026, sau vòng ETL lúc 07:47. Khi chạy lại, các con số sẽ thay đổi theo dữ liệu mới.
> Mục ghi **⏳ CẦN BỔ SUNG** là phần còn thiếu, có ghi người phụ trách và hạn.

| Mục | Người viết | Trạng thái |
|---|---|---|
| 1. Bài toán và đặc tả yêu cầu | Tùng | Khung |
| 2. Kiến trúc tổng thể | Tùng | Xong |
| 3. Luồng dữ liệu và tự động hóa | Tùng | Xong |
| 4. ETL | Ngọc Anh (chi tiết), Tùng (tóm tắt) | Khung |
| 5. Kho dữ liệu và OLAP | Ngọc Anh | Có ở `erd.md`, `olap.md` |
| 6. Mô hình AI và thí nghiệm | Tùng (M1, E1), Thái Anh (M2), Ngọc Anh (M3, E4), Hoàng Anh (E3) | Một phần |
| 7. Trả lời Q1–Q6 | Tùng | Q1, Q4, Q5, Q6 có số; Q2, Q3 chờ M2 |
| 8. Khuyến nghị hành động | Tùng và Hưng (G15) | Khung |
| 9. Kiểm tra khả thi dữ liệu | Tùng | Xong |
| 10. Hạn chế | Cả nhóm | Khung |
| 11. Hướng dẫn sử dụng | Hoàng Anh | ⏳ |

---

## 1. Bài toán BI và đặc tả yêu cầu

**Bài toán.** Phản hồi của học viên về các nền tảng E-learning nằm rải rác trên kho ứng dụng, YouTube và báo chí, chủ yếu ở dạng văn bản tự do. EduVision BI thu thập tự động các phản hồi công khai của 9 nền tảng (4 trong nước, 5 quốc tế), chấm cảm xúc bằng AI, tổng hợp vào kho dữ liệu và trả lời 6 câu hỏi kinh doanh Q1–Q6 cho nhà quản lý nền tảng.

**Người dùng.** Quản trị (Admin) và Người xem (Analyst/Viewer).

**Yêu cầu chức năng chính** (đối chiếu đề cương mục 1 và 11):

| Mã | Yêu cầu | Phân hệ | Trạng thái (mã dự phòng 29/11) |
|---|---|---|---|
| F1 | Thu thập theo lịch: Google Play, App Store, YouTube (API chính thức), báo chí (RSS) | Thu thập | ✅ Chạy hằng đêm qua n8n |
| F2 | Nhập CSV/Excel dự phòng | Thu thập | ✅ `src/etl/import_manual.py`, mẫu `docs/mau_nhap_du_lieu.csv` |
| F3 | ETL làm sạch, loại trùng, ẩn danh, ghi nhật ký chất lượng | ETL | ✅ |
| F4 | Kho galaxy schema hỗ trợ OLAP | Kho | ✅ |
| F5 | Cảm xúc 3 lớp (M1), theo khía cạnh (M2), dự báo (M3), phát hiện bất thường | AI | ✅ (M2 chấm vào kho bằng `score_aspects.py`, vòng đêm chấm phần mới) |
| F6 | 6 dashboard Superset nhúng website | BI | ✅ nhúng bằng guest token (`/api/v1/superset/guest-token`) |
| F7 | Cảnh báo và khuyến nghị tự sinh, email qua n8n | Cảnh báo | ✅ đủ 5 loại cảnh báo, gồm 3 quy tắc tháng G25 (`config/alert_rules.yml`) |
| F8 | Website đăng nhập, đăng ký, 2 vai trò, quản lý người dùng, nguồn, sự kiện, nút "Cập nhật dữ liệu" | Website | ✅ thêm trang Theo dõi nền tảng (cá nhân hóa) |
| F9 | Chatbot hỏi đáp tiếng Việt trên số liệu kho | Chatbot | Tầng 1 ✅, tầng 2 Text-to-SQL chỉ đọc ✅ (cần GEMINI_API_KEY) |

**Yêu cầu phi chức năng:** chạy bằng Docker Compose; dữ liệu thô nằm ngoài Git; định danh tác giả được băm; giãn cách tối thiểu 2 giây giữa các lần gọi nguồn (`docs/dao_duc_phap_ly.md`); API chỉ mở trên `127.0.0.1`; chatbot chỉ đọc và truy vấn có tham số.

**Sơ đồ use case:**

```mermaid
flowchart LR
    K((Khách)) --> DK[Đăng ký tài khoản Người xem]
    V((Người xem)) --> XEM[Xem Tổng quan, So sánh, Khía cạnh, Xu hướng]
    V --> DB[Xem 6 dashboard Superset nhúng]
    V --> RE[Tìm và lọc đánh giá]
    V --> CB[Xem cảnh báo và khuyến nghị]
    V --> TD[Theo dõi nền tảng, nhận cảnh báo riêng]
    V --> TL[Hỏi trợ lý AI]
    A((Quản trị)) -->|kế thừa mọi quyền Người xem| V
    A --> CN[Bấm Cập nhật dữ liệu]
    A --> XL[Đổi trạng thái cảnh báo]
    A --> NG[Bật/tắt nguồn thu thập]
    A --> SK[Thêm, sửa, xóa sự kiện]
    A --> ND[Quản lý người dùng: vai trò, khóa, mật khẩu]
    A --> NK[Xem nhật ký ETL và chất lượng dữ liệu]
    A --> NT[Nhập CSV/Excel dự phòng]
```

---

## 2. Kiến trúc tổng thể

Hệ thống có 5 tầng như đề cương mục 5. Mọi thành phần chạy trong Docker Compose, chia theo profile:

```mermaid
flowchart LR
  subgraph T1["Tầng 1 – Nguồn"]
    GP[Google Play]
    AS[App Store RSS]
    YT[YouTube Data API v3]
    NW[Google News RSS<br/>+ 5 báo giáo dục]
    TR[Google Trends]
    EV[Bảng sự kiện]
  end
  subgraph T23["Tầng 2–3 – PostgreSQL"]
    RAW[(raw)]
    CLEAN[(clean)]
    DW[(dw<br/>galaxy schema)]
  end
  subgraph T4["Tầng 4 – AI và phân tích"]
    M1[M1 PhoBERT<br/>cảm xúc 3 lớp]
    M2[M2 ABSA]
    M3[M3 dự báo]
    AN[Phát hiện bất thường N4]
    AL[Cảnh báo và khuyến nghị T7]
  end
  subgraph T5["Tầng 5 – Trình bày và hành động"]
    API[FastAPI]
    WEB[Website React]
    SS[Superset]
    BOT[Chatbot]
    N8N[n8n]
    MAIL[Email]
  end
  GP & AS & YT --> RAW --> CLEAN --> DW
  NW --> CLEAN
  TR & EV --> DW
  DW --> M1 & M2 & M3 & AN
  M1 & M2 & M3 --> DW
  AN --> AL --> DW
  DW --> SS & API
  API --> WEB & BOT
  SS --> WEB
  N8N -->|gọi etl-runner| RAW
  N8N -->|đọc fact_alert| MAIL
```

| Dịch vụ Compose | Profile | Cổng (chỉ 127.0.0.1) | Vai trò |
|---|---|---|---|
| `postgres` | mặc định | 5432 | Kho dữ liệu: các schema `raw`, `clean`, `dw` |
| `migrate` | mặc định | – | Alembic: dựng và nâng cấp lược đồ (hiện ở revision 0007) |
| `api` | mặc định | 8000 | FastAPI: xác thực JWT, M1, đánh giá, dự báo, bất thường, chatbot |
| `superset` | `bi` | 8088 | Dashboard, dùng vai trò chỉ đọc `superset_ro`, chỉ thấy schema `dw` |
| `etl-runner` | `automation` | không mở ra ngoài | Bọc `run_pipeline.py` sau điểm cuối HTTP có khóa để n8n gọi |
| `n8n` | `automation` | 5678 | 3 workflow: ETL hằng ngày, webhook "Cập nhật dữ liệu", email cảnh báo |
| `mailpit` | `automation` | 8025 | Hộp thư thử để kiểm tra email cảnh báo |

**Quyết định kiến trúc:**
- **n8n không chạy Python trực tiếp**, mà gọi `etl-runner` qua HTTP có khóa `X-Runner-Token`. Tham số được kiểm tra theo danh sách trắng, lệnh dựng thành danh sách đối số (không qua shell), và có thời gian chờ tối thiểu giữa hai lần chạy.
- **Chấm M1 chạy trên máy chủ** (Task Scheduler 03:00), vì ảnh `etl-runner` không chứa torch và mô hình, để ảnh nhỏ. Vòng 02:00 bỏ qua bước chấm; vòng 03:00 chấm phần mới rồi tổng hợp lại.
- Hai vòng dùng chung khóa `pipeline.lock`, nên không chạy chồng nhau.

---

## 3. Luồng dữ liệu và tự động hóa

```mermaid
sequenceDiagram
  autonumber
  participant N as n8n (02:00)
  participant R as etl-runner
  participant C as Collector
  participant DB as PostgreSQL
  participant H as Task Scheduler (03:00)
  N->>R: POST /run {count: 100, with_context: true}
  R->>C: Google Play, App Store × 9 nền tảng; YouTube 8 nền tảng
  C-->>R: CSV 12 cột chuẩn (data/raw/incoming/<thời điểm>/)
  R->>DB: raw.review_raw → clean.review_text → dw.fact_review (loại trùng theo nguồn và mã đánh giá)
  R->>DB: dw.fact_platform_period (nền tảng × tháng), sinh cảnh báo vào dw.fact_alert
  R->>C: Báo chí 45 ngày gần nhất
  R->>DB: clean.news_article (ON CONFLICT bỏ qua bài đã có)
  R->>DB: dw.etl_run_log (từng bước: số dòng đọc, mới, bỏ)
  N->>R: GET /status (chờ xong)
  H->>DB: Chấm M1 cho đánh giá chưa có nhãn → dw.fact_review_sentiment
  H->>DB: Tổng hợp lại fact_platform_period, sinh cảnh báo
  Note over N,DB: Mỗi 15 phút n8n đọc dw.v_alert_open và gửi email khi có cảnh báo mới
```

**Lịch tự động:**

| Thời điểm | Bộ chạy | Việc |
|---|---|---|
| 02:00 hằng ngày | n8n "ETL hằng ngày" → etl-runner | Thu 4 nguồn → raw → clean → dw → tổng hợp → cảnh báo → báo chí |
| 03:00 hằng ngày | Windows Task Scheduler `EduVisionBI-ChamDiemM1` | Chấm M1 cho phần mới → tổng hợp lại → cảnh báo |
| Mỗi 15 phút | n8n "Email cảnh báo" | Đọc cảnh báo đang mở, gửi email |
| Khi Admin bấm | n8n webhook "Cập nhật dữ liệu" | Chạy một vòng ngay (có thời gian chờ chống bấm liên tục) |

**Số liệu vận hành (29/11/2026):**
- Kho có **37.556 đánh giá**: Google Play 23.918, App Store 3.930, YouTube 9.708. **100% đã có nhãn M1.**
- Ngoài ra có 441 bài báo (`clean.news_article`), trong đó 125 bài đã chấm cảm xúc (`dw.fact_news_sentiment`), và 855 dòng Google Trends (`clean.trends_monthly`).
- `dw.etl_run_log`: 28 vòng từ 25/11 đến 29/11, chạy liên tục 5 ngày. Trang Quản trị, tab Nhật ký hiển thị từng vòng và từng bước.
- Một vòng đầy đủ mất khoảng 340 giây (YouTube khoảng 207 giây) và dùng khoảng 1.700/10.000 đơn vị hạn mức YouTube mỗi ngày.

---

## 4. Quy trình ETL

Tóm tắt (đề cương mục 6):
- **Extract:** mỗi nguồn một collector, đọc danh sách nền tảng từ `config/platforms.yml`; thêm nền tảng chỉ cần thêm một mục cấu hình.
- **Làm sạch:** loại trùng theo (nguồn, mã đánh giá), bỏ đánh giá rỗng, chuẩn hóa Unicode, đưa thời gian về GMT+7, phát hiện ngôn ngữ, băm định danh tác giả.
- **Load:** nạp dimension trước, fact sau; upsert để chạy lại không sinh trùng.
- **Chất lượng:** `dw.data_quality_log` và `dw.etl_run_log`; báo rõ khi một nguồn trả về 0 bản ghi (ví dụ App Store của HOCMAI, xem mục 9).

**Quy tắc làm sạch** (`src/etl/transform/cleaning.py`, `text_quality.py`; cột mới ở migration 0008):

| Bước | Quy tắc | Kết quả trên 37.556 đánh giá (29/11) |
|---|---|---|
| Thẻ HTML | Bỏ thẻ, đổi `<br>` thành xuống dòng, giải mã `&amp;`, `&#39;` | Áp dụng cho mọi đánh giá mới |
| Unicode, khoảng trắng | NFC, bỏ ký tự vô hình, gộp khoảng trắng | Áp dụng toàn bộ |
| Thông tin cá nhân | Che email thành `[EMAIL]`, số điện thoại thành `[SDT]` | Áp dụng toàn bộ |
| Rỗng | Bỏ đánh giá không còn nội dung | Đếm ở `clean_dropped_empty` mỗi vòng |
| Trùng chính xác | Khóa (nguồn, mã đánh giá); băm nội dung chuẩn hóa | 0 dòng trùng khóa; 7.209 dòng (19,2%) trùng nội dung, chủ yếu câu ngắn kiểu "rất hay" |
| Gần trùng | Simhash 3 từ, Hamming ≤ 3, chỉ xét văn bản từ 6 từ, bỏ qua emoji lặp | 78 đánh giá đánh dấu `near_dup_of` |
| Chất lượng | `quality_flag`: quá ngắn (dưới 2 từ có nghĩa), ký tự lặp ("hahaha"), chỉ emoji | ok 32.282; quá ngắn 4.732; chỉ emoji 511; ký tự lặp 31 |
| Chuẩn hóa cho mô hình | `text_norm`: chữ thường, viết tắt thành từ đầy đủ ("ko" → "không"), emoji thành từ cảm xúc | Lưu riêng, văn bản gốc giữ ở `text` |
| Tách câu (cho ABSA) | Tách theo dấu câu và từ nối tương phản ("nhưng", "tuy nhiên") | Lưu số câu ở `sentence_count` |

Đánh giá gắn cờ chất lượng **không bị xóa**: phân tích chính lọc `quality_flag = 'ok'`, số liệu gốc vẫn đối chiếu được.

**Nhập dự phòng (F2):** `python src/etl/import_manual.py tep.xlsx` kiểm tra tệp CSV/Excel (tên cột tiếng Việt hoặc tiếng Anh), ghi dòng lỗi kèm lý do ra `<tệp>_loi.csv`, chuẩn hóa về định dạng collector; thêm `--load` để nạp qua đúng đường ETL tự động (raw → clean → dw → chấm M1 → tổng hợp → cảnh báo). Mã đánh giá tự sinh ổn định nên nhập lại cùng tệp không sinh trùng.

**Bật/tắt nguồn:** Admin tắt một nguồn của một nền tảng trên trang Quản trị (`app.source_setting`); vòng chạy kế tiếp bỏ qua collector đó.

---

## 5. Kho dữ liệu và OLAP

Xem `docs/erd.md` (galaxy schema, grain từng bảng fact) và `docs/olap.md` (roll-up, drill-down, slice, dice, pivot).

Sơ đồ galaxy schema dạng mermaid có trong `docs/erd.md` (GitHub tự vẽ). Migration 0008 thêm schema `app` (tài khoản, cấu hình nguồn, theo dõi nền tảng) tách khỏi kho `dw`, và hai view `dw.v_review_filter`, `dw.v_aspect_month`.

⏳ **CẦN BỔ SUNG (Ngọc Anh, 10/12):** ảnh sơ đồ galaxy schema để đưa vào slide.

---

## 6. Mô hình AI và thí nghiệm

### 6.1. M1 – Cảm xúc 3 lớp và E1 (Tùng)

Tập vàng người gán gồm **1.144 dòng**, 5 người gán. Độ đồng thuận giữa hai người gán: **kappa 0,789**.

| Mô hình | macro-F1 (nhãn người) | Độ chính xác | F1 tiêu cực / trung tính / tích cực |
|---|---|---|---|
| LLM zero-shot (đối chứng) | **0,751** | 0,809 | 0,879 / 0,520 / 0,853 |
| **PhoBERT (đang dùng)** | 0,677 | 0,758 | 0,838 / 0,366 / 0,827 |
| TF-IDF + Logistic Regression (baseline) | 0,659 | 0,727 | 0,807 / 0,396 / 0,775 |

- PhoBERT hơn baseline nhưng kém LLM zero-shot. Điểm yếu chính là **lớp trung tính** (F1 0,366).
- Thêm dữ liệu UIT-VSFC **không** cải thiện kết quả: macro-F1 giảm từ 0,659 xuống 0,632 (`docs/thi_nghiem_e1_uit_vsfc.md`).

### 6.2. M2 – ABSA (Thái Anh)

Chi tiết ở `docs/ket_qua_m2.md`. PhoBERT `vinai/phobert-base-v2` nhiều đầu ra: 4 đầu hiện diện khía cạnh (ngưỡng chọn trên 15% validation) và 4 đầu cảm xúc 3 lớp. Huấn luyện trên 3.775 dòng nhãn LLM (loại 225 dòng `bo_qua`), đo trên **tập vàng người gán 1.144 dòng**, không trùng `item_id` với dữ liệu huấn luyện.

| Khía cạnh | Số dòng vàng (có mặt) | PhoBERT M2 | Baseline từ khóa |
|---|---:|---:|---:|
| Kỹ thuật | 1.135 (445) | 0,816 | 0,597 |
| Học thuật | 1.140 (294) | 0,787 | 0,323 |
| Chăm sóc khách hàng | 1.142 (56) | 0,724 | 0,566 |
| Giá | 1.141 (161) | 0,849 | 0,525 |
| **Macro-F1** | | **0,794** | 0,503 |

- Vượt mục tiêu 0,65 của đề cương và hơn baseline 0,29 điểm. Lần huấn luyện lại ngày 29/11 (CPU, seed 42) cho 0,794, sát lần của Thái Anh (0,802).
- Khía cạnh chăm sóc khách hàng yếu nhất vì ít mẫu (56 dòng có mặt trong tập vàng, 15 trong validation).
- Số đo là F1 **hiện diện** khía cạnh; chưa có số đo riêng cho đúng sắc thái từng khía cạnh.
- Kết quả đã ghi vào `dw.fact_review_aspect` bằng `score_aspects.py` (chấm theo lô); vòng chạy hằng đêm chấm phần đánh giá mới (`--only-new`).

### 6.3. M3 – Dự báo và E4 (Ngọc Anh)

Chi tiết ở `docs/thi_nghiem_e4.md`. Đánh giá walk-forward trên 116 điểm:

| Sentiment Index | MAE | RMSE | Đúng chiều |
|---|---|---|---|
| C1 không có đặc trưng cảm xúc | 29,27 | 34,95 | 59,5% |
| **C2 có đặc trưng cảm xúc** | **13,65** | 17,79 | 68,1% |
| Baseline trung bình trượt 3 kỳ | 13,84 | **17,70** | **70,7%** |

- Đặc trưng cảm xúc giảm sai số còn khoảng một nửa (C1 → C2), tức đặc trưng cảm xúc **có giá trị** trong dự báo.
- Tuy vậy, M3 **chỉ ngang** baseline trung bình trượt (MAE tốt hơn 0,19, nhưng RMSE và tỷ lệ đúng chiều kém hơn). Báo cáo trung thực theo đề cương mục 8.2.
- Đặc trưng sự kiện chưa thêm được thông tin (C3 trùng C1).

### 6.4. E2 – Điểm sao so với cảm xúc văn bản

Chi tiết ở `docs/ket_qua_e2.md`. So 14 ngày trước và sau 268 cặp sự kiện x nền tảng (192 cặp đủ dữ liệu):

| Chỉ số | Kết quả |
|---|---|
| Cặp có Sentiment Index đổi từ 10 điểm | 146/192 (76%) |
| Cặp có số sao trung bình đổi từ 0,5 sao | 85/192 (44%) |
| Độ trễ phát hiện sau sự kiện | 75 cặp có tín hiệu; trung bình 4,6 ngày, trung vị 3 ngày |
| Lệch pha số sao và nội dung | 7,3% (866/11.865) |

- Cảm xúc văn bản phản ánh sự kiện rõ hơn số sao, nên cảnh báo và dự báo dùng Sentiment Index.
- Kết luận phụ thuộc hai ngưỡng do nhóm chọn (10 điểm, 0,5 sao). Lần chạy trước ra 0 đánh giá có cảm xúc do script đọc nhầm phiên bản `M1_phobert` rỗng; đã sửa.

### 6.5. E3 – Đối chiếu độc lập (Hoàng Anh, tùy chọn)

Chi tiết ở `docs/thi_nghiem_e3.md`.

- **(a) Độ đại diện:** ở 16/18 cặp nền tảng x cửa hàng, số sao trung bình của mẫu thấp hơn số sao công bố (chênh từ -0,04 đến -1,97 sao; lớn nhất ELSA Speak trên App Store). Mẫu gần đây nghiêng về phía phàn nàn, nên kết luận chỉ đúng trên mẫu thu thập được.
- **(b) Google Trends:** 8/9 nền tảng có tương quan Spearman dương có ý nghĩa giữa số đánh giá mới theo tháng và mức quan tâm tìm kiếm (p < 0,01; Khan Academy ρ = 0,88). Duolingo không có ý nghĩa (ρ = 0,12, p = 0,48). Kiểm tra trên sai phân bậc 1 vẫn dương có ý nghĩa ở 6 nền tảng.

---

## 7. Trả lời câu hỏi kinh doanh Q1–Q6

Quy ước:
- **Sentiment Index (SI)** = (tích cực − tiêu cực) / tổng × 100, thang từ −100 đến 100.
- **BHI** theo `docs/kpi_bhi.md`.
- Nhãn cảm xúc là nhãn **M1**, không suy từ số sao.
- Chỉ số nhiều tháng được tính trung bình **có trọng số theo số đánh giá**. Nền tảng có dưới 300 đánh giá trong kỳ được ghi chú "mẫu nhỏ".

### Q1. Nền tảng nào được đánh giá tốt nhất, và xu hướng ra sao?

12 tháng gần nhất đã kết thúc (11/2025 – 10/2026):

| Nền tảng | Nhóm | Số đánh giá | SI | BHI | Sao TB | % tiêu cực |
|---|---|---|---|---|---|---|
| Busuu | Quốc tế | 356 | **48,6** | 78,9 | 4,43 | 17,4 |
| Quizlet | Quốc tế | 858 | 31,5 | 68,3 | 3,89 | 29,5 |
| Duolingo | Quốc tế | 2.267 | 25,9 | 64,5 | 3,73 | 29,7 |
| Memrise | Quốc tế | 180 (mẫu nhỏ) | 22,8 | 65,6 | 3,87 | 26,1 |
| Vuihoc | Trong nước | 1.084 | **8,4** | 56,2 | 3,37 | 41,5 |
| Monkey Junior | Trong nước | 180 (mẫu nhỏ) | −6,1 | 48,7 | 3,06 | 50,0 |
| ELSA Speak | Trong nước | 1.140 | −7,6 | 49,8 | 3,21 | 49,2 |
| Khan Academy | Quốc tế | 328 | −29,3 | 36,0 | 2,48 | 59,1 |
| HOCMAI | Trong nước | 118 (mẫu nhỏ) | **−61,9** | 17,4 | 1,60 | 70,3 |

**Xu hướng SI theo nửa năm** của 3 nền tảng chính cho dự báo:

| Nền tảng | 11/24–04/25 | 05/25–10/25 | 11/25–04/26 | 05/26–10/26 |
|---|---|---|---|---|
| ELSA Speak | −7,0 | −28,8 | −29,2 | **+6,9** |
| Quizlet | 45,7 | 51,7 | 40,6 | **23,0** |
| Vuihoc | 7,0 | −4,4 | 15,5 | 3,1 |

**Trả lời:**
- Nhóm quốc tế được đánh giá tốt hơn rõ rệt. **Busuu** có SI cao nhất, nhưng mẫu chỉ 356 đánh giá. Trong các nền tảng có trên 800 đánh giá, **Quizlet** dẫn đầu (SI 31,5).
- Trong nước, **Vuihoc** tốt nhất (SI 8,4) và **HOCMAI** kém nhất (SI −61,9, mẫu nhỏ).
- **ELSA Speak** đang phục hồi: SI từ khoảng −29 lên +6,9 trong nửa năm gần nhất.
- **Quizlet** đi xuống liên tục: SI từ 51,7 xuống 23,0. Đây là tín hiệu cần theo dõi.

### Q2. Khía cạnh nào gây phản hồi tiêu cực nhiều nhất?

M2 chấm 37.559 đánh giá: 19.759 đánh giá (53%) nhắc ít nhất một khía cạnh, tổng 22.294 lượt nhắc (`dw.fact_review_aspect`, view `dw.v_aspect_month`).

| Khía cạnh | Lượt nhắc (toàn bộ) | Lượt tiêu cực | Tỷ lệ tiêu cực | Tỷ lệ tiêu cực 12 tháng gần nhất |
|---|---:|---:|---:|---:|
| Kỹ thuật | 7.194 | **6.425** | 89,3% | 92,3% |
| Chăm sóc khách hàng | 763 | 722 | **94,6%** | 94,4% |
| Giá | 3.329 | 2.199 | 66,1% | 79,3% |
| Học thuật | 11.008 | 1.770 | 16,1% | 22,4% |

**Trả lời:**
- **Kỹ thuật** gây nhiều phản hồi tiêu cực nhất về số lượng (6.425 lượt, 61% tổng lượt nhắc tiêu cực). Lỗi, treo, đăng nhập gần như chỉ được nhắc khi phàn nàn.
- **Chăm sóc khách hàng** có tỷ lệ tiêu cực cao nhất (94,6%) nhưng ít lượt nhắc: người học chỉ nhắc tới hỗ trợ khi chưa được giải quyết.
- **Giá** xấu đi rõ trong 12 tháng gần nhất (66% lên 79%), khớp với phàn nàn về gói cước và gia hạn tự động.
- **Học thuật** là điểm mạnh chung: được nhắc nhiều nhất và phần lớn là khen.
- Khác ước lượng từ khóa ở đề cương (học thuật 41%, giá 16%): mô hình bắt được khía cạnh trong câu không chứa từ khóa, nên tỷ lệ nhắc tới học thuật và kỹ thuật cao hơn.

### Q3. Mỗi nền tảng mạnh và yếu ở khía cạnh nào so với đối thủ?

Tỷ lệ lượt nhắc tiêu cực theo nền tảng, 12 tháng gần nhất (chỉ ô từ 20 lượt nhắc; trang Khía cạnh vẽ thành bản đồ nhiệt):

| Nền tảng | Kỹ thuật | Học thuật | Giá | CSKH |
|---|---:|---:|---:|---:|
| Busuu | 84,6% | 14,0% | **56,3%** | – |
| Duolingo | 91,4% | 23,0% | 76,6% | 94,0% |
| ELSA Speak | 94,9% | 25,3% | 89,5% | 100% |
| HOCMAI | 94,3% | 24,0% | 64,0% | – |
| Khan Academy | 93,4% | **37,6%** | – | – |
| Monkey Junior | **98,0%** | 19,3% | **92,9%** | 100% |
| Memrise | **71,4%** | 15,2% | – | – |
| Quizlet | 92,7% | **12,3%** | 78,1% | – |
| Vuihoc | 94,9% | 22,7% | 84,3% | 90,1% |

**Trả lời:**
- **Điểm mạnh so với đối thủ:** Quizlet, Busuu, Memrise về học thuật (dưới 16% tiêu cực); Busuu và HOCMAI về giá (dưới 65%); Memrise ít lỗi kỹ thuật nhất (71%).
- **Điểm yếu:** Khan Academy về học thuật (37,6%, cao gấp 3 Quizlet); Monkey Junior và ELSA Speak về giá (trên 89%) và kỹ thuật (trên 94%).
- Nhóm trong nước (ELSA, Vuihoc, Monkey) bị chê về giá nặng hơn nhóm quốc tế, trừ HOCMAI.
- Lưu ý cỡ mẫu: CSKH có ít lượt nhắc (21 đến 101 mỗi nền tảng), chỉ dùng để tham khảo.

### Q4. Cảm xúc thay đổi thế nào sau cập nhật, khuyến mãi, mùa thi?

So sánh SI trong **30 ngày trước và 30 ngày sau** mỗi sự kiện. Chỉ tính sự kiện có ít nhất 20 đánh giá ở mỗi bên.

| Loại sự kiện | Số sự kiện đủ dữ liệu | Thay đổi SI trung bình | Ghi chú |
|---|---|---|---|
| Bản cập nhật | 264 | +0,4 | 64 bản làm SI giảm từ 10 điểm trở lên; 76 bản làm SI tăng từ 10 điểm trở lên |
| Khuyến mãi | 30 | +0,2 | Số đánh giá giảm trung bình 12 bản |
| Mùa thi | 2 | +4,0 | Số đánh giá tăng mạnh (trung bình +139 bản); chỉ có 2 sự kiện nên chưa kết luận được |

5 bản cập nhật có SI giảm mạnh nhất từ 2024 đến nay:

| Nền tảng | Ngày | SI trước → sau | Thay đổi |
|---|---|---|---|
| Vuihoc | 14/06/2024 | 38,4 → −17,8 | −56,2 |
| ELSA Speak | 02/10/2025 | 17,0 → −38,6 | −55,6 |
| Khan Academy | 12/04/2025 | 21,7 → −18,2 | −39,9 |
| Vuihoc | 01/06/2024 | 37,1 → −0,8 | −37,9 |
| Vuihoc | 04/03/2024 | 43,9 → 7,2 | −36,7 |

**Trả lời:**
- Tính trung bình thì bản cập nhật **không** làm thay đổi cảm xúc (+0,4), nhưng ảnh hưởng **rất khác nhau giữa các bản**: khoảng 1/4 số bản làm SI giảm từ 10 điểm trở lên.
- Vì vậy cảnh báo phải theo dõi **từng bản phát hành**, không theo trung bình.
- Cụm 3 bản của Vuihoc giai đoạn 03–06/2024 cho thấy chất lượng phát hành của Vuihoc trong giai đoạn đó có vấn đề.
- Khuyến mãi gần như không làm thay đổi cảm xúc.

⚠️ **Giới hạn:** ngày của bản cập nhật là ngày phiên bản **lần đầu xuất hiện trong đánh giá**, không phải ngày phát hành chính thức. Phép so sánh đã gồm cả các sự kiện cập nhật đang ở trạng thái "cần kiểm tra" (285 trên 286 dòng) (`docs/ra_soat_dim_event.md`).

### Q5. Khi nào cần can thiệp, và kỳ tới xu hướng ra sao?

**Dự báo tháng 12/2026 của M3** (`dw.fact_forecast`, khoảng tin cậy trong ngoặc):

| Nền tảng | SI dự báo | Tỷ lệ tiêu cực dự báo |
|---|---|---|
| ELSA Speak | 27,4 [−10,2; 65,0] | 32% [13%; 50%] |
| Vuihoc | 12,9 [−24,7; 50,5] | 39% [20%; 57%] |

**Can thiệp:** cảnh báo được sinh khi tỷ lệ tiêu cực vượt ngưỡng trung bình 8 kỳ gần nhất cộng 2 độ lệch chuẩn (quy tắc N4), hoặc khi dự báo giảm quá mức cho phép. Mỗi cảnh báo được ghi vào `dw.fact_alert` kèm khuyến nghị và bộ phận phụ trách, rồi gửi email qua n8n. Đến ngày 28/11/2026 quy tắc tỷ lệ tiêu cực hai tuần **chưa có kỳ nào vượt ngưỡng**. Khi bổ sung ba quy tắc theo tháng (G25: khía cạnh tiêu cực, dự báo giảm quá mức, mất tỷ trọng), lần chạy ngày 29/11 sinh **3 cảnh báo mất tỷ trọng** cho tháng 10/2026 (giao Marketing và Kinh doanh) và **1 cảnh báo khía cạnh**: học thuật của Khan Academy có 60,6% lượt nhắc tiêu cực (giao Product Manager). Quy tắc khía cạnh so với lịch sử 3 tháng của chính nền tảng (hoặc mức chung của khía cạnh khi thiếu lịch sử) cộng 10 điểm phần trăm, vì lỗi kỹ thuật vốn chỉ được nhắc khi phàn nàn. Quy tắc dự báo giảm chưa có nền tảng nào vượt ngưỡng 15 điểm.

**Trả lời:**
- Dự báo cho thấy ELSA Speak tiếp tục cải thiện và Vuihoc đi ngang.
- Khoảng tin cậy còn **rất rộng** (khoảng ±37 điểm SI), vì chuỗi dữ liệu tháng ngắn. Dự báo nên dùng để **định hướng**, không dùng để ra quyết định một mình.

⏳ **CẦN BỔ SUNG (Ngọc Anh):**
- Quizlet chưa có dự báo tháng 12, cần giải thích lý do.
- Thêm biểu đồ dự báo kèm giá trị thực tế.

### Q6. Số sao và nội dung bình luận có lệch nhau không?

Tỷ lệ nhãn M1 theo số sao (27.697 đánh giá có số sao; YouTube không có số sao):

| Số sao | Số đánh giá | Tích cực | Trung tính | Tiêu cực |
|---|---|---|---|---|
| 1 | 5.603 | 4,4% | 5,2% | 90,4% |
| 2 | 853 | 5,5% | 12,5% | 81,9% |
| 3 | 1.293 | 15,1% | 25,9% | 59,0% |
| 4 | 2.588 | 52,4% | 25,4% | 22,2% |
| 5 | 17.360 | 86,4% | 7,9% | 5,7% |

Tỷ lệ lệch pha theo nền tảng (từ 4 sao trở lên nhưng nhãn tiêu cực, hoặc từ 2 sao trở xuống nhưng nhãn tích cực):

| Nền tảng | % lệch pha | Sao cao, nội dung tiêu cực | Sao thấp, nội dung tích cực |
|---|---|---|---|
| Duolingo | 8,3 | 291 | 34 |
| Khan Academy | 8,2 | 61 | 24 |
| Monkey Junior | 7,9 | 199 | 77 |
| HOCMAI | 7,3 | 159 | 33 |
| ELSA Speak | 6,7 | 202 | 34 |
| Busuu | 6,0 | 142 | 12 |
| Quizlet | 5,8 | 183 | 20 |
| Vuihoc | 5,7 | 158 | 40 |
| Memrise | 5,5 | 174 | 19 |
| **Toàn bộ** | **6,7** | **1.569** | **293** |

**Trả lời:**
- Có lệch: **6,7%** số đánh giá có số sao trái chiều với nội dung, phần lớn là **sao cao nhưng nội dung phàn nàn** (1.569 so với 293).
- Ở mức 4 sao, 22% nội dung là tiêu cực. Nếu chỉ nhìn số sao trung bình sẽ bỏ sót các phàn nàn này. Đây là lý do BHI kết hợp cả cảm xúc lẫn số sao.
- Monkey Junior có nhiều "sao thấp nhưng nội dung tích cực" nhất (77). M2 xác nhận giả thuyết: Monkey Junior bị chê về giá (92,9%) và kỹ thuật (98,0%) nặng nhất, trong khi học thuật được khen (19,3% tiêu cực).

⚠️ M1 yếu ở lớp trung tính (mục 6.1), nên một phần lệch pha có thể do mô hình gán nhầm. Cần đối chiếu mẫu trong E2.

---

## 8. Khuyến nghị hành động (G15)

Website sinh khuyến nghị tự động từ số liệu thật (`GET /api/v1/insights`, khung "Khuyến nghị hành động" trên trang Tổng quan); mọi con số lấy thẳng từ kho, insight thiếu dữ liệu thì bỏ qua. Sáu khuyến nghị dưới đây theo mẫu "phát hiện, dẫn chứng, ai làm, làm gì" (số liệu tháng 10/2026 và mục 7):

| # | Phát hiện và dẫn chứng | Hành động | Bộ phận |
|---|---|---|---|
| 1 | Khoảng cách lớn giữa các nền tảng: Busuu dẫn đầu SI 60,0 (40 đánh giá), Khan Academy thấp nhất -33,3 (78 đánh giá) | Phân tích đánh giá tiêu cực của Khan Academy; học điểm được khen ở Busuu | Product Manager |
| 2 | Quizlet giảm mạnh nhất: SI 18,8 → 3,4 (-15,3 điểm) trong tháng 10; giảm từ 51,7 xuống 23,0 trong năm | Đối chiếu bảng sự kiện cùng tháng, phản hồi đánh giá 1-2 sao trong 48 giờ | Customer Success |
| 3 | Vuihoc và ELSA: nhiều bản cập nhật làm SI giảm hơn 35 điểm trong 30 ngày (Q4) | Đặt cổng kiểm tra trước phát hành, theo dõi cảnh báo theo phiên bản | Đội kỹ thuật |
| 4 | Lệch pha: 7,3% đánh giá có sao trái với nội dung (E2); Monkey Junior 9,4% trong 3 tháng | Đọc nhóm 5 sao nhưng nội dung tiêu cực, không chỉ theo dõi số sao trung bình | Product Manager |
| 5 | M3 dự báo Vuihoc tiếp tục giảm: SI kỳ tới 5,0 so với 15,2 tháng gần nhất | Chuẩn bị phương án truyền thông, kiểm tra thay đổi sắp phát hành | Ban điều hành |
| 6 | Cảnh báo mất tỷ trọng (G25): 3 nền tảng giảm tỷ trọng đánh giá trong nhóm từ 10 điểm phần trăm so với 3 tháng trước | So sánh với đối thủ cùng nhóm, cân nhắc chiến dịch kích hoạt lại người học | Marketing và Kinh doanh |

Sau khi chấm M2, website thêm khuyến nghị theo khía cạnh: kỹ thuật là khía cạnh có tỷ lệ tiêu cực cao nhất trong nhóm có đủ lượt nhắc (Q2), giao Đội kỹ thuật; và cảnh báo học thuật của Khan Academy (Q3), giao Product Manager.

---

## 9. Kiểm tra khả thi dữ liệu (cập nhật 29/11/2026)

| Nguồn | Đề cương (11/11) | Thực tế trong kho (29/11) | Ghi chú |
|---|---|---|---|
| Google Play | 9 nền tảng | 23.918 | Thu hằng đêm, 100 đánh giá mới nhất mỗi nền tảng |
| App Store (VN) | 9 nền tảng | 3.930 | **HOCMAI trả 0 từ 10/2026**: tra cứu Apple cho thấy ứng dụng không còn trên App Store (đánh giá cuối ngày 03/10/2026) |
| YouTube | 1.509 bình luận | 9.708 | 8 nền tảng; Monkey Junior bị loại có chủ đích (video trẻ em tắt bình luận) |
| Báo chí | 413 bài | 441 bài, 125 bài đã chấm cảm xúc | Tin thưa, nhóm quốc tế gần như không có bài |
| Google Trends | 855 dòng | 855 dòng | Mỗi thương hiệu tự chuẩn hóa 0–100, chỉ so sánh theo thời gian |
| Bảng sự kiện | 347 | 320 | 286 cập nhật, 32 khuyến mãi, 2 mùa thi; 286 dòng cần kiểm tra (285 cập nhật, 1 khuyến mãi) |

---

## 10. Hạn chế

- Đánh giá công khai chỉ phản ánh một phần học viên. Mọi kết luận là kết luận **trên mẫu thu thập được**.
- M1 yếu ở lớp trung tính (F1 0,366) và kém LLM zero-shot.
- M3 mới ngang baseline trung bình trượt; khoảng tin cậy rộng.
- Ngày cập nhật ứng dụng được suy từ đánh giá, chưa đối chiếu với ngày phát hành chính thức.
- Duolingo nhiều đánh giá mỗi ngày nên dữ liệu chỉ phủ vài tuần gần nhất mỗi lần thu.
- Báo chí quá thưa để kết luận về "lệch pha báo chí và người học".

- M2 đo tốt **hiện diện** khía cạnh (macro-F1 0,80) nhưng chưa có số đo riêng cho đúng/sai sắc thái của từng khía cạnh; nhãn huấn luyện do LLM gán.
- Dashboard nhúng bằng guest token cần Superset bật `EMBEDDED_SUPERSET` và vai trò khách `EmbedViewer`; bộ lọc ngôn ngữ và phiên bản có sẵn ở view `dw.v_review_filter` nhưng phải gắn tay vào dashboard.
- Chatbot tầng 2 phụ thuộc dịch vụ Gemini bên ngoài: mất mạng thì tự quay về tầng 1. Câu SQL sinh ra luôn được hiện kèm để người dùng kiểm.
- Website chưa có đổi mật khẩu tự phục vụ và chưa giới hạn số lần đăng nhập sai.

---

## 11. Hướng dẫn sử dụng

**Khởi động:** trong `nhom03-65httt/`, chép `.env.example` thành `.env` và điền mật khẩu, rồi chạy

```bash
docker compose --profile web --profile bi --profile automation up -d --build
```

Website ở http://localhost:3000, API http://localhost:8000/docs, Superset http://localhost:8088, n8n http://localhost:5678.

**Tài khoản:** Admin và Viewer đặt trong `.env` (`AUTH_ADMIN_*`, `AUTH_VIEWER_*`); người dùng mới tự đăng ký ở `/dang-ky` (vai trò Người xem, Admin nâng quyền trong Quản trị → Người dùng).

| Trang | Dùng để |
|---|---|
| Tổng quan | KPI tháng gần nhất, BHI, báo chí, khuyến nghị hành động từ số liệu thật |
| So sánh nền tảng | So 9 nền tảng trên cùng kỳ, ghi cỡ mẫu (Q1) |
| Phân tích khía cạnh | Bản đồ cảm xúc 4 khía cạnh từ M2, thử mô hình trên một câu (Q2, Q3) |
| Xu hướng & dự báo | Chuỗi Sentiment Index, dự báo M3, điểm bất thường (Q4, Q5) |
| Dashboard Superset | 6 dashboard nhúng, không cần đăng nhập Superset |
| Trợ lý AI | Hỏi tiếng Việt; tầng 2 hiện kèm câu SQL chỉ đọc và bảng kết quả |
| Review Explorer | Tìm, lọc đánh giá theo nền tảng, nguồn, cảm xúc, khía cạnh |
| Cảnh báo & khuyến nghị | Cảnh báo kèm hành động, bộ phận; Admin đổi trạng thái xử lý |
| Nền tảng theo dõi | Mỗi người chọn nền tảng, mức độ, loại chỉ số; hộp cảnh báo riêng |
| Quản trị (Admin) | Nút Cập nhật dữ liệu; bật/tắt nguồn; nhật ký ETL và chất lượng; bảng sự kiện; người dùng |

Ảnh chụp màn hình: `docs/th5/hinh/`.
