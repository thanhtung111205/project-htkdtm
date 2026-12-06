-- M4: ket qua chu de danh gia tieng Viet bi M1 gan nhan tieu cuc.
CREATE TABLE IF NOT EXISTS dw.fact_review_topic_m4 (
    model_version       text        NOT NULL,
    cluster_id          smallint    NOT NULL CHECK (cluster_id >= 0),
    selected_k          smallint    NOT NULL CHECK (selected_k BETWEEN 3 AND 8),
    topic_name          text,
    keywords            text[]      NOT NULL,
    review_count        integer     NOT NULL CHECK (review_count > 0),
    silhouette_score    numeric(6,5) NOT NULL CHECK (silhouette_score BETWEEN -1 AND 1),
    silhouette_sample_count integer NOT NULL CHECK (silhouette_sample_count > 2),
    silhouette_by_k     jsonb       NOT NULL,
    sample_review_keys  bigint[]    NOT NULL,
    generated_at        timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (model_version, cluster_id)
);
COMMENT ON TABLE dw.fact_review_topic_m4 IS
    'M4: tong hop cum danh gia tieu cuc; chi luu tu khoa, thong ke va khoa cac review mau, khong luu van ban';

DO $$
DECLARE
    role_name text;
BEGIN
    FOREACH role_name IN ARRAY ARRAY['superset_ro', 'chatbot_ro'] LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = role_name) THEN
            EXECUTE 'GRANT SELECT ON dw.fact_review_topic_m4 TO ' || quote_ident(role_name);
        END IF;
    END LOOP;
END
$$;