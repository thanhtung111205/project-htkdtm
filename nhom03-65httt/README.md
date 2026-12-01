# EduVision BI - Nhóm 03 (65HTTT)

Hệ thống phân tích trải nghiệm người học và cạnh tranh giữa các nền tảng E-learning, ứng dụng AI phân tích cảm xúc và dự báo xu hướng.
Học phần Hệ thống kinh doanh thông minh, GVHD ThS. Đỗ Oanh Cường. Thành viên và phân công: [danhsachnhom.md](danhsachnhom.md).

> **Báo cáo TH5 (kèm ảnh kết quả):** [docs/th5/README.md](docs/th5/README.md). Slide: [docs/th5/Nhom03_TH5_EduVisionBI.pptx](docs/th5/Nhom03_TH5_EduVisionBI.pptx).

![Trang tổng quan](docs/th5/hinh/02_tong_quan.png)

## Hệ thống làm gì

EduVision BI tự động thu thập đánh giá công khai của **9 nền tảng** học trực tuyến (ELSA Speak, Vuihoc, HOCMAI, Monkey Junior, Duolingo, Busuu, Khan Academy, Memrise, Quizlet) từ Google Play, App Store, YouTube và báo chí; chấm cảm xúc bằng PhoBERT; tổng hợp vào kho dữ liệu galaxy schema; rồi trả lời 6 câu hỏi kinh doanh (Q1 đến Q6) qua website, dashboard Superset và chatbot.

| Phân hệ | Thành phần | Trạng thái (29/11/2026) |
|---|---|---|
| Thu thập | 6 collector, danh sách nền tảng trong `config/platforms.yml` | Chạy hằng đêm |
| ETL và kho | raw, clean, dw; migration Alembic 0001 đến 0007; nhật ký ETL và chất lượng | 37.556 đánh giá, 441 bài báo |
| AI | M1 cảm xúc (PhoBERT), M2 khía cạnh (PhoBERT ABSA), M3 dự báo, phát hiện bất thường | M1 chấm 100%; M3, bất thường chạy; M2 đã huấn luyện, chưa ghi vào kho |
| BI | 10 KPI, chỉ số BHI, 6 dashboard Superset, truy vấn OLAP | Xong |
| Website | React, đăng nhập JWT 2 vai trò, 9 trang, nhúng Superset | Phần lớn dùng dữ liệu thật |
| Chatbot | Tầng 1 truy vấn có tham số | Tầng 2 (Text-to-SQL) đang làm |
| Tự động hóa | n8n: ETL 02:00, webhook "Cập nhật dữ liệu", email cảnh báo | Tự chạy 5 ngày liên tiếp |

Kết quả mô hình chính: M1 macro-F1 0,677 (baseline TF-IDF 0,659); M2 macro-F1 0,80 (baseline từ khóa 0,50); M3 MAE 13,65 (baseline trung bình trượt 13,84). Chi tiết ở [docs/bao_cao_ky_thuat.md](docs/bao_cao_ky_thuat.md).

## Ai làm phần nào

Tổng hợp từ commit trên nhánh `nhom03-65httt` (11/11 đến 29/11/2026, không tính merge) và phân công trong [danhsachnhom.md](danhsachnhom.md).

