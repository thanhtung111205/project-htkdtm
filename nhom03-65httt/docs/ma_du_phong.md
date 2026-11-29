# Mã dự phòng hoàn thiện đề cương (29/11/2026)

> Tài liệu nội bộ của nhóm trưởng. Mã ở nhánh cục bộ `nhom03-65httt-tung-du-phong` (git worktree `project-htkdtm-du-phong`),
> **chưa commit**. Dùng khi thành viên không kịp làm phần được giao: lấy đúng phần cần, để người phụ trách đọc hiểu rồi tự commit
> trên nhánh của mình (thời điểm và tác giả commit được chấm điểm).

## 1. Phạm vi theo tiêu chí chấm (đề cương mục 15)

| Tiêu chí | Phần còn thiếu trước đây | Đã làm | Tệp chính | Người được giao gốc |
|---|---|---|---|---|
| a. Pipeline | Nhập CSV/Excel dự phòng (G10) | Kiểm tra, báo dòng lỗi, nạp qua đường ETL chuẩn | `src/etl/import_manual.py`, `docs/mau_nhap_du_lieu.csv` | Tùng |
| a. Pipeline | Làm sạch nâng cao (G5, G6) | Bỏ HTML, viết tắt, emoji, cờ chất lượng, gần trùng simhash, tách câu | `src/etl/transform/text_quality.py`, `load/load_clean.py` | Thái Anh |
| a. Pipeline | Bật/tắt nguồn từ web | Pipeline đọc `app.source_setting` | `src/etl/run_pipeline.py` | Ngọc Anh (A3) |
| b. Kho | Bộ lọc ngôn ngữ, phiên bản (G8) | View `dw.v_review_filter`, `dw.v_aspect_month` | `schema/08_*.sql` | Ngọc Anh |
| c. Dashboard | Nhúng theo vai trò (HA5) | API guest token, vai trò khách `EmbedViewer`, SDK nhúng | `api/superset.py`, `bi/superset/setup_embedded.py`, `pages/dashboard` | Hoàng Anh |
| d. Mô hình | M2 chưa ghi vào kho, E2 chưa có số | Chấm theo lô, chỉ phần mới, bước trong vòng đêm; chạy E2, sửa lỗi chọn mô hình | `ml/aspects/score_aspects.py`, `experiment_e2.py`, `docs/ket_qua_e2.md` | Thái Anh |
| e. Khuyến nghị | Quy tắc mất tỷ trọng (G25), khuyến nghị từ số liệu thật (G15) | 3 quy tắc tháng; API và khung khuyến nghị | `etl/alert_rules.py`, `config/alert_rules.yml`, `api/insights.py` | Tùng, Hưng |
| f. Website | Đăng ký, quản lý người dùng, nguồn, sự kiện (G13); trang Khía cạnh dữ liệu giả | Trang đăng ký; tab Người dùng, Nguồn (A3), Nhật ký (A2), Sự kiện; trang Khía cạnh dữ liệu thật | `api/users.py`, `api/admin_data.py`, `api/admin_logs.py`, `pages/quan-tri/tabs/*` | Hoàng Anh, Ngọc Anh |
| f. Website | Cá nhân hóa | Theo dõi nền tảng: 4 endpoint thêm/sửa/xóa + hộp cảnh báo riêng | `api/follows.py`, `pages/theo-doi` | (mới) |
| g. Chatbot | Tầng 2 Text-to-SQL | Gemini sinh SQL, 4 lớp bảo vệ, hiện kèm SQL và bảng | `services/text_to_sql.py`, `api/chat.py`, `pages/tro-ly` | Tùng |
| h. Hồ sơ | Docker chạy cả website (G14); báo cáo kỹ thuật | Dịch vụ `web` (nginx, profile `web`); điền các mục trống | `src/frontend/Dockerfile`, `docker-compose.yml`, `docs/bao_cao_ky_thuat.md` | Tùng |
| Kiểm thử | Chưa có test giao diện | Vitest + Testing Library, 25 ca | `src/frontend/**/*.test.tsx` | (mới) |

## 2. Endpoint mới

| Phương thức | Đường dẫn | Quyền |
|---|---|---|
| POST | `/api/v1/auth/register` | công khai (tắt bằng `AUTH_ALLOW_REGISTER=false`) |
| GET, PATCH | `/api/v1/users`, `/api/v1/users/{id}`; POST `/api/v1/users/{id}/password` | Admin |
| GET, PATCH | `/api/v1/admin/sources`, `/api/v1/admin/sources/{nền tảng}/{nguồn}` | Admin |
| GET, POST, PUT, DELETE | `/api/v1/events`, `/api/v1/events/{key}` | xem: mọi người; sửa: Admin |
| GET | `/api/v1/admin/etl-runs`, `/admin/etl-runs/summary`, `/admin/data-quality` | Admin |
| GET, POST, PATCH, DELETE | `/api/v1/me/follows`, `/api/v1/me/follows/{nền tảng}` | người đã đăng nhập (chỉ danh sách của mình) |
| GET, POST | `/api/v1/me/alerts`, `/api/v1/me/alerts/seen` | người đã đăng nhập |
| GET | `/api/v1/insights` | người đã đăng nhập |
| GET | `/api/v1/superset/guest-token?slug=` | người đã đăng nhập |
| POST | `/api/v1/chat` trả thêm `mode = text_to_sql`, `sql` | người đã đăng nhập |

## 3. Đã kiểm chứng

- **Migration 0008** chạy trên bản sao CSDL `eduvision_duphong` (nhân bản từ CSDL demo ngày 29/11), chạy lại lần hai không lỗi.
  CSDL demo `eduvision` **vẫn ở 0007**, không bị đụng.
