-- EduVision BI - Nhóm 03: bổ sung theo đề cương mục 9.2, 11 (migration 0009).
--   1. app.user_account: tài khoản đăng ký trên website (G13). Hai tài khoản trong .env vẫn dùng được như trước.
--   2. app.source_setting: bật/tắt từng nguồn của từng nền tảng từ trang Quản trị (G13, quản lý nguồn).
--   3. dw.v_review_filter: view cho Superset có ngôn ngữ, phiên bản, giờ, thứ (G8, G26), không có văn bản đánh giá.
--   4. chatbot_ro: vai trò CHỈ ĐỌC cho chatbot tầng 2 (Text-to-SQL, mục 11). NOLOGIN, API dùng SET ROLE trong
--      giao dịch READ ONLY nên không cần thêm mật khẩu nào.
--   5. clean.review_text thêm cột làm sạch nâng cao (G5, G6, mục 6): bản chuẩn hóa cho mô hình, cờ chất lượng, số câu,
--      vân tay simhash và khóa bản gốc nếu gần trùng. Văn bản gốc đã làm sạch giữ nguyên ở cột text.
-- Chạy lại nhiều lần không lỗi.

CREATE SCHEMA IF NOT EXISTS app;
COMMENT ON SCHEMA app IS 'Dữ liệu vận hành của website (tài khoản, cấu hình nguồn); tách khỏi kho dw';

