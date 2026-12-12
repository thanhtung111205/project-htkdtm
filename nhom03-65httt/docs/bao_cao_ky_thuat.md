# Báo cáo kỹ thuật EduVision BI (Nhóm 03 – 65HTTT)

> **Trạng thái:** cập nhật ngày 11/12/2026.
> Số liệu trong báo cáo lấy trực tiếp từ kho `dw` ngày 28/11/2026, sau vòng ETL lúc 07:47, trừ những chỗ ghi ngày đo khác. Khi chạy lại, các con số sẽ thay đổi theo dữ liệu mới.
> Mỗi mục ghi ngày đo; mục chưa thực hiện được nói rõ.

| Mục | Người viết | Trạng thái |
|---|---|---|
| 1. Bài toán và đặc tả yêu cầu | Tùng | Xong (cập nhật 01/12) |
| 2. Kiến trúc tổng thể | Tùng | Xong |
| 3. Luồng dữ liệu và tự động hóa | Tùng | Xong |
| 4. ETL | Ngọc Anh (chi tiết), Tùng (tóm tắt) | Xong |
| 5. Kho dữ liệu và OLAP | Ngọc Anh | Xong |
| 6. Mô hình AI và thí nghiệm | Tùng (M1, E1), Hưng (M4, KPI-07), Thái Anh (M2), Ngọc Anh (M3, E4), Hoàng Anh (E3) | Xong; M4 và KPI-07 đo ngày 07/12 trên kho đầy đủ |
| 7. Trả lời Q1–Q6 | Tùng | Q1–Q6 có số; Q2, Q3 đo ngày 04/12 trên kho đầy đủ (xem hạn chế M2 ở mục 6.2) |
| 8. Khuyến nghị hành động | Tùng và Hưng (G15) | Xong: khuyến nghị tự sinh vào `dw.fact_recommendation` |
| 9. Kiểm tra khả thi dữ liệu | Tùng | Xong |
| 10. Hạn chế | Cả nhóm | Xong |
| 11. Hướng dẫn sử dụng | Hoàng Anh | Xong |
| 12. Chỉ tiêu định lượng | Tùng | Đo ngày 01/12 và 04/12 |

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
| F5 | Cảm xúc 3 lớp (M1), theo khía cạnh (M2), dự báo (M3), phát hiện bất thường | AI | M1 ✅, M2 ✅ (41.956 đánh giá đã chấm, đo ngày 04/12, tự chấm đánh giá mới trong vòng đêm), M3 ✅, bất thường ✅ |
| F6 | 6 dashboard Superset nhúng website | BI | ✅ 6/6 nhúng bằng guest token và đều có biểu đồ; dashboard 3 Khía cạnh kiểm bằng tài khoản người xem ngày 04/12 |
| F7 | Cảnh báo và khuyến nghị tự sinh, email qua n8n | Cảnh báo | ✅ Cảnh báo N4 và quy tắc theo tháng; khuyến nghị tự sinh từ cảnh báo, M3, M2 (`dw.fact_recommendation`, API, ô ở Tổng quan); phản hồi đồng ý/không đồng ý cho nhãn AI |
| F8 | Website đăng nhập, 2 vai trò, nút "Cập nhật dữ liệu" | Website | ✅ Đăng nhập JWT, đăng ký, 2 vai trò, nút cập nhật, quản lý nguồn, sự kiện, người dùng, theo dõi nền tảng |
| F9 | Chatbot hỏi đáp tiếng Việt trên số liệu kho | Chatbot | ✅ Tầng 2 LLM gọi công cụ (gồm khía cạnh và Text-to-SQL chỉ đọc), lùi về tầng 1 khi lỗi; bộ 10 câu đạt 10/10 |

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
| `migrate` | mặc định | – | Alembic: dựng và nâng cấp lược đồ (hiện ở revision 0014) |
| `api` | mặc định | 8000 | FastAPI: xác thực JWT, M1, đánh giá, dự báo, bất thường, chatbot |
| `superset` | `bi` | 8088 | Dashboard, dùng vai trò chỉ đọc `superset_ro`, chỉ thấy schema `dw` |
| `etl-runner` | `automation` | không mở ra ngoài | Bọc `run_pipeline.py` sau điểm cuối HTTP có khóa để n8n gọi |
| `n8n` | `automation` | 5678 | 4 workflow: ETL hằng ngày, webhook "Cập nhật dữ liệu", email cảnh báo, bản tin tuần |
| `mailpit` | `automation` | 8025 | Hộp thư thử để kiểm tra email cảnh báo |

**Quyết định kiến trúc:**
- **n8n không chạy Python trực tiếp**, mà gọi `etl-runner` qua HTTP có khóa `X-Runner-Token`. Tham số được kiểm tra theo danh sách trắng, lệnh dựng thành danh sách đối số (không qua shell), và có thời gian chờ tối thiểu giữa hai lần chạy.
- **Chấm AI trong vòng đêm:** ảnh `etl-runner` cài torch bản CPU, mô hình gắn từ `./models`; thiếu mô hình nào thì bước đó tự bỏ qua. Có thể dựng ảnh nhẹ không chấm bằng `--build-arg INSTALL_ML=0`.
- Vòng trong Docker và lần chạy tay trên máy chủ dùng chung khóa `pipeline.lock`, nên không chạy chồng nhau.

---

## 3. Luồng dữ liệu và tự động hóa

```mermaid
sequenceDiagram
  autonumber
  participant N as n8n (02:00)
  participant R as etl-runner
  participant C as Collector
  participant DB as PostgreSQL
  N->>R: POST /run {count: 100, with_context: true}
  R->>C: Google Play, App Store × 9 nền tảng, YouTube 8 nền tảng
  C-->>R: CSV 12 cột chuẩn (data/raw/incoming/<thời điểm>/)
  R->>DB: raw.review_raw → clean.review_text → dw.fact_review (loại trùng theo nguồn và mã đánh giá)
  R->>DB: Chấm M1, M2 cho đánh giá mới
  R->>DB: dw.fact_platform_period, dự báo M3 khi sang tháng, từ khóa tiêu cực
  R->>DB: Sinh cảnh báo và khuyến nghị
  R->>C: Báo chí 45 ngày gần nhất
  R->>DB: clean.news_article (ON CONFLICT bỏ qua bài đã có)
  R->>DB: dw.etl_run_log (từng bước: số dòng đọc, mới, bỏ)
  N->>R: GET /status (chờ xong)
  R->>DB: Kiểm tra chất lượng → dw.data_quality_log
  Note over N,DB: Mỗi 15 phút n8n đọc dw.v_alert_open và gửi email khi có cảnh báo mới
```

**Lịch tự động:**

| Thời điểm | Bộ chạy | Việc |
|---|---|---|
| 02:00 hằng ngày | n8n "ETL hằng ngày" → etl-runner | Thu thập → raw → clean → dw → chấm M1, M2 → tổng hợp → dự báo khi sang tháng → từ khóa → cảnh báo, khuyến nghị → báo chí → kiểm tra chất lượng |
| Khi bật máy lại | etl-runner (chạy bù) | Máy tắt lúc 02:00 thì chạy bù một vòng trong ngày |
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
- **Chất lượng:** `dw.data_quality_log` và `dw.etl_run_log`; báo rõ khi một nguồn trả về 0 bản ghi (ví dụ App Store của HOCMAI, xem mục 9). Hai công cụ bổ sung dbt và Soda Core kiểm thử thêm trên kho (mục 4.5).

