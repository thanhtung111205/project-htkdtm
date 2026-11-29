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

| Mã | Yêu cầu | Phân hệ | Trạng thái 28/11 |
|---|---|---|---|
| F1 | Thu thập theo lịch: Google Play, App Store, YouTube (API chính thức), báo chí (RSS) | Thu thập | ✅ Chạy hằng đêm qua n8n |
| F2 | Nhập CSV/Excel dự phòng | Thu thập | ⏳ G10 (Tùng) |
| F3 | ETL làm sạch, loại trùng, ẩn danh, ghi nhật ký chất lượng | ETL | ✅ |
| F4 | Kho galaxy schema hỗ trợ OLAP | Kho | ✅ |
| F5 | Cảm xúc 3 lớp (M1), theo khía cạnh (M2), dự báo (M3), phát hiện bất thường | AI | M1 ✅, M3 ✅, bất thường ✅, M2 ⏳ |
| F6 | 6 dashboard Superset nhúng website | BI | ⏳ (Hưng) |
| F7 | Cảnh báo và khuyến nghị tự sinh, email qua n8n | Cảnh báo | ✅ (thiếu quy tắc mất tỷ trọng, G25) |
| F8 | Website đăng nhập, 2 vai trò, nút "Cập nhật dữ liệu" | Website | Một phần (Hoàng Anh) |
| F9 | Chatbot hỏi đáp tiếng Việt trên số liệu kho | Chatbot | Tầng 1 ✅, tầng 2 LLM ⏳ |

**Yêu cầu phi chức năng:** chạy bằng Docker Compose; dữ liệu thô nằm ngoài Git; định danh tác giả được băm; giãn cách tối thiểu 2 giây giữa các lần gọi nguồn (`docs/dao_duc_phap_ly.md`); API chỉ mở trên `127.0.0.1`; chatbot chỉ đọc và truy vấn có tham số.

⏳ **CẦN BỔ SUNG (Tùng, 10/12):** sơ đồ use case cho 2 vai trò.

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

**Số liệu vận hành (28/11/2026):**
- Kho có **30.209 đánh giá**: Google Play 23.807, App Store 3.890, YouTube 2.512. **100% đã có nhãn M1.**
- Ngoài ra có 433 bài báo (`clean.news_article`), trong đó 122 bài đã chấm cảm xúc (`dw.fact_news_sentiment`), và 855 dòng Google Trends (`clean.trends_monthly`).
- `dw.etl_run_log`: 20 vòng từ 25/11 đến 28/11, chạy liên tục mỗi ngày.
- Một vòng đầy đủ mất khoảng 340 giây (YouTube khoảng 207 giây) và dùng khoảng 1.700/10.000 đơn vị hạn mức YouTube mỗi ngày.

---

## 4. Quy trình ETL

Tóm tắt (đề cương mục 6):
- **Extract:** mỗi nguồn một collector, đọc danh sách nền tảng từ `config/platforms.yml`; thêm nền tảng chỉ cần thêm một mục cấu hình.
- **Làm sạch:** loại trùng theo (nguồn, mã đánh giá), bỏ đánh giá rỗng, chuẩn hóa Unicode, đưa thời gian về GMT+7, phát hiện ngôn ngữ, băm định danh tác giả.
- **Load:** nạp dimension trước, fact sau; upsert để chạy lại không sinh trùng.
- **Chất lượng:** `dw.data_quality_log` và `dw.etl_run_log`; báo rõ khi một nguồn trả về 0 bản ghi (ví dụ App Store của HOCMAI, xem mục 9).

⏳ **CẦN BỔ SUNG (Ngọc Anh, 10/12):** bảng quy tắc làm sạch chi tiết và số dòng vào/ra từng bước.

---

## 5. Kho dữ liệu và OLAP

Xem `docs/erd.md` (galaxy schema, grain từng bảng fact) và `docs/olap.md` (roll-up, drill-down, slice, dice, pivot).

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

⏳ **CẦN BỔ SUNG (Thái Anh, 10/12):** F1 theo từng khía cạnh so với baseline luật từ khóa. Bảng `dw.fact_review_aspect` hiện còn trống.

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

Đã có số liệu lệch pha (xem Q6).

⏳ **CẦN BỔ SUNG (Tùng, 10/12):** độ trễ phát hiện quanh các sự kiện đã biết, so sánh số sao trung bình với Sentiment Index.

