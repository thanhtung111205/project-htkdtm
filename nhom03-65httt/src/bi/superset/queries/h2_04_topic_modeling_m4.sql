-- H2-M4: Phân cụm chủ đề tiêu cực (Topic Modeling)
-- Dữ liệu từ model M4 tfidf_kmeans_v1
SELECT
    topic_name,
    review_count,
    keywords,
    silhouette_score,
    generated_at
FROM dw.fact_review_topic_m4
WHERE model_version = 'm4_tfidf_kmeans_v1'
ORDER BY review_count DESC;