### 4.1. Quy tắc làm sạch

| # | Quy tắc | Xử lý | Nơi cài đặt |
|---|---|---|---|
| 1 | Trùng khóa (nguồn, mã đánh giá) | Chỉ giữ một dòng, chạy lại không sinh trùng | `load/` (upsert) |
| 2 | Không có văn bản | Loại khỏi `clean` | `transform/cleaning.py` |
| 3 | Ký tự vô hình, chuẩn hóa Unicode, thẻ HTML | Làm sạch tại chỗ | `transform/cleaning.py` |
| 4 | Email, số điện thoại trong văn bản | Che | `transform/cleaning.py` |
| 5 | Định danh tác giả | Chỉ lưu mã băm | `collectors/` |
| 6 | Thời gian | Đưa về giờ Việt Nam (GMT+7) | `transform/` |
| 7 | Ngôn ngữ | Gắn `lang_guess` (`vi` hoặc khác) | `transform/` |
| 8 | Quá ngắn, chỉ emoji, ký tự lặp | **Gắn cờ** `quality_flag`, không xóa | `transform/text_quality.py` |
| 9 | Trùng gần giống (simhash) | Ghi `near_dup_of`, không xóa | `transform/text_quality.py` |
| 10 | Viết tắt, teencode, emoji | Lưu bản chuẩn hóa `text_norm` | `transform/text_quality.py` |

### 4.2. Số dòng qua từng bước (04/12/2026)

| Bước | Số dòng | Ghi chú |
|---|---:|---|
| `raw.review_raw` | 41.961 | Dữ liệu thô sau loại trùng khóa và sau khi bỏ bình luận YouTube lạc đề (mục 4.4) |
| `clean.review_text` | 41.956 | Loại 5 dòng không có văn bản |
| `dw.fact_review` | 41.956 | Mỗi đánh giá một dòng |

Cờ chất lượng trong `clean`: `ok` 36.334; `qua_ngan` 5.035; `chi_emoji` 548; `ky_tu_lap` 39. Trùng gần giống: 111 đánh giá. Tiếng Việt: 24.271.

```sql
SELECT coalesce(quality_flag, 'chua'), count(*) FROM clean.review_text GROUP BY 1 ORDER BY 2 DESC;
```

### 4.3. Kiểm tra chất lượng sau mỗi vòng

`dw.data_quality_log` có 10 loại kiểm tra: trùng khóa, thiếu văn bản, số sao ngoài miền, ngày ngoài miền, mồ côi khóa ngoại, trùng nội dung, tỷ lệ tiếng Việt theo nguồn, thiếu trường, nguồn trả 0 dòng, lệch phân bố sao. Đợt kiểm ngày 04/12: không có dòng trùng khóa, mồ côi, ngoài miền hay thiếu trường; 7.540 dòng trùng nội dung trong cùng nền tảng (chủ yếu câu ngắn như "hay", "tốt").

### 4.4. Lọc video YouTube lạc đề (04/12/2026)

Rà soát ngày 04/12 phát hiện bộ thu YouTube nhận bình luận của **mọi** video mà truy vấn tìm kiếm trả về. Ví dụ bình luận của một video phim bị tính cho Khan Academy. Danh sách video cần loại trong `config/platforms.yml` cũng chưa được mã nào đọc.

- **Quy tắc mới** (`video_decision` trong `youtube_collector.py`): chỉ nhận video có **tiêu đề hoặc tên kênh** nêu tên nền tảng (`youtube_match`); `youtube_exclude_video_ids` luôn bị loại, `youtube_include_video_ids` luôn được nhận. Không xét mô tả video vì mô tả hay chèn quảng cáo ứng dụng.
- **Dọn dữ liệu đã nạp** (`src/etl/maintenance/loc_youtube.py`): hỏi lại YouTube Data API để biết video của từng bình luận, rồi áp cùng quy tắc. Đã sao lưu toàn bộ cơ sở dữ liệu và tệp thô trước khi xóa. 6 bình luận API không còn trả về được giữ lại vì không kết luận được.

| Nền tảng | Bình luận YouTube trước | Bỏ | Còn lại |
|---|---:|---:|---:|
| ELSA Speak | 1.433 | 994 | 439 |
| DUOLINGO | 8.511 | 805 (video trong danh sách loại) | 7.706 |
| Busuu | 2.452 | 646 | 1.806 |
| Memrise | 1.174 | 559 | 615 |
| VUIHOC | 532 | 190 | 342 |
| Quizlet | 1.156 | 110 | 1.046 |
| Khan Academy | 1.035 | 38 | 997 |
| HOCMAI | 552 | 18 | 534 |
| MONKEY | 2 | 0 | 2 |
| **Tổng** | **16.847** | **3.360 (19,9%)** | **13.487** |

Sau khi xóa đã tính lại chỉ số nền tảng theo tháng, dự báo M3, từ khóa tiêu cực, cảnh báo, yếu tố tác động và khuyến nghị. Các số ở mục 4, 6.2, 6.3, 6.6, 7 (Q1 đến Q5) và 8 là số sau khi lọc. Số ở các mục có ghi ngày đo trước 04/12 giữ nguyên. Bảng số Q1, Q4 của bản trước còn được đo trên kho nhỏ hơn, nên chênh lệch với bản này không chỉ do bước lọc.

---

### 4.5. dbt và Soda Core: kiểm thử tầng trình bày và chất lượng kho

Hai công cụ này là **lớp bổ sung**, chạy sau bước kiểm tra chất lượng của vòng đêm. Chúng **không thay thế** ETL Python (raw → clean → dw); luồng chính vẫn là các collector, bước làm sạch và bước nạp kho ở mục 4.

| Công cụ | Thư mục | Làm gì | Kết quả chạy 09/12/2026 |
|---|---|---|---|
| dbt-postgres | `src/dbt_dw/` | Đọc từ schema `dw`, tạo 4 view ở schema `dw_marts`: `mart_platform_overview`, `mart_platform_monthly_kpi`, `mart_aspect_summary`, `mart_alert_summary`. Kèm 15 kiểm thử dữ liệu: khóa không rỗng, tên nền tảng không trùng, nhóm nền tảng và trạng thái cảnh báo chỉ nhận giá trị hợp lệ. | `dbt run` 4/4 view, `dbt test` 15/15 qua |
| Soda Core | `src/etl/quality/soda/` | Khai báo kiểm tra trong `checks.yml` cho 5 bảng `fact_review`, `fact_review_sentiment`, `fact_platform_period`, `dim_platform`, `dim_aspect`: có dữ liệu, không trùng khóa, số sao 1–5, tỷ lệ trong 0–1, điểm tin cậy hợp lệ. | 17/17 kiểm tra qua |

