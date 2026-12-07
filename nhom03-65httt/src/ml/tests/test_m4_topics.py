import pytest

from src.ml.topics.m4_topics import (
    InsufficientReviewsError,
    TopicAnalysis,
    TopicCluster,
    analyze_reviews,
    clean_tokens,
    normalize_abbreviations,
    select_best_k,
)
from src.ml.topics.run_m4 import save_analysis


def sample_reviews():
    topic_sentences = (
        (
            "bài giảng giáo viên kiến thức học tập môn học",
            "bài học giáo viên dạy kiến thức trên lớp",
            "môn học có bài tập và nội dung học tập",
            "giáo viên giảng dạy bài mới rất dễ hiểu",
            "bài giảng cung cấp kiến thức cho học sinh",
            "học sinh xem video bài giảng trên lớp",
        ),
        (
            "thanh toán học phí gói học hằng tháng",
            "giá gói học tăng sau khi gia hạn",
            "nạp tiền để thanh toán hóa đơn học",
            "phí đăng ký gói học quá cao",
            "không thể hủy gói và đòi tiền",
            "thanh toán bằng thẻ bị trừ tiền hai lần",
        ),
        (
            "đăng nhập tài khoản bằng mật khẩu bị lỗi",
            "không thể vào ứng dụng sau khi đăng nhập",
            "quên mật khẩu nhưng không nhận được mã",
            "ứng dụng bị văng khi mở tài khoản",
            "lỗi kết nối làm đăng nhập thất bại",
            "tài khoản bị khóa và không vào được",
        ),
    )
    return [
        (review_key, sentence)
        for review_key, sentence in enumerate(
            (sentence for topic in topic_sentences for sentence in topic),
            start=1,
        )
    ]


def analyze_or_skip_app_control(reviews, **kwargs):
    try:
        return analyze_reviews(reviews, **kwargs)
    except ImportError as exc:
        if "Application Control policy has blocked" in str(exc):
            pytest.skip("Windows App Control blocks the scikit-learn native extension")
        raise


def test_m4_scores_k_range_and_is_reproducible():
    reviews = sample_reviews()
    whitespace_tokenizer = lambda text: text.lower().split()
    first = analyze_or_skip_app_control(reviews, tokenize=whitespace_tokenizer)
    second = analyze_or_skip_app_control(reviews, tokenize=whitespace_tokenizer)

    assert tuple(cluster_count for cluster_count, _ in first.silhouette_by_k) == tuple(range(3, 9))
    assert first.selected_k == select_best_k(dict(first.silhouette_by_k))
    assert first.silhouette_by_k == second.silhouette_by_k
    assert first.clusters == second.clusters
    assert first.review_count == len(reviews)
    assert first.silhouette_sample_count == len(reviews)
    assert sum(cluster.review_count for cluster in first.clusters) == len(reviews)
    eligible_keys = {
        review_key
        for review_key, text in reviews
        if len(clean_tokens(whitespace_tokenizer(normalize_abbreviations(text)))) >= 6
    }
    assert all(set(cluster.sample_review_keys) <= eligible_keys for cluster in first.clusters)
    assert all(len(cluster.sample_review_keys) <= min(3, cluster.review_count) for cluster in first.clusters)
    assert all(cluster.keywords and cluster.sample_texts for cluster in first.clusters)


def test_empty_and_insufficient_reviews_fail_before_loading_sklearn():
    with pytest.raises(ValueError, match="Can it nhat"):
        analyze_reviews([])
    with pytest.raises(InsufficientReviewsError, match="Can it nhat") as error:
        analyze_reviews(
            [(1, "ngắn"), (2, ""), (3, "   ")],
            tokenize=lambda text: text.lower().split(),
        )
    assert error.value.input_count == 3
    assert error.value.short_count == 3


def test_abbreviations_are_normalized_as_whole_tokens():
    normalized = normalize_abbreviations(" KO k hok hong khong đc dc j r mk mik vs rocket book ")

    assert normalized == " không không không không không được được gì rồi mình mình với rocket book "
    assert normalize_abbreviations("mikko skeleton") == "mikko skeleton"


def test_clean_tokens_removes_stopwords_punctuation_and_keeps_protected_terms():
    tokens = clean_tokens(
        [
            "nó", "như", "mà", "tôi", "cái", "là", "thì", "và", "của", "cho", "với",
            ".", ",", "!", "a", "không", "chưa", "lỗi", "bị", "mất", "trừ", "đăng_nhập",
        ]
    )

    assert tokens == ["không", "chưa", "lỗi", "bị", "mất", "trừ", "đăng_nhập"]


def test_short_reviews_are_counted_and_not_clustered():
    reviews = sample_reviews() + [(100, "Quá tệ"), (101, "Ko mượt lắm")]
    analysis = analyze_or_skip_app_control(reviews, tokenize=lambda text: text.lower().split())

    assert analysis.input_review_count == len(reviews)
    assert analysis.short_review_count == 2
    assert analysis.review_count == len(reviews) - analysis.short_review_count
    assert sum(cluster.review_count for cluster in analysis.clusters) == analysis.review_count


def test_vocabulary_without_repeated_terms_is_rejected():
    reviews = [
        (1, "alpha bravo charlie delta"),
        (2, "echo foxtrot golf hotel"),
        (3, "india juliet kilo lima"),
        (4, "mike november oscar papa"),
    ]
    with pytest.raises(InsufficientReviewsError, match="tu lap lai"):
        analyze_or_skip_app_control(reviews, tokenize=lambda text: text.split())


def test_dw_upsert_persists_sample_keys_but_not_review_text():
    sample_text = "review body must stay outside the warehouse"
    analysis = TopicAnalysis(
        silhouette_by_k=((3, 0.01),),
        selected_k=3,
        silhouette_score=0.01,
        silhouette_sample_count=4,
        review_count=4,
        clusters=(TopicCluster(0, 4, ("dang nhap",), (101, 102), (sample_text, "other private text")),),
        input_review_count=4,
        short_review_count=0,
        vectorization_empty_count=0,
        selected_method="tfidf",
        selection_reason="test fixture",
        pipeline_results=(),
    )

    class CaptureCursor:
        def __init__(self):
            self.calls = []

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def execute(self, query, params=None):
            self.calls.append((query, params))

    class CaptureConnection:
        def __init__(self):
            self.capture = CaptureCursor()

        def cursor(self):
            return self.capture

    connection = CaptureConnection()
    save_analysis(connection, analysis, {})
    serialized_calls = repr(connection.capture.calls)

    assert "sample_review_keys" in serialized_calls
    assert "sample_texts" not in serialized_calls
    assert sample_text not in serialized_calls


def test_best_k_prefers_highest_score_then_nearest_to_five():
    assert select_best_k({3: 0.4, 4: 0.8, 5: 0.8, 6: 0.8, 8: 0.8}) == 5
    assert select_best_k({3: 0.6, 4: 0.5, 5: 0.4}) == 3
    with pytest.raises(ValueError, match="silhouette"):
        select_best_k({})