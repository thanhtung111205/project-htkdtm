# Báo cáo kỹ thuật EduVision BI (Nhóm 03 – 65HTTT)

> **Trạng thái:** bản khung ngày 28/11/2026, dùng cho buổi báo cáo tiến độ 30/11; bản cuối nộp 15/12.
> Số liệu trong báo cáo lấy trực tiếp từ kho `dw` ngày 28/11/2026, sau vòng ETL lúc 07:47. Khi chạy lại, các con số sẽ thay đổi theo dữ liệu mới.
> Mục ghi **⏳ CẦN BỔ SUNG** là phần còn thiếu, có ghi người phụ trách và hạn.

| Mục | Người viết | Trạng thái |
|---|---|---|
| 1. Bài toán và đặc tả yêu cầu | Tùng | Xong (cập nhật 01/12) |
| 2. Kiến trúc tổng thể | Tùng | Xong |
| 3. Luồng dữ liệu và tự động hóa | Tùng | Xong |
| 4. ETL | Ngọc Anh (chi tiết), Tùng (tóm tắt) | Khung |
| 5. Kho dữ liệu và OLAP | Ngọc Anh | Có ở `erd.md`, `olap.md` |
| 6. Mô hình AI và thí nghiệm | Tùng (M1, E1), Thái Anh (M2), Ngọc Anh (M3, E4), Hoàng Anh (E3) | Một phần |
| 7. Trả lời Q1–Q6 | Tùng | Q1–Q6 có số; Q2, Q3 lấy từ SQL M2 (xem ghi chú phạm vi dữ liệu ở mục 6.2) |
| 8. Khuyến nghị hành động | Tùng và Hưng (G15) | Khung |
| 9. Kiểm tra khả thi dữ liệu | Tùng | Xong |
| 10. Hạn chế | Cả nhóm | Phần Tùng xong; M2 đã chạy trên kho khôi phục (xem giới hạn ở mục 6.2); chờ dashboard, website |
| 11. Hướng dẫn sử dụng | Hoàng Anh | ⏳ |
| 12. Chỉ tiêu định lượng | Tùng | Đo ngày 01/12; cập nhật D2 ngày 03/12 trên kho khôi phục; chờ D4, D8 |

---

## 1. Bài toán BI và đặc tả yêu cầu

**Bài toán.** Phản hồi của học viên về các nền tảng E-learning nằm rải rác trên kho ứng dụng, YouTube và báo chí, chủ yếu ở dạng văn bản tự do. EduVision BI thu thập tự động các phản hồi công khai của 9 nền tảng (4 trong nước, 5 quốc tế), chấm cảm xúc bằng AI, tổng hợp vào kho dữ liệu và trả lời 6 câu hỏi kinh doanh Q1–Q6 cho nhà quản lý nền tảng.

**Người dùng.** Quản trị (Admin) và Người xem (Analyst/Viewer).

**Yêu cầu chức năng chính** (đối chiếu đề cương mục 1 và 11):

| Mã | Yêu cầu | Phân hệ | Trạng thái 01/12/2026 |
|---|---|---|---|
| F1 | Thu thập theo lịch: Google Play, App Store, YouTube (API chính thức), báo chí (RSS) | Thu thập | ✅ Chạy hằng đêm qua n8n; thêm Google Trends, Wikipedia, thông tin ứng dụng (7 nguồn) |
| F2 | Nhập CSV/Excel dự phòng | Thu thập | ✅ `src/etl/import_manual.py`, xem `docs/nhap_du_lieu_du_phong.md` |
| F3 | ETL làm sạch, loại trùng, ẩn danh, ghi nhật ký chất lượng | ETL | ✅ |
| F4 | Kho galaxy schema hỗ trợ OLAP | Kho | ✅ |
| F5 | Cảm xúc 3 lớp (M1), theo khía cạnh (M2), dự báo (M3), phát hiện bất thường | AI | M1 ✅ (42.425 đánh giá đã chấm), M3 ✅, bất thường ✅; M2 ✅ trên 34.108 đánh giá hiện có trong kho khôi phục (Thái Anh, 03/12; xem giới hạn dữ liệu ở mục 6.2) |
| F6 | 6 dashboard Superset nhúng website | BI | 6/6 nhúng bằng guest token, 5/6 có biểu đồ (32 biểu đồ, đều xem được bằng tài khoản khách); ⏳ dashboard 3 Khía cạnh (Hưng, 04/12) |
| F7 | Cảnh báo và khuyến nghị tự sinh, email qua n8n | Cảnh báo | ✅ Cảnh báo N4 và khuyến nghị theo cảnh báo; ⏳ bảng khuyến nghị tự sinh từ M2, M3 (Hưng, 05/12) |
| F8 | Website đăng nhập, 2 vai trò, nút "Cập nhật dữ liệu" | Website | ✅ Đăng nhập JWT, 2 vai trò, nút cập nhật, theo dõi nền tảng; ⏳ đăng ký, quản lý nguồn và sự kiện (Hoàng Anh, 05/12) |
| F9 | Chatbot hỏi đáp tiếng Việt trên số liệu kho | Chatbot | ✅ Tầng 2 LLM gọi công cụ (Gemini, Groq, OpenRouter gói miễn phí), lùi về tầng 1 khi lỗi; ⏳ chấm bộ 10 câu (05/12) |

**Yêu cầu phi chức năng:** chạy bằng Docker Compose; dữ liệu thô nằm ngoài Git; định danh tác giả được băm; giãn cách tối thiểu 2 giây giữa các lần gọi nguồn (`docs/dao_duc_phap_ly.md`); API chỉ mở trên `127.0.0.1`; chatbot chỉ đọc và truy vấn có tham số.

**Sơ đồ use case.** Hai vai trò đăng nhập cùng một website. Admin có thêm các chức năng quản trị. Hệ thống tự động (n8n và vòng chạy đêm) là tác nhân thứ ba, không cần người thao tác.