- **Không đụng bảng do Alembic quản lý.** dbt chỉ đọc `dw` và ghi view vào `dw_marts`; mật khẩu lấy từ biến môi trường `POSTGRES_PASSWORD`, không nằm trong tệp.
- **Tùy chọn.** `run_pipeline.py` gọi hai bước này sau bước chất lượng; chưa cài công cụ thì ghi `skipped` vào tóm tắt vòng chạy và chạy tiếp như cũ. Image `etl-runner` hiện chưa kèm dbt và Soda, nên trong Docker hai bước tự bỏ qua; chạy từ máy phát triển bằng `python src/dbt_dw/run_dbt.py` và `python src/etl/quality/soda/run_soda.py` (cài theo `requirements.txt` của từng thư mục).
- **Giá trị.** Thêm lớp kiểm thử tự động trên các bảng tổng hợp và trên kho, bổ sung cho `dw.data_quality_log` (kiểm tra dữ liệu thô sau mỗi vòng). Bốn view `dw_marts` tương đương các view `dw.v_*` đã có; Superset, API và website vẫn đọc `dw.v_*`, chưa có thành phần nào đọc `dw_marts`.

## 5. Kho dữ liệu và OLAP

Kho theo **galaxy schema**: nhiều bảng fact dùng chung các chiều. Grain và ràng buộc chi tiết ở `docs/erd.md`; các phép OLAP và truy vấn mẫu ở `docs/olap.md`.

```mermaid
erDiagram
    direction LR
    dim_time ||--o{ fact_review : ""
    dim_platform ||--o{ fact_review : ""
    dim_source ||--o{ fact_review : ""
    dim_hour ||--o{ fact_review : ""
    fact_review ||--o| fact_review_sentiment : "M1"
    fact_review ||--o{ fact_review_aspect : "M2"
    dim_aspect ||--o{ fact_review_aspect : ""
    dim_model ||--o{ fact_review_sentiment : ""
    dim_model ||--o{ fact_forecast : ""
    dim_platform ||--o{ fact_platform_period : ""
    dim_time ||--o{ fact_platform_period : ""
    dim_platform ||--o{ fact_forecast : ""
    dim_platform ||--o{ fact_news_sentiment : ""
    dim_platform ||--o{ fact_alert : ""
    dim_platform ||--o{ fact_recommendation : ""
    dim_platform ||--o{ fact_negative_keyword : ""
    dim_platform ||--o{ dim_event : ""
    dim_platform ||--o{ dim_app_version : ""
```

| Bảng fact | Grain |
|---|---|
| `fact_review` | một đánh giá |
| `fact_review_sentiment` | một đánh giá (nhãn M1 mới nhất) |
| `fact_review_aspect` | một đánh giá × khía cạnh (M2) |
| `fact_platform_period` | một nền tảng × tháng |
| `fact_forecast` | một nền tảng × tháng × mô hình |
| `fact_news_sentiment` | một bài báo × nền tảng |
| `fact_alert` | một cảnh báo |
| `fact_recommendation` | một nền tảng × ngày × khía cạnh × nguồn |
| `fact_driver_impact` | một chỉ số × khía cạnh |
| `fact_negative_keyword` | một nền tảng × cụm từ |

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

Đo lại ngày 04/12/2026 trên checkpoint đang chạy (`models/m2_absa`, huấn luyện 28/11): macro-F1 hiện diện **0,8025**, khớp với số trên.

**Độ đúng cảm xúc theo khía cạnh** so với nhãn người (khác với F1 nhận diện hiện diện ở trên). Chỉ tính các cặp người gán đồng thuận và M2 cũng nhận ra khía cạnh đó:

| Khía cạnh | Số cặp | Độ đúng cảm xúc | Câu người gán không tiêu cực nhưng M2 gán tiêu cực |
|---|---:|---:|---:|
| Academic (Học thuật) | 261 | 85,8% | 21/199 (11%) |
| Pricing (Giá) | 156 | 89,1% | 11/29 (38%) |
| Technical (Kỹ thuật) | 408 | 90,4% | 30/35 (86%) |
| Customer Service (CSKH) | 48 | 83,3% | 8/9 (89%) |

Độ đúng chung của Kỹ thuật và CSKH cao chỉ vì phần lớn lượt nhắc hai khía cạnh này vốn là phàn nàn. M2 gần như không nhận ra câu **không** tiêu cực về Kỹ thuật và CSKH, nên tỷ lệ tiêu cực của hai khía cạnh này bị đẩy cao. **Chỉ cột Học thuật đủ tin cậy để so sánh giữa các nền tảng**; cột Giá cần đọc thận trọng.

Đo trên kho ngày 04/12/2026 sau khi lọc YouTube: **41.956/41.956** đánh giá có văn bản đã chấm; M2 sinh **24.242** lượt khía cạnh trên **21.679** đánh giá (độ phủ **51,67%**). SQL kiểm tra khi chấm toàn kho: **0** khóa đánh giá mồ côi, **0** dòng nhãn hoặc điểm sai miền.

### 6.3. M3 – Dự báo và E4 (Ngọc Anh)

Chi tiết ở `docs/thi_nghiem_e4.md`. Đánh giá walk-forward chạy lại ngày 04/12/2026 sau khi lọc YouTube, trên 129 điểm:

| Sentiment Index | MAE | RMSE | Đúng chiều |
|---|---|---|---|
| C1 không có đặc trưng cảm xúc | 27,03 | 32,64 | 64,3% |
| **C2 có đặc trưng cảm xúc** | **13,58** | **18,18** | 63,6% |
| Baseline trung bình trượt 3 kỳ | 13,87 | 18,72 | 63,6% |

- Đặc trưng cảm xúc giảm sai số còn khoảng một nửa (C1 → C2), tức đặc trưng cảm xúc **có giá trị** trong dự báo.
- Tuy vậy, M3 **chỉ nhỉnh hơn rất ít** so với baseline trung bình trượt (MAE tốt hơn 0,29, RMSE tốt hơn 0,54, đúng chiều bằng nhau). Chưa đủ để nói là tốt hơn có ý nghĩa. Báo cáo trung thực theo đề cương mục 8.2.
- Đặc trưng sự kiện chưa thêm được thông tin (C3 27,40 và C4 13,68, không tốt hơn C1 và C2).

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

### 6.5. E3 – Đối chiếu độc lập (Hoàng Anh)

Chi tiết ở `docs/thi_nghiem_e3.md` (đo ngày 28/11/2026 trên 30.209 đánh giá).

- **(a) Mẫu thu thập so với số sao công bố trên cửa hàng:** ở 16/18 cặp cửa hàng và nền tảng, sao trung bình của mẫu thấp hơn điểm công bố (chênh từ −0,04 đến −1,97; lớn nhất là ELSA Speak trên App Store). Điểm công bố tích lũy nhiều năm, còn mẫu nghiêng về đánh giá có viết nội dung, nên các chỉ số của hệ thống **không đại diện cho điểm trên cửa hàng**.
- **(b) Số đánh giá mới theo tháng so với Google Trends:** Spearman dương và có ý nghĩa (p < 0,05) ở 8/9 nền tảng, mạnh nhất Khan Academy (0,88), MONKEY (0,78), Quizlet (0,73); DUOLINGO không có ý nghĩa (0,12; p = 0,48). Trên sai phân bậc 1 tương quan yếu đi (ví dụ Quizlet 0,08). Tương quan không chứng minh quan hệ nhân quả.
- Phần đối chiếu với lượt xem Wikipedia (việc nâng cấp X5) **chưa thực hiện**.

### 6.6. Yếu tố tác động lên Sentiment Index và BHI

