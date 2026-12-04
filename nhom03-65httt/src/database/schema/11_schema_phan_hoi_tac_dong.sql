-- EduVision BI - Nhóm 03: migration 0011 (việc X2 và I5). Chạy lại nhiều lần không lỗi. Cần migration 0010.
-- Lưu ý: SQL đi qua SQLAlchemy nên không được có ký tự phần trăm ở bất kỳ đâu.

-- X2: người dùng đồng ý hay không với nhãn AI. Khóa theo username để cả hai tài khoản cấu hình trong .env dùng được.
CREATE TABLE IF NOT EXISTS app.review_feedback (
    username     text NOT NULL,
    review_key   bigint NOT NULL,
    label_type   text NOT NULL CHECK (label_type IN ('sentiment', 'aspect')),
    label_value  text NOT NULL,           -- nhãn cảm xúc, hoặc tên khía cạnh
    model_name   text NOT NULL,
    dong_y       boolean NOT NULL,
    created_at   timestamptz NOT NULL DEFAULT now(),
    updated_at   timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (username, review_key, label_type, label_value)
);
CREATE INDEX IF NOT EXISTS ix_review_feedback_review ON app.review_feedback (review_key);
COMMENT ON TABLE app.review_feedback IS 'Phản hồi đồng ý hoặc không đồng ý với nhãn M1, M2 của một đánh giá; bấm lại thì cập nhật, không thêm dòng';

-- I5: ảnh hưởng của tỷ lệ đánh giá chê từng khía cạnh lên Sentiment Index và BHI (hồi quy gộp, hiệu ứng trong nền tảng).
CREATE TABLE IF NOT EXISTS dw.fact_driver_impact (
    target        text NOT NULL CHECK (target IN ('sentiment_index', 'bhi')),
    aspect_name   text NOT NULL,
    effect        numeric(10,4) NOT NULL,  -- số điểm chỉ số thay đổi khi tỷ lệ đánh giá chê khía cạnh tăng 1 điểm phần trăm
    ci_low        numeric(10,4) NOT NULL,
    ci_high       numeric(10,4) NOT NULL,
    beta_std      numeric(10,4) NOT NULL,  -- hệ số chuẩn hóa
    n_rows        integer NOT NULL,        -- số dòng nền tảng x tháng
    n_platforms   integer NOT NULL,
    r2            numeric(6,4) NOT NULL,   -- phần biến thiên trong nền tảng được giải thích
    run_at        timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (target, aspect_name)
);
COMMENT ON TABLE dw.fact_driver_impact IS 'Yếu tố tác động (I5). Tương quan trong cùng nền tảng qua các tháng, không phải quan hệ nhân quả';

DO $$
DECLARE
    r text;
BEGIN
    FOREACH r IN ARRAY ARRAY['superset_ro', 'chatbot_ro'] LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) THEN
            EXECUTE 'GRANT SELECT ON dw.fact_driver_impact TO ' || quote_ident(r);
        END IF;
    END LOOP;
END
$$;