```mermaid
flowchart LR
    V([Người xem<br/>Viewer])
    A([Quản trị<br/>Admin])
    S([Hệ thống tự động<br/>n8n, vòng chạy đêm])

    subgraph Web["Website EduVision BI"]
        U1[Xem tổng quan KPI, BHI]
        U2[So sánh nền tảng, xem khía cạnh, xu hướng]
        U3[Xem 6 dashboard Superset nhúng]
        U4[Tìm và lọc đánh giá gốc]
        U5[Hỏi trợ lý AI]
        U6[Xem cảnh báo, theo dõi nền tảng]
        U7[Đổi trạng thái cảnh báo]
        U8[Bấm Cập nhật dữ liệu]
        U9[Quản lý người dùng, nguồn, sự kiện]
        U10[Xem nhật ký ETL, chất lượng dữ liệu]
    end

    subgraph Auto["Tự động"]
        S1[Thu thập 7 nguồn theo lịch]
        S2[ETL raw, clean, dw]
        S3[Chấm M1, M2; dự báo M3]
        S4[Phát hiện bất thường, sinh cảnh báo]
        S5[Gửi email cảnh báo]
    end

    V --- U1 & U2 & U3 & U4 & U5 & U6
    A --- U1 & U2 & U3 & U4 & U5 & U6
    A --- U7 & U8 & U9 & U10
    S --- S1 & S2 & S3 & S4 & S5
    U8 -. kích hoạt .-> S1
```

Viewer bị chặn ở trang Quản trị: API trả 403, giao diện chuyển sang trang "Không có quyền". Mọi trang phân tích đọc cùng kho `dw` qua API. Superset nhúng bằng guest token chỉ xem, nên người dùng không phải đăng nhập Superset.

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
- **Làm sạch nâng cao** (`src/etl/transform/text_quality.py`, chạy trong bước clean): bỏ thẻ HTML; rút ký tự lặp; bản chuẩn hóa cho mô hình (`text_norm`: viết tắt và teencode thành từ đầy đủ, ví dụ "ko" thành "không"; emoji thành từ cảm xúc); tách câu cho ABSA; phát hiện trùng gần giống bằng simhash (từ 6 từ trở lên, khoảng cách Hamming tối đa 3). Đánh giá kém chất lượng được **gắn cờ chứ không xóa**, để số liệu đối chiếu không đổi. Kết quả ngày 01/12/2026 trên 42.425 đánh giá: `ok` 86,6%, `qua_ngan` 11,9%, `chi_emoji` 1,5%, `ky_tu_lap` 0,1%; 98 đánh giá gần trùng.
- **Load:** nạp dimension trước, fact sau; upsert để chạy lại không sinh trùng.
- **Chất lượng:** `dw.data_quality_log` và `dw.etl_run_log`; báo rõ khi một nguồn trả về 0 bản ghi (ví dụ App Store của HOCMAI, xem mục 9).

### 4.1. Bảng quy tắc làm sạch

Số liệu đo trên kho cục bộ ngày 04/12/2026 (`dw.fact_review` có 30.209 đánh giá). Mỗi quy tắc nằm ở mã nguồn ghi trong cột "Nơi thực hiện".

| # | Quy tắc | Nơi thực hiện | Kết quả trên kho |
|---|---|---|---|
| 1 | Bỏ dòng thiếu khóa `(source, review_id)` | `load_raw.py` | 0 dòng thiếu khóa trong `raw.review_raw` |
| 2 | Loại trùng theo `(source, review_id)`: giữ dòng đầu trong tệp, dòng đã có trong kho thì bỏ qua (nạp lại không sinh dòng mới) | `load_raw.py` | 30.214 khóa khác nhau trên 30.214 dòng thô: 0 dòng thừa |
| 3 | Bỏ thẻ HTML, chuẩn hóa Unicode NFC, bỏ ký tự vô hình, gộp khoảng trắng, che email và số điện thoại | `cleaning.clean_text` | 5 đánh giá không còn nội dung bị loại (đúng bằng 5 dòng thô không có văn bản) |
| 4 | Số sao chỉ nhận 1 đến 5, ngoài miền hoặc rỗng thành rỗng | `cleaning.parse_rating` | 27.697 đánh giá có sao; 2.512 không có sao (đúng bằng số bình luận YouTube) |
| 5 | Đọc thời điểm ISO 8601 (thiếu múi giờ coi là UTC), đổi sang GMT+7 và `time_key` dạng yyyymmdd | `cleaning.parse_timestamp` (`load_raw.py`), `load_dw.py` | Ngày đăng từ 23/10/2011 đến 27/11/2026 |
| 6 | Gán ngôn ngữ `lang_guess`: `vi` nếu có từ 2 ký tự tiếng Việt có dấu, còn lại `other`; `load_clean` chuyển sang `clean` | collector (`google_play_collector.py`, `app_store_collector.py`), `load_clean.py` | 20.656 tiếng Việt (68,4%), 9.553 khác (31,6%) |
| 7 | Băm nội dung (`text_hash`) để đếm trùng nội dung; **không xóa** | `cleaning.text_hash`, `check_quality.py` | 6.692 dòng thừa trùng nội dung trong cùng nền tảng (22,2%) |
| 8 | Băm định danh tác giả (SHA-256, 12 ký tự đầu), không lưu tên thật | collector | `raw.review_raw.author_hash`; không có cột tên tác giả trong `clean` và `dw` |
| 9 | Làm sạch nâng cao: gắn cờ chất lượng, không xóa dòng | `text_quality.py`, `load_clean.enrich_quality` | Xem bảng dưới |

**Cờ chất lượng và trùng gần giống (quy tắc 9).** Bước này chưa chạy trên kho cục bộ (cột `quality_flag` rỗng ở cả 30.209 dòng), nên số dưới đây được tính bằng chính hàm `enrich_quality` của repo trong **một giao dịch rồi hoàn tác**, không ghi vào kho:

| Cờ | Số đánh giá | Tỷ lệ |
|---|---|---|
| `ok` | 25.491 | 84,38% |
| `qua_ngan` (dưới 2 từ có nghĩa) | 4.380 | 14,50% |
| `chi_emoji` | 313 | 1,04% |
| `ky_tu_lap` | 25 | 0,08% |
| Tổng | 30.209 | 100% |