Câu hỏi: khi tỷ lệ đánh giá chê một khía cạnh tăng 1 điểm phần trăm, chỉ số của nền tảng trong tháng đó đổi bao nhiêu điểm? Đơn vị quan sát là nền tảng × tháng có từ 30 đánh giá (296 dòng, 9 nền tảng). Hồi quy bình phương tối thiểu với hiệu ứng trong nền tảng (trừ trung bình của từng nền tảng), khoảng tin cậy 95% bằng bootstrap 1.000 lần, hạt cố định. Mã: `src/bi/analysis/yeu_to_tac_dong.py`, kết quả ở `dw.fact_driver_impact` (đo 04/12/2026).

| Khía cạnh bị chê | Tác động lên SI (điểm) | Khoảng tin cậy 95% | Tác động lên BHI (điểm) | Khoảng tin cậy 95% |
|---|---:|---|---:|---|
| Academic (Học thuật) | −1,64 | −2,13 đến −1,13 | −0,80 | −1,04 đến −0,56 |
| Technical (Kỹ thuật) | −1,57 | −1,72 đến −1,41 | −0,74 | −0,82 đến −0,66 |
| Pricing (Giá) | −1,18 | −1,57 đến −0,70 | −0,61 | −0,78 đến −0,42 |
| Customer Service (CSKH) | +0,29 | −0,37 đến +0,96 (chứa 0) | +0,11 | −0,19 đến +0,45 (chứa 0) |

Mô hình giải thích khoảng 67% (SI) và 69% (BHI) biến thiên trong cùng nền tảng. Hệ số chuẩn hóa lớn nhất thuộc về Kỹ thuật (−0,63) vì tỷ lệ chê kỹ thuật dao động mạnh nhất giữa các tháng. CSKH được nhắc quá ít để thấy tác động.

**Giới hạn:** đây là tương quan, **không phải nhân quả**. Sentiment Index (M1) và nhãn khía cạnh (M2) cùng đọc một văn bản, nên một phần tương quan là cơ học; M2 lại gán tiêu cực quá tay ở Kỹ thuật (mục 6.2). Kết quả dùng để **xếp ưu tiên** khuyến nghị, không dùng để dự đoán mức tăng chỉ số sau khi sửa lỗi.

### 6.7. M4 – Phân cụm chủ đề tiêu cực (Hưng)

M4 gom các đánh giá tiếng Việt bị M1 gán **tiêu cực** thành cụm chủ đề, để biết người học phàn nàn về chuyện gì. Mã nguồn: `src/ml/topics/m4_topics.py` (thuật toán) và `src/ml/topics/run_m4.py` (đọc kho, ghi kết quả); kết quả nằm ở bảng `dw.fact_review_topic_m4` (migration 0013), mỗi dòng một cụm.

**Phương pháp.**
- Đầu vào: đánh giá có nhãn M1 `tieu_cuc`, `lang_guess = 'vi'`, không bị cờ chất lượng, không trùng gần.
- Tiền xử lý: chuẩn hóa viết tắt (ko → không, đc → được...), tách từ, bỏ từ dừng và dấu câu nhưng giữ các từ mang nghĩa phàn nàn (không, chưa, lỗi, bị, mất, trừ); bỏ đánh giá dưới 4 token.
- So sánh hai pipeline: TF-IDF thuần và TF-IDF giảm chiều bằng TruncatedSVD (100 chiều); mỗi pipeline chạy KMeans với k = 3..8, seed 42, chấm silhouette trên mẫu 5.000 đánh giá.
- Trong mỗi pipeline chọn k có silhouette cao nhất (bằng điểm thì ưu tiên k gần 5). Giữa hai pipeline: nếu silhouette chênh dưới 0,01 thì chọn TF-IDF thuần cho dễ diễn giải; nếu không thì chọn pipeline điểm cao hơn, trừ khi từ khóa và câu mẫu của nó kém đầy đủ hơn.
- Tên cụm do người đặt sau khi đọc từ khóa và câu mẫu.

**Kết quả trên kho đầy đủ (chạy ngày 07/12/2026):** 9.417 đánh giá đầu vào; 6.747 được gom; 2.667 quá ngắn; 3 không còn từ nào sau tiền xử lý.

| Pipeline | k=3 | k=4 | k=5 | k=6 | k=7 | k=8 |
|---|---:|---:|---:|---:|---:|---:|
| TF-IDF (9.788 chiều) | 0,0065 | 0,0076 | 0,0087 | 0,0108 | 0,0102 | 0,0120 |
| TF-IDF + SVD (100 chiều) | 0,0250 | 0,0300 | 0,0422 | 0,0452 | 0,0522 | **0,0556** |

Chọn TF-IDF + SVD, k = 8 (silhouette 0,0556).

| Cụm | Tên chủ đề | Từ khóa chính | Số đánh giá | Tỷ lệ |
|---:|---|---|---:|---:|
| 6 | Tiêu cực chung | không, được, bị, mất, tệ, tải, mua, xóa | 3.307 | 49,0% |
| 3 | Học không hiệu quả, bỏ học | học, không học, học được, tiếng, bỏ học | 1.210 | 17,9% |
| 1 | Không đăng nhập, không dùng được | không được, đăng nhập, tải, mãi không | 665 | 9,9% |
| 7 | Lỗi ứng dụng | lỗi, bị lỗi, sửa, báo lỗi | 429 | 6,4% |
| 0 | Chấm sai phát âm, đáp án | sai, đọc sai, nghe, câu, đáp án, phát âm | 351 | 5,2% |
| 4 | Bắt trả phí, đóng tiền | bắt, đóng tiền, bắt mua, bắt đăng nhập | 301 | 4,5% |
| 5 | Tự động trừ tiền, gia hạn gói | trừ tiền, tự động, gia hạn, gói, hoàn | 295 | 4,4% |
| 2 | Quảng cáo xen ngang video | quảng cáo, duolingo, xem, video | 189 | 2,8% |

Cụm 2 phần lớn là bình luận YouTube than gặp quảng cáo của ứng dụng khi xem video, không phải phàn nàn về bản thân ứng dụng. Kết quả hiện trên dashboard **Phân tích khía cạnh (ABSA)** dạng treemap.

**Hạn chế.** Silhouette rất thấp (0,0556): các cụm chồng lấn nhiều, nên chủ đề chỉ mang tính gợi ý, không phải phân loại chính xác. Gần một nửa đánh giá rơi vào cụm "tiêu cực chung" do câu ngắn, nhiều viết tắt và từ lóng; 28% đánh giá quá ngắn nên không gom được. Đầu vào phụ thuộc nhãn M1, nên sai số của M1 truyền sang M4.

**Tái tạo.** M4 chạy trên máy (không nằm trong container `etl-runner`), sau `alembic upgrade head`. Chạy thử không ghi bằng `--dry-run`, đọc từ khóa và câu mẫu rồi đặt tên:
```bash
python -X utf8 src/ml/topics/run_m4.py --topic-name "0=Chấm sai phát âm, đáp án" --topic-name "1=Không đăng nhập, không dùng được" --topic-name "2=Quảng cáo xen ngang video" --topic-name "3=Học không hiệu quả, bỏ học" --topic-name "4=Bắt trả phí, đóng tiền" --topic-name "5=Tự động trừ tiền, gia hạn gói" --topic-name "6=Tiêu cực chung" --topic-name "7=Lỗi ứng dụng"
```
Mã cụm có thể đổi khi dữ liệu đổi, nên phải đọc lại kết quả `--dry-run` trước khi gán tên.

