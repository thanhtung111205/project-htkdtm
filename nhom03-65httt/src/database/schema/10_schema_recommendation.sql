-- EduVision BI - Nhóm 03: bảng khuyến nghị tự sinh dw.fact_recommendation (migration 0010, việc D9).
-- Người ghi: bộ sinh khuyến nghị của Hưng (I5, X2). Người đọc: Superset (superset_ro), chatbot (chatbot_ro), API.
-- Grain: một khuyến nghị cho một nền tảng, một ngày, một khía cạnh, một nguồn sinh.
-- Chạy lại nhiều lần không lỗi, không sinh dòng trùng. Cần migration 0009 đã áp dụng (vai trò chatbot_ro).
-- Lưu ý: SQL đi qua SQLAlchemy nên không được có ký tự phần trăm ở bất kỳ đâu (kể cả chú thích); ghép tên vai trò bằng quote_ident như tệp 09.

CREATE TABLE IF NOT EXISTS dw.fact_recommendation (
    recommendation_key bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    platform_key       integer NOT NULL REFERENCES dw.dim_platform (platform_key),
    time_key           integer NOT NULL REFERENCES dw.dim_time (time_key),          -- ngày sinh khuyến nghị
    aspect_name        text    NOT NULL DEFAULT 'Tổng thể',                         -- Technical, Academic, ... hoặc 'Tổng thể'
    nguon              text    NOT NULL,                                            -- loại nguồn sinh: cảnh báo, dự báo, khía cạnh, sự kiện...
    insight            text    NOT NULL,                                            -- phát hiện: điều gì đang xảy ra
    so_lieu            jsonb   NOT NULL DEFAULT '{}'::jsonb,                        -- số liệu dẫn chứng (kỳ, tỷ lệ, ngưỡng...)
    hanh_dong          text    NOT NULL,                                            -- hành động đề xuất
    bo_phan            text,                                                        -- bộ phận phụ trách
    tac_dong           text    CHECK (tac_dong IS NULL OR tac_dong IN ('thap', 'trung_binh', 'cao')),
    khan_cap           text    CHECK (khan_cap IS NULL OR khan_cap IN ('thap', 'trung_binh', 'cao')),
    tin_cay            numeric(4,3) CHECK (tin_cay IS NULL OR tin_cay BETWEEN 0 AND 1),
    diem_uu_tien       numeric(6,2) CHECK (diem_uu_tien IS NULL OR diem_uu_tien >= 0),
    model_name         text,                                                        -- mô hình hoặc bộ quy tắc đã sinh (rỗng nếu thuần quy tắc)
    created_at         timestamptz NOT NULL DEFAULT now(),
    -- Khóa chạy lại: ghi lại cùng ngày, nền tảng, khía cạnh, nguồn thì cập nhật (ON CONFLICT ON CONSTRAINT), không thêm dòng.
    CONSTRAINT uq_fact_recommendation UNIQUE (platform_key, time_key, aspect_name, nguon)
);
CREATE INDEX IF NOT EXISTS ix_fact_recommendation_time     ON dw.fact_recommendation (time_key);
CREATE INDEX IF NOT EXISTS ix_fact_recommendation_priority ON dw.fact_recommendation (diem_uu_tien DESC);

COMMENT ON TABLE dw.fact_recommendation IS 'Khuyến nghị tự sinh, grain: một khuyến nghị cho (nền tảng, ngày, khía cạnh, nguồn). Ghi lại thì ON CONFLICT ON CONSTRAINT uq_fact_recommendation DO UPDATE';
COMMENT ON COLUMN dw.fact_recommendation.aspect_name IS 'Tên khía cạnh (Technical, Academic, Customer Service, Pricing, Other) hoặc Tổng thể nếu khuyến nghị không theo khía cạnh; NOT NULL để khóa duy nhất hoạt động';
COMMENT ON COLUMN dw.fact_recommendation.nguon IS 'Nguồn sinh khuyến nghị (ví dụ cảnh báo, dự báo, khía cạnh, sự kiện); giá trị cụ thể do bộ sinh của Hưng quy định';
COMMENT ON COLUMN dw.fact_recommendation.so_lieu IS 'Số liệu dẫn chứng dạng JSON; mọi con số trong insight phải truy lại được từ đây';
COMMENT ON COLUMN dw.fact_recommendation.tac_dong IS 'Mức tác động: thap, trung_binh, cao';
COMMENT ON COLUMN dw.fact_recommendation.khan_cap IS 'Mức khẩn cấp: thap, trung_binh, cao';
COMMENT ON COLUMN dw.fact_recommendation.tin_cay IS 'Độ tin cậy từ 0 đến 1';
COMMENT ON COLUMN dw.fact_recommendation.diem_uu_tien IS 'Điểm ưu tiên để xếp hạng (cao hơn = làm trước), từ 0 trở lên';

-- ---------------------------------------------------------------- quyền đọc
-- superset_ro do register_dw.py tạo khi Superset khởi động nên có thể chưa tồn tại lúc chạy migration;
-- khi đó quyền sẽ do register_dw.py cấp (GRANT SELECT ON ALL TABLES và default privileges).
-- chatbot_ro do tệp 09 tạo.
DO $$
DECLARE
    r text;
BEGIN
    FOREACH r IN ARRAY ARRAY['superset_ro', 'chatbot_ro'] LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) THEN
            EXECUTE 'GRANT SELECT ON dw.fact_recommendation TO ' || quote_ident(r);
        END IF;
    END LOOP;
END
$$;