- **Kiểm thử tự động:**
  - API: 135 qua, 41 bỏ qua khi không có CSDL. Có CSDL thử: các ca mới đều qua.
  - ETL, ML, BI: 307 qua.
  - Giao diện (Vitest): 25 qua.
  - `tsc` và `vite build` qua.
- **Chạy thật trên CSDL thử:**
  - Làm sạch nâng cao cho 37.556 đánh giá: 78 gần trùng, 5.274 gắn cờ chất lượng.
  - Nhập tệp mẫu `--load`: 3 dòng đi trọn vòng ETL và sinh cảnh báo.
  - 3 quy tắc G25 sinh 3 cảnh báo mất tỷ trọng.
  - E2 ra số liệu.
  - Guest token thật cấp được cho cả 6 dashboard.
- **Trình duyệt** (website thử cổng 3001, API thử cổng 8011):
  - Đã chạy được: đăng ký; Tổng quan có khung khuyến nghị thật; Quản trị với 36 công tắc nguồn, nhật ký, sự kiện, người dùng; theo dõi VUIHOC.
  - Dashboard: SDK tạo đúng iframe nhúng. Iframe bị chặn chỉ vì cổng 3001 không nằm trong `frame-ancestors` của Superset demo.
- **Image website:** `docker build` image `web` thành công.
- **M2:** huấn luyện lại trên CPU (seed 42), macro-F1 tập vàng **0,794** (baseline 0,503). Chấm 37.559 đánh giá vào
  `dw.fact_review_aspect` của CSDL thử: 19.759 đánh giá có khía cạnh, 22.294 dòng; mất khoảng 60 phút trên CPU. Q2, Q3 trong báo cáo kỹ thuật
  lấy từ kết quả này. Cảnh báo khía cạnh sau khi sửa quy tắc (so với lịch sử hoặc mức chung + 10 điểm): 1 cảnh báo tháng 10
  (Khan Academy, học thuật 60,6%), thay vì báo mọi tháng cho kỹ thuật.

## 4. Chưa kiểm chứng được (cần làm khi áp dụng)

1. **Nhúng Superset hoàn chỉnh trên cổng 3000.** Cần build lại Superset (`docker compose --profile bi up -d --build superset`) để nạp
   `GUEST_ROLE_NAME = "EmbedViewer"` và `setup_embedded.py`. Chưa làm vì sẽ đổi Superset đang dùng cho buổi demo.
2. **Chatbot tầng 2 với Gemini thật.** Từ máy này cả hai mô hình trong `.env` đều hết thời gian chờ 90 giây kể cả với câu hỏi một chữ,
   nên chỉ kiểm bằng LLM giả. Kiểm lại khóa và tên mô hình (`GEMINI_MODEL`) khi có mạng.
3. **Bộ lọc ngôn ngữ, phiên bản trên dashboard.** View đã có; gắn tay trong Superset: thêm dataset `dw.v_review_filter`, tạo native
   filter "Ngôn ngữ" (cột `lang`) và "Phiên bản" (cột `app_version`) cho dashboard 1 và 2, rồi xuất lại YAML.
4. **Hai test cũ `test_alerts.py`** giả định `dw.fact_alert` rỗng; trên CSDL đã có cảnh báo G25 thì báo sai số lượng. Nên sửa test lọc
   theo `metric_name = 'test_hu3'`.

## 5. Áp dụng vào hệ thống chính

```bash
# 1. Lấy tệp từ nhánh dự phòng (ví dụ phần tab Quản trị)
git checkout nhom03-65httt-tung-du-phong -- nhom03-65httt/src/frontend/src/pages/quan-tri   # sau khi commit nhánh dự phòng
# hoặc chép tay từ thư mục project-htkdtm-du-phong nếu nhánh chưa commit
# 2. Migration 0008
docker compose up -d --build migrate api
# 3. Bù cột làm sạch nâng cao cho dữ liệu cũ (khoảng 25 giây)
python -c "import sys; sys.path[:0]=['src/etl','src/etl/load','src/etl/transform']; import common; from load_clean import enrich_quality; c=common.connect(); print(enrich_quality(c)); c.commit()"
# 4. Chấm M2 toàn bộ kho (CPU khoảng 30 đến 40 phút), cần models/m2_absa
PYTHONPATH=src python src/ml/aspects/score_aspects.py --scorer ml.aspects.m2_phobert_model:predict_aspects --model-name M2_phobert_absa
# 5. Website trong Docker
docker compose --profile web --profile bi --profile automation up -d --build
```

## 6. Tác động phụ đã gây ra khi kiểm thử

| Tác động | Có cần dọn không |
|---|---|
| CSDL `eduvision_duphong` trong container PostgreSQL | Xóa khi không dùng: `docker exec eduvision-postgres dropdb -U eduvision eduvision_duphong` |
| Superset demo được thêm vai trò `EmbedViewer` và cấu hình nhúng cho 6 dashboard | Vô hại: chỉ bổ sung, vai trò khách hiện tại vẫn là Gamma |
| `node_modules` dùng chung có thêm gói: `@superset-ui/embedded-sdk`, `vitest`, `@testing-library/*`, `jsdom` | Không ảnh hưởng bản chính |
| `data/logs/pipeline_runs.jsonl` có thêm 1 vòng chạy (nhập tay vào CSDL thử, 18:01 ngày 29/11) | Có thể xóa dòng đó nếu cần số liệu "tự chạy" chính xác |
| Trọng số M2 huấn luyện lại ở `models/m2_absa` của worktree (không đưa lên Git) | Giữ lại để chấm M2 |
