-- EduVision BI - Nhóm 03: lượt xem Wikipedia theo tháng và view mức quan tâm gộp với Google Trends.
-- Nguồn: data/raw/context/wiki_pageviews_monthly.csv do src/etl/collectors/wiki_pageviews_collector.py tạo;
-- nạp bằng src/etl/load/load_wiki_pageviews.py (vòng đêm gọi khi tháng trước chưa có số liệu).
-- Chạy sau 07_schema_trends.sql. Chạy lại nhiều lần không lỗi.

CREATE TABLE IF NOT EXISTS clean.wiki_pageviews_monthly (
    month          date        NOT NULL,   -- ngày đầu tháng (chỉ tháng đã kết thúc)
    platform_name  text        NOT NULL,   -- khớp dw.dim_platform.platform_name
    project        text        NOT NULL,   -- ví dụ en.wikipedia, vi.wikipedia
    article        text        NOT NULL,   -- tên bài, dấu cách thay bằng gạch dưới
    views          integer     NOT NULL,   -- lượt xem của người đọc (agent = user, bỏ bot), mọi thiết bị
    platform_group text,                   -- trong_nuoc hoặc quoc_te
    loaded_at      timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (month, platform_name, project, article),
    CONSTRAINT ck_wiki_month_first_day CHECK (extract(day FROM month) = 1),
    CONSTRAINT ck_wiki_views_nonneg CHECK (views >= 0)
);
CREATE INDEX IF NOT EXISTS ix_wiki_pageviews_platform ON clean.wiki_pageviews_monthly (platform_name, month);
COMMENT ON TABLE clean.wiki_pageviews_monthly IS
    'Lượt xem bài Wikipedia theo tháng, nền tảng và bài (Wikimedia Pageviews API). Thước đo quan tâm tuyệt đối, đối chiếu Google Trends trong E3';

-- Mức quan tâm theo nền tảng x tháng cho Superset (chỉ đọc schema dw): Google Trends và tổng lượt xem Wikipedia.
-- Nền tảng không có bài Wikipedia thì wiki_views rỗng (không phải 0).
CREATE OR REPLACE VIEW dw.v_interest_monthly AS
WITH wiki AS (
    SELECT platform_name, month, sum(views)::bigint AS wiki_views, count(*) AS wiki_articles
    FROM clean.wiki_pageviews_monthly
    GROUP BY platform_name, month
)
SELECT coalesce(t.platform_name, w.platform_name) AS platform_name,
       coalesce(t.month, w.month)                 AS month,
       t.interest_scaled_to_anchor                AS trends_scaled_to_anchor,
       t.interest_self_scaled                     AS trends_self_scaled,
       coalesce(t.is_partial, false)              AS trends_is_partial,
       w.wiki_views,
       w.wiki_articles
FROM clean.trends_monthly t
FULL JOIN wiki w ON w.platform_name = t.platform_name AND w.month = t.month;
COMMENT ON VIEW dw.v_interest_monthly IS
    'Mức quan tâm theo nền tảng x tháng: Google Trends (hai thang, không trộn) và tổng lượt xem Wikipedia';

-- Nhật ký ETL: thêm ba bước dữ liệu bối cảnh hằng tháng / hằng ngày do vòng đêm (n8n) chạy.
ALTER TABLE dw.etl_run_log DROP CONSTRAINT IF EXISTS etl_run_log_step_check;
ALTER TABLE dw.etl_run_log ADD CONSTRAINT etl_run_log_step_check
    CHECK (step IN ('collect', 'raw', 'clean', 'dw', 'news', 'platform_period', 'score', 'alert',
                    'trends', 'wiki', 'app_info'));
