"""M4: gom chu de danh gia tieng Viet bi M1 gan nhan tieu cuc."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

RANDOM_STATE = 42
MIN_K = 3
MAX_K = 8
TARGET_K = 5
SILHOUETTE_SAMPLE_SIZE = 5000
MODEL_VERSION = "m4_tfidf_kmeans_v1"


@dataclass(frozen=True)
class TopicCluster:
    cluster_id: int
    review_count: int
    keywords: tuple[str, ...]
    sample_review_keys: tuple[int, ...]
    sample_texts: tuple[str, ...]


@dataclass(frozen=True)
class TopicAnalysis:
    silhouette_by_k: tuple[tuple[int, float], ...]
    selected_k: int
    silhouette_score: float
    silhouette_sample_count: int
    review_count: int
    clusters: tuple[TopicCluster, ...]


def _short_text(text: str, max_length: int = 240) -> str:
    normalized = " ".join(text.split())
    if len(normalized) <= max_length:
        return normalized
    return normalized[: max_length - 3].rstrip() + "..."


def vietnamese_tokenize(text: str) -> list[str]:
    from underthesea import word_tokenize

    return word_tokenize(" ".join(text.split()), format="text").lower().split()


def select_best_k(scores: dict[int, float]) -> int:
    if not scores:
        raise ValueError("Khong co diem silhouette hop le")
    return max(
        scores,
        key=lambda cluster_count: (
            scores[cluster_count],
            -abs(cluster_count - TARGET_K),
            -cluster_count,
        ),
    )


def analyze_reviews(
    reviews: Sequence[tuple[int, str]],
    *,
    min_k: int = MIN_K,
    max_k: int = MAX_K,
    random_state: int = RANDOM_STATE,
    top_terms: int = 10,
    sample_size: int = 3,
    tokenize: Callable[[str], Sequence[str]] = vietnamese_tokenize,
) -> TopicAnalysis:
    cleaned = [(key, " ".join(text.split())) for key, text in reviews if text and text.strip()]
    if min_k < 2 or max_k < min_k:
        raise ValueError("Khoang k khong hop le")
    if len(cleaned) <= min_k:
        raise ValueError(f"Can it nhat {min_k + 1} danh gia co van ban")

    import numpy as np
    from sklearn.cluster import KMeans
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics import silhouette_score

    vectorizer = TfidfVectorizer(
        lowercase=True,
        tokenizer=tokenize,
        token_pattern=None,
        ngram_range=(1, 2),
        min_df=2,
        max_df=0.98,
        max_features=30000,
        sublinear_tf=True,
    )
    try:
        matrix = vectorizer.fit_transform(text for _, text in cleaned)
    except ValueError as exc:
        error_message = str(exc).lower()
        if "empty vocabulary" in error_message or "no terms remain" in error_message:
            raise ValueError("Khong co tu hoac cum tu lap lai de tao TF-IDF") from exc
        raise

    nonempty_rows = np.asarray(matrix.getnnz(axis=1)).ravel() > 0
    cleaned = [review for review, keep in zip(cleaned, nonempty_rows) if keep]
    matrix = matrix[nonempty_rows]
    if len(cleaned) <= min_k:
        raise ValueError("Khong du danh gia co tu vung TF-IDF de gom cum")

    upper_k = min(max_k, len(cleaned) - 1)
    silhouette_sample_count = min(SILHOUETTE_SAMPLE_SIZE, len(cleaned))
    scores: dict[int, float] = {}
    fitted: dict[int, tuple[KMeans, object]] = {}
    for cluster_count in range(min_k, upper_k + 1):
        model = KMeans(n_clusters=cluster_count, n_init=10, random_state=random_state)
        labels = model.fit_predict(matrix)
        if np.unique(labels).size != cluster_count:
            continue
        scores[cluster_count] = float(
            silhouette_score(
                matrix,
                labels,
                metric="cosine",
                sample_size=silhouette_sample_count,
                random_state=random_state,
            )
        )
        fitted[cluster_count] = (model, labels)

    if not scores:
        raise ValueError("Khong tinh duoc silhouette cho cac gia tri k da thu")

    selected_k = select_best_k(scores)
    selected_model, labels = fitted[selected_k]
    terms = vectorizer.get_feature_names_out()
    result_clusters = []

    for cluster_id in range(selected_k):
        indexes = np.flatnonzero(labels == cluster_id)
        centroid = np.asarray(matrix[indexes].mean(axis=0)).ravel()
        term_indexes = sorted(range(len(terms)), key=lambda index: (-centroid[index], terms[index]))
        keywords = tuple(terms[index] for index in term_indexes[:top_terms] if centroid[index] > 0)
        distances = selected_model.transform(matrix[indexes])[:, cluster_id]
        representative_order = np.argsort(distances, kind="stable")[:sample_size]
        representative_indexes = tuple(int(indexes[index]) for index in representative_order)
        sample_texts = tuple(_short_text(cleaned[index][1]) for index in representative_indexes)
        sample_review_keys = tuple(cleaned[index][0] for index in representative_indexes)
        result_clusters.append(
            TopicCluster(cluster_id, len(indexes), keywords, sample_review_keys, sample_texts)
        )

    return TopicAnalysis(
        silhouette_by_k=tuple(sorted(scores.items())),
        selected_k=selected_k,
        silhouette_score=scores[selected_k],
        silhouette_sample_count=silhouette_sample_count,
        review_count=len(cleaned),
        clusters=tuple(result_clusters),
    )