### 6.8. KPI-07 – Độ lệch cảm xúc báo chí và người học (Hưng)

KPI-07 đặt cạnh nhau thái độ của báo chí và cảm nhận của người học về cùng một nền tảng trong cùng tháng. Câu SQL: `src/bi/superset/queries/kpi_07_lech_bao_chi_nguoi_hoc.sql`; kiểm thử trên dữ liệu giả: `src/bi/tests/test_h1_news_vs_learner.py`.

- **SI báo chí** = (số bài tích cực − số bài tiêu cực) / tổng số bài × 100, tính từ `dw.fact_news_sentiment` (nhãn chấm trên tiêu đề bài báo).
- **SI người học** = `sentiment_index` trong `dw.v_platform_month`.
- **Độ lệch** = SI báo chí − SI người học. Dương: báo chí lạc quan hơn người học; âm: báo chí bi quan hơn.
- Chỉ giữ cặp nền tảng × tháng có **từ 3 bài báo** và có SI người học; không thay dữ liệu thiếu bằng 0.

**Kết quả (đo ngày 07/12/2026):** 15 cặp đủ điều kiện, từ 08/2021 đến 11/2026: DUOLINGO 10 cặp, VUIHOC 3, ELSA Speak 2. 8 cặp lệch dương, 7 cặp lệch âm. Độ lệch lớn nhất:

| Tháng | Nền tảng | Số bài | Số đánh giá | SI báo chí | SI người học | Độ lệch |
|---|---|---:|---:|---:|---:|---:|
| 02/2025 | DUOLINGO | 8 | 84 | −62,50 | −1,19 | −61,31 |
| 09/2023 | ELSA Speak | 3 | 176 | 0,00 | 57,39 | −57,39 |
| 07/2023 | VUIHOC | 3 | 9 | 33,33 | −22,22 | +55,55 |
| 01/2026 | DUOLINGO | 3 | 542 | 33,33 | −16,24 | +49,57 |

Hai dạng biểu đồ (cột theo tháng và bảng đối chiếu) nằm trên dashboard **Sự kiện và Biến động**, ghi rõ là phân tích khám phá.

**Hạn chế.** Cỡ mẫu báo chí rất nhỏ (3–8 bài mỗi cặp), phần lớn là DUOLINGO; nhãn chấm trên tiêu đề nên có thể không phản ánh nội dung bài; một số tháng người học có rất ít đánh giá (VUIHOC 07/2023 chỉ 9). Đây là quan sát tương quan, không kết luận báo chí ảnh hưởng tới người học hay ngược lại.

### 6.9. Trợ lý AI, máy chủ MCP và giải thích cảnh báo (Tùng)

- **Trợ lý AI hai tầng.** Tầng 1 truy vấn kho bằng câu lệnh có tham số. Tầng 2 để mô hình ngôn ngữ chọn công cụ chỉ đọc hoặc viết một câu `SELECT` trên schema `dw`; số trong câu trả lời được đối chiếu với kết quả công cụ, không khớp thì lùi về tầng 1.
- **Trả lời kèm biểu đồ.** Câu hỏi xếp hạng, so sánh cho biểu đồ cột; câu hỏi xu hướng cho biểu đồ đường; câu hỏi về chủ đề phàn nàn cho biểu đồ các cụm M4. Biểu đồ vẽ từ đúng số liệu công cụ trả về, không do mô hình ngôn ngữ tự viết.
- **Máy chủ MCP** (`app.mcp_server`, chạy qua `stdio`) cho ứng dụng AI khác gọi 13 công cụ truy vấn kho, gồm `query_warehouse`; chỉ đọc. Chi tiết: `docs/mcp.md`.
- **Giải thích cảnh báo.** Nút "Vì sao?" so 30 ngày đến ngày phát hiện với 90 ngày trước đó, nêu khía cạnh tăng tiêu cực mạnh nhất và trích một đánh giá mẫu. Đây là tương quan để gợi ý rà soát, không khẳng định nhân quả.

![Trợ lý AI trả lời kèm biểu đồ](images/tro-ly-xu-huong.png)

![Phân tích nguyên nhân cảnh báo](images/canh-bao-giai-thich.png)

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
| Busuu | Quốc tế | 475 | **41,1** | 77,1 | 4,47 | 13,7 |
| Memrise | Quốc tế | 117 (mẫu nhỏ) | 36,8 | 68,6 | 3,76 | 20,5 |
| Quizlet | Quốc tế | 889 | 31,2 | 68,2 | 3,89 | 28,9 |
| Vuihoc | Trong nước | 1.095 | **8,7** | 56,2 | 3,36 | 41,3 |
| Duolingo | Quốc tế | 5.922 | 5,5 | 72,6 | 4,20 | 30,0 |
| Monkey Junior | Trong nước | 180 (mẫu nhỏ) | −6,1 | 48,7 | 3,06 | 50,0 |
| ELSA Speak | Trong nước | 1.160 | −8,1 | 49,7 | 3,21 | 49,1 |
| Khan Academy | Quốc tế | 547 | −8,8 | 43,3 | 2,59 | 40,8 |
| HOCMAI | Trong nước | 136 (mẫu nhỏ) | **−50,7** | 21,1 | 1,63 | 63,2 |

**Xu hướng SI theo nửa năm** của 3 nền tảng chính cho dự báo:

| Nền tảng | 11/24–04/25 | 05/25–10/25 | 11/25–04/26 | 05/26–10/26 |
|---|---|---|---|---|
| ELSA Speak | −5,8 | −27,0 | −28,9 | **+5,9** |
| Quizlet | 44,5 | 51,3 | 40,3 | **22,6** |
| Vuihoc | 7,1 | −4,0 | 16,5 | 2,7 |

**Trả lời:**
- Ba nền tảng có SI cao nhất đều thuộc nhóm quốc tế. **Busuu** đứng đầu (SI 41,1) nhưng mẫu chỉ 475 đánh giá; trong các nền tảng có trên 800 đánh giá, **Quizlet** dẫn đầu (SI 31,2). Không phải mọi nền tảng quốc tế đều hơn: Duolingo (5,5) và Khan Academy (−8,8) thấp hơn Vuihoc.
- Trong nước, **Vuihoc** tốt nhất (SI 8,7) và **HOCMAI** kém nhất (SI −50,7, mẫu nhỏ).
- **ELSA Speak** đã phục hồi: SI từ khoảng −29 lên +5,9 trong nửa năm gần nhất.
- **Quizlet** đi xuống: SI từ 51,3 xuống 22,6. Đây là tín hiệu cần theo dõi.

### Q2. Khía cạnh nào gây phản hồi tiêu cực nhiều nhất?

Đầu ra M2 trên toàn kho (04/12/2026, sau khi lọc YouTube):

| Khía cạnh | Lượt nhắc | Lượt dự đoán tiêu cực | Tỷ lệ |
|---|---:|---:|---:|
| Customer Service (CSKH) | 738 | 716 | 97,02% |
| Technical (Kỹ thuật) | 6.764 | 6.225 | 92,03% |
| Pricing (Giá) | 3.587 | 2.509 | 69,95% |
| Academic (Học thuật) | 13.153 | 2.064 | 15,69% |

