# EduVision BI

**Hệ thống phân tích trải nghiệm người học và cạnh tranh giữa các nền tảng E-learning**

Nhóm 03, lớp 65HTTT · Học phần Hệ thống kinh doanh thông minh · GVHD ThS. Đỗ Oanh Cường

EduVision BI tự động thu thập đánh giá công khai về **9 nền tảng học trực tuyến**, chấm cảm xúc và khía cạnh bằng mô hình học sâu tiếng Việt, tổng hợp vào kho dữ liệu, dự báo xu hướng, sinh cảnh báo kèm khuyến nghị, và trình bày qua website, dashboard Apache Superset cùng trợ lý AI.

![Trang tổng quan](docs/images/tong-quan.png)

## Mục lục

- [Bài toán](#bài-toán)
- [Chức năng](#chức-năng)
- [Tính năng mới](#tính-năng-mới)
- [Dữ liệu đã thu thập](#dữ-liệu-đã-thu-thập)
- [Mô hình AI](#mô-hình-ai)
- [Giao diện](#giao-diện)
- [Dashboard](#dashboard)
- [Kiến trúc](#kiến-trúc)
- [Cài đặt và chạy](#cài-đặt-và-chạy)
- [Kiểm thử](#kiểm-thử)
- [Cấu trúc thư mục](#cấu-trúc-thư-mục)
- [Hạn chế](#hạn-chế)
- [Nhóm thực hiện](#nhóm-thực-hiện)

## Bài toán

Phản hồi của học viên nằm rải rác trên kho ứng dụng, YouTube và báo chí, phần lớn là văn bản tự do. Hệ thống trả lời sáu câu hỏi kinh doanh:

| Mã | Câu hỏi |
|---|---|
| Q1 | Sức khỏe thương hiệu của từng nền tảng đang thế nào? |
| Q2 | Khía cạnh nào gây phản hồi tiêu cực nhiều nhất? |
| Q3 | Mỗi nền tảng mạnh, yếu ở khía cạnh nào so với đối thủ? |
| Q4 | Cảm xúc thay đổi ra sao sau cập nhật, khuyến mãi, mùa thi? |
| Q5 | Tháng tới cảm xúc sẽ đi về đâu, có bất thường không? |
| Q6 | Số sao có phản ánh đúng nội dung đánh giá không? |

Câu trả lời kèm số liệu ở [báo cáo kỹ thuật](docs/bao_cao_ky_thuat.md), bản PDF ở [docs/baocao_doan.pdf](docs/baocao_doan.pdf).

**9 nền tảng theo dõi**

| Nhóm | Nền tảng |
|---|---|
| Trong nước | ELSA Speak, VUIHOC, HOCMAI, MONKEY |
| Quốc tế | DUOLINGO, Busuu, Khan Academy, Memrise, Quizlet |

## Chức năng

### Cho mọi người dùng

| Trang | Làm được gì |
|---|---|
| **Tổng quan** | KPI, chỉ số sức khỏe thương hiệu (BHI), diễn biến cảm xúc theo tháng, xếp hạng nền tảng, **khuyến nghị tự sinh**, xuất PDF |
| **So sánh nền tảng** | Lọc theo nhóm, bảng xếp hạng, biểu đồ radar cho tối đa 3 nền tảng |
| **Phân tích khía cạnh** | Bản đồ cảm xúc theo Kỹ thuật, Học thuật, Chăm sóc khách hàng, Giá; thử mô hình với câu bất kỳ |
| **Xu hướng và dự báo** | Dự báo tháng kế tiếp kèm khoảng tin cậy, đánh dấu kỳ bất thường, mức quan tâm Google Trends và Wikipedia |
| **Dashboard** | 6 dashboard Apache Superset nhúng bằng guest token |
| **Trợ lý AI** | Hỏi bằng tiếng Việt; mô hình ngôn ngữ gọi công cụ truy vấn kho hoặc viết câu SQL chỉ đọc (xem được câu SQL), số trong câu trả lời được đối chiếu với dữ liệu, **kèm biểu đồ** khi hỏi xếp hạng, xu hướng, chủ đề; bộ 10 câu mẫu đạt 10/10 |
| **Review Explorer** | Lọc theo nền tảng, nguồn, cảm xúc, khía cạnh, số sao, ngôn ngữ, phiên bản, ngày; bộ lọc nằm trên địa chỉ trang; **phản hồi 👍 / 👎 cho nhãn AI** |
| **Cảnh báo** | Cảnh báo tự sinh kèm hành động đề xuất và bộ phận phụ trách, gửi email; nút **Vì sao?** phân tích nguyên nhân |
| **Nền tảng theo dõi** | Chọn nền tảng quan tâm và mức cảnh báo muốn nhận |

### Cho quản trị viên

- Chạy **cập nhật dữ liệu ngay** (qua n8n) và xem trạng thái vòng chạy
- Bật, tắt từng nguồn thu thập của từng nền tảng
- Xem nhật ký ETL, quản lý bảng sự kiện
- Quản lý tài khoản: vai trò, khóa, đặt lại mật khẩu
- Xử lý cảnh báo: nhận việc, ghi kết quả; hệ thống lưu người xử lý, thời điểm và tính thời gian phản hồi

### Kết nối thêm

- **Bản tin tuần** qua email (n8n)
- **Máy chủ MCP** cho ứng dụng AI khác gọi công cụ truy vấn kho ([hướng dẫn](docs/mcp.md))

### Tự động hằng đêm

Thu thập → làm sạch → nạp kho → chấm cảm xúc (M1) và khía cạnh (M2) → tổng hợp chỉ số → dự báo (M3) → phát hiện bất thường và cảnh báo → trích từ khóa tiêu cực → tính yếu tố tác động → sinh khuyến nghị → kiểm tra chất lượng. Nếu máy tắt đúng giờ chạy, hệ thống tự chạy bù khi bật lại trong ngày.

## Tính năng mới

Ảnh chụp trên hệ thống chạy bằng Docker Compose với dữ liệu thật, ngày 10/12/2026.

### Trợ lý AI trả lời kèm biểu đồ

Hỏi bằng tiếng Việt, trợ lý gọi công cụ truy vấn kho và vẽ biểu đồ từ đúng số liệu công cụ trả về. Dưới mỗi câu trả lời ghi rõ công cụ đã dùng.

| Xu hướng theo tháng (biểu đồ đường) | Chủ đề bị phàn nàn nhiều nhất (M4, biểu đồ cột) |
|---|---|
| ![Trợ lý AI vẽ xu hướng của DUOLINGO](docs/images/tro-ly-xu-huong.png) | ![Trợ lý AI vẽ chủ đề tiêu cực](docs/images/tro-ly-chu-de.png) |

![Trợ lý AI trên trang web](docs/images/tro-ly-man-hinh.png)

Câu hỏi xếp hạng cho biểu đồ cột so sánh các nền tảng (ảnh ở mục [Giao diện](#giao-diện)).

### Cảnh báo tự động và email qua n8n

Hệ thống tự phát hiện bất thường, sinh khuyến nghị vào `dw.fact_alert`, rồi n8n gửi email cảnh báo (mỗi 15 phút) tới hộp thư thử Mailpit.

![Trang Cảnh báo và khuyến nghị](docs/images/canh-bao.png)

![Email cảnh báo trong Mailpit](docs/images/email-canh-bao.png)

Các workflow trên n8n:

![Danh sách workflow trên n8n](docs/images/n8n.png)

**Workflow gửi email cảnh báo** (mỗi 15 phút: lấy cảnh báo chưa gửi → gộp thành một email → gửi → đánh dấu đã gửi):

![Workflow email cảnh báo trên n8n](docs/images/n8n-email-canh-bao.png)

**Workflow ETL hằng ngày** (02:00: gọi etl-runner → chờ chạy xong → báo email nếu lỗi):

![Workflow ETL hằng ngày trên n8n](docs/images/n8n-etl-hang-ngay.png)

### Vì sao có cảnh báo này?

Nút **Vì sao? Phân tích nguyên nhân** so 30 ngày đến ngày phát hiện với 90 ngày trước đó, chỉ ra khía cạnh tăng tiêu cực mạnh nhất và trích đánh giá mẫu. Đây là tương quan để gợi ý rà soát, không khẳng định nhân quả.

![Giải thích nguyên nhân cảnh báo](docs/images/canh-bao-giai-thich.png)

![Trang Cảnh báo với phần phân tích nguyên nhân](docs/images/canh-bao-nguyen-nhan.png)

### Ghi nhận xử lý cảnh báo

Quản trị viên chuyển cảnh báo qua ba bước **Mới → Đang xử lý → Đã xử lý**. Khi hoàn tất, nhập ghi chú kết quả; hệ thống lưu người xử lý, thời điểm và thời gian phản hồi.

| 1. Nhập kết quả | 2. Kết quả đã lưu |
|---|---|
| ![Nhập ghi chú xử lý](docs/images/canh-bao-ghi-chu.png) | ![Kết quả xử lý](docs/images/canh-bao-ket-qua.png) |

### Máy chủ MCP

Ứng dụng AI hỗ trợ MCP (ví dụ Claude Desktop) gọi được 13 công cụ truy vấn kho, chỉ đọc. MCP không có giao diện riêng: nó trả số liệu, việc trình bày thành chữ hay biểu đồ do ứng dụng gọi đảm nhận. Ví dụ gọi công cụ xếp hạng:

```bash
printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"rank_platforms","arguments":{"metric":"sentiment_index"}}}' \
  | docker exec -i eduvision-api python -m app.mcp_server
```

Kết quả trả về (rút gọn, kỳ 11/2026):

| Nền tảng | Số đánh giá | Sentiment Index | Tỷ lệ tiêu cực | BHI |
|---|---:|---:|---:|---:|
| Busuu | 32 | 62,5 | 6,2% | 83,39 |
| ELSA Speak | 84 | 48,81 | 19,1% | 75,37 |
| DUOLINGO | 2.737 | 35,37 | 25,4% | 72,01 |
| Quizlet | 42 | 21,43 | 35,7% | 63,19 |
| VUIHOC | 68 | 17,65 | 36,8% | 62,46 |

Cách nối và giới hạn an toàn: [hướng dẫn MCP](docs/mcp.md).

### dbt và Soda Core

Lớp kiểm thử bổ sung trên kho, không thay thế ETL: [dbt](src/dbt_dw/README.md) tạo 4 view ở schema `dw_marts` kèm 15 kiểm thử; [Soda Core](src/etl/quality/soda/README.md) chạy 17 kiểm tra chất lượng. Cả hai là tùy chọn, chạy từ máy phát triển.

## Dữ liệu đã thu thập

Số đo trên kho ngày **04/12/2026**. Kho tăng thêm sau mỗi vòng chạy.

**41.956 đánh giá** (24.271 tiếng Việt), từ tháng 10/2011 đến 03/12/2026. Bình luận YouTube thuộc video lạc đề đã được lọc bỏ ([báo cáo mục 4.4](docs/bao_cao_ky_thuat.md)).

| Nền tảng | Google Play | App Store | YouTube | Tổng | Tiếng Việt |
|---|---:|---:|---:|---:|---:|
| DUOLINGO | 3.823 | 814 | 7.706 | **12.343** | 6.600 |
| Quizlet | 3.014 | 505 | 1.046 | **4.565** | 2.684 |
| Busuu | 2.085 | 505 | 1.806 | **4.396** | 1.452 |
| Memrise | 3.005 | 500 | 615 | **4.120** | 2.119 |
| ELSA Speak | 3.050 | 513 | 438 | **4.001** | 2.691 |
| VUIHOC | 3.043 | 431 | 342 | **3.816** | 2.928 |
| MONKEY | 3.007 | 501 | 2 | **3.510** | 2.447 |
| HOCMAI | 2.453 | 169 | 534 | **3.156** | 2.581 |
| Khan Academy | 876 | 176 | 997 | **2.049** | 769 |

**Dữ liệu bổ trợ**

| Dữ liệu | Số lượng | Dùng cho |
|---|---:|---|
| Bài báo (RSS) | 457 bài thu thập, 130 bài liên quan đã chấm cảm xúc | Tín hiệu truyền thông |
| Google Trends | 864 dòng nền tảng × tháng | Mức quan tâm |
| Lượt xem Wikipedia | 713 dòng (6 nền tảng có bài) | Mức quan tâm |
| Phiên bản ứng dụng | 177 | Phân tích theo phiên bản |
| Sự kiện (cập nhật, khuyến mãi, mùa thi, sự cố) | 320 | Phân tích biến động |
| Tập vàng do 5 người gán | 1.144 đánh giá, độ đồng thuận κ = 0,789 | Đánh giá mô hình |

Nguồn thu thập: Google Play, App Store, YouTube Data API, báo chí RSS, Google Trends, Wikimedia Pageviews, thông tin ứng dụng. Định danh tác giả được băm, email và số điện thoại được che. Chi tiết về điều khoản và giới hạn ở [đạo đức và pháp lý](docs/dao_duc_phap_ly.md).

> Dữ liệu thô và trọng số mô hình **không nằm trong kho mã** (kho công khai).

## Mô hình AI

| Mô hình | Nhiệm vụ | Kết quả | So với mô hình nền |
|---|---|---|---|
| **M1** PhoBERT | Cảm xúc 3 lớp | macro-F1 **0,677** trên nhãn người | TF-IDF: 0,659; LLM zero-shot: 0,751 |
| **M2** PhoBERT ABSA | Nhận diện 4 khía cạnh và cảm xúc | macro-F1 nhận diện **0,802** | Từ khóa: 0,503 |
| **M3** Hồi quy Ridge | Dự báo Sentiment Index tháng tới | MAE **13,58** | Trung bình trượt 3 kỳ: 13,87 |
| Bất thường | Tỷ lệ tiêu cực tăng đột biến | Quy tắc thống kê | |
| Yếu tố tác động | Khía cạnh nào kéo chỉ số xuống | Hồi quy có khoảng tin cậy bootstrap | |

Kết quả phân tích khía cạnh: 24.242 lượt khía cạnh trên 21.679 đánh giá.

| Thử nghiệm E1 (M1 cảm xúc) | Thử nghiệm M2 (ABSA) | Thử nghiệm E4 (M3 dự báo) |
|---|---|---|
| ![E1 M1 cảm xúc](docs/th5/hinh/30_e1_m1_cam_xuc.png) | ![M2 ABSA](docs/th5/hinh/31_m2_absa.png) | ![E4 M3 dự báo](docs/th5/hinh/32_e4_m3_du_bao.png) |

## Giao diện

| Đăng nhập | So sánh nền tảng |
|---|---|
| ![Đăng nhập](docs/images/dang-nhap.png) | ![So sánh nền tảng](docs/images/so-sanh.png) |

| Phân tích khía cạnh | Xu hướng và dự báo |
|---|---|
| ![Phân tích khía cạnh](docs/images/khia-canh.png) | ![Xu hướng và dự báo](docs/images/xu-huong.png) |

| Trợ lý AI | Review Explorer |
|---|---|
| ![Trợ lý AI](docs/images/tro-ly.png) | ![Review Explorer](docs/images/review-explorer.png) |

| Cảnh báo và khuyến nghị | Quản trị |
|---|---|
| ![Cảnh báo](docs/images/canh-bao.png) | ![Quản trị](docs/images/quan-tri.png) |

| Nền tảng theo dõi | Đăng ký tài khoản |
|---|---|
| ![Nền tảng theo dõi](docs/images/theo-doi.png) | ![Đăng ký](docs/images/dang-ky.png) |

| Dashboard nhúng trên website | Thử mô hình M1 & M2 trực tiếp |
|---|---|
| ![Dashboard nhúng](docs/th5/hinh/09_dashboard_nhung.png) | ![Thử mô hình M1 M2](docs/th5/hinh/04b_thu_mo_hinh_m1_m2.png) |

## Dashboard

| 1. Tổng quan và BHI | 2. So sánh nền tảng |
|---|---|
| ![Dashboard 1](docs/images/dashboard-tong-quan.png) | ![Dashboard 2](docs/images/dashboard-so-sanh.png) |

| 3. Phân tích khía cạnh | 4. Sự kiện và biến động |
|---|---|
| ![Dashboard 3](docs/images/dashboard-khia-canh.png) | ![Dashboard 4](docs/images/dashboard-su-kien.png) |

| 5. Dự báo và khuyến nghị | 6. Sức khỏe pipeline |
|---|---|
| ![Dashboard 5](docs/images/dashboard-du-bao.png) | ![Dashboard 6](docs/images/dashboard-pipeline.png) |

**Từ khóa trong đánh giá tiêu cực** (dashboard 2):

![Từ khóa tiêu cực](docs/images/tu-khoa-tieu-cuc.png)

## API và pipeline

| Tài liệu API (Swagger `/docs`) | Nhật ký pipeline chạy hằng ngày |
|---|---|
| ![Swagger API](docs/th5/hinh/11_swagger.png) | ![Pipeline theo ngày](docs/th5/hinh/34_pipeline_theo_ngay.png) |

Cảnh báo, email, workflow n8n và máy chủ MCP: xem mục [Tính năng mới](#tính-năng-mới).

## Kiến trúc

```mermaid
flowchart LR
    S[Google Play, App Store, YouTube,<br/>báo chí, Trends, Wikipedia] --> C[Collector]
    C --> R[(raw)] --> CL[(clean)] --> DW[(dw: galaxy schema)]
    DW --> M[M1, M2, M3,<br/>bất thường]
    M --> DW
    DW --> A[Cảnh báo và khuyến nghị]
    DW --> API[API FastAPI] --> WEB[Website React]
    DW --> SS[Apache Superset] --> WEB
    N[n8n: lịch 02:00, webhook, email] --> C
    A --> N
```

| Lớp | Công nghệ |
|---|---|
| Dữ liệu | PostgreSQL, Alembic, dbt-postgres (`dw_marts`), Soda Core |
| Thu thập và ETL | Python |
| AI | PyTorch, Transformers (PhoBERT), underthesea, NumPy |
| API | FastAPI |
| Website | React, TypeScript, Vite, Tailwind CSS, Recharts |
| BI | Apache Superset |
| Tự động hóa | n8n, Mailpit |
| Triển khai | Docker Compose |

Mô hình kho dữ liệu: [ERD](docs/erd.md) · [truy vấn OLAP](docs/olap.md) · [định nghĩa KPI và BHI](docs/kpi_bhi.md).

## Cài đặt và chạy

**Yêu cầu:** Docker Desktop (nên có ít nhất 8 GB RAM cho Docker), Git.

```bash
cd nhom03-65httt
cp .env.example .env      # điền các mật khẩu; không commit tệp .env
docker compose --profile bi --profile automation up -d --build
docker compose ps         # các dịch vụ ở trạng thái healthy
```

| Dịch vụ | Địa chỉ (chỉ mở trên máy) |
|---|---|
| Website | http://localhost:3000 |
| API và Swagger | http://localhost:8000/docs |
| Superset | http://localhost:8088 |
| n8n | http://localhost:5678 |
| Hộp thư thử (Mailpit) | http://localhost:8025 |

**Đăng nhập** bằng tài khoản `AUTH_ADMIN_USER` hoặc `AUTH_VIEWER_USER` đặt trong `.env`.

**Mô hình:** chép các thư mục `m1_phobert_sentiment`, `m1_tfidf_lr`, `m2_absa` vào `models/` (nhận qua kênh riêng của nhóm, xem [models/README.md](models/README.md)). Thiếu mô hình nào thì bước chấm tương ứng được bỏ qua.

**Khóa tùy chọn** trong `.env`: `YOUTUBE_API_KEY` (thu thập YouTube); khóa mô hình ngôn ngữ cho trợ lý AI (`GEMINI_API_KEY`, `FALLBACK_AI_API_KEY`, `OPENROUTER_API_KEY`). Không có khóa thì trợ lý trả lời bằng truy vấn có tham số.

**Chạy một vòng dữ liệu bằng tay:** `python src/etl/run_pipeline.py --with-context`. Lịch tự động: [workflow n8n](src/etl/workflows/README.md). Dashboard: [hướng dẫn Superset](src/bi/superset/README.md). Nhập đánh giá từ CSV hoặc Excel khi nguồn lỗi: [hướng dẫn](docs/nhap_du_lieu_du_phong.md).

> Nếu đang chạy `npm run dev` ở cổng 3000 thì trình duyệt có thể mở bản phát triển thay vì container. Tắt nó hoặc đặt `WEB_PORT` khác.

### Phát triển giao diện

```bash
docker compose stop web
cd src/frontend
cp .env.example .env.local
npm install
npm run dev
```

## Kiểm thử

```bash
python -m pytest src/etl src/ml src/bi            # ETL, mô hình, BI, dbt/Soda
cd src/backend && python -m pytest                # API
cd ../frontend && npm test && npm run build       # website
```

Chạy thêm biến đổi `dw_marts` và kiểm tra chất lượng khai báo (tùy chọn, sau khi cài `src/dbt_dw/requirements.txt` và `src/etl/quality/soda/requirements.txt`):

```bash
python src/dbt_dw/run_dbt.py --docs               # dbt run, dbt test, sinh lineage
python src/etl/quality/soda/run_soda.py           # kiểm tra chất lượng bảng dw bằng Soda Core
```

Các kiểm thử cần cơ sở dữ liệu tự bỏ qua khi chưa đặt `DATABASE_URL`.

## Cấu trúc thư mục

```
nhom03-65httt/
├── config/            nền tảng, ngưỡng cảnh báo và khuyến nghị
├── docs/              báo cáo, thí nghiệm, ảnh giao diện
├── models/            trọng số mô hình (không commit)
├── data/              dữ liệu trên máy (không commit)
├── src/
│   ├── database/      lược đồ và migration
│   ├── dbt_dw/        dbt-postgres bản gọn (tầng view dw_marts và dbt test)
│   ├── etl/           collector, làm sạch, nạp kho, chất lượng (Soda Core), n8n, bộ chạy
│   ├── ml/            gán nhãn, M1, M2, M3, thí nghiệm
│   ├── bi/            BHI, OLAP, khuyến nghị, yếu tố tác động, Superset
│   ├── backend/       API FastAPI
│   └── frontend/      website React
└── docker-compose.yml
```

## Hạn chế

- M1 đạt 0,677, **dưới mức mục tiêu tối thiểu 0,70** của đề cương.
- M2 nhận diện khía cạnh khá tốt nhưng gán tiêu cực quá tay ở *Kỹ thuật* và *Chăm sóc khách hàng*; chỉ nên so sánh nền tảng theo khía cạnh *Học thuật*.
- M3 chỉ tốt hơn trung bình trượt rất nhẹ.
- Yếu tố tác động và khuyến nghị dựa trên tương quan, không chứng minh nhân quả.
- Đánh giá công khai chỉ phản ánh một phần học viên; mọi kết luận là trên mẫu thu thập được.
- Trợ lý AI dùng gói mô hình ngôn ngữ miễn phí nên có lúc quá tải và lùi về chế độ truy vấn cơ bản.

## Nhóm thực hiện

| Thành viên | Phần phụ trách chính |
|---|---|
| Giang Thanh Tùng (nhóm trưởng) | Kiến trúc, đường ống dữ liệu, M1, chatbot, tự động hóa, tích hợp |
| Tạ Thị Ngọc Anh | Kho dữ liệu và OLAP, M3, bất thường, Review Explorer |
| Nguyễn Thái Anh | Collector kho ứng dụng, sự kiện, M2 |
| Nguyễn Hoàng Anh | Website, xác thực, quản trị, đánh giá gán nhãn |
| Hoàng Hữu Hưng | KPI, BHI, dashboard, cảnh báo |

Phân công chi tiết: [danhsachnhom.md](danhsachnhom.md) · Quy tắc đóng góp: [CONTRIBUTING.md](CONTRIBUTING.md)