Có 43 đánh giá gần trùng (simhash, khoảng cách Hamming từ 3 trở xuống, từ 6 từ trở lên). Tổng bốn cờ bằng `count(*)` của `clean.review_text`.

> Số "42.425 đánh giá" ở đoạn tóm tắt phía trên là kết quả đo ngày 01/12/2026 trên một bản dữ liệu khác, không tái tạo được từ kho cục bộ hiện có 30.209 đánh giá. Số trong bảng này mới là số tái tạo được từ mã trong repo.

### 4.2. Số dòng vào và ra từng bước

Kho đầy đủ (đo bằng các câu SQL ghi bên dưới):

| Bước | Dòng vào | Dòng ra | Bị loại | Lý do bị loại |
|---|---|---|---|---|
| Thu thập → `raw.review_raw` | các tệp CSV thu thập | 30.214 | | |
| `raw` → `clean.review_text` | 30.214 | 30.209 | 5 | Không còn nội dung sau khi làm sạch |
| `clean` → `dw.fact_review` | 30.209 | 30.209 | 0 | Mọi dòng có ngày đăng, nền tảng và nguồn hợp lệ |

Theo nguồn:

| Nguồn | `raw` | `clean` | `dw.fact_review` |
|---|---|---|---|
| google_play | 23.810 | 23.807 | 23.807 |
| app_store_vn | 3.891 | 3.890 | 3.890 |
| youtube | 2.513 | 2.512 | 2.512 |
| Cộng | 30.214 | 30.209 | 30.209 |

```sql
SELECT count(*) FROM raw.review_raw;                                                       -- 30.214
SELECT count(*) FROM (SELECT 1 FROM raw.review_raw GROUP BY source, review_id) d;           -- 30.214 khóa khác nhau
SELECT count(*) FROM raw.review_raw WHERE text IS NULL OR btrim(text) = '';                 -- 5 dòng thô không có văn bản
SELECT count(*) FROM clean.review_text;                                                    -- 30.209
SELECT count(*) FROM clean.review_text c LEFT JOIN dw.fact_review f USING (review_key)
 WHERE f.review_key IS NULL;                                                               -- 0 dòng clean không vào fact
SELECT count(*) FROM dw.fact_review;                                                       -- 30.209
```

**Nhật ký các vòng tự động** (`dw.etl_run_log`, các vòng từ 25/11 đến 28/11/2026, chỉ tính vòng `success`; vòng `dry_run` không ghi). Đây là các vòng nạp tăng dần nên số dòng khác với bảng kho đầy đủ ở trên:

| Bước | Số vòng | Dòng đọc | Dòng nạp | Dòng bỏ |
|---|---|---|---|---|
| collect | 12 | 97 | | 0 |
| raw | 12 | 27.006 | 1.576 | |
| clean | 12 | | 1.576 | 60 |
| dw | 12 | 349.555 | 1.576 | |
| platform_period | 6 | 176.930 | 4.966 | |
| score | 8 | 30.209 | 30.209 | 0 |

```sql
SELECT step, count(*) AS so_vong, sum(rows_read) AS doc, sum(rows_inserted) AS nap, sum(rows_dropped) AS bo
FROM dw.etl_run_log WHERE status = 'success' AND step IN ('collect','raw','clean','dw','platform_period','score')
GROUP BY step ORDER BY min(started_at);
```

Cột "Dòng bỏ" của bước `clean` (60) là số cộng dồn qua 12 vòng; mỗi vòng đọc lại cùng cửa sổ thời gian nên một dòng rỗng bị đếm lại ở các vòng sau. Số dòng bị loại thật trong kho là 5.

---

## 5. Kho dữ liệu và OLAP

Xem `docs/erd.md` (galaxy schema, grain từng bảng fact) và `docs/olap.md` (roll-up, drill-down, slice, dice, pivot).

Kho hiện có **8 bảng fact và 8 dimension** trong schema `dw` (thêm `fact_review_sentiment`, `fact_recommendation` và `dim_hour` so với `docs/erd.md`). Sơ đồ dưới vẽ từ khóa ngoại thật của kho và số dòng đếm ngày 04/12/2026:

![Sơ đồ galaxy schema](images/galaxy_schema.svg)

Dùng chung dimension giữa các fact là điểm tạo nên galaxy schema: `dim_platform` và `dim_time` được nhiều bảng fact cùng dùng, `dim_model` dùng cho nhãn M1, M2 và dự báo M3, `dim_aspect` cho khía cạnh M2 và cảnh báo. Ba bảng fact hiện **0 dòng**: `fact_review_aspect` (chờ mô hình M2 nạp), `fact_alert` (chưa kỳ nào vượt ngưỡng) và `fact_recommendation` (bảng mới của migration 0010, chờ bộ sinh khuyến nghị); `dim_app_version` cũng 0 dòng (xem `docs/olap.md`).

Dựng lại hình sau khi kho đổi: `python src/bi/report/build_report_figures.py` (chỉ đọc kho, ghi `docs/images/*.svg`).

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

M2 PhoBERT đạt **macro-F1 0,8022** về nhận diện hiện diện khía cạnh trên tập vàng người gán; baseline luật từ khóa đạt **0,5027** trên cùng mẫu. Các dòng có bất đồng về hiện diện được loại riêng theo từng khía cạnh. Đây là F1 hiện diện, không đo độ đúng của sắc thái cảm xúc theo khía cạnh.

| Khía cạnh | N tập vàng | M2 PhoBERT | Baseline từ khóa |
|---|---:|---:|---:|
| Technical (Kỹ thuật) | 1.135 | **0,8277** | 0,5968 |
| Academic (Học thuật) | 1.140 | **0,7704** | 0,3229 |
| Customer Service (CSKH) | 1.142 | **0,7520** | 0,5657 |
| Pricing (Giá) | 1.141 | **0,8588** | 0,5254 |
| **Macro (4 khía cạnh)** | — | **0,8022** | 0,5027 |

