# Danh Sách Nhóm Và Phân Công Nhiệm Vụ

## 1. Thông Tin Chung

- **Tên nhóm:** nhom03-65httt
- **Tên lớp học phần:** Hệ Thống Kinh Doanh Thông Minh - Lớp 65 HTTT
- **Tên đề tài:** Hệ thống phân tích trải nghiệm người học và cạnh tranh giữa các nền tảng E-learning, ứng dụng AI phân tích cảm xúc và dự báo xu hướng (EduVision BI)
- **Giảng viên hướng dẫn:** Ths. Đỗ Oanh Cường

---

## 2. Danh Sách Thành Viên

| STT | Họ và Tên | Mã Sinh Viên | Lớp Sinh Hoạt | Vai Trò | Nhiệm Vụ Phân Công | Tỷ Lệ Đóng Góp (%) | Email |
| :-: | :--- | :-: | :-: | :--- | :--- | :-: | :--- |
| 1 | Giang Thanh Tùng | 2351160563 | 65HTTT | Nhóm trưởng | Điều phối, kiến trúc tổng thể, tích hợp và kiểm thử; đường ống dữ liệu (collector YouTube, báo chí, Google Trends, lượt xem Wikipedia, thông tin ứng dụng; ETL raw, clean, dw; làm sạch, lọc video lạc đề; nhập CSV/Excel dự phòng); mô hình M1 (PhoBERT), API M1, thí nghiệm E1 và E2; chấm M2 trong vòng đêm; kiểm tra chất lượng mở rộng, làm mới dự báo M3 hằng đêm, treemap từ khóa tiêu cực; cảnh báo và khuyến nghị tự sinh, phân tích yếu tố tác động; chatbot (truy vấn có tham số, LLM gọi công cụ, Text-to-SQL, trả lời kèm biểu đồ), phân tích nguyên nhân cảnh báo, ghi nhận người xử lý và kết quả xử lý cảnh báo, gắn biểu đồ M4 và KPI-07 vào dashboard, dbt và Soda Core, MCP server, bản tin tuần, xuất PDF; phản hồi nhãn AI; API và biểu đồ mức quan tâm; dashboard khía cạnh, nhúng Superset; các trang web Tổng quan, So sánh, Cảnh báo, Theo dõi, Quản trị; n8n, Docker Compose, báo cáo; gán tay tập vàng | 20% | 2351160563@e.tlu.edu.vn |
| 2 | Tạ Thị Ngọc Anh | 2351160503 | 65HTTT | Thành viên | Kho dữ liệu galaxy schema và ERD, nhật ký chất lượng dữ liệu; phát hiện bất thường và API bất thường; mô hình dự báo M3, thí nghiệm E4, API dự báo; truy vấn OLAP; cảm xúc theo phiên bản ứng dụng, cảnh báo bản phát hành, tỷ lệ đánh giá trùng nội dung; dashboard Superset số 5 và số 6, biểu đồ drill-down, xuất lại bộ dashboard; bảng khuyến nghị (migration 0010); Review Explorer dùng dữ liệu thật (bộ lọc đồng bộ URL, lọc ngôn ngữ và phiên bản, API tương ứng); drill-down đến phiên bản ứng dụng; bộ lọc ngôn ngữ, phiên bản trên dashboard; gán tay tập vàng | 20% | 2351160503@e.tlu.edu.vn |
| 3 | Nguyễn Thái Anh | 2351160502 | 65HTTT | Thành viên | Collector Google Play và App Store; nạp và rà soát bảng sự kiện dim_event; chấm cảm xúc báo chí; mô hình cảm xúc theo khía cạnh M2 (baseline từ khóa, huấn luyện PhoBERT, đánh giá trên tập vàng), API dự đoán khía cạnh chạy trong Docker, chấm M2 theo lô vào kho; báo cáo phần M2, Q2, Q3; gán tay tập vàng | 20% | 2351160502@e.tlu.edu.vn |
| 4 | Nguyễn Hoàng Anh | 2251161939 | 65HTTT | Thành viên | Khởi tạo website React; API xác thực và phân quyền JWT; nối website với API thật; API tìm kiếm và lọc đánh giá; đăng ký, quản trị người dùng, nguồn dữ liệu và sự kiện (API và giao diện); trang Khía cạnh dùng dữ liệu thật; trang Xu hướng; thí nghiệm E3 (đối chiếu sao công bố và Google Trends); đo kappa giữa nhãn LLM và nhãn người, tài liệu mô hình nền TF-IDF; bộ 10 câu đánh giá chatbot; gán tay tập vàng | 20% | 2251161939@e.tlu.edu.vn |
| 5 | Hoàng Hữu Hưng | 2351160525 | 65HTTT | Thành viên | Định nghĩa KPI, BHI và thiết kế 6 dashboard; hàm tính BHI và kiểm thử; dashboard Superset số 1 đến 4; API KPI, BHI; API xem cảnh báo và đánh dấu đã xử lý; mô hình phân cụm chủ đề M4 trên đánh giá tiêu cực (tùy chọn); KPI-07 độ lệch cảm xúc giữa báo chí và người học; gán tay tập vàng | 20% | 2351160525@e.tlu.edu.vn |

