-- D24: từ khóa phổ biến trong đánh giá tiếng Việt bị M1 gán tiêu cực.
-- View chỉ lộ từ khóa và số đếm đã tổng hợp; Superset không đọc trực tiếp văn bản đánh giá.
CREATE OR REPLACE VIEW dw.v_negative_keyword AS
WITH negative_reviews AS (
    SELECT f.review_key,
           date_trunc('month', t.full_date)::date AS month_start,
           p.platform_group,
           p.platform_name,
           lower(coalesce(nullif(c.text_norm, ''), c.text, '')) AS review_text
    FROM dw.fact_review f
    JOIN clean.review_text c ON c.review_key = f.review_key
    JOIN dw.dim_time t ON t.time_key = f.time_key
    JOIN dw.dim_platform p ON p.platform_key = f.platform_key
    WHERE f.sentiment_label = 'tieu_cuc'
      AND c.lang_guess = 'vi'
      AND coalesce(c.quality_flag, 'ok') = 'ok'
      AND c.near_dup_of IS NULL
), review_keywords AS (
    SELECT DISTINCT n.review_key,
           n.month_start,
           n.platform_group,
           n.platform_name,
           lower(token.word) AS keyword
    FROM negative_reviews n
    CROSS JOIN LATERAL regexp_split_to_table(
        replace(n.review_text, '_', ' '), '[^[:alpha:]]+'
    ) AS token(word)
    WHERE char_length(token.word) >= 3
      AND lower(token.word) NOT IN (
        'app', 'bài', 'bạn', 'bị', 'bình', 'các', 'cái', 'có', 'còn', 'của',
        'đang', 'đã', 'đánh', 'để', 'đi', 'đó', 'được', 'dụng', 'em', 'game',
        'học', 'hay', 'hơn', 'không', 'khi', 'là', 'lại', 'làm', 'lớp', 'mà',
        'mình', 'mới', 'một', 'này', 'nên', 'nhiều', 'như', 'những', 'ra',
        'rất', 'rồi', 'sau', 'sẽ', 'thì', 'thích', 'trong', 'ứng', 'và', 'vào',
        'vẫn', 'về', 'với', 'vui', 'tốt', 'tôi', 'tuyệt'
      )
)
SELECT month_start,
       platform_group,
       platform_name,
       keyword,
       count(*)::bigint AS review_count
FROM review_keywords
GROUP BY month_start, platform_group, platform_name, keyword
HAVING count(*) >= 5;

COMMENT ON VIEW dw.v_negative_keyword IS
    'Từ khóa trong đánh giá tiếng Việt M1 gán tiêu cực, tổng hợp theo tháng và nền tảng; mỗi hàng tối thiểu 5 đánh giá, không lộ văn bản hay khóa đánh giá';

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'superset_ro') THEN
        EXECUTE 'GRANT SELECT ON dw.v_negative_keyword TO superset_ro';
    END IF;
END
$$;