Nguồn: `data/ml/m2_phobert_human_gold.json` (`human_gold_presence`), đánh giá trên 1.144 đánh giá có nhãn người đồng thuận. M2 vượt baseline ở cả bốn khía cạnh.

Độ đúng phân loại cảm xúc so với nhãn người (khác với F1 nhận diện hiện diện khía cạnh ở trên):

| Khía cạnh | Độ đúng cảm xúc | Lỗi đáng chú ý |
|---|---:|---|
| Học thuật | 86% | — |
| Giá | 90% | — |
| Kỹ thuật | 91% | Sai 27/35 câu mà nhãn người là không tiêu cực |
| CSKH | 83% | Gán tiêu cực cho cả 8/8 câu mà nhãn người là không tiêu cực |

Kết quả đối chiếu cho thấy M2 chưa phân biệt được sắc thái cảm xúc CSKH; vì vậy không dùng đầu ra CSKH để kết luận khía cạnh hoặc nền tảng nào tiêu cực nhất.

Trên kho khôi phục hiện đang chạy, SQL ngày 03/12/2026 đếm **34.108 dòng** đánh giá có văn bản đã chấm; M2 sinh **20.111** lượt khía cạnh trên **17.725** đánh giá (**51,97%** độ phủ). Kiểm tra SQL ghi nhận **0** khóa đánh giá mồ côi và **0** dòng nhãn/điểm sai miền. Kho đầy đủ có **43.119 dòng**; các số liệu Q2–Q3 dưới đây hiện chỉ phản ánh 34.108 dòng trên kho khôi phục và sẽ được cập nhật sau khi chạy lại trên kho đầy đủ.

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

Chi tiết: `docs/thi_nghiem_e2.md`. Chạy ngày 01/12/2026 trên 270 cặp sự kiện × nền tảng. Phân tích chính trên 99 cặp có ít nhất 20 đánh giá có nhãn M1 ở mỗi phía, cửa sổ 14 ngày trước và sau.

| Chỉ số | Số sao trung bình | Sentiment Index |
|---|---|---|
| Số cặp có tín hiệu biến động | 45 | **79** |
| Độ trễ phát hiện trung bình | 5,4 ngày | **4,0 ngày** |
| Khi cả hai cùng báo (43 cặp) | sớm hơn ở 2 cặp | sớm hơn ở 12 cặp, bằng nhau ở 29 cặp |

- **SI nhạy hơn và sớm hơn số sao.** Kết luận giữ nguyên khi siết ngưỡng SI từ 10 lên 25 điểm cho tương đương ngưỡng 0,5 sao: SI vẫn báo ở 68 cặp, số sao ở 45 cặp.
- **Hai chỉ số cùng chiều nhưng không thay nhau được.** Tương quan giữa mức đổi của hai chỉ số là 0,65.
- **Lệch pha trong cửa sổ sự kiện là 7,40%**, cùng mức với Q6.
- **Hàm ý:** nên dùng cảm xúc văn bản (M1) để cảnh báo sớm, không chỉ dựa vào số sao.
- **Giới hạn:** so sánh trước và sau, không phải nhân quả. Chỉ có 2 cặp cập nhật ứng dụng, và ngày rollout chưa xác minh.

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

Trên kho khôi phục, đầu ra M2 ghi nhận các tỷ lệ tiêu cực: Customer Service **97,38% (705/724)**, Technical **94,32% (5.942/6.300)**, Pricing **75,69% (2.263/2.990)** và Academic **17,27% (1.744/10.097)**. Đây là nhãn dự đoán của M2. Do đối chiếu nhãn người cho thấy mô hình gán tiêu cực cả 8/8 câu CSKH không tiêu cực, chưa thể kết luận khía cạnh nào gây nhiều phản hồi tiêu cực nhất; hiện tại mô hình không phân biệt được sắc thái CSKH. Các tỷ lệ này cũng không chứng minh quan hệ nhân quả.

### Q3. Mỗi nền tảng mạnh và yếu ở khía cạnh nào so với đối thủ?

Bảng dưới đây là đầu ra M2 về tỷ lệ dự đoán tiêu cực theo nền tảng × khía cạnh (số trong ngoặc là lượt nhắc; SQL ở Phụ lục A). Màu: 🟩 dưới 20%; 🟨 20–39,99%; 🟧 40–59,99%; 🟥 từ 60% trở lên. M2 gán tiêu cực cả 8/8 câu CSKH không tiêu cực trong tập đối chiếu nhãn người, nên các ô CSKH chỉ phản ánh dự đoán hiện tại và không dùng để kết luận CSKH tiêu cực nhất hay nền tảng nào yếu nhất về CSKH.

| Nền tảng | Academic | Customer Service | Pricing | Technical |
|---|---:|---:|---:|---:|
| Busuu | 🟩 7,91% (834) | 🟥 100,00% (27) | 🟧 59,52% (336) | 🟥 89,30% (243) |
| DUOLINGO | 🟩 16,96% (3.201) | 🟥 97,01% (67) | 🟥 79,03% (434) | 🟥 95,40% (1.304) |
| ELSA Speak | 🟨 23,83% (873) | 🟥 98,39% (124) | 🟥 88,03% (635) | 🟥 96,43% (1.036) |
| HOCMAI | 🟩 19,91% (683) | 🟥 96,77% (62) | 🟧 56,97% (251) | 🟥 92,40% (961) |
| Khan Academy | 🟨 31,52% (441) | 🟥 100,00% (9) | 🟨 36,36% (44) | 🟥 94,84% (252) |
| MONKEY | 🟩 16,29% (847) | 🟥 100,00% (87) | 🟥 90,21% (327) | 🟥 95,77% (710) |
| Memrise | 🟩 10,45% (1.139) | 🟥 100,00% (20) | 🟥 60,37% (217) | 🟥 89,02% (337) |
| Quizlet | 🟩 12,97% (1.010) | 🟥 97,78% (45) | 🟥 77,11% (463) | 🟥 90,98% (521) |
| VUIHOC | 🟨 24,70% (1.069) | 🟥 95,76% (283) | 🟥 77,39% (283) | 🟥 96,26% (936) |

