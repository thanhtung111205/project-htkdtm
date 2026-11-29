# Báo cáo TH5: Xây dựng Project cuối kỳ trên GitHub (Nhóm 03, 65HTTT)

**Đề tài:** EduVision BI, hệ thống phân tích trải nghiệm người học và cạnh tranh giữa các nền tảng E-learning, ứng dụng AI phân tích cảm xúc và dự báo xu hướng.
**Giảng viên hướng dẫn:** ThS. Đỗ Oanh Cường. **Nhánh nộp bài:** `nhom03-65httt`. **Ngày chốt số liệu:** 29/11/2026.

Báo cáo trình bày theo đúng 3 mục checklist của TH5. Mọi con số dưới đây đo trên hệ thống đang chạy ngày 29/11/2026; ảnh chụp lấy từ chính hệ thống đó. Phần **chưa xong** được ghi rõ ở mục 3.7.

| Checklist TH5 | Trạng thái | Xem |
|---|---|---|
| 01. Review đề cương và repository đã fork | Xong | [Mục 1](#1-review-đề-cương-và-repository-đã-fork) |
| 02. Cập nhật mã nguồn, tài liệu và tiến độ theo từng giai đoạn | Xong, 39 Pull Request đã merge | [Mục 2](#2-cập-nhật-mã-nguồn-tài-liệu-và-tiến-độ-theo-từng-giai-đoạn) |
| 03. Hoàn thiện sản phẩm, viết README chi tiết, trình bày trên GitHub | Bản chạy được đầu cuối; còn một số hạng mục tới 15/12 | [Mục 3](#3-sản-phẩm-và-kết-quả) |

**Số liệu chính:**

| Chỉ số | Giá trị |
|---|---|
| Đánh giá trong kho `dw` | **37.556** (Google Play 23.918, YouTube 9.708, App Store 3.930), 9 nền tảng |
| Đánh giá đã có nhãn cảm xúc M1 (PhoBERT) | **37.556 (100%)** |
| Bài báo / đã chấm cảm xúc | 441 / 125 |
| Pipeline tự chạy | **5 ngày liên tiếp** (25/11 đến 29/11), 28 vòng ghi trong `dw.etl_run_log` |
| Dịch vụ Docker Compose | 7 (PostgreSQL, migrate, API, Superset, etl-runner, n8n, Mailpit) |
| Dashboard Superset | 6 (nhúng vào website) |
| Kiểm thử tự động | **377 qua**, 0 lỗi |
| Pull Request đã merge | **39**, đủ 5 thành viên |

---

## 1. Review đề cương và repository đã fork

### 1.1. Repository và nhánh

Nhóm làm đúng mô hình **Fork và Pull Request** trong README của giảng viên:

- Kho gốc: [oanhcuongdo/project-htkdtm](https://github.com/oanhcuongdo/project-htkdtm) (`upstream`).
- Kho fork của nhóm trưởng: [thanhtung111205/project-htkdtm](https://github.com/thanhtung111205/project-htkdtm) (`origin`), 4 thành viên còn lại là Collaborator.
- Nhánh nhóm: `nhom03-65httt`. Không commit vào `main`. Mỗi việc một nhánh con `nhom03-65httt-<ten>-<viec>`, merge vào nhánh nhóm qua Pull Request.
- Toàn bộ tệp nằm trong thư mục `nhom03-65httt/`; có [danhsachnhom.md](../../danhsachnhom.md) theo mẫu `_template_nhom`.

![Thư mục nhóm trên nhánh nhom03-65httt](hinh/20_github_thu_muc_nhom.png)

### 1.2. Đề cương

Đề cương: [De_Cuong_Nhom03.docx](../De_Cuong_Nhom03.docx). Nhóm đã đối chiếu từng mục đề cương với phân công và mã nguồn thực tế ở [doi_chieu_de_cuong_va_phan_cong.md](../doi_chieu_de_cuong_va_phan_cong.md) (28 mục G1 đến G28, mỗi mục có người phụ trách và hạn).

| Phần của đề cương | Hiện thực trong repo |
|---|---|
| Nguồn dữ liệu: Google Play, App Store, YouTube, báo chí, Google Trends, bảng sự kiện | `src/etl/collectors/` (6 collector), `config/platforms.yml` |
| ETL raw, clean, dw và nhật ký chất lượng | `src/etl/`, `dw.etl_run_log`, `dw.data_quality_log` |
| Kho galaxy schema, OLAP | `src/database/` (migration Alembic 0001 đến 0007), [erd.md](../erd.md), [olap.md](../olap.md) |
| M1 cảm xúc, M2 khía cạnh, M3 dự báo, phát hiện bất thường | `src/ml/` |
| KPI và BHI | [kpi_bhi.md](../kpi_bhi.md), `src/bi/bhi.py`, API `kpi.py` |
| 6 dashboard Superset | `src/bi/superset/dashboards/` |
| Website, đăng nhập 2 vai trò, chatbot | `src/frontend/`, `src/backend/` |
| Tự động hóa, cảnh báo email | `src/etl/workflows/` (n8n), `etl-runner` |
| Đạo đức và pháp lý dữ liệu | [dao_duc_phap_ly.md](../dao_duc_phap_ly.md) |

### 1.3. Quy tắc làm việc nhóm

- [CONTRIBUTING.md](../../CONTRIBUTING.md): một việc một nhánh một PR, cấm `git add .`, không đưa dữ liệu thật, `.env`, trọng số mô hình lên repo công khai.
- [quy_uoc_ma_nguon.md](../quy_uoc_ma_nguon.md), [review_pull_request.md](../review_pull_request.md): quy ước viết mã, mẫu PR, danh sách kiểm tra khi duyệt.
- Thông điệp commit theo chuẩn của học phần: `<loai>(nhom03-65httt): <mo-ta>`.

---

## 2. Cập nhật mã nguồn, tài liệu và tiến độ theo từng giai đoạn

### 2.1. Các giai đoạn

| Giai đoạn | Thời gian | Kết quả chính (Pull Request) |
|---|---|---|
| 1. Đề cương | 11/11 đến 19/11 | Nộp đề cương, phân công dự kiến, danh sách tính năng BI |
| 2. Khung hệ thống | 21/11 đến 23/11 | Khung `src/`, Docker Compose, gitignore, `platforms.yml` (#1); collector Google Play, App Store (#3); KPI và BHI (#4, #5); galaxy schema (#6); pipeline (#7); khung website React (#8); nối UI với backend (#10) |
| 3. Dữ liệu và hạ tầng | 25/11 đến 26/11 | ETL raw, clean, dw (#12); JWT (#13, #17); Superset trong Compose (#15); lịch ETL (#16); bảng kết quả mô hình (#14); `fact_platform_period` (#19); M1 PhoBERT (#20); website nối API (#18) |
| 4. Mô hình AI và tự động hóa | 27/11 | n8n lịch ETL và email (#21); bổ sung theo đề cương, migration 0006 (#22); M3 dự báo (#23); OLAP (#24); phát hiện bất thường (#25); collector YouTube, báo chí, Trends (#26); `dim_event` (#28); API M1 (#30); cảnh báo T7 (#31) |
| 5. BI, API và tích hợp | 28/11 đến 29/11 | Chatbot (#32); nạp sự kiện (#34); M2 ABSA (#35); dashboard 1 đến 4 (#36); API KPI, BHI (#37); API cảnh báo (#38); website nối API xu hướng, cảnh báo (#39); mở rộng N5 (#40); dashboard 5, 6 (#41); trang quản trị, tổng quan thật (#42) |

![Danh sách Pull Request đã merge](hinh/21_github_pull_requests.png)

### 2.2. Lịch sử commit và đóng góp

Từ 11/11 đến 29/11/2026, nhánh nhóm có **39 Pull Request đã merge** từ cả 5 thành viên.

![Đóng góp theo thành viên](hinh/35_dong_gop_git.png)

![Lịch sử commit nhánh nhom03-65httt](hinh/22_github_commits.png)

![Các nhánh việc của từng thành viên](hinh/23_github_branches.png)

### 2.3. Tài liệu cập nhật theo tiến độ

| Tài liệu | Nội dung |
|---|---|
| [ke_hoach_hoan_thien_th5.md](../ke_hoach_hoan_thien_th5.md) | Kế hoạch TH5: mức ưu tiên P1 đến P3, lịch hạn, ràng buộc phụ thuộc giữa các việc |
| [bao_cao_ky_thuat.md](../bao_cao_ky_thuat.md) | Báo cáo kỹ thuật: kiến trúc, luồng dữ liệu, thí nghiệm, trả lời Q1 đến Q6 |
| [thi_nghiem_e1_uit_vsfc.md](../thi_nghiem_e1_uit_vsfc.md), [thi_nghiem_e2.md](../thi_nghiem_e2.md), [thi_nghiem_e3.md](../thi_nghiem_e3.md), [thi_nghiem_e4.md](../thi_nghiem_e4.md), [ket_qua_m2.md](../ket_qua_m2.md) | Kết quả thí nghiệm và mô hình |
| [erd.md](../erd.md), [olap.md](../olap.md), [kpi_bhi.md](../kpi_bhi.md) | Kho dữ liệu, OLAP, định nghĩa KPI và BHI |
| [ra_soat_dim_event.md](../ra_soat_dim_event.md), [phan_tich_phien_ban.md](../phan_tich_phien_ban.md), [cam_xuc_bao_chi.md](../cam_xuc_bao_chi.md) | Phân tích bổ sung |

---

## 3. Sản phẩm và kết quả

### 3.1. Kiến trúc

```mermaid
flowchart LR
  subgraph SRC["Nguồn"]
    GP[Google Play] & AS[App Store] & YT[YouTube API] & NW[Báo chí RSS] & TR[Google Trends]
  end
  subgraph PG["PostgreSQL"]
    RAW[(raw)] --> CLEAN[(clean)] --> DW[(dw<br/>galaxy schema)]
  end
  subgraph AI["AI"]
    M1[M1 PhoBERT] & M2[M2 ABSA] & M3[M3 dự báo] & AN[Bất thường]
  end
  SRC --> RAW
  DW <--> AI
  DW --> API[FastAPI] --> WEB[Website React] & BOT[Chatbot]
  DW --> SS[Superset] --> WEB
  N8N[n8n 02:00] -->|etl-runner| RAW
  DW -->|cảnh báo| MAIL[Email]
```

### 3.2. Dữ liệu và pipeline tự động

![Dữ liệu trong kho](hinh/33_du_lieu_kho.png)

Pipeline tự chạy mỗi đêm: n8n gọi `etl-runner` lúc 02:00 (thu thập, ETL, tổng hợp, cảnh báo, báo chí), Task Scheduler chấm M1 lúc 03:00. Đề cương yêu cầu pipeline tự chạy ít nhất 3 ngày; hệ thống đã chạy **5 ngày liên tiếp**.

![Pipeline theo ngày](hinh/34_pipeline_theo_ngay.png)

API kiểm tra sức khỏe trả về đủ 3 schema và phiên bản migration hiện tại:

![Kiểm tra CSDL](hinh/12_health_db.png)

### 3.3. Website EduVision BI

Đăng nhập JWT với 2 vai trò Admin và Viewer. Trang Quản trị chỉ Admin vào được.

| | |
|---|---|
| ![Đăng nhập](hinh/01_dang_nhap.png) **Đăng nhập** | ![Tổng quan](hinh/02_tong_quan.png) **Tổng quan**: 4 KPI, diễn biến cảm xúc, nguồn dữ liệu (dữ liệu thật) |
| ![So sánh](hinh/03_so_sanh.png) **So sánh nền tảng**: xếp hạng BHI, bản đồ năng lực | ![Xu hướng](hinh/05_xu_huong.png) **Xu hướng và dự báo**: thực tế, dự báo M3 và khoảng tin cậy |
| ![Thử mô hình](hinh/04b_thu_mo_hinh_m1_m2.png) **Thử mô hình trực tiếp**: M1 PhoBERT chấm cảm xúc một câu | ![Review Explorer](hinh/06_review_explorer.png) **Review Explorer**: tìm và lọc 37.556 đánh giá |
| ![Trợ lý AI](hinh/10_tro_ly.png) **Trợ lý AI**: trả lời bằng số liệu trong kho, có ghi nguồn | ![Cảnh báo](hinh/07_canh_bao.png) **Cảnh báo và khuyến nghị**: chưa có kỳ nào vượt ngưỡng |
| ![Quản trị](hinh/08_quan_tri.png) **Quản trị**: nút "Cập nhật dữ liệu ngay", trạng thái lịch tự động | ![Dashboard nhúng](hinh/09_dashboard_nhung.png) **Dashboard Superset nhúng** trong website |

API FastAPI (Swagger) gồm các nhóm: xác thực, M1, M2, dự báo, bất thường, KPI, cảnh báo, đánh giá, chatbot, cập nhật dữ liệu.

![Swagger](hinh/11_swagger.png)

### 3.4. Dashboard Superset

![Danh sách dashboard](hinh/13_superset_danh_sach.png)

| | |
|---|---|
| ![1](hinh/14_ss1_tong_quan_bhi.png) **1. Tổng quan và BHI** | ![2](hinh/14_ss2_so_sanh_nen_tang.png) **2. So sánh nền tảng** |
| ![3](hinh/14_ss3_khia_canh.png) **3. Khía cạnh (ABSA)**: chờ M2 ghi vào kho | ![4](hinh/14_ss4_su_kien_bien_dong.png) **4. Sự kiện và biến động** |
| ![5](hinh/14_ss5_du_bao_khuyen_nghi.png) **5. Dự báo và khuyến nghị** | ![6](hinh/14_ss6_suc_khoe_pipeline.png) **6. Sức khỏe pipeline và chất lượng dữ liệu** |

### 3.5. Mô hình AI và thí nghiệm

**M1, thí nghiệm E1.** Tập vàng 1.144 dòng do 5 người gán, kappa 0,789. PhoBERT hơn baseline TF-IDF nhưng kém LLM zero-shot; điểm yếu là lớp trung tính (F1 0,366).

![E1](hinh/30_e1_m1_cam_xuc.png)

**M2, ABSA.** PhoBERT M2 đạt macro-F1 0,80 trên tập vàng, vượt mục tiêu 0,65 và baseline từ khóa 0,50.

![M2](hinh/31_m2_absa.png)

**M3, thí nghiệm E4.** Đặc trưng cảm xúc giảm sai số còn khoảng một nửa (MAE 29,27 xuống 13,65), nhưng M3 mới **ngang** baseline trung bình trượt 3 kỳ (13,84).

![E4](hinh/32_e4_m3_du_bao.png)

Trả lời 6 câu hỏi kinh doanh Q1 đến Q6 có số liệu: xem [bao_cao_ky_thuat.md, mục 7](../bao_cao_ky_thuat.md#7-trả-lời-câu-hỏi-kinh-doanh-q1q6).

### 3.6. Kiểm thử

![Kiểm thử](hinh/36_kiem_thu.png)

### 3.7. Chưa hoàn thành (làm tiếp đến 15/12)

| Hạng mục | Hiện trạng | Người, hạn |
|---|---|---|
| M2 ghi kết quả vào `dw.fact_review_aspect` | Mô hình đã huấn luyện (F1 0,80) nhưng bảng còn 0 dòng; API đang dùng baseline từ khóa khi thiếu checkpoint. Dashboard 3 và trang Khía cạnh vẫn là dữ liệu minh họa | Thái Anh, 5/12 |
| Thí nghiệm E2 | Có mã, chưa có số liệu | Thái Anh, Tùng, 10/12 |
| Nhúng Superset không cần đăng nhập (guest token) | Hiện phải đăng nhập Superset trên cùng trình duyệt | Hoàng Anh, 10/12 |
| Trang Quản trị, bảng nguồn dữ liệu | Còn dữ liệu minh họa, chờ API `sources.py` | Hoàng Anh, 10/12 |
| Chatbot tầng 2 (Text-to-SQL) | Tầng 1 (truy vấn có tham số) đã chạy | Tùng, 10/12 |
| M4 phân cụm chủ đề, E3 | Tùy chọn | Tùng, Hoàng Anh |
| Báo cáo kỹ thuật bản cuối, slide | Bản khung có số liệu | Cả nhóm, 14/12 |

---

## 4. Cách chạy lại để kiểm chứng

Xem [README của nhóm](../../README.md#cài-đặt-và-chạy). Tóm tắt:

```bash
cd nhom03-65httt
cp .env.example .env                       # điền mật khẩu, không commit .env
docker compose --profile bi --profile automation up -d --build
cd src/frontend && npm install && npm run dev   # http://localhost:3000
```

Dữ liệu thật và trọng số mô hình không có trong repo công khai (quy định của học phần và [dao_duc_phap_ly.md](../dao_duc_phap_ly.md)); nhóm chia sẻ qua kênh riêng.

## 5. Thành viên

| Thành viên | MSSV | Commit / PR | Phần chính |
|---|---|---|---|
| Giang Thanh Tùng (nhóm trưởng) | 2351160563 | 36 / 15 | Kiến trúc, Docker, ETL, collector YouTube và báo chí, M1 và E1, chatbot, cảnh báo, n8n, các trang Tổng quan, Cảnh báo, Quản trị |
| Tạ Thị Ngọc Anh | 2351160503 | 15 / 8 | Galaxy schema, ERD, OLAP, M3 và E4, bất thường, dashboard 5 và 6, phân tích phiên bản |
| Nguyễn Thái Anh | 2351160502 | 12 / 5 | Collector kho ứng dụng, `dim_event`, M2 ABSA, cảm xúc báo chí |
| Nguyễn Hoàng Anh | 2251161939 | 9 / 4 | Website React, JWT, thí nghiệm E3 |
| Hoàng Hữu Hưng | 2351160525 | 10 / 5 | KPI, BHI, dashboard 1 đến 4, API KPI và cảnh báo |

Chi tiết từng người: [README nhóm, mục "Ai làm phần nào"](../../README.md#ai-làm-phần-nào).

Slide trình bày: [Nhom03_TH5_EduVisionBI.pptx](Nhom03_TH5_EduVisionBI.pptx).