### 6.5. E3 – Đối chiếu độc lập (Hoàng Anh, tùy chọn)

⏳ **CẦN BỔ SUNG (Hoàng Anh):** phần (a) độ đại diện của mẫu và phần (b) tương quan với Google Trends.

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

⏳ **CHỜ M2 (Thái Anh, 10/12).** Cần `dw.fact_review_aspect` để tính tỷ lệ tiêu cực theo khía cạnh. Ước lượng từ khóa ở đề cương chỉ mang tính tham khảo: học thuật khoảng 41%, giá 16%, kỹ thuật 15%, chăm sóc khách hàng 3% số đánh giá có nhắc tới.

### Q3. Mỗi nền tảng mạnh và yếu ở khía cạnh nào so với đối thủ?

⏳ **CHỜ M2 (Thái Anh, 10/12).** Sẽ trình bày bằng heatmap nền tảng × khía cạnh (dashboard "So sánh nền tảng").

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

**Can thiệp:** cảnh báo được sinh khi tỷ lệ tiêu cực vượt ngưỡng trung bình 8 kỳ gần nhất cộng 2 độ lệch chuẩn (quy tắc N4), hoặc khi dự báo giảm quá mức cho phép. Mỗi cảnh báo được ghi vào `dw.fact_alert` kèm khuyến nghị và bộ phận phụ trách, rồi gửi email qua n8n. Đến ngày 28/11/2026 **chưa có kỳ nào vượt ngưỡng**, nên không có cảnh báo đang mở.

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
- Monkey Junior có nhiều "sao thấp nhưng nội dung tích cực" nhất (77), nhiều khả năng do phụ huynh khen nội dung nhưng chấm thấp vì giá hoặc lỗi. Cần M2 để xác nhận.

⚠️ M1 yếu ở lớp trung tính (mục 6.1), nên một phần lệch pha có thể do mô hình gán nhầm. Cần đối chiếu mẫu trong E2.

---

## 8. Khuyến nghị hành động (G15)

⏳ **CẦN BỔ SUNG (Tùng và Hưng, 10/12):** 6 khuyến nghị theo mẫu "insight, số liệu dẫn chứng, ai làm, làm gì". Ứng viên rút từ mục 7:

1. **Quizlet:** SI giảm từ 51,7 xuống 23,0 trong năm, cần tìm nguyên nhân (chờ M2 tách khía cạnh).
2. **Vuihoc và ELSA:** đặt cổng kiểm tra trước phát hành, vì nhiều bản cập nhật làm SI giảm hơn 35 điểm trong 30 ngày.
3. **Đọc các đánh giá sao cao nhưng nội dung tiêu cực:** 1.569 đánh giá này dễ bị bỏ sót nếu chỉ theo dõi số sao.
4. **HOCMAI:** SI −61,9 và ứng dụng iOS đã ngừng phát hành (mục 9), cần đánh giá lại kênh di động.
5. ⏳ Khuyến nghị theo khía cạnh (chờ M2).
6. ⏳ Khuyến nghị theo cảnh báo mất tỷ trọng (chờ G25).

---

## 9. Kiểm tra khả thi dữ liệu (cập nhật 28/11/2026)

| Nguồn | Đề cương (11/11) | Thực tế trong kho (28/11) | Ghi chú |
|---|---|---|---|
| Google Play | 9 nền tảng | 23.807 | Thu hằng đêm, 100 đánh giá mới nhất mỗi nền tảng |
| App Store (VN) | 9 nền tảng | 3.890 | **HOCMAI trả 0 từ 10/2026**: tra cứu Apple cho thấy ứng dụng không còn trên App Store (đánh giá cuối ngày 03/10/2026) |
| YouTube | 1.509 bình luận | 2.512 | 8 nền tảng; Monkey Junior bị loại có chủ đích (video trẻ em tắt bình luận) |
| Báo chí | 413 bài | 433 bài, 122 bài đã chấm cảm xúc | Tin thưa, nhóm quốc tế gần như không có bài |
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

⏳ **CẦN BỔ SUNG (cả nhóm):** hạn chế của M2, dashboard và website.

---

## 11. Hướng dẫn sử dụng

⏳ **CẦN BỔ SUNG (Hoàng Anh, 10/12):** khởi động bằng Docker Compose, đăng nhập 2 vai trò, các trang chính, nút "Cập nhật dữ liệu", trợ lý AI. Kèm ảnh chụp màn hình (Hưng).