Ngoài CSKH, Academic có tỷ lệ dự đoán tiêu cực thấp nhất ở cả 9 nền tảng (**7,91–31,52%**) và Technical cao nhất. Mô hình hiện chưa phân biệt được sắc thái CSKH; lượt nhắc CSKH theo nền tảng chỉ từ **9 đến 283**, nên cỡ mẫu nhỏ càng hạn chế việc diễn giải. Đây là đầu ra M2 trên kho khôi phục, không phải đánh giá chất lượng tổng thể của ứng dụng; số liệu sẽ được cập nhật sau khi chạy lại kho đầy đủ.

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

**Vì sao Quizlet chưa có dự báo tháng 12/2026.** Hai câu SQL sau cho thấy nguyên nhân nằm ở chuỗi dữ liệu, không phải lỗi mô hình:

```sql
-- 1) Dự báo "tương lai" (chưa có giá trị thực) của từng nền tảng: Quizlet chỉ có tháng 11, ELSA Speak và VUIHOC có tháng 12
SELECT p.platform_name, max(t.full_date) AS thang_du_bao_cuoi
FROM dw.fact_forecast f JOIN dw.dim_platform p USING (platform_key) JOIN dw.dim_time t USING (time_key)
WHERE f.actual_value IS NULL GROUP BY 1 ORDER BY 1;
-- 2) Số đánh giá các tháng gần đây của Quizlet
SELECT t.full_date, f.new_review_count FROM dw.fact_platform_period f
JOIN dw.dim_platform p USING (platform_key) JOIN dw.dim_time t USING (time_key)
WHERE p.platform_name = 'Quizlet' AND t.full_date >= '2026-08-01' ORDER BY 1;
```

- M3 chỉ dùng tháng có **từ 30 đánh giá** (`MIN_REVIEWS = 30`) và dự báo cho tháng **liền sau tháng cuối của chuỗi**.
- Quizlet: tháng 8, 9, 10/2026 có 65, 80, 54 đánh giá; **tháng 11/2026 có đúng 30** (bằng ngưỡng). Dòng dự báo chưa có giá trị thực duy nhất của Quizlet là **tháng 11/2026**. Từ đó suy ra: lúc sinh dự báo, chuỗi của Quizlet còn dừng ở tháng 10 vì tháng 11 chưa đủ 30 đánh giá (đây là suy luận từ dữ liệu, bảng `fact_forecast` không có cột thời điểm ghi). ELSA Speak (66 đánh giá tháng 11) và VUIHOC (62) đã đủ nên dự báo của họ rơi vào tháng 12.
- Hiện tháng 11 của Quizlet đã đủ ngưỡng nhưng dòng dự báo tháng 11 vẫn chưa có giá trị thực vì dự báo chưa được ghi lại sau đó. Chuỗi Quizlet có 27 tháng đủ điều kiện (cần tối thiểu 24), nên khi dự báo được ghi lại M3 sẽ sinh dự báo tháng 12 cho Quizlet.
- Các nền tảng khác không có dự báo tháng 12 vì lý do khác: **DUOLINGO** (2 tháng đủ điều kiện) và **Khan Academy** (12 tháng) có chuỗi ngắn hơn 24 tháng nên không được dự báo; **Busuu** (tháng cuối đủ điều kiện 10/2026), **MONKEY** (06/2026) và **HOCMAI** (07/2022) có dữ liệu dừng sớm nên dòng dự báo của họ rơi vào tháng ngay sau tháng dữ liệu cuối (11/2026, 07/2026, 08/2022). **Memrise** có dòng dự báo cuối là 11/2024 trong khi chuỗi đủ điều kiện hiện kéo dài đến 11/2025, nghĩa là dự báo của Memrise cũng chưa được ghi lại sau khi có thêm dữ liệu.

**Biểu đồ dự báo và giá trị thực** (Sentiment Index, `dw.fact_forecast`):

![Dự báo M3 và giá trị thực](images/m3_forecast_vs_actual.svg)

| Nền tảng | Tháng dự báo | SI dự báo [khoảng tin cậy 95%] | Tỷ lệ tiêu cực dự báo |
|---|---|---|---|
| ELSA Speak | 12/2026 | 27,4 [−10,2; 65,0] | 31,7% [13,2%; 50,3%] |
| VUIHOC | 12/2026 | 12,9 [−24,7; 50,5] | 38,9% [20,3%; 57,4%] |
| Quizlet | 11/2026 | 15,3 [−22,2; 52,9] | 36,7% [18,1%; 55,2%] |

Đọc biểu đồ: đường liền (giá trị thực) phần lớn nằm trong vùng khoảng tin cậy nhưng bám đường dự báo không sát, phù hợp với kết luận ở mục 6.3 rằng M3 chỉ ngang baseline. Dựng lại hình: `python src/bi/report/build_report_figures.py`.

### Q6. Số sao và nội dung bình luận có lệch nhau không?

**Tính lại số sơ bộ của đề cương (G27).** Đề cương (11/11) dùng dữ liệu kho ứng dụng ban đầu và đếm từ khóa. Dưới đây là số tính lại ngày 01/12/2026 trên kho đã mở rộng, dùng nhãn M1:

| Số liệu | Đề cương (11/11) | Tính lại, mọi ngôn ngữ (28.103 đánh giá có số sao) | Tính lại, chỉ tiếng Việt |
|---|---|---|---|
| Tỷ lệ đánh giá 5 sao | 57% | 62,7% | 54,4% |
| Tỷ lệ đánh giá 1 sao | 26% | 20,2% | 25,9% |
| Đánh giá 1 đến 2 sao nhưng nội dung tích cực | 12% (theo từ khóa tích cực) | 4,5% (296 trên 6.531, theo nhãn M1) | 2,7% |
| Lệch pha hai chiều (1 đến 2 sao tích cực, hoặc 4 đến 5 sao tiêu cực) | chưa đo | 6,8% (1.901 trên 28.103) | |