**Trả lời:** xét **số lượt** phàn nàn, Kỹ thuật đứng đầu (6.225 lượt dự đoán tiêu cực), tiếp theo là Giá (2.509). Học thuật được nhắc nhiều nhất nhưng chủ yếu không tiêu cực. **Không xếp hạng theo tỷ lệ** giữa CSKH, Kỹ thuật và các khía cạnh còn lại, vì M2 gán tiêu cực phần lớn các câu không tiêu cực của CSKH và Kỹ thuật (mục 6.2); số lượt của Kỹ thuật vì vậy cũng cao hơn thực tế. Các tỷ lệ không chứng minh quan hệ nhân quả.

### Q3. Mỗi nền tảng mạnh và yếu ở khía cạnh nào so với đối thủ?

Tỷ lệ dự đoán tiêu cực theo nền tảng × khía cạnh, trong ngoặc là số lượt nhắc (SQL ở Phụ lục A):

| Nền tảng | Academic | Pricing | Technical | Customer Service |
|---|---:|---:|---:|---:|
| Busuu | 6,18% (1.684) | 53,73% (456) | 87,88% (264) | 96,97% (33) |
| Memrise | 8,68% (1.406) | 58,87% (248) | 87,22% (360) | 100,00% (20) |
| Quizlet | 10,52% (1.369) | 70,72% (601) | 83,02% (642) | 94,12% (51) |
| MONKEY | 16,29% (847) | 90,24% (328) | 95,79% (712) | 100,00% (88) |
| DUOLINGO | 18,03% (4.066) | 65,66% (629) | 90,24% (1.485) | 98,33% (60) |
| Khan Academy | 19,23% (905) | 38,10% (84) | 94,06% (286) | 100,00% (10) |
| HOCMAI | 20,24% (840) | 56,37% (259) | 91,91% (1.014) | 96,77% (62) |
| ELSA Speak | 22,99% (931) | 85,59% (666) | 96,19% (1.051) | 97,62% (126) |
| VUIHOC | 23,98% (1.105) | 74,68% (316) | 96,00% (950) | 95,83% (288) |

**Trả lời, theo cột Học thuật (đủ tin cậy):** Busuu (6,18%), Memrise (8,68%) và Quizlet (10,52%) được chê về nội dung học ít nhất; VUIHOC (23,98%), ELSA Speak (22,99%) và HOCMAI (20,24%) bị chê nhiều nhất. **Giá (đọc thận trọng):** MONKEY (90,24%) và ELSA Speak (85,59%) có tỷ lệ phàn nàn cao nhất, Khan Academy thấp nhất (38,10%, chỉ 84 lượt). Cột Kỹ thuật và CSKH chỉ để tham khảo, **không dùng để xếp hạng**. Đây là đầu ra mô hình trên mẫu thu thập được, không phải đánh giá chất lượng tổng thể của ứng dụng.

### Q4. Cảm xúc thay đổi thế nào sau cập nhật, khuyến mãi, mùa thi?

So sánh SI trong **30 ngày trước và 30 ngày từ ngày diễn ra** mỗi sự kiện (sự kiện chung tính trên mọi nền tảng). Chỉ tính sự kiện có ít nhất 20 đánh giá ở mỗi bên. Đo ngày 04/12/2026.

| Loại sự kiện | Số sự kiện đủ dữ liệu | Thay đổi SI trung bình | Ghi chú |
|---|---|---|---|
| Bản cập nhật | 275 | +1,0 | 68 bản làm SI giảm từ 10 điểm trở lên; 81 bản làm SI tăng từ 10 điểm trở lên |
| Khuyến mãi | 31 | −0,7 | Số đánh giá tăng trung bình 23 bản |
| Mùa thi | 2 | −0,8 | Số đánh giá tăng mạnh (trung bình +309 bản); chỉ có 2 sự kiện nên chưa kết luận được |

5 bản cập nhật có SI giảm mạnh nhất từ 2024 đến nay:

| Nền tảng | Ngày | SI trước → sau | Thay đổi |
|---|---|---|---|
| Khan Academy | 27/08/2024 | 66,7 → 4,3 | −62,3 |
| Vuihoc | 14/06/2024 | 39,5 → −18,8 | −58,3 |
| ELSA Speak | 02/10/2025 | 16,3 → −38,2 | −54,6 |
| Vuihoc | 04/03/2024 | 47,7 → 7,2 | −40,5 |
| Vuihoc | 01/06/2024 | 37,4 → 0,0 | −37,4 |

**Trả lời:**
- Tính trung bình thì bản cập nhật **không** làm thay đổi cảm xúc (+1,0), nhưng ảnh hưởng **rất khác nhau giữa các bản**: khoảng 1/4 số bản làm SI giảm từ 10 điểm trở lên.
- Vì vậy cảnh báo phải theo dõi **từng bản phát hành**, không theo trung bình.
- Cụm 3 bản của Vuihoc giai đoạn 03–06/2024 cho thấy chất lượng phát hành của Vuihoc trong giai đoạn đó có vấn đề.
- Khuyến mãi gần như không làm thay đổi cảm xúc.

⚠️ **Giới hạn:** ngày của bản cập nhật là ngày phiên bản **lần đầu xuất hiện trong đánh giá**, không phải ngày phát hành chính thức. Phép so sánh đã gồm cả các sự kiện cập nhật đang ở trạng thái "cần kiểm tra" (285 trên 286 dòng) (`docs/ra_soat_dim_event.md`).

### Q5. Khi nào cần can thiệp, và kỳ tới xu hướng ra sao?

**Dự báo tháng 12/2026 của M3** (`dw.fact_forecast`, khoảng tin cậy trong ngoặc):

| Nền tảng | SI dự báo | Tỷ lệ tiêu cực dự báo |
|---|---|---|
| Busuu | 48,7 [12,8; 84,6] | 14% [0%; 32%] |
| Quizlet | 16,7 [−19,3; 52,6] | 36% [18%; 54%] |
| ELSA Speak | 29,1 [−6,8; 65,0] | 30% [13%; 48%] |
| Vuihoc | 12,4 [−23,5; 48,3] | 39% [22%; 57%] |

**Can thiệp:** cảnh báo được sinh khi tỷ lệ tiêu cực vượt ngưỡng trung bình 8 kỳ gần nhất cộng 2 độ lệch chuẩn (quy tắc N4), hoặc khi dự báo giảm quá mức cho phép. Mỗi cảnh báo được ghi vào `dw.fact_alert` kèm khuyến nghị và bộ phận phụ trách, rồi gửi email qua n8n. Admin xử lý trên trang Cảnh báo theo quy trình Mới → Đang xử lý → Đã xử lý; hệ thống lưu người xử lý, thời điểm xử lý xong và ghi chú kết quả (migration 0014), từ đó tính thời gian phản hồi cảnh báo. Ngoài quy tắc N4 còn ba quy tắc theo tháng (tỷ lệ tiêu cực theo khía cạnh, dự báo giảm, mất tỷ trọng trong nhóm). Ngày 04/12/2026 có 3 cảnh báo đang mở (mục 8.1); quy tắc N4 chưa báo kỳ nào trong 28 ngày gần đây.