-- ---------------------------------------------------------------- 1. tài khoản người dùng
CREATE TABLE IF NOT EXISTS app.user_account (
    user_id        integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    username       text NOT NULL CHECK (username ~ '^[a-z0-9_.]{3,40}$'),
    full_name      text,
    email          text CHECK (email IS NULL OR email ~ '^[^@\s]+@[^@\s]+\.[^@\s]+$'),
    password_hash  text NOT NULL,
    role           text NOT NULL DEFAULT 'viewer' CHECK (role IN ('admin', 'viewer')),
    is_active      boolean NOT NULL DEFAULT true,
    created_at     timestamptz NOT NULL DEFAULT now(),
    last_login_at  timestamptz
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_user_account_username ON app.user_account (lower(username));
COMMENT ON TABLE app.user_account IS 'Tài khoản đăng ký trên website. Mật khẩu chỉ lưu bản băm bcrypt; tự đăng ký luôn nhận vai trò viewer, chỉ Admin nâng quyền';

-- ---------------------------------------------------------------- 2. cấu hình nguồn
CREATE TABLE IF NOT EXISTS app.source_setting (
    platform_id  text NOT NULL,
    source       text NOT NULL CHECK (source IN ('google_play', 'app_store', 'youtube', 'news')),
    enabled      boolean NOT NULL DEFAULT true,
    note         text,
    updated_at   timestamptz NOT NULL DEFAULT now(),
    updated_by   text,
    PRIMARY KEY (platform_id, source)
);
COMMENT ON TABLE app.source_setting IS 'Bật/tắt thu thập theo nền tảng và nguồn. Không có dòng = bật (mặc định của config/platforms.yml); run_pipeline.py đọc bảng này trước khi gọi collector';

-- ---------------------------------------------------------------- 2b. cá nhân hóa: theo dõi nền tảng
-- Khóa theo username (không theo user_id) để cả hai tài khoản cấu hình trong .env cũng theo dõi được.
CREATE TABLE IF NOT EXISTS app.platform_follow (
    username      text NOT NULL,
    platform_name text NOT NULL,
    min_severity  text NOT NULL DEFAULT 'thap' CHECK (min_severity IN ('thap', 'trung_binh', 'cao')),
    metrics       text[] NOT NULL DEFAULT '{}',   -- rỗng = mọi loại cảnh báo; ví dụ {negative_rate_2w,share_of_voice_drop}
    note          text,
    created_at    timestamptz NOT NULL DEFAULT now(),
    updated_at    timestamptz NOT NULL DEFAULT now(),
    last_seen_at  timestamptz,                     -- lần cuối người dùng mở hộp cảnh báo riêng: tính số cảnh báo chưa xem
    PRIMARY KEY (username, platform_name)
);
COMMENT ON TABLE app.platform_follow IS 'Nền tảng mỗi người dùng theo dõi kèm mức độ cảnh báo tối thiểu và loại chỉ số; GET /api/v1/me/alerts lọc fact_alert theo bảng này';

-- ---------------------------------------------------------------- 5. làm sạch nâng cao
ALTER TABLE clean.review_text ADD COLUMN IF NOT EXISTS text_norm text;
ALTER TABLE clean.review_text ADD COLUMN IF NOT EXISTS quality_flag text;
ALTER TABLE clean.review_text ADD COLUMN IF NOT EXISTS sentence_count smallint;
ALTER TABLE clean.review_text ADD COLUMN IF NOT EXISTS simhash bigint;
ALTER TABLE clean.review_text ADD COLUMN IF NOT EXISTS near_dup_of bigint REFERENCES clean.review_text (review_key);
ALTER TABLE clean.review_text DROP CONSTRAINT IF EXISTS ck_review_text_quality_flag;
ALTER TABLE clean.review_text ADD CONSTRAINT ck_review_text_quality_flag
    CHECK (quality_flag IS NULL OR quality_flag IN ('ok', 'qua_ngan', 'ky_tu_lap', 'chi_emoji'));
COMMENT ON COLUMN clean.review_text.text_norm IS 'Bản chuẩn hóa cho mô hình: chữ thường, viết tắt thành từ đầy đủ, emoji thành từ cảm xúc (text_quality.normalize_for_model)';
COMMENT ON COLUMN clean.review_text.quality_flag IS 'ok, qua_ngan (dưới 2 từ có nghĩa), ky_tu_lap, chi_emoji. Phân tích chính lọc quality_flag = ok; không xóa dòng để giữ nguyên số liệu đối chiếu';
COMMENT ON COLUMN clean.review_text.near_dup_of IS 'Khóa đánh giá gốc sớm nhất gần giống (simhash, khoảng cách Hamming <= 3, từ 6 từ trở lên); rỗng nếu không trùng';

-- ---------------------------------------------------------------- 3. view lọc cho Superset
CREATE INDEX IF NOT EXISTS ix_review_raw_source_review ON raw.review_raw (source, review_id);

CREATE OR REPLACE VIEW dw.v_review_filter AS
SELECT f.review_key,
       t.full_date,
       t.year,
       t.month,
       t.day_of_week,
       t.is_weekend,
       f.hour_key,
       p.platform_name,
       p.platform_group,
       p.category,
       s.source_name,
       coalesce(c.lang_guess, 'other') AS lang,
       coalesce(v.app_version, 'khong_ro') AS app_version,
       f.rating,
       f.thumbs_up,
       f.review_length,
       coalesce(f.sentiment_label, rs.sentiment_label) AS sentiment_label,
       f.is_mismatch,
       coalesce(c.quality_flag, 'ok') AS quality_flag,
       c.near_dup_of IS NOT NULL AS is_near_duplicate
FROM dw.fact_review f
JOIN clean.review_text c ON c.review_key   = f.review_key
JOIN dw.dim_time       t ON t.time_key     = f.time_key
JOIN dw.dim_platform   p ON p.platform_key = f.platform_key
JOIN dw.dim_source     s ON s.source_key   = f.source_key
LEFT JOIN dw.fact_review_sentiment rs ON rs.review_key = f.review_key
LEFT JOIN LATERAL (
    SELECT r.app_version
    FROM raw.review_raw r
    WHERE r.source = c.source AND r.review_id = c.review_id AND r.app_version IS NOT NULL AND r.app_version <> ''
    ORDER BY r.crawled_at DESC NULLS LAST
    LIMIT 1
) v ON true;
COMMENT ON VIEW dw.v_review_filter IS 'Một dòng mỗi đánh giá kèm ngôn ngữ (vi/other), phiên bản ứng dụng, giờ, thứ, nhãn M1: nguồn cho bộ lọc dùng chung ngôn ngữ và phiên bản của dashboard (mục 9.2). Không có văn bản đánh giá';

CREATE OR REPLACE VIEW dw.v_aspect_month AS
SELECT p.platform_name,
       date_trunc('month', t.full_date)::date AS month_start,
       a.aspect_name,
       count(*)                                              AS mentions,
       count(*) FILTER (WHERE ra.sentiment_label = 'tieu_cuc') AS negative_mentions,
       round(avg(ra.sentiment_score)::numeric, 3)            AS avg_sentiment_score
FROM dw.fact_review_aspect ra
JOIN dw.dim_aspect   a ON a.aspect_key   = ra.aspect_key
JOIN dw.dim_platform p ON p.platform_key = ra.platform_key
JOIN dw.dim_time     t ON t.time_key     = ra.time_key
GROUP BY 1, 2, 3;
COMMENT ON VIEW dw.v_aspect_month IS 'Số lượt nhắc và lượt nhắc tiêu cực theo nền tảng, tháng, khía cạnh (từ M2); dùng cho dashboard 3, trang Khía cạnh và cảnh báo khía cạnh';

-- ---------------------------------------------------------------- 4. vai trò chỉ đọc cho chatbot tầng 2
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'chatbot_ro') THEN
        CREATE ROLE chatbot_ro NOLOGIN;
    END IF;
END
$$;
GRANT USAGE ON SCHEMA dw TO chatbot_ro;
GRANT SELECT ON ALL TABLES IN SCHEMA dw TO chatbot_ro;
ALTER DEFAULT PRIVILEGES IN SCHEMA dw GRANT SELECT ON TABLES TO chatbot_ro;
-- Không cấp clean, raw, app: chatbot không đọc được văn bản đánh giá, tài khoản hay cấu hình.
-- Người dùng kết nối của API được phép SET ROLE chatbot_ro.
DO $$
BEGIN
    EXECUTE 'GRANT chatbot_ro TO ' || quote_ident(current_user);
END
$$;