- **Phân bố sao trên tập tiếng Việt khớp khá sát số sơ bộ** (54% so với 57%, 26% so với 26%). Toàn bộ dữ liệu có nhiều 5 sao hơn vì nhóm đánh giá không phải tiếng Việt chủ yếu là câu rất ngắn và chấm cao: 80,6% là 5 sao, dài trung bình 17,8 ký tự (nhóm tiếng Việt: 54,4% là 5 sao, dài 60,3 ký tự).
- **Con số 12% của đề cương là ước lượng quá cao.** Đề cương đếm đánh giá thấp sao có chứa từ tích cực, nên bắt nhầm các câu kiểu "app tốt nhưng lỗi quá nhiều". Khi phân loại cả câu bằng M1, chỉ 4,5% đánh giá 1 đến 2 sao thực sự mang nội dung tích cực. Chiều lệch pha phổ biến hơn là ngược lại: **5,7% đánh giá 5 sao có nội dung tiêu cực** (bảng dưới).
- YouTube không có số sao nên không nằm trong các tỷ lệ này.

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

1. **Quizlet:** SI giảm từ 51,7 xuống 23,0 trong năm; M2 ghi nhận tỷ lệ tiêu cực 97,78% ở Customer Service (45 lượt), 90,98% ở Technical (521) và 77,11% ở Pricing (463). Cần rà soát nội dung các nhóm này.
2. **Vuihoc và ELSA:** đặt cổng kiểm tra trước phát hành, vì nhiều bản cập nhật làm SI giảm hơn 35 điểm trong 30 ngày.
3. **Đọc các đánh giá sao cao nhưng nội dung tiêu cực:** 1.569 đánh giá này dễ bị bỏ sót nếu chỉ theo dõi số sao.
4. **HOCMAI:** SI −61,9 và ứng dụng iOS đã ngừng phát hành (mục 9), cần đánh giá lại kênh di động.
5. ⏳ Tùng và Hưng hoàn thiện khuyến nghị theo khía cạnh dựa trên kết quả M2 ở mục 7.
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

### 9.1. Cơ cấu ngôn ngữ (đề cương mục 14, G26)

Đo ngày 01/12/2026 trên 42.425 đánh giá trong `dw.fact_review`. Ngôn ngữ do bước làm sạch đoán (`clean.review_text.lang_guess`): một đánh giá được xếp `vi` khi có từ 2 ký tự có dấu tiếng Việt trở lên. Nhóm "khác" gồm tiếng Anh, đánh giá quá ngắn hoặc chỉ có biểu tượng cảm xúc.

| Nền tảng | Nhóm | Số đánh giá | Tiếng Việt | Khác |
|---|---|---|---|---|
| HOCMAI | Trong nước | 3.135 | 81,8% | 18,2% |
| VUIHOC | Trong nước | 3.887 | 77,4% | 22,6% |
| ELSA Speak | Trong nước | 4.918 | 70,3% | 29,7% |
| MONKEY | Trong nước | 3.508 | 69,7% | 30,3% |
| Quizlet | Quốc tế | 4.524 | 59,9% | 40,1% |
| Memrise | Quốc tế | 4.492 | 54,3% | 45,7% |
| DUOLINGO | Quốc tế | 11.535 | 53,9% | 46,1% |
| Khan Academy | Quốc tế | 1.786 | 43,1% | 56,9% |
| Busuu | Quốc tế | 4.640 | 41,6% | 58,4% |
| **Tổng** | | **42.425** | **60,2%** (25.545) | 39,8% |

Theo nguồn: App Store 74,6% tiếng Việt, Google Play 67,2%, YouTube 44,5%.

**Hệ quả cho phân tích:**
- Nhóm quốc tế có tỷ lệ tiếng Việt thấp hơn hẳn nhóm trong nước (41,6% đến 59,9%, so với 69,7% đến 81,8%). So sánh hai nhóm trên toàn bộ đánh giá sẽ trộn hiệu ứng ngôn ngữ với hiệu ứng nền tảng.
- M1 huấn luyện trên đánh giá tiếng Việt, nên nhãn của đánh giá "khác" kém tin cậy hơn. Khi so sánh cạnh tranh, cần lọc `lang = 'vi'` (bộ lọc ngôn ngữ trên dashboard, việc D12) và ghi rõ cỡ mẫu sau lọc.
- Các con số trong mục 7 hiện tính trên toàn bộ đánh giá, trừ khi ghi rõ là tiếng Việt.

```sql
SELECT p.platform_name, count(*) AS tong,
       round(100.0 * count(*) FILTER (WHERE c.lang_guess = 'vi') / count(*), 1) AS pct_vi
FROM dw.fact_review r JOIN clean.review_text c USING (review_key) JOIN dw.dim_platform p USING (platform_key)
GROUP BY 1 ORDER BY 1;
```

---

## 10. Hạn chế

