-- EduVision BI - Nhóm 03: migration 0012 (việc D25 và D24). Chạy lại nhiều lần không lỗi. Cần migration 0011.
-- Lưu ý: SQL đi qua SQLAlchemy nên không được có ký tự phần trăm ở bất kỳ đâu.

-- D25: thêm bốn loại kiểm tra chất lượng của đề cương mục 6.
ALTER TABLE dw.data_quality_log DROP CONSTRAINT IF EXISTS data_quality_log_check_type_check;
ALTER TABLE dw.data_quality_log ADD CONSTRAINT data_quality_log_check_type_check CHECK (check_type IN
    ('trung_khoa', 'thieu_van_ban', 'sao_ngoai_mien', 'ngay_ngoai_mien', 'mo_coi_khoa_ngoai', 'trung_noi_dung',
     'ty_le_tieng_viet', 'thieu_truong', 'nguon_tra_0', 'phan_bo_sao'));

-- D24: cụm từ nổi bật trong đánh giá tiêu cực của từng nền tảng. Chỉ lưu cụm từ và số đếm, không lưu văn bản.
CREATE TABLE IF NOT EXISTS dw.fact_negative_keyword (
    platform_key  integer NOT NULL REFERENCES dw.dim_platform (platform_key),
    keyword       text NOT NULL,
    review_count  integer NOT NULL CHECK (review_count > 0),
    tfidf         numeric(10,6) NOT NULL,
    keyword_rank  smallint NOT NULL,
    run_at        timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (platform_key, keyword)
);
COMMENT ON TABLE dw.fact_negative_keyword IS 'Từ khóa tiêu cực theo nền tảng (TF-IDF, mỗi nền tảng một tài liệu), tính lại sau mỗi vòng chạy';

DO $$
DECLARE
    r text;
BEGIN
    FOREACH r IN ARRAY ARRAY['superset_ro', 'chatbot_ro'] LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) THEN
            EXECUTE 'GRANT SELECT ON dw.fact_negative_keyword TO ' || quote_ident(r);
        END IF;
    END LOOP;
END
$$;
