"""M4: gom chu de danh gia tieng Viet bi M1 gan nhan tieu cuc."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Sequence
from dataclasses import dataclass

RANDOM_STATE = 42
MIN_K = 3
MAX_K = 8
TARGET_K = 5
MIN_REVIEW_TOKENS = 4
MIN_SAMPLE_TOKENS = 6
SILHOUETTE_SAMPLE_SIZE = 5000
SILHOUETTE_NEAR_TIE = 0.01
SVD_TARGET_DIMENSIONS = 100
MODEL_VERSION = "m4_tfidf_kmeans_v1"

ABBREVIATION_MAP = {
    "ko": "không",
    "k": "không",
    "hok": "không",
    "hong": "không",
    "hông": "không",
    "khong": "không",
    "đc": "được",
    "dc": "được",
    "j": "gì",
    "r": "rồi",
    "mk": "mình",
    "mik": "mình",
    "vs": "với",
}

STOPWORDS = frozenset("""
a à ạ á ai anh ấy ba bác bạn bài bằng bao bảo bây_giờ bên biết bình bộ bởi cả các cái cần càng chả chẳng chỉ chị chiếc cho chứ chuyện có có_thể còn cô cũng cùng của cứ dành dạy dù dùng dụng đã đang đánh_giá đâu đây đấy đến đều đi điều đó đúng em gần giờ giúp hay hết hoàn_toàn hơn khi kể là lại làm lên lúc luôn mà mấy mình mỗi một mới muốn nào này nay nên nếu ngày ngoài người nhá nhé nhỉ nhiều như nhưng những nó nữa ở ô ông phải phần qua quá ra rằng rất rồi sao sau sẽ so tại thật thấy thế thêm thì thích thôi thử tiếp tới toàn tôi tốt trên trong trước từ từng ứng_dụng app và vài vào vẫn vậy về vì việc với vui xin xong ý ơi ừ nói gì khá lắm hơi
""".split())
PROTECTED_TERMS = frozenset({"không", "chưa", "lỗi", "bị", "mất", "trừ"})
STOPWORDS = STOPWORDS - PROTECTED_TERMS

_ABBREVIATION_PATTERN = re.compile(r"(?<!\w)[^\W_]+(?!\w)", re.UNICODE)
_TOKEN_PATTERN = re.compile(r"^[^\W\d_]+(?:_[^\W\d_]+)*$", re.UNICODE)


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
    input_review_count: int
    short_review_count: int
    vectorization_empty_count: int
    selected_method: str
    selection_reason: str
    pipeline_results: tuple["PipelineResult", ...]


@dataclass(frozen=True)
class PipelineResult:
    method: str
    dimensions: int
    silhouette_by_k: tuple[tuple[int, float], ...]
    selected_k: int | None
    silhouette_score: float | None
    clusters: tuple[TopicCluster, ...]
    unavailable_reason: str | None = None


class InsufficientReviewsError(ValueError):
    def __init__(self, input_count: int, short_count: int, eligible_count: int, reason: str):
        self.input_count = input_count
        self.short_count = short_count
        self.eligible_count = eligible_count
        super().__init__(f"Can it nhat {MIN_K + 1} danh gia du dieu kien de gom cum. {reason}")


def _short_text(text: str, max_length: int = 240) -> str:
    normalized = " ".join(text.split())
    if len(normalized) <= max_length:
        return normalized
    return normalized[: max_length - 3].rstrip() + "..."


def vietnamese_tokenize(text: str) -> list[str]:
    from underthesea import word_tokenize

    return word_tokenize(" ".join(text.split()), format="text").lower().split()


def normalize_abbreviations(text: str) -> str:
    normalized = unicodedata.normalize("NFC", text).casefold()
    return _ABBREVIATION_PATTERN.sub(
        lambda match: ABBREVIATION_MAP.get(match.group(0), match.group(0)),
        normalized,
    )


def clean_tokens(tokens: Sequence[str]) -> list[str]:
    cleaned = []
    for raw_token in tokens:
        token = unicodedata.normalize("NFC", str(raw_token)).casefold().strip()
        token = ABBREVIATION_MAP.get(token, token)
        if not _TOKEN_PATTERN.fullmatch(token) or len(token.replace("_", "")) < 2:
            continue
        if token in STOPWORDS:
            continue
        cleaned.append(token)
    return cleaned


def _cluster_pipeline(
    method: str,
    dimensions: int,
    vectors,
    tfidf_matrix,
    terms,
    reviews: Sequence[tuple[int, str, tuple[str, ...]]],
    *,
    min_k: int,
    max_k: int,
    random_state: int,
    top_terms: int,
    sample_size: int,
    silhouette_sample_count: int,
    np,
    kmeans_type,
    silhouette_function,
) -> PipelineResult:
    upper_k = min(max_k, len(reviews) - 1)
    scores = {}
    fitted_models = {}
    for cluster_count in range(min_k, upper_k + 1):
        model = kmeans_type(n_clusters=cluster_count, n_init=10, random_state=random_state)
        labels = model.fit_predict(vectors)
        if np.unique(labels).size != cluster_count:
            continue
        scores[cluster_count] = float(
            silhouette_function(
                vectors,
                labels,
                metric="cosine",
                sample_size=silhouette_sample_count,
                random_state=random_state,
            )
        )
        fitted_models[cluster_count] = (model, labels)

    if not scores:
        return PipelineResult(
            method=method,
            dimensions=dimensions,
            silhouette_by_k=(),
            selected_k=None,
            silhouette_score=None,
            clusters=(),
            unavailable_reason="KMeans khong tao du cac cum hop le trong k=3..8",
        )

    selected_k = select_best_k(scores)
    selected_model, labels = fitted_models[selected_k]
    clusters = []
    for cluster_id in range(selected_k):
        indexes = np.flatnonzero(labels == cluster_id)
        tfidf_centroid = np.asarray(tfidf_matrix[indexes].mean(axis=0)).ravel()
        term_indexes = sorted(range(len(terms)), key=lambda index: (-tfidf_centroid[index], terms[index]))
        keywords = tuple(terms[index] for index in term_indexes[:top_terms] if tfidf_centroid[index] > 0)
        eligible_sample_indexes = [index for index in indexes if len(reviews[index][2]) >= MIN_SAMPLE_TOKENS]

        if eligible_sample_indexes:
            distances = selected_model.transform(vectors[eligible_sample_indexes])[:, cluster_id]
            sample_order = sorted(
                range(len(eligible_sample_indexes)),
                key=lambda offset: (
                    float(distances[offset]),
                    reviews[eligible_sample_indexes[offset]][0],
                ),
            )[:sample_size]
            representatives = [eligible_sample_indexes[offset] for offset in sample_order]
        else:
            representatives = []

        clusters.append(
            TopicCluster(
                cluster_id=cluster_id,
                review_count=len(indexes),
                keywords=keywords,
                sample_review_keys=tuple(reviews[index][0] for index in representatives),
                sample_texts=tuple(_short_text(reviews[index][1]) for index in representatives),
            )
        )

    return PipelineResult(
        method=method,
        dimensions=dimensions,
        silhouette_by_k=tuple(sorted(scores.items())),
        selected_k=selected_k,
        silhouette_score=scores[selected_k],
        clusters=tuple(clusters),
    )


def _summary_coverage(result: PipelineResult) -> float:
    if not result.clusters:
        return 0.0
    readable_clusters = sum(bool(cluster.keywords) and bool(cluster.sample_texts) for cluster in result.clusters)
    return readable_clusters / len(result.clusters)


def _select_pipeline(results: Sequence[PipelineResult]) -> tuple[PipelineResult, str]:
    available = [result for result in results if result.silhouette_score is not None]
    if not available:
        raise ValueError("Khong pipeline nao tinh duoc silhouette hop le")

    tfidf_result = next((result for result in available if result.method == "tfidf"), None)
    svd_result = next((result for result in available if result.method == "tfidf_svd"), None)
    if tfidf_result is None:
        return available[0], "TF-IDF goc khong kha dung; chon pipeline hop le duy nhat"
    if svd_result is None:
        return tfidf_result, "TruncatedSVD khong kha dung; chon TF-IDF goc"

    score_gap = float(svd_result.silhouette_score) - float(tfidf_result.silhouette_score)
    if abs(score_gap) < SILHOUETTE_NEAR_TIE:
        return (
            tfidf_result,
            f"Chenh lech silhouette {score_gap:+.4f} nho hon {SILHOUETTE_NEAR_TIE:.2f}; "
            "uu tien TF-IDF goc de de dien giai",
        )

    higher, lower = (svd_result, tfidf_result) if score_gap > 0 else (tfidf_result, svd_result)
    if _summary_coverage(higher) < _summary_coverage(lower):
        return lower, (
            f"{higher.method} silhouette cao hon nhung do phu tu khoa/cau mau thap hon; "
            f"uu tien {lower.method} de de dien giai"
        )
    return higher, f"{higher.method} silhouette cao hon {abs(score_gap):.4f} va do phu tom tat khong thap hon"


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
    if min_k < 2 or max_k < min_k:
        raise ValueError("Khoang k khong hop le")

    input_review_count = len(reviews)
    short_review_count = 0
    prepared_reviews = []
    for review_key, text in reviews:
        original_text = text or ""
        normalized_text = normalize_abbreviations(original_text)
        tokens = clean_tokens(tokenize(normalized_text))
        if len(tokens) < MIN_REVIEW_TOKENS:
            short_review_count += 1
            continue
        prepared_reviews.append((review_key, original_text, tuple(tokens)))

    if len(prepared_reviews) <= min_k:
        raise InsufficientReviewsError(
            input_review_count,
            short_review_count,
            len(prepared_reviews),
            "Khong du review con lai sau khi loai danh gia duoi 4 token",
        )

    import numpy as np
    from sklearn.cluster import KMeans
    from sklearn.decomposition import TruncatedSVD
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics import silhouette_score

    vectorizer = TfidfVectorizer(
        lowercase=False,
        tokenizer=str.split,
        token_pattern=None,
        ngram_range=(1, 2),
        min_df=2,
        max_df=0.98,
        max_features=30000,
        sublinear_tf=True,
    )
    try:
        matrix = vectorizer.fit_transform(" ".join(tokens) for _, _, tokens in prepared_reviews)
    except ValueError as exc:
        error_message = str(exc).lower()
        if "empty vocabulary" in error_message or "no terms remain" in error_message:
            raise InsufficientReviewsError(
                input_review_count,
                short_review_count,
                len(prepared_reviews),
                "Khong co tu lap lai de tao TF-IDF",
            ) from exc
        raise

    nonempty_rows = np.asarray(matrix.getnnz(axis=1)).ravel() > 0
    vectorization_empty_count = int((~nonempty_rows).sum())
    prepared_reviews = [review for review, keep in zip(prepared_reviews, nonempty_rows) if keep]
    matrix = matrix[nonempty_rows]
    if len(prepared_reviews) <= min_k:
        raise InsufficientReviewsError(
            input_review_count,
            short_review_count,
            len(prepared_reviews),
            "Khong du review co tu vung TF-IDF sau khi loai review rong",
        )

    silhouette_sample_count = min(SILHOUETTE_SAMPLE_SIZE, len(prepared_reviews))
    terms = vectorizer.get_feature_names_out()
    pipeline_results = [
        _cluster_pipeline(
            method="tfidf",
            dimensions=matrix.shape[1],
            vectors=matrix,
            tfidf_matrix=matrix,
            terms=terms,
            reviews=prepared_reviews,
            min_k=min_k,
            max_k=max_k,
            random_state=random_state,
            top_terms=top_terms,
            sample_size=sample_size,
            silhouette_sample_count=silhouette_sample_count,
            np=np,
            kmeans_type=KMeans,
            silhouette_function=silhouette_score,
        )
    ]

    svd_dimensions = min(
        SVD_TARGET_DIMENSIONS,
        len(prepared_reviews) - 1,
        matrix.shape[1] - 1,
    )
    if svd_dimensions < 2:
        pipeline_results.append(
            PipelineResult(
                method="tfidf_svd",
                dimensions=max(svd_dimensions, 0),
                silhouette_by_k=(),
                selected_k=None,
                silhouette_score=None,
                clusters=(),
                unavailable_reason="Khong du mau hoac chieu TF-IDF de chay TruncatedSVD voi it nhat 2 chieu",
            )
        )
    else:
        try:
            svd = TruncatedSVD(n_components=svd_dimensions, random_state=random_state)
            reduced_matrix = svd.fit_transform(matrix)
            pipeline_results.append(
                _cluster_pipeline(
                    method="tfidf_svd",
                    dimensions=reduced_matrix.shape[1],
                    vectors=reduced_matrix,
                    tfidf_matrix=matrix,
                    terms=terms,
                    reviews=prepared_reviews,
                    min_k=min_k,
                    max_k=max_k,
                    random_state=random_state,
                    top_terms=top_terms,
                    sample_size=sample_size,
                    silhouette_sample_count=silhouette_sample_count,
                    np=np,
                    kmeans_type=KMeans,
                    silhouette_function=silhouette_score,
                )
            )
        except ValueError as exc:
            pipeline_results.append(
                PipelineResult(
                    method="tfidf_svd",
                    dimensions=svd_dimensions,
                    silhouette_by_k=(),
                    selected_k=None,
                    silhouette_score=None,
                    clusters=(),
                    unavailable_reason=str(exc),
                )
            )

    selected_result, selection_reason = _select_pipeline(pipeline_results)

    return TopicAnalysis(
        silhouette_by_k=selected_result.silhouette_by_k,
        selected_k=selected_result.selected_k,
        silhouette_score=selected_result.silhouette_score,
        silhouette_sample_count=silhouette_sample_count,
        review_count=sum(cluster.review_count for cluster in selected_result.clusters),
        clusters=selected_result.clusters,
        input_review_count=input_review_count,
        short_review_count=short_review_count,
        vectorization_empty_count=vectorization_empty_count,
        selected_method=selected_result.method,
        selection_reason=selection_reason,
        pipeline_results=tuple(pipeline_results),
    )