- Đánh giá công khai chỉ phản ánh một phần học viên. Mọi kết luận là kết luận **trên mẫu thu thập được**.
- M1 yếu ở lớp trung tính (F1 0,366) và kém LLM zero-shot.
- M3 mới ngang baseline trung bình trượt; khoảng tin cậy rộng.
- Ngày cập nhật ứng dụng được suy từ đánh giá, chưa đối chiếu với ngày phát hành chính thức.
- Duolingo nhiều đánh giá mỗi ngày nên dữ liệu chỉ phủ vài tuần gần nhất mỗi lần thu.
- Báo chí quá thưa để kết luận về "lệch pha báo chí và người học".
- **M1 chưa đạt chỉ tiêu tối thiểu macro-F1 0,70 trên nhãn người** (đạt 0,677). M1 học từ nhãn LLM nên khớp LLM (0,86) hơn khớp người. Mọi chỉ số dựa trên nhãn M1 (SI, BHI, lệch pha, cảnh báo) mang sai số này.
- **E2 không chứng minh quan hệ nhân quả.** Phần lớn sự kiện là ngày sale chung áp cho mọi nền tảng. Chỉ có 2 cặp cập nhật ứng dụng, và ngày rollout chưa xác minh.
- **Chatbot tầng 2 phụ thuộc gói LLM miễn phí.** Khi chạy thử, Gemini nhiều lần quá tải (503) và Groq hết hạn mức (429) sau vài câu. Lúc đó chatbot trả lời bằng tầng 1, đúng số liệu nhưng kém linh hoạt. Bộ kiểm tra số chặn câu trả lời có số không truy được về kết quả công cụ, nhưng không bắt được câu so sánh sai bằng lời (không có con số).
- **Dữ liệu DUOLINGO quý 3/2026 thiếu số sao**, nên không tính được BHI cho kỳ này (SI vẫn có). Cần rà lại nguồn của các đánh giá này.
- **Cảnh báo N4 hiện chưa sinh cảnh báo nào** (`fact_alert` = 0 ngày 01/12): các kỳ hai tuần gần nhất không vượt ngưỡng. Chưa có backtest cho thấy quy tắc bắt được biến động trong quá khứ (việc nâng cấp I3).

⏳ **CẦN BỔ SUNG (cả nhóm):** hạn chế của M2, dashboard và website.

---

## 11. Hướng dẫn sử dụng

⏳ **CẦN BỔ SUNG (Hoàng Anh, 05/12):** khởi động bằng Docker Compose, đăng nhập 2 vai trò, các trang chính, nút "Cập nhật dữ liệu", trợ lý AI. Kèm ảnh chụp màn hình (Hưng).

---

## 12. Đối chiếu chỉ tiêu định lượng (đề cương mục 13)

Đo trên kho thật ngày 01/12/2026. Câu SQL kiểm tra ở cuối mục. Cột "Mức đạt" so với ba mức của đề cương: tối thiểu, mục tiêu, mở rộng.

| Chỉ tiêu | Tối thiểu | Mục tiêu | Mở rộng | Đạt được | Mức đạt |
|---|---|---|---|---|---|
| Phản hồi tiếng Việt sau làm sạch | 8.000 | 12.000–15.000 | ≥ 20.000 | **25.545** (trên 42.425 đánh giá trong `fact_review`) | Mở rộng |
| Nền tảng đạt ngưỡng 300 đánh giá tiếng Việt | 3 | 4–5 | ≥ 6 | **9/9** (thấp nhất Khan Academy 770) | Mở rộng |
| Điểm dữ liệu dự báo (nền tảng × tháng có ≥ 30 đánh giá) | 40 | 60 | ≥ 100 | **353** | Mở rộng |
| Số tháng có dữ liệu của nền tảng chính | 24 | 36 | 48 | ELSA Speak **78**, VUIHOC **80**, Quizlet **91** | Mở rộng |
| Nguồn thu thập tự động | 2 | 3 | ≥ 4 | **7**: Google Play, App Store, YouTube, báo chí RSS, Google Trends, Wikipedia, thông tin ứng dụng | Mở rộng |
| Tập vàng do người gán | 300 | 500 | ≥ 800 | **1.144** dòng có nhãn đồng thuận; người với người kappa 0,789 | Mở rộng |
| Nhãn LLM sơ bộ cho huấn luyện | 2.000 | 4.000 | ≥ 8.000 | **4.944** (3.775 huấn luyện + 1.169 tập vàng LLM) | Mục tiêu |
| Độ khớp LLM với nhãn người (kappa) | 0,50 | 0,60 | 0,70 | **0,702** | Mở rộng |
| macro-F1 sentiment (trên nhãn người) | 0,70 | 0,75 | 0,80 | M1 PhoBERT **0,677**; TF-IDF 0,659; LLM zero-shot 0,751 | **Chưa đạt** với M1 |
| macro-F1 ABSA (trung bình 4 khía cạnh) | 0,60 | 0,65 | 0,70 | **0,802** (hiện diện khía cạnh, trên 1.144 dòng tập vàng) | Mở rộng, xem ghi chú |
| Dự báo so với baseline (MAE) | Báo cáo trung thực | Tốt hơn baseline | Tốt hơn có ý nghĩa | SI: M3 **13,65** so với trung bình trượt 3 kỳ 13,84; chênh lệch nhỏ trên 116 điểm kiểm định | Tối thiểu |
| Pipeline tự chạy liên tục | 3 ngày | 7 ngày | 14 ngày | **7 ngày liên tiếp** (25/11 đến 01/12), mỗi ngày có ít nhất một vòng thành công | Mục tiêu |
| Dashboard nhúng vào website | 4 | 6 | 6 kèm phân quyền chi tiết | **5** có biểu đồ (6 đã nhúng; dashboard 3 Khía cạnh chưa có biểu đồ) | Tối thiểu; lên Mục tiêu sau D4 |
| Chatbot trả lời đúng bộ 10 câu mẫu | 6/10 | 8/10 | 10/10 | ⏳ chấm ngày 05/12 | Chưa đo |

**Ghi chú:**
- **Sentiment (chưa đạt).** M1 là mô hình đang chạy trong hệ thống nhưng đạt 0,677 trên nhãn người, dưới mức tối thiểu 0,70. LLM zero-shot đạt 0,751 nhưng không phải mô hình triển khai. Hướng cải thiện: huấn luyện thêm bằng nhãn người, xử lý lớp trung tính (F1 0,37). Xem `src/ml/sentiment/README.md`.
- **ABSA.** 0,802 đo việc **nhận ra khía cạnh có được nhắc tới hay không**, chưa đo đúng sai cảm xúc của từng khía cạnh (`docs/ket_qua_m2.md`). Baseline từ khóa đạt 0,503 trên cùng tập.
- **Dự báo.** M3 tốt hơn baseline "kỳ sau giống kỳ này" nhưng chưa hơn rõ trung bình trượt 3 kỳ (`docs/thi_nghiem_e4.md`). Đề cương cho phép trường hợp này ở mức tối thiểu, với điều kiện báo cáo trung thực.
- **Pipeline.** Có 7 ngày liên tiếp có vòng chạy thành công trong `dw.etl_run_log`. Nếu vòng đêm tiếp tục chạy đến 08/12 thì đạt mức mở rộng 14 ngày.

