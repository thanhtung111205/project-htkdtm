"""Chay M4 tren review tieng Viet M1 gan nhan tieu cuc va luu tong hop vao DW."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "src" / "etl"))
sys.path.insert(0, str(HERE))

from common import connect  # noqa: E402
from m4_topics import InsufficientReviewsError, MODEL_VERSION, TopicAnalysis, analyze_reviews  # noqa: E402


def fetch_reviews(conn) -> list[tuple[int, str]]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT f.review_key, c.text
            FROM dw.fact_review f
            JOIN dw.fact_review_sentiment s ON s.review_key = f.review_key
            JOIN dw.dim_model m ON m.model_key = s.model_key
            JOIN clean.review_text c ON c.review_key = f.review_key
            WHERE m.model_name = 'M1_phobert'
              AND s.sentiment_label = 'tieu_cuc'
              AND c.lang_guess = 'vi'
              AND coalesce(c.quality_flag, 'ok') = 'ok'
              AND c.near_dup_of IS NULL
            ORDER BY f.review_key
            """
        )
        return cur.fetchall()


def save_analysis(conn, analysis: TopicAnalysis, topic_names: dict[int, str]) -> None:
    scores_json = json.dumps(dict(analysis.silhouette_by_k), ensure_ascii=False)
    with conn.cursor() as cur:
        cur.execute(
            "DELETE FROM dw.fact_review_topic_m4 WHERE model_version = %s AND cluster_id >= %s",
            (MODEL_VERSION, analysis.selected_k),
        )
        for cluster in analysis.clusters:
            cur.execute(
                """
                INSERT INTO dw.fact_review_topic_m4
                    (model_version, cluster_id, selected_k, topic_name, keywords, review_count,
                     silhouette_score, silhouette_sample_count, silhouette_by_k, sample_review_keys, generated_at)
                 VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s, now())
                ON CONFLICT (model_version, cluster_id) DO UPDATE SET
                    selected_k = EXCLUDED.selected_k,
                    topic_name = CASE
                        WHEN EXCLUDED.topic_name IS NOT NULL THEN EXCLUDED.topic_name
                        WHEN dw.fact_review_topic_m4.keywords = EXCLUDED.keywords
                            THEN dw.fact_review_topic_m4.topic_name
                        ELSE NULL
                    END,
                    keywords = EXCLUDED.keywords,
                    review_count = EXCLUDED.review_count,
                    silhouette_score = EXCLUDED.silhouette_score,
                    silhouette_sample_count = EXCLUDED.silhouette_sample_count,
                    silhouette_by_k = EXCLUDED.silhouette_by_k,
                    sample_review_keys = EXCLUDED.sample_review_keys,
                    generated_at = now()
                """,
                (
                    MODEL_VERSION,
                    cluster.cluster_id,
                    analysis.selected_k,
                    topic_names.get(cluster.cluster_id),
                    list(cluster.keywords),
                    cluster.review_count,
                    analysis.silhouette_score,
                    analysis.silhouette_sample_count,
                    scores_json,
                    list(cluster.sample_review_keys),
                ),
            )


def parse_topic_names(values: list[str]) -> dict[int, str]:
    names = {}
    for value in values:
        cluster_text, separator, name = value.partition("=")
        if not separator or not cluster_text.isdigit() or not name.strip():
            raise ValueError("Ten chu de phai co dang CLUSTER_ID=TEN_CHU_DE")
        names[int(cluster_text)] = name.strip()
    return names


def print_analysis(analysis: TopicAnalysis) -> None:
    print(f"Danh gia dau vao: {analysis.input_review_count}")
    print(f"Duoc gom: {analysis.review_count}")
    print(f"Danh gia qua ngan, khong gom duoc: {analysis.short_review_count}")
    print(f"Khong co tu vung TF-IDF: {analysis.vectorization_empty_count}")
    for pipeline in analysis.pipeline_results:
        print(f"\nPipeline {pipeline.method}, so chieu={pipeline.dimensions}")
        if pipeline.unavailable_reason:
            print(f"Khong kha dung: {pipeline.unavailable_reason}")
        else:
            scores = ", ".join(
                f"k={cluster_count}: {score:.4f}"
                for cluster_count, score in pipeline.silhouette_by_k
            )
            print(f"Silhouette: {scores}")
    print(
        f"\nChon pipeline={analysis.selected_method}, k={analysis.selected_k}, "
        f"silhouette={analysis.silhouette_score:.4f} "
        f"(mau {analysis.silhouette_sample_count}/{analysis.review_count})"
    )
    print(f"Ly do chon: {analysis.selection_reason}")
    for cluster in analysis.clusters:
        print(f"\nCum {cluster.cluster_id}: {cluster.review_count} danh gia")
        print("Tu khoa:", ", ".join(cluster.keywords))
        for review_key, text in zip(cluster.sample_review_keys, cluster.sample_texts):
            print(f"  review_key={review_key}: {text}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="M4: chu de danh gia tieng Viet bi M1 gan tieu cuc")
    parser.add_argument("--dry-run", action="store_true", help="in ket qua va hoan tac, khong ghi bang M4")
    parser.add_argument("--topic-name", action="append", default=[], metavar="ID=TEN",
                        help="gan ten thu cong cho cum sau khi doc cac cau mau; co the lap lai")
    args = parser.parse_args(argv)
    topic_names = parse_topic_names(args.topic_name)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    with connect() as conn:
        reviews = fetch_reviews(conn)
        try:
            analysis = analyze_reviews(reviews)
        except InsufficientReviewsError as exc:
            print(f"Danh gia dau vao: {exc.input_count}")
            print(f"Danh gia qua ngan, khong gom duoc: {exc.short_count}")
            print(f"Du dieu kien gom cum: {exc.eligible_count}")
            print(f"Khong the phan cum: {exc}", file=sys.stderr)
            conn.rollback()
            return 2
        invalid_topic_ids = set(topic_names) - {cluster.cluster_id for cluster in analysis.clusters}
        if invalid_topic_ids:
            print(f"Ma cum khong ton tai: {sorted(invalid_topic_ids)}", file=sys.stderr)
            return 2
        print_analysis(analysis)
        if args.dry_run:
            conn.rollback()
            print("Dry-run: khong ghi ket qua M4")
        else:
            save_analysis(conn, analysis, topic_names)
            conn.commit()
            print("Da cap nhat dw.fact_review_topic_m4")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())