**Trả lời:**
- M3 dự báo ELSA Speak giảm so với tháng 11 (48,8 xuống 29,1) và Busuu cũng giảm (62,5 xuống 48,7); tháng 11 của hai nền tảng cao bất thường so với chuỗi nên một phần là dự báo quay về mức quen thuộc. Quizlet (16,7) và Vuihoc (12,4) thấp hơn mức tháng 11 thực tế.
- Khoảng tin cậy còn **rất rộng** (khoảng ±37 điểm SI), vì chuỗi dữ liệu tháng ngắn. Dự báo nên dùng để **định hướng**, không dùng để ra quyết định một mình.

**Phạm vi dự báo.** M3 chỉ dự báo nền tảng có từ 24 tháng đủ 30 đánh giá; DUOLINGO và Khan Academy chưa đủ. Một số nền tảng khác có chuỗi dừng sớm hơn (HOCMAI, Memrise, MONKEY) nên dự báo mới nhất là của tháng cũ. Chạy `python src/ml/forecast/m3_forecast.py write` để dự báo lại từ các tháng đã kết thúc; vòng đêm tự chạy khi sang tháng mới.

Biểu đồ dự báo kèm giá trị thực tế ở trang Xu hướng:

![Dự báo và thực tế](images/xu-huong.png)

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

### 8.1. Khuyến nghị tự sinh

`src/bi/recommend/generate_recommendations.py` chạy sau bước cảnh báo trong vòng đêm, ghi `dw.fact_recommendation` từ ba nguồn: cảnh báo chưa xử lý, dự báo M3 giảm từ 10 điểm, và khía cạnh đáng xử lý nhất của mỗi nền tảng (M2). Không dùng LLM; mọi số truy được ở cột `so_lieu`. Điểm ưu tiên = 100 × tác động × khẩn cấp × tin cậy (công thức ở `docs/kpi_bhi.md`). Website hiện ở trang Tổng quan, API `GET /api/v1/recommendations`.

Kết quả ngày 04/12/2026:

| Điểm | Nguồn | Phát hiện | Bộ phận |
|---:|---|---|---|
| 65,3 | Cảnh báo | ELSA Speak: M3 dự báo Sentiment Index tháng 12/2026 giảm 19,7 điểm, ngưỡng 15 | Marketing và Kinh doanh |
| 52,3 | Cảnh báo | Quizlet: tỷ trọng đánh giá trong nhóm giảm 11,5 điểm phần trăm trong tháng 10/2026, ngưỡng 10 | Đội kỹ thuật |
| 48,0 | Cảnh báo | Khan Academy: tỷ lệ tiêu cực khía cạnh Học thuật 55,0% trong tháng 10/2026, ngưỡng 50% | Product Manager |
| 21,1 | Dự báo M3 | ELSA Speak: Sentiment Index tháng 12/2026 dự báo 29,1, thấp hơn 19,7 điểm so với tháng 11 | Ban điều hành |
| 14,8 | Dự báo M3 | Busuu: Sentiment Index tháng 12/2026 dự báo 48,7, thấp hơn 13,8 điểm so với tháng 11 | Ban điều hành |
| 10,7 | Khía cạnh | VUIHOC: Học thuật bị chê 8/22 lượt nhắc (36,4%) tháng 11/2026, tăng 9,8 điểm (mẫu nhỏ) | Product Manager |
| 9,5 | Khía cạnh | DUOLINGO: Học thuật bị chê 169/914 lượt nhắc (18,5%) tháng 11/2026 | Product Manager |

### 8.2. Sáu khuyến nghị tổng hợp của nhóm

Theo mẫu "phát hiện, số liệu, ai làm, làm gì", rút từ mục 7 và cảnh báo:

1. **Quizlet:** SI giảm từ 51,3 xuống 22,6 trong năm, trong khi nội dung học ít bị chê (Học thuật 10,52% tiêu cực trên 1.369 lượt). Product Manager rà nhóm phàn nàn về Giá (70,72% trên 601 lượt) và đọc mẫu đánh giá Kỹ thuật (642 lượt nhắc) để tìm nguyên nhân.
2. **Vuihoc và ELSA:** đặt cổng kiểm tra trước phát hành, vì nhiều bản cập nhật làm SI giảm hơn 35 điểm trong 30 ngày.
3. **Đọc các đánh giá sao cao nhưng nội dung tiêu cực:** 1.569 đánh giá này dễ bị bỏ sót nếu chỉ theo dõi số sao.
4. **HOCMAI:** SI −50,7 và ứng dụng iOS đã ngừng phát hành (mục 9), cần đánh giá lại kênh di động.
5. **Khan Academy, nội dung học:** tháng 10/2026 có 22/40 lượt nhắc Học thuật bị dự đoán tiêu cực (55%), so với mức chung 19,23% của nền tảng. Bộ phận học liệu đọc các đánh giá tháng 10 để xác định bài hoặc tính năng bị phàn nàn (mẫu nhỏ, cần đọc trực tiếp trước khi kết luận).
6. **Quizlet, mất tỷ trọng:** tỷ trọng đánh giá trong nhóm tháng 10/2026 giảm 11,5 điểm phần trăm so với trung bình 3 tháng trước (ngưỡng 10). Marketing và Kinh doanh so sánh khuyến mãi, tính năng mới của đối thủ cùng nhóm và cân nhắc chiến dịch kích hoạt lại người học.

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
- M3 mới nhỉnh hơn baseline trung bình trượt rất ít; khoảng tin cậy rộng.
- **Dữ liệu YouTube vẫn còn nhiễu.** Bộ lọc theo tiêu đề và tên kênh (mục 4.4) bỏ được video lạc đề nhưng không phân biệt được bình luận nói về sản phẩm với bình luận nói về nội dung video: video giải trí có nhắc tên ứng dụng, hay video bài giảng trên kênh chính thức (ví dụ video khoa học của HOCMAI), vẫn được tính. Ngược lại, video có bàn về nền tảng nhưng tiêu đề không nêu tên (video tổng hợp nhiều ứng dụng) bị bỏ. Khi so sánh chất lượng sản phẩm nên đối chiếu thêm số liệu chỉ từ kho ứng dụng.
- Tập huấn luyện nhãn LLM của M1 có 16 dòng lấy từ video lạc đề; mô hình không huấn luyện lại sau khi lọc.
- Ngày cập nhật ứng dụng được suy từ đánh giá, chưa đối chiếu với ngày phát hành chính thức.
- Duolingo nhiều đánh giá mỗi ngày nên dữ liệu chỉ phủ vài tuần gần nhất mỗi lần thu.
- Báo chí quá thưa để kết luận về "lệch pha báo chí và người học".
- **M1 chưa đạt chỉ tiêu tối thiểu macro-F1 0,70 trên nhãn người** (đạt 0,677). M1 học từ nhãn LLM nên khớp LLM (0,86) hơn khớp người. Mọi chỉ số dựa trên nhãn M1 (SI, BHI, lệch pha, cảnh báo) mang sai số này.
- **E2 không chứng minh quan hệ nhân quả.** Phần lớn sự kiện là ngày sale chung áp cho mọi nền tảng. Chỉ có 2 cặp cập nhật ứng dụng, và ngày rollout chưa xác minh.
- **Chatbot tầng 2 phụ thuộc gói LLM miễn phí.** Khi chạy thử, Gemini nhiều lần quá tải (503) và Groq hết hạn mức (429) sau vài câu. Lúc đó chatbot trả lời bằng tầng 1, đúng số liệu nhưng kém linh hoạt. Bộ kiểm tra số chặn câu trả lời có số không truy được về kết quả công cụ, nhưng không bắt được câu so sánh sai bằng lời (không có con số).
- **Dữ liệu DUOLINGO quý 3/2026 thiếu số sao**, nên không tính được BHI cho kỳ này (SI vẫn có). Cần rà lại nguồn của các đánh giá này.
- **Cảnh báo còn ít.** Quy tắc kỳ hai tuần không báo kỳ nào trong 28 ngày gần đây; cảnh báo hiện có đến từ quy tắc theo tháng. Chưa có backtest cho thấy quy tắc bắt được biến động trong quá khứ (việc nâng cấp I3).
- **M2 nhận ra khía cạnh khá tốt nhưng yếu ở sắc thái** của Kỹ thuật và CSKH (gán tiêu cực 86% và 89% số câu không tiêu cực trong tập đối chiếu), do dữ liệu huấn luyện từ nhãn LLM lệch hẳn về tiêu cực ở hai khía cạnh này. Công cụ hỏi theo khía cạnh của trợ lý trả kèm lưu ý này.
- **Khuyến nghị và yếu tố tác động** dựa trên nhãn M1, M2 nên mang sai số của hai mô hình; hệ số tác động là tương quan.
- **M4 chỉ gợi ý chủ đề:** silhouette 0,0556, gần một nửa đánh giá rơi vào cụm tiêu cực chung và 28% đánh giá quá ngắn để gom; mã cụm có thể đổi khi dữ liệu đổi (mục 6.7).
- **KPI-07 có cỡ mẫu nhỏ:** chỉ 15 cặp nền tảng × tháng có từ 3 bài báo, phần lớn là DUOLINGO (mục 6.8).
- **Phản hồi 👍/👎 cho nhãn AI mới bắt đầu thu**, chưa đủ để đánh giá lại mô hình.