| Thành viên | Commit / PR đã merge | Phần BI | Phần AI | Hạ tầng, web và việc khác |
|---|---|---|---|---|
| Giang Thanh Tùng (nhóm trưởng) | 36 / 15 | ETL raw, clean, dw; tổng hợp `fact_platform_period`; Superset trong Docker (kết nối dw chỉ đọc) và nhúng vào website; cảnh báo tự sinh kèm khuyến nghị và bộ phận phụ trách | M1 PhoBERT chấm 100% đánh giá, API M1 (PhoBERT và TF-IDF); thí nghiệm E1 (có/không UIT-VSFC, đo trên tập vàng); chấm cảm xúc báo chí bằng M1; chatbot tầng 1; chuẩn bị dữ liệu gán nhãn LLM | Đề cương, khung mã nguồn, Docker Compose, Alembic; collector YouTube, báo chí, Google Trends, thông tin ứng dụng; lập lịch, n8n, email cảnh báo; API "Cập nhật dữ liệu"; trang Tổng quan, Cảnh báo, Quản trị |
| Tạ Thị Ngọc Anh | 15 / 8 | Galaxy schema 6 fact 7 dim, ERD; lịch sử ETL và nhật ký chất lượng (migration 0004); truy vấn OLAP; dashboard 5 (Dự báo, khuyến nghị) và 6 (Sức khỏe pipeline); tỷ lệ đánh giá trùng nội dung | M3 dự báo walk-forward và thí nghiệm E4; phát hiện bất thường tỷ lệ tiêu cực; cảnh báo bản phát hành bị đánh giá thấp; API forecast và anomaly | |
| Nguyễn Thái Anh | 12 / 5 | Bảng sự kiện `dim_event` (rà soát và nạp) | M2 PhoBERT ABSA 4 khía cạnh (macro-F1 0,80), baseline từ khóa, API khía cạnh; chấm cảm xúc báo chí vào `fact_news_sentiment` | Collector Google Play và App Store đọc `platforms.yml` |
| Nguyễn Hoàng Anh | 9 / 4 | Trang Xu hướng nối API (KPI, cảnh báo); thí nghiệm E3 đối chiếu sao công bố và Google Trends | Trang thử câu cho mô hình | Website React (khung, gọi API thật); API xác thực JWT hai vai trò; lọc SQL và kiểm thử giả mạo |
| Hoàng Hữu Hưng | 10 / 5 | Định nghĩa 10 KPI, BHI và 6 dashboard; hàm tính BHI; dashboard Superset 1 đến 4; API KPI, BHI và API cảnh báo | Không phụ trách mô hình | |

Cả 5 người cùng gán tay tập vàng (1.144 dòng, kappa 0,789).

## Cấu trúc mã nguồn

- `src/database/`: star schema, dữ liệu mẫu, migration (PostgreSQL)
- `src/etl/`: collector, transform, load, nhật ký chất lượng, workflow n8n, bộ lập lịch
- `src/ml/`: gán nhãn, mô hình cảm xúc (M1), ABSA (M2), dự báo (M3), phát hiện bất thường
- `src/backend/`: API FastAPI
- `src/frontend/`: website React + TypeScript
- `src/bi/`: BHI, OLAP, dashboard Superset (`src/bi/superset/`)
- `config/platforms.yml`: danh sách nền tảng (thêm nền tảng = thêm một khối cấu hình)
- `data/` (`raw/`, `clean/`): dữ liệu trên máy từng thành viên, **không commit** (repo công khai)
- `models/`: trọng số mô hình, **không commit**; cách tải ở `models/README.md`
- `docs/`: tài liệu, gồm [dao_duc_phap_ly.md](docs/dao_duc_phap_ly.md) (điều khoản Google Play, App Store, YouTube) và báo cáo TH5 ở `docs/th5/`
- `docker-compose.yml`, `.env.example`: chạy toàn bộ hệ thống bằng Docker

## Quy tắc với repo công khai

- Không commit CSV thô/đã làm sạch, trọng số mô hình, khóa API hay file `.env` (đã có `.gitignore` của nhóm).
- Dữ liệu và trọng số chia sẻ qua kênh riêng của nhóm; xem `data/README.md` và `models/README.md`.
- Quy tắc nhánh, commit và Pull Request: [CONTRIBUTING.md](CONTRIBUTING.md).

## Cài đặt và chạy

### Chạy toàn bộ bằng Docker

Yêu cầu: Docker Desktop đang chạy. Thực hiện trong thư mục `nhom03-65httt/`:

```bash
cp .env.example .env          # rồi mở .env, điền POSTGRES_PASSWORD và các mật khẩu khác (không commit .env)
docker compose up -d --build                                       # PostgreSQL, migration, API, website
docker compose --profile bi --profile automation up -d --build     # thêm Superset, n8n, etl-runner, Mailpit
docker compose ps             # postgres và api ở trạng thái healthy; migrate đã thoát (Exited 0) là đúng
```

| Dịch vụ | Địa chỉ (chỉ mở trên 127.0.0.1) | Profile |
|---|---|---|
| **Website** | http://localhost:3000 | mặc định |
| API (Swagger) | http://localhost:8000/docs | mặc định |
| Kiểm tra CSDL và schema raw/clean/dw | http://localhost:8000/health/db | mặc định |
| Superset | http://localhost:8088 | `bi` |
| n8n | http://localhost:5678 | `automation` |
| Mailpit (hộp thư thử email cảnh báo) | http://localhost:8025 | `automation` |

- Dịch vụ `migrate` chạy Alembic (`alembic upgrade head`) trước khi API khởi động; bản migration đã áp dụng được bỏ qua nên chạy lại an toàn. `/health/db` hiển thị `migration_version` hiện tại.
- Xem phiên bản: `docker compose run --rm migrate alembic current`. Cách thêm migration: [src/database/migrations/README.md](src/database/migrations/README.md).
- Nạp dữ liệu và chạy pipeline một vòng: `python src/etl/run_pipeline.py` (cần dữ liệu trong `data/raw/`). Lịch tự chạy: [src/etl/workflows/README.md](src/etl/workflows/README.md) và [src/etl/schedule/README.md](src/etl/schedule/README.md).
- Muốn làm lại CSDL từ đầu: `docker compose down -v` rồi `docker compose up -d --build` (xóa cả dữ liệu).
- Cổng bị chiếm (5432, 8000, 8088, 3000)? Đổi `POSTGRES_PORT`, `API_PORT`, `SUPERSET_PORT`, `WEB_PORT` trong `.env`. Đổi `API_PORT` thì đặt thêm `VITE_API_BASE_URL` rồi build lại website: `docker compose up -d --build web`.
- Dừng: `docker compose down`.

### Chạy website khi phát triển giao diện

Website đã chạy sẵn trong Docker (dịch vụ `web`, nginx phục vụ bản build). Chỉ cần cách dưới khi sửa giao diện và muốn tải lại nóng; nhớ dừng dịch vụ `web` trước (`docker compose stop web`) vì cùng cổng 3000.

```bash
cd src/frontend
cp .env.example .env.local    # VITE_API_BASE_URL=http://localhost:8000, VITE_SUPERSET_DASHBOARD_URL=http://localhost:8088
npm install
npm run dev                   # http://localhost:3000
```

Đăng nhập bằng tài khoản `AUTH_ADMIN_USER` / `AUTH_VIEWER_USER` đặt trong `.env`. Chi tiết ở [src/frontend/README.md](src/frontend/README.md).

### Chạy kiểm thử (không cần Docker)

```bash
cd src/backend
python -m venv .venv && .venv/Scripts/activate     # Windows; Linux/macOS: source .venv/bin/activate
pip install -r requirements-dev.txt
python -m pytest                                   # API

cd ../..
python -m pytest src/etl src/ml src/bi             # ETL, mô hình, BI
```

Kết quả ngày 29/11/2026: API 114 qua (27 bỏ qua do cần CSDL hoặc mô hình), ETL, ML và BI 263 qua.

## Ảnh hệ thống

| | |
|---|---|
| ![So sánh nền tảng](docs/th5/hinh/03_so_sanh.png) | ![Xu hướng và dự báo](docs/th5/hinh/05_xu_huong.png) |
| ![Trợ lý AI](docs/th5/hinh/10_tro_ly.png) | ![Dashboard Superset](docs/th5/hinh/14_ss1_tong_quan_bhi.png) |

Thêm ảnh và giải thích: [docs/th5/README.md](docs/th5/README.md).