```sql
-- Tiếng Việt sau làm sạch, theo nền tảng
SELECT p.platform_name, count(*) FILTER (WHERE c.lang_guess = 'vi') AS vi
FROM dw.fact_review r JOIN clean.review_text c USING (review_key) JOIN dw.dim_platform p USING (platform_key)
GROUP BY 1 ORDER BY 2 DESC;
-- Điểm dữ liệu dự báo
SELECT count(*) FILTER (WHERE new_review_count >= 30) FROM dw.v_platform_month;
-- Số tháng có dữ liệu
SELECT platform_name, count(*) FROM dw.v_platform_month GROUP BY 1;
-- Ngày có vòng chạy thành công
SELECT (started_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date, string_agg(DISTINCT status, ',')
FROM dw.etl_run_log WHERE step = 'collect' GROUP BY 1 ORDER BY 1;
```

## Phụ lục A. SQL kiểm tra kết quả M2 (Q2, Q3)

Chạy trên PostgreSQL sau khi hoàn tất D2. Các truy vấn giới hạn kết quả vào `M2_phobert`, phiên bản `v1`.

```sql
-- Coverage: số đánh giá có ít nhất một khía cạnh / tổng đánh giá.
WITH m2_reviews AS (
    SELECT DISTINCT ra.review_key
    FROM dw.fact_review_aspect ra
    JOIN dw.dim_model m ON m.model_key = ra.model_key
    WHERE m.model_name = 'M2_phobert' AND m.model_version = 'v1'
)
SELECT count(DISTINCT f.review_key) AS total_reviews,
       count(DISTINCT mr.review_key) AS reviews_with_aspect,
       round(100.0 * count(DISTINCT mr.review_key)
             / nullif(count(DISTINCT f.review_key), 0), 2) AS coverage_pct
FROM dw.fact_review f
LEFT JOIN m2_reviews mr ON mr.review_key = f.review_key;

-- Tổng số dòng fact của M2.
SELECT count(*) AS aspect_rows
FROM dw.fact_review_aspect ra
JOIN dw.dim_model m ON m.model_key = ra.model_key
WHERE m.model_name = 'M2_phobert' AND m.model_version = 'v1';

-- Phân bố số lượt nhắc theo khía cạnh và nhãn.
SELECT a.aspect_name, ra.sentiment_label, count(*) AS mentions
FROM dw.fact_review_aspect ra
JOIN dw.dim_aspect a ON a.aspect_key = ra.aspect_key
JOIN dw.dim_model m ON m.model_key = ra.model_key
WHERE m.model_name = 'M2_phobert' AND m.model_version = 'v1'
GROUP BY a.aspect_name, ra.sentiment_label
ORDER BY a.aspect_name, ra.sentiment_label;

-- Q2: tỷ lệ tiêu cực trên tổng lượt nhắc của mỗi khía cạnh.
SELECT a.aspect_name,
       count(*) AS mentions,
       count(*) FILTER (WHERE ra.sentiment_label = 'tieu_cuc') AS negative_mentions,
       round(100.0 * count(*) FILTER (WHERE ra.sentiment_label = 'tieu_cuc')
             / nullif(count(*), 0), 2) AS negative_rate_pct
FROM dw.fact_review_aspect ra
JOIN dw.dim_aspect a ON a.aspect_key = ra.aspect_key
JOIN dw.dim_model m ON m.model_key = ra.model_key
WHERE m.model_name = 'M2_phobert' AND m.model_version = 'v1'
GROUP BY a.aspect_name
ORDER BY negative_rate_pct DESC, a.aspect_name;

-- Q3: dữ liệu heatmap nền tảng × khía cạnh (negative_rate_pct).
SELECT p.platform_name,
       a.aspect_name,
       count(*) AS mentions,
       count(*) FILTER (WHERE ra.sentiment_label = 'tieu_cuc') AS negative_mentions,
       round(100.0 * count(*) FILTER (WHERE ra.sentiment_label = 'tieu_cuc')
             / nullif(count(*), 0), 2) AS negative_rate_pct
FROM dw.fact_review_aspect ra
JOIN dw.dim_platform p ON p.platform_key = ra.platform_key
JOIN dw.dim_aspect a ON a.aspect_key = ra.aspect_key
JOIN dw.dim_model m ON m.model_key = ra.model_key
WHERE m.model_name = 'M2_phobert' AND m.model_version = 'v1'
GROUP BY p.platform_name, a.aspect_name
ORDER BY p.platform_name, a.aspect_name;

-- Kiểm tra độc lập khóa ngoại review_key (kỳ vọng 0).
SELECT count(*) AS orphan_rows
FROM dw.fact_review_aspect ra
LEFT JOIN dw.fact_review f ON f.review_key = ra.review_key
WHERE f.review_key IS NULL;

-- Kiểm tra miền giá trị nhãn, điểm và confidence của M2 (kỳ vọng 0 dòng lỗi).
SELECT count(*) AS invalid_rows
FROM dw.fact_review_aspect ra
JOIN dw.dim_aspect a ON a.aspect_key = ra.aspect_key
JOIN dw.dim_model m ON m.model_key = ra.model_key
WHERE m.model_name = 'M2_phobert' AND m.model_version = 'v1'
  AND (a.aspect_name NOT IN ('Technical', 'Academic', 'Customer Service', 'Pricing')
       OR ra.sentiment_label IS NULL
       OR ra.sentiment_label NOT IN ('tich_cuc', 'trung_tinh', 'tieu_cuc')
       OR ra.sentiment_score IS NULL
       OR ra.sentiment_score NOT BETWEEN -1 AND 1
       OR ra.confidence IS NULL
       OR ra.confidence NOT BETWEEN 0 AND 1);
```