- **Dashboard** nhúng bằng guest token nên người xem không đổi được cấu trúc biểu đồ; một số biểu đồ chỉ đủ dữ liệu cho nền tảng lớn.
- **Website** chỉ mở trên máy cục bộ (127.0.0.1), chưa triển khai ra mạng ngoài.
- **dbt và Soda Core chưa nằm trong image `etl-runner`**, nên vòng chạy đêm trong Docker bỏ qua hai bước này; các view `dw_marts` chưa được dashboard nào dùng (mục 4.5).
- **Từ khóa tiêu cực** tách từ tự động nên còn cụm chồng nhau hoặc ít nghĩa.

---

## 11. Hướng dẫn sử dụng

### 11.1. Khởi động

```bash
cd nhom03-65httt
cp .env.example .env      # điền mật khẩu
docker compose --profile bi --profile automation up -d --build
```

Chép mô hình vào `models/` (xem `models/README.md`). Website ở http://localhost:3000, Superset http://localhost:8088, n8n http://localhost:5678, hộp thư thử http://localhost:8025.

### 11.2. Đăng nhập và vai trò

| Vai trò | Tài khoản | Quyền |
|---|---|---|
| Quản trị viên | `AUTH_ADMIN_USER` trong `.env`, hoặc tài khoản được nâng quyền | Mọi trang, cập nhật dữ liệu, nguồn, sự kiện, người dùng, đổi trạng thái cảnh báo |
| Người xem | `AUTH_VIEWER_USER`, hoặc tự đăng ký ở `/dang-ky` | Mọi trang phân tích, dashboard, trợ lý, theo dõi nền tảng |

### 11.3. Các trang chính

| Trang | Cách dùng |
|---|---|
| Tổng quan | Xem KPI, BHI, khuyến nghị; nút **Xuất PDF** |
| So sánh nền tảng | Lọc nhóm; chọn tối đa 3 nền tảng để so trên biểu đồ radar |
| Phân tích khía cạnh | Xem bản đồ cảm xúc; nhập một câu vào ô thử mô hình |
| Xu hướng và dự báo | Chọn nền tảng, chỉ số; xem dự báo, kỳ bất thường, mức quan tâm |
| Dashboard Superset | Chọn một trong 6 tab; dùng bộ lọc bên trái |
| Trợ lý AI | Hỏi bằng tiếng Việt; mở "Xem câu SQL" nếu trợ lý tự viết truy vấn |
| Review Explorer | Lọc đánh giá; sao chép địa chỉ để gửi đúng bộ lọc; bấm 👍 / 👎 cho nhãn AI |
| Cảnh báo | Xem cảnh báo và hành động đề xuất; Admin đổi trạng thái |
| Nền tảng theo dõi | Chọn nền tảng và mức cảnh báo muốn nhận |
| Quản trị | **Cập nhật dữ liệu ngay**, bật tắt nguồn, nhật ký, sự kiện, người dùng |

### 11.4. Cập nhật dữ liệu

- Tự động: n8n chạy lúc 02:00; máy tắt lúc đó thì khi bật lại trong ngày sẽ tự chạy bù.
- Bằng tay: trang Quản trị, nút **Cập nhật dữ liệu ngay**; hoặc `python src/etl/run_pipeline.py --with-context`.
- Nguồn tự động lỗi: nhập CSV hoặc Excel, xem `docs/nhap_du_lieu_du_phong.md`.
- Bản tin tuần qua email: bật bằng `python src/etl/workflows/setup_n8n.py --activate digest`.

Ảnh các trang ở `README.md`.

---

## 12. Đối chiếu chỉ tiêu định lượng (đề cương mục 13)

Đo trên kho thật ngày 01/12/2026, trước khi lọc YouTube (mục 4.4), trừ dòng ghi ngày khác. Câu SQL kiểm tra ở cuối mục. Cột "Mức đạt" so với ba mức của đề cương: tối thiểu, mục tiêu, mở rộng.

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
| Dự báo so với baseline (MAE) | Báo cáo trung thực | Tốt hơn baseline | Tốt hơn có ý nghĩa | SI: M3 **13,58** so với trung bình trượt 3 kỳ 13,87; chênh lệch nhỏ trên 129 điểm kiểm định (04/12) | Tối thiểu |
| Pipeline tự chạy liên tục | 3 ngày | 7 ngày | 14 ngày | **8 ngày liên tiếp** (25/11 đến 02/12); đứt ngày 03/12 do máy tắt, chạy lại từ 04/12 | Mục tiêu |
| Dashboard nhúng vào website | 4 | 6 | 6 kèm phân quyền chi tiết | **6** dashboard đều có biểu đồ, nhúng bằng guest token | Mục tiêu |
| Chatbot trả lời đúng bộ 10 câu mẫu | 6/10 | 8/10 | 10/10 | **10/10** ở cả tầng 1 và tầng 2 (04/12, xem ghi chú) | Mở rộng |

**Ghi chú:**
- **Chatbot.** Chấm bằng `src/backend/eval/cham_d8.py`, đáp án lấy bằng SQL lúc chấm. Lần chấm đầu bộ chấm tự động cho tầng 1 8/10 và tầng 2 9/10: một câu bị chấm oan (câu so sánh), một câu là lỗi thật của chatbot (nêu số hai nhóm nhưng không kết luận), đã sửa rồi chấm lại. Bộ câu nhỏ và đã dùng để sửa lỗi nên không đại diện cho câu hỏi bất kỳ. Tầng 2 phụ thuộc gói LLM miễn phí; khi lỗi thì lùi về tầng 1.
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