> **Ghi chú:** Nhiệm vụ ở trên được cập nhật theo phần đã có trên nhánh `nhom03-65httt` đến ngày 09/12/2026.
>
> **Gán tay tập vàng:** cả 5 thành viên cùng gán bộ 1.200 mẫu, mỗi người 280 dòng; trong đó 200 mẫu do hai người cùng gán để tính Cohen’s kappa (0,789). Tập vàng dùng để đánh giá gồm 1.144 dòng có nhãn đồng thuận.

---

## 3. Cấu Trúc Mã Nguồn Trong Thư Mục Nhóm

```text
nhom03-65httt/
├── danhsachnhom.md          # Tệp thông tin nhóm này
├── README.md                # Cấu trúc, quy tắc repo công khai, cách chạy
├── docker-compose.yml       # PostgreSQL, migration Alembic, API FastAPI, website, Superset, n8n
├── .env.example             # Mẫu biến môi trường (khóa API chỉ để trong .env, không commit)
├── config/
│   └── platforms.yml        # Danh sách nền tảng: thêm nền tảng = thêm một khối cấu hình
├── data/                    # raw/, clean/ nằm trên máy từng người, KHÔNG commit (repo công khai)
├── models/                  # Trọng số mô hình (PhoBERT...), KHÔNG commit; cách tải ở models/README.md
├── docs/
│   ├── De_Cuong_Nhom03.docx
│   └── dao_duc_phap_ly.md   # Điều khoản Google Play, App Store, YouTube; quyền riêng tư
└── src/
    ├── database/            # schema (galaxy) bằng SQL, migration Alembic, seed
    ├── dbt_dw/              # dbt: view tổng hợp dw_marts và kiểm thử dữ liệu
    ├── etl/                 # collectors, transform, load, quality (có Soda Core), workflows (n8n)
    ├── ml/                  # labeling, sentiment (M1), aspects (M2), forecast (M3), anomaly, e3
    ├── backend/             # API FastAPI (api, core, llm, ml, models, schemas, services, tests)
    ├── frontend/            # Website React + TypeScript (auth, components, pages, services)
    └── bi/superset/         # Dashboard Superset
```

---

## 4. Hướng Dẫn Cài Đặt Và Thực Thi Mã Nguồn

> **Trạng thái (04/12/2026):** hệ thống chạy đủ bằng Docker Compose: 6 collector, ETL raw/clean/dw, kho galaxy schema (migration 0001 đến 0012), mô hình M1, M2, M3, phát hiện bất thường, API FastAPI có JWT, website React, 6 dashboard Superset nhúng, trợ lý AI, n8n chạy hằng đêm. Cách chạy đầy đủ: [README.md](README.md). Báo cáo: [docs/baocao_doan.pdf](docs/baocao_doan.pdf).

### 4.1. Môi trường yêu cầu
- Hệ điều hành: Windows 10/11 (máy các thành viên); Linux dùng được qua Docker.
- Nền tảng thực thi: Python 3.10 trở lên (thu thập, ETL, mô hình, FastAPI); Node.js bản LTS (website React); Docker Desktop (chạy Docker Compose).
- Cơ sở dữ liệu: PostgreSQL (chạy bằng Docker Compose, schema `raw`, `clean`, `dw`).
- Mô hình PhoBERT: huấn luyện trên Google Colab hoặc Kaggle (cần GPU); trọng số tải riêng, xem `models/README.md`.

### 4.2. Các bước cài đặt và khởi chạy
1. Sao chép `.env.example` thành `.env` và điền tham số (hiện bắt buộc có `POSTGRES_PASSWORD`; khóa YouTube API và khóa LLM dùng ở các phần sau). Không commit `.env`.
2. Đặt dữ liệu vào `data/raw/` và `data/clean/` theo `data/README.md` (nhận từ kênh riêng của nhóm, không lấy từ Git); tải trọng số mô hình vào `models/` theo `models/README.md`.
3. Cài các gói phụ thuộc: API chạy trong Docker (`src/backend/requirements.txt`, `requirements-dev.txt` cho kiểm thử); website cần Node.js (`npm install` trong `src/frontend/`).
4. Khởi chạy toàn bộ bằng `docker compose --profile bi --profile automation up -d --build` (PostgreSQL, migration Alembic, API FastAPI, website, Superset, n8n, etl-runner, Mailpit). Website ở http://localhost:3000, Superset http://localhost:8088, n8n http://localhost:5678.
5. Nạp dữ liệu một vòng bằng `python src/etl/run_pipeline.py --with-context`; từ đó n8n tự chạy lúc 02:00 hằng ngày.
